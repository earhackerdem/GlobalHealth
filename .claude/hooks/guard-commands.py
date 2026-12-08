#!/usr/bin/env python3
"""PreToolUse terminal hook (Bash; also VS Code, Copilot CLI and Cursor beforeShellExecution).
With PROFILE=supervised it blocks the irreversible or what a human decides; with autonomous it warns.

Base rules: push --force, push to protected branches (harness.json), gh pr merge, git branch -D,
git reset --hard, rm -rf outside temp dirs. `blocked_commands` in harness.json adds the project's own
(e.g. deploy, drop database). Ignores what sits inside heredocs and echo/printf.
In both profiles, a Claude Code Bash call that leaves work running past the command (a `&` job it does not wait
for or kill, nohup, disown, setsid) without run_in_background is refused: nothing would wake the session (C-17).
Base rules see through git's global options (`git -c k=v push`), `refs/heads/<branch>`, `--mirror`, `gh -R … pr
merge` and the `gh api` merge endpoints.
A `git merge` or `git pull` that would land another branch ON a protected or stage branch is stopped too, reading the
branch the command runs on (C-22); merging main INTO your own branch passes.
Inside a tester/implementer role (agent_type or HARNESS_ROLE) it also stops shell writes into `code` or
`tests` paths (`>`, `>>`, `tee`, `sed -i`, `cp`, `mv`): the barrier (guard-tests) only sees Edit/Write, so a
heredoc into src/ would cross it unseen (measured in the lab, 2026-10-08). Write with Edit/Write instead.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _config import is_code, is_test, load, relative  # noqa: E402
from _harness import command, read, respond, role  # noqa: E402
from _profile import blocks, read_profile  # noqa: E402

HEREDOC = re.compile(r"<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n.*?\n\1\s*$", re.S | re.M)
SEPARATORS = re.compile(r"\s*(?:&&|\|\||;|\||\n)\s*")


GIT = r"\bgit(?:\s+(?:-c\s+\S+|-C\s+\S+|--[\w-]+(?:=\S+)?))*\s+"  # `git -c k=v --no-pager push` is still a push


def rules(cfg):
    protected = "|".join(re.escape(r) for r in cfg["protected_branches"]) or "main"
    base = [
        (re.compile(GIT + r"push\b.*(\s--force(-with-lease)?\b|\s-[a-zA-Z]*f[a-zA-Z]*\b|\s--mirror\b)"),
         "never force-push shared branches. If the branch is wrong, open another one."),
        (re.compile(GIT + r"push\b[^\n]*(?:\s\+?|:)(?:refs/heads/)?(" + protected + r")(?:/\S*)?(?=\s|$)"),
         "no direct pushes to protected branches. Push your <type>/<slug> branch and open a PR."),
        (re.compile(r"\bgh\b[^\n]*\bpr\s+merge\b|\bgh\s+api\b[^\n]*(/pulls/\S*/merge\b|/merges\b)"),
         "merging is a human decision, never the agent's."),
        (re.compile(GIT + r"branch\s+(?:-\w+\s+)*(-D|--delete\s+--force)\b"), "force-deleting branches is irreversible."),
        (re.compile(GIT + r"reset\s+(?:-\w+\s+)*--hard\b"), "discards work with no way back; stash or branch first."),
        (re.compile(r"\brm\s+-rf?\s+/(?!tmp/|private/tmp/)"), "rm -rf outside temp directories."),
    ]
    for r in cfg.get("blocked_commands") or []:
        try:
            base.append((re.compile(r["pattern"]), r.get("reason", "blocked by harness.json")))
        except Exception:
            continue
    return base


def segments(cmd):
    without_heredoc = HEREDOC.sub("", cmd)
    out = []
    for seg in SEPARATORS.split(without_heredoc):
        seg = seg.strip()
        if not seg or seg.startswith("#") or seg.startswith("echo ") or seg.startswith("printf "):
            continue
        out.append(seg)
    return out


WRITE_TARGETS = [
    re.compile(r"(?:^|[^<>])>{1,2}\s*([^\s;&|]+)"),
    re.compile(r"\btee\s+(?:-a\s+)?([^\s;&|]+)"),
    re.compile(r"\bsed\s+-i\S*\s+(?:-e\s+)?(?:'[^']*'|\"[^\"]*\"|\S+)\s+([^\s;&|]+)"),
    re.compile(r"\b(?:cp|mv)\s+(?:-\S+\s+)*\S+\s+([^\s;&|]+)"),
]


def role_write(cmd, cfg, cwd, who):
    """Reason if a tester/implementer writes into code/tests through the shell; '' otherwise."""
    if who not in ("tester", "implementer"):
        return ""
    import shlex
    for seg in segments(cmd):
        targets = []
        if re.search(r"\bsed\s+-i", seg):  # sed -i [suffix] [-e script]… FILE: the file is the last token
            try:
                targets.append(shlex.split(seg)[-1])
            except ValueError:
                targets.append(seg.split()[-1])
        for pat in WRITE_TARGETS:
            targets.extend(pat.findall(seg))
        for target in targets:
            if True:
                rel = relative(target, cwd)
                if rel and (is_test(rel, cfg) or is_code(rel, cfg)):
                    return (f"inside the {who} role, {rel} must be written with Edit/Write so the barrier "
                            "(guard-tests) sees it; shell writes bypass it.")
    return ""


BACKGROUND = re.compile(r"(?<![&><|])&(?![&>])")  # a job sent to the background, not &&, &>, 2>&1 or |&
DETACHERS = ("nohup", "disown", "setsid")


def skeleton(cmd):
    """The command with heredocs, quoted text and comments blanked out: what the shell will run, not what it says."""
    text, out, i, quote = HEREDOC.sub("", cmd), [], 0, ""
    while i < len(text):
        c = text[i]
        if quote:
            if c == "\\" and quote == '"':
                i += 1
            elif c == quote:
                quote = ""
                out.append("Q")
        elif c in "'\"":
            quote = c
        elif c == "\\":
            i += 1
        elif c == "#" and (not out or out[-1] in " \t\n;&|("):
            while i < len(text) and text[i] != "\n":
                i += 1
            continue
        else:
            out.append(c)
        i += 1
    return "".join(out)


def unwatched_wait(cmd, ev):
    """Reason if a Claude Code Bash call leaves work running past the command and nothing will wake the session when
    it ends: a job sent to the background with `&` that the same command does not `wait` for or `kill`, or a command
    run through nohup, disown or setsid. Born in odoo-harness (2026-11-01): suites launched with `&` in a foreground
    command, ~3 hours waiting for a wake-up that never came. Quoted text and comments do not count (a grep for
    «nohup» is not a wait). The tool's `run_in_background: true` notifies when the command exits. '' otherwise."""
    if ev.get("harness") != "claude" or ev.get("tool") != "Bash" or ev["input"].get("run_in_background") is True:
        return ""
    sk = skeleton(cmd)
    words = []  # the first word of each simple command, after VAR=value prefixes
    for seg in re.split(r"&&|\|\||[;|&()\n]", sk):
        toks = [t for t in seg.split() if not re.match(r"^[A-Za-z_]\w*=", t)]
        if toks:
            words.append((os.path.basename(toks[0]), toks[1:2]))
    detached = any(w in DETACHERS for w, _ in words)
    reaped = any(w == "wait" or (w == "kill" and nxt != ["-0"]) for w, nxt in words)
    if detached or (BACKGROUND.search(sk) and not reaped):
        return ("this leaves work running after the command returns, and nothing will wake you when it ends. "
                "Run it with the Bash tool's run_in_background: true (it notifies on exit), with a timeout above the "
                "work's length; a long wait gets a heartbeat (scripts/orchestrate.sh wait, at most 15 min).")
    return ""


KEYWORDS = {"if", "then", "else", "elif", "fi", "do", "done", "while", "until", "!", "{", "}", "time", "nohup", "exec",
            "command", "builtin", "nice", "sudo", "doas", "timeout", "xargs", "env", "stdbuf", "caffeinate"}
WRAP_VALUED = {"timeout": {"-s", "--signal", "-k", "--kill-after"}, "nice": {"-n", "--adjustment"},
               "sudo": {"-u", "-g", "-U", "-C", "-h", "-p", "-r", "-t"}, "env": {"-u", "-C", "-S"},
               "xargs": {"-n", "-L", "-I", "-P", "-d", "-E", "-s", "-a"}, "stdbuf": {"-i", "-o", "-e"}}
REDIRECT = re.compile(r"^\d*(?:[<>]{1,2}|&>{1,2}|>&|<&)(.*)$")
SHELLS = {"sh", "bash", "zsh", "dash", "ksh"}
VALUED = {"merge": {"-m", "-s", "-X", "-F", "--message", "--strategy", "--strategy-option", "--file", "--into-name",
                    "--cleanup"},
          "pull": {"-s", "-X", "-o", "--strategy", "--strategy-option", "--depth", "--deepen", "--shallow-since",
                   "--shallow-exclude", "--upload-pack", "--server-option", "-j", "--jobs"}}


def shell_commands(cmd):
    """The simple commands of <cmd> as word lists, quote-aware (C-22 review): a `;`, `|`, `&&` or newline inside a quoted
    `-m` message does not split the command, and heredoc bodies are dropped first (`-m "$(cat <<'EOF' …)"`, the house
    style). `(` and `)` come out as their own entries, so a subshell's `cd` can be undone."""
    text = HEREDOC.sub("", cmd)
    out, words, word, has, quote, i, n = [], [], [], False, "", 0, len(text)

    def end_word():
        nonlocal word, has
        if has:
            words.append("".join(word))
        word, has = [], False

    def end_cmd():
        nonlocal words
        end_word()
        if words:
            out.append(words)
        words = []

    while i < n:
        c = text[i]
        if quote == "'":
            quote = "" if c == "'" else quote
            if quote:
                word.append(c)
        elif quote == '"':
            if c == "\\" and i + 1 < n and text[i + 1] in '"\\$`':
                word.append(text[i + 1])
                i += 1
            elif c == '"':
                quote = ""
            else:
                word.append(c)
        elif c in "'\"":
            quote, has = c, True
        elif c == "\\":
            if i + 1 < n and text[i + 1] != "\n":
                word.append(text[i + 1])
                has = True
            i += 1
        elif c == "#" and not has:
            while i < n and text[i] != "\n":
                i += 1
            continue
        elif c in " \t":
            end_word()
        elif c == "&" and ((i + 1 < n and text[i + 1] == ">") or (word and word[-1] in "<>")):
            word.append(c)  # &> and 2>&1 are redirections, not a background job
            has = True
        elif c in ";&|\n`":
            end_cmd()
        elif c in "()":
            if c == "(" and word and word[-1] == "$":  # $( … ) opens a command of its own
                word.pop()
            end_cmd()
            out.append([c])
        else:
            word.append(c)
            has = True
        i += 1
    end_cmd()
    return out


def _strip(words):
    """(VAR=value assignments, the words left) once shell keywords, wrappers (timeout, nice, sudo, xargs, env…) and
    redirections are taken off."""
    env, i = {}, 0
    while i < len(words):
        w = words[i]
        if re.match(r"^[A-Za-z_]\w*=", w):
            k, _, v = w.partition("=")
            env[k] = v
            i += 1
            continue
        base = os.path.basename(w)
        if base not in KEYWORDS:
            break
        i += 1
        valued = WRAP_VALUED.get(base, set())
        while i < len(words) and words[i].startswith("-") and words[i] != "-":
            i += 2 if words[i] in valued else 1
        if base == "timeout" and i < len(words) and re.match(r"^\d", words[i]):
            i += 1
    clean, skip = [], False
    for w in words[i:]:
        if skip:
            skip = False
            continue
        m = REDIRECT.match(w)
        if m:
            skip = not m.group(1)
            continue
        clean.append(w)
    return env, clean


def _positional(words, valued):
    out, skip = [], False
    for w in words:
        if skip:
            skip = False
        elif w.startswith("-"):
            skip = w in valued
        else:
            out.append(w)
    return out


def _git(argv, cwd, env=None):
    """stdout of git in <cwd> (with the command's GIT_DIR/GIT_WORK_TREE), or None when it fails."""
    import subprocess
    try:
        p = subprocess.run(["git"] + argv, cwd=cwd, capture_output=True, text=True, timeout=5,
                           env=dict(os.environ, **env) if env else None)
    except Exception:
        return None
    return p.stdout.strip() if p.returncode == 0 else None


def _resolve(base, path):
    if base is None or not path or "$" in path or "`" in path:
        return None
    path = os.path.expanduser(path)
    return os.path.normpath(path if os.path.isabs(path) else os.path.join(base, path))


def merge_onto_protected(cmd, cfg, cwd):
    """Reason if a `git merge` or `git pull` in <cmd> would land another branch on a protected or stage branch (C-22); ''
    otherwise. A deny glob cannot see the branch, so the orchestrator stopped denying `git merge *` and this rule reads it:
    the branch of the directory the command runs in, following `cd`, `git -C` and a `checkout`/`switch` earlier in the
    same command. Bringing main INTO your own branch passes; syncing a protected branch with its own remote (bare `git
    pull`, `git pull origin main`, `git merge origin/main` while on main) passes; `git merge --abort` passes. A directory it
    cannot resolve (`git -C "$WT"`) is refused with the reason: one retry costs less than a merge onto main.
    The command is read quote-aware, past shell keywords and wrappers (`if`, `!`, `timeout`, `sudo`, `xargs`…), into
    `sh -c '…'` and `eval`, and a subshell's `cd` is undone at its `)` (C-22 review)."""
    names = [p for p in (cfg.get("protected_branches") or ["main"]) if isinstance(p, str) and p.strip()]
    flow = cfg.get("branch_flow")
    if isinstance(flow, dict):  # a branch_flow with a broken key still names its stages (_config drops it whole)
        names += [flow[s] for s in ("dev", "staging", "main") if isinstance(flow.get(s), str) and flow[s].strip()]
    names = [p.strip().lower() for p in names]  # `git checkout Main` lands on main on a case-insensitive disk

    def guarded(b):
        b = (b or "").lower()
        return bool(b) and any(b == p or b.startswith(p + "/") for p in names)

    state = {"here": cwd, "subshells": [], "pushd": [], "moved": {}}  # moved: checkout → branch this command put it on
    return _walk(shell_commands(cmd), state, guarded, 0)


def _key(where, extra, genv):
    """A checkout's identity: its top level (so `cd sub` or `-C sub` is the same checkout), else the path itself."""
    top = _git(extra + ["rev-parse", "--show-toplevel"], where, genv) if where else None
    return (top or where, tuple(extra), tuple(sorted(genv.items())))


def _walk(commands, state, guarded, depth):
    for words in commands:
        if words == ["("]:
            state["subshells"].append(state["here"])
            continue
        if words == [")"]:
            if state["subshells"]:
                state["here"] = state["subshells"].pop()
            continue
        env, words = _strip(words)
        if not words:
            continue
        base = os.path.basename(words[0])
        if base in ("cd", "pushd", "popd"):
            if base == "popd":
                state["here"] = state["pushd"].pop() if state["pushd"] else None
                continue
            args = [w for w in words[1:] if w == "-" or not w.startswith("-")]
            if base == "pushd":
                state["pushd"].append(state["here"])
            target = args[0] if args else "~"
            state["here"] = None if target == "-" else _resolve(state["here"], target)
            continue
        if base in SHELLS and depth < 3:
            for j, w in enumerate(words[1:-1], 1):
                if re.match(r"^-[A-Za-z]*c[A-Za-z]*$", w):
                    saved = state["here"]
                    reason = _walk(shell_commands(words[j + 1]), state, guarded, depth + 1)
                    state["here"] = saved
                    if reason:
                        return reason
                    break
            continue
        if base == "eval" and depth < 3:
            reason = _walk(shell_commands(" ".join(words[1:])), state, guarded, depth + 1)
            if reason:
                return reason
            continue
        if base != "git":
            continue
        reason = _git_call(words, env, state, guarded)
        if reason:
            return reason
    return ""


def _git_call(words, env, state, guarded):
    """Reason for one `git …` simple command, updating where this command's checkouts stand."""
    genv = {k: v for k, v in env.items() if k in ("GIT_DIR", "GIT_WORK_TREE")}
    where, extra, i = state["here"], [], 1
    while i < len(words) and words[i].startswith("-"):
        o = words[i]
        if o == "-C":
            where, i = (_resolve(where, words[i + 1]) if i + 1 < len(words) else None), i + 2
            continue
        if o in ("--git-dir", "--work-tree"):
            extra += words[i:i + 2]
            i += 2
            continue
        if o == "-c":
            i += 2
            continue
        if o.startswith(("--git-dir=", "--work-tree=")):
            extra.append(o)
        i += 1
    if i >= len(words):
        return ""
    sub, rest = words[i], words[i + 1:]

    def local(x):
        return _git(extra + ["show-ref", "--verify", "-q", "refs/heads/" + x], where, genv) is not None

    if sub == "worktree" and rest[:1] == ["add"]:
        new, pos, j, args = None, [], 0, rest[1:]
        while j < len(args):
            w = args[j]
            if w in ("-b", "-B") and j + 1 < len(args):
                new, j = args[j + 1], j + 2
                continue
            if w == "--reason":
                j += 2
                continue
            if w == "--detach":
                new = ""
            elif not w.startswith("-"):
                pos.append(w)
            j += 1
        path = _resolve(where, pos[0]) if pos else None
        if path:
            if new is None:
                new = pos[1] if len(pos) > 1 else os.path.basename(path)  # git's default: a branch named like the folder
            state["moved"][(path, (), ())] = new
        return ""
    key = _key(where, extra, genv)
    if sub in ("checkout", "switch"):
        if where is None and not genv or "--" in rest:
            return ""
        new = None
        for j, w in enumerate(rest):
            if w in ("-b", "-B", "-c", "-C", "--orphan", "--create", "--force-create") and j + 1 < len(rest):
                new = rest[j + 1]
                break
        if new is None:
            for j, w in enumerate(rest):
                if w in ("-t", "--track") and j + 1 < len(rest) and not rest[j + 1].startswith("-"):
                    x = rest[j + 1]
                    new = x.split("/", 1)[1] if "/" in x else x  # --track origin/staging → a local staging
                    break
        if new is None and "--detach" in rest:
            new = ""
        if new is None:
            pos = ["-"] if "-" in rest else _positional(rest, set())
            if pos:
                x = pos[0]
                if x == "-" or x.startswith("@{-"):  # back to the previous branch
                    new = _git(extra + ["rev-parse", "--abbrev-ref", "@{-1}" if x == "-" else x], where, genv)
                elif guarded(x) or local(x):
                    new = x
        if new is not None:
            state["moved"][key] = new
        return ""
    if sub not in ("merge", "pull"):
        return ""
    if sub == "merge" and any(w in ("--abort", "--quit") for w in rest):
        return ""
    sources = _positional(rest, VALUED[sub])
    if sub == "pull":
        sources = sources[1:]  # the first positional is the remote
    if key in state["moved"]:
        branch = state["moved"][key]
    else:
        branch = _git(extra + ["branch", "--show-current"], where, genv) if where or genv else None
    if branch is None:
        if not sources:
            return ""  # a sync with whatever branch's own upstream
        return (f"cannot tell which branch this `git {sub}` lands on ({' '.join(words)[:80]}): run it from inside the "
                "checkout, without a variable path, so the guard can read the branch.")
    if not guarded(branch):
        return ""
    own = {branch, "refs/heads/" + branch, branch + ":" + branch, "@{u}", "@{upstream}"}
    if sub == "merge" and any("/" in s for s in sources):  # origin/main while on main: a remote's copy of itself
        remotes = set((_git(extra + ["remote"], where, genv) or "").split())
        own |= {s for s in sources if "/" in s and s.split("/", 1)[0] in remotes and s.split("/", 1)[1] == branch}
    if sub == "merge" and "--continue" in rest:
        sources = sources or ["--continue"]
    if any(s not in own for s in sources):
        return (f"merging onto {branch} (a protected or stage branch) lands work on it without a PR. Bring {branch} "
                f"into your own branch instead (`git merge {branch}` from it), push that branch and let a person "
                "merge the PR.")
    return ""


def evaluate(cmd, profile, cfg, cwd=None, who=""):
    reason = role_write(cmd, cfg, cwd or os.getcwd(), who) or merge_onto_protected(cmd, cfg, cwd or os.getcwd())
    if reason:
        if not blocks(profile):
            return "warn", f"Warning (autonomous profile): {reason}"
        return "block", f"BLOCKED by the supervised profile: {reason}"
    cmd = "\n".join(segments(cmd))
    if not cmd:
        return None, None
    for pattern, reason in rules(cfg):
        if pattern.search(cmd):
            if not blocks(profile):
                return "warn", f"Warning (autonomous profile): \"{cmd[:80]}\" {reason}"
            return "block", (f"BLOCKED by the supervised profile (.claude/profile.env): \"{cmd[:120]}\"\n"
                             f"Reason: {reason}\n"
                             "If it is really needed, the supervisor runs it or switches to PROFILE=autonomous.")
    return None, None


def main():
    ev = read()
    if not ev:
        return 0
    cmd = command(ev)
    if not cmd:
        return 0
    wait = unwatched_wait(cmd, ev)
    if wait:  # both profiles: not an irreversible act, a wait that never wakes; the fix is one parameter
        return respond(ev, "block", f"BLOCKED: {wait}")
    cfg = load(ev["cwd"])
    level, text = evaluate(cmd, read_profile(ev["cwd"]).get("PROFILE"), cfg, ev["cwd"], role(ev))
    if not level:
        return 0
    return respond(ev, level, text)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)

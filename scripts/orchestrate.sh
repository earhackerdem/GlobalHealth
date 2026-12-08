#!/usr/bin/env bash
# orchestrate.sh — a main session hands one request to a headless `claude -p` child that runs /epe-autopilot, reads its
# progress as a few lines and never its raw transcript (skill: .agents/skills/epe-orchestrator). Born by hand in odoo-harness
# (Saúl Pérez, 2026-11-01: two children in parallel, PRs #36 and #37); here generic. Subcommands:
#   deny [<root>]                                  the forbidden list, one Claude Code deny rule per line, from <root>/harness.json
#   worktree <slug> <branch> [--link <path>]...    ../.wt-<repo>-<slug> on a new <branch> from the default branch (dev under
#                                                  harness.json → branch_flow, main for hotfix/*), with .env,
#                                                  .claude/profile.env and each --link symlinked from the main checkout
#   launch <cwd> <brief.md> <name>                 starts the child DETACHED in <cwd>, then waits like `wait <name>`; when the
#                                                  child ends with a clean tree on another branch, <cwd> goes back to the
#                                                  branch it started on (C-22)
#   wait [<name>...]                               exits within 15 min with ONE line: FINISHED <n> · STALLED <n> · HEARTBEAT
#                                                  (with a summary per live child) · IDLE; no names = every running child;
#                                                  silence counts from the run's start or the jsonl's last write, the later
#   resume <name> <follow-up.md>                   `claude -p --resume <its session>` with the same rules (on the child's
#                                                  branch again if the launcher had put the checkout back), then waits
#   stop <name>                                    kills a child (its whole process group), records it, puts a clean checkout back
#   progress <name|file.jsonl> [--final]           the summary (scripts/orchestrate-progress.py)
# Run launch, wait and resume with the Bash tool's run_in_background: true and a timeout above 15 min (1200000 ms): the
# notification is the wake-up. Measured with Claude Code 2.1.303 (2026-11-01): a detached child outlives a background
# command that EXITS, and dies with one the tool KILLS at its timeout; hence the cap below the timeout.
# Environment: ORCH_DIR (where <name>.jsonl/.err/.meta/.deny go; default .harness/orchestrate of the current dir),
# ORCH_HEARTBEAT_S (900, never more), ORCH_STALL_S (1500: silent this long = stalled; set it above the child's longest
# tool run, a suite writes nothing while it runs), ORCH_POLL_S (30), ORCH_MODEL (--model), ORCH_ADVISOR (--advisor), ORCH_EFFORT (--effort: low|medium|high|xhigh|max,
# anything else exits 2; kept in the meta so `resume` runs the same level; empty passes nothing, the skill's default is medium), ORCH_BUDGET_USD
# (--max-budget-usd), ORCH_HOOKS_PROFILE (the child's hooks; default supervised: they block, not warn), ORCH_ALLOW_DIRTY=1,
# ORCH_BASE (worktree base), ORCH_CLAUDE (the binary). Portable to bash 3.2 (macOS), Linux and WSL: the C-17 check greps out
# the GNU-only and bash 4 constructs.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ORCH_DIR="${ORCH_DIR:-.harness/orchestrate}"
die() { echo "orchestrate: $*" >&2; exit 2; }

main_root() {  # the MAIN checkout of the repo <dir> belongs to (where harness.json lives, as the hooks read it); <dir> without git
  local c
  c=$(git -C "$1" rev-parse --path-format=absolute --git-common-dir 2>/dev/null) || c=""
  if [ -n "$c" ]; then (cd "$(dirname "$c")" && pwd -P); else (cd "$1" && pwd -P); fi
}

deny() {  # deny <root>: base rules + each protected branch + blocked_commands reduced to globs; what does not reduce → stderr
  python3 - "$1" <<'PY'
import json, os, re, sys
try:
    cfg = json.load(open(os.path.join(sys.argv[1], "harness.json"), encoding="utf-8"))
except Exception:
    cfg = {}
cfg = cfg if isinstance(cfg, dict) else {}
protected = [b.strip() for b in (cfg.get("protected_branches") or []) if isinstance(b, str) and b.strip()] or ["main"]
flow = cfg.get("branch_flow")  # the three stage branches take no direct push either (C-20); _config.load does the same
if isinstance(flow, dict):
    protected += [flow[s].strip() for s in ("dev", "staging", "main")
                  if isinstance(flow.get(s), str) and flow[s].strip() and flow[s].strip() not in protected]
# No `git merge *` (C-22): a glob cannot see the branch, so it denied bringing main INTO the child's own branch too, and
# children did the same merge with `git pull --no-rebase origin main`. The guard-commands hook (supervised in the child)
# reads the branch and stops a merge or pull onto a protected or stage branch; a push there stays denied below.
git = ["push --force*", "push -f *", "push * --force*", "push * -f", "push * -f *", "push * +*",
       "reset --hard *", "branch -D *", "branch --delete --force *"]
git += ["push *--mirror*"]
for b in protected:
    for ref in (b, f"refs/heads/{b}"):
        git += [f"push * {ref}", f"push * {ref} *", f"push * *:{ref}", f"push * *:{ref} *"]
rules = [f"git {g}" for g in git] + [f"git -C * {g}" for g in git]
rules += ["gh pr merge *", "gh * pr merge *", "gh api *pulls/*/merge*", "gh api */merges*", "gh repo create *",
          "gh repo delete *"]


QUANT = re.compile(r"[*+?]|\\{\\d*,?\\d*\\}")


def quantifier(rx, i):
    """Index past a quantifier at rx[i], or i if there is none."""
    m = QUANT.match(rx, i)
    return m.end() if m else i


def close(rx, i, opener, closer):
    """Index past the bracket that closes the one at rx[i]."""
    depth, j = 0, i
    while j < len(rx):
        if rx[j] == "\\":
            j += 2
            continue
        depth += rx[j] == opener
        depth -= rx[j] == closer
        j += 1
        if depth == 0:
            return j
    return None


def expand(rx):
    """The alternatives a regex spells, as glob pieces; None if it does not reduce (lookarounds, backreferences,
    a quantified literal or group). Wildcards (\\S \\w \\d . [..] with a quantifier) become `*`, gaps (\\s) a space."""
    parts, depth, cur, i = [], 0, "", 0
    while i < len(rx):  # top-level `|`
        if rx[i] == "\\":
            cur, i = cur + rx[i:i + 2], i + 2
            continue
        depth += rx[i] == "("
        depth -= rx[i] == ")"
        if rx[i] == "|" and depth == 0:
            parts, cur, i = parts + [cur], "", i + 1
            continue
        cur, i = cur + rx[i], i + 1
    out = []
    for part in parts + [cur]:
        seqs, i = [""], 0
        while i < len(part):
            c, two = part[i], part[i:i + 2]
            if c == "(":
                j = close(part, i, "(", ")")
                inner = part[i + 1:j - 1] if j else ""
                if not j or (inner.startswith("?") and not inner.startswith("?:")) or quantifier(part, j) != j:
                    return None
                sub = expand(inner[2:] if inner.startswith("?:") else inner)
                if sub is None:
                    return None
                seqs, i = [a + b for a in seqs for b in sub], j
                continue
            if two == r"\b":
                piece, i = "", i + 2
            elif two == r"\s" or c == " ":
                piece, i = " ", quantifier(part, i + (2 if two == r"\s" else 1))
            elif two in (r"\S", r"\w", r"\d") or c in ".[":
                j = close(part, i, "[", "]") if c == "[" else i + (1 if c == "." else 2)
                if not j:
                    return None
                piece, i = "*", quantifier(part, j)
            elif c == "\\" and part[i + 1:i + 2] and not part[i + 1].isalnum():
                piece, i = part[i + 1], i + 2
            elif c.isalnum() or c in "-_/:=@,~%'\"":
                piece, i = c, i + 1
            else:
                return None
            if piece not in ("*", " ") and quantifier(part, i) != i:
                return None
            seqs = [a + piece for a in seqs]
        out += seqs
    return out


def to_globs(rx):
    """A blocked_commands regex as deny globs: unanchored like the hook's search (`*x*`), one per alternative; [] if it
    does not reduce, or if it would deny everything."""
    anchored, end = rx.startswith("^"), rx.endswith("$") and not rx.endswith("\\$")
    alts = expand(rx[1 if anchored else 0:len(rx) - 1 if end else len(rx)])
    if not alts or len(alts) > 32:
        return []
    globs = []
    for a in alts:
        a = re.sub(r" {2,}", " ", a).strip()
        if not a.strip("* "):
            return []
        globs.append(re.sub(r"\*{2,}", "*", ("" if anchored else "*") + a + ("" if end else "*")))
    return globs


for entry in cfg.get("blocked_commands") or []:
    if not isinstance(entry, dict):
        continue
    if isinstance(entry.get("deny"), list):
        rules += [d[5:-1] if d.startswith("Bash(") and d.endswith(")") else d for d in entry["deny"] if isinstance(d, str)]
        continue
    globs = to_globs(str(entry.get("pattern", "")))
    if globs:
        rules += globs
    else:
        print("orchestrate: blocked_commands pattern is not a glob, left to the guard-commands hook "
              f"(or give it \"deny\": [globs]): {entry.get('pattern')}", file=sys.stderr)
seen = set()
for r in rules:
    if r not in seen:
        seen.add(r)
        print(f"Bash({r})")
PY
}

worktree() {
  local slug=${1:?usage: orchestrate.sh worktree <slug> <branch> [--link <path>]...}
  local branch=${2:?usage: orchestrate.sh worktree <slug> <branch> [--link <path>]...}
  shift 2
  local nl='
' root wt base p exclude links
  links=".env${nl}.claude/profile.env"  # one per line: a path may hold spaces
  while [ $# -gt 0 ]; do
    case "$1" in
      --link) p=${2:?--link <path>}; links="$links$nl${p%/}"; shift 2;;
      *) die "unknown argument: $1";;
    esac
  done
  root=$(main_root "$PWD")
  wt="$(dirname "$root")/.wt-$(basename "$root")-$slug"
  [ ! -e "$wt" ] || die "$wt exists: pick another slug, or remove it once merged (make worktrees)"
  # under harness.json → branch_flow the branch is cut from dev (main for hotfix/*), C-20
  base=${ORCH_BASE:-$(cd "$root" && python3 "$HERE/branch-flow.py" base --branch "$branch" --ref --flow-only 2>/dev/null || true)}
  [ -n "$base" ] || base=$(git -C "$root" symbolic-ref -q --short refs/remotes/origin/HEAD 2>/dev/null || true)
  if [ -z "$base" ]; then
    for p in main master; do git -C "$root" rev-parse -q --verify "refs/heads/$p" >/dev/null && { base=$p; break; }; done
  fi
  while IFS= read -r p; do  # every --link checked before anything is created: a typo must not leave a worktree behind
    [ -e "$root/$p" ] || case "$p" in .env|.claude/profile.env) ;; *) die "nothing to link at $root/$p";; esac
  done <<EOF
$links
EOF
  # --no-track: a branch cut from origin/main must not have main as its upstream (a bare `git push` would land there)
  git -C "$root" worktree add -q --no-track -b "$branch" "$wt" "${base:-HEAD}"
  exclude="$(git -C "$wt" rev-parse --path-format=absolute --git-common-dir)/info/exclude"
  while IFS= read -r p; do
    [ -e "$root/$p" ] || continue
    [ -e "$wt/$p" ] || [ -L "$wt/$p" ] && continue  # tracked: the worktree already has it
    mkdir -p "$(dirname "$wt/$p")"
    ln -s "$root/$p" "$wt/$p"
    # a `dir/` pattern does not ignore a symlink to a directory: git status is the judge, info/exclude the fix
    if [ -n "$(git -C "$wt" status --porcelain -- "$p")" ]; then
      mkdir -p "$(dirname "$exclude")"
      grep -qxF "/$p" "$exclude" 2>/dev/null || printf '/%s\n' "$p" >> "$exclude"
    fi
    echo "linked $p"
  done <<EOF
$links
EOF
  echo "worktree on $branch from ${base:-HEAD}; the child's hooks read harness.json and profile.env from $root"
  echo "$wt"
}

getm() { sed -n "s/^$2=//p" "$1" | tail -n 1; }  # getm <meta> <key>: the later value wins

ignore_dir() {  # keep ORCH_DIR out of git status when it lives inside a checkout (adopt.sh's .gitignore has no .harness/)
  local top ex
  top=$(git -C "$1" rev-parse --show-toplevel 2>/dev/null) || return 0
  top=$(cd "$top" && pwd -P)
  ! git -C "$top" check-ignore -q "$1/" 2>/dev/null || return 0
  ex="$(git -C "$top" rev-parse --path-format=absolute --git-common-dir)/info/exclude"
  mkdir -p "$(dirname "$ex")"
  printf '/%s/\n' "${1#"$top"/}" >> "$ex"
}

running() {  # running <meta>: no end recorded and its process alive
  local pid
  ! grep -q '^rc=' "$1" || return 1
  pid=$(getm "$1" pid)
  [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null
}

lock() {  # lock <dir> <cwd> <name>: one child per checkout
  local m
  for m in "$1"/*.meta; do
    [ -f "$m" ] && [ "$(basename "$m" .meta)" != "$3" ] || continue
    grep -qxF "cwd=$2" "$m" || continue
    if running "$m"; then
      die "child $(basename "$m" .meta) is still running in $2 (pid $(getm "$m" pid)): one child per checkout; give this one a worktree"
    fi
  done
}

spawn() {  # spawn <dir> <name> <prompt file> [claude args]: the child in its own session (stop kills its group); pid → meta
  python3 -c 'import os, sys; os.setsid(); os.execvp(sys.argv[1], sys.argv[1:])' \
    bash "$HERE/orchestrate.sh" _run "$@" </dev/null >/dev/null 2>&1 &
  printf 'pid=%s\n' "$!" >> "$1/$2.meta"
}

finish_checkout() {  # finish_checkout <meta>: record where the child left its checkout; clean and moved → back to the start (C-22)
  local meta=$1 cwd start end dirty
  cwd=$(getm "$meta" cwd); start=$(getm "$meta" branch_start)
  # never let set -e stop here: a checkout that is gone must still leave the end recorded (C-22 review)
  end=$(git -C "$cwd" branch --show-current 2>/dev/null || true)
  dirty=$( (git -C "$cwd" status --porcelain 2>/dev/null || true) | wc -l | tr -d ' ')
  printf 'branch_end=%s\ndirty=%s\n' "$end" "$dirty" >> "$meta"
  [ -n "$start" ] && [ -n "$end" ] && [ "$end" != "$start" ] && [ "$dirty" = 0 ] || return 0
  if git -C "$cwd" switch -q "$start" >/dev/null 2>&1; then
    printf 'branch_restored=%s\n' "$start" >> "$meta"
  else
    printf 'branch_restore_failed=%s\n' "$start" >> "$meta"
  fi
}

run_child() {  # _run <dir> <name> <prompt file> [claude args]: runs detached; everything it needs is in the meta and .deny
  local dir=$1 name=$2 prompt=$3 meta rc=0 rules=() extra=() r cwd
  shift 3
  meta="$dir/$name.meta"; cwd=$(getm "$meta" cwd)
  while IFS= read -r r; do [ -n "$r" ] && rules+=("$r"); done < "$dir/$name.deny"
  [ -z "$(getm "$meta" model)" ] || extra+=(--model "$(getm "$meta" model)")
  [ -z "$(getm "$meta" advisor)" ] || extra+=(--advisor "$(getm "$meta" advisor)")
  [ -z "$(getm "$meta" budget)" ] || extra+=(--max-budget-usd "$(getm "$meta" budget)")
  [ -z "$(getm "$meta" effort)" ] || extra+=(--effort "$(getm "$meta" effort)")  # C-23; resume keeps the meta's, so the same level
  # --disallowedTools is variadic: it goes last. Deny rules hold in bypassPermissions; the hooks still run in -p.
  (cd "$cwd" && HARNESS_PROFILE="$(getm "$meta" hooks_profile)" HARNESS_FLOW="${HARNESS_FLOW:-epe-autopilot}" "$(getm "$meta" claude)" -p "$(cat "$prompt")" "$@" \
    --permission-mode bypassPermissions --output-format stream-json --verbose ${extra[@]+"${extra[@]}"} \
    --disallowedTools ${rules[@]+"${rules[@]}"}) >> "$dir/$name.jsonl" 2>> "$dir/$name.err" || rc=$?
  finish_checkout "$meta"  # before rc=: a wait that sees the end sees the checkout as it is left
  printf 'ended=%s\nrc=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$rc" >> "$meta"
}

launch() {
  local usage="usage: orchestrate.sh launch <cwd> <brief.md> <name>"
  local cwd brief=${2:?$usage} name=${3:?$usage} dir dirty claude
  cwd=$(cd "${1:?$usage}" && pwd -P) || die "no such directory: $1"
  [ -f "$brief" ] || die "brief $brief does not exist"
  brief=$(cd "$(dirname "$brief")" && pwd -P)/$(basename "$brief")
  case "$name" in ''|*[!A-Za-z0-9._-]*) die "name: letters, digits, . _ - only";; esac
  # before any file or process exists (C-23); empty passes nothing, like ORCH_MODEL
  case "${ORCH_EFFORT:-}" in ''|low|medium|high|xhigh|max) ;; *) die "ORCH_EFFORT='$ORCH_EFFORT': accepted low|medium|high|xhigh|max";; esac
  git -C "$cwd" rev-parse --git-dir >/dev/null 2>&1 || die "$cwd is not a git checkout"
  claude=$(command -v "${ORCH_CLAUDE:-claude}") || die "${ORCH_CLAUDE:-claude} is not in the PATH"
  mkdir -p "$ORCH_DIR"; dir=$(cd "$ORCH_DIR" && pwd -P); ignore_dir "$dir"
  [ ! -e "$dir/$name.jsonl" ] || die "$dir/$name.jsonl exists: pick another name"
  dirty=$(git -C "$cwd" status --porcelain | wc -l | tr -d ' ')
  [ "$dirty" = 0 ] || [ "${ORCH_ALLOW_DIRTY:-}" = 1 ] || \
    die "$cwd is dirty ($dirty files): a child starts from a clean tree (ORCH_ALLOW_DIRTY=1 if they are its to take)"
  lock "$dir" "$cwd" "$name"
  deny "$(main_root "$cwd")" > "$dir/$name.deny" 2> "$dir/$name.deny-notes"
  [ ! -s "$dir/$name.deny-notes" ] || cat "$dir/$name.deny-notes"
  printf 'name=%s\ncwd=%s\nbrief=%s\nstarted=%s\nrun=%s\nbranch_start=%s\nhooks_profile=%s\nmodel=%s\nadvisor=%s\nbudget=%s\nclaude=%s\neffort=%s\n' \
    "$name" "$cwd" "$brief" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$(date +%s)" "$(git -C "$cwd" branch --show-current)" \
    "${ORCH_HOOKS_PROFILE:-supervised}" "${ORCH_MODEL:-}" "${ORCH_ADVISOR:-}" "${ORCH_BUDGET_USD:-}" "$claude" \
    "${ORCH_EFFORT:-}" > "$dir/$name.meta"
  : > "$dir/$name.jsonl"
  spawn "$dir" "$name" "$brief"
  echo "started child $name (pid $(getm "$dir/$name.meta" pid)) in $cwd"
  wait_children "$name"
}

resume() {
  local usage="usage: orchestrate.sh resume <name> <follow-up.md>"
  local name=${1:?$usage} brief=${2:?$usage} dir meta sid cwd back
  [ -f "$brief" ] || die "follow-up $brief does not exist"
  brief=$(cd "$(dirname "$brief")" && pwd -P)/$(basename "$brief")
  dir=$(cd "$ORCH_DIR" 2>/dev/null && pwd -P) || die "no $ORCH_DIR"
  meta="$dir/$name.meta"
  [ -f "$meta" ] || die "no child $name in $dir"
  ! running "$meta" || die "child $name is still running (pid $(getm "$meta" pid)): wait for it, or stop it first"
  sid=$(python3 "$HERE/orchestrate-progress.py" "$dir/$name.jsonl" --session) || sid=""
  [ -n "$sid" ] || die "child $name has no session id in $name.jsonl: launch a new one"
  cwd=$(getm "$meta" cwd)
  lock "$dir" "$cwd" "$name"
  # a checkout put back on its start: the resumed child's context says it was on branch_end, so it goes back there first
  back=""
  if [ -n "$(getm "$meta" branch_restored)" ] && [ -n "$(getm "$meta" branch_end)" ] && \
     [ "$(git -C "$cwd" branch --show-current)" = "$(getm "$meta" branch_restored)" ] && \
     [ -z "$(git -C "$cwd" status --porcelain)" ]; then
    git -C "$cwd" switch -q "$(getm "$meta" branch_end)" && back=$(getm "$meta" branch_end)
  fi
  grep -vE '^(ended|branch_end|branch_restored|branch_restore_failed|dirty|rc|pid|reported|run)=' "$meta" > "$meta.tmp" && \
    mv "$meta.tmp" "$meta"
  # offset: the summary reads this run only, not the previous run's result still in the same jsonl; run: the silence of this
  # run counts from now, not from the old jsonl's mtime (measured: STALLED at 36403 s right after a resume, C-22)
  printf 'resumed=%s\nrun=%s\nsession=%s\noffset=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$(date +%s)" "$sid" \
    "$(wc -c < "$dir/$name.jsonl" | tr -d ' ')" >> "$meta"
  spawn "$dir" "$name" "$brief" --resume "$sid"
  [ -z "$back" ] || echo "checkout: $cwd back on $back, where the child left it"
  echo "resumed child $name (session $sid, pid $(getm "$meta" pid))"
  wait_children "$name"
}

stop_child() {
  local name=${1:?usage: orchestrate.sh stop <name>} meta pid i=0
  meta="$ORCH_DIR/$name.meta"
  [ -f "$meta" ] || die "no child $name in $ORCH_DIR"
  if grep -q '^rc=' "$meta"; then echo "child $name already finished (rc $(getm "$meta" rc)): nothing to stop"; return 0; fi
  pid=$(getm "$meta" pid)
  if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
    kill -TERM -- "-$pid" 2>/dev/null || kill -TERM "$pid" 2>/dev/null || true
    while kill -0 "$pid" 2>/dev/null && [ $i -lt 10 ]; do sleep 1; i=$((i + 1)); done
    ! kill -0 "$pid" 2>/dev/null || kill -KILL -- "-$pid" 2>/dev/null || kill -KILL "$pid" 2>/dev/null || true
  fi
  finish_checkout "$meta"
  printf 'ended=%s\nrc=stopped\nreported=1\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" >> "$meta"  # whoever stopped it knows
  echo "stopped child $name (pid ${pid:-?}); say why in the report"
  [ -z "$(getm "$meta" branch_restored)" ] || echo "checkout: put back on $(getm "$meta" branch_restored) (the child left it clean on $(getm "$meta" branch_end))"
}

silent_for() {  # silent_for <file> [<run start epoch>]: seconds since <file> last grew or the run started, whichever is later
  # (a resumed child has written nothing yet: the old mtime is not its silence, C-22); portable: no BSD/GNU stat flags
  python3 -c 'import os, sys, time; print(int(time.time() - max(os.path.getmtime(sys.argv[1]), float(sys.argv[2] or 0))))' \
    "$1" "${2:-0}" 2>/dev/null || echo 0
}

brief_of() {  # the lines of the summary a heartbeat needs, never the raw transcript
  progress "$1" 2>/dev/null | grep -E '^(child|last tool|last text|RESULT|5h window|running|ended|the launcher|denied|checkout:|⚠️)' || true
}

wait_children() {
  local hb=${ORCH_HEARTBEAT_S:-900} stall=${ORCH_STALL_S:-1500} poll=${ORCH_POLL_S:-30} dir names="" n m t0 age
  if [ "$hb" -gt 900 ]; then
    echo "orchestrate: ORCH_HEARTBEAT_S=$hb capped at 900 (15 min): no wait outlasts it" >&2; hb=900
  fi
  [ "$poll" -le "$hb" ] || poll=$hb
  if ! dir=$(cd "$ORCH_DIR" 2>/dev/null && pwd -P); then
    [ $# -eq 0 ] || die "no $ORCH_DIR here: run wait from where you launched, or set ORCH_DIR"
    echo "IDLE: no child in $ORCH_DIR"; return 0
  fi
  if [ $# -gt 0 ]; then
    names=" $*"
  else  # running, or ended since the last wait and not yet reported
    for m in "$dir"/*.meta; do
      [ -f "$m" ] || continue
      if running "$m" || { grep -q '^rc=' "$m" && ! grep -q '^reported=' "$m"; }; then names="$names $(basename "$m" .meta)"; fi
    done
  fi
  [ -n "$names" ] || { echo "IDLE: no child running"; return 0; }
  echo "orchestrate: waiting on$names (heartbeat $hb s, stalled after $stall s)" >&2
  t0=$(date +%s)
  while :; do
    for n in $names; do
      m="$dir/$n.meta"
      [ -f "$m" ] || die "no child $n in $dir"
      if grep -q '^rc=' "$m"; then echo "FINISHED $n"; echo reported=1 >> "$m"; brief_of "$n"; return 0; fi
      if ! running "$m"; then
        echo "FINISHED $n (it died without recording an end: read $n.err)"; echo reported=1 >> "$m"; return 0
      fi
      age=$(silent_for "$dir/$n.jsonl" "$(getm "$m" run)")
      if [ "$age" -ge "$stall" ]; then
        echo "STALLED $n ($age s without writing; ORCH_STALL_S=$stall): look at it; stop it, then resume it or say why not"
        brief_of "$n"; return 0
      fi
    done
    if [ $(( $(date +%s) - t0 )) -ge "$hb" ]; then
      echo "HEARTBEAT $(date +%H:%M): still running:$names; run wait again"
      for n in $names; do brief_of "$n"; done
      return 0
    fi
    sleep "$poll"
  done
}

progress() {
  local f=${1:?usage: orchestrate.sh progress <name|file.jsonl> [--final]}
  shift
  case "$f" in *.jsonl) ;; *) f="$ORCH_DIR/$f.jsonl";; esac
  python3 "$HERE/orchestrate-progress.py" "$f" "$@"
}

cmd=${1:-}
[ $# -gt 0 ] && shift
case "$cmd" in
  deny) deny "$(if [ $# -gt 0 ]; then (cd "$1" && pwd -P); else main_root "$PWD"; fi)";;
  worktree) worktree "$@";;
  launch) launch "$@";;
  wait) wait_children "$@";;
  resume) resume "$@";;
  stop) stop_child "$@";;
  _run) run_child "$@";;
  progress) progress "$@";;
  *) sed -n '2,/^set -euo/p' "$0" | grep '^#' | sed 's/^# \{0,1\}//'; [ -z "$cmd" ] || exit 2;;
esac

#!/usr/bin/env python3
"""Antigravity adapter: runs the harness hooks (the ones in `.claude/settings.json`) inside Antigravity.

Antigravity calls ONE command per event (`.agents/hooks.json`, written by `make antigravity`):
    python3 ../.claude/hooks/antigravity.py <SessionStart|PreInvocation|PreToolUse|PostToolUse|Stop>
with its own JSON on stdin (camelCase, tool arguments in PascalCase). This script
  1. translates that payload into the Claude Code one (`tool_name`, `tool_input`, `cwd`, `session_id`, `agent_type`),
  2. runs every hook that `.claude/settings.json` registers for the equivalent event (so a project's own hooks come along
     with no copy: Odoo's guard-aislamiento, odoo_lint…), unchanged,
  3. translates what they answer into what Antigravity understands, and prints ONE valid JSON.

Measured in agy 1.5.2 (memory/research/antigravity-hooks-medido.md), and why it is shaped like this:
  - the hook runs with cwd = `.agents/` (the folder of hooks.json), not the workspace root: the root is `workspacePaths[0]`;
  - a hook that exits non-zero, or prints something that is not JSON, BLOCKS the tool call (fails closed): this script never
    does either: any error becomes `allow` (the harness rule "a hook never breaks the flow") and goes to stderr;
  - empty stdout on PreToolUse counts as allow; PostToolUse cannot inject anything, so what lint says is queued and injected
    at the next PreInvocation; there is no UserPromptSubmit: PreInvocation number 0 carries `lastUserInput`;
  - a subagent's payload has no role. The parent names it (`invoke_subagent` → `TypeName`); this script writes
    `[[HARNESS_ROLE=<TypeName>]]` in front of the prompt (`overwrite`) and a child reads it back from the first lines of its
    own transcript. Any marker the model wrote itself is stripped first.
Hooks of other IDEs are not touched. Python 3.9 compatible (the macOS system one).
"""
import json
import os
import re
import subprocess
import sys
import tempfile

EDIT_NEW = {"write_file", "write_to_file"}
EDIT_IN_PLACE = {"edit_file", "replace_file_content", "multi_replace_file_content", "sed_file"}
SKIP = ("stamp.py",)  # reads a Claude transcript; undeclared provenance reads "unknown", never a guess
CHILD_SESSION_HOOKS = ("profile.py", "odoo_version.py")  # a subagent gets the profile and the version, not the inbox
MARK = re.compile(r"\[\[HARNESS_ROLE=[\w.-]+\]\]\s*")
ROLE_IN_TRANSCRIPT = re.compile(r"\[Message\] timestamp=\S+ sender=\S+ priority=\S+ content=\[\[HARNESS_ROLE=([\w.-]+)\]\]")


def say(text):
    sys.stderr.write(str(text).rstrip("\n") + "\n")


def root_of(ev):
    paths = ev.get("workspacePaths") or []
    if paths and os.path.isdir(paths[0]):
        return paths[0]
    return os.path.dirname(os.getcwd())  # the hook runs in <root>/.agents


def role_of(ev):
    """Role of a subagent conversation, '' for the main one. Trusts only the marker the parent's hook wrote in the message
    the system delivered to the child (source SYSTEM, `[Message] … sender=<parent> … content=[[HARNESS_ROLE=x]]`), in the
    first lines of its transcript: what the model itself writes is source MODEL and never counts."""
    try:
        with open(ev.get("transcriptPath") or "", encoding="utf-8", errors="replace") as f:
            for i, line in enumerate(f):
                try:
                    d = json.loads(line)
                except Exception:
                    d = {}
                if str(d.get("source", "")).startswith("SYSTEM"):
                    m = ROLE_IN_TRANSCRIPT.search(str(d.get("content", "")))
                    if m:
                        return m.group(1).lower()
                if i > 6:
                    break
    except Exception:
        pass
    return ""


def translate_tool(call):
    """Antigravity tool call → (Claude tool name, Claude tool_input)."""
    name = (call or {}).get("name") or ""
    a = (call or {}).get("args") or {}
    path = a.get("Path") or a.get("TargetFile") or a.get("AbsolutePath") or a.get("FilePath") or ""
    if name == "run_command":
        return "Bash", {"command": a.get("CommandLine") or "", "run_in_background": bool(a.get("RunPersistent"))}
    if name in EDIT_NEW:
        return "Write", {"file_path": path, "content": a.get("Content") or a.get("CodeContent") or ""}
    if name in EDIT_IN_PLACE:
        return "Edit", {"file_path": path}
    if name == "notebook_edit":
        return "NotebookEdit", {"notebook_path": path}
    if name == "invoke_subagent":
        return "Agent", {"prompt": a.get("Prompt") or "", "subagent_type": a.get("TypeName") or "",
                         "description": a.get("Role") or ""}
    return name, a


def settings_groups(root, event):
    """[(matcher, [hook, …])] registered for a Claude event in the project's settings.json."""
    path = os.path.join(root, ".claude", "settings.json")
    if not os.path.exists(path):  # a project without Claude hooks is legitimate: silent
        return []
    try:
        with open(path, encoding="utf-8") as f:
            groups = json.load(f).get("hooks", {}).get(event, [])
    except Exception as e:  # exists but unusable: no hooks run, and it is said
        say("antigravity.py: .claude/settings.json is unusable (%s), no hooks ran for %s" % (e.__class__.__name__, event))
        return []
    return [(g.get("matcher") or "", g.get("hooks") or []) for g in groups if isinstance(g, dict)]


def matching_hooks(root, event, tool_name):
    out = []
    for matcher, hooks in settings_groups(root, event):
        if event in ("PreToolUse", "PostToolUse") and matcher:
            try:
                if not re.fullmatch(matcher, tool_name):
                    continue
            except re.error:
                continue
        for h in hooks:
            cmd = h.get("command") if isinstance(h, dict) else None
            if cmd and not any(s in cmd for s in SKIP):
                out.append((cmd, int(h.get("timeout") or 30)))
    return out


def run_hook(root, cmd, payload, timeout):
    env = dict(os.environ)
    env["CLAUDE_PROJECT_DIR"] = root
    env["HARNESS_AGENT"] = "antigravity"
    try:
        p = subprocess.run(cmd, shell=True, input=json.dumps(payload), cwd=root, env=env, capture_output=True,
                           text=True, timeout=min(timeout, 55))
    except Exception as e:  # timeout, no shell: never blocks
        say("antigravity.py: hook failed to run (%s): %s" % (e.__class__.__name__, cmd))
        return {}
    if p.stderr.strip():
        say(p.stderr)
    if p.returncode != 0:  # a failed hook never decides (its stdout is not trusted), and it is not silent
        say("antigravity.py: a hook exited %d, ignored: %s" % (p.returncode, cmd))
        return {}
    try:
        d = json.loads(p.stdout) if p.stdout.strip() else {}
    except Exception:
        say("antigravity.py: a hook printed something that is not JSON, ignored: %s" % cmd)
        return {}
    if not isinstance(d, dict):
        say("antigravity.py: a hook printed JSON that is not an object, ignored: %s" % cmd)
        return {}
    return d


def parse(out):
    """Claude-format hook answer → (deny reason or None, context text or '', stop reason or '')."""
    spec = out.get("hookSpecificOutput") or {}
    deny = spec.get("permissionDecisionReason") or "blocked by a harness hook" if spec.get("permissionDecision") == "deny" else None
    ctx = spec.get("additionalContext") or ""
    stop = out.get("reason") or "" if out.get("decision") == "block" else ""
    return deny, ctx, stop


def pending_file(ev):
    return os.path.join(tempfile.gettempdir(), "harness-agy-pending-%s.json" % (ev.get("conversationId") or "none"))


def queue(ev, texts):
    texts = [t for t in texts if t]
    if not texts:
        return
    try:
        old = []
        if os.path.exists(pending_file(ev)):
            old = json.load(open(pending_file(ev), encoding="utf-8"))
        json.dump(old + texts, open(pending_file(ev), "w", encoding="utf-8"))
    except Exception as e:
        say("antigravity.py: could not queue a message: %s" % e)


def take_queue(ev):
    try:
        data = json.load(open(pending_file(ev), encoding="utf-8"))
        os.remove(pending_file(ev))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def inject(texts):
    texts = [t for t in texts if t]
    if not texts:
        return {}
    return {"injectSteps": [{"systemMessage": {"systemMessage": "\n\n".join(texts)}}]}


def base_payload(ev, root, event):
    return {"hook_event_name": event, "cwd": root, "session_id": ev.get("conversationId") or "nosession",
            "transcript_path": ev.get("transcriptPath") or "", "agent_type": role_of(ev)}


def handle(event, ev):
    root = root_of(ev)
    role = role_of(ev)
    if event == "SessionStart":
        payload = base_payload(ev, root, "SessionStart")
        payload["source"] = "startup"
        texts = []
        for cmd, to in matching_hooks(root, "SessionStart", ""):
            if role and not any(c in cmd for c in CHILD_SESSION_HOOKS):
                continue
            texts.append(parse(run_hook(root, cmd, payload, to))[1])
        return inject(texts)

    if event == "PreInvocation":
        texts = take_queue(ev)
        if ev.get("invocationNum") == 0 and ev.get("lastUserInput") and not role:
            payload = base_payload(ev, root, "UserPromptSubmit")
            payload["prompt"] = ev.get("lastUserInput")
            for cmd, to in matching_hooks(root, "UserPromptSubmit", ""):
                texts.append(parse(run_hook(root, cmd, payload, to))[1])
        return inject(texts)

    if event in ("PreToolUse", "PostToolUse"):
        tool, tin = translate_tool(ev.get("toolCall"))
        payload = base_payload(ev, root, event)
        payload.update({"tool_name": tool, "tool_input": tin})
        warns, result = [], {"decision": "allow"}
        for cmd, to in matching_hooks(root, event, tool):
            deny, ctx, _ = parse(run_hook(root, cmd, payload, to))
            if event == "PreToolUse" and deny:
                result = {"decision": "deny", "reason": deny}
                break
            warns.append(ctx)
        queue(ev, warns)
        if event == "PostToolUse":
            return {}
        if result["decision"] == "allow" and tool == "Agent":
            sub = tin.get("subagent_type") or ""
            if re.fullmatch(r"[\w.-]+", sub):
                prompt = MARK.sub("", ((ev.get("toolCall") or {}).get("args") or {}).get("Prompt") or "")
                result["overwrite"] = {"Prompt": "[[HARNESS_ROLE=%s]] %s" % (sub.lower(), prompt)}
        return result

    if event == "Stop":
        # only the main conversation, and only when nothing else is running: a subagent or a half-idle parent must not
        # be asked for a journal
        if role or not ev.get("fullyIdle"):
            return {}
        payload = base_payload(ev, root, "Stop")
        payload["stop_hook_active"] = False
        reasons = []
        for cmd, to in matching_hooks(root, "Stop", ""):
            stop = parse(run_hook(root, cmd, payload, to))[2]
            if stop:
                reasons.append(stop)
        return {"decision": "continue", "reason": "\n\n".join(reasons)} if reasons else {}
    return {}


def main():
    event = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        ev = json.load(sys.stdin)
        if not isinstance(ev, dict):
            ev = {}
    except Exception:
        say("antigravity.py: stdin is not valid JSON in %s, using an empty event" % event)
        ev = {}
    try:
        out = handle(event, ev)
    except Exception as e:  # never blocks: a broken adapter must not stop the agent
        say("antigravity.py: %s in %s: %s" % (e.__class__.__name__, event, e))
        out = {"decision": "allow"} if event == "PreToolUse" else {}
    if event == "PreToolUse" and "decision" not in out:
        out["decision"] = "allow"
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

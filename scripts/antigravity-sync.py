#!/usr/bin/env python3
"""Generates what Antigravity reads from what Claude Code already reads, so there is one source and no hand-kept copy.

  .agents/hooks.json        one command per event → .claude/hooks/antigravity.py (the adapter reads `.claude/settings.json`,
                            so a hook added there reaches Antigravity with no regeneration)
  .agents/agents/<name>.md  each `.claude/agents/<name>.md`: name, description, tools (translated), model; body = system prompt

Usage: antigravity-sync.py [--root DIR] [--check]
  --check writes nothing and exits 1 when a generated file is missing or stale (make doctor, CI).

Facts it relies on are in memory/research/antigravity-hooks-medido.md: the hook's cwd is `.agents/`, so the command says
`../.claude/hooks/...`; the `tools` line of an agent is translated name by name (an agent with no `tools` gets none: measured),
and the barrier of tester and implementer is the guard-tests hook, which sees the role.
"""
import json
import os
import re
import sys

EVENTS = ("SessionStart", "PreInvocation", "PreToolUse", "PostToolUse", "Stop")
HOOK_NAME = "harness"
MODEL = {"haiku": "flash"}  # Claude model alias → Antigravity's (`inherit`, `flash`, `pro`); anything else inherits
# Claude tool → Antigravity names, ONE per capability: read_file/view_file, write_file/write_to_file… are aliases of the same
# component and listing two of them makes the subagent fail to start («tool name conflict: multiple tools resolved with name
# "read_file"»); a name that is not in the registry fails too («unknown component: tool "grep"»: grep and glob do not
# exist); and an agent with NO `tools` gets none (measured: it had no shell). All measured with `agy` 1.5.2, 2026-11-07.
TOOLS = {
    "Read": ["view_file", "list_dir"],
    "Grep": ["grep_search"],
    "Glob": ["find_by_name"],
    "Edit": ["replace_file_content"],
    "Write": ["write_to_file"],
    "Bash": ["run_command", "command_status"],
}


def hooks_json():
    cfg = {}
    for ev in EVENTS:
        h = {"type": "command", "command": "python3 ../.claude/hooks/antigravity.py " + ev, "timeout": 60}
        cfg[ev] = [{"matcher": ".*", "hooks": [h]}] if ev in ("PreToolUse", "PostToolUse") else [h]
    return json.dumps({HOOK_NAME: cfg}, indent=2, ensure_ascii=False) + "\n"


def split(text):
    m = re.match(r"---\n(.*?)\n---\n?(.*)", text, re.S)
    if not m:
        return {}, text
    fm = {}
    for line in m.group(1).splitlines():
        k, sep, v = line.partition(":")
        if sep and re.fullmatch(r"[A-Za-z_-]+", k.strip()) and not line.startswith(" "):
            fm[k.strip()] = v.strip()
    return fm, m.group(2)


def tools_of(fm):
    """Antigravity tool names for the agent's Claude `tools:` line; a missing line or `*` means all of them."""
    raw = fm.get("tools", "").strip()
    names = [x.strip() for x in raw.split(",") if x.strip()] if raw and raw != "*" else list(TOOLS)
    out = []
    for n in names:
        for a in TOOLS.get(n, []):
            if a not in out:
                out.append(a)
    return out


def convert(text):
    fm, body = split(text)
    if not fm.get("name") or not fm.get("description"):
        return None
    desc = fm["description"].replace("\n", " ")
    model = MODEL.get(fm.get("model", "").lower(), "inherit")
    return "---\nname: %s\ndescription: %s\ntools: [%s]\nmodel: %s\n---\n%s" % (
        fm["name"], desc, ", ".join(tools_of(fm)), model, body.lstrip("\n"))


def wanted(root):
    files = {os.path.join(".agents", "hooks.json"): hooks_json()}
    src = os.path.join(root, ".claude", "agents")
    if os.path.isdir(src):
        for f in sorted(os.listdir(src)):
            if f.endswith(".md"):
                out = convert(open(os.path.join(src, f), encoding="utf-8").read())
                if out:
                    files[os.path.join(".agents", "agents", f)] = out
    return files


def main(argv):
    root, check = ".", False
    if "--root" in argv:
        root = argv[argv.index("--root") + 1]
    check = "--check" in argv
    bad = 0
    for rel, content in wanted(root).items():
        path = os.path.join(root, rel)
        cur = open(path, encoding="utf-8").read() if os.path.exists(path) else None
        if cur == content:
            print("ok      " + rel)
        elif check:
            print("STALE   " + rel + (" (missing)" if cur is None else ""))
            bad = 1
        else:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            open(path, "w", encoding="utf-8").write(content)
            print("written " + rel)
    return bad


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

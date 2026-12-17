#!/usr/bin/env python3
"""Antigravity's equivalent of `permissions.allow` in `.claude/settings.json`, so the person is not asked for what the project
already allows Claude to run. Antigravity keeps these rules OUTSIDE the repo (per machine), so this script translates and merges:

  IDE  ~/.gemini/config/config.json                 userSettings.globalPermissionGrants.allow   (seen written by the IDE itself)
  CLI  ~/.gemini/antigravity-cli/settings.json      permissions.allow                           (antigravity.google/docs/cli/permissions)

Translation (one source: `.claude/settings.json`): `Bash(git status *)` → `command(git status)`; `Bash(python3 scripts/*)` →
`command(regex:python3 scripts/.*)`; WebSearch, WebFetch and MCP entries have no known equivalent and are only listed.
Nothing is written without --apply; with it, the target file is backed up to <file>.bak and ONLY that key changes (merge, never
removes what the person already allowed). It never touches `permissionPreset`: Turbo («run all commands without restrictions»)
is the person's call, and the harness hooks are the guard that stays on in every preset (a denied tool call is the hook's).

Usage: antigravity-permisos.py [--root DIR] [--target ide|cli|both] [--file PATH] [--apply]
"""
import json
import os
import re
import sys

HOME = os.path.expanduser("~")
TARGETS = {
    "ide": (os.path.join(HOME, ".gemini", "config", "config.json"), ("userSettings", "globalPermissionGrants", "allow")),
    "cli": (os.path.join(HOME, ".gemini", "antigravity-cli", "settings.json"), ("permissions", "allow")),
}


def translate(entry):
    """Claude permission → Antigravity rule, or None when there is no known equivalent."""
    m = re.fullmatch(r"Bash\((.*)\)", entry.strip())
    if not m:
        return None
    cmd = m.group(1).strip()
    if cmd.endswith(" *"):
        return "command(%s)" % cmd[:-2].strip()
    if cmd.endswith("*"):  # `python3 scripts/*`: a path prefix, not a program: say it as the documented regex
        return "command(regex:%s.*)" % re.escape(cmd[:-1]).replace("\\ ", " ").replace("\\/", "/")
    return "command(%s)" % cmd


def wanted(root):
    try:
        allow = json.load(open(os.path.join(root, ".claude", "settings.json"), encoding="utf-8"))["permissions"]["allow"]
    except Exception as e:
        sys.exit("cannot read .claude/settings.json permissions.allow: %s" % e)
    rules, skipped = [], []
    for a in allow:
        t = translate(a)
        if t and t not in rules:
            rules.append(t)
        elif not t:
            skipped.append(a)
    return rules, skipped


def get_path(d, keys):
    for k in keys:
        d = d.get(k) if isinstance(d, dict) else None
    return d if isinstance(d, list) else []


def set_path(d, keys, value):
    for k in keys[:-1]:
        d = d.setdefault(k, {})
    d[keys[-1]] = value


def main(argv):
    root = argv[argv.index("--root") + 1] if "--root" in argv else "."
    which = argv[argv.index("--target") + 1] if "--target" in argv else "ide"
    apply_ = "--apply" in argv
    rules, skipped = wanted(root)
    names = ["ide", "cli"] if which == "both" else [which]
    for n in names:
        path, keys = TARGETS[n]
        if "--file" in argv:
            path = argv[argv.index("--file") + 1]
        cfg = {}
        if os.path.exists(path):
            try:
                cfg = json.load(open(path, encoding="utf-8"))
            except Exception as e:
                print("%s: %s is not valid JSON (%s): left untouched" % (n, path, e))
                continue
        have = get_path(cfg, keys)
        new = [r for r in rules if r not in have]
        print("%s  %s" % (n, path))
        print("  already there: %d · to add: %d" % (len(rules) - len(new), len(new)))
        for r in new:
            print("  + " + r)
        if not apply_:
            continue
        if not new:
            print("  nothing to write")
            continue
        if os.path.exists(path):
            open(path + ".bak", "w", encoding="utf-8").write(open(path, encoding="utf-8").read())
        os.makedirs(os.path.dirname(path), exist_ok=True)
        set_path(cfg, keys, have + new)
        open(path, "w", encoding="utf-8").write(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n")
        print("  written (backup %s.bak)" % os.path.basename(path))
    if skipped:
        print("no known Antigravity equivalent, not translated: " + ", ".join(skipped))
    if not apply_:
        print("dry run: nothing written. Add APPLY=1 (make antigravity-permisos APPLY=1) to write.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

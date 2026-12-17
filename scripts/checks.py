#!/usr/bin/env python3
"""`make checks`: run every change's reproducible check with the argument it declares, and give one total (C-22).

Born from measured runs (Saúl Pérez, 2026-11-02): C-10, C-12 and C-13 take `<hooks-dir>` and the rest the repo root, and
children and the orchestrator ran them with the wrong one several times, even reporting failures that were not there.

Finds `<changes_dir>/*/check.sh` and `<changes_dir>/_archive/*/check.sh` (`openspec/changes/` and its `archive/` under engine
openspec). Each
check declares its argument on its `Usage:` line, in its first 15 lines:
  # Usage: check.sh <hooks-dir>          → <root>/.claude/hooks
  # Usage: check.sh <harness root>       → <root>   (also `[<harness-root>]`, `<root>`, `<raíz>`; `Uso:` works too)
A check without that line is not run: it is named «declares no argument» and counts as failed.
Each check runs with bash from the repo root; its lines that START with `ok` or `WRONG` are counted, and it passes only with
exit 0 and no WRONG. A check that cannot run (exit 2, e.g. C-13 without node) fails: truly green allows no skip.
Exit 0 all pass · 1 any failed. Usage:
  python3 scripts/checks.py [--root R] [--list] [--only SUBSTRING]
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

USAGE = re.compile(r"\b(?:Usage|Uso):\s*(?:bash\s+)?(?:\S*/)?check\.sh\s+([<\[][^>\]]*[>\]])", re.I)


def changes_dirs(root):
    try:
        with open(os.path.join(root, "harness.json"), encoding="utf-8") as f:
            cfg = json.load(f)
    except Exception:
        cfg = {}
    cfg = cfg if isinstance(cfg, dict) else {}
    if cfg.get("engine") == "openspec":  # OpenSpec archives into changes/archive/<date>-<id>/ (scripts/board.py)
        return [os.path.join(root, "openspec", "changes"), os.path.join(root, "openspec", "changes", "archive")]
    base = (cfg.get("changes_dir") or "changes").strip("/")
    return [os.path.join(root, base), os.path.join(root, base, "_archive")]


def find(root):
    out = []
    for d in changes_dirs(root):
        try:
            names = sorted(os.listdir(d))
        except OSError:
            continue
        for n in names:
            p = os.path.join(d, n, "check.sh")
            if n not in ("_archive", "archive") and os.path.isfile(p):
                out.append((n, p))
    return out


def argument(path):
    """'hooks' | 'root' | None, from the check's Usage line."""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            head = [next(f, "") for _ in range(15)]
    except OSError:
        return None
    for line in head:
        m = USAGE.search(line)
        if m:
            what = m.group(1).lower()
            if "hook" in what:
                return "hooks"
            if any(w in what for w in ("root", "raíz", "raiz", "repo")):
                return "root"
            return None
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=".")
    ap.add_argument("--list", action="store_true", help="print each check and its argument, run nothing")
    ap.add_argument("--only", default="", help="run only the checks whose folder name contains this")
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    checks = [(n, p) for n, p in find(root) if a.only in n]
    width = max([len(n) for n, _ in checks] + [20])
    if a.list:
        for n, p in checks:
            arg = argument(p)
            print("%-*s %s" % (width, n, {"hooks": ".claude/hooks", "root": "."}.get(arg, "declares no argument")))
        return 0
    total_ok = total_wrong = failed = 0
    for n, p in checks:
        arg = argument(p)
        if arg is None:
            failed += 1
            print("FAIL  %-*s declares no argument: add «# Usage: check.sh <harness root>» or «<hooks-dir>» in its first "
                  "lines" % (width, n))
            continue
        target = os.path.join(root, ".claude", "hooks") if arg == "hooks" else root
        t0 = time.time()
        try:
            r = subprocess.run(["bash", p, target], cwd=root, capture_output=True, text=True, errors="replace")
            text, rc = r.stdout + r.stderr, r.returncode
        except OSError as e:
            text, rc = str(e), 127
        lines = text.splitlines()
        ok = sum(1 for line in lines if re.match(r"ok\b", line))
        wrong = [line for line in lines if line.startswith("WRONG")]
        total_ok, total_wrong = total_ok + ok, total_wrong + len(wrong)
        good = rc == 0 and not wrong
        failed += not good
        print("%s  %-*s %4d ok · %d WRONG · rc %d · %d s" % ("PASS" if good else "FAIL", width, n, ok, len(wrong), rc,
                                                           round(time.time() - t0)))
        if not good:
            for line in (wrong or [x for x in lines if x.strip()][-3:])[:5]:
                print("        " + line[:160])
    print("%d checks · %d ok · %d WRONG · %d failed" % (len(checks), total_ok, total_wrong, failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

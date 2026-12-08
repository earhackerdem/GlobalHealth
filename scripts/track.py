#!/usr/bin/env python3
"""The project's lane (C-21): `harness.json → track: mvp | quality`, what each lane changes, whether the project is ready for it,
and the switch between them, recorded in product/track.md. docs/tracks.md has the why.

  status   the lane, each gate's state in it, the last switch and the open MVP debt (exit 1: an invalid track)
  check    is the project ready for its lane? mvp: a PRD with stories, criteria and NFRs, an approved mock unchanged since
           its approval (mock-primero), a fresh design prompt;
           quality: the PRD, an NFR budget, harness.json → tests, branch_flow with its checks (C-20); both: the ledger agrees
           with harness.json. Open MVP debt is a warning. Exit 0 ready · 1 problems
  set      --to mvp | quality. mvp → quality is the MVP gate and needs --approved-by: a person's name, given by them for this
           approval (through make, APPROVED_BY counts only on its command line); it writes branch_flow when absent (unless
           --no-flow <reason>) and product/debt.md. quality → mvp is refused. Exit 0 · 1 refused
Usage: python3 scripts/track.py [--root DIR] status | check | set --to <lane> [--approved-by NAME] [--no-flow REASON]
"""
import argparse
import datetime
import glob
import importlib.util
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), ".claude", "hooks"))
import _config  # noqa: E402
import _track  # noqa: E402

STORY_AC = re.compile(r"^\s*(?:(?:[-*+]|\d+[.)])\s+)?(?:\*\*|#{1,6}\s+)AC(\d+)\b", re.M)
LEDGER_HEAD = ("# Track — the lane this project runs in\n\n"
               "Written by `make track` (scripts/track.py), one row per switch; not edited by hand. The lanes: docs/tracks.md.\n\n"
               "| Date | From | To | Approved by | At commit | Note |\n|---|---|---|---|---|---|\n")
DEBT_HEAD = ("# MVP debt — what the MVP lane deferred\n\n"
             "Recorded by `make track TO=quality` at the MVP gate. A row is paid by a quality change that writes what it owes (its "
             "tests red → green, the break categories of its validation.md); that change sets its status to `paid by <change>`.\n\n"
             "| Change | Criteria | Owed | Status |\n|---|---|---|---|\n")
OWED = "tests red → green per criterion; validation's six break categories"


def mock_feedback():
    spec = importlib.util.spec_from_file_location("mock_feedback", os.path.join(HERE, "mock-feedback.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def design_prompt():
    spec = importlib.util.spec_from_file_location("design_prompt", os.path.join(HERE, "design-prompt.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def git(root, *args):
    try:
        r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=10)
        return r.returncode, r.stdout.strip()
    except Exception:
        return 1, ""


def load(root):
    """(raw harness.json, problem text or '')."""
    try:
        return _track.raw_config(root), ""
    except (ValueError, OSError) as e:
        return None, "harness.json is not valid JSON (%s)" % e


def esc(s):
    return re.sub(r"[\r\n\v\f\x85  ]+", " ", (s or "")).replace("|", "\\|").strip()


def status(root):
    raw, bad = load(root)
    if bad:
        print("✗ " + bad); return 1
    bad = _track.problem(raw)
    if bad:
        print("✗ " + bad); return 1
    lane = _track.lane_of(raw)
    if not lane:
        print("Track: none — no lane: everything as before 0.5.0. To pick one: make track TO=mvp (fast, tests deferred on "
              "purpose until a person approves the MVP) or TO=quality (full cycle). docs/tracks.md")
        return 0
    print("Track: %s (harness.json → track)" % lane)
    col = 1 if lane == "mvp" else 2
    for g in _track.GATES:
        print("  - %s: %s" % (g[0], g[col]))
    rows = _track.ledger(root)
    if rows:
        r = rows[-1]
        print("Last switch: %s · %s → %s%s · product/track.md" % (r["date"], r["from"], r["to"],
                                                               " · approved by " + r["by"] if r["by"] not in ("", "—") else ""))
    else:
        print("No switch recorded in product/track.md: record this lane with make track TO=%s" % lane)
    n = sum(1 for v in _track.debt(root).values() if v == "open")
    if n:
        print("MVP debt: %d row(s) open in product/debt.md" % n)
    if lane == "mvp":
        print("The MVP gate (a person's, never delegated): make track TO=quality APPROVED_BY=\"<name>\"")
    return 0


def prd_problems(root):
    path = os.path.join(root, "product", "prd.md")
    if not os.path.isfile(path):
        return ["no product/prd.md: the lane starts from a PRD with stories, criteria and NFRs (/product-prd)"]
    dp = design_prompt()
    try:
        prd = dp.parse_prd(open(path, encoding="utf-8-sig").read())
    except (OSError, ValueError) as e:
        return ["product/prd.md cannot be read as UTF-8 text (%s)" % e]
    out = []
    if not dp.stories(prd):
        out.append("product/prd.md has no stories (lines «- US-01 As a …» under an epic)")
    for s in dp.stories(prd):
        if dp.PLACEHOLDER.search(s["text"]):
            out.append("product/prd.md: %s is still a template placeholder (%s)" % (s["id"], dp.PLACEHOLDER.search(s["text"]).group(0)))
        if not s["acs"]:
            out.append("product/prd.md: %s has no acceptance criterion (indented «- AC1 — <title>: Given …, When …, Then …»)"
                       % s["id"])
        for ac_id, text in s["acs"]:
            if dp.PLACEHOLDER.search(text):
                out.append("product/prd.md: %s %s is still a template placeholder (%s)"
                           % (s["id"], ac_id, dp.PLACEHOLDER.search(text).group(0)))
            elif not dp.complete(text):
                out.append("product/prd.md: %s %s is not Given/When/Then (Dado/Cuando/Entonces)" % (s["id"], ac_id))
    if not prd["nfrs"]:
        out.append("product/prd.md has no non-functional requirement (an NFR-### row)")
    return out


def check(root):
    raw, bad = load(root)
    if bad:
        print("✗ " + bad); return 1
    bad = _track.problem(raw)
    if bad:
        print("✗ " + bad); return 1
    lane = _track.lane_of(raw)
    if not lane:
        print("track-check: no lane (harness.json → track): nothing to check"); return 0
    problems, warnings = [], []
    rows = _track.ledger(root)
    if not rows:
        problems.append("no row in product/track.md for the lane «%s»: record it with make track TO=%s" % (lane, lane))
    elif rows[-1]["to"] != lane:
        problems.append("harness.json → track says %s but product/track.md's last switch says %s: a lane switch goes through "
                        "make track TO=… (mvp → quality needs APPROVED_BY, a person's)" % (lane, rows[-1]["to"]))
    problems += prd_problems(root)
    if lane == "mvp":
        if not glob.glob(os.path.join(root, "product", "prototipos", "*.html")):
            problems.append("no mock in product/prototipos/ (a committed HTML page: /product-discovery step 6, or a Claude "
                            "Artifact built from make design-prompt and saved there)")
        vigentes, vencidas = mock_feedback().aprobaciones(root)
        for slug, reg in vencidas:
            problems.append("mock %s changed since its approval (%s): show it again with make mock-feedback FILE=… and, once "
                            "the person approves, make mock-aprobar FILE=… APROBADO_POR=…" % (slug, os.path.relpath(reg, root)))
        if not vigentes and not vencidas:
            problems.append("no approved mock in product/prototipos/: build waits for a person's approval of the mock "
                            "(make mock-feedback FILE=…, then make mock-aprobar FILE=… APROBADO_POR=…; docs/tracks.md)")
        prompt = os.path.join(root, "product", "design-prompt.md")
        if not os.path.isfile(prompt):
            problems.append("no product/design-prompt.md: run make design-prompt")
        else:
            dp = design_prompt()
            written = dp.read(prompt) or ""
            src = dp.source_of(written) or "product/prd.md"  # the PRD it was made from (`make design-prompt PRD=…`)
            src_path = src if os.path.isabs(src) else os.path.join(root, src)
            text, _, _ = dp.generate(root, src_path) if os.path.isfile(src_path) else (None, [], [])
            if text is None:
                problems.append("product/design-prompt.md was made from %s, which is gone: run make design-prompt" % src)
            elif written != text:
                problems.append("product/design-prompt.md is stale (%s changed since): run make design-prompt" % src)
    else:
        tb = os.path.join(root, "product", "technical-brief.md")
        budget = []
        if os.path.isfile(tb):
            for line in open(tb, encoding="utf-8-sig"):
                c = _track.cells(line)
                if len(c) >= 3 and c[0].startswith("NFR-") and c[2] and not (c[2].startswith("<") and c[2].endswith(">")):
                    budget.append(c[0])
        if not budget:
            problems.append("no NFR budget in product/technical-brief.md (a row «| NFR-001 | <attribute> | <stimulus → response "
                            "→ measure> |»; /product-tech-brief)")
        if not [t for t in (raw.get("tests") or []) if isinstance(t, str) and t.strip()]:
            problems.append("harness.json → tests is empty: the quality lane runs red before green (make tdd-check) and the "
                            "tester/implementer barrier over those paths")
        flow = raw.get("branch_flow")
        if flow is None:
            problems.append("no branch_flow in harness.json: the quality lane runs dev → staging → main (C-20, "
                            "docs/branch-flow.md); NO_FLOW was the way to skip it at the switch")
        elif _config.flow_problems(flow):
            problems += _config.flow_problems(flow)
        elif "checks" not in flow:
            problems.append("branch_flow has no checks: declare the commands that run your suites before staging "
                            "([] declares none; make promote TO=staging refuses until then)")
        owed = _track.open_debt(root)
        if owed:
            warnings.append("%d MVP debt row(s) open in product/debt.md: %s; each is paid by a change that writes its tests"
                            % (len(owed), ", ".join(owed)))
    for p in problems:
        print("✗ " + p)
    for w in warnings:
        print("⚠ " + w)
    if problems:
        print("track-check: NOT ready for the %s lane — %d problem(s)" % (lane, len(problems)))
        return 1
    print("track-check: %s lane ready" % lane)
    return 0


def default_branch(root):
    code, out = git(root, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    if code == 0 and out.startswith("origin/"):
        return out[len("origin/"):]
    for b in ("main", "master"):
        if git(root, "rev-parse", "--verify", "-q", "refs/heads/" + b)[0] == 0:
            return b
    return "main"


def stamped(root, raw):
    """Change folders whose story says **Track:** mvp, with their criteria: [(relative folder, "AC1, AC2")]."""
    changes = (raw.get("changes_dir") or "changes").strip("/")
    out = []
    for story in sorted(glob.glob(os.path.join(root, changes, "*", "story.md")) +
                        glob.glob(os.path.join(root, changes, "_archive", "*", "story.md"))):
        folder = os.path.dirname(story)
        if _track.stamp(folder) != "mvp":
            continue
        acs = sorted({int(n) for n in STORY_AC.findall(open(story, encoding="utf-8-sig").read())})
        out.append((os.path.relpath(folder, root).replace(os.sep, "/"), ", ".join("AC%d" % n for n in acs) or "—"))
    return out


def write_json(root, raw):
    with open(os.path.join(root, "harness.json"), "w", encoding="utf-8") as f:
        json.dump(raw, f, indent=2, ensure_ascii=False)
        f.write("\n")


def append(path, head, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    new = not os.path.isfile(path)
    glued = not new and os.path.getsize(path) and not open(path, "rb").read().endswith(b"\n")
    with open(path, "a", encoding="utf-8") as f:
        if new:
            f.write(head)
        elif glued:  # a file saved without its final newline: the row must not join the last one
            f.write("\n")
        for r in rows:
            f.write("| " + " | ".join(r) + " |\n")


def set_lane(root, to, by, no_flow):
    to = (to or "").strip().lower()
    if to not in _track.LANES:
        print("✗ TO must be mvp or quality (got «%s»)" % to); return 1
    if not os.path.isfile(os.path.join(root, "harness.json")):
        print("✗ no harness.json at %s" % root); return 1
    raw, bad = load(root)
    if bad:
        print("✗ " + bad); return 1
    lane = _track.lane_of(raw)
    rows = _track.ledger(root)
    recorded = _track.recorded(root)
    if recorded == "unknown":
        print("✗ product/track.md's last row switches to «%s», which is not a lane: fix the ledger by hand (its PR shows it), "
              "then run make track again" % esc(rows[-1]["to"])); return 1
    current = recorded or lane or "none"
    if current == to and recorded == to:
        if lane != to:
            raw["track"] = to; write_json(root, raw)
            print("harness.json → track put back to %s, as product/track.md records" % to); return 0
        print("already %s (product/track.md, %s): nothing changed" % (to, rows[-1]["date"])); return 0
    if current == "quality" and to == "mvp":
        print("✗ quality → mvp is refused: relaxing a quality project's test gates is a decision (memory/decisions/) and a "
              "hand edit with its why, not a lane switch"); return 1
    who = (by or "").strip()
    note = []
    if current == "mvp" and to == "quality":
        if not re.search(r"\w", who):  # «—», «- -», a zero-width space: no name at all
            print("✗ «MVP approved» is a person's gate. The person who approved the MVP runs, or gives you their name for this "
                  "approval: make track TO=quality APPROVED_BY=\"<their name>\". An agent never writes a name nobody gave, "
                  "not even under /epe-autopilot (APPROVED_BY counts only on make's command line)"); return 1
        if (no_flow or "").strip():
            note.append("no branch_flow: " + no_flow.strip())
        elif "branch_flow" in raw:
            note.append("branch_flow kept")
        else:
            raw["branch_flow"] = {"dev": "dev", "staging": "staging", "main": default_branch(root)}
            bad = _config.flow_problems(raw["branch_flow"])
            if bad:  # nothing is written: a flow make flow would refuse is no flow
                print("✗ %s (your default branch is «%s»). Write branch_flow in harness.json with your branch names "
                      "(docs/branch-flow.md), or pass NO_FLOW=\"<reason>\", then run this again"
                      % ("; ".join(bad), raw["branch_flow"]["main"])); return 1
            note.append("branch_flow added (dev, staging, %s; no checks yet)" % raw["branch_flow"]["main"])
    elif current == to:
        note.append("lane chosen by hand in harness.json, recorded")
    raw["track"] = to
    write_json(root, raw)
    code, sha = git(root, "rev-parse", "--short=7", "HEAD")
    at = sha if code == 0 and sha else "no commit"
    frm = "none" if current == to else current
    append(os.path.join(root, "product", "track.md"), LEDGER_HEAD,
           [[datetime.date.today().isoformat(), frm, to, esc(who) or "—", at, esc("; ".join(note))]])
    print("Track: %s → %s, recorded in product/track.md%s" % (frm, to, " (approved by %s)" % who if who else ""))
    if frm == "mvp" and to == "quality":
        listed = _track.debt(root)
        owed = [r for r in stamped(root, raw) if os.path.basename(r[0]) not in listed]
        if owed:
            append(os.path.join(root, "product", "debt.md"), DEBT_HEAD, [[f, acs, OWED, "open"] for f, acs in owed])
        print("MVP debt: %d change(s) listed in product/debt.md; each is paid by a change that writes its tests" % len(owed))
        flow = raw.get("branch_flow")
        if isinstance(flow, dict) and not (no_flow or "").strip():
            print("Next, by a person or with their go-ahead (nothing was created or pushed):\n"
                  "  git branch %s %s && git branch %s %s && git push origin %s %s\n"
                  "  declare branch_flow.checks in harness.json (the commands that run your suites); make track-check"
                  % (flow.get("dev"), flow.get("main"), flow.get("staging"), flow.get("main"), flow.get("dev"),
                     flow.get("staging")))
        print("Commit harness.json and product/ on a branch and open its PR: the switch is reviewed like any change.")
    return 0


def main():
    ap = argparse.ArgumentParser(description="The project's lane: harness.json → track (mvp | quality)")
    ap.add_argument("--root", default=None)
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("status"); sub.add_parser("check")
    s = sub.add_parser("set")
    s.add_argument("--to", required=True)
    s.add_argument("--approved-by", default="")
    s.add_argument("--no-flow", default="")
    a = ap.parse_args()
    root = os.path.abspath(a.root) if a.root else _track.top(os.getcwd())  # this worktree's files: the switch is its branch's
    if a.cmd == "check":
        return check(root)
    if a.cmd == "set":
        return set_lane(root, a.to, a.approved_by, a.no_flow)
    return status(root)


if __name__ == "__main__":
    sys.exit(main())

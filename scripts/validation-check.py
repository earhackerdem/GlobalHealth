#!/usr/bin/env python3
"""The agent runs validation.md before the human gets it: a gate that only reads files (and git, when there is one).

Reads <change>/validation.md (default: the folder in .epe/active) and checks:
- `## Setup`: the commands that start the system (a fenced block, or `Commands: none — <reason>`), `Ready when:`, `Run:`,
  `Fixture:` and `Masking:` (each a value or `none — <reason>`);
- every criterion of story.md (`**AC<n>` or `# AC<n>`) has its `### AC<n>` section with a cases table
  `Case | Technique | Attempt | Expected (from the criterion) | Agent result | Evidence`, ids `AC<n>.<m>`, one `happy` case,
  and each of the six categories (boundary, invalid, zero-many, interruption, permission, dependency) either a case or a
  `Not applicable: <category> — <reason>` (`all — <reason>` excuses the six);
- with --stage ready (default), also: each case `PASS` | `FIXED <ref>` | `ESCALATED <ref>`, `PASS`/`FIXED` with evidence whose
  paths exist, and an `Expected` equal to the one first committed for that case unless it says `(revised: <reason>)`.
In the mvp lane (harness.json → track), for a change whose story says `**Track:** mvp`, the six categories are listed as deferred
instead of refused (the happy case and the results stay required; C-21, .claude/hooks/_track.py).
What it cannot check: that the agent really ran the case. It proves a result and its artifact exist, and that the expectation
predates the result. docs/validation.md has the method.
Exit 0 ready · 1 problems · 2 no change folder or no validation.md. Usage:
  python3 scripts/validation-check.py [--stage cases|ready] [CHANGE_DIR]
"""
import argparse
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".claude", "hooks"))
try:
    import _track  # noqa: E402
except Exception:
    _track = None

CATEGORIES = ("boundary", "invalid", "zero-many", "interruption", "permission", "dependency")
ALIASES = {"concurrency": "interruption"}
COLUMNS = ("case", "technique", "attempt", "expected", "agent", "evidence")
SEP = r"(?:—|–|--|-|:)"
NA = re.compile(r"^\s*[-*]?\s*\**not applicable:?\**\s*(.*)$", re.I)
NA_ITEM = re.compile(r"^\s*([a-z][a-z-]*)\s*(?:" + SEP + r"\s*(.*))?$", re.I)
REMOVED = re.compile(r"^\s*[-*]?\s*\**removed:?\**\s*(AC\d+\.\d+)\s*" + SEP + r"?\s*(.*)$", re.I)
REVISED = re.compile(r"\(revised:\s*([^)]*)\)", re.I)
STORY_AC = re.compile(r"^\s*(?:(?:[-*+]|\d+[.)])\s+)?(?:\*\*|#{1,6}\s+)AC(\d+)\b", re.M)
HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
NOT_A_REASON = ("n/a", "na", "n.a", "tbd", "todo", "-", "—", "?", "not applicable", "x")
FENCE = re.compile(r"^\s*(```|~~~)")
VERIFIABLE = re.compile(r"\d|«[^»]+»|\"[^\"]+\"|“[^”]+”|`[^`]+`|\*\*[^*]+\*\*|(?:^|\s)/[\w.-]+")  # a number, quoted or
# code or **bold** text, a path


def clean(cell):
    return cell.strip().strip("*").strip()


def placeholder(cell):
    c = cell.strip().strip("`").strip()
    return c.startswith("<") and c.endswith(">") or c.upper() in ("TODO", "TBD", "<>")


def key(text):
    m = re.match(r"[a-z][a-z-]*", text.strip().strip("`*").strip().lower())
    k = m.group(0).rstrip("-") if m else ""
    return ALIASES.get(k, k)


def split_row(line):
    cells = re.split(r"(?<!\\)\|", line.strip())
    return [c.strip() for c in cells[1:-1]] if line.strip().endswith("|") else [c.strip() for c in cells[1:]]


def sections(lines):
    """[(level, title, start, end)] for every heading; end is the next heading of the same or a higher level."""
    heads = [(i, len(m.group(1)), m.group(2).strip()) for i, m in ((i, HEADING.match(l)) for i, l in enumerate(lines)) if m]
    out = []
    for n, (i, level, title) in enumerate(heads):
        end = next((j for j, lv, _ in heads[n + 1:] if lv <= level), len(lines))
        out.append((level, title, i + 1, end))
    return out


def unfenced(lines):
    """The same lines with the inside of ``` fences blanked, so a command never reads as a `Run:` line or a heading."""
    out, inside = [], False
    for l in lines:
        if FENCE.match(l):
            inside = not inside
            out.append("")
        else:
            out.append("" if inside else l)
    return out


def parse(text):
    """{'setup': (lines) or None, 'acs': {n: {'cases': [...], 'na': {...}, 'bad_na': [...], 'tables': bool, 'header': bool}}}"""
    text = re.sub(r"<!--.*?-->", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)  # what the human never sees
    raw = text.splitlines()
    lines = unfenced(raw)
    doc = {"setup": None, "acs": {}, "order": [], "removed": {}}
    for l in lines:
        m = REMOVED.match(l)
        if m:
            doc["removed"][m.group(1)] = m.group(2).strip()
    for level, title, start, end in sections(lines):
        if level in (2, 3) and re.match(r"setup\b", title, re.I):
            doc["setup"] = (raw[start:end], lines[start:end])
        m = re.match(r"AC(\d+)(?![.\d])", title)
        if not m or level < 2:
            continue
        n = int(m.group(1))
        ac = doc["acs"].setdefault(n, {"cases": [], "na": {}, "bad_na": [], "header_problem": None})
        doc["order"].append(n)
        body = lines[start:end]
        i = 0
        while i < len(body):
            line = body[i]
            if line.strip().startswith("|") and i + 1 < len(body) and re.match(r"^\s*\|[\s:|-]+\|?\s*$", body[i + 1]):
                header = [clean(c).lower() for c in split_row(line)]
                cols = {}
                for want in COLUMNS:
                    hit = [x for x, h in enumerate(header) if h.startswith(want)]
                    if hit:
                        cols[want] = hit[0]
                i += 2
                rows = []
                while i < len(body) and body[i].strip().startswith("|"):
                    rows.append(split_row(body[i]))
                    i += 1
                if "case" not in cols:
                    continue  # some other table
                missing = [c for c in COLUMNS if c not in cols]
                if missing:
                    ac["header_problem"] = missing
                    continue
                for r in rows:
                    get = lambda c: r[cols[c]] if cols[c] < len(r) else ""
                    ac["cases"].append({k: get(k) for k in COLUMNS})
                continue
            m = NA.match(line)
            if m:
                text_na = m.group(1)
                j = i + 1
                while j < len(body) and body[j].strip() and not re.match(r"^\s*(\||#|[-*]\s|\d+\.\s)", body[j]) \
                        and not NA.match(body[j]):
                    text_na += " " + body[j].strip()
                    j += 1
                items = []  # a «;» starts a new item only before «<word> —» (or a lone word); otherwise the reason goes on
                for seg in [x for x in text_na.replace("`", "").replace("*", "").split(";") if x.strip()]:
                    im = NA_ITEM.match(seg)
                    if im or not items:
                        items.append([im.group(1).lower() if im else seg.strip(), (im.group(2) or "") if im else ""])
                    else:
                        items[-1][1] += ";" + seg
                for cat, reason in items:
                    cat = ALIASES.get(cat, cat)
                    reason = reason.strip().rstrip(".")
                    if cat != "all" and cat not in CATEGORIES:
                        ac["bad_na"].append("unknown category «%s» in «Not applicable» (use %s, or all)" % (cat, ", ".join(CATEGORIES)))
                    elif not reason or reason.lower() in NOT_A_REASON:
                        ac["bad_na"].append("%s — «Not applicable» without a reason: say why it does not apply" % cat)
                    else:
                        ac["na"][cat] = reason
                i = j
                continue
            i += 1
    return doc


def result_of(cell):
    c = clean(cell).replace("`", "").strip()
    if not c or c in ("-", "—") or c.lower().startswith("pending"):
        return "pending", ""
    word, _, rest = c.partition(" ")
    return word.upper(), rest.strip()


def evidence_paths(cell):
    """The files an evidence cell names: link targets, and words whose last segment has an extension
    (`validation/AC1.2.png`, `out.txt:3`, `test_x.py::test_y`); `3/3` or `/web/call_kw` are output, not files."""
    links = re.findall(r"\]\(([^)\s]+)\)", cell)
    rest = re.sub(r"!?\[[^\]]*\]\([^)]*\)", " ", cell)
    tokens = [t.strip("`*()<>«»\"'") for t in re.split(r"[\s,;·]+", rest)]
    paths = links + [t for t in tokens if t and not re.match(r"^[a-z]+://", t)
                     and re.search(r"\.[A-Za-z][A-Za-z0-9]{0,4}(#.*|:\d+|::.*)?$", t.rstrip("."))]
    out = []
    for p in paths:
        p = re.sub(r"(::.*|:\d+)$", "", p.split("#", 1)[0].rstrip("."))
        if p and not re.match(r"^[a-z]+://", p):
            out.append(p)
    return out


def git(cwd, *args):
    try:
        r = subprocess.run(["git", "-c", "core.quotepath=off", *args], cwd=cwd, capture_output=True, text=True)
    except OSError:
        return 127, ""
    return r.returncode, r.stdout


def repo_top(folder):
    """(top, None), or (None, why the git checks are skipped)."""
    code, top = git(folder, "rev-parse", "--show-toplevel")
    if code == 127:
        return None, "git is not available: the git checks (Expected drift, deleted cases, ignored evidence) are skipped"
    if code != 0:
        return None, "not in a git repository: the check that Expected did not change after it was committed is skipped"
    return top.strip(), None


def first_committed(path):
    """{case id: (expected, result)} as each case first appeared in git, or a string saying why it cannot be known.
    The history is every validation.md of a folder with this change's slug, so an archive (a rename, even one git does
    not see as such because the same commit rewrote the file) keeps its past."""
    folder = os.path.dirname(os.path.abspath(path))
    top, why = repo_top(folder)
    if why:
        return why
    rel = os.path.relpath(os.path.realpath(path), os.path.realpath(top))
    if git(top, "ls-files", "--error-unmatch", "--", rel)[0] != 0:
        return "validation.md is not tracked by git yet: the check that Expected did not change after it was committed is skipped"
    slug = os.path.basename(os.path.dirname(rel))
    code, out = git(top, "log", "--format=%x00%H", "--name-only", "--", ":(glob)**/%s/validation.md" % slug)
    commits = []
    for chunk in out.split("\x00")[1:]:
        parts = [p.strip() for p in chunk.splitlines() if p.strip()]
        commits.extend((parts[0], name) for name in parts[1:])
    seen = {}
    for sha, name in reversed(commits):
        code, text = git(top, "show", "%s:%s" % (sha, name))
        if code != 0:
            continue
        for ac in parse(text)["acs"].values():
            for c in ac["cases"]:
                cid = clean(c["case"])
                if cid and cid not in seen:
                    seen[cid] = (c["expected"], result_of(c["agent"])[0])
    return seen


def norm(text):
    return re.sub(r"\s+", " ", REVISED.sub("", text)).strip()


def check(folder, stage):
    problems, notes, warnings = [], [], []
    path = os.path.join(folder, "validation.md")
    with open(path, encoding="utf-8-sig") as f:
        doc = parse(f.read())

    if doc["setup"] is None:
        problems.append("## Setup: missing. Write the commands that start the system, a «Ready when:» line and a «Run:» line")
    else:
        raw, plain = doc["setup"]
        fenced, inside = [], False
        for l in raw:
            if FENCE.match(l):
                inside = not inside
            elif inside and l.strip() and not l.strip().startswith("#"):
                fenced.append(l.strip())
        none = [re.match(r"^\s*[-*]?\s*\**commands:?\**\s*none\s*" + SEP + r"?\s*(.*)$", l, re.I) for l in plain]
        none = [m for m in none if m]
        if not fenced and not any(m.group(1).strip() for m in none):
            problems.append("## Setup: no commands. Put them in a ``` block, or write «Commands: none — <reason>»")
        for label, rx in (("Ready when:", r"ready when:"), ("Run:", r"run:")):
            vals = [m.group(1).strip() for m in (re.match(r"^\s*[-*]?\s*\**" + rx + r"\**\s*(.*)$", l, re.I) for l in plain) if m]
            if not vals or not vals[0] or placeholder(vals[0]):
                what = "the URL or output that says the system is up" if label == "Ready when:" else "the command that runs the agent's cases"
                problems.append("## Setup: no «%s» line (%s)" % (label, what))
        if any(placeholder(c) for c in fenced):
            problems.append("## Setup: a command is still a <placeholder>")
        # what odoo-harness PR #37's first real run was missing (2026-11-01): where the cases that cannot touch real data
        # run, and how screenshots of real data are masked before they reach the PR
        for label, what in (("Fixture:", "the example repo or data the cases run on, or «none — <reason>»"),
                            ("Masking:", "how screenshots of real data are masked before they are committed, or «none — <reason>»")):
            word = label[:-1].lower()
            vals = [m.group(1).strip() for m in (re.match(r"^\s*(?:[-*+]|\d+[.)])?\s*\**" + word + r"\**:\**\s*(.*)$", l, re.I)
                                                  for l in plain) if m]
            v = vals[0].rstrip(". ") if vals else ""
            bare = re.match(r"^none\s*" + SEP + r"?\s*(.*)$", v, re.I)
            why = bare.group(1).strip().rstrip(". ").lower() if bare else ""
            if not v or placeholder(v) or v.lower() in NOT_A_REASON or (bare and (not why or why in NOT_A_REASON + ("none",))):
                problems.append("## Setup: no «%s» line with a value (%s)" % (label, what))

    story = os.path.join(folder, "story.md")
    if os.path.isfile(story):
        with open(story, encoding="utf-8-sig") as f:
            wanted = sorted({int(n) for n in STORY_AC.findall(f.read())})
        for n in wanted:
            if n not in doc["acs"]:
                problems.append("AC%d: no section in validation.md (### AC%d — …) with its cases" % (n, n))
    else:
        notes.append("no story.md: the criteria are taken from validation.md itself (OpenSpec keeps them in specs/)")
    if not doc["acs"]:
        problems.append("no criterion sections (### AC<n> — …) in validation.md")

    relax, why = False, ""
    if _track:
        try:
            relax, why = _track.relaxed(_track.top(os.path.abspath(folder)), os.path.abspath(folder))
        except Exception:
            relax, why = False, ""
        if why and not relax:
            notes.append(why)
    deferred = []
    seen_ids, cases, nothing_else, vague = {}, 0, [], []
    for n in sorted(doc["acs"]):
        ac = doc["acs"][n]
        if ac["header_problem"]:
            problems.append("AC%d: the cases table lacks the column(s) %s (Case | Technique | Attempt | Expected (from the "
                            "criterion) | Agent result | Evidence)" % (n, ", ".join(ac["header_problem"])))
        if not ac["cases"] and not ac["header_problem"]:
            problems.append("AC%d: no cases table (Case | Technique | Attempt | Expected (from the criterion) | Agent result | Evidence)" % n)
        for p in ac["bad_na"]:
            problems.append("AC%d: %s" % (n, p))
        covered = set()
        for c in ac["cases"]:
            cid = clean(c["case"])
            cases += 1
            if not re.match(r"^AC\d+\.\d+$", cid):
                problems.append("AC%d: case id «%s» is not AC%d.<m>" % (n, cid, n))
            elif not cid.startswith("AC%d." % n):
                problems.append("%s is in the AC%d section: number it AC%d.<m>, or move it to its criterion" % (cid, n, n))
            if cid in seen_ids:
                problems.append("%s: the same case id twice" % cid)
            seen_ids[cid] = c
            covered.add(key(c["technique"]))
            if not clean(c["technique"]):
                problems.append("%s: no technique (happy, %s, or another named one)" % (cid, ", ".join(CATEGORIES)))
            for col, label in (("attempt", "Attempt"), ("expected", "Expected")):
                if not clean(c[col]):
                    problems.append("%s: no %s%s" % (cid, label, " (write it from the criterion, before running it)" if col == "expected" else ""))
                elif placeholder(c[col]):
                    problems.append("%s: %s is still a <placeholder>" % (cid, label))
            if clean(c["expected"]) and not placeholder(c["expected"]) \
                    and not VERIFIABLE.search(re.sub(r"\bAC\d+(\.\d+)*\b", "", REVISED.sub("", c["expected"]))):
                vague.append(cid)
        if ac["cases"] and "happy" not in covered:
            problems.append("AC%d: no happy case (Technique «happy»: the criterion's own data, as the human will try it)" % n)
        excused = set(CATEGORIES) if "all" in ac["na"] else set(ac["na"])
        if "all" in ac["na"]:
            nothing_else.append("AC%d" % n)
        missing = [cat for cat in CATEGORIES if cat not in covered and cat not in excused]
        if relax and missing:
            deferred.append("AC%d %s" % (n, ", ".join(missing)))
            missing = []
        for cat in missing:
            problems.append("AC%d: %s — no case and no «Not applicable: %s — <reason>»" % (n, cat, cat))
    if deferred:
        warnings.append("deferred (track mvp — %s): %s. They are debt: listed in product/debt.md at the MVP gate"
                        % (why, " · ".join(deferred)))

    if vague:
        warnings.append("Expected with no verifiable datum (a number, a hash, an exact «text» or `code`), so a run cannot tell "
                        "pass from fail without judgment: " + ", ".join(vague))
    tally = {}
    if stage == "ready":
        top, why = repo_top(folder)
        for cid, c in seen_ids.items():
            res, ref = result_of(c["agent"])
            tally.setdefault(res, []).append(cid)
            if res == "pending":
                problems.append("%s: no agent result (pending): run it, then PASS, FIXED <commit> or ESCALATED <where>" % cid)
                continue
            if res == "FAIL":
                problems.append("%s: FAIL: fix it red → green and write FIXED <commit>, or escalate it (ESCALATED <where>)" % cid)
                continue
            if res not in ("PASS", "FIXED", "ESCALATED"):
                problems.append("%s: unknown result «%s» (PASS, FIXED <commit>, ESCALATED <where>, FAIL, pending)" % (cid, res))
                continue
            what = "the fix's commit" if res == "FIXED" else "where it was escalated"
            if res in ("FIXED", "ESCALATED") and not ref:
                problems.append("%s: %s without a reference (%s)" % (cid, res, what))
            elif res in ("FIXED", "ESCALATED") and placeholder(ref.split()[0]):
                problems.append("%s: %s %s is still a placeholder: write %s" % (cid, res, ref.split()[0], what))
            elif res == "FIXED" and top and re.match(r"^[0-9a-f]{7,40}$", ref.split()[0]) \
                    and git(top, "rev-parse", "--verify", "-q", ref.split()[0] + "^{commit}")[0] != 0:
                warnings.append("%s: FIXED %s is not a commit in this repository (a squash merge rewrites them; "
                                "otherwise a typo)" % (cid, ref.split()[0]))
            if res in ("PASS", "FIXED"):
                files = evidence_paths(c["evidence"])
                if not files:
                    problems.append("%s: %s with no evidence file: name the screenshot, output file or script the agent left "
                                    "(e.g. validation/%s.png)" % (cid, res, cid))
                for p in files:
                    found = [x for x in ([p] if os.path.isabs(p) else [os.path.join(folder, p), p]) if os.path.isfile(x)]
                    if not found:
                        problems.append("%s: its evidence %s is not a file (next to the change or from here)" % (cid, p))
                    elif top and git(top, "check-ignore", "-q", "--", os.path.abspath(found[0]))[0] == 0:
                        problems.append("%s: its evidence %s is ignored by git, so it never reaches the PR: save it under "
                                        "validation/" % (cid, p))
            for m in REVISED.finditer(c["expected"]):
                if not m.group(1).strip():
                    problems.append("%s: «(revised: )» without a reason" % cid)
        first = first_committed(path)
        if isinstance(first, str):
            notes.append(first)
        else:
            late = []
            for cid, c in seen_ids.items():
                if cid not in first:
                    continue
                was, res0 = first[cid]
                if norm(was) != norm(c["expected"]) and not REVISED.search(c["expected"]):
                    problems.append("%s: Expected changed after it was committed («%s» → «%s»): the expectation comes from the "
                                    "criterion, not from what was observed; restore it, or say «(revised: <reason>)»"
                                    % (cid, norm(was), norm(c["expected"])))
                if res0 != "pending":
                    late.append(cid)
            if late:
                warnings.append("first committed with its result already (the expectation is not anchored before the run): "
                                + ", ".join(sorted(late)))
            for cid in sorted(set(first) - set(seen_ids)):
                if cid not in doc["removed"]:
                    problems.append("%s: committed before and gone now (deleted or renumbered): restore it, or write "
                                    "«Removed: %s — <reason>»" % (cid, cid))
                elif not doc["removed"][cid] or doc["removed"][cid].lower() in NOT_A_REASON:
                    problems.append("%s: «Removed:» without a reason" % cid)
    return problems, notes, warnings, cases, len(doc["acs"]), nothing_else, tally


def main():
    ap = argparse.ArgumentParser(description="Is validation.md ready for the human? (the agent ran it first)")
    ap.add_argument("change", nargs="?", help="change folder (default: .epe/active)")
    ap.add_argument("--stage", choices=("cases", "ready"), default="ready",
                    help="cases: written from the story, before the code · ready (default): every case run")
    a = ap.parse_args()
    folder = a.change
    if not folder:
        if not os.path.isfile(".epe/active"):
            print("no change given and no .epe/active: make validation-check CHANGE=<change folder>")
            return 2
        folder = open(".epe/active", encoding="utf-8").read().strip()
    if not os.path.isdir(folder):
        print("no change folder: %s" % folder)
        return 2
    if not os.path.isfile(os.path.join(folder, "validation.md")):
        print("no validation.md in %s (template: .agents/skills/epe-0-new/templates/development/validation.md)" % folder)
        return 2
    try:
        problems, notes, warnings, cases, acs, nothing_else, tally = check(folder, a.stage)
    except UnicodeDecodeError as e:
        print("cannot read %s as UTF-8 (%s): save it as UTF-8" % (folder, e.reason))
        return 2
    except OSError as e:
        print("cannot read %s: %s" % (e.filename or folder, e.strerror or e))
        return 2
    for p in problems:
        print("✗ " + p)
    for w in warnings:
        print("⚠ " + w)
    for n in notes:
        print("· " + n)
    if problems:
        print("validation.md: NOT ready — %d problem(s)%s" % (len(problems), "" if a.stage == "ready" else " in the cases"))
        return 1
    tail = " (%s: nothing to execute beyond the happy case)" % ", ".join(nothing_else) if nothing_else else ""
    if any(w.startswith("deferred (track mvp") for w in warnings):
        tail += "; break categories deferred (track mvp)"
    if a.stage == "cases":
        print("validation.md: cases written — %d cases over %d criteria%s; run them before the hand-over" % (cases, acs, tail))
    else:
        counts = ", ".join("%d %s" % (len(tally[r]), r) for r in ("PASS", "FIXED", "ESCALATED") if tally.get(r))
        esc = tally.get("ESCALATED")
        print("validation.md: ready for the human — %d cases over %d criteria, each with the agent's result (%s)%s%s; the "
              "artifacts it names are the proof it ran them" % (cases, acs, counts, tail,
                                                                 "; ESCALATED, for you to decide: " + ", ".join(sorted(esc)) if esc else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())

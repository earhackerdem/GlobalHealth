#!/usr/bin/env python3
"""The mock's prompt, generated from the PRD (C-21): one tool-agnostic prompt for Claude Artifacts, v0, Lovable, Bolt, Figma Make
or Google Stitch, so the mock and the PRD never drift. Reads product/prd.md (stories `- US-nn …` with their criteria indented under
them, `  - ACn — <title>: Given …, When …, Then …`, and the NFR table), product/roles-permisos.md (§ Roles, § Pantallas) when
present, otherwise the «As a …» of each story, and product/dominio.md § Glosario when present. Writes product/design-prompt.md.
Deterministic: no date of its own, so `make track-check` can tell a stale prompt. What each tool accepts: docs/tracks.md.
Exit 0 written · 1 the PRD has no stories · 2 no PRD. Usage:
  python3 scripts/design-prompt.py [--root DIR] [--prd product/prd.md] [--out product/design-prompt.md]
"""
import argparse
import os
import re
import subprocess
import sys

US = re.compile(r"^\s*[-*+]\s+\**(US-\d+)\**[\s:.—–-]*(.*)$")
AC = re.compile(r"^\s+[-*+]\s+\**(AC\d+)\**\b(.*)$")
EPIC = re.compile(r"^#{2,4}\s+(E\d+\b.*)$")
GWT = re.compile(r"\b(given|dado|dada|dados|dadas)\b.*\b(when|cuando)\b.*\b(then|entonces)\b", re.I | re.S)
PLACEHOLDER = re.compile(r"<[^\s<>][^<>\n]{0,80}>")  # a template's «<role>», «<precondition …>»; «p95 < 500 ms» is not one
ROLE = re.compile(r"^(?:as an?|como(?: un| una)?)\s+(.+?),\s*(?:I want|quiero)\b", re.I)
UI_ATTRS = ("usability", "accessibility", "language", "i18n", "compatibility", "portability", "platform", "usabilidad",
            "accesibilidad", "idioma")
TOOLS = (
    ("Claude Artifacts", "paste it in Claude Code or a claude.ai chat. The result is a single HTML page with no backend: save "
     "it as `product/prototipos/<slug>.html` and commit it; publish it as an Artifact only if the person wants a link."),
    ("v0", "paste it as the first message; it answers in Next.js, React, Tailwind and shadcn/ui. Screenshots or a Figma frame "
     "can go along."),
    ("Lovable", "paste it as the first message (up to 10 files per message); save the RULES block to Knowledge so it stays."),
    ("Bolt", "paste it; attach a single Figma frame, never a whole file; ask for one screen at a time."),
    ("Figma Make", "paste it; attach one design per prompt; longer guidelines go in `guidelines.md`, not in the chat."),
    ("Google Stitch", "paste it with the design-system rule first (platform, theme, colors in hex if you have them); one "
     "change at a time."),
)


def cells(line):
    s = line.strip()
    if not s.startswith("|"):
        return []
    parts = re.split(r"(?<!\\)\|", s)[1:]
    if s.endswith("|") and parts and not parts[-1].strip():
        parts = parts[:-1]
    return [p.strip().replace("\\|", "|") for p in parts]


def table_rows(lines):
    """Data rows of the markdown tables in `lines` (header and separator skipped), as lists of cells."""
    out, header = [], False
    for line in lines:
        c = cells(line)
        if not c:
            header = False
            continue
        if all(set(x) <= set("-: ") and x for x in c):
            continue
        if not header:
            header = True
            continue
        if any(x and not (x.startswith("<") and x.endswith(">")) for x in c):
            out.append(c)
    return out


def section(text, *words):
    """Lines of the first `## …` section whose heading contains one of `words` (case-insensitive)."""
    out, inside = [], False
    for line in text.split("\n"):
        if line.startswith("## "):
            if inside:
                break
            inside = any(w.lower() in line.lower() for w in words)
            continue
        if inside:
            out.append(line)
    return out


def complete(text):
    return bool(GWT.search(text))


def parse_prd(text):
    """{title, context, nfrs: [(id, attribute, measure)], epics: [(heading, [story])]}; story = {id, text, acs: [(id, text)]}."""
    lines = text.split("\n")
    title = next((l.lstrip("#").strip() for l in lines if l.startswith("# ")), "the product")
    title = re.sub(r"^PRD\s*[—–-]\s*", "", title)
    context = [l.strip() for l in section(text, "context", "contexto") if l.strip() and not l.strip().startswith("<")]
    nfrs = [(c[0], c[1], c[2]) for c in table_rows(section(text, "non-functional", "no funcional"))
            if len(c) >= 3 and c[0].startswith("NFR") and c[2] and not (c[2].startswith("<") and c[2].endswith(">"))]
    epics, story, last = [], None, None  # last: the item a wrapped line belongs to ([story] or [story, ac index])
    for line in lines:
        m = EPIC.match(line)
        if m:
            epics.append((m.group(1).strip(), []))
            story = last = None
            continue
        m = AC.match(line)
        if m and story is not None:
            body = re.sub(r"^[\s:.—–-]*", "", m.group(2)).strip()
            story["acs"].append((m.group(1), (m.group(1) + " — " + body) if body else m.group(1)))
            last = (story, len(story["acs"]) - 1)
            continue
        m = US.match(line)
        if m:
            if not epics:
                epics.append(("Stories", []))
            story = {"id": m.group(1), "text": m.group(2).strip(), "acs": []}
            epics[-1][1].append(story)
            last = (story, None)
            continue
        if line.startswith("#") or not line.strip():
            story = None if line.startswith("#") else story
            last = None
            continue
        if last and line[:1] in (" ", "\t") and not re.match(r"^\s*[-*+]\s", line):  # a wrapped line of the last item
            s, i = last
            if i is None:
                s["text"] = (s["text"] + " " + line.strip()).strip()
            else:
                s["acs"][i] = (s["acs"][i][0], s["acs"][i][1] + " " + line.strip())
    epics = [(h, s) for h, s in epics if s]
    return {"title": title, "context": context, "nfrs": nfrs, "epics": epics}


def stories(prd):
    return [s for _, ss in prd["epics"] for s in ss]


def read(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return f.read()
    except OSError:
        return None


def roles(root, prd):
    """[(role, what they see and do)] from roles-permisos.md, else from each story's «As a …»."""
    text = read(os.path.join(root, "product", "roles-permisos.md"))
    out = []
    if text:
        screens = {c[0]: c for c in table_rows(section(text, "pantallas")) if c and c[0]}
        for c in table_rows(section(text, "roles")):
            if not c or not c[0]:
                continue
            s = screens.get(c[0])
            what = "sees %s; main actions: %s" % (s[1], s[2]) if s and len(s) >= 3 and s[1] else (c[1] if len(c) > 1 else "")
            out.append((c[0], what))
    if not out:
        for s in stories(prd):
            m = ROLE.match(s["text"])
            if m and m.group(1).strip() not in [r for r, _ in out]:
                out.append((m.group(1).strip(), ""))
    return out


def glossary(root):
    text = read(os.path.join(root, "product", "dominio.md"))
    if not text:
        return []
    return [(c[0], c[1]) for c in table_rows(section(text, "glosario")) if len(c) >= 2 and c[0]]


def render(root, prd, source):
    lines = ["GOAL", "Build a clickable mock (prototype) of «%s» for the people below to click through and correct. It uses "
             "mock data only: no backend, no login, no real data. It does not choose the production stack." % prd["title"]]
    if prd["context"]:
        lines += [" ".join(prd["context"])]
    lines += ["", "USERS AND WHAT EACH SEES"]
    lines += ["- %s%s" % (r, ": " + w if w else "") for r, w in roles(root, prd)] or ["- (no roles in the PRD)"]
    lines += ["", "STORIES AND THEIR ACCEPTANCE CRITERIA (every screen lets its user try them)"]
    for heading, ss in prd["epics"]:
        lines.append(heading)
        for s in ss:
            lines.append("- %s %s" % (s["id"], s["text"]))
            lines += ["  - %s" % t for _, t in s["acs"]] or ["  - (no acceptance criteria yet)"]
    ui = [n for n in prd["nfrs"] if any(a in n[1].lower() for a in UI_ATTRS)]
    if ui:
        lines += ["", "QUALITY THE MOCK MUST SHOW (from the PRD's non-functional requirements)"]
        lines += ["- %s %s: %s" % n for n in ui]
    words = glossary(root)
    if words:
        lines += ["", "NAMES (the stakeholder's words: use them for labels and invented data)"]
        lines += ["- %s: %s" % w for w in words]
    lines += ["", "RULES",
              "- Mock data only: invented values held in the page; nothing is sent anywhere.",
              "- Every actionable element (button, link, field, filter) carries a small badge, which a toggle shows or hides, "
              "with the criterion it serves, e.g. «%s»; a legend lists each story verbatim with its criteria."
              % next(("%s·%s" % (s["id"], s["acs"][0][0]) for s in stories(prd) if s["acs"]), "US-01·AC1"),
              "- Show the states the criteria imply: empty, loading, error and success, and what each user may not do.",
              "- Use the language of the stories for every label.",
              "- Platform: responsive web, mobile-first, unless a quality line above says otherwise.",
              "- Design system: neutral and readable; brand tokens or a DESIGN.md attached to this prompt win.",
              "- Build the whole product, catalogs first: the screens that create and edit each catalog (its list, form and "
              "detail), then the screens where those catalogs meet (assigning one to another), then the processes.",
              "- Mark every screen or block the stakeholder reviews with data-seccion=\"<id>\" data-titulo=\"<title>\", "
              "data-tipo=\"catalogo|convergencia|proceso\", data-requiere=\"<ids whose data must exist first>\" and "
              "data-origen=\"simulado\" (or \"real:<source>\" when a screen reads real data). The review layer reads these "
              "marks (make mock-feedback).",
              "- Build it screen by screen, and ask before assuming anything this prompt does not say."]
    body = "\n".join(lines)
    runs = [len(m) for m in re.findall(r"`+", body)]
    fence = "`" * max(4, (max(runs) + 1) if runs else 4)
    notes = ["- **%s**: %s" % t for t in TOOLS]
    return "\n".join([
        "# Design prompt — %s" % prd["title"], "",
        "Generated by `make design-prompt` from `%s`. Do not edit it by hand: change the PRD and run it again (`make track-check` "
        "says when it is stale). The mock it produces validates the flows with the stakeholder; it does not choose the "
        "production stack (that is `/product-tech-brief`)." % source, "",
        "## The prompt (paste it as it is)", "", fence + "text", body, fence, "",
        "## How to paste it in each tool", *notes, "",
        "What each tool accepts, with dated sources: docs/tracks.md.", ""])


def generate(root, prd_path):
    """(text, problems, warnings): problems = [] when it can be written."""
    text = read(prd_path)
    if text is None:
        return None, ["no PRD at %s (/product-prd writes it)" % prd_path], []
    prd = parse_prd(text)
    if not stories(prd):
        return None, ["%s has no stories (lines «- US-01 As a …» under an epic)" % prd_path], []
    warnings = ["%s has no acceptance criterion (indented «- AC1 — <title>: Given …, When …, Then …» under it)" % s["id"]
                for s in stories(prd) if not s["acs"]]
    rel = os.path.relpath(prd_path, root) if os.path.isabs(prd_path) else prd_path
    if rel.startswith(".."):
        rel = prd_path
    return render(root, prd, rel.replace(os.sep, "/")), [], warnings


def toplevel(path):
    try:
        out = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=path, capture_output=True, text=True,
                             timeout=5).stdout.strip()
        return out or path
    except Exception:
        return path


def source_of(text):
    """The PRD a written prompt names in its header («from `<path>`»), or None."""
    m = re.search(r"^Generated by `make design-prompt` from `([^`]+)`", text or "", re.M)
    return m.group(1) if m else None


def main():
    ap = argparse.ArgumentParser(description="The mock's prompt, generated from the PRD")
    ap.add_argument("--root", default=None, help="the repo (default: the git worktree of the current folder)")
    ap.add_argument("--prd", default="product/prd.md")
    ap.add_argument("--out", default="product/design-prompt.md")
    a = ap.parse_args()
    root = os.path.abspath(a.root) if a.root else toplevel(os.getcwd())
    prd_path = a.prd if os.path.isabs(a.prd) else os.path.join(root, a.prd)
    out = a.out if os.path.isabs(a.out) else os.path.join(root, a.out)
    text, problems, warnings = generate(root, prd_path)
    for w in warnings:
        print("⚠ " + w, file=sys.stderr)
    if problems:
        for p in problems:
            print("✗ " + p, file=sys.stderr)
        return 2 if text is None and read(prd_path) is None else 1
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(text)
    print("design prompt written: %s (%d stories). Paste the fenced block in the tool; save the mock as "
          "product/prototipos/<slug>.html" % (os.path.relpath(out, root), text.count("\n- US-")))
    return 0


if __name__ == "__main__":
    sys.exit(main())

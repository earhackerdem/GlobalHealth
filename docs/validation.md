# Validation the agent runs first

`validation.md` is the script the human approver follows. Since 0.4.7 the agent runs every case in it **before** the human gets
it, and every criterion carries cases that try to break it, not only the happy path. Bugs found here cost an afternoon; found by a
client, they cost time, money, stress and trust (Saúl Pérez, 2026-11-01). `make validation-check` is the gate.

## The three parts of `validation.md`
1. **`## Setup`**, written by the project, never by the harness: the commands that start the system (odoo-harness: `just up`,
   `just ramas-ui`), `Ready when:` (a URL that must answer, or the output that says it is up), `Run:` (the command that runs
   the agent's cases), `Fixture:`, `Masking:` and `Data:` (below), each label with its value on the same line. No system to
   start: `Commands: none — <reason>`.
2. **Per criterion**, the human's steps with their `- [ ] You see …` box (the human's, untouched by the agent), then the cases
   table: `Case | Technique | Attempt | Expected (from the criterion) | Agent result | Evidence`, ids `AC<n>.<m>`.
3. What it does NOT do yet, and how to report a problem.

## What the first real run taught (odoo-harness PR #37, 2026-11-01)
The method's first real run (a read-only board in a git panel): setup in 2 minutes, 11 of 11 cases passed, each with its screenshot
looked at, 39 break cases, **4 real defects** fixed red → green (one medium: a long word overflowed its card; three low: «1
days», a 256 KB + 1 boundary that said «weighs 256 KB (more than 256 KB)», a timeout message leaking the repo path), and 7
observations with no expected in the criteria, escalated. Two of the four were seen only in the screenshots, not in the DOM.
What paid most: looking at screenshots, three-value boundaries, a broken `git` put first in the PATH. What was missing from its
`validation.md` to run it as written, now in the template:
- **`Fixture:`** (gate): the throwaway repo or data for the cases that must not touch real data («edit without committing», «a
  commit arrives», «the repo is corrupt»), and the command that builds it; or `none — <reason>`.
- **`Data:`**: what each named datum is exactly («the big repo» = which project, repo and branch). Not gated: a reader judges it.
- **`Masking:`** (gate): how screenshots of real data are masked before they are committed, since evidence must reach the PR;
  or `none — <reason>`. Confidentiality is a non-negotiable rule (AGENTS.md).
- **An exact expected**: a number, a hash, an exact «text», a `code`. The gate warns on an `Expected` with none of them; a
  warning, because «shown as text, not run» can be a precise expectation too.
And one lesson for the agent: the first failures were the **script's**, not the system's (a fake `git` without `+x`, a
substitution that lost the capitals, an init script repeated on reload, a comment that disabled a masking line). Give the
script a **smoke run** against a state known to be good, and a known-bad one, before believing its failures.
A suite that cannot run where the agent is (a build cap, Docker) is said in `evidence.md` with who ran it instead; it is never
reported green unrun.

## When each part is written
- **Before the first task** (`/epe-3-execute`): the setup and the cases, from `story.md` alone, every result `pending`;
  `make validation-check STAGE=cases`; committed alone as `test(<slug>): validation cases` before the first red. There is no
  code yet, so the expectation cannot be read off a result: tests generated after faulty code detected 14 % of the faults
  against 25 % generated independently (https://arxiv.org/abs/2607.05139, 2026-07-06).
- **After green**: the agent runs `## Setup`, waits for `Ready when:`, runs each case, looks at each screenshot, and writes the
  result and its evidence in the row. Then free exploration beyond the table; each attempt becomes a row.
- **Before the hand-over**: `make validation-check` → ready. `/epe-5-apply` re-runs the cases its fixes touched.

## The six categories, one case or one reason each
Calibrate, don't ritualize: one `happy` case with the criterion's own data, then each category is either a case or one line
`Not applicable: <category> — <reason>`. A criterion with nothing to run beyond its happy case (pure documentation) writes
`Not applicable: all — <reason>`, and the gate names those criteria in its summary.

| Category | Ask of the criterion | Technique (source) |
|---|---|---|
| `boundary` | the limit − 1, the limit, the limit + 1 (length, amount, date, count) | 3-value boundary value analysis (ISTQB CTFL 4.0.1 § 4.2.2) |
| `invalid` | empty, only spaces, wrong type, negative, malformed, another locale's format | equivalence partitions, invalid side (ISTQB § 4.2.1); data type attacks (Ministry of Testing cheat sheet) |
| `zero-many` | none, one, many records in the Given | Zero / One / Many (ZOMBIES; cheat sheet «0, 1, Many») |
| `interruption` (or `concurrency`) | double submit, Back / Refresh mid-form, two tabs on the same record, cancel, session expired | Interruptions (cheat sheet); state transition (ISTQB § 4.2.4) |
| `permission` | a lesser role, the URL typed by hand, another user's record | «Hack the URL» (cheat sheet); Operations (HTSM SFDIPOT) |
| `dependency` | the service it calls down or slow, simulated locally | Platform / Time (HTSM); vary real-world events, minimal blast radius (Principles of Chaos), never production |

Free techniques, suggested and not counted: `hostile-string` (accents, emoji, `<script>`, `' OR 1=1`, > 255 characters),
`uniqueness` (the same value twice), `state` (an invalid transition), `round-trip` (create → read → update → delete leaves no
residue). «n/a», «tbd» or «-» are not reasons.

Sources (consulted 2026-11-01): ISTQB CTFL v4.0.1 syllabus
(https://www.istqb.org/wp-content/uploads/2024/11/ISTQB_CTFL_Syllabus_v4.0.1.pdf); «Test Heuristics Cheat Sheet», Simon Tomes,
Ministry of Testing, with ideas from Elisabeth Hendrickson, James Lyndsay and Dale Emery
(https://www.ministryoftesting.com/articles/test-heuristics-cheat-sheet); ZOMBIES, James Grenning
(https://blog.wingman-sw.com/tdd-guided-by-zombies); Bach's Heuristic Test Strategy Model v6.3, product factors SFDIPOT
(https://www.satisfice.com/download/heuristic-test-strategy-model); https://principlesofchaos.org/. In the harness repo the
verified record is `memory/research/edge-cases.md`.

**`Expected` comes from the criterion, never from what was observed.** The gate compares each case's `Expected` with the first
version committed for it (every `validation.md` of a folder with this change's slug, so the archive keeps its past): a change
fails unless the cell says `(revised: <reason>)`, which then also goes in the PR. A committed case cannot vanish: deleting or
renumbering it fails unless a line says `Removed: AC1.3 — <reason>`. A row first committed already carrying its result (a
finding of the free exploration) passes with a warning.

## Results
`PASS` · `FIXED <commit>` (it failed; a red test, the fix, the re-run passes) · `ESCALATED <where>` (it needs a human decision:
a PR comment, a story question) · `FAIL`, `pending` and placeholders (`<commit>`, `TODO`) block. `PASS` and `FIXED` name at
least one evidence **file** (`validation/AC1.2.png`, `![…](validation/AC1.2.png)`, `validation/out.txt:3`,
`validation/AC1.spec.ts`; no spaces in the name) that exists next to the change and is not ignored by git, since it has to reach the PR; output can
go next to it in the cell (`validation/AC1.txt — 3/3 passed`). A `FIXED` sha that is not a commit here is a warning (a squash
merge rewrites them). The summary counts `PASS`/`FIXED`/`ESCALATED` and names the escalated cases, which are yours to decide.

## How the agent runs a case
- **Playwright**, the project's: `@playwright/test` (Node 22/24/26) or `pytest-playwright` (Python ≥ 3.10 on PyPI for
  playwright 1.64.1 and pytest-playwright 0.10.0, though playwright.dev's Python page still says 3.8). It runs on Windows 11+ or
  WSL, macOS 14 or later, Debian 12/13 and Ubuntu 22.04/24.04/26.04, headless by default; `npx playwright install --with-deps`
  brings the browsers and OS packages (https://playwright.dev/docs/intro, https://pypi.org/project/pytest-playwright/,
  2026-11-01). Scripts live under
  `<change>/validation/`, so they travel with the change and its archive. The harness never installs or runs it.
- **The browser tool** (Claude in Chrome or the IDE's), when the project has no Playwright: the steps taken are saved under
  `validation/` with the screenshots. Navigation is fenced to local and dev hosts (`guard-browser.py`).
- **Neither at hand**: those cases are `ESCALATED` with that reason, and the wrap-up says so.
- **Who clicks**: in Claude Code, the clicks (a Playwright `Run:`, or Claude in Chrome's steps) can go to the `browser-runner`
  agent (`.claude/agents/`, `model: haiku`); other IDEs have no agents, so their main session clicks. It runs the steps
  already written and reports what it saw per case, writing only under `validation/` (`guard-tests.py`); the main session
  still looks at every screenshot and writes `Agent result`. That Haiku only clicks is a guess not yet measured
  (docs/models.md).

## What the gate proves, and what it cannot
It proves that every criterion of the story has its cases, that each category was tried or excused with a reason, that every
case has a result and an artifact on disk that travels with the PR, that no committed case vanished, and that no expectation
drifted after it was committed: each expectation predates its result, not that it predates the code (that is the order of the
commits, which the review reads in `git log`). It cannot prove the agent really ran the case; the screenshots and scripts it
leaves are what a reviewer opens. It reads files and git with python3's
standard library only (macOS, Linux, WSL). Content flavor: not used; the cold reader is that flavor's adversary. OpenSpec
engine: there is no `story.md`, so the criteria are taken from `validation.md` itself, and the output says so.

## Property-based and mutation testing: a project's option
Worth recommending in the plan when the case table cannot cover the input space by hand:
- **property-based** (Hypothesis for Python, fast-check for JS/TS; both shrink a failure to a minimal input): parsers,
  money and dates, serialization round trips, anything where «for every valid input, X holds» is the criterion.
- **mutation** (mutmut for Python, inside WSL on Windows; StrykerJS with `--incremental`): criteria backed by unit tests where
  the question is whether the tests would catch a wrong implementation. Prompting with surviving mutants found up to 28 % more
  faulty code (MuTAP, https://arxiv.org/abs/2308.16557); at Meta, 49 % of the mutation-guided tests added no line coverage,
  so a coverage filter would have thrown them away (ACH, https://arxiv.org/abs/2501.12862).

Neither is a harness rule: a project that adopts one writes its recipe in `project.mk` and cites it in the plan's test table.

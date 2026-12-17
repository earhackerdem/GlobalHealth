---
name: epe-3-execute
description: EXECUTE phase of the EPE cycle. With an APPROVED plan.md, implements (or produces) tasks.md in vertical increments on its own branch, verifies each criterion with its test until truly green, writes evidence.md and validation.md (non-technical, for whoever approves), leaves a journal entry and opens the PR with the template. Never merges, never deploys, never pushes to protected branches. Use when the user says "/epe-3-execute", "implement the plan", "execute", "write the piece", after "plan approved".
argument-hint: '[change path; defaults to .epe/active] [phase N to run a single phase]'
---

# /epe-3-execute — implement with demonstrable verification

## Preconditions (verify, do not assume)
- `plan.md` with `Status: APPROVED`. If not, stop and send to `/epe-2-plan`.
- In the content flavor load `Skill(produce-content)`.
- Load every skill listed in `harness.json → phase_skills.execute` (the project's domain skills: dev loop, how to
  run and verify in this stack, house rules). Their recipes replace the generic "run the suite" below.
- Git anchor: `git status` and `git log --oneline -5`. If there is someone else's WIP, do not touch or commit it.
  Create `feat|fix|docs/<slug>` from the base `python3 scripts/branch-flow.py base --ref` prints: the dev branch under
  `harness.json → branch_flow` (`feature/<slug>` is welcome there), the default branch otherwise (if it prints nothing or is
  unclear, ask). A production fix
  under the flow starts with `make hotfix SLUG=<slug>` instead (`hotfix/<slug>` from main, PR to main).

**Read once.** `story.md`, `plan.md`, `tasks.md` and the Interface contract are read at the start; per task you
re-read nothing but the ticket's lines. `product/` and `memory/` were digested by the plan; do not re-open them
unless a task cites them. (Measured: the harness arm spent ~2× the turns of bare Claude Code on the same change;
re-reading was part of it.)

## Before the first task: the validation cases, from the story
Development flavor (content keeps its validation; its adversary is the cold reader). Write `validation.md` (template)
now, from `story.md` alone: there is no code yet, so no `Expected` can be read off a result.
`## Setup` holds the project's commands to start the system, `Ready when:`, `Run:`, `Fixture:` (where the cases that must
not touch real data run), `Masking:` and `Data:` (what each named datum is exactly); each `Expected` is an exact datum (a
number, a hash, an exact «text»), and the gate warns on one without. Each criterion gets its human steps
plus the cases table: one `happy` case with the criterion's data, and each of the six categories (`boundary`, `invalid`,
`zero-many`, `interruption`, `permission`, `dependency`) either a case or one line `Not applicable: <category> — <reason>`
(techniques and sources: `docs/validation.md`). `make validation-check STAGE=cases` passes, and the file is committed alone,
every result `pending`, as `test(<slug>): validation cases` before the first task's red (under `test→impl` the tester's red
stays its own commit). The gate can only prove each expectation predates its result; that it predates the code is this
commit's order, which the review reads in `git log`. Measured: tests generated after faulty code detected 14 % of the faults
against 25 % generated independently (https://arxiv.org/abs/2607.05139, 2026-07-06).

## Per-task cycle (tasks.md rules)
1. Implement the vertical increment (model → interface → criterion test; or section → sources → cold reader).
2. Run the criterion's test; fix until green. **Truly green** = zero failures, zero errors in the log, zero skipped
   tests; report the numbers. A change whose story says `**Track:** mvp` (`/track`) runs the happy case of each
   criterion instead; `make tdd-check` prints `SKIPPED (track mvp)` and `make validation-check` lists the break
   categories as deferred: copy both lines into `evidence.md` and the PR, so the debt is read, not inferred.
3. Tick `[x]` in `tasks.md`. Small commit with the house prefix (`AGENTS.md`).
4. Re-run the plan's **citer inventory** when closing each task: fixes debut their own regressions.
5. **Mutation gate** (a change to `code` with logic, state, money, permissions or data integrity; not typos, wiring or
   configuration). After the green: `make mutation FILE=<changed file> CMD="<test command with {root}>" SINCE=<base> SKIP=str`.
   Each surviving mutant is a behaviour change no test noticed: it goes **back to the tester** (not the implementer) to kill it
   with a test or to be marked equivalent with the reason. Put the score and the unkilled list in `evidence.md § Mutation`.
   Equivalent mutants always exist, so the target is not 100 %: the survivors on a decision or a side effect are the ones that
   count. Baseline (C-29, 2026-11-07): 75.8 % without string mutants, and the survivors clustered on the paths that matter.

## Roles in the development flavor: tester and implementer
Who executes each task is written in `tasks.md` (`single` · `test→impl` · `parallel`), decided and approved in the
plan. The point of the split is the **information barrier**: tests written from the criteria, not from the code;
an implementation that cannot pass by weakening the tests. `guard-tests.py` enforces it by role (the subagent's
`agent_type`, or `HARNESS_ROLE` in other harnesses) over `harness.json → tests`; `make tdd-check` verifies by git.

**`test→impl`** (default for code with a test):
1. **Tester** (`.claude/agents/tester.md`, one Agent call). Brief, literal: the task's criteria from `story.md`, the
   plan's **Interface contract**, the test paths (`harness.json → tests`), the run command, the testing conventions
   of the project. Not the plan's design, not the implementation. It returns the files, the command and the
   failing numbers.
2. **You re-run the red yourself**: the tests must fail because the behaviour is missing, not because the test is
   broken. Commit the tests alone: `test(<slug>): red for ACn`. Red numbers go to `evidence.md § Red before green`.
3. **Implementer** (`.claude/agents/implementer.md`, one Agent call). Brief: the plan's design and files, the test
   paths to read, the run command, and the rule "you do not edit tests; the hook blocks it; a test you believe wrong
   is reported with the failing assertion, not fixed". It returns the files and the green numbers.
4. **You re-run the green yourself** (truly green), then `make tdd-check` (red commit exists, tests untouched since).
   Commit with the house prefix. Tick the task.
5. A wrong test goes **back to the tester** with the failure and gets its own `test:` commit; `tdd-check` then
   measures from the newest. Three failed implementer attempts with the same approach → stop and report; you never
   edit the tests to make them pass, and neither does the implementer.

**`parallel`**: only when the plan's Interface contract covers the shared files and the tasks touch disjoint files.
Each role works in its own worktree (`AGENTS.md § Concurrent sessions`); you merge and run steps 2 and 4 yourself.
Without a contract, `parallel` degrades to `test→impl`.

**`single`**: you do it yourself, with the per-task cycle above.

**Known asymmetry — implementation living under tests paths** (conftest.py, fixtures, test infra): the tester
must not write it (it is implementation) and the implementer cannot (the hook blocks tests paths), so the
orchestrator writes it and commits it with the `test:` prefix — and must SAY so in evidence.md, because for that
group `make tdd-check` passes vacuously (it only proves tests paths untouched after the red). Declared, not hidden.

Other harnesses (Cursor, Copilot): the roles run as two turns or sessions with `HARNESS_ROLE=tester` then
`HARNESS_ROLE=implementer` exported; `tdd-check` is identical. Content flavor: no split; the pair is writer and
`cold-reader` (`produce-content` rule j).

## With `engine: openspec`
`/opsx:apply <id>` (or `openspec instructions apply --change <id>`) walks `tasks.md`; the roles above still apply per
group's Execution tag, the orchestrator still re-runs red and green and commits, `make tdd-check` still verifies one
red per `test→impl` group. `evidence.md`, `validation.md` and the journal entry are the harness's, written in the
change folder. Do not archive here: archiving is the last step of `/epe-5-apply`, in this same PR.

## Final verification (not delegable)
1. Full suite of the touched area, from clean.
2. **The agent runs `validation.md`, then explores** (any runnable surface). **Gate order: the agent runs it before
   the human validates**; the human never gets a validation the agent has not run.
   a. Run `## Setup` and wait for `Ready when:`; a setup that does not come up is the first defect.
   b. Run every case: a Playwright script (the project's `@playwright/test` or `pytest-playwright`, headless) saved
      under `<change>/validation/`, or the browser tool (Claude in Chrome or the IDE's equivalent) with the steps it
      took saved there. Local or dev URL only, test accounts and mock data only; what must not touch real data runs on
      the `Fixture:`, and screenshots of real data are masked as `Masking:` says before they are committed. Give the
      script a smoke run against a state known to be good before believing its failures (on the first real run the
      first ones were the script's). A screenshot per case, and **look at every screenshot**: a DOM assertion is not
      what the eye sees (two of that run's four defects were seen only there). The clicks themselves can go to the
      `browser-runner` agent (Haiku); you still look at every screenshot and write `Agent result` yourself. Give it
      the rows, the `Run:` command or the written steps, `Ready when:` and the folder; it reports what it saw per
      case (Haiku running written steps is not measured yet: docs/models.md).
   c. Write each row's result and evidence: `PASS`; a defect inside the plan gets a red test (as the task's Execution
      says: under `test→impl` the tester writes it from the case row, never from the code), the fix and a re-run →
      `FIXED <commit>`; one that needs human judgment (scope, product, a decision) → `ESCALATED <where>`, then stop
      and ask. Never edit `Expected` to match what happened; if the criterion itself was wrong, `(revised: <reason>)`
      in the cell and in the PR.
   d. Then try to break it beyond the table: odd data, back/forward, phone width, console errors, what the table
      excused. Each attempt becomes a row. You choose the attempts; once written, `browser-runner` can run them.
   e. `make validation-check` → ready, and only then `validation.md` goes to the human. No browser tool and no
      Playwright at hand: those cases are `ESCALATED` with that reason, said in `evidence.md` and in the wrap-up, never
      skipped silently. (Measured in GlobalHealth, 2026-10-20: the pass was skipped after an apply because it lived in
      the inbox, not in this list.)
3. Cross regression over what the plan flagged as risks.
4. Re-run the project gates (`make` whatever applies).

## Deliverables (all mandatory)
- `evidence.md` (template) with a criterion → test → anchor → status table.
- `validation.md` **for whoever approves**: non-technical, one block per criterion with steps and a "seen / happens"
  checkbox, and a "What it does NOT do yet" section. Development flavor: also `## Setup` and the agent's cases table
  under each criterion with every result filled, and `make validation-check` → ready.
- `memory/journal/YYYY-MM-DD-<slug>.md`: who → intent → what was done → verification (numbers) → debt. Attribute
  by name and role from the profile.
- PR with `gh pr create --base <the branch python3 scripts/branch-flow.py base prints>` (no `--base` when it prints nothing)
  using `.github/pull_request_template.md`:
  under `branch_flow` a change PR goes to dev, never to staging or main (those arrive by promotion, `/promote`). Push
  your branch **only if asked**. The PR body's `## Provenance` block is the output of `make provenance` (C-26): which harness version,
  flow, agent, model and effort wrote each commit, so a defect found later can be traced to how it was made. If the PR already exists and the scope changed, `gh pr edit --body`.

## Forbidden in this phase
- Merging, deploying, pushing to protected branches, `--force`, deleting others' branches. `guard-commands.py`
  blocks them in the supervised profile.
- Changing scope midway: if the plan does not hold, go back to `/epe-2-plan` with the delta. Anything that shows
  up outside the plan is declared as debt.
- 3 failed attempts with the same approach → stop, summarize what you tried and ask.

## Chat wrap-up
Done / evidence (numbers) / validation run (cases, results, defects fixed or escalated, `make validation-check`) / debt / next step (`/epe-4-review` by another person or session; if
the person says there will be no review, `/epe-6-archive` in this PR before handing it over).

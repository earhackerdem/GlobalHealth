# Validation — <slug>

For: the approver (product, client, non-technical reviewer). Non-technical language. Where to validate: <environment/URL>.
**The agent ran every case below before you got this file** (`make validation-check` → ready); your box is yours, the agent's
column is its own. Method: `docs/validation.md`.

## What changes, in one sentence
…

## Setup
The agent runs this first; you can run it too.
```bash
<command that starts the system, e.g. just up>
<command that prepares the screen under test, e.g. just ramas-ui>
```
- Ready when: <URL that must answer, e.g. http://localhost:8069/web/login answers 200 · or the output that says it is up>
- Run: <command that runs the agent's cases, e.g. npx playwright test changes/<slug>/validation/ · or "the browser tool, steps in validation/">
- Fixture: <the throwaway repo or data the cases that must not touch real data run on (edit without commit, a new commit, a broken dependency), and the command that builds it · or "none — <why every case can run on what exists>">
- Masking: <how real names, clients and amounts are hidden before a screenshot is committed (it travels in the PR) · or "none — <why nothing real is on screen>">
- Test user: <role> · Seeded data: <what already exists>
- Data: <every name the steps use, and exactly what it is: "the big repo" = <project / repo / branch>, "a contact" = <id>; no step names a datum this list does not pin down>

<!-- For the agent (the approver never sees this): write each `Expected` as an exact datum a run can compare without
judgment: a number, a hash, an exact «text», a `status code`, a /path. Before believing the script's first failures, give it
a smoke run against a state known to be good: on the first real run the first failures were the script's own (a missing
`+x`, a substitution that lost the capitals, a comment that disabled a line), not the system's. -->


## Check steps (one per acceptance criterion)

### AC1 — <title>
1. Go to **<screen / command>**.
2. …
- [ ] You see / it happens: <expected result>.

Cases the agent ran (written from the criterion before the code; `Expected` never copied from what was observed):

| Case | Technique | Attempt | Expected (from the criterion) | Agent result | Evidence |
|---|---|---|---|---|---|
| AC1.1 | happy | <the steps above, with the criterion's data> | <the criterion's Then> | pending | |
| AC1.2 | boundary | <limit−1 / limit / limit+1> | <…> | pending | |
| AC1.3 | invalid | <empty, wrong type, negative, malformed> | <…> | pending | |
| AC1.4 | zero-many | <none, one, many records in the Given> | <…> | pending | |
| AC1.5 | interruption | <double submit, Back/Refresh mid-form, two tabs, cancel> | <…> | pending | |
| AC1.6 | permission | <a lesser role, or the URL typed by hand> | <…> | pending | |
| AC1.7 | dependency | <the service it calls is down or slow (simulated, local)> | <…> | pending | |
Not applicable: <category> — <why it does not apply to this criterion>

Results: `PASS` · `FIXED <commit>` (it failed, a red test then the fix, re-run passes) · `ESCALATED <where>` (needs a human
decision) · `pending` and `FAIL` block the hand-over. Evidence: the screenshot, output or script under `validation/`.

### AC2 — <title>
…

## What it does NOT do yet (boundary)
- …

## How to report a problem
Comment on the PR with the AC number (or the case, e.g. AC1.3) and a screenshot or output.

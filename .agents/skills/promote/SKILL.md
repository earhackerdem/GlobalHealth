---
name: promote
description: Moves work through a project's dev → staging → main branches when harness.json → branch_flow is set. Promotes dev to staging (gate - the agent-run validation of each change it brings, plus the project's suites at the tested SHA), staging to main (gate - a person's acceptance in staging, and the changelog fragments that become the release notes), starts a hotfix from main and brings it back down with back-merge PRs. Each step is a PR of the exact stage branch, merged by a person with a merge commit. Use when the user says "/promote", "promote to staging", "pasa a staging", "sube a producción", "release", "hotfix", "backmerge", or asks what is waiting at each stage.
argument-hint: [staging | main | hotfix <slug> | backmerge | status]
---

# /promote — dev → staging → main, one PR and one gate per step

Only with `harness.json → branch_flow` (`make flow` says whether it is set and valid). Without it there are no stages: a
change PR goes to the default branch and this skill has nothing to do. The recipes open PRs with `gh` (GitHub); elsewhere
`DRY_RUN=1` prints the body to open by hand. The why, the configuration and how a project adopts it:
[docs/branch-flow.md](../../../docs/branch-flow.md).

**After a person merges to main:** `make backmerge` if `make flow` asks for it, then `make tag [VERSION=x.y.z]` (an annotated
`vX.Y.Z` on main, the new fragments as its message; give the same `VERSION=` you gave `promote`). A hotfix is tagged too.

## The four PRs, and who opens each
| PR | Opened by | Gate before it is opened | Merged by |
|---|---|---|---|
| change `feat\|fix\|docs\|improve/<slug>` → dev | the EPE cycle (`/epe-3-execute`, `/epe-autopilot`), against `python3 scripts/branch-flow.py base` | the change's own: truly green, `make validation-check` | a person |
| promotion dev → staging | `make promote TO=staging` | every change folder it brings passes `make validation-check` (or its story says `Validation: none — <reason>`); every `branch_flow.checks` command, as committed at the tested SHA, passes in this checkout at that SHA | a person |
| release staging → main | `make promote TO=main ACCEPTED_BY="<name>" [VERSION=…]` | a person accepted it in staging; at least one new `changelog.d/` fragment (the release notes) | a person |
| hotfix `hotfix/<slug>` → main, then back-merges main → staging and main → dev | `make hotfix SLUG=…`, the cycle, then `make backmerge` | the change's own | a person |

## Procedure
1. **Where things stand.** `make flow`: what waits at each stage and any drift. Drift first: a later stage with commits an
   earlier one lacks means a hotfix not brought back (`make backmerge`) or a promotion merged by squash. No promotion runs
   while main has commits staging or dev lack: the hotfix's back-merge is mandatory. `TO=staging` also refuses while staging
   has a squash.
2. **To staging.** In a clean checkout at the dev branch's remote tip (`git switch <dev> && git pull --ff-only`):
   `make promote TO=staging`. It refuses, naming why, if a change's `validation.md` is not ready or a check fails; fix that
   in a change PR to dev, never on the stage branch. `DRY_RUN=1` shows the PR body.
3. **Wait for the person in staging.** They try it there (the change's `validation.md` is their script). Their word is the
   acceptance. Report what is waiting and stop: the acceptance is **never delegated**, not even under `/epe-autopilot`, and
   no agent writes `ACCEPTED_BY` with a name the person did not give for this promotion.
4. **To main.** `python3 scripts/branch-flow.py promote --to main --accepted-by '<their name>' [--version <x.y.z>]` (single
   quotes: the name is data; through make, `ACCEPTED_BY` counts only on its command line). The body carries the release
   notes, the acceptance, the tested SHA and the merge command.
5. **Hotfix.** `make hotfix SLUG=<slug>` (a clean tree; `hotfix/<slug>` from the remote `main`, no upstream), then the
   normal cycle with its test; its PR goes to main (`branch-flow.py base` prints it). Once a person merges it,
   `make backmerge` pushes `backmerge/<stage>-<sha7>` at main's SHA and opens it to staging and to dev (a conflict is
   resolved on that branch, never on main); it does nothing when they already have it.
6. `make check-prs` before any merge: it names each PR's kind, a change PR on staging or main (✗), a hotfix off main (✗),
   a promotion whose head moved past its tested SHA (⚠), and the drift.

## Rules
- **Merge commit, never squash or rebase**, for promotions and back-merges: the merge commit's second parent is the tested
  SHA, so the tree tested is the tree that lands. The body gives the person the merge command that refuses a moved head:
  `gh pr merge <n> --merge --match-head-commit <sha>`. A squash leaves a commit the earlier stage never gets, and
  `make flow` reports it from then on.
- Nothing is committed on a stage branch: a fix goes to dev by a change PR (or, in production, by a hotfix). The three
  branches are in the protected list (`guard-commands` blocks a direct push in supervised, warns in autonomous).
- The agent opens PRs; a person merges, deploys and tags. If a promotion PR is open and its head moved, close it and promote
  again rather than editing its body.

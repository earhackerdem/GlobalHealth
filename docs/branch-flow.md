# Branch flow: dev → staging → main

For a project of any stack with three permanent branches: one where changes land (development), one a person tries before
production (staging), and production. Odoo.sh works this way, with its `stage`; so does an environment wired to a branch, or a client
who signs off on staging.

If nothing forces a staging branch and you ship continuously, leave `branch_flow` out: one branch per task, a PR to the default
branch, a person merges. Every primary source we read prefers fewer long-lived branches: Atlassian (below), Gitflow's author
(https://nvie.com/posts/a-successful-git-branching-model/) and Fowler, who calls an environment branch an anti-pattern
(https://martinfowler.com/articles/branching-patterns.html). All read on 2026-11-02.

**Requires GitHub and `gh`.** The recipes open and read PRs with the GitHub CLI. On Bitbucket or GitLab, `DRY_RUN=1` prints the
PR body; open the PR by hand. `make check-prs` is skipped there.

## Turning it on
In `harness.json`:

```json
"branch_flow": {
  "dev": "develop",
  "staging": "staging",
  "main": "main",
  "checks": ["make test"]
}
```

- `dev`, `staging`, `main`: your branch names. A project whose development branch is a version keeps it, e.g.
  `{"dev": "20.0", "staging": "stage", "main": "main"}`.
- `checks`: the commands that run your suites before staging (`npm test`, `pytest`, `just test`, `mvn verify`…).
  - `[]` declares there are none, and the promotion PR says so.
  - While the key is absent, `make promote TO=staging` refuses.
  - The gate is read from `harness.json` as committed at the SHA being promoted, not from your working tree.
- `make flow` validates the config and names a broken key. Without `branch_flow`, nothing changes.

The three branches join `protected_branches` on their own. `guard-commands` blocks a direct push to any of them, and a merge onto any of them (bringing dev into your own branch is fine, C-22), in the
supervised profile and warns in the autonomous one. `scripts/orchestrate.sh deny` gives headless children the same list.

## The steps
| Step | How | Gate | Merged by |
|---|---|---|---|
| a change: `feature/<slug>`, `fix/<slug>` | the EPE cycle, PR to dev (`python3 scripts/branch-flow.py base`) | the change's own: truly green, `make validation-check` | a person |
| to staging | `make promote TO=staging` opens dev → staging | see below | a person |
| to production | `make promote TO=main ACCEPTED_BY="<name>" [VERSION=…]` opens staging → main | a person accepted it in staging; at least one new `changelog.d/` fragment, which becomes the release notes | a person |
| a hotfix: `hotfix/<slug>` | `make hotfix SLUG=…`, the cycle, PR to main, then `make backmerge` | the change's own; the back-merge is mandatory | a person |
| after a merge to main | `make tag` | — | — |

The gate before staging:
- Each change folder the promotion brings (new in it, or with its `validation.md` rewritten) passes `make validation-check`
  (C-18). A folder without one needs `Validation: none — <reason>` in its story.
- A folder only touched, such as a typo in an old story, is listed but not re-run.
- Each `checks` command passes in a clean checkout at the tested SHA.

A promotion PR's head is the stage branch itself, and its body records `Tested SHA: <sha>`.
- Merge it with the command the body gives: `gh pr merge <n> --merge --match-head-commit <sha>`. GitHub refuses the merge if a
  change landed on the source branch after the test. `make check-prs` also warns when that happens.
- Merging is the person's step. The agent never writes `ACCEPTED_BY` for them, not even under `/epe-autopilot`.
- `ACCEPTED_BY` and `VERSION` count only when given on make's command line. A `$` in them is make syntax, so write `$$`, or
  call `python3 scripts/branch-flow.py promote --to main --accepted-by '<name>'`.
- The `/promote` skill is the agent's procedure.

## Merge strategy
Use a **merge commit** for promotions and back-merges, never squash or rebase.
- The merge commit's second parent is the tested SHA, so the tree that lands is the tree that was tested, unless a person
  resolves a conflict while merging.
- A squash leaves a commit on the later branch that the earlier one never gets. From then on, `make flow` reports it as drift
  and `make promote` refuses until it is brought back.
- Change PRs into dev can use whatever strategy the project prefers.

## Hotfix
1. `make hotfix SLUG=fix-x` creates `hotfix/fix-x` from the remote `main`, with no upstream, on a clean tree.
2. Run the normal cycle with its test. `branch-flow.py base` prints `main` for a `hotfix/*` branch, so the PR goes there.
3. Once a person merges it, `make backmerge` pushes `backmerge/<stage>-<sha7>` at main's SHA and opens one PR from it to
   staging and one to dev.
   - A conflict is resolved on that branch, never on `main`.
   - It skips a stage that already has the fix, and names a back-merge PR that is already open.
4. **The back-merge is mandatory.** `make promote` refuses, in both directions, while main has commits staging or dev lack.
5. `make flow` shows nothing missing once both are merged.
6. `make tag VERSION=x.y.z`: a hotfix is a release too.

A fix that can wait goes the safe way: as a change to dev, promoted as usual.

## The version tag
`make tag` runs once a person has merged. It puts an annotated `vX.Y.Z` on the remote's main, with the new `changelog.d/` fragments
as its message. It takes the version from, in order:
1. `VERSION=x.y.z`;
2. the fragments that name one right after the date (`- 2026-11-02 · 1.4.0 · …`), the highest;
3. a `VERSION` file on main.

A fragment in the plain form (`- 2026-11-02 · <slug> · PR #n · …`) names none, and neither source 2 nor 3 ever tags below the
last version, so a stale one asks you for `VERSION=`. The `VERSION=` given to `make promote TO=main` only labels the PR: repeat it
at `make tag`. It refuses a tag that exists and says so when there is nothing new. The first tag is yours: with no tags at all,
`make flow` does not ask for one.

## What `make flow` reports
- How many commits wait at each stage.
- The commits on main since the last tag, with `make tag`.
- **Drift**: non-merge commits a later stage has and an earlier one lacks. Each comes with its fix:
  - `make backmerge`, or merging the open back-merge, when the commits came from main;
  - otherwise a PR from staging to dev with a merge commit.
- The merge commits that promotions leave behind do not count.

## Changelog
The release notes are the new `changelog.d/` fragments, written into the release PR's body. If your project also renders
`CHANGELOG.md`, run `make changelog` in a change PR to dev before `make promote TO=main`. Main and staging take no commits of
their own.

## What it takes from Gitflow
Saúl Pérez's decision, 2026-11-02: the flow of main, staging and dev, with the best of Gitflow. Atlassian's tutorial
(https://www.atlassian.com/git/tutorials/comparing-workflows/gitflow-workflow, read 2026-11-02) itself warns: «Gitflow is a legacy
Git workflow … Gitflow also can be challenging to use with CI/CD. This post details Gitflow for historical purposes», and also says
«The workflow is great for a release-based software workflow».

| From Gitflow | Here |
|---|---|
| main «tagged with a version number» at each release | **taken**: `make tag`, after the person's merge |
| a hotfix based on main, merged into main and back into the development line | **taken**: `make hotfix`, `make backmerge`, and mandatory: no promotion runs without it |
| the names `feature/`, `hotfix/` | **taken**, with `fix/` for a fix on dev |
| `release/*`, a short-lived branch cut from develop as the stage | **left out**: staging here is permanent, because that is what Odoo.sh and an environment wired to a branch have, and it is simpler for a small team. Full Gitflow fits a product with scheduled releases or several supported versions at once, which this flow does not model |
| `support/*` | **left out**: the page only names its prefix, with no procedure |
| the `git-flow` extension (`git flow release finish`) | **left out**: it merges locally, and here a person merges by PR |

## How an existing project adopts it
1. Bring the harness in: `make harness-update SRC=<harness>`. It adds `scripts/branch-flow.py`, the recipes and the
   `promote` skill. Your `harness.json` is yours and is not touched.
2. Make sure the three branches exist on `origin`. A person creates any missing one once, usually from `main`.
3. Add `branch_flow` to `harness.json`, with your names and your suite commands. Run `make flow`.
4. Set the remote's **default branch** to the dev branch. A `gh pr create` without `--base` then lands there too, and so do
   the tools that read `origin/HEAD`.
5. Turn on server-side **protection** for the three branches.
   - Changes only by PR, with required status checks, and approvals on staging and main.
   - Keep merge commits allowed, and «Require linear history» off: promotions and back-merges need them, and a squash never
     clears the check that a hotfix came back.
   - **Restrict deletions**, or turn off «Automatically delete head branches». A promotion PR's head is a stage branch, and that
     setting would delete it on merge. `make promote` warns when it is on.
   - «Require approval of the most recent reviewable push» and «Dismiss stale approvals» keep an approval from covering a head
     that moved.
   - On GitHub that is a branch ruleset. On Bitbucket it is branch permissions plus merge checks, and enforcing merge checks is
     a Premium feature there. The harness's guard is local; the remote's protection is the one that holds.
6. Retarget open change PRs to dev. `make check-prs` prints `gh pr edit <n> --base <dev>` for each one on staging or main.

**Odoo.sh.** Its own drag-and-drop between stages merges outside this flow, with no `Tested SHA` and no gate. Pick one per
project: promote only by these PRs, or let Odoo.sh merge and do without the record.

## What it does not do
- It does not deploy or publish releases.
- It does not configure the remote's protection.
- It cannot prove someone looked at staging. It records the name given and the tested SHA where the person merging reads
  them.
- One `harness.json` describes one repo's branches. A project that drives several nested repos, each with its own three
  branches (a client repo per folder), runs the recipes in each repo with its own `harness.json`. A per-repo configuration
  from a parent project does not exist yet.

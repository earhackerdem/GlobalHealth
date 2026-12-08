---
name: epe-orchestrator
description: The main session as an orchestrator of headless sessions: each request goes to a `claude -p` child that runs /epe-autopilot to a PR, in the main checkout or its own worktree, with a brief (literal request, what is verified, where it works, shared files, a fixed delivery contract). The child is launched detached with a forbidden list taken from harness.json (gh pr merge, force, reset --hard, pushes to protected branches, blocked_commands) and supervised hooks that stop a merge onto a protected branch. Every wait returns within 15 minutes (FINISHED, STALLED or HEARTBEAT), progress is read as a few lines (never the raw transcript), and the PR is verified before reporting. Merging stays human. Use when the user says "/epe-orchestrator", "orquestador de orquestadores", "modo headless", "pídele a otra sesión", "delegate to a headless session", or brings several large requests while their context is filling up.
argument-hint: <one or more requests; each becomes one child>
---

# /epe-orchestrator — one main session, one headless child per request

The main session stops doing the work and starts handing it out. Each request goes to a `claude -p` child that runs
`/epe-autopilot` end to end in its own checkout. The main session writes the brief, reads three-line summaries and
verifies the PR. Its context grows by a few thousand tokens per child, not by the child's 250 turns.

**Measured at birth** (odoo-harness, Saúl Pérez, 2026-11-01). Saúl asked: «tú serías una sesión principal que en modo
headless pide a otra que se encargue de las peticiones … el orquestador de orquestadores». The main session did it by hand,
with two children in parallel:

| Child | Where | Duration | Turns | Cost | Outcome |
|---|---|---|---|---|---|
| A, the branch panel | main checkout, Docker | 54 min | 257 | 21.76 USD | PR #37, reviewed and archived |
| C, skills by version | worktree `../.wt-skills-por-version` | 45 min | 253 | 22.62 USD | PR #36 |

The main session spent a few thousand tokens per child: the brief, the progress lines and the final check.
`scripts/orchestrate.sh` makes those steps generic.

## When to use it, and how it splits with /epe-autopilot
- **Use it** when the person brings several requests at once, or one large request while the main context is already
  full. Use it too when one request needs a resource the main session should not hold, like Docker or a long suite.
- **When not to use it.** A request that one session closes in a few turns does not pay for a child. A typo, a memory
  entry or a single-file fix is done inline. A medium change that fits the current context runs under `/epe-autopilot`
  in this same session. The measured price is ~20 USD and ~50 minutes per request taken to a reviewed PR.
- **Who does what.** The child runs `/epe-autopilot`, so the delegation table there applies to it word for word. The
  main session orchestrates: it never edits the child's files, never merges, and never reports the child's word without
  checking it.

## Procedure
0. **Preflight.** Start from a clean tree and run `git fetch`. Run `make worktrees` to see live and zombie worktrees.
   Decide which requests run in parallel and which wait for another child to merge first.
1. **Where each child runs.** Put one child in the main checkout: the one that needs its local resources (Docker,
   ports, data that git ignores). Every other child gets its own worktree:
   `bash scripts/orchestrate.sh worktree <slug> <type>/<slug> [--link <ignored path>]...`. That creates `../.wt-<repo>-<slug>`.
   The leading «.» keeps it out of listings of the projects folder. The branch is new, cut from
   `python3 scripts/branch-flow.py base --ref` (the dev branch under `harness.json → branch_flow`, the default branch
   otherwise), and the child's PR targets the same base.
   - A worktree has nothing that git ignores: no `.env`, no `.claude/profile.env`, no data folders. The script
     symlinks `.env` and the profile, plus each `--link`, from the main checkout. A `dir/` pattern in `.gitignore`
     does not ignore a symlink to a directory, so the script adds `/<path>` to `info/exclude` whenever
     `git status` shows the link.
   - A worktree's hooks read `harness.json` and `profile.env` from the **main** checkout (`.claude/hooks/_config.py`
     `root()`). If the child changes `harness.json`, its own hooks do not see that change until it merges.
   - A child in the main checkout should leave it on the branch it started from; four did not (measured 2026-11-02).
     When a child ends or is stopped with a clean tree on another branch, the launcher puts it back on its starting
     branch and says so («checkout: put back on main»); `resume` takes it to the child's branch again first. A dirty tree
     is left as it is, with a warning.
2. **Write the brief**, one per child, from [the template](brief.md), in the person's language. It holds:
   - the literal request;
   - what you already verified, with `file:line` (spend an Explore subagent here, not the main context);
   - where the child works and what it must not touch;
   - the **shared files** (files another child also edits) and the shared resources;
   - the person's literal constraints;
   - in a **public repo** (`gh repo view --json visibility` says PUBLIC), the constraint that no client name of any project
     goes into files, commits, the PR, the inbox or the journal, with the names written only in the brief and a grep of
     the diff and the commit messages before every push. Measured in this repo (2026-11-02): a child wrote a client's name
     into an inbox note, because the brief said nothing and AGENTS.md's «nothing confidential» did not reach a note;
   - the assigned number and version, when children each bump one;
   - the **Delivery contract**: fixed sections, `git status` clean and the branch pushed before the report, and
     `BLOCKED:` when something needs a decision only the person can take;
   - the **turn rule**: in `claude -p`, a turn that ends with nothing pending ends the session, so the child must never
     end a turn waiting; if a subagent already returned, it carries on by itself, and its last message is the report or
     BLOCKED. Measured in odoo-harness (run A0, 2026-11-01): a child closed its turn with «Sigo esperando
     el lote 2 del subagente» after the subagent had returned, and ended with 1 of 5 stories after 38 min and 11.50 USD;
     with the rule in the brief the next three runs finished. The brief says it as
     «never end a turn waiting … carry on yourself»;
   - **no watcher of its own**: a background wait the child starts can wake it after its report, and its reply to that
     notification becomes the last result (odoo-harness child F). The orchestrator watches; a child that launched one stops
     it before the report.
3. **Launch in the background**, with the Bash tool, `run_in_background: true` and `timeout: 1200000`:
   `ORCH_DIR=<your scratchpad>/orq bash scripts/orchestrate.sh launch <cwd> <brief.md> <name>`.
   - It starts the child **detached** and then waits for it like `wait` (step 4), so the command itself returns within
     15 min.
   - It runs `claude -p` in `<cwd>` with `--output-format stream-json --verbose` and
     `--permission-mode bypassPermissions`. In a folder whose trust dialog was never accepted, `-p` ignores the
     project's `permissions.allow` (measured: «Ignoring 31 permissions.allow entries … not been trusted»), and
     `acceptEdits` stalls there.
   - It passes `--disallowedTools` with `orchestrate.sh deny`. That list holds `gh pr merge` and the `gh api` merge
     endpoints, force push, `reset --hard`, `branch -D`, `gh repo create/delete`, a push to each
     `harness.json → protected_branches` (and each `branch_flow` stage) and each `blocked_commands` entry that reduces to a
     glob. An entry may carry its own `"deny": [globs]`. Deny rules hold in bypass mode.
   - `git merge` is not in the list (C-22). A glob cannot see the branch, so it also denied bringing main into the child's
     own branch, and children did that merge anyway with `git pull --no-rebase origin main`. The `guard-commands` hook
     reads the branch instead: it stops a merge or pull onto a protected or stage branch (following `cd`, `git -C` and a
     `checkout` earlier in the same command) and lets `git merge main` on the child's branch through.
   - The child's hooks run supervised (`HARNESS_PROFILE=supervised`), so `guard-commands` blocks instead of warning.
     NAME and ROLE still come from the profile. `/epe-autopilot` approves its plan by delegation, so `gate-plan`
     does not stop it. `ORCH_HOOKS_PROFILE=autonomous` opts out; then a merge onto main only warns, and the push that
     would publish it stays denied.
   - It refuses a dirty `<cwd>`, a name already used, and a second live child in the same `<cwd>`.
   - `ORCH_BUDGET_USD` caps the child's spend (`--max-budget-usd`). `ORCH_MODEL` picks its model, `ORCH_ADVISOR` its
     advisor (`--advisor`) and `ORCH_EFFORT` its effort (`--effort low|medium|high|xhigh|max`; another value exits 2 before
     anything starts; `resume` runs the same level). Without them the child takes the machine's settings, including the
     optional `make model-profile MODELS=economy` (docs/models.md), which a worktree reads from the main checkout.
   - **Say model and effort, in the launch and in the brief** (C-23, Saúl Pérez, 2026-11-04). A child with no `ORCH_EFFORT`
     ran at the person's own level, which on the author's machine was `high`, unannounced. Launch with `ORCH_EFFORT=medium` by
     default: measured, `high` found nothing `medium` missed in a review and cost 50 % more tokens (docs/models.md § effort).
     Use `high` only when an error costs: security, data, money. `xhigh` for a long, hard, critical task you will leave alone.
     The brief's «Model and effort» line says which, so the child and the report agree. `CLAUDE_CODE_EFFORT_LEVEL` in the
     environment overrides all of it. `progress` and the heartbeat show `5h window: a% → b%`, the plan's 5-hour utilization
     over the run (the account is shared, so other sessions count).

   Then **wait for the notification without polling**: no `sleep` loops, and no reading of `<name>.jsonl`.
4. **Every wait has a heartbeat.** Born in odoo-harness (Saúl Pérez, 2026-11-01): suites launched with `&` inside a
   foreground command kept a session waiting ~3 hours for a wake-up that never came. A hung child is the other way
   to wait forever: it never writes its result. So `launch`, `resume` and
   `bash scripts/orchestrate.sh wait [<name>...]` exit within **15 min at most** (`ORCH_HEARTBEAT_S`, capped at 900)
   with one line. The silence of a run counts from its start or the jsonl's last write, whichever is later, so a resumed
   child is not «silent» since its previous run (before C-22: STALLED at 36403 s right after a resume):

   | Line | Meaning | What you do |
   |---|---|---|
   | `FINISHED <n>` | its run ended | step 5: read and verify |
   | `STALLED <n>` | its jsonl has been silent for `ORCH_STALL_S` (default 1500 s) | look at its summary; `stop <n>`, then `resume <n> <follow-up.md>` (it keeps its context), or say why not |
   | `HEARTBEAT` | 15 min passed, with a summary line per live child | three lines to the person, then `wait` again |
   | `IDLE` | no child is running | nothing to wait for |

   - Set `ORCH_STALL_S` above the child's longest tool run. A suite of 8 minutes writes nothing while it runs.
   - Run `wait` the way you ran `launch` (background, `timeout: 1200000`). The tool kills a command at its timeout, and
     with it any detached child (measured, Claude Code 2.1.303). The 15-minute cap keeps every wait below that timeout.
   - `resume` runs `claude -p --resume <session id>` with the same forbidden list and hooks profile. The child keeps its
     context, and the summary shows only the resumed run.
   - A bare `wait` also reports a child that ended since the last wait, once. `wait <name>` must run where `ORCH_DIR`
     resolves.
   - The same rule holds outside the orchestrator. Never `&`, `nohup`, `disown` or `setsid` in a foreground command to
     wait for something. `guard-commands` refuses them in both profiles unless the call has `run_in_background: true`.
5. **Read progress**, only when the person asks or the child has finished:
   `bash scripts/orchestrate.sh progress <name>` prints tokens (counted once per message), tools, the last tool and
   text, the result (turns, minutes, USD), each **denied** command and a branch or dirty-tree warning. Pass the person
   three lines. `--final` adds the child's delivery contract: the run from its first result that reads like a report
   (more than 3 lines, or a `BLOCKED` ending), then every later result marked as a later reply, and a warning when no
   result looks like a report (the child may have ended its turn waiting). One run can hold several results; the line sums their turns and minutes, and
   its USD is that run's cost (after a `resume`, plus the session's total), never a sum of results: each one repeats the
   cumulative total (measured, C-19). The raw transcript never enters the main context.
6. **Verify before reporting**, because this is where the orchestrator earns its cost:
   - `gh pr view <n> --json mergeable,mergeStateStatus,headRefName,commits` should show MERGEABLE/CLEAN;
   - re-run the change's new test yourself in the child's checkout;
   - look at one screenshot when the change is visible;
   - check 2-3 of its `file:line` citations;
   - `git -C <cwd> status -sb` should be clean, on the starting branch for the main checkout, with the branch pushed.

   A small gap you fix yourself, in a commit on the child's branch. A large one gets a new child, or the same one through
   `orchestrate.sh resume <name> <follow-up.md>` with a short brief that names the PR.
7. **Report.** One block per child: the PR and its state, what you verified and how, the child's decisions by
   delegation (vetoable), its cost, and what is left for the person. List the merges in order: which PR goes first
   and where two PRs will conflict.

   **Then close the main session too.** A long orchestrating session is the costliest thing in the room: measured 2026-11-04 in
   a derived project, one on Opus with 21 compactions was 34 % of a day's spend, more than any child (`memory-compaction.py notify`
   now prints `N compactions in this session` from 3). When you report a batch and the session carries ≥ 3 compactions or this is
   not its first batch, propose to the person `/epe-memory` and then `/clear`. The next batch starts in a new session that reads the repo
   (`make inbox`, the PRs, the journal), not this one's memory. Only when **no child is still live**, because `wait` and
   `resume` need the `ORCH_DIR` of this session: if the scratchpad goes away with it, say in the report which `ORCH_DIR` the next
   session must use (or that every child is FINISHED and verified, so none is needed).

## Concurrency
- **One child per checkout.** The launcher refuses a second live child in the same `<cwd>`. Every extra child gets
  a worktree.
- **Shared resources** (Docker memory, ports, databases, quota) are capped in every brief: «no more than N builds up
  at once», «only 127.0.0.1».
- **Shared files.** When two children edit the same file, even on different lines, each brief names that file and the
  other child, and the report gives the merge order. Version bumps and change numbers are assigned up front, one per
  child (C-17 → 0.4.6 and C-18 → 0.4.7 ran this way in the mother). A conflict is reported in the PR, never resolved
  by stacking PRs or rebasing on the other child's branch.
- `ORCH_DIR` holds `<name>.jsonl`, `.err`, `.meta` and `.deny`. Put it in the orchestrator's scratchpad.
  Note that the default `.harness/orchestrate` sits inside the main checkout. It is ignored by git, but a child working there can read the other children's transcripts, and with
  them their briefs (client names included). So set `ORCH_DIR` whenever a child runs in the main checkout.

## What the guardrails do not catch
Deny rules match the command text as written, subcommand by subcommand. They cover `refs/heads/<branch>`, `--mirror`,
`gh -R … pr merge` and the `gh api` merge endpoints, but they miss:
- `bash -c "…"`, and a script that pushes on its own;
- a bare `git push` while the child sits on `main` (worktree branches are cut with `--no-track`, so theirs never
  points at `main`);
- options before the subcommand (`git -c k=v push`), bundled flags (`git push -fu`), and `git reset -q --hard`;
- `git push origin --delete <branch>`.

The second layer is the `guard-commands` hook, supervised and regex-based. It sees through git's global options and
bundled force flags, and it is the one that stops a merge onto a protected branch: it reads the branch when the command
starts, so a script that switches and merges on its own, a git alias, a source read from stdin (`… | xargs git merge`),
or a branch moved without a merge (`git branch -f`, `git update-ref`, `git fetch origin x:main`, a rebase, a cherry-pick
or a commit while on main) gets past it. A merge it cannot place
(`git -C "$WT" merge x`) is refused. The third is the PR: merging is always a person's.

A `blocked_commands` regex becomes globs, one per alternative, unanchored like the hook's search (`*just deploy-*`).
One with a lookaround (`(?!test_)`) or a quantified literal does not reduce: it is named at launch and left to the
hook. The wait rule does not see `tmux new -d` or `screen -d`.

## Antipatterns
- reading the raw `.jsonl` into the main context;
- `sleep` loops while a child runs, or a wait with no heartbeat;
- two children in one checkout;
- a brief with no shared files and no delivery contract;
- reporting what the child said without the step-5 check;
- a child that ends dirty on a feature branch in the main checkout (clean, the launcher puts it back);
- running a change's `check.sh` by hand with a guessed argument: `make checks` (or `make checks ONLY=C-17`) gives each one
  the argument its `Usage:` line declares;
- a child for a request one session closes in ten turns.

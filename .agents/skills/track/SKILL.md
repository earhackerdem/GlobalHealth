---
name: track
description: Picks and runs the project's lane, for any stack - harness.json → track mvp (near-waterfall and fast - discovery, a mock as a committed HTML or Claude Artifact plus a prompt for other AI design tools generated from the PRD, a PRD with stories, Given/When/Then criteria and NFRs, a tech brief that suggests boring technology, then build with the test gates deferred out loud per change) or quality (the same PRD, full EPE with TDD, the agent-run validation, dev → staging → main, the NFR budget proven). Says what each lane relaxes, checks the project is ready for it, and runs the MVP gate - a person's approval, never delegated - that switches mvp to quality with a ledger row and a debt list. Use when the user says "/track", "MVP", "prototipo rápido", "carril", "lane", "track mvp", "track quality", "MVP aprobado", "approve the MVP", or triage asks for the lane.
argument-hint: [mvp | quality | status | approve]
---

# /track — MVP or Quality: how fast, how safe, written down

A project picks one lane in `harness.json → track`. Without the key nothing changes (the harness as before 0.5.0). The lane
changes **which test gates run**, never the plan gate, the review or the human merge, and every relaxation is visible: in each
change's story (`**Track:** mvp`), in the gates' own output, and at every session start. The why, the full table and the
sources: [docs/tracks.md](../../../docs/tracks.md).

| Gate | mvp | quality |
|---|---|---|
| plan approved before code (`gate-plan`) | on | on |
| red before green (`make tdd-check`) | deferred → `product/debt.md` | on |
| validation's six break categories (`make validation-check`) | deferred → `product/debt.md`; the happy case and the agent's result stay | required |
| tester/implementer barrier (`guard-tests`) | unused: plans run `single` | on: `harness.json → tests` |
| branch flow dev → staging → main (`branch_flow`, C-20) | off: one PR to the default branch | expected |
| NFR budget (`product/technical-brief.md`) | recorded | proven: each exploration cites it |
| review and a human merge | on | on |

`make track` prints this for the project's lane; `make track-check` says what the lane still lacks.

Saúl Pérez's decision (2026-11-02): «MVP con pruebas de caso feliz». The agent runs the happy case of each criterion in mvp.

## Choosing (ask once, with the trade-off in one line)
- **mvp** when the question is «is this the right product?»: a stakeholder must click something before anyone invests in
  quality. Fast, and honest about it: what it does not test is listed, not forgotten.
- **quality** when the product is already agreed, or it touches money, health, personal data or a client's production: the
  cost of a defect is higher than the cost of the tests.
- In doubt, **quality**: going mvp → quality is a gate; going back is refused.
Record it: `make track TO=mvp` or `make track TO=quality` (a ledger row in `product/track.md`). Then commit on a branch and PR.

## The MVP lane, in order (near-waterfall)
1. `/product-discovery`: catalogs, states, processes, roles; closed by a navigable mock with mock data. The mock's HTML is
   committed in `product/prototipos/<slug>.html`. In Claude Code, offer to publish it as a **Claude Artifact** for the
   stakeholder to click (private by default; only if the person wants a link): the repo file stays the source of truth.
2. `/product-brief` (one page) if there is none, then `/product-prd`: the PRD with stories, a Given/When/Then criterion
   under each one (Dado/Cuando/Entonces also read), and NFRs. In this lane write the PRD even for one person: it is the
   whole spec of the MVP.
3. `make design-prompt`: `product/design-prompt.md`, one tool-agnostic prompt generated from the PRD (every story and criterion
   verbatim, the roles, the UI NFRs, mock data only, a badge per element with its criterion id), and how to paste it in Claude
   Artifacts, v0, Lovable, Bolt, Figma Make or Google Stitch. The mock built from it replaces the discovery one; regenerate after
   every PRD change (`make track-check` says when it is stale).
4. `/product-tech-brief`: the team's existing stack first (if one exists, it wins); otherwise candidates favouring **boring**
   technology, at most three innovation tokens, versions checked at a dated source.
5. `make track-check` → ready, then build one story per change (`make epe-new` stamps `**Track:** mvp`): plan approved, code,
   the happy case of each criterion run by the agent, review, PR. `make tdd-check` and the break categories say «deferred», out
   loud. A change that should be tested anyway removes its stamp: nothing forbids more quality.
6. **The MVP gate.** The stakeholder approves the MVP. Then **a person** runs
   `make track TO=quality APPROVED_BY="<their name>"` (or gives their name for this approval). It writes `track: quality`, adds
   `branch_flow` (`dev`, `staging`, the default branch; no `checks` yet, so `make promote TO=staging` asks for them) unless the
   project has one or passes `NO_FLOW="<reason>"` (a default branch already called `dev` or `staging` is refused: write
   `branch_flow` with your names), lists every mvp change in `product/debt.md` (`open`), and appends the ledger row with the
   name and the commit. It creates and pushes nothing: it prints the branch commands. **«MVP approved» is never delegated**: no
   agent writes `APPROVED_BY` with a name the person did not give for this approval, not even under `/epe-autopilot`, and
   `APPROVED_BY` counts only on make's command line (a name exported by the shell is refused).
7. After the gate: create the stage branches (with the person's go-ahead), run `make flow`, declare `branch_flow.checks`, fill
   `harness.json → tests`, and pay the debt: each open row is a quality change that writes the tests of that change's criteria
   red → green and the break categories of its `validation.md`, then sets the row to `paid by <change>`.

## The Quality lane
The same PRD (stories, criteria, NFRs) and tech brief, then the full cycle: `/epe-1-explore` starts from the NFR budget,
`/epe-2-plan` with `test→impl` for code tickets, `/epe-3-execute` with red before green (`make tdd-check`) and the agent-run
validation with the six break categories (C-18), change PRs to dev, then `make promote TO=staging` and `make promote TO=main`
(`/promote`, the one main/staging/dev flow of `docs/branch-flow.md`).
`make track-check` asks for `harness.json → tests`, an NFR budget row, `branch_flow` with its `checks`, and lists open MVP debt.
A promotion's body says `deferred (track mvp …)` next to a change that still owes its break cases.

## Rules
- Any stack. Nothing here assumes a language: the lane changes gates, the stack comes from `/product-tech-brief`.
- A hand edit of `harness.json → track` is not a switch: `make track-check` and the session line name the mismatch with the
  ledger, and the switch still asks for `APPROVED_BY`.
- quality → mvp is refused by `make track`: relaxing a quality project is a decision in `memory/decisions/`, then a hand
  edit of `harness.json` and a ledger row by hand in `product/track.md` (`| <date> | quality | mvp | <name> | <sha7> |
  D<n> |`), in one reviewed PR. Until both agree, nothing is relaxed.
- The command-line rule stops a name sitting in the environment, not an agent: a Bash call is a command line too. The real
  guard is the rule above and a person reading the ledger row in the PR. A `MAKEFLAGS` exported by the shell also reads as
  the command line (C-20's `ACCEPTED_BY` shares it).
- With `engine: openspec` there is no `story.md` to stamp: the gates run in full (docs/tracks.md).

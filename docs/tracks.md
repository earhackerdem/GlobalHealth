# Two lanes: MVP and Quality

For a project of any stack that wants to say, once and on the record, how fast and how safe it goes. Two lanes, one key in
`harness.json`:

```json
"track": "mvp"
```

`mvp` or `quality`. Without the key nothing changes: the harness runs as it did before 0.5.0. The skill that walks either lane is
`/track`; the recipes are `make track`, `make track-check` and `make design-prompt`.

## What each lane changes
| Gate | mvp | quality |
|---|---|---|
| plan approved before code (`gate-plan`) | on | on |
| red before green (`make tdd-check`) | deferred → `product/debt.md` | on |
| validation's six break categories (`make validation-check`) | deferred → `product/debt.md`; the happy case and the agent's result stay | required |
| tester/implementer barrier (`guard-tests`) | unused: plans run `single` | on: `harness.json → tests` |
| branch flow dev → staging → main (`branch_flow`, C-20: `docs/branch-flow.md`) | off: one PR to the default branch | expected |
| NFR budget (`product/technical-brief.md`) | recorded | proven: each exploration cites it |
| review and a human merge | on | on |

**The MVP has happy-case tests.** Saúl Pérez's decision (2026-11-02): «MVP con pruebas de caso feliz». The agent runs the happy
case of each criterion; the red-before-green discipline and the break categories are what wait for the MVP gate.

**What MVP relaxes is the test gates, nothing else, and never quietly.**
- A gate relaxes only for a change whose `story.md` says `**Track:** mvp`. `make epe-new` writes that line from `harness.json`,
  so the relaxation is in the diff of every PR.
- It relaxes only while the project is mvp, or while that change's row in `product/debt.md` is open. A quality project cannot be
  relaxed by stamping one story.
- The gates say it: `tdd-check: SKIPPED (track mvp) …`, and `validation-check` lists each category as `deferred (track mvp)`.
- The session start says it: the SessionStart hook prints the lane, what it defers and the MVP gate command.

## The MVP lane: near-waterfall, fast
1. **Discovery** (`/product-discovery`): catalogs, states, processes, roles, and a navigable mock with mock data, committed as
   `product/prototipos/<slug>.html`. In Claude Code it can also be published as a Claude Artifact for the stakeholder to click
   (private by default, only if the person wants a link). The repo file stays the source of truth.
   **The mock-first loop** (mock-primero): catalogs first, then the screens where they meet, every screen marked with
   `data-seccion`; `make mock-feedback FILE=…` adds a feedback box per section, the capture order, what data is
   simulated and what is real, and "Copy feedback" / "Approve mock". The person reviews, pastes the feedback in the
   chat, the agent applies it and refreshes the layer (`CAMBIOS="…"` shows what changed); the approval is recorded with
   `make mock-aprobar FILE=… APROBADO_POR="<name>"` and carries the mock's fingerprint. `make track-check` refuses the
   `mvp` lane without an approved mock, or when a mock changed after its approval. Re-running the layer never voids an
   approval; changing a screen does.
2. **PRD** (`/product-prd`): stories, a Given/When/Then criterion under each one, and NFRs. In this lane the PRD is the whole
   spec, even for one person.
3. **Design prompt** (`make design-prompt`): `product/design-prompt.md`, generated from the PRD. The mock built from it replaces
   the discovery one, and it never drifts from the PRD (`make track-check` says when the prompt is stale).
4. **Tech brief** (`/product-tech-brief`): the team's existing stack first; otherwise candidates that favour boring technology.
5. **Build**, one story per change, with the test gates deferred as above.
6. **The MVP gate**: the stakeholder approves the MVP, and a person runs
   `make track TO=quality APPROVED_BY="<their name>"`.

## The MVP gate, and what the switch does
`make track TO=quality APPROVED_BY="<name>"`:
- writes `track: quality` in `harness.json`;
- adds `branch_flow` with `dev`, `staging` and the default branch, and no `checks`, so `make promote TO=staging` refuses
  until the project declares its suites. It keeps a `branch_flow` that exists. `NO_FLOW="<reason>"` skips it, on the record. A
  default branch already called `dev` or `staging` is not a valid flow: it refuses, writes nothing, and asks you to write
  `branch_flow` with your own names;
- lists every change stamped mvp in `product/debt.md`, with its criteria, `open`;
- appends a row to `product/track.md`: date, from, to, who approved, the commit;
- creates and pushes nothing. It prints the branch commands for the person to run, or to approve.

**Never delegated.** `APPROVED_BY` counts only on make's command line; a name exported by the shell is refused. An empty name is
refused. No agent writes a name the person did not give for this approval, not even under `/epe-autopilot`; C-20's
`ACCEPTED_BY` follows the same rule. A hand edit of `harness.json → track` is not a switch: `make track-check` and the session
line name the mismatch with the ledger, nothing is relaxed while they disagree, and the switch still asks for the name.
quality → mvp is refused by `make track`. Relaxing a quality project takes three things in one reviewed PR:
- a decision in `memory/decisions/`;
- a hand edit of `harness.json`;
- a ledger row by hand in `product/track.md` (`| <date> | quality | mvp | <name> | <sha7> | D<n> |`).

The command-line rule stops a name that sits in the environment, not an agent: a Bash call is a command line too. The real guard
is the rule and a person reading the ledger row in the PR. A `MAKEFLAGS` exported by the shell also reads as the command line,
and C-20's `ACCEPTED_BY` shares that limit.

After the gate, each open debt row is paid by a quality change. That change writes the tests of the MVP change's criteria
red → green, and the break categories of its `validation.md`. Then it sets the row to `paid by <change>`. Until then the
MVP change keeps passing its own gates (its history stays readable), and the debt is listed at every session start and by every
`make track-check`.

## The Quality lane
The same PRD (stories, criteria, NFRs) and tech brief, then the full EPE cycle:
- the exploration starts from the NFR budget;
- the plan uses `test→impl` for code tickets;
- execution runs red before green and the agent-run validation with the six break categories (docs/validation.md);
- change PRs go to dev and promotion PRs to staging and main (`/promote`, `docs/branch-flow.md`).

`make track-check` asks for `harness.json → tests`, an NFR budget row, and `branch_flow` with its `checks`. There is one flow,
main/staging/dev (`docs/branch-flow.md`):
1. Create the `dev` and `staging` branches once, as the switch prints.
2. `make flow` validates what the switch wrote and shows what waits at each stage.
3. Declare `branch_flow.checks`; until then, `make promote TO=staging` refuses.
4. `make promote TO=staging` then runs each change's validation and your suites. `DRY_RUN=1` prints the PR body without opening it.

**Open debt travels with the promotion.** A change that still owes its break cases passes the gate, and the promotion's body says
`deferred (track mvp …)` next to it. Once its debt row says `paid by <change>`, that change needs its cases to be promoted.

## Boring technology, BMAD-style
`/product-tech-brief` always asks first what the team already runs, and an existing stack wins. Without one, it proposes 2-3
candidates biased to boring technology.
- Each candidate counts its innovation tokens (its non-boring choices), at most three. The rule is Dan McKinley's: «Let's say every
  company gets about three innovation tokens» (https://mcfunley.com/choose-boring-technology, 2015-03-30, read 2026-11-02).
- It names the versions it checked, with a dated source. BMAD's architect does the same: «favoring boring technology» and
  «Verify any named technology's current version and fit on the web before binding it»
  (`skills/bmad-agent-architect/SKILL.md`, `skills/bmad-architecture/SKILL.md`, https://github.com/bmad-code-org/BMAD-METHOD,
  read 2026-11-02).
- BMAD has no prototype lane: it sizes how much planning a change gets, not how much testing. The MVP lane keeps the planning and
  defers the tests.

## The design prompt and the tools it is pasted in
`make design-prompt` writes one tool-agnostic prompt: goal, users, stories with their criteria, the UI-facing NFRs, names from
the glossary, and rules (mock data only, a badge per actionable element with its criterion id, the states each criterion
implies, the stories' language, screen by screen). It is plain text because every tool takes plain text; attachments, Figma frames
and URLs differ. All read 2026-11-02:

| Tool | Takes | Builds | Source |
|---|---|---|---|
| Claude Artifacts | text; a design system in CLAUDE.md or a theme file | a single HTML page, no backend, scripts from a few CDNs, ≤ 16 MiB | https://code.claude.com/docs/en/artifacts |
| v0 | text, screenshots, mockups, Figma designs, ZIP | Next.js, React, TypeScript, Tailwind CSS, shadcn/ui | https://v0.app/docs/faqs |
| Lovable | text and up to 10 files per message (images, PDF, Office, `.fig`, code, MD, CSV, ZIP) | TanStack Start (the default since 2026-05-13) | https://docs.lovable.dev/features/projects/chat.md · https://docs.lovable.dev/features/upgrade-to-tanstack-start.md |
| Bolt | text; images, PDF, TXT, CSV, MD, code; one Figma frame | any JavaScript framework, Node.js backend | https://support.bolt.new/building/upload-files.md · https://support.bolt.new/integrations/figma.md |
| Figma Make | text; frames or components, one per prompt; images; files; a URL; `guidelines.md` | React (`App.tsx`) | https://help.figma.com/hc/en-us/articles/31304412302231 |
| Google Stitch | natural language; images, text or code as context; a design system from a URL | HTML per screen and DESIGN.md | https://blog.google/innovation-and-ai/models-and-research/google-labs/stitch-ai-ui-design/ |

The mock any of them builds is disposable. It validates the flows with the stakeholder; it does not choose the production stack.

## Limits
- With `engine: openspec` there is no `story.md` to stamp, so the gates run in full.
- `track.py` rewrites `harness.json` with 2-space indentation and key order kept. A hand-aligned file loses its alignment.
- The gates prove a change was stamped and the debt was listed. They cannot prove anyone pays it. That is what the session line
  and `make track-check` keep saying.

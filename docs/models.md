# Models: an optional profile, a Haiku agent for clicks, and what is not measured yet

The harness imposes no model. Claude Code starts on your account's default (Opus 5.5 on Pro, Max, Team, Enterprise and the API,
per https://code.claude.com/docs/en/model-config, 2026-11-02) and every agent inherits it, except the three that name their own:
`cold-reader` and `dod-checker` (`model: sonnet`) and `browser-runner` (`model: haiku`, `effort: low`). On top of that, one command switches
**this machine** to a cheaper profile and back. Sources and dates for every claim below: `memory/research/models-and-cost.md`.

## The profile, in two commands
```bash
make model-profile MODELS=economy   # model: sonnet + advisorModel: opus + effortLevel: medium in .claude/settings.local.json
make model-profile MODELS=default   # removes them again (a value you set by hand is kept and named)
make model-profile                  # shows what that file says, and the effort in effect (an estimate)
```
- It writes `.claude/settings.local.json`, the file that is yours in this project and ignored by git; from a worktree, the main
  checkout's, which is the one Claude Code reads there. It never touches the committed `.claude/settings.json`: a project does not
  pick your model.
- New sessions pick it up. `/status` shows which settings files loaded; `--model`, `ANTHROPIC_MODEL` and a managed setting still
  win over the file. The script warns when something set in your shell undoes the profile: `ANTHROPIC_MODEL`; any of the
  four variables that turn feature-flag fetching off, and with it the advisor (`DISABLE_TELEMETRY`, `DISABLE_GROWTHBOOK`,
  `DO_NOT_TRACK`, `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC`); `CLAUDE_CODE_DISABLE_ADVISOR_TOOL`; a third-party provider
  (`CLAUDE_CODE_USE_BEDROCK`, `_VERTEX`, `_FOUNDRY`, `_ANTHROPIC_AWS`); and `CLAUDE_CODE_SUBAGENT_MODEL_FORCE`.
- A model, advisor or effort you set by hand in that file is never lost: `economy` refuses to replace it (exit 2) unless you pass
  `FORCE=1`, and `default` removes only the values `economy` wrote. `CLAUDE_CODE_EFFORT_LEVEL` is warned about too (see the effort
  section).
- `/advisor` and a `/model` choice saved as default write your **user settings** (`~/.claude/settings.json`), which the local
  file outranks: after `economy`, `/advisor off` lasts for that session only. To leave the profile, `MODELS=default`.
- Headless children (`/epe-orchestrator`) read the same file unless `ORCH_MODEL` / `ORCH_ADVISOR` / `ORCH_EFFORT` say otherwise.

## What was measured (odoo-harness, 2026-11-01, n = 1 per arm)
The same client case (5 requirements, a replica instance, headless), once per configuration:

| Arm | Configuration | Cost | Tokens | Scenarios · screenshots |
|---|---|---|---|---|
| A1 | Opus everywhere (today's default) | 19.54 USD | 51.6 M | 7 · 38 |
| B1 | Sonnet + Opus advisor + Haiku forced on every subagent | 6.32 USD (−68 %) | 51.8 M | 3 · 26 |
| C1 | Opus + Haiku forced on every subagent | 9.04 USD (−54 %) | 78.5 M | 4 · 19 |

- The cost fell to a third or a half; **the tokens did not** (B1 the same as A1; C1 +52 %, while applying 12 steps against
  A1's 18). What fell is the price per token.
- **Both Haiku arms verified less** than A1 (3 and 4 scenarios against 7). B1 also changed the main model, so its drop cannot be
  put on Haiku alone; C1 kept Opus and still dropped. [OPINION] That is reason enough not to force Haiku: review, exploration
  and code need to reason, so they keep the main model.
- B1 beat C1 on cost (6.32 vs 9.04 USD) and on applied steps (19 vs 12), not on scenarios (3 vs 4) or criteria covered.
- n = 1 per arm. Agent runs vary a lot between runs: these are trends, not effect sizes.

## What nobody knows yet
- **How each model weighs against the Pro plan's limit is not known.** The limits are shared between Claude and Claude Code and no
  per-model weight is published. If the limit tracks price, the saving on Pro looks like the saving in USD; if it counted raw
  tokens, it would be zero or negative. Measure it with `/usage` on a Pro account, before and after the same change.
- **The targeted variant is not measured**: Sonnet + Opus advisor with Haiku only in `browser-runner` (not forced on every
  subagent) is a recommendation from the numbers above, not a number. odoo-harness will measure it (2-3 runs per arm) and the
  result comes back with a `make harness-update`. Until then, `economy` is an option to try, not the recommended default.

## The effort level, the factor the profile left out (C-23, 2026-11-04)
The model is one dial; the **effort** (`low`, `medium`, `high`, `xhigh`, `max`) is the other, and nothing in the harness set it.
`economy` wrote only `model` and `advisorModel`, so a session ran at whatever the person's own settings said. **[VERIFIED]**
on the author's machine (Claude Code 2.1.317, 2026-11-04): that was `high` — set in `~/.claude/settings.json` and unannounced —
while the default of Opus, Sonnet and Haiku 5.5 is `medium`. Every headless child and every arm of the 2026-11-01 experiment above ran at `high`.

**Precedence** (official doc, https://code.claude.com/docs/en/model-config, read 2026-11-04), first match wins:
1. the `CLAUDE_CODE_EFFORT_LEVEL` environment variable;
2. a level picked in the session (`/effort`, the `/model` picker);
3. `--effort` at launch;
4. settings: the level saved for the model (`modelSettings`) or an `effortLevel` key — `max` is accepted in neither;
5. the model's default (`medium` on Opus, Sonnet and Haiku 5.5).

A skill's or subagent's `effort:` frontmatter applies while it runs, whatever the session level; the environment variable still
beats it. A subagent on **another model** does not inherit the session's effort: without its own `effort:` it runs at its model's
default. The doc also says a top-level `effortLevel` in the user settings file does not count for Opus 5.5. Not stated in the part
read: the rule between a per-model and a general level inside one file, and the `modelSettings` key's format.

**What `make model-profile` does about it.** `MODELS=economy` also writes `effortLevel: medium` into the local file, with the same
protection as the model (a hand-set value needs `FORCE=1`; `default` removes it only while it still reads `medium`). Bare
`make model-profile` prints `effortLevel:` and `effort in effect:`, resolved from the environment, the project's local and committed
files and `~/.claude/settings.json` (per-model before general in each file). **[VERIFIED]** that a project's local `effortLevel:
medium` beat both a user `effortLevel: high` and a user `modelSettings.<model>.effortLevel: high`. **It is an estimate**: `/effort`
and `--effort` are invisible to a script; `claude -p "/effort status"` prints the real level and spends no tokens. It warns when
`CLAUDE_CODE_EFFORT_LEVEL` is set, since that overrides the profile **and** `browser-runner`'s `effort: low`.

**What was measured** (odoo-harness, 2026-11-04; `memory/research/models-and-cost.md`):
| Test | Setup | Result | Limit |
|---|---|---|---|
| T1, a review | Sonnet, read-only, a diff with 6 seeded defects and one correct decoy, **n = 2** per level | `low`, `medium` and `high` all found the 6; `high` brought more noise, flagged the decoy 2 of 2 times (`medium` 0 of 2, `low` 1 of 2) and used 50 % more tokens (125 k against 83 k) | the defects were all reachable: harder ones could change it |
| T2, clicks | `browser-runner` on Haiku, 5 read-only steps in a panel, **n = 2** per level | `low` and `medium` both 5/5; `low` used 24 % fewer tokens (1.05 M against 1.38 M) and 35 % less time (154 s against 235 s); screenshots looked at | one panel, one kind of step |
| a full EPE cycle | Sonnet + Opus advisor at `medium`, headless | 13 criteria, a review round with real findings fixed, 6 suites green, 11.83 USD, ~47 min, Pro window 14 → 55 % | n = 1; the earlier Opus-`high` children cost 16–25 USD on other tasks: a reference, not an effect |
- **[VERIFIED]** `high` found nothing `medium` missed on T1. **[OPINION]** therefore `epe-4-review`'s finders and validators are left at
  the default: no `effort:` there. A harder diff may deserve `high`; it was not measured.
- **[OPINION]** `low` is enough for clicks that someone else already wrote: the agent follows steps and the main session looks at every
  screenshot. That is why `browser-runner` carries `effort: low` (it was `medium` by default on Haiku 5.5).
- **The 5-hour window.** Every `rate_limit_event` of the stream-json carries `rate_limit_info.unifiedWindows.five_hour.utilization`
  (a 0–1 fraction, moving about every 1 %). `orchestrate.sh progress` prints `5h window: first → last` for a run. The account is
  shared, so what else runs in that time counts too.

**The four questions** (from the guide the author reviewed — Fran Salazar's, updated 2026-10-30 — which summarizes the official doc
and the article below; **[OPINION]**, a rule of thumb, not a measurement):
1. Are you iterating on something simple, in the loop? → `low`.
2. Would a hidden mistake cost? (security, data, money, a bug in code you do not know) → `high`.
3. Is it long, hard, critical **and** are you leaving? → `xhigh`.
4. Everything else → `medium`.
Thariq Shihipar, «Using Claude Code: Spending your effort», https://claude.dev/blog/spending-your-effort, 2026-09-25 (read 2026-11-04),
gives a rule of thumb for `low` (quick, in the loop: brainstorming, sketching, easy changes), `medium` (regular engineering work,
a new feature), `high` (verification matters or edge cases: a bug in a brownfield codebase) and `max` (fully autonomous, hard
problems); it gives no guidance for `xhigh`, which the four questions above fill in.

**For headless children** `ORCH_EFFORT=<level>` passes `--effort` and is kept in the meta, so `resume` runs the same level. The
orchestrator's default is `medium`; `high` only when an error costs (`.agents/skills/epe-orchestrator/SKILL.md`).

## The advisor, in the rules that matter here
- `advisorModel` in a settings file, `--advisor` for one session, or `/advisor`. The advisor must rank at or above the main model:
  for a Sonnet 5.5 main that is Fable, Opus 5 or later, or Sonnet 5.5. Haiku 4.5 can't act as an advisor at all, and Haiku 5.5
  only for mains ranked at or below it, so never for Sonnet 5.5.
- Subagents inherit the configured advisor and apply the same pairing check against their own model: a Haiku 5.5
  `browser-runner` may consult Opus too, which costs.
- On a subscription, advisor usage counts against the plan's limits (`/usage` includes it). It needs feature-flag fetching, so
  it is off under `DISABLE_TELEMETRY`, `DISABLE_GROWTHBOOK`, `DO_NOT_TRACK` or `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC`, on a
  third-party provider and in a Claude apps gateway session; `CLAUDE_CODE_DISABLE_ADVISOR_TOOL=1` turns it off too.
  Experimental, Anthropic API only.

## The clicks agent
`browser-runner` (`.claude/agents/browser-runner.md`, `model: haiku`, `effort: low`) runs browser or Playwright steps that are already written
(a case of `validation.md`, a script under `<change>/validation/`, the exploratory attempts the main session chose) and reports
what it saw per case, with a screenshot. `guard-tests.py` lets it write only under the change's `validation/` folder (its
Bash is the edit hooks' declared limit). It gives no verdict, fixes nothing and decides no product question: the main session
looks at every screenshot and writes the result (`epe-3-execute`, `epe-5-apply`, docs/validation.md). A frontmatter `model:`
holds in every profile unless `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` is on, which makes Claude Code ignore it, and a model the
main session passes on the Agent call wins over it. Whether Haiku running only written steps verifies as well as the main model
is the unmeasured part above; if it does not, the next update turns it to `inherit`.

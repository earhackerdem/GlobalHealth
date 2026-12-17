---
name: triage
description: Evaluates a request BEFORE any work starts and says which rung of the calibration ladder it needs: nothing (edit and verify), a fix (reproduce, fix, verify, no folder), a change folder (EPE), a product brief, a PRD, or codebase-context first; routes reviews, memory and retros to their skills. One message, no files, no work. The decision goes into the story it opens as a `Triage:` line. Use when the user says "/triage", "what does this need?", "is this a story or a PRD?", brings new work with no active change, or the skill-nudge hook suggests it.
argument-hint: [the request; defaults to the last user message]
---

# /triage — which rung does this request need?

The ladder lives in `AGENTS.md § Calibrate, don't ritualize`. This skill applies it to one request and writes the
verdict down, so the decision is reviewable instead of remembered. **Over-process is a defect too**: a PRD for a
typo costs as much credibility as code without a story.

## Procedure (cheap: read, decide, answer)
1. Read the request, `harness.json` (`flavor`, `code`, `tests`), whether `.epe/active` exists, whether `product/`
   exists and what it holds, and whether `AGENTS.md` has a filled `<!-- harness:context -->` block.
2. If there is an active change and the request belongs to it → **route to the phase it is in** (`make epe-status`).
   If it is a different thing, it does not get mixed in: new rung below.
3. Not new work? Route and stop: review of finished work → `/epe-4-review`; "note this", "compact", end of
   session → `/epe-memory`; "how did it go", loops, friction → `/session-retro`; a question → answer it. New work that
   the person wants taken to a reviewed PR without stopping ("don't stop", "like the last PRs") still gets its rung here,
   and then runs under `/epe-autopilot`.
4. Walk the rungs **from the bottom**; the lowest that fits wins, and you name the condition that would move it up:

| Rung | Signals | Next |
|---|---|---|
| **nothing** | typo, broken link, rename, memory entry, config value, a one-line answer; no `code` path, no decision, no gate, no chained artifacts | edit and verify; journal only if it was work |
| **fix** | a defect in existing `code` whose expected behavior the request already states («the contract says 50 or more»); one root cause apparent after one look; restoring the stated behavior adds none; resumable from the request plus `git diff`. The number of files or lines does not decide | the **fix** recipe below; no folder |
| **change** | touches `code`, a decision, a gate or several chained artifacts; criteria can be written as Given/When/Then from the request alone; one story | `make epe-new SLUG=…` → `/epe-1-explore` |
| **brief** | several stories with one product or audience behind them and no `product/brief.md`; the request lists features, a "project", an "app", a "course", a "series" | `/product-brief` (one page), then stories |
| **PRD** | BMAD's rule: *more than one person must agree on what the product is, or more than one epic must not diverge*; stakeholders, phases, roadmap, a team | `/product-prd`, then `/product-tech-brief` if there is code |
| **codebase-context** | an existing codebase and `AGENTS.md` has no filled context block (`harness.json → code` empty, `make adopt` just ran) | `/codebase-context`, then one bounded change |

5. Rung **fix**: it is the lowest rung that touches `code`, so check what moves it up: not reproducible; the cause is unclear after one
   exploration; it touches security or access rules, a decision in `memory/decisions/`, more than one module, a schema or a migration; or the
   request does not say which behavior is the correct one (that is a product question). Any of those → **change**. The fix recipe runs under
   `PROFILE=autonomous`: under `supervised`, `gate-plan` still blocks code edits without an approved `plan.md`, so there a fix stays on
   **change** until that gate accepts a plan marked as a fix (open, `memory/meta-improvements/`). A stale `.epe/active` of another
   client blocks the fix too (`guard-aislamiento`): close it first.
6. Development flavor, rung **change** or above: add the **Execution hint** the plan will have to confirm:
   `test→impl` if the change touches `code` and will have a test; `single` for config/docs;
   under track mvp always `single` (its red is deferred); `parallel` never from triage (it needs the plan's interface contract).
7. At most **two** open questions, only if the rung depends on the answer. Otherwise assume and say so.
8. **The lane** (`harness.json → track`, `/track`): with a lane, the `Track:` line repeats it (a change under mvp gets
   its test gates deferred out loud). Without one, and only at rung **brief** or **PRD**, one of the open questions is
   «MVP or Quality? MVP: a mock and a PRD fast, tests deferred until a person approves the MVP. Quality: the full cycle,
   TDD, dev → staging → main.» Below those rungs, or in the content flavor: `n/a` (no lane is today's harness).

## The fix recipe (rung fix)
Measured 2026-11-06 on one injected defect, four runs per arm (`memory/research/odd-vs-epe-fix.md`): the full cycle and this recipe both
fixed it with the suite green and a test that fails on the old code; the recipe cost 0.205 USD against 0.36 and 1.4 min against 2.3. What the
full cycle did that the lighter flow did not (4 of 4 against 0 of 4) was ask what the old behavior left behind. So the recipe keeps that:
1. **Reproduce first.** A test that fails for the stated cause, run and seen red before any edit. A suite that reports «0 of 0 tests» is not a red or
   a green: the module was not loaded.
2. **Smallest fix**, then the suite green with the real numbers; test the exact boundary and one neighbor when the defect is a boundary.
3. **What did the old behavior leave behind?** Stored computed fields, defaults, records a cron created, exports already sent. State one line,
   `Stale data: none | <what stays wrong, who decides>`; never migrate silently.
4. **One commit** `[FIX] <module>: …` with test and fix together, no change folder, no journal unless the session was work worth keeping.
   Before it, `python3 .claude/hooks/stamp.py flow fix`: the commit's `Flow:` trailer is how a later reader knows this one skipped the folder.
5. **Report** (≤ 15 lines): cause, change, numbers, the stale-data line, assumptions.
This borrows the shape of ODD (Organic Driven Development, gentle-ai v3: explore, classify small by «resumable from the request plus
`git diff`», test first, close with proof), not its tool.

With `engine: openspec` the **change** rung's next command is still `make epe-new SLUG=<id>` (it runs
`openspec new change`), followed by `/opsx:propose` or `/epe-1-explore`.

## Output (exactly this, and nothing else)
```
Triage: <nothing | fix | change | brief | PRD | codebase-context> — <one-line reason, with the signal you saw>
Next: <command or skill, copy-pasteable; for fix: «fix recipe»>
Execution hint: <single | test→impl | n/a>
Track: <mvp | quality (from harness.json → track) · ask: MVP or Quality? · n/a>
Open questions: <at most two, or none>
```
If the rung is **change** or above and you then open the folder, the story's `**Triage:**` line gets
`<rung> — <reason> (YYYY-MM-DD)`.

## Rules
- You do not do the work, you do not open the folder, you do not write files. `/epe-0-new` does that after.
- Lower rung wins when two fit. "nothing" is a legitimate, frequent answer.
- Never upgrade to look thorough; never downgrade because the person is in a hurry. The reason must name a signal
  from the request or the repo, not a feeling.
- One message. If you need more than the five lines above, the request needs `/epe-1-explore`, not more triage.

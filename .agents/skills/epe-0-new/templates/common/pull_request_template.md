## Change

- Change folder: `changes/<slug>/story.md`
- Exploration: `exploration.md` · Plan approved by: <name> on <date>
- Type: configuration / extension / new

## Acceptance criteria → evidence

| Criterion | Test | Result |
|---|---|---|
| AC1 | … | ✅ |

## How to validate it (approver)

Step-by-step script in `validation.md`.

## Provenance

<!-- paste `make provenance`: harness version, profile, flow, agent, model and effort of each commit; «without provenance trailers» = a commit made by hand or before `make install-hooks` -->

## Checklist

- [ ] Tests truly green (0 failures, 0 errors in log, 0 skipped) with numbers in `evidence.md`
- [ ] Every case of `validation.md` run by the agent: `make validation-check` → ready (output pasted below); each
      `Expected (revised: …)` listed here with its reason
- [ ] Citer inventory re-checked at close
- [ ] Affected decisions touched in this same PR (`memory/decisions/`)
- [ ] No credentials, real data or anything confidential in the diff
- [ ] Journal entry in `memory/journal/`

## Debt / out of scope

- …

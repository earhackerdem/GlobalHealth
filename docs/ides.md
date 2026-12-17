# What each IDE reads and enforces

A single source of rules (`AGENTS.md`) and a single skills folder (`.agents/skills/`); the rest are bridges.

| | Claude Code | Cursor | VS Code (Copilot) | Antigravity |
|---|---|---|---|---|
| **Rules** | `CLAUDE.md` with `@AGENTS.md` (import; Claude reads `AGENTS.md` natively only when no `CLAUDE.md`/`CLAUDE.local.md` exists, v2.1.277+) | `AGENTS.md` + `.cursor/rules/harness.mdc` | `AGENTS.md` (`chat.useAgentsMdFile`) + `.github/copilot-instructions.md` | `AGENTS.md` + `.agents/rules/epe.md` |
| **Skills** | `.claude/skills/*` = symlinks (`make skills-link`) | `.agents/skills/` directly | `.agents/skills/` directly | `.agents/skills/` directly |
| **Hooks** | all (`.claude/settings.json`) | `.cursor/hooks.json`: sessionStart and beforeShellExecution | `.github/hooks/guardrails.json`: all | all of `.claude/settings.json`, through one adapter (`.agents/hooks.json` → `.claude/hooks/antigravity.py`, `make antigravity`) |
| **Plan gate** | blocks / warns | **no pre-edit event**: discipline | blocks / warns | blocks / warns |
| **Tester/implementer barrier** (`guard-tests`) | blocks / warns, by the subagent's `agent_type` | no pre-edit event: `make tdd-check` only | blocks / warns with `HARNESS_ROLE` | blocks / warns: the adapter marks the role in the subagent's prompt and the guard reads it back from the child's transcript |
| **Terminal guard** | blocks / warns | blocks / asks for confirmation | blocks / warns | blocks / warns |
| **Agents** (`.claude/agents/`) | yes | no | no | yes: `.agents/agents/`, generated from `.claude/agents/` (`make antigravity`) |

The hooks are a single set in `.claude/hooks/`: `_harness.py` recognizes each IDE's payload and answers with its
blocking JSON. Exit is always 0: the block goes in the JSON.

**Consequence for profiles**: the supervised profile is protected in Claude Code, VS Code and Antigravity. In Cursor
the terminal guard works but not the plan gate.

**Antigravity, what is not the same** (measured, `memory/research/antigravity-hooks-medido.md`):
- There is no `UserPromptSubmit`: the adapter runs those hooks (`skill-nudge`) at the first `PreInvocation` of a turn.
- `PostToolUse` cannot inject text: what `lint` or a warning says is queued and reaches the model at the next
  `PreInvocation`, one model call later than in Claude Code.
- `stamp.py` is skipped (it reads a Claude transcript): provenance trailers say `unknown`, never a guess.
- `guard-browser` has no equivalent: Antigravity's browser is its own subagent, not the Chrome tools.
- **Permissions are not in the repo.** Antigravity asks before running what is not allowed, and keeps its allow rules per machine (IDE: `~/.gemini/config/config.json` → `userSettings.globalPermissionGrants.allow`; CLI: `~/.gemini/antigravity-cli/settings.json` → `permissions`; deny > ask > allow). `make antigravity-permisos` translates `.claude/settings.json` `permissions.allow` into those rules (dry run; `APPLY=1` merges with a backup, never touches the preset). Prefer the `Default` or `Auto` preset with that list over `Turbo` (run everything without asking): the hooks still decide what is denied, but whether Turbo respects them is not measured.
- A hook that exits non-zero or prints something that is not JSON **blocks the tool**: the adapter never does either;
  an error in it becomes `allow` and goes to stderr.
- Hooks run with cwd `.agents/`: commands in `hooks.json` say `../.claude/hooks/…`.
- `make antigravity` regenerates `.agents/hooks.json` and `.agents/agents/`; `make antigravity CHECK=1` says if they are stale.

**Verification status**: the hooks are tested live in Claude Code; in Cursor and VS Code only with the payloads from
their documentation, not inside the IDE; in Antigravity with the payloads of its CLI (`agy` 1.5.2) as measured, not yet
inside the IDE (the first run there is step 0 of the case prompt). Sources (2026-10-07): code.claude.com/docs/en/skills · cursor.com/docs/{skills,rules,hooks}
· code.visualstudio.com/docs/agent-customization/{agent-skills,custom-instructions,hooks} · antigravity.google/docs/{skills,rules,hooks,subagents,mcp} (2026-11-07).

## Maintenance
- New skill: folder at `.agents/skills/<name>/SKILL.md` and `make skills-link`. `make skills-check` reviews it.
- New hook: in `.claude/hooks/`, reading with `_harness.read()` and answering with `_harness.respond()`;
  register it in `.claude/settings.json`, `.github/hooks/guardrails.json` and, if Cursor has the event, `.cursor/hooks.json`.
  Antigravity needs nothing: its adapter reads `.claude/settings.json`. A new or edited agent in `.claude/agents/`: `make antigravity`.
- Project `make` recipes go in `project.mk` (included by the harness Makefile, never updated over).
- The plan gate reads `harness.json → plan_file` (default `plan.md`): point it at `design.md` or an OpenSpec artifact if the plan lives there.
- Test a hook: `make hook-test HOOK=gate-plan PAYLOAD_FILE=/tmp/p.json PROFILE=supervised` (the payload goes in a file: if it were inline, `guard-commands` would read it as a command).

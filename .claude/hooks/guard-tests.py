#!/usr/bin/env python3
"""PreToolUse edit hook (Edit|Write|MultiEdit|NotebookEdit; also VS Code): the information barrier between the
tester and the implementer of a development task.

  role `tester`      may edit only `tests` paths (harness.json); editing other `code` is blocked.
  role `implementer` may edit anything except `tests` paths.
  role `browser-runner` (C-19) writes only under a change's `validation/` folder (its saved steps, screenshots, report)
                     or outside the project (a scratchpad); never code, tests, validation.md or the agentic layer. It
                     applies with `tests` empty too: it is not the barrier, it is what makes «clicks only» a gate.
                     What it writes through Bash is not seen here (CLAUDE.md, known limit of the edit hooks).
  no role            silent. `tests` empty → silent (the barrier is off).
The role is the subagent's `agent_type` (Claude Code passes it to hooks inside subagents) or HARNESS_ROLE in the
environment (other harnesses, sequential sessions, `make hook-test`). PROFILE=supervised blocks, autonomous warns.
Memory, docs and the agentic layer (`exempt`) are never blocked. Exit is always 0; the block travels in the JSON.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _config import is_code, is_exempt, is_test, load, relative  # noqa: E402
from _harness import file_path, read, respond, role  # noqa: E402
from _profile import blocks, read_profile  # noqa: E402

ROLES = ("tester", "implementer")


def runner_may_write(rel, cfg):
    """browser-runner: `<changes_dir>/<change>/validation/…` (or OpenSpec's `openspec/changes/<id>/validation/…`)."""
    parts = rel.split("/")
    for base in {(cfg.get("changes_dir") or "changes").strip("/"), "openspec/changes"}:
        depth = len(base.split("/"))
        if rel.startswith(base + "/") and len(parts) > depth + 2 and parts[depth + 1] == "validation":
            return True
    return False


def verdict(rel, cfg, who):
    """Reason to stop, or '' if the edit is fine for this role."""
    if who == "browser-runner":
        if not rel or runner_may_write(rel, cfg):
            return ""
        return (f"browser-runner only runs written steps and reports; it writes under <change>/validation/ only, not "
                f"{rel}. A fix, a verdict or a change to validation.md is the main session's.")
    if who not in ROLES or not cfg.get("tests") or not rel or is_exempt(rel, cfg):
        return ""
    test = is_test(rel, cfg)
    if who == "implementer" and test:
        return (f"the implementer does not edit tests ({rel}). A test that looks wrong goes back to the tester with "
                "the reason; it is not adjusted to pass.")
    if who == "tester" and not test and is_code(rel, cfg):
        return (f"the tester does not edit implementation ({rel}). Tests are written from the criteria and the "
                "interface contract, not from the code.")
    return ""


def main():
    ev = read()
    if not ev:
        return 0
    fp = file_path(ev)
    if not fp:
        return 0
    cfg = load(ev["cwd"])
    rel = relative(fp, ev["cwd"])
    who = role(ev)
    reason = verdict(rel, cfg, who)
    if not reason:
        return 0
    msg = f"{'Browser-runner fence' if who == 'browser-runner' else 'Tester/implementer barrier'}: {reason}"
    if blocks(read_profile(ev["cwd"]).get("PROFILE")):
        return respond(ev, "block", "BLOCKED (supervised profile). " + msg)
    return respond(ev, "warn", "Warning (autonomous profile): " + msg)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)

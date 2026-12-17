#!/usr/bin/env python3
"""Provenance stamp (C-26). Records, for the commits of this session, who is working: agent, its version, model, effort, flow.

Two modes, both fail-safe (always exit 0, never print on a normal run):
  hook (stdin JSON, on SessionStart, UserPromptSubmit and PreToolUse Bash): reads the TAIL of the session transcript
       (`transcript_path`) and takes from the last assistant record the model, the effort, the Claude Code version and the entrypoint;
       writes `<git dir>/harness-stamp.json` (per worktree, never committed). Read from the transcript, not self-reported by the agent.
  CLI  `stamp.py flow <name> [--if-unset]`: the skill (or the person) says which flow this session follows (fix | epe | epe-autopilot |
       odd | ...); with --if-unset a flow already declared stays (epe-new.sh uses it so a plain «epe» never downgrades «epe-autopilot»).
The git `commit-msg` hook (`scripts/commit-trailers.py`, installed by `make install-hooks`) turns the stamp into trailers.
Other harnesses: Copilot and Cursor payloads carry no transcript, so only the agent name and the session are known; HARNESS_MODEL,
HARNESS_EFFORT and HARNESS_AGENT in the environment fill the rest.
"""
import json
import os
import subprocess
import sys
import time

TAIL = 600_000  # bytes of the transcript read from the end: the last assistant record is always in it


def git_dir(cwd):
    try:
        p = subprocess.run(["git", "rev-parse", "--absolute-git-dir"], cwd=cwd, capture_output=True, text=True, timeout=5)
        return p.stdout.strip() if p.returncode == 0 else ""
    except Exception:
        return ""


def from_transcript(path):
    """Model, effort, version and entrypoint of the last assistant record in the transcript's tail."""
    out = {}
    try:
        size = os.path.getsize(path)
        with open(path, "rb") as f:
            f.seek(max(0, size - TAIL))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except Exception:
        return out
    for line in reversed(lines):
        try:
            o = json.loads(line)
        except Exception:
            continue
        m = o.get("message") if isinstance(o.get("message"), dict) else {}
        if o.get("type") == "assistant" and m.get("model") and m["model"] != "<synthetic>":
            out["model"] = m["model"]
            eff = o.get("perTurnEffort") or o.get("effort")
            if isinstance(eff, str) and eff:
                out["effort"] = eff
            if o.get("version"):
                out["version"] = o["version"]
            if o.get("entrypoint"):
                out["entrypoint"] = o["entrypoint"]
            return out
    return out


def load(gd):
    try:
        with open(os.path.join(gd, "harness-stamp.json"), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def save(gd, d):
    tmp = os.path.join(gd, "harness-stamp.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f)
    os.replace(tmp, os.path.join(gd, "harness-stamp.json"))


def hook():
    try:
        data = json.load(sys.stdin)
    except Exception:
        return
    if not isinstance(data, dict):
        return
    cwd = data.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    gd = git_dir(cwd)
    if not gd:
        return
    sid = data.get("session_id") or data.get("sessionId") or data.get("conversation_id") or ""
    old = load(gd)
    new = {"sid": sid, "ts": int(time.time()), "agent": "claude-code" if "session_id" in data else
           "copilot" if "sessionId" in data else "cursor" if "conversation_id" in data else ""}
    if old.get("sid") == sid:  # same session: what is already known survives a transcript that has no assistant record yet
        for k in ("model", "effort", "version", "entrypoint", "flow"):
            if old.get(k):
                new[k] = old[k]
    new.update(from_transcript(data.get("transcript_path") or ""))
    save(gd, new)


def cli(argv):
    if len(argv) >= 3 and argv[1] == "flow" and argv[2].strip():
        gd = git_dir(os.getcwd())
        if gd:
            d = load(gd)
            if "--if-unset" in argv[3:] and d.get("flow"):
                return
            d["flow"] = argv[2].strip()
            d["ts"] = int(time.time())
            d.setdefault("sid", "manual")
            save(gd, d)


def main():
    try:
        if len(sys.argv) > 1:
            cli(sys.argv)
        elif not sys.stdin.isatty():
            hook()
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())

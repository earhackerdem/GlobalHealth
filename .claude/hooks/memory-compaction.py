#!/usr/bin/env python3
"""Compaction breadcrumb + startup notice. One file, three modes:
    PreCompact   → `mark`    (writes the breadcrumb; PreCompact cannot talk to the model, measured)
    SessionStart → `notify`  (a notice if a sweep is pending; one more line if THIS session, by session_id, has compacted
                              LONG_SESSION_COMPACTIONS times or more: close the step, /epe-memory, then /clear)
    make memory-swept → `swept` (records that memory was swept)
Compacting does NOT delete the transcript: the breadcrumb points to transcript_path so the sweep can
happen later with /epe-memory. State lives in ~/.claude/projects/<slug>/ (outside the repo).
"""
import datetime
import json
import os
import pathlib
import sys

# Assumption of the author of C-24 (one measurement: 21 compactions = 34 % of a day's spend): one compaction is normal, three is a pattern.
LONG_SESSION_COMPACTIONS = 3


def state_dir(cwd):
    slug = str(pathlib.Path(cwd).resolve()).replace("/", "-")
    d = pathlib.Path.home() / ".claude" / "projects" / slug
    return d if d.is_dir() else None


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "notify"
    try:
        raw = sys.stdin.read()
        data = json.loads(raw) if raw.strip() else {}
    except Exception:
        data = {}
    cwd = data.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    base = state_dir(cwd)
    if not base:
        return 0
    log = base / "compactions.jsonl"
    if mode == "swept":
        (base / "last-sweep").write_text(datetime.datetime.now().isoformat(timespec="seconds"), encoding="utf-8")
        print("✓ memory sweep recorded; the startup notice is reset.")
        return 0
    if mode == "mark":
        with log.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"when": datetime.datetime.now().isoformat(timespec="seconds"),
                                "trigger": data.get("trigger"), "session_id": data.get("session_id"),
                                "transcript": data.get("transcript_path")}, ensure_ascii=False) + "\n")
        return 0
    if not log.is_file():
        return 0
    mark = base / "last-sweep"
    since = mark.read_text(encoding="utf-8").strip() if mark.is_file() else ""
    sid = data.get("session_id")
    sid = sid if isinstance(sid, str) and sid else None
    pending = []
    in_session = 0
    for line in log.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except Exception:
            continue
        if not isinstance(row, dict):
            continue
        when = row.get("when")
        if not since or (isinstance(when, str) and when > since):
            pending.append(row)
        if sid and row.get("session_id") == sid:
            in_session += 1
    if pending:
        n = len(pending)
        print(f"🧠 {n} compaction{'' if n == 1 else 's'} without a memory sweep since the last one.\n"
              f"   Raw transcript of the latest: {pending[-1].get('transcript')}\n"
              "   If this session closes substantial work, invoke /epe-memory. It is not a task on its own.")
    # Counted per session, with or without a sweep: a long session keeps re-compacting a growing context (measured 2026-11-04:
    # one orchestrating session with 21 compactions was 34 % of a day's spend). The state lives in the repo, so a fresh start is cheap.
    if in_session >= LONG_SESSION_COMPACTIONS:
        print(f"⏳ {in_session} compactions in this session (threshold {LONG_SESSION_COMPACTIONS}). When you close the step in progress, "
              "tell the person to run /epe-memory and then /clear (or start a new session): the state lives in the repo, "
              "and a session that keeps compacting costs more than a fresh one. Do not interrupt a step to say it.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)

#!/usr/bin/env python3
"""Commit provenance trailers (C-26).

  commit-trailers.py add <msgfile>    called by the git `commit-msg` hook: appends the trailers to the message. Never fails a commit.
  commit-trailers.py summary [range]  one line per distinct provenance in the range (default: base..HEAD), and the commits with none.

Trailers: Harness (harness.json at commit time) · Profile · Flow · Agent (name, version, entrypoint) · Model · Effort.
Harness and Profile are always known. The rest come from the session stamp (`.claude/hooks/stamp.py`) only while it is fresh
(HARNESS_STAMP_TTL seconds, default 21600); a commit made by hand hours after the session carries no agent: absent means «not an agent
we saw», not «unknown». Flow comes from `stamp.py flow <name>`, else HARNESS_FLOW, else «unknown». Merge commits are left alone, and an
amend keeps the trailers it already has.
"""
import json
import os
import subprocess
import sys
import time


def sh(args, cwd=None):
    p = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=15)
    return p.stdout.strip() if p.returncode == 0 else ""


def stamp(cwd):
    gd = sh(["git", "rev-parse", "--absolute-git-dir"], cwd)
    try:
        with open(os.path.join(gd, "harness-stamp.json"), encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return {}
    ttl = int(os.environ.get("HARNESS_STAMP_TTL") or 21600)
    return d if isinstance(d, dict) and time.time() - int(d.get("ts") or 0) <= ttl else {}


def trailers(cwd):
    root = sh(["git", "rev-parse", "--show-toplevel"], cwd) or cwd
    out = []
    try:
        with open(os.path.join(root, "harness.json"), encoding="utf-8") as f:
            v = json.load(f).get("harness_version")
        if v:
            out.append(("Harness", str(v)))
    except Exception:
        pass
    prof = os.environ.get("HARNESS_PROFILE") or ""
    if not prof:
        try:
            for line in open(os.path.join(root, ".claude", "profile.env"), encoding="utf-8"):
                if line.startswith("PROFILE="):
                    prof = line.split("=", 1)[1].strip()
        except Exception:
            pass
    if prof:
        out.append(("Profile", prof))
    s = stamp(cwd)
    agent = os.environ.get("HARNESS_AGENT") or s.get("agent") or ""
    model = os.environ.get("HARNESS_MODEL") or s.get("model") or ""
    effort = os.environ.get("HARNESS_EFFORT") or s.get("effort") or ""
    if agent or model:
        out.append(("Flow", s.get("flow") or os.environ.get("HARNESS_FLOW") or "unknown"))
        if agent:
            extra = " ".join(x for x in (s.get("version"), "(%s)" % s["entrypoint"] if s.get("entrypoint") else "") if x)
            out.append(("Agent", (agent + " " + extra).strip()))
        if model:
            out.append(("Model", model))
        if effort:
            out.append(("Effort", effort))
    return out


def add(msgfile):
    try:
        with open(msgfile, encoding="utf-8") as f:
            first = f.readline()
        if first.startswith("Merge "):
            return
        cmd = ["git", "interpret-trailers", "--in-place", "--if-exists", "doNothing", "--if-missing", "add"]
        for k, v in trailers(os.getcwd()):
            cmd += ["--trailer", "%s: %s" % (k, v)]
        if len(cmd) > 7:
            subprocess.run(cmd + [msgfile], capture_output=True, timeout=15)
    except Exception:
        pass


def summary(rng):
    if not rng:
        base = sh(["git", "rev-parse", "--verify", "-q", "origin/main"]) and "origin/main" or "main"
        rng = base + "..HEAD"
    shas = sh(["git", "log", "--format=%h", rng]).split()
    groups, none = {}, []
    for sha in shas:
        t = {}
        for line in sh(["git", "show", "-s", "--format=%(trailers:only,unfold)", sha]).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                if k in ("Harness", "Profile", "Flow", "Agent", "Model", "Effort"):
                    t[k] = v.strip()
        if not t:
            none.append(sha)
            continue
        key = " · ".join("%s %s" % (k, t[k]) for k in ("Harness", "Profile", "Flow", "Agent", "Model", "Effort") if k in t)
        groups.setdefault(key, []).append(sha)
    for key, v in groups.items():
        print("%2d commit(s)  %s" % (len(v), key))
    if none:
        print("%2d commit(s)  without provenance trailers: %s" % (len(none), " ".join(none)))
    if not shas:
        print("no commits in %s" % rng)


def main():
    try:
        if len(sys.argv) >= 3 and sys.argv[1] == "add":
            add(sys.argv[2])
        elif len(sys.argv) >= 2 and sys.argv[1] == "summary":
            summary(sys.argv[2] if len(sys.argv) > 2 else "")
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())

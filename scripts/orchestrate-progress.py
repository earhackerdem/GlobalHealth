#!/usr/bin/env python3
"""orchestrate-progress.py <name.jsonl> [--final | --session] — a few lines about one headless child, so the orchestrator never reads
its raw stream-json (born as avance.py in odoo-harness, Saúl Pérez, 2026-11-01). Reads <name>.jsonl and, next to it,
<name>.meta and <name>.err written by `orchestrate.sh launch`.

Prints: messages and tools by count; tokens counted ONCE per message.id (stream-json repeats the same usage on every
content block of a message); the last tool and the last text; the result (turns, minutes, USD) or that it is still running;
the plan's 5-hour window, first → last `rate_limit_event` of the run (C-23); each permission denial (a forbidden command the child tried); the session id (for `claude -p --resume <id>`); a warning if the checkout ended on another branch or dirty.
--final adds the child's final message (its delivery contract); --session prints only the session id. Exit 1 if the child
does not exist.

One run (a launch or a resume) can hold several `result` events: a notification that wakes the child after its report gets a
reply of its own. Measured on odoo-harness's transcripts (C-19, 2026-11-01, Claude Code 2.1.303): `num_turns` and
`duration_ms` are per result, so the run's are summed; `total_cost_usd` is the session's cumulative total, repeated by every
result and carried over a `--resume`, so the run's cost is its last total minus the last total before it (summing gave
«85 to 105 USD» for children that cost ~25). --final prints the run from its first result that reads like a report (more
than 3 lines, or a BLOCKED ending), then every later result marked as a later reply.
"""
import collections
import json
import os
import sys


def meta(path):
    data = {}
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                k, sep, v = line.rstrip("\n").partition("=")
                if sep:
                    data[k] = v  # the later value wins: the end of the run is appended after the start
    except OSError:
        pass
    return data


def alive(pid):
    try:
        os.kill(int(pid), 0)
        return True
    except (ValueError, OSError):
        return False


def label(tool):
    inp = tool.get("input") or {}
    what = inp.get("description") or inp.get("command") or inp.get("file_path") or inp.get("pattern") or ""
    return ("%s %s" % (tool.get("name"), str(what).replace("\n", " ")[:120])).strip()


def short(result):
    """A reply, not a report: 3 lines or fewer and not a BLOCKED ending (a report can take one turn after a resume)."""
    text = (result.get("result") or "").strip()
    return len(text.splitlines()) <= 3 and not text.startswith("BLOCKED")


def five_hour(ev):
    """The 5-hour window's utilization (a 0-1 fraction) of a rate_limit_event, or None: rate_limit_info.unifiedWindows.
    five_hour.utilization, moving about every 1 % (measured 2026-11-04). The account is shared: whatever else runs on it in
    that time is in the number too."""
    try:
        v = ev["rate_limit_info"]["unifiedWindows"]["five_hour"]["utilization"]
        v = float(v) if not isinstance(v, bool) else None
        return v if v is not None and 0.0 <= v <= 1.0 else None  # NaN and inf fail the comparison; 13 is not a fraction
    except (KeyError, TypeError, ValueError):
        return None


def cost(result):
    try:
        return float(result.get("total_cost_usd") or 0)
    except (TypeError, ValueError):
        return 0.0


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    final = "--final" in sys.argv[1:]
    only_session = "--session" in sys.argv[1:]
    if not args:
        print("usage: orchestrate-progress.py <name.jsonl> [--final | --session]", file=sys.stderr)
        return 2
    path = args[0]
    name = os.path.basename(path)[:-len(".jsonl")] if path.endswith(".jsonl") else os.path.basename(path)
    if not os.path.isfile(path):
        print("orchestrate: no child %s: %s does not exist" % (name, path), file=sys.stderr)
        return 1
    stem = path[:-len(".jsonl")] if path.endswith(".jsonl") else path
    m = meta(stem + ".meta")

    seen, usage, tools = set(), collections.Counter(), collections.Counter()
    last_text, last_tool, results, session = "", "", [], ""
    try:  # after a resume, only this run: the previous run's result is still earlier in the same file
        offset = 0 if only_session else int(m.get("offset") or 0)
    except ValueError:
        offset = 0
    window = []  # the plan's 5-hour utilization at each rate_limit_event of this run (C-23)
    prior = None  # the last result before this run: its cumulative cost is where this run's started
    with open(path, "rb") as f:
        for raw in f.read(offset).splitlines() if offset else []:
            try:
                ev = json.loads(raw.decode("utf-8", "replace"))
            except ValueError:
                continue
            if isinstance(ev, dict) and ev.get("type") == "result":
                prior = ev
        f.seek(offset)
        for raw in f:
            try:
                ev = json.loads(raw.decode("utf-8", "replace"))
            except ValueError:
                continue
            if not isinstance(ev, dict):
                continue
            session = ev.get("session_id") or session
            if ev.get("type") == "assistant":
                msg = ev.get("message") or {}
                mid = msg.get("id")
                if mid not in seen:
                    seen.add(mid)
                    for k, v in (msg.get("usage") or {}).items():
                        if isinstance(v, int):
                            usage[k] += v
                for c in msg.get("content") or []:
                    if c.get("type") == "text" and (c.get("text") or "").strip():
                        last_text = c["text"].strip()
                    elif c.get("type") == "tool_use":
                        tools[c.get("name")] += 1
                        last_tool = label(c)
            elif ev.get("type") == "result":
                results.append(ev)
            elif ev.get("type") == "rate_limit_event":
                window.append(five_hour(ev))
    window = [w for w in window if w is not None]
    result = results[-1] if results else None

    if only_session:  # for `orchestrate.sh resume`
        print(session)
        return 0 if session else 1
    head = "child %s" % name
    if m.get("cwd"):
        head += " · %s · started %s on %s" % (m["cwd"], m.get("started", "?"), m.get("branch_start", "?"))
    if session:
        head += " · session %s" % session
    print(head)
    print("messages: %d | tools: %s" % (len(seen), " · ".join("%s %d" % kv for kv in tools.most_common(8)) or "none"))
    print("tokens: in %d · out %d · cache_read %d · cache_write %d" % (
        usage["input_tokens"], usage["output_tokens"], usage["cache_read_input_tokens"],
        usage["cache_creation_input_tokens"]))
    print("last tool: %s" % (last_tool or "none"))
    print("last text: %s" % (last_text.replace("\n", " ")[-400:] or "none"))
    if window:
        print("5h window: %d%% → %d%% (the plan's 5-hour utilization over this run; the account is shared)" % (
            round(window[0] * 100), round(window[-1] * 100)))
    if result:
        total = cost(result)
        # a total below the previous one means the counter restarted: the run's own total is then its cost
        run_cost = total - cost(prior) if prior is not None and cost(prior) <= total else total
        print("RESULT: %s%s · %s turns · %.1f min · %.2f USD%s" % (
            result.get("subtype"), " (is_error)" if result.get("is_error") else "",
            sum(r.get("num_turns") or 0 for r in results), sum(r.get("duration_ms") or 0 for r in results) / 60000.0,
            run_cost, " this run (%.2f USD the session in total)" % total if prior is not None else ""))
        for r in results:
            for d in r.get("permission_denials") or []:
                inp = d.get("tool_input") or {}
                what = inp.get("command") or inp.get("file_path") or ""
                print("denied: %s %s" % (d.get("tool_name"), str(what).replace("\n", " ")[:160]))
    elif "rc" in m:
        print("ended without a result event (rc %s): read the first lines of %s.err" % (m["rc"], stem))
    elif m.get("pid") and not alive(m["pid"]):
        print("the launcher (pid %s) is gone and left no result: the child died; read %s.err" % (m["pid"], stem))
    else:
        print("running: no result yet")
    if "rc" in m:
        if m.get("branch_restored"):  # orchestrate.sh put a clean checkout back where it started (C-22)
            print("checkout: put back on %s (the child left it clean on %s)" % (m["branch_restored"], m.get("branch_end")))
        elif m.get("branch_end") and m.get("branch_end") != m.get("branch_start"):
            print("⚠️ checkout: started on %s, ended on %s: put it back (git -C %s switch %s)" % (
                m.get("branch_start"), m["branch_end"], m.get("cwd"), m.get("branch_start")))
        if m.get("dirty", "0") != "0":
            print("⚠️ checkout: %s dirty files at the end (the contract asks for a clean git status)" % m["dirty"])
    try:
        with open(stem + ".err", encoding="utf-8", errors="replace") as f:
            err = [line.strip() for line in f if line.strip()]
    except OSError:
        err = []
    if err:
        print("stderr: %d lines (first: %s)" % (len(err), err[0][:160]))
    if final and result:
        # from the FIRST result that reads like a report: a later one, short or long, never hides it
        reports = [i for i, r in enumerate(results) if not short(r)]
        first = reports[0] if reports else len(results) - 1
        if not reports:
            print("⚠️ no result of this run looks like a report (all ≤ 3 lines, none BLOCKED): the child may have ended its "
                  "turn waiting; resume it with a follow-up that asks for the delivery contract")
        print("")
        print(results[first].get("result") or "")
        for r in results[first + 1:]:
            print("")
            print("--- later reply (%s turn(s)):" % (r.get("num_turns") or 0))
            print(r.get("result") or "")
    return 0


if __name__ == "__main__":
    sys.exit(main())

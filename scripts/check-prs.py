#!/usr/bin/env python3
"""Open-PR health check: broken stacks and collisions between sessions. On demand (`make check-prs`), not a
blocking gate.

Why (two real precedents of the same failure in origin): PRs marked MERGED whose content was NOT on main
because they merged into their base branch; and a PR still pointing at an already-merged base. The cause is
always the same and counter-intuitive: **GitHub only re-targets a stacked PR to `main` if its base branch is
DELETED when merged.** If the base stays alive, "Merge" puts the upper PR into the base, nobody warns, and the
work is stranded with the PR marked merged.

The fourth check is different: two open PRs touching the SAME file. With several sessions at once, two of them
wrote contradictory statements in the same file on the same day; a person caught it by asking, not a gate.

NEVER blocks: it needs network and an authenticated `gh`, and a gate that depends on the network teaches people
to skip it. Without `gh`, network or permissions, it warns and exits 0.

Under `harness.json → branch_flow` (C-20) each PR is one of four kinds: a promotion (dev → staging, staging → main), a
back-merge (main → staging or dev), a hotfix (`hotfix/*`, which goes to main) or a change (which goes to dev). A change on
staging or main, or a hotfix anywhere but main, skips the flow (✗); a promotion whose head moved past the `Tested SHA:` its
body records ships what nobody tested (⚠); «behind» is measured against each PR's base; and the drift between stages
(`make flow`) is listed.

Usage:  python3 scripts/check-prs.py   ·   make check-prs
"""
import json
import os
import re
import subprocess
import sys
from collections import defaultdict

PRINCIPAL = "main"
TESTED = re.compile(r"Tested SHA:\s*([0-9a-f]{7,40})")


def stages():
    """harness.json → branch_flow when valid; None otherwise (today's checks against main)."""
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".claude", "hooks"))
        import _config
        return _config.flow(_config.load(os.getcwd()))
    except Exception:
        return None


def sh(*args, **kw):
    return subprocess.run(args, capture_output=True, text=True, timeout=kw.get("timeout", 30))


def prs_abiertos():
    r = sh("gh", "pr", "list", "--state", "open", "--limit", "50",
           "--json", "number,title,baseRefName,headRefName,headRefOid,body,files")
    if r.returncode != 0:
        return None, (r.stderr or "").strip().splitlines()[-1:] or ["gh failed"]
    try:
        return json.loads(r.stdout), None
    except Exception:
        return None, ["unreadable gh response"]


def rama_remota_existe(rama):
    return sh("git", "show-ref", "--verify", "--quiet", f"refs/remotes/origin/{rama}").returncode == 0


def commits_por_detras(rama, base=PRINCIPAL):
    """How many commits of origin/<base> (main by default) are missing from origin/<branch>. None if unknown."""
    r = sh("git", "rev-list", "--count", f"origin/{rama}..origin/{base}")
    if r.returncode != 0:
        return None
    try:
        return int(r.stdout.strip())
    except ValueError:
        return None


def flow_checks(prs, st, graves, avisos, notas):
    """The four PR kinds under branch_flow (C-20): where each one must point, whether a promotion still ships the SHA
    it tested, «behind» against its own base, and the drift between stages (`make flow`)."""
    dev, staging, main = st["dev"], st["staging"], st["main"]
    promotions, backmerges = {(dev, staging), (staging, main)}, {(main, staging), (main, dev), (staging, dev)}
    for pr in prs:
        n, base, head = pr["number"], pr["baseRefName"], pr["headRefName"]
        titulo = (pr.get("title") or "")[:60]
        if head.startswith("backmerge/") and base in (staging, dev):
            head_kind = (main, base)  # `make backmerge` opens it from its own branch at main's SHA
        else:
            head_kind = (head, base)
        flujo = head_kind in promotions or head_kind in backmerges
        if (head, base) == (dev, main):
            graves.append(f"#{n} promotes {dev} straight to {main}, skipping {staging}: what lands was never accepted "
                          f"there.\n       → fix it with:  gh pr edit {n} --base {staging}  (then make promote TO=main)")
        elif (head, base) in promotions:
            m, oid = TESTED.search(pr.get("body") or ""), pr.get("headRefOid") or ""
            to = "staging" if base == staging else "main"
            if not m:
                avisos.append(f"#{n} promotion {head} → {base} has no Tested SHA line: nobody can tell what was tested. "
                              f"Close it and run make promote TO={to}. — {titulo}")
            elif oid and not oid.startswith(m.group(1)):
                avisos.append(f"#{n} promotion {head} → {base}: its head moved past the tested SHA (tested {m.group(1)[:7]}, "
                              f"head {oid[:7]}): what would merge is not what was tested. Close it and run make promote "
                              f"TO={to} again. — {titulo}")
            else:
                notas.append(f"#{n} promotion {head} → {base}, head = tested SHA {m.group(1)[:7]}: merge it with a merge "
                             f"commit. — {titulo}")
        elif head_kind in backmerges:
            what = "drift fix" if head_kind == (staging, dev) else "back-merge"
            notas.append(f"#{n} {what} {head} → {base}: merge it with a merge commit. — {titulo}")
            continue  # «behind» is the point of a back-merge: dev is ahead of main by its unpromoted work
        elif head.startswith("hotfix/"):
            if base != main:
                graves.append(f"#{n} is a hotfix on `{base}`: a hotfix starts from {main} and goes to {main} "
                              f"(then make backmerge).\n       → fix it with:  gh pr edit {n} --base {main}")
        elif base in (staging, main):
            graves.append(f"#{n} is a change PR on `{base}`, which skips the flow: changes go to `{dev}` and reach "
                          f"{base} by promotion (make promote).\n       → fix it with:  gh pr edit {n} --base {dev}")
        elif base != dev:
            if not rama_remota_existe(base):
                graves.append(f"#{n} targets `{base}`, which NO LONGER EXISTS on the remote.\n"
                              f"       → fix it with:  gh pr edit {n} --base {dev}")
            elif sh("git", "merge-base", "--is-ancestor", f"origin/{base}", f"origin/{dev}").returncode == 0:
                graves.append(f"#{n} is stacked on `{base}`, which is already MERGED into {dev}.\n"
                              f"       → fix it with:  gh pr edit {n} --base {dev}")
            else:
                avisos.append(f"#{n} is stacked on `{base}` (not merged yet). When you merge the base, DELETE it so this "
                              f"one re-targets itself. — {titulo}")
        if rama_remota_existe(head) and rama_remota_existe(base):
            args = ["git", "rev-list", "--count"] + (["--no-merges"] if flujo else []) + [f"origin/{head}..origin/{base}"]
            r = sh(*args)
            detras = int(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip().isdigit() else 0
            if detras:
                avisos.append(f"#{n} is {detras} commit(s) behind {base}: what you see is not what gets merged. — {titulo}")
    r = sh(sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "branch-flow.py"), "status")
    avisos.extend(line.strip().lstrip("✗ ").strip() for line in (r.stdout or "").splitlines() if "drift:" in line)


def main():
    if sh("git", "rev-parse", "--is-inside-work-tree").returncode != 0:
        print("ℹ not inside a git repo — nothing to check")
        return 0
    if sh("which", "gh").returncode != 0:
        print("ℹ `gh` not found: this check needs the GitHub CLI. Skipped (does not block).")
        return 0

    # Without a fetch, "behind main" measures against a stale snapshot and lies.
    if sh("git", "fetch", "--quiet", "--prune", "origin", timeout=60).returncode != 0:
        print("ℹ fetch failed (no network?). Skipped (does not block).")
        return 0

    prs, error = prs_abiertos()
    if prs is None:
        print(f"ℹ could not query GitHub ({'; '.join(error)}). Skipped (does not block).")
        return 0
    if not prs:
        print("✓ no open PRs")
        return 0

    avisos = []
    graves = []
    notas = []
    flujo = stages()
    if flujo:
        flow_checks(prs, flujo, graves, avisos, notas)

    for pr in prs:
        n, base, head = pr["number"], pr["baseRefName"], pr["headRefName"]
        titulo = (pr.get("title") or "")[:60]

        if flujo:
            continue  # flow_checks covered kind, base and «behind»; the collisions below still apply
        if base != PRINCIPAL:
            # Stacked. Stacking is not the problem: a dead base is.
            if not rama_remota_existe(base):
                graves.append(
                    f"#{n} targets `{base}`, which NO LONGER EXISTS on the remote. "
                    f"Merging it would send it to a dead branch and strand the work.\n"
                    f"       → fix it with:  gh pr edit {n} --base {PRINCIPAL}"
                )
            else:
                base_fusionada = sh(
                    "git", "merge-base", "--is-ancestor",
                    f"origin/{base}", f"origin/{PRINCIPAL}"
                ).returncode == 0
                if base_fusionada:
                    graves.append(
                        f"#{n} is stacked on `{base}`, which is already MERGED into {PRINCIPAL} "
                        f"(but its branch is still alive, so GitHub did not re-target it).\n"
                        f"       → fix it with:  gh pr edit {n} --base {PRINCIPAL}"
                    )
                else:
                    avisos.append(
                        f"#{n} is stacked on `{base}` (not merged yet). "
                        f"When you merge the base, DELETE it so this one re-targets itself. — {titulo}"
                    )

        detras = commits_por_detras(head) if rama_remota_existe(head) else None
        if detras:
            avisos.append(f"#{n} is {detras} commit(s) behind {PRINCIPAL}: what you see is not what gets merged. — {titulo}")

    # Collisions: two open PRs touching the same file.
    por_archivo = defaultdict(list)
    etapas = {flujo["dev"], flujo["staging"], flujo["main"]} if flujo else set()
    for pr in prs:
        if pr["headRefName"] in etapas or pr["headRefName"].startswith("backmerge/") and etapas:
            continue  # a promotion or back-merge carries the changes' files by design: not a collision between sessions
        for f in pr.get("files") or []:
            ruta = f.get("path") if isinstance(f, dict) else f
            if ruta:
                por_archivo[ruta].append(pr["number"])
    colisiones = {ruta: nums for ruta, nums in por_archivo.items() if len(set(nums)) > 1}

    print(f"Checked {len(prs)} open PR(s).\n")

    for g in graves:
        print(f"  ✗ {g}")
    for a in avisos:
        print(f"  ⚠ {a}")
    for a in notas:
        print(f"  · {a}")
    if colisiones:
        print("\n  ⚠ Files touched by MORE THAN ONE open PR (possible collision between sessions):")
        for ruta, nums in sorted(colisiones.items()):
            print(f"      {ruta} → {', '.join('#' + str(x) for x in sorted(set(nums)))}")
        print("      Check whether they contradict each other BEFORE merging; merge order does not solve it.")

    if not graves and not avisos and not colisiones:
        print("  ✓ nothing to flag: none stacked on a dead branch, none behind, no collisions")

    print("\nThis check looks at branch STATE and file overlaps, not PR CONTENT: "
          "two PRs touching the same file does not mean they contradict each other.")
    return 1 if graves else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        print(f"ℹ the PR check failed ({e}). Skipped (does not block).")
        sys.exit(0)

#!/usr/bin/env python3
"""Mutation testing, dependency free (Python 3.9+): mutates ONE Python file by AST and runs a black-box test command against
each mutant. A mutant is KILLED when the command exits non-zero (or times out) and SURVIVES when it exits 0: a survivor is a
behaviour change no test noticed, i.e. where the tests only confirm. Line coverage cannot see this.

Usage: mutation.py --root DIR --file REL --cmd "bash {root}/check.sh {root}" [--since REF] [--skip str,int,…]
                   [--jobs N] [--out FILE.json] [--list]
  {root} in --cmd is a throw-away copy of DIR holding the mutant (the original tree is never touched).
  --since REF  only mutants on lines changed since REF (`git diff -U0`): the diff of a change, not the whole file
  --skip KINDS comma list of: cmp bool not bconst int str ret if jump (str is the noisiest: log texts and payload keys)
Operators: comparisons (== != < <= > >= in not in is is not), and↔or, drop `not`, True↔False, int +1, string → "",
`return x` → `return None`, `if c` → `if not c`, drop break/continue. Equivalent mutants (same behaviour) always exist:
a survivor is a hypothesis the reader triages, never a verdict.
"""
import ast
import concurrent.futures as cf
import copy
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

CMP = {ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Lt: ast.GtE, ast.GtE: ast.Lt, ast.Gt: ast.LtE, ast.LtE: ast.Gt,
       ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is}


class Site:
    def __init__(self, kind, node):
        self.kind, self.node = kind, node


def is_docstring(parents, node):
    p = parents.get(node)
    return isinstance(p, ast.Expr) and isinstance(node, ast.Constant) and isinstance(node.value, str)


def collect(tree, skip=(), lines=None):
    parents = {c: p for p in ast.walk(tree) for c in ast.iter_child_nodes(p)}
    sites = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Compare):
            for i, op in enumerate(n.ops):
                if type(op) in CMP:
                    sites.append(("cmp", n, i))
        elif isinstance(n, ast.BoolOp):
            sites.append(("bool", n, 0))
        elif isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
            sites.append(("not", n, 0))
        elif isinstance(n, ast.Constant) and isinstance(n.value, bool):
            sites.append(("bconst", n, 0))
        elif isinstance(n, ast.Constant) and isinstance(n.value, int) and not isinstance(n.value, bool):
            sites.append(("int", n, 0))
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value and not is_docstring(parents, n):
            sites.append(("str", n, 0))
        elif isinstance(n, ast.Return) and n.value is not None and not (isinstance(n.value, ast.Constant) and n.value.value is None):
            sites.append(("ret", n, 0))
        elif isinstance(n, (ast.If, ast.While)):
            sites.append(("if", n, 0))
        elif isinstance(n, (ast.Break, ast.Continue)):
            sites.append(("jump", n, 0))
    return [t for t in sites if t[0] not in skip and (lines is None or getattr(t[1], 'lineno', 0) in lines)]


def apply(tree_src, idx, skip=(), lines=None):
    tree = ast.parse(tree_src)
    sites = collect(tree, skip, lines)
    kind, node, i = sites[idx]
    desc = "L%d %s" % (getattr(node, "lineno", 0), kind)
    if kind == "cmp":
        old = node.ops[i]
        node.ops[i] = CMP[type(old)]()
        desc += " %s→%s" % (type(old).__name__, type(node.ops[i]).__name__)
    elif kind == "bool":
        node.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
        desc += " and/or"
    elif kind == "not":
        # reemplaza `not x` por `x`: lo hacemos mutando el nodo en sitio
        inner = node.operand
        node.__class__ = inner.__class__
        node.__dict__ = inner.__dict__
    elif kind == "bconst":
        node.value = not node.value
        desc += " →%s" % node.value
    elif kind == "int":
        node.value = node.value + 1
        desc += " →%d" % node.value
    elif kind == "str":
        desc += " %r→''" % node.value[:30]
        node.value = ""
    elif kind == "ret":
        node.value = ast.Constant(value=None)
    elif kind == "if":
        node.test = ast.UnaryOp(op=ast.Not(), operand=node.test)
    elif kind == "jump":
        parent = {c: p for p in ast.walk(tree) for c in ast.iter_child_nodes(p)}[node]
        for field in ("body", "orelse", "finalbody"):
            lst = getattr(parent, field, None)
            if isinstance(lst, list) and node in lst:
                lst[lst.index(node)] = ast.Pass()
    ast.fix_missing_locations(tree)
    return ast.unparse(tree), desc


def changed_lines(root, rel, ref):
    """Line numbers of `rel` added or changed since `ref` (git diff -U0), or None when git cannot say."""
    try:
        d = subprocess.run(["git", "-C", root, "diff", "-U0", ref, "--", rel], capture_output=True, text=True, check=True).stdout
    except Exception:
        return None
    out = set()
    for m in re.finditer(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@", d, re.M):
        a, n = int(m.group(1)), int(m.group(2) if m.group(2) is not None else 1)
        out.update(range(a, a + n))
    return out


def run_one(args):
    base, rel, cmd, idx, src, skip, lines = args
    root = tempfile.mkdtemp(prefix="mut-")
    try:
        shutil.copytree(base, root, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns(".git", "node_modules", ".harness", "__pycache__"))
        try:
            mutated, desc = apply(src, idx, skip, lines)
        except Exception as e:
            return idx, "ERROR", "could not apply: %s" % e
        open(os.path.join(root, rel), "w", encoding="utf-8").write(mutated)
        try:
            p = subprocess.run(cmd.replace("{root}", root), shell=True, capture_output=True, text=True, timeout=90)
            state = "SURVIVED" if p.returncode == 0 else "KILLED"
        except subprocess.TimeoutExpired:
            state, desc = "KILLED", desc + " (timeout)"
        return idx, state, desc
    finally:
        shutil.rmtree(root, ignore_errors=True)


def opt(argv, name, default=None):
    return argv[argv.index(name) + 1] if name in argv else default


def main(argv):
    base, rel, cmd = opt(argv, "--root"), opt(argv, "--file"), opt(argv, "--cmd")
    if not (base and rel and cmd):
        print(__doc__)
        return 2
    base = os.path.abspath(base)
    jobs = int(opt(argv, "--jobs", "4"))
    skip = tuple(x for x in (opt(argv, "--skip", "") or "").split(",") if x)
    src = open(os.path.join(base, rel), encoding="utf-8").read()
    lines = changed_lines(base, rel, opt(argv, "--since")) if opt(argv, "--since") else None
    sites = collect(ast.parse(src), skip, lines)
    n = len(sites)
    print("mutants: %d" % n, flush=True)
    if "--list" in argv or n == 0:
        return 0
    b = subprocess.run(cmd.replace("{root}", base), shell=True, capture_output=True, text=True)
    print("baseline rc=%d" % b.returncode, flush=True)
    if b.returncode != 0:
        print((b.stdout + b.stderr)[-500:])
        return 2
    results = []
    with cf.ThreadPoolExecutor(max_workers=jobs) as ex:
        for k, r in enumerate(ex.map(run_one, [(base, rel, cmd, i, src, skip, lines) for i in range(n)])):
            results.append(r)
            if (k + 1) % 10 == 0:
                print("HEARTBEAT %d/%d killed=%d" % (len(results), n, sum(1 for x in results if x[1] == "KILLED")), flush=True)
    killed = sum(1 for r in results if r[1] == "KILLED")
    err = sum(1 for r in results if r[1] == "ERROR")
    print("DONE total=%d killed=%d survived=%d error=%d score=%.1f%%" % (
        n, killed, n - killed - err, err, 100.0 * killed / max(1, n - err)), flush=True)
    by = {}
    for (kind, _, _), r in zip(sites, results):
        t = by.setdefault(kind, [0, 0])
        t[0] += 1
        t[1] += r[1] == "KILLED"
    print("by kind (killed/total): " + " ".join("%s %d/%d" % (k, v[1], v[0]) for k, v in sorted(by.items())), flush=True)
    if opt(argv, "--out"):
        json.dump([{"idx": r[0], "state": r[1], "desc": r[2]} for r in results], open(opt(argv, "--out"), "w"), ensure_ascii=False, indent=1)
    for r in results:
        if r[1] == "SURVIVED":
            print("SURVIVED " + r[2])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

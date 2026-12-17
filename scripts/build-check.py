#!/usr/bin/env python3
"""The production build must not carry the mock mode: no MSW, no fixtures, no review layer.

Builds the frontend into a temporary folder, with VITE_MOCK=1 on purpose (the worst case: a leaked variable must not
be enough to ship the mock), and searches every emitted file. Exit 0 clean · 1 something leaked or the build failed.
"""
import os
import pathlib
import subprocess
import sys
import tempfile

FORBIDDEN = {
    "MSW": ["mockServiceWorker", "[MSW]", "mswjs"],
    "fixtures": ["Mariana Ficticia", "mariana.ficticia", "Sertralina", "mock-session"],
    "review layer": ["mf-barra", "data-mf-", "mf-datos"],
}

frontend = pathlib.Path(__file__).resolve().parent.parent / "frontend"
with tempfile.TemporaryDirectory(prefix="gh-build-check-") as out:
    build = subprocess.run(["bunx", "vite", "build", "--outDir", out, "--emptyOutDir"], cwd=frontend,
                           env={**os.environ, "VITE_MOCK": "1"}, capture_output=True, text=True)
    if build.returncode:
        print(build.stdout + build.stderr)
        sys.exit("✗ build-check: the production build failed")
    files = [p for p in pathlib.Path(out).rglob("*") if p.is_file()]
    if not files:
        sys.exit("✗ build-check: the build emitted no files")
    found = []
    for p in files:
        data = p.read_bytes()
        for what, needles in FORBIDDEN.items():
            found += ["%s: «%s» in %s" % (what, n, p.relative_to(out)) for n in needles if n.encode() in data]
    for line in found:
        print("✗ " + line)
    if found:
        sys.exit("✗ build-check: the mock mode leaked into the production build")
    print("✓ build-check: %d files, no MSW, no fixtures, no review layer" % len(files))

#!/usr/bin/env python3
"""model-profile.py [economy | default | show] [--root DIR] — an OPTIONAL model profile for this machine (C-19, Saúl Pérez,
2026-11-02; the effort level added by C-23, 2026-11-04). `economy` writes `model: sonnet`, `advisorModel: opus` and `effortLevel:
medium` into the main checkout's `.claude/settings.local.json` (ignored by git, read by Claude Code also from a worktree);
`default` removes them again, but only while they still hold the values `economy` wrote, so a value set by hand survives; `show`
prints them and the effort that resolves from what this script can read (environment, local, project and user files). `economy`
refuses to replace a value set by hand
unless FORCE=1 (then `default` cannot restore it, and says so). The committed `.claude/settings.json` is never touched: the
project does not impose a model. What was measured and what was not: docs/models.md.

Exit 0 done, 2 for an unknown mode, a hand-set value without FORCE=1, a local file that is not a JSON object, or a file that
cannot be written (nothing is written then). Standard library only.
"""
import json
import os
import subprocess
import sys
import tempfile

ECONOMY = {"model": "sonnet", "advisorModel": "opus", "effortLevel": "medium"}
MODES = ("economy", "default", "show")
SETTINGS_LEVELS = ("low", "medium", "high", "xhigh")  # `max` is accepted in neither settings key (model-config, 2026-11-04)
ENV_LEVELS = SETTINGS_LEVELS + ("max",)
# what the aliases resolve to on the Anthropic API (model-config version history, 2026-11-04: Claude Code ≥ 2.1.293)
ALIASES = {"opus": "claude-opus-5-5", "sonnet": "claude-sonnet-5-5", "haiku": "claude-haiku-5-5"}
NO_FETCH = "turns feature-flag fetching off, and with it the advisor"
THIRD_PARTY = "selects a third-party provider, where the advisor is not available"
WARN = (  # variables that silently change what the profile does (code.claude.com/docs/en/env-vars, 2026-11-02)
    # (name, any non-empty value counts: True | only a true-ish value: False, why)
    ("ANTHROPIC_MODEL", True, "overrides the `model` key: the session will not start on sonnet"),
    ("DISABLE_TELEMETRY", True, NO_FETCH),
    ("CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC", True, NO_FETCH),
    ("DISABLE_GROWTHBOOK", False, NO_FETCH),
    ("DO_NOT_TRACK", False, NO_FETCH),
    ("CLAUDE_CODE_DISABLE_ADVISOR_TOOL", False, "turns the advisor off; `advisorModel` is ignored"),
    ("CLAUDE_CODE_USE_BEDROCK", False, THIRD_PARTY),
    ("CLAUDE_CODE_USE_VERTEX", False, THIRD_PARTY),
    ("CLAUDE_CODE_USE_FOUNDRY", False, THIRD_PARTY),
    ("CLAUDE_CODE_USE_ANTHROPIC_AWS", False, THIRD_PARTY),
    ("CLAUDE_CODE_EFFORT_LEVEL", True,
     "overrides every `effortLevel`, the /effort choice and the agents' `effort:` (browser-runner would not run at low)"),
    ("CLAUDE_CODE_SUBAGENT_MODEL_FORCE", False,
     "makes Claude Code ignore every agent's `model:` (browser-runner would not run on haiku)"),
)


def git(start, *args):
    return subprocess.run(["git", "-C", start, "rev-parse", "--path-format=absolute"] + list(args),
                          capture_output=True, text=True, check=True).stdout.strip()


def main_root(start):
    """The main checkout of the repo `start` belongs to (a worktree's local settings live there); `start` without git.
    A linked worktree's git dir differs from the common dir, whose parent is the main checkout; otherwise (a plain
    repo, a submodule, a --separate-git-dir) the work tree's top level is the root."""
    try:
        if git(start, "--git-dir") != git(start, "--git-common-dir"):
            return os.path.realpath(os.path.dirname(git(start, "--git-common-dir")))
        return os.path.realpath(git(start, "--show-toplevel"))
    except (OSError, subprocess.CalledProcessError):
        return os.path.realpath(start)


def load(path):
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError("it is not a JSON object")
    return data


def save(path, data):
    """Through a temporary file and a rename: a write cut short never leaves the person's permissions half written. A
    symlinked file is written at its target, which keeps its mode."""
    path = os.path.realpath(path)
    folder = os.path.dirname(path)
    os.makedirs(folder, exist_ok=True)
    mode = os.stat(path).st_mode & 0o777 if os.path.exists(path) else 0o644
    fd, tmp = tempfile.mkstemp(prefix=".settings.local.", suffix=".json", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def read_quiet(path):
    """A settings file as a dict; {} when it is missing or unreadable (show never fails on someone else's file)."""
    try:
        return load(path)
    except (ValueError, UnicodeDecodeError, OSError):
        return {}


def effort_in_effect(root, local, environ):
    """(level, source) the effort resolves to from what a script can read, or (None, why). Order (code.claude.com/docs/en/
    model-config, 2026-11-04): CLAUDE_CODE_EFFORT_LEVEL, then settings; across files the project's local file, the committed
    project file, the user's ~/.claude/settings.json (the local file beats the user's: measured 2026-11-04, Claude Code
    2.1.317); inside a file the level saved for the model before the general `effortLevel` (assumed: the doc defers the rule to
    its `modelSettings` reference). `max` is not accepted in settings; the user's general level does not count for Opus 5.5
    (doc). /effort in a session and --effort are invisible here."""
    env = environ.get("CLAUDE_CODE_EFFORT_LEVEL", "").strip()
    if env:
        return (env.lower(), "CLAUDE_CODE_EFFORT_LEVEL") if env.lower() in ENV_LEVELS else (None, "CLAUDE_CODE_EFFORT_LEVEL=%s is not a level" % env)
    home = os.path.expanduser("~")
    files = [(os.path.join(root, ".claude", "settings.local.json"), local, False),
             (os.path.join(root, ".claude", "settings.json"), read_quiet(os.path.join(root, ".claude", "settings.json")), False),
             (os.path.join(home, ".claude", "settings.json"), read_quiet(os.path.join(home, ".claude", "settings.json")), True)]
    model = environ.get("ANTHROPIC_MODEL", "").strip()
    for _, data, _u in files:
        model = model or (data.get("model") if isinstance(data.get("model"), str) else "")
    base = model.split("[")[0].strip()  # `sonnet[1m]` is sonnet
    # modelSettings is keyed by full id (measured 2026-11-04: `claude-opus-5-5`), the `model` setting is often an alias
    names = [n for n in (model, base, ALIASES.get(base.lower(), "")) if n]
    for path, data, is_user in files:
        per, hit = data.get("modelSettings"), None
        for name in names:
            if isinstance(per, dict) and isinstance(per.get(name), dict):
                hit = name
                break
        level = per[hit].get("effortLevel") if hit else None
        if level in SETTINGS_LEVELS:
            return level, "%s → modelSettings.%s.effortLevel" % (path, hit)
        level = data.get("effortLevel")
        if level in SETTINGS_LEVELS:
            if is_user and "opus" in model.lower():
                continue  # «a top-level effortLevel in your user settings file doesn't count for Opus 5.5»
            note = "" if model or not is_user else "; not counted if your default model is an Opus"
            return level, "%s → effortLevel%s" % (path, note)
    return None, "no file this script reads sets one"


def main():
    args = sys.argv[1:]
    root = os.getcwd()
    if "--root" in args:
        i = args.index("--root")
        if i + 1 >= len(args):
            print("model-profile: --root needs a directory", file=sys.stderr)
            return 2
        root = args[i + 1]
        del args[i:i + 2]
    mode = args[0] if args else "show"
    if mode not in MODES or len(args) > 1:
        print("model-profile: unknown value %r: use MODELS=economy (sonnet + opus advisor + effort medium) or MODELS=default (remove them); "
              "bare `make model-profile` shows the current ones" % " ".join(args), file=sys.stderr)
        return 2
    path = os.path.join(main_root(root), ".claude", "settings.local.json")
    try:
        data = load(path)
    except (ValueError, UnicodeDecodeError, OSError) as e:
        print("model-profile: %s is not a readable JSON object (%s): fix it by hand; nothing was written" % (path, e),
              file=sys.stderr)
        return 2

    if mode == "show":
        for k in ECONOMY:
            print("%s: %s" % (k, data.get(k, "(unset)")))
        print("(from %s; user and project settings may still set them: /status shows what loaded)" % path)
        level, source = effort_in_effect(os.path.dirname(os.path.dirname(path)), data, os.environ)
        print("effort in effect: %s" % ("%s (%s)" % (level, source) if level else "the model's default (%s)" % source))
        print("(an estimate from the environment, the project's files and ~/.claude/settings.json: /effort in a session and "
              "--effort are invisible here; `claude -p \"/effort status\"` prints the real level without spending tokens)")
        return 0

    for var, any_value, why in WARN:
        value = os.environ.get(var, "")
        if value and (any_value or value.strip().lower() not in ("0", "false", "no", "off")):
            print("warning: %s is set: it %s" % (var, why), file=sys.stderr)
    before = dict(data)
    if mode == "economy":
        hand = {k: data[k] for k, v in ECONOMY.items() if k in data and data[k] != v}
        if hand and os.environ.get("FORCE") != "1":
            print("model-profile: %s set by hand in %s; economy would replace it and default could not restore it. "
                  "Remove it yourself, or run again with FORCE=1; nothing was written" % (
                      ", ".join("%s: %s" % kv for kv in hand.items()), path), file=sys.stderr)
            return 2
        for k, v in hand.items():
            print("%s: %s replaced by %s (default will not restore it: note it if you want it back)" % (k, v, ECONOMY[k]))
        data.update(ECONOMY)
    else:
        for k, v in ECONOMY.items():
            if k not in data:
                continue
            if data[k] == v:
                del data[k]
            else:
                print("%s: %s kept (set by hand, not by the economy profile)" % (k, data[k]))
    if data == before:
        print("model-profile %s: nothing to change in %s" % (mode, path))
        return 0
    try:
        save(path, data)
    except OSError as e:
        print("model-profile: cannot write %s (%s); nothing was changed" % (path, e.strerror or e), file=sys.stderr)
        return 2
    print("model-profile %s: %s written (model: %s · advisorModel: %s · effortLevel: %s); new sessions pick it up" % (
        mode, path, data.get("model", "(unset)"), data.get("advisorModel", "(unset)"), data.get("effortLevel", "(unset)")))
    return 0


if __name__ == "__main__":
    sys.exit(main())

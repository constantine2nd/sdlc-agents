#!/usr/bin/env python3
"""PreToolUse hook for the sdlc- agents: rules that must hold go here, not in prompts.

Reads the hook input (JSON) on stdin. Denies the call with a reason the agent sees, or stays silent (no decision).

Rules:
  1. No sdlc agent may push, open or merge a pull request.
  2. No sdlc agent may commit on main or master.
  3. sdlc-implementer may not edit test files or the spec (it reports test disputes instead).
  4. No sdlc agent may rebase or run sdlc-tidy, except the read-only `sdlc-tidy <slug> --show` (the orchestrator
     tidies at the final gate).

Test paths: the defaults below, or one regular expression per line in <project>/.sdlc/test-paths (# for comments).
"""
import json
import os
import re
import shlex
import subprocess
import sys

PUSH_OR_PR = re.compile(r"\bgit\b(?:\s+-[cC]\s+\S+)*\s+push\b|\bgh\s+pr\s+(?:create|merge)\b")
COMMIT = re.compile(r"\bgit\b(?:\s+-[cC]\s+\S+)*\s+commit\b")
REBASE = re.compile(r"\bgit\b(?:\s+-[cC]\s+\S+)*\s+rebase\b")
TIDY = re.compile(r"(?:^|[;&|(`\n]|\$\()\s*(?:\w+=\S*\s+)*"
                  r"(?:(?:python3?|bash|sh|env)\s+(?:-\S+\s+)*(?:\w+=\S*\s+)*)?(?:\S*/)?sdlc-tidy\b")
END_OF_COMMAND = re.compile(r"[;&|`)\n]")
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}

DEFAULT_TEST_PATHS = [
    r"(^|/)(test|tests|__tests__|testing|spec|src/test)/",  # test folders
    r"\.(test|spec)\.[^/]+$",                               # x.test.js, x.spec.ts
    r"(^|/)test_[^/]+\.py$|_test\.(py|go|rb|exs?)$",        # test_x.py, x_test.go
    r"(Test|Tests|Spec|IT)\.(java|kt|scala)$",              # XTest.java, XSpec.scala
    r"(^|/)docs/specs/",                                    # the spec itself
]


def deny(reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": reason,
    }}))
    sys.exit(0)


def test_patterns(project):
    custom = os.path.join(project, ".sdlc", "test-paths")
    if os.path.isfile(custom):
        with open(custom, encoding="utf-8") as f:
            lines = [l.strip() for l in f if l.strip() and not l.lstrip().startswith("#")]
        if lines:
            return [re.compile(l) for l in lines]
    return [re.compile(p) for p in DEFAULT_TEST_PATHS]


def tidy_changes_state(command):
    """True if any sdlc-tidy run in the command is not a read-only --show run."""
    for m in TIDY.finditer(command):
        rest = command[m.end():]
        end = END_OF_COMMAND.search(rest)
        try:
            tokens = shlex.split(rest[:end.start()] if end else rest)
        except ValueError:
            return True  # can't tell what it runs: deny
        if "--show" not in tokens:
            return True
    return False


def current_branch(cwd):
    try:
        out = subprocess.run(["git", "-C", cwd, "rev-parse", "--abbrev-ref", "HEAD"],
                             capture_output=True, text=True, timeout=5)
        return out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def relative(path, project):
    path = os.path.normpath(path)
    project = os.path.normpath(project)
    if os.path.isabs(path) and (path == project or path.startswith(project + os.sep)):
        path = os.path.relpath(path, project)
    return path.replace(os.sep, "/")


def edited_paths(tool, tool_input):
    if tool == "NotebookEdit":
        return [tool_input.get("notebook_path", "")]
    return [tool_input.get("file_path", "")]


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return  # not our input: no decision
    agent = data.get("agent_type") or ""
    if not agent.startswith("sdlc-"):
        return  # the main session and other agents are not governed here
    tool = data.get("tool_name", "")
    tool_input = data.get("tool_input") or {}
    cwd = data.get("cwd") or os.getcwd()
    project = os.environ.get("CLAUDE_PROJECT_DIR") or cwd

    if tool == "Bash":
        command = tool_input.get("command", "")
        if PUSH_OR_PR.search(command):
            deny(f"{agent} may not push or open/merge a pull request. Stop and report: the person does that at the final gate.")
        if COMMIT.search(command) and current_branch(cwd) in ("main", "master"):
            deny(f"{agent} may not commit on {current_branch(cwd)}. Stop and report: work happens on a feature branch.")
        if REBASE.search(command) or tidy_changes_state(command):
            deny(f"{agent} may not rebase or run sdlc-tidy (only `sdlc-tidy <slug> --show` is allowed). Stop and report: "
                 "the orchestrator tidies the history at the final gate, after the person's OK.")
        return

    if tool in EDIT_TOOLS and agent == "sdlc-implementer":
        patterns = test_patterns(project)
        for path in edited_paths(tool, tool_input):
            rel = relative(path, project)
            if any(p.search(rel) for p in patterns):
                deny(f"sdlc-implementer may not change {rel}: tests and the spec are written by other agents. "
                     "If a test or the spec looks wrong, leave it and report it as a test dispute or spec gap.")


if __name__ == "__main__":
    main()

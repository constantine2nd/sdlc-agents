#!/usr/bin/env python3
"""PreToolUse hook for the sdlc- agents: rules that must hold go here, not in prompts.

Reads the hook input (JSON) on stdin. Denies the call with a reason the agent sees, or stays silent (no decision).

Rules:
  1. No sdlc agent may push, open or merge a pull request.
  2. No sdlc agent may commit on main or master.
  3. sdlc-implementer may not edit test files or the spec (it reports test disputes instead).
  4. No sdlc agent may rebase, pull, or run sdlc-tidy, except a plain `sdlc-tidy <slug> --show`. A strict word
     rule: a command that mentions rebase, sdlc-tidy or git pull is denied unless it is a plain read-only
     command or a plain --show run.
  5. Only sdlc-api-contract may commit (rule 2 still applies to it). Every other sdlc agent leaves its changes in
     the working tree for the orchestrator. A plain read-only command that only mentions `git commit` passes, as in
     rule 4. Checked after rule 2 and before rule 4.
  Rules 1, 2 and 5 are strict word rules like rule 4: with quotes and backslashes removed, a command that has the
  word push, the words gh ... pr ... create/merge, or the word commit is denied unless it is a plain read-only
  command. They parse no git options.

Test paths: the defaults below, or one regular expression per line in <project>/.sdlc/test-paths (# for comments).
"""
import json
import os
import re
import shlex
import subprocess
import sys

WORD_CHARS = "A-Za-z0-9_"  # a word is not touched by one of these on either side
COMMIT_WORD = re.compile(rf"(?<![{WORD_CHARS}])commit(?![{WORD_CHARS}])")  # rules 2 and 5
PUSH_WORD = re.compile(rf"(?<![{WORD_CHARS}])push(?![{WORD_CHARS}])")      # rule 1
GH_WORD = re.compile(r"\bgh\b")
PR_WORD = re.compile(r"\bpr\b")
PR_WRITE = re.compile(r"\b(?:create|merge)\b")
MAY_COMMIT = {"sdlc-api-contract"}  # rule 5: the one-off setup agent outside the pipelines commits its own work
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


def current_branch(cwd):
    try:
        out = subprocess.run(["git", "-C", cwd, "rev-parse", "--abbrev-ref", "HEAD"],
                             capture_output=True, text=True, timeout=5)
        return out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


RULE4_WORDS = ("rebase", "sdlc-tidy", "git-pull")
GIT_NAME = re.compile(r"\bgit\b")
PULL_WORD = re.compile(r"\bpull\b")
QUOTES = {ord(c): None for c in "'\"\\"}
READ_ONLY = {"cat", "head", "tail", "ls", "stat", "file", "wc", "grep", "egrep", "fgrep", "diff", "cmp", "readlink",
             "realpath", "basename", "dirname", "echo", "printf", "test", "cd", "pwd"}
GIT_READ_ONLY = {"log", "show", "diff", "status", "blame"}
SEPARATOR = re.compile(r"\|\||&&|[|;]")
NOT_READ_ONLY_CHARS = set("$`<>()\n")
SHOW_CHARS = re.compile(r"[A-Za-z0-9._/~^@ -]+")
SCRIPT = re.compile(r"(?:~/|/|\.{1,2}/)?(?:[A-Za-z0-9._-]+/)*sdlc-tidy")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/~^@-]*")


def rule4_violation(command):
    """Rule 4: True if the command could rebase, pull, or run sdlc-tidy other than a plain --show run."""
    text = command.translate(QUOTES)
    if not (any(word in text for word in RULE4_WORDS) or git_then_pull(text)):
        return False
    return not (read_only_use(command) or show_run(command))


def read_only_use(command):
    """Exception (a): only read-only commands, joined by | ; && ||, and no $ ` < > ( ) or newline."""
    if any(c in NOT_READ_ONLY_CHARS for c in command):
        return False
    for segment in SEPARATOR.split(command):
        if "&" in segment:
            return False
        try:
            words = shlex.split(segment)
        except ValueError:
            return False
        if not words:
            return False
        if words[0] == "git":
            if len(words) < 2 or words[1] not in GIT_READ_ONLY:
                return False
        elif words[0] not in READ_ONLY:
            return False
    return True


def show_run(command):
    """Exception (b): exactly one plain `sdlc-tidy <slug> --show` run, optional --base <ref> and --allow-mixed."""
    command = command.strip()
    if not SHOW_CHARS.fullmatch(command):
        return False
    words = command.split()
    if not SCRIPT.fullmatch(words[0]):
        return False
    slug, seen, rest, i = None, [], words[1:], 0
    while i < len(rest):
        word = rest[i]
        if word in ("--show", "--allow-mixed") and word not in seen:
            seen.append(word)
        elif word == "--base" and word not in seen and i + 1 < len(rest) and NAME.fullmatch(rest[i + 1]):
            seen.append(word)
            i += 1
        elif slug is None and NAME.fullmatch(word):
            slug = word
        else:
            return False
        i += 1
    return slug is not None and "--show" in seen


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


def git_then_pull(text):
    """Rule 4 trigger: the word git, and later the word pull. Same as \\bgit\\b.*\\bpull\\b, but linear."""
    git = GIT_NAME.search(text)
    return bool(git and PULL_WORD.search(text, git.end()))


def gh_pr_write(text):
    """Rule 1 trigger: the word gh, later the word pr, later create or merge."""
    gh = GH_WORD.search(text)
    pr = gh and PR_WORD.search(text, gh.end())
    return bool(pr and PR_WRITE.search(text, pr.end()))


def pushes(command):
    """Rule 1: the word push, or gh ... pr ... create/merge, in the quote-stripped text, unless plain read-only."""
    text = command.translate(QUOTES)
    return bool(PUSH_WORD.search(text) or gh_pr_write(text)) and not read_only_use(command)


def commits(command):
    """Rules 2 and 5: the word commit in the quote-stripped text, unless plain read-only."""
    text = command.translate(QUOTES)
    return bool(COMMIT_WORD.search(text)) and not read_only_use(command)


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
        if pushes(command):
            deny(f"{agent} may not push or open/merge a pull request. Stop and report: the person does that at the final gate.")
        if commits(command):
            branch = current_branch(cwd)
            if branch in ("main", "master"):
                deny(f"{agent} may not commit on {branch}. Stop and report: work happens on a feature branch.")
            if agent not in MAY_COMMIT:
                deny(f"{agent} may not commit: the orchestrator commits each stage (spec:, tests:, feat:/fix:, docs:). "
                     "Leave your changes in the working tree and report.")
        if rule4_violation(command):
            deny(f"{agent} may not rebase, pull, or run sdlc-tidy other than a plain `sdlc-tidy <slug> --show`. A command "
                 "that mentions rebase, sdlc-tidy or git pull passes only as a plain read-only command (cat, grep, "
                 "git log/show/diff/status/blame, ...). Stop and report: the orchestrator does this at the final gate.")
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

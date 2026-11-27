#!/usr/bin/env python3
"""PreToolUse hook for the sdlc- agents: rules that must hold go here, not in prompts.

Reads the hook input (JSON) on stdin. Denies the call with a reason the agent sees, or stays silent (no decision).

Rules:
  1. No sdlc agent may push, open or merge a pull request.
  2. No sdlc agent may commit on main or master.
  3. sdlc-implementer may not edit test files or the spec (it reports test disputes instead).
  4. No sdlc agent may rebase (`git rebase`, or a `git pull` that rebases) or run sdlc-tidy, except the read-only
     `sdlc-tidy <slug> --show`. Commands are read as shell words: quoted text, heredoc bodies and comments are data.

Test paths: the defaults below, or one regular expression per line in <project>/.sdlc/test-paths (# for comments).
"""
import json
import os
import re
import subprocess
import sys

PUSH_OR_PR = re.compile(r"\bgit\b(?:\s+-[cC]\s+\S+)*\s+push\b|\bgh\s+pr\s+(?:create|merge)\b")
COMMIT = re.compile(r"\bgit\b(?:\s+-[cC]\s+\S+)*\s+commit\b")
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


SHELLS = {"sh", "bash", "dash", "zsh", "ksh"}
READ_ONLY = {"cat", "less", "more", "head", "tail", "ls", "stat", "file", "wc", "grep", "egrep", "fgrep", "rg", "diff",
             "cmp", "readlink", "realpath", "basename", "dirname", "echo", "printf", "test", "[", "chmod"}
GIT_OPTS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--super-prefix", "--config-env"}
FALSE_WORDS = {"false", "no", "off", "0"}
ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
MAX_DEPTH = 5


class Unparsed(ValueError):
    pass


def shell_commands(text):
    commands = []
    _parse(text, 0, commands, None)
    return commands


def _parse(text, i, commands, closer):
    n = len(text)
    words, word = [], []
    state = {"in_word": False, "drop": None}
    heredocs = []
    depth = 0

    def end_word():
        if state["in_word"]:
            w = "".join(word)
            if state["drop"] is None:
                words.append(w)
            elif state["drop"] != "redirect":
                heredocs.append((w, state["drop"] == "heredoc-"))
            state["drop"] = None
        word.clear()
        state["in_word"] = False

    def end_command():
        end_word()
        if words:
            commands.append(list(words))
        words.clear()

    while i < n:
        c = text[i]
        if c == closer and closer == "`":
            end_command()
            return i + 1
        if c == ")" and closer == ")" and depth == 0:
            end_command()
            return i + 1
        if c in " \t":
            end_word()
            i += 1
        elif c == "\n":
            end_command()
            i += 1
            for delim, strip in heredocs:
                while i < n:
                    j = text.find("\n", i)
                    line = text[i:j if j >= 0 else n]
                    i = j + 1 if j >= 0 else n
                    if (line.lstrip("\t") if strip else line) == delim:
                        break
            heredocs.clear()
        elif c == "\\":
            if i + 1 < n and text[i + 1] != "\n":
                word.append(text[i + 1])
                state["in_word"] = True
            i += 2
        elif c == "'":
            j = text.find("'", i + 1)
            if j < 0:
                raise Unparsed("unterminated '")
            word.append(text[i + 1:j])
            state["in_word"] = True
            i = j + 1
        elif c == "$" and text.startswith("$'", i):
            j = i + 2
            while j < n and text[j] != "'":
                j += 2 if text[j] == "\\" else 1
            if j >= n:
                raise Unparsed("unterminated $'")
            word.append(text[i + 2:j])
            state["in_word"] = True
            i = j + 1
        elif c == '"':
            i = _double(text, i + 1, word, commands)
            state["in_word"] = True
        elif c == "$" and text.startswith("$(", i):
            j = _parse(text, i + 2, commands, ")")
            word.append(text[i:j])
            state["in_word"] = True
            i = j
        elif c == "`":
            j = _parse(text, i + 1, commands, "`")
            word.append(text[i:j])
            state["in_word"] = True
            i = j
        elif c == "#" and not state["in_word"]:
            j = text.find("\n", i)
            i = j if j >= 0 else n
        elif c in ";&|()":
            if closer == ")" and c == "(":
                depth += 1
            elif closer == ")" and c == ")":
                depth -= 1
            end_command()
            i += 1
        elif c in "<>":
            end_word()
            if text.startswith("<<<", i):
                state["drop"], i = "redirect", i + 3
            elif text.startswith("<<-", i):
                state["drop"], i = "heredoc-", i + 3
            elif text.startswith("<<", i):
                state["drop"], i = "heredoc", i + 2
            else:
                i += 1
                while i < n and text[i] in "<>&|":
                    i += 1
                state["drop"] = "redirect"
        else:
            word.append(c)
            state["in_word"] = True
            i += 1
    if closer:
        raise Unparsed("unterminated " + closer)
    end_command()
    return n


def _double(text, i, word, commands):
    n = len(text)
    while i < n:
        c = text[i]
        if c == '"':
            return i + 1
        if c == "\\" and i + 1 < n and text[i + 1] in '"\\$`\n':
            if text[i + 1] != "\n":
                word.append(text[i + 1])
            i += 2
        elif c == "$" and text.startswith("$(", i):
            j = _parse(text, i + 2, commands, ")")
            word.append(text[i:j])
            i = j
        elif c == "`":
            j = _parse(text, i + 1, commands, "`")
            word.append(text[i:j])
            i = j
        else:
            word.append(c)
            i += 1
    raise Unparsed('unterminated "')


def rule4_violation(command, cwd, depth=0):
    if depth > MAX_DEPTH:
        return True
    try:
        commands = shell_commands(command)
    except Unparsed:
        return "sdlc-tidy" in command or "rebase" in command
    return any(violates(words, cwd, depth) for words in commands)


def violates(words, cwd, depth):
    while words and ASSIGNMENT.match(words[0]):
        words = words[1:]
    if not words:
        return False
    name = os.path.basename(words[0])
    if name in READ_ONLY:
        return False
    if name == "eval":
        return rule4_violation(" ".join(words[1:]), cwd, depth + 1)
    for k, w in enumerate(words):
        if "=" in w:
            continue
        base = os.path.basename(w)
        if base == "git":
            return git_rebases(words[k + 1:], cwd)
        if base == "sdlc-tidy":
            return not is_show_run(words[k + 1:])
        if base in SHELLS:
            script = shell_c_argument(words[k + 1:])
            if script is not None:
                return rule4_violation(script, cwd, depth + 1)
    return False


def is_show_run(args):
    for a in args:
        if a == "--":
            return False
        if a == "--show":
            return True
    return False


def shell_c_argument(args):
    j = 0
    while j < len(args):
        a = args[j]
        if a in ("-o", "+o"):
            j += 2
            continue
        if re.fullmatch(r"-[A-Za-z]*c[A-Za-z]*", a):
            return args[j + 1] if j + 1 < len(args) else ""
        if a == "--" or not a.startswith(("-", "+")):
            return None
        j += 1
    return None


def git_rebases(args, cwd):
    repo, config, j = cwd, [], 0
    while j < len(args):
        a = args[j]
        if a in GIT_OPTS_WITH_VALUE:
            value = args[j + 1] if j + 1 < len(args) else ""
            if a == "-C":
                repo = os.path.join(repo, os.path.expanduser(value))
            elif a == "-c":
                config.append(value)
            j += 2
        elif a.startswith("-"):
            j += 1
        else:
            break
    if j >= len(args):
        return False
    sub, rest = args[j], args[j + 1:]
    if sub == "rebase":
        return True
    if sub == "pull":
        return pull_rebases(rest, config, repo)
    return False


def pull_rebases(rest, config, repo):
    decided = None
    for a in rest:
        if a == "--":
            break
        if a == "--no-rebase":
            decided = False
        elif a == "--rebase":
            decided = True
        elif a.startswith("--rebase="):
            decided = a.split("=", 1)[1].lower() not in FALSE_WORDS
        elif re.fullmatch(r"-[A-Za-z]*r[A-Za-z]*", a):
            decided = True
    if decided is not None:
        return decided
    for item in config:
        key, _, value = item.partition("=")
        key = key.lower()
        if key == "pull.rebase" or (key.startswith("branch.") and key.endswith(".rebase")):
            decided = value.lower() not in FALSE_WORDS
    if decided is not None:
        return decided
    branch = current_branch(repo)
    for key in ([f"branch.{branch}.rebase"] if branch and branch != "HEAD" else []) + ["pull.rebase"]:
        value = git_config(repo, key)
        if value is not None:
            return value.lower() not in FALSE_WORDS
    return False


def git_config(repo, key):
    try:
        out = subprocess.run(["git", "-C", repo, "config", "--get", key], capture_output=True, text=True, timeout=5)
        return out.stdout.strip() if out.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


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
        if rule4_violation(command, cwd):
            deny(f"{agent} may not rebase (git rebase, or a git pull that rebases) or run sdlc-tidy other than "
                 "`sdlc-tidy <slug> --show`. Stop and report: the orchestrator tidies the history at the final gate, "
                 "after the person's OK.")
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

#!/usr/bin/env python3
"""PreToolUse hook for the sdlc- agents: rules that must hold go here, not in prompts.

Reads the hook input (JSON) on stdin. Denies the call with a reason the agent sees, or stays silent (no decision).

Rules:
  1. No sdlc agent may push, open or merge a pull request.
  2. No sdlc agent may commit on main or master.
  3. sdlc-implementer may not edit test files or the spec (it reports test disputes instead).
  4. No sdlc agent may rebase, pull, or run git-fold-fixups, except a plain `git-fold-fixups <slug> --show`. A strict word
     rule: a command that mentions rebase, fold-fixups (so also `git fold-fixups`), the old name sdlc-tidy, or git
     pull is denied unless it is a plain read-only command or a plain --show run.
  5. Only sdlc-api-contract may commit (rule 2 still applies to it). Every other sdlc agent leaves its changes in
     the working tree for the orchestrator. A plain read-only command that only mentions `git commit` passes, as in
     rule 4. Checked after rule 2 and before rule 4.
  Rules 1, 2 and 5 are strict word rules like rule 4. Every word rule reads two texts, and a hit in either counts:
  the normalised text (line continuations removed, a $ before a quote dropped, quotes and backslashes removed) and
  the text with only quotes and backslashes removed. A command that has the word push or commit, or the words
  gh ... pr ... create/merge/new, or gh ... api ... pulls, is denied unless it is a plain read-only command or a
  plain --show run whose --base value does not hold the word. They parse no git options. In rules 1, 2 and 5 a word
  right after . / or - does not count (.githooks/commit-msg, history.push(, pre-commit, tests/push/), except after
  git- (git-commit, git-push).
  A plain read-only command is one of READ_ONLY, git log/show/diff/status/blame, `sed -n <line>[,<line>]p`, sort
  without an output file or compress program, or uniq with at most one file.
  A --show run counts only with the installed script as its program, written as git-fold-fixups,
  ~/.claude/bin/git-fold-fixups, or the absolute path of $HOME/.claude/bin/git-fold-fixups or of
  $CLAUDE_CONFIG_DIR/bin/git-fold-fixups (expanded: a literal $ does not pass). `git fold-fixups` (two words) and
  the old name sdlc-tidy never count as a --show run.
  Fail closed: an unusable .sdlc/test-paths denies every sdlc-implementer edit, and any other error while checking
  an sdlc agent's call denies that call.

Test paths: the defaults below, or one regular expression per line in <project>/.sdlc/test-paths (# for comments).
The defaults never match a Markdown (.md) file under the top-level docs/ folder, other than docs/specs/.
"""
import json
import os
import re
import shlex
import subprocess
import sys

WORD_CHARS = "A-Za-z0-9_"  # a word is not touched by one of these on either side
# Rules 1, 2 and 5 also skip a word right after . / or -, which is a path, a method or a longer name
# (.githooks/commit-msg, history.push(, pre-commit, ./internal/push/), but not after git- (git-commit, git-push).
WORD_START = rf"(?:(?<![{WORD_CHARS}./-])|(?<=git-))"
COMMIT_WORD = re.compile(rf"{WORD_START}commit(?![{WORD_CHARS}])")  # rules 2 and 5
PUSH_WORD = re.compile(rf"{WORD_START}push(?![{WORD_CHARS}])")      # rule 1
GH_WORD = re.compile(r"\bgh\b")
PR_WORD = re.compile(r"\bpr\b")
PR_WRITE = re.compile(r"\b(?:create|merge|new)\b")
API_WORD = re.compile(r"\bapi\b")
PULLS_WORD = re.compile(r"\bpulls\b")
DOLLAR_QUOTE = re.compile(r"\$(?=['\"])")
MAY_COMMIT = {"sdlc-api-contract"}  # rule 5: the one-off setup agent outside the pipelines commits its own work
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}

DEFAULT_TEST_PATHS = [
    r"(^|/)(test|tests|__tests__|testing|spec|src/test)/",  # test folders
    r"\.(test|spec)\.[^/]+$",                               # x.test.js, x.spec.ts
    r"(^|/)test_[^/]+\.py$|_test\.(py|go|rb|exs?)$",        # test_x.py, x_test.go
    r"(Test|Tests|Spec|IT)\.(java|kt|scala)$",              # XTest.java, XSpec.scala
    r"(^|/)docs/specs/",                                    # the spec itself
]
NOT_DOCS_MARKDOWN = r"^(?!docs/(?!specs/)(?s:.*)\.md\Z)(?s:.*?)"  # the defaults skip docs/**/*.md, except docs/specs/
TEST_PATHS_FILE = ".sdlc/test-paths"
UTF8_BOM = b"\xef\xbb\xbf"


class BadTestPaths(Exception):
    """.sdlc/test-paths exists but cannot be used. str() names the file, and the line when there is one."""

    def __init__(self, problem, line=None):
        self.problem, self.line = problem, line
        where = f"{TEST_PATHS_FILE} line {line}" if line else TEST_PATHS_FILE
        super().__init__(f"{where} {problem}")


def deny(reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": reason,
    }}))
    sys.exit(0)


def test_patterns(project):
    """The test-path regexes: .sdlc/test-paths as written, else the defaults. Raises BadTestPaths."""
    custom = os.path.join(project, ".sdlc", "test-paths")
    if os.path.lexists(custom):
        if not os.path.isfile(custom):
            raise BadTestPaths("is not a regular file")
        try:
            with open(custom, "rb") as f:
                data = f.read()
        except OSError as e:
            raise BadTestPaths(f"cannot be read ({e.strerror or type(e).__name__})")
        if data.startswith(UTF8_BOM):
            data = data[len(UTF8_BOM):]  # a leading byte-order mark is not part of the first pattern
        patterns = []
        for number, raw in enumerate(data.splitlines(), 1):  # \n, \r\n and a lone \r, as text mode did
            try:
                line = raw.decode("utf-8").strip()
            except UnicodeDecodeError:
                raise BadTestPaths("is not valid UTF-8", number)
            if not line or line.startswith("#"):
                continue
            try:
                patterns.append(re.compile(line))
            except re.error as e:
                raise BadTestPaths(f"is not a valid regular expression ({e})", number)
        if patterns:
            return patterns
    return [re.compile(NOT_DOCS_MARKDOWN + f"(?:{p})") for p in DEFAULT_TEST_PATHS]


def current_branch(cwd):
    try:
        out = subprocess.run(["git", "-C", cwd, "rev-parse", "--abbrev-ref", "HEAD"],
                             capture_output=True, text=True, timeout=5)
        return out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


RULE4_WORDS = ("rebase", "fold-fixups", "sdlc-tidy", "git-pull")  # fold-fixups also covers `git fold-fixups`
GIT_NAME = re.compile(r"\bgit\b")
PULL_WORD = re.compile(r"\bpull\b")
QUOTES = {ord(c): None for c in "'\"\\"}
READ_ONLY = {"cat", "head", "tail", "ls", "stat", "file", "wc", "grep", "egrep", "fgrep", "diff", "cmp", "readlink",
             "realpath", "basename", "dirname", "echo", "printf", "test", "cd", "pwd", "cut", "tr", "nl"}
GIT_READ_ONLY = {"log", "show", "diff", "status", "blame"}
SED_PRINT = re.compile(r"[0-9]+(,[0-9]+)?p")  # sed -n 10,20p: the only sed script read_only_use accepts


def sed_prints(args):
    """sed only as `sed -n <line>[,<line>]p [file...]`: any other script could write (w) or run a command (e)."""
    return len(args) >= 2 and args[0] == "-n" and bool(SED_PRINT.fullmatch(args[1])) and \
        not any(a.startswith("-") for a in args[2:])


def sort_reads(args):
    """sort without an output file or a compress program."""
    return not any(a.startswith(("-o", "--o", "--c")) or (a.startswith("-") and not a.startswith("--") and "o" in a)
                   for a in args)


def uniq_reads(args):
    """uniq with at most one file: a second one is its output file. Only options without a value (-c -d -u -i)."""
    return all(a in ("-c", "-d", "-u", "-i") for a in args if a.startswith("-")) and \
        len([a for a in args if not a.startswith("-")]) <= 1


READ_ONLY_CHECKED = {"sed": sed_prints, "sort": sort_reads, "uniq": uniq_reads}
SEPARATOR = re.compile(r"\|\||&&|[|;]")
NOT_READ_ONLY_CHARS = set("$`<>()\n")
SHOW_CHARS = re.compile(r"[A-Za-z0-9._/~^@ -]+")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/~^@-]*")


def normalise(command):
    """The text the word rules see (K2, K3): line continuations removed, then a $ before a quote, then the quotes."""
    out, i, n = [], 0, len(command)
    while i < n:
        j = command.find("\\", i)
        if j < 0:
            out.append(command[i:])
            break
        out.append(command[i:j])
        k = j
        while k < n and command[k] == "\\":
            k += 1
        run = k - j
        if k < n and command[k] == "\n" and run % 2 == 1:
            out.append("\\" * (run - 1))  # the last backslash escapes the newline: a line continuation
            i = k + 1
        else:
            out.append("\\" * run)
            i = k
    text = DOLLAR_QUOTE.sub("", "".join(out))
    return text.translate(QUOTES)


def word_texts(command):
    """The two texts every word rule reads; a hit in either counts. The second one keeps every newline, so a
    backslash at the end of a comment cannot glue the next line's first word onto the comment."""
    return normalise(command), command.translate(QUOTES)


def rule4_violation(command):
    """Rule 4: True if the command could rebase, pull, or run git-fold-fixups other than a plain --show run."""
    texts = word_texts(command)
    if not any(any(word in text for word in RULE4_WORDS) or git_then_pull(text) for text in texts):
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
        elif words[0] in READ_ONLY_CHECKED:
            if not READ_ONLY_CHECKED[words[0]](words[1:]):
                return False
        elif words[0] not in READ_ONLY:
            return False
    return True


def show_scripts():
    """A3: the program words a --show run may use, compared as exact strings. Read at each call, so the guard
    follows the HOME and CLAUDE_CONFIG_DIR it runs with, as git-fold-fixups's printed path does."""
    scripts = {"git-fold-fixups", "~/.claude/bin/git-fold-fixups",
               os.path.join(os.path.expanduser("~"), ".claude", "bin", "git-fold-fixups")}
    config = os.environ.get("CLAUDE_CONFIG_DIR")
    if config:
        scripts.add(os.path.join(os.path.abspath(os.path.expanduser(config)), "bin", "git-fold-fixups"))
    return scripts


def show_parts(command):
    """Exception (b): exactly one plain `git-fold-fixups <slug> --show` run of the installed script, optional --base <ref>
    and --allow-mixed. Returns (slug, base), with base "" when no --base is given, or None."""
    command = command.strip()
    if not SHOW_CHARS.fullmatch(command):
        return None
    words = command.split()
    if words[0] not in show_scripts():
        return None
    slug, base, seen, rest, i = None, "", [], words[1:], 0
    while i < len(rest):
        word = rest[i]
        if word in ("--show", "--allow-mixed") and word not in seen:
            seen.append(word)
        elif word == "--base" and word not in seen and i + 1 < len(rest) and NAME.fullmatch(rest[i + 1]):
            seen.append(word)
            base = rest[i + 1]
            i += 1
        elif slug is None and NAME.fullmatch(word):
            slug = word
        else:
            return None
        i += 1
    return (slug, base) if slug is not None and "--show" in seen else None


def show_run(command):
    """Rule 4's exception (b): a plain --show run of the installed script."""
    return show_parts(command) is not None


def show_excepts(command, word):
    """A3: the --show exception for rules 1, 2 and 5: a plain --show run whose --base value does not hold the word."""
    parts = show_parts(command)
    return parts is not None and not word.search(parts[1])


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


def after(text, *words):
    """True if the regexes match in this order, each after the end of the one before (one search each: linear)."""
    end = 0
    for word in words:
        m = word.search(text, end)
        if not m:
            return False
        end = m.end()
    return True


def pushes(command):
    """Rule 1: the word push, gh ... pr ... create/merge/new, or gh ... api ... pulls; unless excepted."""
    hit = any(PUSH_WORD.search(t) or after(t, GH_WORD, PR_WORD, PR_WRITE) or after(t, GH_WORD, API_WORD, PULLS_WORD)
              for t in word_texts(command))
    return bool(hit) and not (read_only_use(command) or show_excepts(command, PUSH_WORD))


def commits(command):
    """Rules 2 and 5: the word commit in either text, unless plain read-only or an allowed --show run."""
    hit = any(COMMIT_WORD.search(t) for t in word_texts(command))
    return bool(hit) and not (read_only_use(command) or show_excepts(command, COMMIT_WORD))


def check(data):
    agent = data.get("agent_type") or ""
    tool = data.get("tool_name", "")
    tool_input = data.get("tool_input") or {}
    cwd = data.get("cwd") or os.getcwd()
    project = os.environ.get("CLAUDE_PROJECT_DIR") or cwd

    if tool == "Bash":
        command = tool_input.get("command", "")
        if pushes(command):
            deny(f"{agent} may not push or open/merge a pull request. Stop and report: the person does that at the final gate."
                 " A file change denied only for a word in its text may be made with Edit or Write instead.")
        if commits(command):
            branch = current_branch(cwd)
            if branch in ("main", "master"):
                deny(f"{agent} may not commit on {branch}. Stop and report: work happens on a feature branch.")
            if agent not in MAY_COMMIT:
                deny(f"{agent} may not commit: the orchestrator commits each stage (spec:, tests:, feat:/fix:, docs:). "
                     "Leave your changes in the working tree and report."
                     " A file change denied only for a word in its text may be made with Edit or Write instead.")
        if rule4_violation(command):
            deny(f"{agent} may not rebase, pull, or run git-fold-fixups other than a plain `git-fold-fixups <slug> --show`. A command "
                 "that mentions rebase, git-fold-fixups or git pull passes only as a plain read-only command (cat, grep, "
                 "git log/show/diff/status/blame, ...). Stop and report: the orchestrator does this at the final gate.")
        return

    if tool in EDIT_TOOLS and agent == "sdlc-implementer":
        try:
            patterns = test_patterns(project)
        except BadTestPaths as e:
            deny(f"sdlc-implementer may not edit any file: {e}. The guard cannot tell test files from code "
                 "until it is fixed. Stop and report.")
        for path in edited_paths(tool, tool_input):
            rel = relative(path, project)
            if any(p.search(rel) for p in patterns):
                deny(f"sdlc-implementer may not change {rel}: tests and the spec are written by other agents. "
                     "If a test or the spec looks wrong, leave it and report it as a test dispute or spec gap.")


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return  # not our input: no decision
    if not isinstance(data, dict):
        return  # not our input either
    agent = data.get("agent_type") or ""
    if not isinstance(agent, str) or not agent.startswith("sdlc-"):
        return  # the main session and other agents are not governed here
    try:
        check(data)
    except Exception as e:  # deny() raises SystemExit, which is not an Exception, so a decision passes through
        deny(f"guard error ({type(e).__name__}: {e}): {agent}'s call is denied because the guard could not check it. "
             "Stop and report.")


if __name__ == "__main__":
    main()

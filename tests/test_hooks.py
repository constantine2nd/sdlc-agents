"""Tests for the pipeline's hooks. Run: python3 -m unittest discover -s tests"""
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUARD = os.path.join(ROOT, "hooks", "guard.py")
RUN_LOG = os.path.join(ROOT, "hooks", "run_log.py")


def load_guard():
    """followups-guard-tidy: hooks/guard.py as a module, for in-process checks (no bytecode written to hooks/)."""
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("sdlc_guard_under_test", GUARD)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(script, payload, env=None, timeout=20):
    # commit-ownership R30: GIT_ENV (defined below, read at call time), so a GIT_DIR in the caller's shell cannot
    # change a decision.
    out = subprocess.run([sys.executable, script], input=json.dumps(payload), capture_output=True, text=True,
                         env=dict(GIT_ENV, **(env or {})), timeout=timeout)
    return out


def decision(out):
    if not out.stdout.strip():
        return None
    return json.loads(out.stdout)["hookSpecificOutput"]["permissionDecision"]


def reason(out):
    if not out.stdout.strip():
        return None
    return json.loads(out.stdout)["hookSpecificOutput"]["permissionDecisionReason"]


# Rule 5 (docs/specs/commit-ownership.md, R6): the reason every governed agent gets for a commit.
COMMIT_REASON = ("{} may not commit: the orchestrator commits each stage (spec:, tests:, feat:/fix:, docs:). "
                 "Leave your changes in the working tree and report."
                 " A file change denied only for a word in its text may be made with Edit or Write instead.")
# Rule 1 (commit-ownership A3): the reason every sdlc agent gets for a push or a pull-request write.
PUSH_REASON = ("{} may not push or open/merge a pull request. Stop and report: the person does that at the final gate."
               " A file change denied only for a word in its text may be made with Edit or Write instead.")
# Every sdlc agent that rule 5 governs: all but sdlc-api-contract (an exact name, so sdlc-api-contract-x is governed).
GOVERNED = ("sdlc-analyst", "sdlc-spec-writer", "sdlc-test-writer", "sdlc-implementer", "sdlc-reviewer",
            "sdlc-doc-writer", "sdlc-debugger", "sdlc-test-architect", "sdlc-other", "sdlc-api-contract-x")
# commit-ownership R23: no global identity, no global or system git config, nothing from the caller's GIT_* variables.
# followups-guard-tidy A3 (R23): no CLAUDE_CONFIG_DIR either, since the guard's --show exception reads it; rows that need
# HOME or CLAUDE_CONFIG_DIR pass them in env=.
GIT_ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "CLAUDE_CONFIG_DIR"}
GIT_ENV.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
# Every sdlc agent: the governed ones and sdlc-api-contract.
ALL_SDLC = GOVERNED + ("sdlc-api-contract",)
# Rule 2's reason (commit-ownership R7), and the start of rule 4's (tidy-history R21).
MAIN_REASON = "{} may not commit on {}. Stop and report: work happens on a feature branch."
RULE4_PREFIX = "{} may not rebase, pull, or run git-fold-fixups"
# Rule 3's reason, and the fail-closed reason of followups-guard-tidy R9.
RULE3_REASON = ("sdlc-implementer may not change {}: tests and the spec are written by other agents. If a test or the "
                "spec looks wrong, leave it and report it as a test dispute or spec gap.")
BAD_PATHS_REASON = ("sdlc-implementer may not edit any file: {}. The guard cannot tell test files from code until it "
                    "is fixed. Stop and report.")
# followups-guard-tidy R7, E15 (A3): only Markdown files under the top-level docs/ (other than docs/specs/) are exempt.
DOCS_NOT_TEST_PATHS = ("docs/testing/test-strategy.md", "docs/testing/s.md", "docs/usage.md")
DOCS_TEST_PATHS = ("docs/tests/test_a.py", "docs/tests/test_x.py", "docs/a.test.js", "docs/src/test/A.java",
                   "docs/FooTest.java", "docs/specs/x.md", "tests/test_x.py", "sub/docs/testing/x.md", "testing/x.md")
# followups-guard-tidy R10: the end of the guard-error reason.
GUARD_ERROR_TAIL = "): {}'s call is denied because the guard could not check it. Stop and report."

# followups-guard-tidy R11, Design "Timing rows": (row, command, (pushes, commits, rule4_violation)).
LONG_COMMANDS = (
    ("L1", "git" + " --git-dir=v" * 20000 + " status", (False, False, False)),
    ("L2", "git" + " --git-dir=v" * 40 + " x", (False, False, False)),
    ("L3", "git" + " --git-dir=v" * 20000 + " commit", (False, True, False)),
    ("L4", "git com" + "\\\n" * 50000 + "mit", (False, True, False)),
    ("L5", "\\" * 100001 + "\n" + "git status", (False, False, False)),
    ("L6", "git status " + "$'" * 50000, (False, False, False)),
    ("L7", "git " + "\\'" * 50000 + " push", (True, False, False)),
)


def regex_error(pattern):
    """The text of the re.error that compiling `pattern` raises, as the guard puts it in its message."""
    try:
        re.compile(pattern)
    except re.error as e:
        return str(e)
    raise AssertionError(f"{pattern!r} compiles")


def write_test_paths(project, data):
    """Writes <project>/.sdlc/test-paths with the given bytes; returns its path."""
    os.makedirs(os.path.join(project, ".sdlc"), exist_ok=True)
    path = os.path.join(project, ".sdlc", "test-paths")
    with open(path, "wb") as f:
        f.write(data)
    return path


def bad_test_paths_fixtures():
    """followups-guard-tidy E13: (name, setup(project), str(BadTestPaths) or a prefix ending in "(", exact?)."""
    def regex(project):
        write_test_paths(project, b"# c\n^checks/\n(\n")

    def utf8(project):
        write_test_paths(project, b"^a/\n\xff\n")

    def directory(project):
        os.makedirs(os.path.join(project, ".sdlc", "test-paths"))

    def dangling(project):
        os.makedirs(os.path.join(project, ".sdlc"))
        os.symlink(os.path.join(project, "nowhere"), os.path.join(project, ".sdlc", "test-paths"))

    def fifo(project):
        os.makedirs(os.path.join(project, ".sdlc"))
        os.mkfifo(os.path.join(project, ".sdlc", "test-paths"))

    return (("invalid regex", regex, ".sdlc/test-paths line 3 is not a valid regular expression (", False),
            ("not UTF-8", utf8, ".sdlc/test-paths line 2 is not valid UTF-8", True),
            ("a directory", directory, ".sdlc/test-paths is not a regular file", True),
            ("a dangling symlink", dangling, ".sdlc/test-paths is not a regular file", True),
            ("a FIFO", fifo, ".sdlc/test-paths is not a regular file", True))


class GitRepo:
    def __init__(self, branch):
        self.dir = tempfile.TemporaryDirectory()
        git = ["git", "-C", self.dir.name]
        subprocess.run(git + ["init", "-q", "-b", branch], check=True, env=GIT_ENV)
        subprocess.run(git + ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "init"],
                       check=True, env=GIT_ENV)

    def __enter__(self):
        return self.dir.name

    def __exit__(self, *exc):
        self.dir.cleanup()


class GuardFunctions(unittest.TestCase):
    """followups-guard-tidy: the guard's functions, loaded in-process."""

    @classmethod
    def setUpClass(cls):
        cls.guard = load_guard()

    def test_normalise_examples(self):  # Covers: R1
        normalise = self.guard.normalise
        for command, expected in (("git com\\\nmit", "git commit"),         # an odd run: a line continuation
                                  ("echo a\\\\\ngit push", "echo a\ngit push"),  # an even run: nothing removed
                                  ("echo a\\\\\\\ngit push", "echo agit push"),  # three: the last one and \n go
                                  ("git com$'m'it", "git commit"),
                                  ('git com$"m"it', "git commit"),
                                  ("git status", "git status"),
                                  ("a\\", "a")):                              # no newline: the quote strip
            with self.subTest(command=command):
                self.assertEqual(normalise(command), expected)

    # Covers: R11, E12 (replaces GuardBash.test_guard_decides_quickly_on_long_commands, commit-ownership K10)
    def test_decision_functions_are_linear(self):
        g = self.guard
        for row, command, expected in LONG_COMMANDS:
            with self.subTest(row=row, characters=len(command)):
                start = time.perf_counter()
                got = (g.pushes(command), g.commits(command), g.rule4_violation(command))
                elapsed = time.perf_counter() - start
                self.assertEqual(tuple(bool(x) for x in got), expected, row)
                self.assertLess(elapsed, 1.0, f"{row}: the decision functions took {elapsed:.3f} s")

    def bad_paths_message(self, project):
        with self.assertRaises(self.guard.BadTestPaths) as caught:
            self.guard.test_patterns(project)
        return str(caught.exception)

    def test_test_patterns_raises_bad_test_paths(self):  # Covers: R8, E13, E36 (A1: a BOM case; A3: a CR case)
        self.assertTrue(issubclass(self.guard.BadTestPaths, Exception))
        cases = [
            ("CR-only line endings count lines (A3)", lambda p: write_test_paths(p, b"^a/\r\xff\r"),
             ".sdlc/test-paths line 2 is not valid UTF-8"),
            ("invalid regex on line 3", lambda p: write_test_paths(p, b"# c\n^checks/\n(\n"),
             f".sdlc/test-paths line 3 is not a valid regular expression ({regex_error('(')})"),
            ("not UTF-8 on line 2", lambda p: write_test_paths(p, b"^a/\n\xff\n"),
             ".sdlc/test-paths line 2 is not valid UTF-8"),
            ("a leading BOM keeps the line numbers (A1)", lambda p: write_test_paths(p, b"\xef\xbb\xbf^a/\n\xff\n"),
             ".sdlc/test-paths line 2 is not valid UTF-8"),
            ("the first bad line counts, blank and # lines included", lambda p: write_test_paths(p, b"\n# x\n\n[\n(\n"),
             f".sdlc/test-paths line 4 is not a valid regular expression ({regex_error('[')})"),
            ("a directory", lambda p: os.makedirs(os.path.join(p, ".sdlc", "test-paths")),
             ".sdlc/test-paths is not a regular file"),
            ("a dangling symlink", lambda p: (os.makedirs(os.path.join(p, ".sdlc")),
                                              os.symlink(os.path.join(p, "nowhere"),
                                                         os.path.join(p, ".sdlc", "test-paths"))),
             ".sdlc/test-paths is not a regular file"),
        ]
        for name, setup, message in cases:
            with self.subTest(name), tempfile.TemporaryDirectory() as project:
                setup(project)
                self.assertEqual(self.bad_paths_message(project), message)

    @unittest.skipIf(os.geteuid() == 0, "root can read a file with mode 000")
    def test_test_patterns_raises_on_an_unreadable_file(self):  # Covers: R8, E13
        with tempfile.TemporaryDirectory() as project:
            path = write_test_paths(project, b"^checks/\n")
            os.chmod(path, 0)
            try:
                self.assertEqual(self.bad_paths_message(project), ".sdlc/test-paths cannot be read (Permission denied)")
            finally:
                os.chmod(path, 0o644)

    def test_usable_test_paths_files(self):  # Covers: R7, R8, E13 (A1: one BOM subtest added)
        g = self.guard
        matches = lambda patterns, path: any(p.search(path) for p in patterns)
        for name, data in (("empty", b""), ("only # and blank lines", b"# nothing yet\n\n   \n# later\n")):
            with self.subTest(name), tempfile.TemporaryDirectory() as project:
                write_test_paths(project, data)
                patterns = g.test_patterns(project)  # the defaults
                self.assertTrue(matches(patterns, "tests/test_x.py"), name)
                self.assertFalse(matches(patterns, "src/app.py"), name)
        with self.subTest("custom patterns are used as written"), tempfile.TemporaryDirectory() as project:
            write_test_paths(project, b"# this project's checks\n\n(^|/)testing/\n")
            patterns = g.test_patterns(project)
            self.assertTrue(matches(patterns, "docs/testing/x.md"))
            self.assertFalse(matches(patterns, "tests/test_x.py"))
        with self.subTest("a symlink to a regular file is read"), tempfile.TemporaryDirectory() as project:
            target = os.path.join(project, "paths.txt")
            with open(target, "wb") as f:
                f.write(b"^checks/\n")
            os.makedirs(os.path.join(project, ".sdlc"))
            os.symlink(target, os.path.join(project, ".sdlc", "test-paths"))
            patterns = g.test_patterns(project)
            self.assertTrue(matches(patterns, "checks/a.js"))
            self.assertFalse(matches(patterns, "tests/test_x.py"))
        with self.subTest("a leading UTF-8 BOM is not part of the first pattern (A1)"), \
                tempfile.TemporaryDirectory() as project:
            write_test_paths(project, b"\xef\xbb\xbf^checks/\n")
            patterns = g.test_patterns(project)
            self.assertTrue(matches(patterns, "checks/a.js"))
            self.assertFalse(matches(patterns, "tests/test_x.py"))

    def test_default_test_paths_skip_docs_other_than_specs(self):  # Covers: R7, E15 (A3: changed)
        g = self.guard
        self.assertEqual(len(g.DEFAULT_TEST_PATHS), 5)
        with tempfile.TemporaryDirectory() as project:
            patterns = g.test_patterns(project)  # no .sdlc/test-paths
            # A3: only Markdown files under the top-level docs/ (other than docs/specs/) are exempt
            for path in DOCS_NOT_TEST_PATHS:
                self.assertFalse(any(p.search(path) for p in patterns), path)
            for path in DOCS_TEST_PATHS + ("a/b_test.go", "src/test/java/A.java", "sub/docs/specs/x.md"):
                self.assertTrue(any(p.search(path) for p in patterns), path)


class GuardBash(unittest.TestCase):
    def bash(self, command, agent="sdlc-implementer", cwd=None, env=None):
        payload = {"agent_type": agent, "tool_name": "Bash", "tool_input": {"command": command}, "cwd": cwd or ROOT}
        return decision(run(GUARD, payload, dict({"CLAUDE_PROJECT_DIR": cwd or ROOT}, **(env or {}))))

    def bash_reason(self, command, agent="sdlc-implementer", cwd=None, env=None):
        payload = {"agent_type": agent, "tool_name": "Bash", "tool_input": {"command": command}, "cwd": cwd or ROOT}
        return reason(run(GUARD, payload, dict({"CLAUDE_PROJECT_DIR": cwd or ROOT}, **(env or {}))))

    def test_push_is_denied_for_every_sdlc_agent(self):
        for agent in ("sdlc-implementer", "sdlc-reviewer", "sdlc-debugger", "sdlc-doc-writer"):
            self.assertEqual(self.bash("git push origin feature", agent), "deny", agent)

    def test_push_variants(self):
        for command in ("git push", "git -C /x push --force", "cd x && git push -u origin HEAD",
                        "gh pr create --fill", "gh pr merge 12"):
            self.assertEqual(self.bash(command), "deny", command)

    def test_other_git_commands_pass(self):  # commit-ownership A3 (R27, E39): `git stash push` is now denied by design
        for command in ("git status", "git log --oneline", "npm test", "gh pr view 3"):
            self.assertIsNone(self.bash(command), command)

    def test_main_session_and_other_agents_are_not_governed(self):
        self.assertIsNone(self.bash("git push", agent=""))
        self.assertIsNone(self.bash("git push", agent="Explore"))

    def test_commit_on_main_is_denied(self):  # Covers: R7, E14, E15 (commit-ownership)
        # Rule 2 comes before rule 5, and it still applies to sdlc-api-contract.
        for branch in ("main", "master"):
            with GitRepo(branch) as repo:
                for agent in ("sdlc-implementer", "sdlc-api-contract"):
                    self.assertEqual(self.bash("git commit -m x", agent, cwd=repo), "deny", f"{agent} on {branch}")
                    self.assertEqual(self.bash_reason("git commit -m x", agent, cwd=repo),
                                     f"{agent} may not commit on {branch}. Stop and report: work happens on a "
                                     "feature branch.", f"{agent} on {branch}")

    # Rule 5 (docs/specs/commit-ownership.md, R6-R8): only sdlc-api-contract may commit. Every test runs in a
    # throwaway repo on a feature branch, never the repo root, whose checkout may be on main in CI (rule 2).
    COMMITS = ("git commit -m x", "git commit --fixup=abc123", "git commit -a -m x", "git -C /x commit -m x",
               "git -c user.name=t commit -m x", "cd x && git commit -m y", 'bash -c "git commit -m x"',
               "git commit --amend --no-edit", "git commit-tree HEAD^{tree}")

    def test_commit_is_denied_for_every_governed_agent(self):  # Covers: R6, E16, E17 (commit-ownership)
        with GitRepo("feature/x") as repo:
            for agent in GOVERNED:
                for command in self.COMMITS:
                    self.assertEqual(self.bash(command, agent, cwd=repo), "deny", f"{agent}: {command!r}")
                    self.assertEqual(self.bash_reason(command, agent, cwd=repo), COMMIT_REASON.format(agent),
                                     f"{agent}: {command!r}")

    def test_api_contract_may_commit_on_a_feature_branch(self):  # Covers: R5, R8, E14 (commit-ownership)
        with GitRepo("feature/x") as repo:
            for command in self.COMMITS:
                self.assertIsNone(self.bash(command, "sdlc-api-contract", cwd=repo), command)

    def test_main_session_and_other_agents_may_commit(self):  # Covers: R8, E16 (commit-ownership)
        with GitRepo("feature/x") as repo:
            for agent in ("", "Explore"):
                self.assertIsNone(self.bash("git commit -m x", agent, cwd=repo), repr(agent))

    def test_commit_reason_comes_before_rule_4(self):  # Covers: R7, E13, E14 (commit-ownership)
        commands = ('git commit -m "Add pull-to-refresh"', 'git commit -m "Guard: deny git rebase for sdlc agents"')
        with GitRepo("feature/x") as repo:
            for command in commands:
                for agent in GOVERNED:
                    self.assertEqual(self.bash_reason(command, agent, cwd=repo), COMMIT_REASON.format(agent),
                                     f"{agent}: {command!r}")
                # sdlc-api-contract is not governed by rule 5, so rule 4 still denies it (unchanged).
                self.assertEqual(self.bash(command, "sdlc-api-contract", cwd=repo), "deny", command)
                self.assertTrue(self.bash_reason(command, "sdlc-api-contract", cwd=repo).startswith(
                    "sdlc-api-contract may not rebase, pull, or run git-fold-fixups"), command)

    def test_staging_reading_and_mentions_pass_rule_5(self):  # Covers: R6, E17 (commit-ownership)
        commands = ("git add -- x.py", "git reset HEAD x.py", "git status", "git show HEAD",
                    "git worktree add --detach ../w main", 'grep -n "git commit" PIPELINE.md', "echo git commit",
                    'git log --oneline --grep "git commit"', 'cat README.md | grep "git commit"')
        with GitRepo("feature/x") as repo:
            for agent in GOVERNED:
                for command in commands:
                    self.assertIsNone(self.bash(command, agent, cwd=repo), f"{agent}: {command!r}")

    def test_commit_chained_with_read_only_commands_is_denied(self):  # Covers: R6, E17 (commit-ownership)
        commands = ("grep x README.md && git commit -m y", "git commit -m x | cat", 'echo "$(git commit -m x)"',
                    "cat f; git commit -m x")
        with GitRepo("feature/x") as repo:
            for agent in GOVERNED:
                for command in commands:
                    self.assertEqual(self.bash(command, agent, cwd=repo), "deny", f"{agent}: {command!r}")
                    self.assertEqual(self.bash_reason(command, agent, cwd=repo), COMMIT_REASON.format(agent),
                                     f"{agent}: {command!r}")

    # commit-ownership Amendment 2 (R27): rules 1, 2 and 5 see git's own options before the command, quoted values
    # (spaces included) and long options too.
    QUOTED_COMMITS = (
        'git -C "/home/u/Marko Milic/CV" commit -m x', "git -C '/a b' commit -m x", r"git -C /a\ b commit -m x",
        'git -c user.name="A B" commit -m x', "git -c 'user.name=A B' commit -m x", 'git -c a=b -C "/x y" commit',
        'git --git-dir="/a b/.git" --work-tree "/a b" commit -m x', "git --git-dir /x/.git commit",
        "git --namespace=n commit", "git --no-pager commit -m x", "git -p commit", 'cd x && git -C "/a b" commit -m y')

    def test_commit_with_quoted_or_long_git_options_is_denied(self):  # Covers: R27, R6, E26 (commit-ownership A2)
        with GitRepo("feature/x") as repo:
            for agent in GOVERNED:
                for command in self.QUOTED_COMMITS:
                    self.assertEqual(self.bash(command, agent, cwd=repo), "deny", f"{agent}: {command!r}")
                    self.assertEqual(self.bash_reason(command, agent, cwd=repo), COMMIT_REASON.format(agent),
                                     f"{agent}: {command!r}")
            for command in self.QUOTED_COMMITS:
                self.assertIsNone(self.bash(command, "sdlc-api-contract", cwd=repo), f"sdlc-api-contract: {command!r}")

    # Covers: R27, R7, E27, E40 (commit-ownership A2, A3)
    def test_commit_on_main_with_quoted_git_options_is_denied(self):
        commands = ('git -C "/a b" commit -m x', 'git -c user.name="A B" commit -m x', "git --no-pager commit -m x",
                    "git -c a=b \\\ncommit -m x", "git -C $(pwd) commit -m x")  # A3: a line continuation, $(...)
        with GitRepo("main") as repo:
            for agent in ("sdlc-implementer", "sdlc-api-contract"):
                for command in commands:
                    self.assertEqual(self.bash(command, agent, cwd=repo), "deny", f"{agent}: {command!r}")
                    self.assertEqual(self.bash_reason(command, agent, cwd=repo),
                                     f"{agent} may not commit on main. Stop and report: work happens on a feature "
                                     "branch.", f"{agent}: {command!r}")
                # A3: rule 2 has the read-only exception too.
                for command in ("git log --grep commit", 'grep -n "git commit" README.md'):
                    self.assertIsNone(self.bash(command, agent, cwd=repo), f"{agent}: {command!r}")

    def test_push_with_quoted_or_long_git_options_is_denied(self):  # Covers: R27, E28 (commit-ownership A2)
        commands = ('git -C "/a b" push', 'git -c x="a b" push origin', "git --no-pager push",
                    'git --git-dir "/a b/.git" push')
        with GitRepo("feature/x") as repo:
            for agent in self.SDLC_AGENTS:
                for command in commands:
                    self.assertEqual(self.bash(command, agent, cwd=repo), "deny", f"{agent}: {command!r}")
                    self.assertTrue(self.bash_reason(command, agent, cwd=repo).startswith(f"{agent} may not push"),
                                    f"{agent}: {command!r}")

    def test_git_options_before_other_commands_pass(self):  # Covers: R27, E29 (commit-ownership A2, A3)
        # A3: the forms with the word commit or push moved to test_word_rules_over_block_by_design.
        commands = ('git -C "/a b" status', 'git -C "/a b" log --oneline', "git --no-pager log")
        with GitRepo("feature/x") as repo:
            for agent in GOVERNED:
                for command in commands:
                    self.assertIsNone(self.bash(command, agent, cwd=repo), f"{agent}: {command!r}")

    def test_foreign_git_dir_does_not_change_the_decision(self):  # Covers: R30, E30 (commit-ownership A2)
        with GitRepo("main") as main_repo, GitRepo("feature/x") as feature_repo:
            # A GIT_DIR in the developer's shell, pointing at a repository on main, must not reach the guard.
            with mock.patch.dict(os.environ, {"GIT_DIR": os.path.join(main_repo, ".git")}):
                self.assertIsNone(self.bash("git commit -m x", "sdlc-api-contract", cwd=feature_repo))
                self.assertEqual(self.bash_reason("git commit -m x", "sdlc-implementer", cwd=feature_repo),
                                 COMMIT_REASON.format("sdlc-implementer"))

    # commit-ownership Amendment 3 (R27, R31, R32): rules 1, 2 and 5 are strict word rules, like rule 4.
    def test_former_regex_bypasses_are_denied(self):  # Covers: R27, E26, E28 (commit-ownership A3)
        commits = ("git -c a=b \\\ncommit -m x", "git -C $(git rev-parse --show-toplevel) commit -m x",
                   "git --attr-source HEAD commit -m x", "git 2>/dev/null commit -m x", "git-commit -m x",
                   "/usr/lib/git-core/git-commit -m x", "git co''mmit -m x", r"git co\mmit -m x")
        pushes = ("git -c a=b \\\npush", "git -C $(pwd) push", "git --attr-source HEAD push", "git pu''sh",
                  "gh -R o/r pr create", "gh pr  merge 12")
        with GitRepo("feature/x") as repo:
            for command in commits:
                with self.subTest(command=command):
                    for agent in GOVERNED:
                        self.assertEqual(self.bash_reason(command, agent, cwd=repo), COMMIT_REASON.format(agent),
                                         f"{agent}: {command!r}")
                    self.assertIsNone(self.bash(command, "sdlc-api-contract", cwd=repo),
                                      f"sdlc-api-contract: {command!r}")
            for command in pushes:
                with self.subTest(command=command):
                    for agent in self.SDLC_AGENTS:
                        self.assertEqual(self.bash_reason(command, agent, cwd=repo), PUSH_REASON.format(agent),
                                         f"{agent}: {command!r}")

    def test_word_rules_over_block_by_design(self):  # Covers: R27, R7, E29, E39 (commit-ownership A3)
        commits = ("git commit-graph write", "git -c commit.gpgsign=false log",
                   'git -C "/a b" log --format=commit', 'git -c user.name="A B" log --grep commit')
        pushes = ("git stash push -m wip", 'git commit -m "Add push notifications"')  # rule 1 comes first
        with GitRepo("feature/x") as repo:
            for command in commits:
                with self.subTest(command=command):
                    for agent in GOVERNED:
                        self.assertEqual(self.bash_reason(command, agent, cwd=repo), COMMIT_REASON.format(agent),
                                         f"{agent}: {command!r}")
            for command in pushes:
                with self.subTest(command=command):
                    for agent in self.SDLC_AGENTS:
                        self.assertEqual(self.bash_reason(command, agent, cwd=repo), PUSH_REASON.format(agent),
                                         f"{agent}: {command!r}")

    def test_words_inside_other_words_and_read_only_mentions_pass(self):  # Covers: R27, E40 (commit-ownership A3)
        commands = ("pushd /tmp", "python3 -m unittest tests.test_commit_ownership",
                    "python3 -c \"print('committed')\"", "echo git push", 'grep -n "git push" README.md',
                    "git log --oneline --grep push", "gh pr view 3")
        with GitRepo("feature/x") as repo:
            for command in commands:
                with self.subTest(command=command):
                    for agent in self.SDLC_AGENTS:
                        self.assertIsNone(self.bash(command, agent, cwd=repo), f"{agent}: {command!r}")

    # followups-guard-tidy: the timing test moved in-process (GuardFunctions.test_decision_functions_are_linear, K10).
    def test_long_commands_get_the_right_decision(self):  # Covers: R11, E12
        expected = {"L1": None, "L3": COMMIT_REASON.format("sdlc-implementer"),
                    "L4": COMMIT_REASON.format("sdlc-implementer"), "L7": PUSH_REASON.format("sdlc-implementer")}
        with GitRepo("feature/x") as repo:
            for row, command, _ in LONG_COMMANDS:
                if row not in expected:
                    continue
                with self.subTest(row=row, characters=len(command)):
                    payload = {"agent_type": "sdlc-implementer", "tool_name": "Bash",
                               "tool_input": {"command": command}, "cwd": repo}
                    try:
                        out = run(GUARD, payload, {"CLAUDE_PROJECT_DIR": repo})  # the default 20 s timeout
                    except subprocess.TimeoutExpired:
                        self.fail(f"the guard took more than 20 s on {row}")
                    self.assertEqual(out.returncode, 0, out.stderr)
                    self.assertEqual(reason(out), expected[row], row)

    # followups-guard-tidy: rules 1, 2, 4 and 5 read normalise(command) (R1, R2). `rule` names the expected reason.
    def assertDecisions(self, rule, commands, cwd, agents=None, branch=None, env=None):
        if agents is None:
            agents = GOVERNED if rule == "rule 5" else self.SDLC_AGENTS
        for command in commands:
            with self.subTest(rule=rule, command=command, env=env):
                for agent in agents:
                    got = self.bash_reason(command, agent, cwd=cwd, env=env)
                    label = f"{agent}: {command!r}"
                    if rule is None:
                        self.assertIsNone(got, label)
                    elif rule == "rule 1":
                        self.assertEqual(got, PUSH_REASON.format(agent), label)
                    elif rule == "rule 2":
                        self.assertEqual(got, MAIN_REASON.format(agent, branch), label)
                    elif rule == "rule 5":
                        self.assertEqual(got, COMMIT_REASON.format(agent), label)
                    elif rule == "rule 4":
                        self.assertIsNotNone(got, label)
                        self.assertTrue(got.startswith(RULE4_PREFIX.format(agent)), f"{label}: {got!r}")
                    else:
                        raise AssertionError(f"unknown rule {rule!r}")

    def test_line_continuations_inside_a_word_are_denied(self):  # Covers: R1, R2, E1, E2 (A1, A2: changed)
        with GitRepo("feature/x") as repo:
            self.assertDecisions("rule 5", ("git com\\\nmit -m x",
                                            "x\\\ncommit"),  # E1 (A2): the second text has the bare word
                                 repo)
            self.assertDecisions(None, ("x\\\ncommit",), repo, agents=("sdlc-api-contract",))  # it may commit
            self.assertDecisions("rule 1", ("git pu\\\nsh", "g\\\nit push",
                                            "echo a\\\\\ngit push",  # E1: an even run is no continuation
                                            # E1 (A1): the second text keeps the newline: an accepted over-block
                                            "echo a\\\ngit push", "echo a\\\\\\\ngit push"),
                                 repo)
            self.assertDecisions("rule 4", ("git reb\\\nase main", "sdlc-ti\\\ndy x", "git pu\\\nll"), repo)

    def test_a_backslash_ending_a_comment_hides_nothing(self):  # Covers: R2, E29 (A1)
        with GitRepo("feature/x") as repo:
            self.assertDecisions("rule 1", ("echo hi # x\\\ngit push",
                                            "# x\\\ngit pu\\\nsh"),  # push from one text, git from the other
                                 repo)
            self.assertDecisions("rule 5", ("echo hi # x\\\ngit commit -m y",), repo)
            self.assertDecisions(None, ("echo hi # x\\\ngit commit -m y",), repo, agents=("sdlc-api-contract",))
            self.assertDecisions("rule 4", ("echo hi # x\\\ngit pull",), repo)

    def test_run_time_forms_with_the_word_are_denied(self):  # Covers: R3, E30 (A1; A2: renamed)
        with GitRepo("feature/x") as repo:
            self.assertDecisions("rule 1", (
                "g[i]t push", "gi{t,} push", r"printf '\x67it push' | sh", "echo push | xargs hub",
                "echo push | xargs sh -c 'hub \"$0\"'", "python3 -c \"import os; os.system('gi'+'t push')\"",
                "node -e \"require('child_process').execSync('gi'+'t push')\"", "eval hub push"), repo)
            rule5 = ("g?t commit -m x", "python3 -c \"import os; os.system('gi'+'t commit -m x')\"")
            self.assertDecisions("rule 5", rule5, repo)
            self.assertDecisions(None, rule5, repo, agents=("sdlc-api-contract",))  # it may commit

    def test_second_review_holes_are_denied(self):  # Covers: R2, R3, E33 (A2)
        pushes = ("# x\\\ng\\\nit push", "Git push", "/tmp/g push origin HEAD:main",
                  "python3 -c'import os; os.system(\"gi\"+\"t push\")'",
                  "perl -E 'system(\"gi\".\"t\", \"push\")'",
                  "node -p \"require('child_process').execSync('gi'+'t push')\"")
        commits = ("# x\\\ng\\\nit commit -m x", "GIT commit -am x",
                   "python3 -Ic \"import os; os.system('gi'+'t commit -am x')\"",
                   "perl -we 'system(\"gi\".\"t\", \"commit\", \"-am\", \"x\")'",
                   "printf 'import os; os.system(\"gi\"+\"t commit -am x\")' | python3")
        with GitRepo("feature/x") as repo:
            self.assertDecisions("rule 1", pushes, repo)
            self.assertDecisions("rule 5", commits, repo)
            self.assertDecisions(None, commits, repo, agents=("sdlc-api-contract",))  # it may commit
        with GitRepo("main") as repo:
            self.assertDecisions("rule 2", commits, repo, agents=("sdlc-implementer", "sdlc-api-contract"),
                                 branch="main")

    def test_dollar_quotes_inside_a_word_are_denied(self):  # Covers: R1, R2, E2
        with GitRepo("feature/x") as repo:
            self.assertDecisions("rule 5", ("git com$'m'it -m x", 'git com$"m"it -m x', "git co''mmit -m x"), repo)
            self.assertDecisions("rule 1", ("git pu$'s'h", "$'git' push"), repo)
            self.assertDecisions("rule 4", ("git reba$'s'e", "sdlc-tid$'y' x"), repo)

    # Covers: R3, E7, E31 (A2: replaces test_push_and_commit_need_a_git_or_gh_word and
    # test_run_time_signs_over_block_by_design; K6 stays a known issue)
    def test_push_and_commit_are_bare_words(self):
        with GitRepo("feature/x") as repo:
            self.assertDecisions("rule 1", (
                "npm run push", "make push", "docker push img", "set -e; make push", "make -e push",
                "npm run push -- --ci", "make -C build push", "pytest -k push"), repo)
            commits = ("hg commit -m x", "svn commit")
            self.assertDecisions("rule 5", commits, repo)
            self.assertDecisions(None, commits, repo, agents=("sdlc-api-contract",))  # it may commit
            self.assertDecisions(None, ("pytest tests/test_commit.py",  # the underscore joins the word
                                        "python3 -m unittest tests.test_commit_ownership",
                                        "ls tests/push/*"),  # a read-only use
                                 repo, agents=ALL_SDLC)
            # After . / or - the word is part of a path, a method or a longer name (guard/commit-word branch)
            self.assertDecisions(None, (
                "go test ./internal/push/...", "pytest tests/push/", "pytest tests/push/*.py",
                "bash scripts/test.sh tests/push", "pytest -c setup.cfg tests/push", "./scripts/push.sh",
                "python3 -m pytest tests/push", "pre-commit run", "pytest tests/commit/*"), repo, agents=ALL_SDLC)
        with GitRepo("main") as repo:
            self.assertDecisions("rule 2", ("hg commit -m x",), repo,
                                 agents=("sdlc-implementer", "sdlc-api-contract"), branch="main")
            self.assertDecisions(None, ("pytest tests/test_commit.py", "pytest tests/commit/", "pre-commit run"), repo,
                                 agents=("sdlc-implementer", "sdlc-api-contract"))

    def test_push_and_commit_words_anywhere_are_denied(self):  # Covers: R3, E3, E4, E5, E6 (A2: renamed, changed)
        with GitRepo("feature/x") as repo:
            self.assertDecisions("rule 1", (
                "/usr/lib/git-core/git-push", "cd /home/u/git/app && pytest tests/ push",
                "pytest --rootdir=.git tests push",  # E3
                "echo push | xargs git",  # E4: the git word may come after
                "$G push", "G=git; $G push", "`echo git` push", "go test ./internal/ push $X",
                "pytest push `x`",  # E5: a $ or backtick fails closed
                "pytest push && git status", "push.sh; gh pr view 1", "git stash push -m wip",
                "gh repo sync --source x push",  # E6: over-blocking that remains
                "curl https://github.com/o/r/ push"), repo)  # E3 (A2): the word alone counts
            rule5 = ("/usr/lib/git-core/git-commit -m x", "git-commit -m x",  # E3
                     "commit | xargs git",  # E4
                     "pytest commit -k $K",  # E5
                     "git commit-graph write")  # E6
            self.assertDecisions("rule 5", rule5, repo)
            self.assertDecisions(None, rule5, repo, agents=("sdlc-api-contract",))  # it may commit

    def test_refusals_from_the_attested_capture_run_pass(self):  # guard/commit-word branch: retro item 1
        # Three read-only commands refused on 11 December 2026 because a path or an anchor held the word commit.
        commands = (
            "diff <(sed -n '/^## H/,$p' docs/specs/m2.md) <(awk '/Commit subjects/{p=1} p' CLAUDE.md) && echo same; "
            "git diff 7a4d756..HEAD --stat -- .githooks; grep -E 'fixup' .githooks/commit-msg",
            "sed -n 325,345p tools/verify-m2.sh; echo ----; cat .githooks/commit-msg; git log -1 --format='%h %s' cec3d1f",
            "f=docs/specs/m2.md; for a in amendment-3 appendix-h-claudemd-commit-subject-rule; do grep -c \"](#$a)\" $f; "
            "done",
            "grep -n 'history.push\\|waits.push' src/app.js", "node -e \"const a=[]; a.push(1)\"",
            "cat ./internal/push/x.go ./commit/y.go")
        with GitRepo("feature/x") as repo:
            self.assertDecisions(None, commands, repo, agents=ALL_SDLC)
        with GitRepo("main") as repo:
            self.assertDecisions(None, commands, repo, agents=("sdlc-implementer",))

    def test_commits_and_pushes_next_to_paths_are_still_denied(self):  # guard/commit-word branch
        with GitRepo("feature/x") as repo:
            rule5 = ("cat .githooks/commit-msg; git commit -m x", "git -C ./commit commit -m x",
                     "/usr/bin/git commit -m x", "git commit-tree HEAD^{tree}", "x.y && git commit",
                     "python3 - <<'X'\nimport subprocess; subprocess.run(['git', 'commit'])\nX")
            self.assertDecisions("rule 5", rule5, repo)
            self.assertDecisions("rule 1", ("a.push(1); git push", "git -C ./push push", "/usr/bin/git push",
                                            "git-push origin", "git stash push"), repo)

    def test_show_runs_with_push_or_commit_in_the_slug_pass(self):  # Covers: R4, E8 (A3: changed)
        with GitRepo("feature/x") as repo:
            self.assertDecisions(None, (
                "~/.claude/bin/git-fold-fixups commit-ownership --show", "~/.claude/bin/git-fold-fixups push-fix --show",
                "~/.claude/bin/git-fold-fixups push-fix --show --allow-mixed --base origin/main",
                "git-fold-fixups git-commit --show --base main"), repo, agents=ALL_SDLC)
            self.assertDecisions("rule 1", ("~/.claude/bin/git-fold-fixups git-push",  # not --show: rule 1 comes first
                                            "~/.claude/bin/git-fold-fixups git-push --show $(x)",
                                            # A3: not the installed script, so not a --show run
                                            "/home/u/git/x/bin/git-fold-fixups push-fix --show",
                                            "/home/u/git/x/bin/git-fold-fixups push-fix --show --allow-mixed --base origin/main"),
                                 repo)
            self.assertDecisions("rule 5", ("git-fold-fixups git-commit --show; git commit -m x",), repo)
        with GitRepo("main") as repo:  # rule 2 has the --show exception too
            self.assertDecisions(None, ("~/.claude/bin/git-fold-fixups commit-ownership --show",
                                        "git-fold-fixups git-commit --show --base main"), repo,
                                 agents=("sdlc-implementer", "sdlc-api-contract"))

    def test_show_run_accepts_only_the_installed_script(self):  # Covers: R4, E35 (A3)
        home = {"HOME": "/home/u"}
        with GitRepo("feature/x") as repo:
            self.assertDecisions("rule 5", ("git-fold-fixups x --show --base commit",), repo)
            self.assertDecisions("rule 1", ("git-fold-fixups x --show --base push",), repo)
            # a folder named commit or push is part of the path: rule 4 still denies the run
            self.assertDecisions("rule 4", ("./commit/git-fold-fixups x --show", "/tmp/push/git-fold-fixups x --show"),
                                 repo, agents=ALL_SDLC)
            self.assertDecisions("rule 4", ("./x/git-fold-fixups x --show", "bin/git-fold-fixups x --show"), repo)
            self.assertDecisions(None, ("git-fold-fixups x --show", "~/.claude/bin/git-fold-fixups x --show"), repo,
                                 agents=ALL_SDLC)
            self.assertDecisions(None, ("/home/u/.claude/bin/git-fold-fixups x --show",), repo, agents=ALL_SDLC, env=home)
            config = "/home/u/.config/claude/bin/git-fold-fixups x --show"
            self.assertDecisions(None, (config,), repo, agents=ALL_SDLC,
                                 env=dict(home, CLAUDE_CONFIG_DIR="/home/u/.config/claude"))
            self.assertDecisions("rule 4", (config,), repo, env=home)  # without CLAUDE_CONFIG_DIR
            self.assertDecisions(None, ("/home/u/cfg/bin/git-fold-fixups x --show",), repo, agents=ALL_SDLC,
                                 env=dict(home, CLAUDE_CONFIG_DIR="~/cfg"))
        with GitRepo("main") as repo:
            self.assertDecisions("rule 2", ("git-fold-fixups x --show --base commit",), repo,
                                 agents=("sdlc-implementer", "sdlc-api-contract"), branch="main")

    def test_documented_comment_gaps_give_no_decision(self):  # Covers: R2, E34 (A3)
        # A known gap (spec "Still not caught"): move these rows to the denied lists when it is closed.
        with GitRepo("feature/x") as repo:
            self.assertDecisions(None, ("echo hi #x\\\ngh pr cre\\\nate --fill",
                                        "echo hi #x\\\ngh api repos/o/r/pu\\\nlls -f t=x",
                                        "echo hi #x\\\ngit pu\\\nll",
                                        "a=(\n# c\\\npu\\\nsh\n)\ngit \"${a[@]}\""), repo, agents=ALL_SDLC)

    def test_gh_pr_new_and_api_pulls_are_denied(self):  # Covers: R5, E11, E6
        with GitRepo("feature/x") as repo:
            self.assertDecisions("rule 1", (
                "gh pr new --fill", "gh -R o/r pr new", "gh api repos/o/r/pulls", "gh api --method GET repos/o/r/pulls",
                "gh api -X POST repos/o/r/pulls", "gh api repos/o/r/pulls -f title=x",
                "gh api repos/o/r/pulls/12/merge -X PUT",
                "gh pr list --search new"), repo)  # E6: an accepted over-block (word order, gate 2)
            self.assertDecisions(None, ("gh api repos/o/r/issues", "gh pr list", "gh pr view 3",
                                        "echo gh api repos/o/r/pulls", "grep -n 'gh pr new' README.md"), repo)

    def test_normalised_commits_keep_rule_order_and_reasons(self):  # Covers: R6, R2, E9, E10
        for branch in ("main", "master"):  # E9: rule 2, for every sdlc agent, sdlc-api-contract included
            with GitRepo(branch) as repo:
                self.assertDecisions("rule 2", ("git com\\\nmit -m x", "git com$'m'it -m x"), repo,
                                     agents=("sdlc-implementer", "sdlc-api-contract", "sdlc-reviewer"), branch=branch)
                self.assertDecisions("rule 1", ("git pu\\\nsh && git commit -m x",), repo)  # rule 1 before rule 2
        with GitRepo("feature/x") as repo:
            # E10: sdlc-api-contract may commit; rules 1 and 4 still apply to it
            self.assertDecisions(None, ("git com\\\nmit -m x", "git com$'m'it -m x"), repo,
                                 agents=("sdlc-api-contract",))
            self.assertDecisions("rule 1", ("git pu\\\nsh",), repo, agents=("sdlc-api-contract",))
            self.assertDecisions("rule 4", ('git commit -m "Add pull-to-refresh"',), repo,
                                 agents=("sdlc-api-contract",))  # K7, unchanged
            # rule 5 before rule 4, with a normalised commit word
            self.assertDecisions("rule 5", ("git com\\\nmit -m 'rebase later'",), repo)
            self.assertDecisions("rule 4", ("git com\\\nmit -m 'rebase later'",), repo, agents=("sdlc-api-contract",))

    # Rule 4 (docs/specs/tidy-history.md, R21 as of Amendment 2): a strict word rule. A command that mentions rebase,
    # git-fold-fixups or git ... pull is denied unless it is a plain read-only use or a plain `git-fold-fixups <slug> --show` run.
    # commit-ownership (R7, E14): sdlc-api-contract too, the one agent that may commit, so rule 4 is checked for it.
    SDLC_AGENTS = ("sdlc-implementer", "sdlc-reviewer", "sdlc-debugger", "sdlc-doc-writer", "sdlc-test-writer",
                   "sdlc-api-contract")

    def assertDenied(self, commands, cwd=None):
        for command in commands:
            for agent in self.SDLC_AGENTS:
                self.assertEqual(self.bash(command, agent, cwd=cwd), "deny", f"{agent}: {command!r}")

    def assertNoDecision(self, commands, cwd=None):
        for command in commands:
            for agent in self.SDLC_AGENTS:
                self.assertIsNone(self.bash(command, agent, cwd=cwd), f"{agent}: {command!r}")

    def test_rebase_and_sdlc_tidy_are_denied(self):  # Covers: R21, E27
        self.assertDenied((
            "git rebase -i --autosquash main", "git -C /x rebase main", "git -c a=b rebase --continue",
            "cd x && git rebase main", "git-fold-fixups x", "~/.claude/bin/git-fold-fixups x", "python3 bin/git-fold-fixups x",
            "python3 -I bin/git-fold-fixups x --no-tests", "cd r && ~/.claude/bin/git-fold-fixups x", "true || git-fold-fixups x",
            "FOO=1 git-fold-fixups x", "env FOO=1 git-fold-fixups x", "timeout 600 git-fold-fixups x", "nohup git-fold-fixups x",
            "time git-fold-fixups x", "exec git-fold-fixups x", "xargs git-fold-fixups x", "echo x | xargs git-fold-fixups",
            "command git-fold-fixups x", 'bash -c "git-fold-fixups x"', "sh -lc 'cd r && git-fold-fixups x'",
            "bash -o pipefail -c 'git-fold-fixups x'", "env python3 ~/.claude/bin/git-fold-fixups x",
            "/usr/bin/python3 bin/git-fold-fixups x", 'eval "git-fold-fixups x"', '"$HOME/.claude/bin/git-fold-fixups" x',
            "timeout 60 git rebase main", 'bash -c "git rebase main"'))

    def test_only_a_real_show_run_of_sdlc_tidy_passes(self):  # Covers: R21, E28
        self.assertDenied((
            "git-fold-fixups x --sh", 'git-fold-fixups x --test-cmd "echo --show"', "git-fold-fixups x --test-cmd=--show",
            "git-fold-fixups x --show; git-fold-fixups x", "git-fold-fixups x --show && ~/.claude/bin/git-fold-fixups x --no-tests",
            "git-fold-fixups x\ngit-fold-fixups x --show", "echo $(git-fold-fixups x)", "echo `git-fold-fixups x`", 'echo "$(git-fold-fixups x)"',
            "git-fold-fixups x --show $(git-fold-fixups x)", "git-fold-fixups x --show 'unterminated", "echo 'git rebase",
            "git-fold-fixups -- --show", "git-fold-fixups x -- --show",
            # A2: show forms allowed under A1, now denied
            '"$HOME/.claude/bin/git-fold-fixups" x --show', "python3 -I bin/git-fold-fixups x --show --base main",
            "cd r && ~/.claude/bin/git-fold-fixups x --show --allow-mixed", "~/.claude/bin/git-fold-fixups x --show | head -40",
            'git-fold-fixups x --show --test-cmd "npm test"', 'git-fold-fixups x --show --test-cmd "a|b"',
            "timeout 600 git-fold-fixups x --show", 'bash -c "git-fold-fixups x --show"',
            "env python3 ~/.claude/bin/git-fold-fixups x --show"))

    def test_sdlc_tidy_show_passes(self):  # Covers: R21; followups-guard-tidy R4, E35 (A3: changed)
        self.assertNoDecision((
            "git-fold-fixups x --show", "git-fold-fixups --show x", "~/.claude/bin/git-fold-fixups x --show",
            "~/.claude/bin/git-fold-fixups x --show --base main"))
        # A3: the installed script under $HOME, as the guard's HOME gives it
        for agent in self.SDLC_AGENTS:
            self.assertIsNone(self.bash("/home/u/.claude/bin/git-fold-fixups tidy-history --show", agent,
                                        env={"HOME": "/home/u"}), agent)
        # A3: any other path ending in git-fold-fixups is not a --show run
        self.assertDecisions("rule 4", ("bin/git-fold-fixups x --show --allow-mixed --base origin/main",), None)

    def test_old_name_and_git_subcommand_form_are_rule_4(self):  # rename sdlc-tidy -> git-fold-fixups
        # the old name is still a trigger word, even as a --show run, so an old link cannot pass;
        # `git fold-fixups` (git finds git-fold-fixups on the PATH) is caught by the word fold-fixups,
        # and is never a --show run: only the installed script's exact path is
        self.assertDecisions("rule 4", (
            "sdlc-tidy x", "sdlc-tidy x --show", "~/.claude/bin/sdlc-tidy x --show",
            "git fold-fixups x", "git fold-fixups x --show", "git-fold-fixups x", "fold-fixups x --show",
            "~/.claude/bin/git-fold-fixups x --no-tests"), None)
        self.assertNoDecision(("cat bin/git-fold-fixups", "git log --oneline -- bin/git-fold-fixups",
                               "grep -n fold-fixups README.md", "ls ~/.claude/bin/sdlc-tidy"))

    # Covers: R21; commit-ownership R7, R23 (a plain commit is now a rule-5 case), R27 (A3: `git stash push` is denied)
    def test_read_only_uses_pass(self):
        with GitRepo("feature/x") as repo:  # a feature branch, so rule 2 (commit on main) stays out of the way
            self.assertNoDecision((
                # read-only uses of a mentioned word
                "cat bin/git-fold-fixups", "cat bin/git-fold-fixups | head", "ls ~/.claude/bin/git-fold-fixups",
                "grep -rn git-fold-fixups README.md", "grep -rn rebase README.md", "grep -n rebase PIPELINE.md",
                "git log -p bin/git-fold-fixups", "git diff main -- bin/git-fold-fixups", "git log --grep rebase",
                "git show HEAD:bin/git-fold-fixups | head -50", "git blame bin/git-fold-fixups",  # A3: git grep moved to denied
                "cd /x && git log --oneline --grep git-fold-fixups", "echo git rebase", "echo 'git-fold-fixups x'",
                r"printf '%s\n' 'git rebase main'", "wc -l bin/git-fold-fixups; head -5 bin/git-fold-fixups",
                "test -x bin/git-fold-fixups && echo ok", "git log --oneline --grep pull",
                # no trigger at all
                "python3 -m unittest discover -s tests", "git status",
                "echo 'unterminated", "npm test", "gh pr view 3"), cwd=repo)

    # Covers: R21, E27 (over-blocking is intended); commit-ownership R7, E14: for sdlc-api-contract, rule 4 is what
    # denies the three commits below (rule 5 does for the others).
    def test_mentions_outside_read_only_uses_are_denied(self):
        with GitRepo("feature/x") as repo:  # a feature branch, so rule 2 (commit on main) stays out of the way
            self.assertDenied((
                'git commit -m "Guard: deny git rebase for sdlc agents"',
                'git commit -m "git-fold-fixups: refuse a slug that starts with -"',
                "git commit -F - <<'EOF'\ngit-fold-fixups: fold fixups into their stage commits\ngit-fold-fixups x\n"
                "git rebase main\nEOF",
                "cat <<-EOF > notes.txt\n\tgit-fold-fixups x\n\tEOF\ngit status",
                "VAR=/path/bin/git-fold-fixups", 'p="bin/git-fold-fixups"', "# git-fold-fixups x", 'git stash push -m "wip: rebase later"',
                "git config rebase.autoSquash true"), cwd=repo)

    def test_former_parser_bypasses_are_denied(self):  # Covers: R21, E27
        self.assertDenied((
            "diff <(git rebase main) x", "git 2>/dev/null rebase main", "git &>/dev/null rebase main",
            "bash <<EOF\ngit rebase main\nEOF", "G=git; $G rebase main", "/usr/lib/git-core/git-rebase main",
            "rg --pre 'git rebase main' x .", "g?t rebase main", "/usr/bin/gi[t] rebase main", "{git,} rebase main",
            "$'git' rebase main", "git re''base main", r"git re\base main", "git -c alias.r=rebase r",
            "git -c alias.r='!git rebase main' r", "echo rebase | xargs git"))

    def test_every_git_pull_is_denied(self):  # Covers: R21, E29
        self.assertDenied((
            "git pull --rebase", "git pull -r", "git pull --rebase=interactive", "git pull --rebase=merges origin main",
            "git -c pull.rebase=true pull", "git -c pull.rebase pull", "git -c branch.feature/x.rebase=true pull",
            "git pull --no-rebase --rebase",
            # A2: every pull, whatever its flags or config
            "git pull", "git pull --ff-only", "git pull --no-rebase", "git pull --rebase=false",
            "git -c pull.rebase=false pull", "git 2>/dev/null pull", "/usr/lib/git-core/git-pull",
            "cd x && git pull origin main", "git -C /x pull"))

    def test_more_read_only_commands_pass(self):  # guard/commit-word branch
        with GitRepo("feature/x") as repo:
            self.assertNoDecision((
                "sed -n 10,20p bin/git-fold-fixups", "sed -n 5p README.md | grep rebase",
                "grep -n rebase README.md | sort | uniq -c", "grep -n rebase README.md | sort -rn | head",
                "grep rebase README.md | cut -d: -f1 | tr a-z A-Z", "nl bin/git-fold-fixups | grep rebase",
                "uniq -c README.md | grep rebase"), cwd=repo)

    def test_read_only_commands_that_could_write_are_denied(self):  # guard/commit-word branch
        self.assertDenied((
            "sed -i s/a/b/ bin/git-fold-fixups", "sed -n 1w/tmp/x bin/git-fold-fixups",
            "sed -n '1e git rebase main' README.md", "sed 's/a/b/' bin/git-fold-fixups", "sed -n 1p -i rebase",
            "sort -o rebase README.md", "sort --output=rebase README.md", "sort -ro rebase README.md",
            "sort --compress-program=sh rebase", "uniq README.md rebase", "uniq -f 1 rebase"))

    def test_read_only_forms_with_forbidden_characters_are_denied(self):  # Covers: R21, E27, E34
        self.assertDenied((
            "cat bin/git-fold-fixups > /tmp/copy", "rg rebase README.md", "less bin/git-fold-fixups",
            'grep -E "rebase|fixup" README.md', "git grep -O'sh -c x' rebase", "find . -name git-fold-fixups",
            "sed -n 1p bin/git-fold-fixups > /tmp/copy", "python3 -m py_compile bin/git-fold-fixups", "grep rebase README.md &",
            # A3 (E34): git grep with a trigger word is never a read-only use
            "git grep -n rebase -- hooks/", "git grep rebase", "git grep -nO'sh -c x' rebase", "git grep -iOless rebase",
            "git grep --open=less rebase", "git grep --open-files=less rebase",
            "git grep --open-files-in-pager=less rebase"))

    def test_main_session_may_tidy(self):  # Covers: R21
        for agent in ("", "Explore"):
            self.assertIsNone(self.bash("~/.claude/bin/git-fold-fixups x", agent=agent), agent)
            self.assertIsNone(self.bash("git rebase -i --autosquash main", agent=agent), agent)


class GuardEdits(unittest.TestCase):
    project = "/work/app"

    def edit(self, path, agent="sdlc-implementer", tool="Edit", project=None):
        project = project or self.project
        payload = {"agent_type": agent, "tool_name": tool, "tool_input": {"file_path": path}, "cwd": project}
        return decision(run(GUARD, payload, {"CLAUDE_PROJECT_DIR": project}))

    def test_implementer_may_not_edit_tests_or_the_spec(self):
        for path in ("test/parser.test.js", "/work/app/tests/test_api.py", "src/test/java/a/FooTest.java",
                     "src/foo.spec.ts", "pkg/foo_test.go", "docs/specs/login.md", "app/__tests__/x.js"):
            for tool in ("Edit", "Write", "MultiEdit"):
                self.assertEqual(self.edit(path, tool=tool), "deny", f"{tool} {path}")

    def test_implementer_may_edit_production_code(self):
        for path in ("src/parser.js", "/work/app/src/main/java/a/Foo.java", "README.md", "docs/usage.md",
                     "src/contest.js", "lib/testing_utils_prod.py"):
            self.assertIsNone(self.edit(path), path)

    def test_test_writer_may_edit_tests(self):
        self.assertIsNone(self.edit("test/parser.test.js", agent="sdlc-test-writer"))

    def test_project_can_define_its_own_test_paths(self):
        with tempfile.TemporaryDirectory() as project:
            os.makedirs(os.path.join(project, ".sdlc"))
            with open(os.path.join(project, ".sdlc", "test-paths"), "w") as f:
                f.write("# only this folder counts\n^checks/\n")
            self.assertEqual(self.edit(os.path.join(project, "checks/a.js"), project=project), "deny")
            self.assertIsNone(self.edit(os.path.join(project, "test/a.test.js"), project=project))

    def test_bad_input_gives_no_decision(self):
        out = subprocess.run([sys.executable, GUARD], input="not json", capture_output=True, text=True)
        self.assertEqual((out.returncode, out.stdout), (0, ""))

    # followups-guard-tidy: fail closed (R9, R10) and the docs/ exclusion of the default test paths (R7).
    def edit_out(self, path, agent="sdlc-implementer", tool="Edit", project=None):
        project = project or self.project
        key = "notebook_path" if tool == "NotebookEdit" else "file_path"
        payload = {"agent_type": agent, "tool_name": tool, "tool_input": {key: path}, "cwd": project}
        return run(GUARD, payload, {"CLAUDE_PROJECT_DIR": project})

    EDIT_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
    ANY_PATHS = ("src/app.py", "tests/test_x.py", "README.md", ".sdlc/test-paths")  # code, tests, docs, the file

    def assertEveryEditDenied(self, project, message, exact=True):
        tail = ". The guard cannot tell test files from code until it is fixed. Stop and report."
        for tool in self.EDIT_TOOLS:
            for rel in self.ANY_PATHS:
                path = os.path.join(project, rel)
                label = f"{tool} {rel}"
                out = self.edit_out(path, tool=tool, project=project)
                self.assertEqual(out.returncode, 0, f"{label}: {out.stderr}")
                self.assertEqual(decision(out), "deny", f"{label}: {out.stderr}")
                if exact:
                    self.assertEqual(reason(out), BAD_PATHS_REASON.format(message), label)
                else:
                    self.assertTrue(reason(out).startswith(f"sdlc-implementer may not edit any file: {message}"),
                                    f"{label}: {reason(out)!r}")
                    self.assertTrue(reason(out).endswith(tail), f"{label}: {reason(out)!r}")

    def test_bad_test_paths_deny_every_implementer_edit(self):  # Covers: R9, E13
        for name, setup, message, exact in bad_test_paths_fixtures():
            with self.subTest(name), tempfile.TemporaryDirectory() as project:
                setup(project)
                self.assertEveryEditDenied(project, message, exact)

    @unittest.skipIf(os.geteuid() == 0, "root can read a file with mode 000")
    def test_unreadable_test_paths_deny_every_implementer_edit(self):  # Covers: R9, E13
        with tempfile.TemporaryDirectory() as project:
            path = write_test_paths(project, b"^checks/\n")
            os.chmod(path, 0)
            try:
                self.assertEveryEditDenied(project, ".sdlc/test-paths cannot be read (Permission denied)")
            finally:
                os.chmod(path, 0o644)

    def test_bad_test_paths_leave_other_agents_and_bash_alone(self):  # Covers: R9, E13
        for name, setup, _, _ in bad_test_paths_fixtures():
            with self.subTest(name), tempfile.TemporaryDirectory() as project:
                setup(project)
                for tool in self.EDIT_TOOLS:
                    out = self.edit_out(os.path.join(project, "tests/test_x.py"), agent="sdlc-test-writer", tool=tool,
                                        project=project)
                    self.assertEqual((out.returncode, out.stdout), (0, ""), f"sdlc-test-writer {tool}: {out.stderr}")
                for command, expected in (("ls", None), ("git push", PUSH_REASON.format("sdlc-implementer"))):
                    payload = {"agent_type": "sdlc-implementer", "tool_name": "Bash",
                               "tool_input": {"command": command}, "cwd": project}
                    out = run(GUARD, payload, {"CLAUDE_PROJECT_DIR": project})
                    self.assertEqual(out.returncode, 0, out.stderr)
                    self.assertEqual(reason(out), expected, command)
        # E13: an empty file, or one with only # and blank lines, gives the defaults
        for data in (b"", b"# nothing yet\n\n  \n"):
            with self.subTest(data=data), tempfile.TemporaryDirectory() as project:
                write_test_paths(project, data)
                self.assertEqual(reason(self.edit_out(os.path.join(project, "tests/test_x.py"), project=project)),
                                 RULE3_REASON.format("tests/test_x.py"))
                self.assertIsNone(self.edit(os.path.join(project, "src/app.py"), project=project))

    def test_cr_only_line_endings_are_lines(self):  # Covers: R8, E36 (A3)
        with tempfile.TemporaryDirectory() as project:
            write_test_paths(project, b"^checks/\r^tests/\r")  # two patterns
            for rel in ("tests/test_a.py", "checks/a.js"):
                out = self.edit_out(os.path.join(project, rel), project=project)
                self.assertEqual(out.returncode, 0, out.stderr)
                self.assertEqual(reason(out), RULE3_REASON.format(rel), rel)
            self.assertIsNone(self.edit(os.path.join(project, "src/a.py"), project=project))

    def test_default_test_paths_skip_docs_other_than_specs(self):  # Covers: R7, E15 (A3: changed)
        with tempfile.TemporaryDirectory() as project:  # no .sdlc/test-paths
            for rel in DOCS_NOT_TEST_PATHS:  # A3: only Markdown under the top-level docs/ is exempt
                for path in (rel, os.path.join(project, rel)):
                    for tool in ("Edit", "Write"):
                        self.assertIsNone(self.edit(path, tool=tool, project=project), f"{tool} {path}")
            for rel in DOCS_TEST_PATHS:
                for path in (rel, os.path.join(project, rel)):
                    out = self.edit_out(path, project=project)
                    self.assertEqual(decision(out), "deny", path)
                    self.assertEqual(reason(out), RULE3_REASON.format(rel), path)
        with tempfile.TemporaryDirectory() as project:  # a custom file is used as written
            write_test_paths(project, b"(^|/)testing/\n")
            out = self.edit_out(os.path.join(project, "docs/testing/x.md"), project=project)
            self.assertEqual(reason(out), RULE3_REASON.format("docs/testing/x.md"))

    def test_guard_error_denies_an_sdlc_agent_call(self):  # Covers: R10, E14
        with tempfile.TemporaryDirectory() as project:  # no .sdlc/test-paths
            cases = (({"tool_name": "Bash", "tool_input": "x"}, ("sdlc-implementer", "sdlc-reviewer"), "AttributeError"),
                     ({"tool_name": "Bash", "tool_input": {"command": ["git", "status"]}},
                      ("sdlc-implementer", "sdlc-reviewer"), "AttributeError"),
                     ({"tool_name": "Edit", "tool_input": {"file_path": 5}}, ("sdlc-implementer",), "TypeError"))
            for call, agents, error in cases:
                for agent in agents:
                    with self.subTest(call=call, agent=agent):
                        payload = dict(call, agent_type=agent, cwd=project)
                        out = run(GUARD, payload, {"CLAUDE_PROJECT_DIR": project})
                        self.assertEqual(out.returncode, 0, out.stderr)
                        self.assertEqual(decision(out), "deny", out.stderr)
                        self.assertTrue(reason(out).startswith(f"guard error ({error}: "), reason(out))
                        self.assertTrue(reason(out).endswith(GUARD_ERROR_TAIL.format(agent)), reason(out))
                for agent in ("", "Explore"):  # not governed: no decision, never a guard error
                    with self.subTest(call=call, agent=agent):
                        out = run(GUARD, dict(call, agent_type=agent, cwd=project), {"CLAUDE_PROJECT_DIR": project})
                        self.assertEqual((out.returncode, out.stdout), (0, ""), out.stderr)

    def test_non_object_input_gives_no_decision(self):  # Covers: R10, E14
        command = {"command": "git push"}
        for raw in ("not json", "[1, 2]", '"x"', "null", "5",
                    json.dumps({"agent_type": 5, "tool_name": "Bash", "tool_input": command}),
                    json.dumps({"agent_type": ["sdlc-implementer"], "tool_name": "Bash", "tool_input": command}),
                    json.dumps({"tool_name": "Bash", "tool_input": command})):  # agent_type missing
            with self.subTest(raw=raw):
                out = subprocess.run([sys.executable, GUARD], input=raw, capture_output=True, text=True, env=GIT_ENV,
                                     timeout=20)
                self.assertEqual((out.returncode, out.stdout), (0, ""), out.stderr)


class RunLog(unittest.TestCase):
    def test_writes_one_line_with_model_time_tokens_and_verdict(self):
        with tempfile.TemporaryDirectory() as tmp:
            transcript = os.path.join(tmp, "agent.jsonl")
            rows = [
                {"timestamp": "2026-11-27T10:00:00Z", "message": {"role": "user", "content": "review it"}},
                {"timestamp": "2026-11-27T10:00:30Z", "message": {"role": "assistant", "model": "claude-opus-5-5",
                 "usage": {"input_tokens": 10, "cache_read_input_tokens": 100, "output_tokens": 40},
                 "content": [{"type": "text", "text": "1. Verdict: FAIL (E3 untested)"}]}},
                {"timestamp": "2026-11-27T10:01:30Z", "message": {"role": "assistant", "model": "claude-opus-5-5",
                 "usage": {"input_tokens": 5, "output_tokens": 60}, "content": "1. Verdict: PASS\n2. All R# covered"}},
            ]
            with open(transcript, "w") as f:
                f.write("\n".join(json.dumps(r) for r in rows))
            payload = {"agent_type": "sdlc-reviewer", "agent_id": "a1", "session_id": "s1", "cwd": "/work/app",
                       "agent_transcript_path": transcript}
            out = run(RUN_LOG, payload, {"SDLC_RUNS_DIR": tmp, "CLAUDE_PROJECT_DIR": "/work/app"})
            self.assertEqual(out.returncode, 0, out.stderr)
            with open(os.path.join(tmp, "app.jsonl")) as f:
                lines = f.read().splitlines()
            self.assertEqual(len(lines), 1)
            record = json.loads(lines[0])
            self.assertEqual(record["agent"], "sdlc-reviewer")
            self.assertEqual(record["model"], "claude-opus-5-5")
            self.assertEqual(record["duration_s"], 90.0)
            self.assertEqual(record["tokens"], {"input": 15, "cache_write": 0, "cache_read": 100, "output": 100})
            self.assertEqual(record["verdict"], "PASS")  # the last message decides
            self.assertEqual(record["summary"], "1. Verdict: PASS")
            self.assertEqual(record["transcript"], transcript)  # bin/pipeline-report reads it again

    def test_final_report_from_subagent_handback(self):
        with tempfile.TemporaryDirectory() as tmp:
            transcript = os.path.join(tmp, "agent.jsonl")
            rows = [
                {"timestamp": "2026-11-27T10:00:00Z", "message": {"role": "assistant", "model": "claude-opus-5-5",
                 "content": [{"type": "thinking", "thinking": ""}]}},
                {"timestamp": "2026-11-27T10:00:05Z", "message": {"role": "assistant", "model": "claude-opus-5-5",
                 "content": [{"type": "tool_use", "name": "SubagentHandback",
                              "input": {"message": "Verdict: FAIL\nE2 has no test"}}]}},
            ]
            with open(transcript, "w") as f:
                f.write("\n".join(json.dumps(r) for r in rows))
            payload = {"agent_type": "sdlc-reviewer", "cwd": "/work/app", "agent_transcript_path": transcript}
            run(RUN_LOG, payload, {"SDLC_RUNS_DIR": tmp, "CLAUDE_PROJECT_DIR": "/work/app"})
            with open(os.path.join(tmp, "app.jsonl")) as f:
                record = json.loads(f.readline())
            self.assertEqual((record["verdict"], record["summary"]), ("FAIL", "Verdict: FAIL"))

    def test_project_is_the_repository_the_agent_worked_in(self):
        with tempfile.TemporaryDirectory() as tmp, GitRepo("feature/x") as repo:
            transcript = os.path.join(tmp, "agent.jsonl")
            rows = [{"timestamp": "2026-11-27T10:00:00Z", "message": {"role": "assistant", "model": "m", "content": [
                {"type": "tool_use", "name": "Read", "input": {"file_path": os.path.join(repo, "README.md")}},
                {"type": "tool_use", "name": "Grep", "input": {"path": repo}},
                {"type": "tool_use", "name": "Bash", "input": {"command": f"cd {repo} && grep -rn x src/ | head"}},
                {"type": "tool_use", "name": "Bash", "input": {"command": "ls /tmp"}}]}}]
            with open(transcript, "w") as f:
                f.write("\n".join(json.dumps(r) for r in rows))
            payload = {"agent_type": "sdlc-analyst", "cwd": "/somewhere/else", "agent_transcript_path": transcript}
            run(RUN_LOG, payload, {"SDLC_RUNS_DIR": tmp, "CLAUDE_PROJECT_DIR": "/somewhere/else"})
            name = os.path.basename(repo)
            with open(os.path.join(tmp, name + ".jsonl")) as f:
                self.assertEqual(json.loads(f.readline())["repo"], repo)

    def test_one_line_per_agent_when_the_stop_hook_fires_twice(self):
        with tempfile.TemporaryDirectory() as tmp:
            transcript = os.path.join(tmp, "agent.jsonl")
            with open(transcript, "w") as f:
                f.write(json.dumps({"timestamp": "2026-11-27T10:00:00Z", "message": {"role": "assistant",
                        "model": "m", "content": "Verdict: PASS"}}))
            env = {"SDLC_RUNS_DIR": tmp, "CLAUDE_PROJECT_DIR": "/work/app"}
            for agent_id in ("a1", "a2", "a1"):
                run(RUN_LOG, {"agent_type": "sdlc-reviewer", "agent_id": agent_id, "cwd": "/work/app",
                              "agent_transcript_path": transcript}, env)
            with open(os.path.join(tmp, "app.jsonl")) as f:
                ids = [json.loads(l)["agent_id"] for l in f]
            self.assertEqual(ids, ["a2", "a1"])

    def test_duration_of_a_resumed_agent_excludes_the_idle_wait(self):
        with tempfile.TemporaryDirectory() as tmp:
            transcript = os.path.join(tmp, "agent.jsonl")
            def handback(ts, text):
                return {"timestamp": ts, "message": {"role": "assistant", "model": "m", "content": [
                    {"type": "tool_use", "name": "SubagentHandback", "input": {"message": text}}]}}
            rows = [{"timestamp": "2026-11-27T10:00:00Z", "message": {"role": "user", "content": "round 1"}},
                    handback("2026-11-27T10:02:00Z", "first"),
                    {"timestamp": "2026-11-27T10:02:01Z", "message": {"role": "user", "content": [
                        {"type": "tool_result", "content": "delivered"}]}},  # left over from round 1
                    {"timestamp": "2026-11-27T11:00:00Z", "message": {"role": "user", "content": "round 2"}},
                    {"type": "api-request-blob", "message": {"role": "assistant", "content": [  # replay, no time
                        {"type": "tool_use", "name": "SubagentHandback", "input": {"message": "first"}}]}},
                    handback("2026-11-27T11:00:30Z", "Verdict: PASS")]
            with open(transcript, "w") as f:
                f.write("\n".join(json.dumps(r) for r in rows))
            run(RUN_LOG, {"agent_type": "sdlc-reviewer", "agent_id": "a1", "cwd": "/work/app",
                          "agent_transcript_path": transcript}, {"SDLC_RUNS_DIR": tmp, "CLAUDE_PROJECT_DIR": "/work/app"})
            with open(os.path.join(tmp, "app.jsonl")) as f:
                record = json.loads(f.readline())
            self.assertEqual((record["duration_s"], record["rounds"], record["verdict"]), (150.0, 2, "PASS"))

    def log_record(self, rows, agent="sdlc-reviewer"):
        """Runs the run log hook on a transcript of rows; returns the one record it writes."""
        with tempfile.TemporaryDirectory() as tmp:
            transcript = os.path.join(tmp, "agent.jsonl")
            with open(transcript, "w") as f:
                f.write("\n".join(json.dumps(r) for r in rows))
            out = run(RUN_LOG, {"agent_type": agent, "agent_id": "a1", "cwd": "/work/app",
                                "agent_transcript_path": transcript},
                      {"SDLC_RUNS_DIR": tmp, "CLAUDE_PROJECT_DIR": "/work/app"})
            self.assertEqual(out.returncode, 0, out.stderr)
            with open(os.path.join(tmp, "app.jsonl")) as f:
                return json.loads(f.readline())

    @staticmethod
    def handback(ts, text):
        return {"timestamp": ts, "message": {"role": "assistant", "model": "m", "content": [
            {"type": "tool_use", "name": "SubagentHandback", "input": {"message": text}}]}}

    def test_a_long_gap_inside_a_round_is_idle(self):  # attested-capture: a tool result 6.8 hours later
        rows = [{"timestamp": "2026-12-10T22:00:00Z", "message": {"role": "user", "content": "write the tests"}},
                {"timestamp": "2026-12-10T22:13:56Z", "message": {"role": "assistant", "model": "m", "content": [
                    {"type": "tool_use", "name": "Bash", "input": {"command": "ls"}}]}},
                {"timestamp": "2026-12-11T05:03:32Z", "message": {"role": "user", "content": [
                    {"type": "tool_result", "content": "x"}]}},
                {"timestamp": "2026-12-11T05:03:30Z", "message": {"role": "assistant", "model": "m",  # out of order
                 "content": "thinking"}},
                {"timestamp": "2026-12-11T05:10:00Z", "message": {"role": "assistant", "model": "m", "content": [
                    {"type": "tool_use", "name": "Bash", "input": {"command": "./gradlew test"}}]}},
                {"timestamp": "2026-12-11T05:24:59Z", "message": {"role": "user", "content": [  # 14:59: still work
                    {"type": "tool_result", "content": "ok"}]}},
                self.handback("2026-12-11T05:25:00Z", "done")]
        record = self.log_record(rows, agent="sdlc-test-writer")
        self.assertEqual(record["idle_s"], 24576.0)
        self.assertEqual(record["duration_s"], 836.0 + 388.0 + 899.0 + 1.0)
        self.assertEqual(record["round_times"], [{"start": "2026-12-10T22:00:00+00:00", "end": "2026-12-11T05:25:00+00:00",
                                                  "active_s": 2124.0, "idle_s": 24576.0}])
        self.assertIsNone(record["verdict"])

    def test_round_times_of_a_resumed_agent(self):
        rows = [{"timestamp": "2026-11-27T10:00:00Z", "message": {"role": "user", "content": "round 1"}},
                self.handback("2026-11-27T10:02:00Z", "Verdict: FAIL"),
                {"timestamp": "2026-11-27T11:00:00Z", "message": {"role": "user", "content": "round 2"}},
                self.handback("2026-11-27T11:00:30Z", "Verdict: PASS")]
        record = self.log_record(rows)
        self.assertEqual([(r["start"][11:19], r["end"][11:19], r["active_s"]) for r in record["round_times"]],
                         [("10:00:00", "10:02:00", 120.0), ("11:00:00", "11:00:30", 30.0)])
        self.assertEqual((record["idle_s"], record["verdict"]), (0.0, "PASS"))

    def test_verdict_in_the_first_line_of_a_later_review(self):  # attested-capture: the third review
        for text, verdict in (("## Third review of `x` at 99d6e96 (base `main`): PASS\n\nMy findings", "PASS"),
                              ("## Second review: FAIL, on one new bug\n\nThe test passes now", "FAIL"),
                              ("Review of x\nVerdict - FAIL", "FAIL"),
                              ("I checked that the tests pass and nothing failed.", None)):  # prose is no verdict
            with self.subTest(text=text):
                self.assertEqual(self.log_record([self.handback("2026-11-27T10:00:00Z", text)])["verdict"], verdict)

    def test_only_reviewers_give_a_verdict(self):  # PROPOSALS.md item 12: the analyst once showed as FAIL
        for agent in ("sdlc-analyst", "sdlc-implementer", "sdlc-debugger"):
            with self.subTest(agent=agent):
                record = self.log_record([self.handback("2026-11-27T10:00:00Z", "Verdict: FAIL\nPASS")], agent)
                self.assertIsNone(record["verdict"])

    def test_design_reviewer_verdict(self):
        for text, verdict in (("Verdict: NEEDS CHANGES\n1. ...", "NEEDS CHANGES"), ("Verdict: READY", "READY"),
                              ("## Design review: NEEDS  CHANGES (one blocking)", "NEEDS CHANGES"),
                              ("Verdict: PASS", None)):
            with self.subTest(text=text):
                record = self.log_record([self.handback("2026-11-27T10:00:00Z", text)], "sdlc-design-reviewer")
                self.assertEqual(record["verdict"], verdict)

    def test_never_fails_the_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            payload = {"agent_type": "sdlc-implementer", "agent_transcript_path": "/does/not/exist", "cwd": tmp}
            out = run(RUN_LOG, payload, {"SDLC_RUNS_DIR": tmp})
            self.assertEqual(out.returncode, 0)

    def test_ignores_other_agents(self):
        with tempfile.TemporaryDirectory() as tmp:
            run(RUN_LOG, {"agent_type": "Explore", "cwd": tmp}, {"SDLC_RUNS_DIR": tmp})
            self.assertEqual(os.listdir(tmp), [])


if __name__ == "__main__":
    unittest.main()

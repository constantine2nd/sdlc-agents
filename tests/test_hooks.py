"""Tests for the pipeline's hooks. Run: python3 -m unittest discover -s tests"""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUARD = os.path.join(ROOT, "hooks", "guard.py")
RUN_LOG = os.path.join(ROOT, "hooks", "run_log.py")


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
                 "Leave your changes in the working tree and report.")
# Rule 1 (commit-ownership A3): the reason every sdlc agent gets for a push or a pull-request write.
PUSH_REASON = "{} may not push or open/merge a pull request. Stop and report: the person does that at the final gate."
# Every sdlc agent that rule 5 governs: all but sdlc-api-contract (an exact name, so sdlc-api-contract-x is governed).
GOVERNED = ("sdlc-analyst", "sdlc-spec-writer", "sdlc-test-writer", "sdlc-implementer", "sdlc-reviewer",
            "sdlc-doc-writer", "sdlc-debugger", "sdlc-test-architect", "sdlc-other", "sdlc-api-contract-x")
# commit-ownership R23: no global identity, no global or system git config, nothing from the caller's GIT_* variables.
GIT_ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
GIT_ENV.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")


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
                    "sdlc-api-contract may not rebase, pull, or run sdlc-tidy"), command)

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
        commits = ("git commit-graph write", "git merge --no-commit x", "git -c commit.gpgsign=false log",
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

    def test_guard_decides_quickly_on_long_commands(self):  # Covers: R32, R31, E41, E44 (commit-ownership A3)
        bound = 0.5  # seconds per guard subprocess, interpreter start-up included
        cases = (("git " + "--git-dir=v " * 5000 + "status", None),
                 ("git " + "--git-dir=v " * 40 + "x", None),
                 ("git " + "--git-dir=v " * 5000 + "commit", COMMIT_REASON.format("sdlc-implementer")))
        with GitRepo("feature/x") as repo:
            for command, expected in cases:
                label = f"{command[:30]}... ({len(command)} characters)"
                with self.subTest(command=label):
                    payload = {"agent_type": "sdlc-implementer", "tool_name": "Bash",
                               "tool_input": {"command": command}, "cwd": repo}
                    start = time.monotonic()
                    try:
                        out = run(GUARD, payload, {"CLAUDE_PROJECT_DIR": repo}, timeout=5)
                    except subprocess.TimeoutExpired:
                        self.fail(f"the guard took more than 5 s on {label}")
                    elapsed = time.monotonic() - start
                    self.assertEqual(reason(out), expected, label)
                    self.assertLess(elapsed, bound, f"the guard took {elapsed:.3f} s on {label}")

    # Rule 4 (docs/specs/tidy-history.md, R21 as of Amendment 2): a strict word rule. A command that mentions rebase,
    # sdlc-tidy or git ... pull is denied unless it is a plain read-only use or a plain `sdlc-tidy <slug> --show` run.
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
            "cd x && git rebase main", "sdlc-tidy x", "~/.claude/bin/sdlc-tidy x", "python3 bin/sdlc-tidy x",
            "python3 -I bin/sdlc-tidy x --no-tests", "cd r && ~/.claude/bin/sdlc-tidy x", "true || sdlc-tidy x",
            "FOO=1 sdlc-tidy x", "env FOO=1 sdlc-tidy x", "timeout 600 sdlc-tidy x", "nohup sdlc-tidy x",
            "time sdlc-tidy x", "exec sdlc-tidy x", "xargs sdlc-tidy x", "echo x | xargs sdlc-tidy",
            "command sdlc-tidy x", 'bash -c "sdlc-tidy x"', "sh -lc 'cd r && sdlc-tidy x'",
            "bash -o pipefail -c 'sdlc-tidy x'", "env python3 ~/.claude/bin/sdlc-tidy x",
            "/usr/bin/python3 bin/sdlc-tidy x", 'eval "sdlc-tidy x"', '"$HOME/.claude/bin/sdlc-tidy" x',
            "timeout 60 git rebase main", 'bash -c "git rebase main"'))

    def test_only_a_real_show_run_of_sdlc_tidy_passes(self):  # Covers: R21, E28
        self.assertDenied((
            "sdlc-tidy x --sh", 'sdlc-tidy x --test-cmd "echo --show"', "sdlc-tidy x --test-cmd=--show",
            "sdlc-tidy x --show; sdlc-tidy x", "sdlc-tidy x --show && ~/.claude/bin/sdlc-tidy x --no-tests",
            "sdlc-tidy x\nsdlc-tidy x --show", "echo $(sdlc-tidy x)", "echo `sdlc-tidy x`", 'echo "$(sdlc-tidy x)"',
            "sdlc-tidy x --show $(sdlc-tidy x)", "sdlc-tidy x --show 'unterminated", "echo 'git rebase",
            "sdlc-tidy -- --show", "sdlc-tidy x -- --show",
            # A2: show forms allowed under A1, now denied
            '"$HOME/.claude/bin/sdlc-tidy" x --show', "python3 -I bin/sdlc-tidy x --show --base main",
            "cd r && ~/.claude/bin/sdlc-tidy x --show --allow-mixed", "~/.claude/bin/sdlc-tidy x --show | head -40",
            'sdlc-tidy x --show --test-cmd "npm test"', 'sdlc-tidy x --show --test-cmd "a|b"',
            "timeout 600 sdlc-tidy x --show", 'bash -c "sdlc-tidy x --show"',
            "env python3 ~/.claude/bin/sdlc-tidy x --show"))

    def test_sdlc_tidy_show_passes(self):  # Covers: R21
        self.assertNoDecision((
            "sdlc-tidy x --show", "sdlc-tidy --show x", "~/.claude/bin/sdlc-tidy x --show",
            "~/.claude/bin/sdlc-tidy x --show --base main", "bin/sdlc-tidy x --show --allow-mixed --base origin/main",
            "/home/u/.claude/bin/sdlc-tidy tidy-history --show"))

    # Covers: R21; commit-ownership R7, R23 (a plain commit is now a rule-5 case), R27 (A3: `git stash push` is denied)
    def test_read_only_uses_pass(self):
        with GitRepo("feature/x") as repo:  # a feature branch, so rule 2 (commit on main) stays out of the way
            self.assertNoDecision((
                # read-only uses of a mentioned word
                "cat bin/sdlc-tidy", "cat bin/sdlc-tidy | head", "ls ~/.claude/bin/sdlc-tidy",
                "grep -rn sdlc-tidy README.md", "grep -rn rebase README.md", "grep -n rebase PIPELINE.md",
                "git log -p bin/sdlc-tidy", "git diff main -- bin/sdlc-tidy", "git log --grep rebase",
                "git show HEAD:bin/sdlc-tidy | head -50", "git blame bin/sdlc-tidy",  # A3: git grep moved to denied
                "cd /x && git log --oneline --grep sdlc-tidy", "echo git rebase", "echo 'sdlc-tidy x'",
                r"printf '%s\n' 'git rebase main'", "wc -l bin/sdlc-tidy; head -5 bin/sdlc-tidy",
                "test -x bin/sdlc-tidy && echo ok", "git log --oneline --grep pull",
                # no trigger at all
                "python3 -m unittest discover -s tests", "git status",
                "echo 'unterminated", "npm test", "gh pr view 3"), cwd=repo)

    # Covers: R21, E27 (over-blocking is intended); commit-ownership R7, E14: for sdlc-api-contract, rule 4 is what
    # denies the three commits below (rule 5 does for the others).
    def test_mentions_outside_read_only_uses_are_denied(self):
        with GitRepo("feature/x") as repo:  # a feature branch, so rule 2 (commit on main) stays out of the way
            self.assertDenied((
                'git commit -m "Guard: deny git rebase for sdlc agents"',
                'git commit -m "sdlc-tidy: refuse a slug that starts with -"',
                "git commit -F - <<'EOF'\nsdlc-tidy: fold fixups into their stage commits\nsdlc-tidy x\n"
                "git rebase main\nEOF",
                "cat <<-EOF > notes.txt\n\tsdlc-tidy x\n\tEOF\ngit status",
                "VAR=/path/bin/sdlc-tidy", 'p="bin/sdlc-tidy"', "# sdlc-tidy x", 'git stash push -m "wip: rebase later"',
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

    def test_read_only_forms_with_forbidden_characters_are_denied(self):  # Covers: R21, E27, E34
        self.assertDenied((
            "cat bin/sdlc-tidy > /tmp/copy", "rg rebase README.md", "less bin/sdlc-tidy",
            'grep -E "rebase|fixup" README.md', "git grep -O'sh -c x' rebase", "find . -name sdlc-tidy",
            "sed -n 1p bin/sdlc-tidy", "python3 -m py_compile bin/sdlc-tidy", "grep rebase README.md &",
            # A3 (E34): git grep with a trigger word is never a read-only use
            "git grep -n rebase -- hooks/", "git grep rebase", "git grep -nO'sh -c x' rebase", "git grep -iOless rebase",
            "git grep --open=less rebase", "git grep --open-files=less rebase",
            "git grep --open-files-in-pager=less rebase"))

    def test_main_session_may_tidy(self):  # Covers: R21
        for agent in ("", "Explore"):
            self.assertIsNone(self.bash("~/.claude/bin/sdlc-tidy x", agent=agent), agent)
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

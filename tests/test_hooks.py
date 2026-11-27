"""Tests for the pipeline's hooks. Run: python3 -m unittest discover -s tests"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUARD = os.path.join(ROOT, "hooks", "guard.py")
RUN_LOG = os.path.join(ROOT, "hooks", "run_log.py")


def run(script, payload, env=None):
    out = subprocess.run([sys.executable, script], input=json.dumps(payload), capture_output=True, text=True,
                         env=dict(os.environ, **(env or {})), timeout=20)
    return out


def decision(out):
    if not out.stdout.strip():
        return None
    return json.loads(out.stdout)["hookSpecificOutput"]["permissionDecision"]


class GitRepo:
    def __init__(self, branch):
        self.dir = tempfile.TemporaryDirectory()
        git = ["git", "-C", self.dir.name]
        subprocess.run(git + ["init", "-q", "-b", branch], check=True)
        subprocess.run(git + ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "init"],
                       check=True)

    def __enter__(self):
        return self.dir.name

    def __exit__(self, *exc):
        self.dir.cleanup()


class GuardBash(unittest.TestCase):
    def bash(self, command, agent="sdlc-implementer", cwd=None, env=None):
        payload = {"agent_type": agent, "tool_name": "Bash", "tool_input": {"command": command}, "cwd": cwd or ROOT}
        return decision(run(GUARD, payload, dict({"CLAUDE_PROJECT_DIR": cwd or ROOT}, **(env or {}))))

    def test_push_is_denied_for_every_sdlc_agent(self):
        for agent in ("sdlc-implementer", "sdlc-reviewer", "sdlc-debugger", "sdlc-doc-writer"):
            self.assertEqual(self.bash("git push origin feature", agent), "deny", agent)

    def test_push_variants(self):
        for command in ("git push", "git -C /x push --force", "cd x && git push -u origin HEAD",
                        "gh pr create --fill", "gh pr merge 12"):
            self.assertEqual(self.bash(command), "deny", command)

    def test_other_git_commands_pass(self):
        for command in ("git status", "git stash push -m wip", "git log --oneline", "npm test", "gh pr view 3"):
            self.assertIsNone(self.bash(command), command)

    def test_main_session_and_other_agents_are_not_governed(self):
        self.assertIsNone(self.bash("git push", agent=""))
        self.assertIsNone(self.bash("git push", agent="Explore"))

    def test_commit_on_main_is_denied(self):
        with GitRepo("main") as repo:
            self.assertEqual(self.bash("git commit -m x", cwd=repo), "deny")

    def test_commit_on_a_feature_branch_passes(self):
        with GitRepo("feature/x") as repo:
            self.assertIsNone(self.bash("git commit -m x", cwd=repo))

    # Rule 4 (docs/specs/tidy-history.md, R21 as of Amendment 1): no rebase (git rebase, or a git pull that rebases),
    # and no sdlc-tidy run other than a genuine --show run. Commands are read as shell words.
    SDLC_AGENTS = ("sdlc-implementer", "sdlc-reviewer", "sdlc-debugger", "sdlc-doc-writer", "sdlc-test-writer")
    NO_GLOBAL_CONFIG = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}

    def test_rebase_and_sdlc_tidy_are_denied(self):  # Covers: R21, E27
        for command in ("git rebase -i --autosquash main", "git -C /x rebase main", "git -c a=b rebase --continue",
                        "cd x && git rebase main", "sdlc-tidy x", "~/.claude/bin/sdlc-tidy x",
                        "python3 bin/sdlc-tidy x", "python3 -I bin/sdlc-tidy x --no-tests",
                        "cd r && ~/.claude/bin/sdlc-tidy x", "true || sdlc-tidy x", "FOO=1 sdlc-tidy x",
                        "env FOO=1 sdlc-tidy x",
                        # A1: wrappers, interpreters, sh -c, eval, quoted paths
                        "timeout 600 sdlc-tidy x", "nohup sdlc-tidy x", "time sdlc-tidy x", "exec sdlc-tidy x",
                        "xargs sdlc-tidy x", "echo x | xargs sdlc-tidy", "command sdlc-tidy x", 'bash -c "sdlc-tidy x"',
                        "sh -lc 'cd r && sdlc-tidy x'", "bash -o pipefail -c 'sdlc-tidy x'",
                        "env python3 ~/.claude/bin/sdlc-tidy x", "/usr/bin/python3 bin/sdlc-tidy x", 'eval "sdlc-tidy x"',
                        '"$HOME/.claude/bin/sdlc-tidy" x', "timeout 60 git rebase main", 'bash -c "git rebase main"'):
            for agent in self.SDLC_AGENTS:
                self.assertEqual(self.bash(command, agent), "deny", f"{agent}: {command}")

    def test_only_a_real_show_run_of_sdlc_tidy_passes(self):  # Covers: R21, E27, E28
        for command in ("sdlc-tidy x --sh", 'sdlc-tidy x --test-cmd "echo --show"', "sdlc-tidy x --test-cmd=--show",
                        "sdlc-tidy x --show; sdlc-tidy x", "sdlc-tidy x --show && ~/.claude/bin/sdlc-tidy x --no-tests",
                        "sdlc-tidy x\nsdlc-tidy x --show", "echo $(sdlc-tidy x)", "echo `sdlc-tidy x`",
                        'echo "$(sdlc-tidy x)"', "sdlc-tidy x --show $(sdlc-tidy x)", "sdlc-tidy x --show 'unterminated",
                        "echo 'git rebase",  # unterminated, and mentions the rule's word
                        # A1 (E28): --show after a bare -- does not count
                        "sdlc-tidy -- --show", "sdlc-tidy x -- --show"):
            for agent in self.SDLC_AGENTS:
                self.assertEqual(self.bash(command, agent), "deny", f"{agent}: {command!r}")

    def test_sdlc_tidy_show_passes(self):  # Covers: R21, E27
        for command in ("sdlc-tidy x --show", "sdlc-tidy --show x", "~/.claude/bin/sdlc-tidy x --show",
                        "python3 -I bin/sdlc-tidy x --show --base main",
                        "cd r && ~/.claude/bin/sdlc-tidy x --show --allow-mixed",
                        "~/.claude/bin/sdlc-tidy x --show | head -40", 'sdlc-tidy x --show --test-cmd "npm test"',
                        # A1
                        'sdlc-tidy x --show --test-cmd "a|b"', "timeout 600 sdlc-tidy x --show",
                        'bash -c "sdlc-tidy x --show"', "env python3 ~/.claude/bin/sdlc-tidy x --show",
                        '"$HOME/.claude/bin/sdlc-tidy" x --show'):
            for agent in self.SDLC_AGENTS:
                self.assertIsNone(self.bash(command, agent), f"{agent}: {command}")

    def test_mentioning_rebase_or_sdlc_tidy_passes(self):  # Covers: R21, E27, E29
        commands = ("cat bin/sdlc-tidy", "ls ~/.claude/bin/sdlc-tidy", "grep -rn sdlc-tidy README.md",
                    "git log -p bin/sdlc-tidy", "git diff main -- bin/sdlc-tidy", "grep -n rebase PIPELINE.md",
                    "git config rebase.autoSquash true", "python3 -m unittest discover -s tests",
                    # A1: data, not runs
                    'git commit -m "Guard: deny git rebase for sdlc agents"',
                    'git commit -m "sdlc-tidy: refuse a slug that starts with -"',
                    "git commit -F - <<'EOF'\nsdlc-tidy: fold fixups into their stage commits\nsdlc-tidy x\n"
                    "git rebase main\nEOF",
                    "cat <<-EOF > notes.txt\n\tsdlc-tidy x\n\tEOF\ngit status",
                    "VAR=/path/bin/sdlc-tidy", 'p="bin/sdlc-tidy"', "echo git rebase", "git log --grep rebase",
                    "# sdlc-tidy x", "echo 'sdlc-tidy x'", r"printf '%s\n' 'git rebase main'",
                    'git stash push -m "wip: rebase later"', "git pull --no-rebase", "git pull --rebase=false",
                    "echo 'unterminated")
        with GitRepo("feature/x") as repo:  # a feature branch, so rule 2 (commit on main) stays out of the way
            for command in commands:
                self.assertIsNone(self.bash(command, cwd=repo, env=self.NO_GLOBAL_CONFIG), repr(command))

    def test_pull_that_rebases_is_denied(self):  # Covers: R21, E29
        with GitRepo("feature/x") as repo:
            for command in ("git pull --rebase", "git pull -r", "git pull --rebase=interactive",
                            "git pull --rebase=merges origin main", "git -c pull.rebase=true pull",
                            "git -c pull.rebase pull", "git -c branch.feature/x.rebase=true pull",
                            "git pull --no-rebase --rebase"):
                for agent in self.SDLC_AGENTS:
                    self.assertEqual(self.bash(command, agent, cwd=repo, env=self.NO_GLOBAL_CONFIG), "deny",
                                     f"{agent}: {command}")

    def test_pull_follows_the_repository_config(self):  # Covers: R21, E29
        with GitRepo("feature/x") as repo:
            def check(command, expected, cwd=repo):
                self.assertEqual(self.bash(command, cwd=cwd, env=self.NO_GLOBAL_CONFIG), expected,
                                 f"{command} (cwd {cwd})")

            def config(key, value):
                subprocess.run(["git", "-C", repo, "config", key, value], check=True,
                               env=dict(os.environ, **self.NO_GLOBAL_CONFIG))

            check("git pull", None)
            config("pull.rebase", "true")
            check("git pull", "deny")
            check("git pull --ff-only", "deny")
            check("git pull --no-rebase", None)
            check("git -c pull.rebase=false pull", None)
            config("branch.feature/x.rebase", "false")
            check("git pull", None)
            check(f"git -C {repo} pull", None, cwd="/")
            config("branch.feature/x.rebase", "merges")
            check("git pull", "deny")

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

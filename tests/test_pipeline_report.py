"""bin/pipeline-report: the overview of one run, built from a synthetic run log, transcripts and git history."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORT = os.path.join(ROOT, "bin", "pipeline-report")
SESSION, OTHER_SESSION = "11111111-aaaa", "22222222-bbbb"
GIT_ENV = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t",
           "TZ": "UTC"}


def prompt(ts, text):
    return {"timestamp": ts, "message": {"role": "user", "content": text}}


def tool(ts, name, tool_id, **inputs):
    return {"timestamp": ts, "message": {"role": "assistant", "model": "claude-opus-5-5",
            "usage": {"output_tokens": 100, "cache_read_input_tokens": 1000},
            "content": [{"type": "tool_use", "id": tool_id, "name": name, "input": inputs}]}}


def result(ts, tool_id, text):
    return {"timestamp": ts, "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": tool_id, "content": text}]}}


def handback(ts, text):
    return {"timestamp": ts, "message": {"role": "assistant", "model": "claude-opus-5-5", "content": [
        {"type": "tool_use", "id": "hb" + ts, "name": "SubagentHandback", "input": {"message": text}}]}}


class PipelineReport(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = self.tmp.name
        self.repo = os.path.join(base, "app")
        self.config = os.path.join(base, "config")
        self.runs = os.path.join(base, "runs")
        os.makedirs(self.repo)
        self.git("init", "-q", "-b", "main")
        self.commit("README.md", "a\n", "Initial")
        self.git("switch", "-q", "-c", "feature/x")
        spec = self.commit("docs/specs/x.md", "spec\n", "M2: spec: x")
        self.commit("tests/test_x.py", "t\n", "M2: tests: x")
        self.commit("docs/specs/x.md", "spec 2\n", f"fixup! M2: spec: x")
        self.commit("x.py", "code\n", "M2: feat: x")
        self.commit("x.py", "code 2\n", "fixup! M2: feat: x")
        self.commit("other.py", "o\n", "spec: other")  # another slug: not this run
        self.assertTrue(spec)
        project = os.path.join(self.config, "projects", "-work-app")
        sub = os.path.join(project, SESSION, "subagents")
        os.makedirs(sub)
        spec_path = os.path.join(self.repo, "docs", "specs", "x.md")
        transcripts = {
            "a-analyst": [prompt("2026-12-10T10:00:00Z", "Request: add x"), handback("2026-12-10T10:01:00Z", "## 1. Request")],
            "a-spec": [prompt("2026-12-10T10:05:00Z", "Write docs/specs/x.md"),
                       tool("2026-12-10T10:06:00Z", "Write", "w1", file_path=spec_path),
                       tool("2026-12-10T10:07:00Z", "Write", "w2", file_path="/tmp/scratch/probe.sh"),
                       tool("2026-12-10T10:08:00Z", "Bash", "b1", command="cat .githooks/commit-msg | grep x"),
                       result("2026-12-10T10:08:01Z", "b1", "PreToolUse:Bash hook error: sdlc-spec-writer may not "
                              "commit: the orchestrator commits each stage."),
                       handback("2026-12-10T10:10:00Z", "Spec written"),
                       prompt("2026-12-10T12:00:00Z", "Amend docs/specs/x.md"),
                       handback("2026-12-10T12:02:00Z", "Amended")],
            "a-review": [prompt("2026-12-10T10:20:00Z", "Review docs/specs/x.md against main"),
                         tool("2026-12-10T10:21:00Z", "Bash", "b2", command="./gradlew test"),
                         result("2026-12-10T11:21:00Z", "b2", "ok"),  # an hour with no row: idle
                         handback("2026-12-10T11:22:00Z", "## Second review of x at abc: PASS")],
            "a-other-run": [prompt("2026-12-10T13:00:00Z", "Write docs/specs/other.md"),
                            handback("2026-12-10T13:01:00Z", "done")],
        }
        for agent_id, rows in transcripts.items():
            with open(os.path.join(sub, f"agent-{agent_id}.jsonl"), "w") as f:
                f.write("\n".join(json.dumps(r) for r in rows))
        main = [{"type": "user", "timestamp": "2026-12-10T10:04:00Z", "origin": {"kind": "human"},
                 "message": {"role": "user", "content": "go ahead"}},
                {"type": "user", "timestamp": "2026-12-10T11:30:00Z", "origin": {"kind": "auto-continuation"},
                 "message": {"role": "user", "content": "Your usage limit has reset"}},
                {"type": "user", "timestamp": "2026-12-10T10:15:00Z", "isMeta": True, "origin": {"kind": "peer"},
                 "message": {"role": "user", "content": "Another Claude session sent a message"}},
                {"type": "user", "timestamp": "2026-12-09T09:00:00Z", "origin": {"kind": "human"},
                 "message": {"role": "user", "content": "before the run"}}]
        with open(os.path.join(project, SESSION + ".jsonl"), "w") as f:
            f.write("\n".join(json.dumps(r) for r in main))
        os.makedirs(self.runs)
        log = [("sdlc-analyst", "a-analyst", SESSION, False), ("sdlc-spec-writer", "a-spec", SESSION, True),
               ("sdlc-reviewer", "a-review", SESSION, True), ("sdlc-spec-writer", "a-other-run", SESSION, True),
               ("sdlc-implementer", "a-gone", OTHER_SESSION, False)]  # its transcript was deleted
        with open(os.path.join(self.runs, "app.jsonl"), "w") as f:
            for agent, agent_id, session, with_path in log:
                record = {"agent": agent, "agent_id": agent_id, "session_id": session}
                if with_path:  # newer lines name the transcript; older ones are found under projects/
                    record["transcript"] = os.path.join(sub, f"agent-{agent_id}.jsonl")
                f.write(json.dumps(record) + "\n")

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args):
        return subprocess.run(["git", "-C", self.repo, *args], check=True, capture_output=True, text=True,
                              env=GIT_ENV).stdout

    def commit(self, path, content, subject):
        full = os.path.join(self.repo, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w") as f:
            f.write(content)
        self.git("add", "--", path)
        self.git("commit", "-q", "-m", subject)
        return self.git("rev-parse", "HEAD").strip()

    def report(self, *args, out="-"):
        env = dict(GIT_ENV, SDLC_RUNS_DIR=self.runs, CLAUDE_CONFIG_DIR=self.config, HOME=self.tmp.name)
        return subprocess.run([sys.executable, REPORT, "x", "--repo", self.repo, "--out", out, *args],
                              capture_output=True, text=True, env=env, timeout=60)

    def test_agents_of_the_run_and_their_numbers(self):
        out = self.report()
        self.assertEqual(out.returncode, 0, out.stderr)
        text = out.stdout
        self.assertIn("| sdlc-analyst | claude-opus-5-5 | 1 | 1m00s | 0s |", text)  # names no spec: included
        self.assertIn("| sdlc-spec-writer | claude-opus-5-5 | 2 | 7m00s | 0s | 300 | 3,000 | 1 | 1 | - |", text)
        self.assertIn("| sdlc-reviewer | claude-opus-5-5 | 1 | 2m00s | 1h00m | 100 | 1,000 | 0 | 0 | PASS |", text)
        self.assertNotIn("a-other-run", text)
        self.assertEqual(text.count("| sdlc-spec-writer | claude"), 1, "the agent of the other run is left out")
        self.assertNotIn("sdlc-implementer", text)  # another session, transcript gone
        self.assertIn("3 agent runs, 4 rounds, 10m00s agent work, 1h00m idle inside rounds", text)
        self.assertIn("1 guard refusals, 1 messages from you.", text)

    def test_timeline(self):
        text = self.report().stdout
        self.assertIn("```mermaid\ngantt\n    dateFormat YYYY-MM-DDTHH:mm:ss", text)
        self.assertIn("    section sdlc-spec-writer\n    R1 5m00s :2026-12-10T10:05:00, 2026-12-10T10:10:00\n"
                      "    R2 2m00s :2026-12-10T12:00:00, 2026-12-10T12:02:00", text)
        self.assertIn("    R1 2m00s + idle 1h00m :crit, 2026-12-10T10:20:00, 2026-12-10T11:22:00", text)
        self.assertIn("    section you\n    you :milestone, 2026-12-10T10:04:00, 0m\n"
                      "    limit :milestone, 2026-12-10T11:30:00, 0m\n```", text)  # not the one before the run

    def test_stage_commits_and_rework(self):
        text = self.report().stdout
        self.assertIn("From `main..HEAD`.", text)
        self.assertIn("| `M2: spec: x` | 1 | 1 | 1 |", text)
        self.assertIn("| `M2: tests: x` | 1 | 0 | 1 |", text)
        self.assertIn("| `M2: feat: x` | 1 | 1 | 1 |", text)
        self.assertNotIn("other", text.split("## Stage commits")[1].split("## Guard")[0])

    def test_raw_tag_after_a_tidy(self):
        self.git("tag", "sdlc/x/raw")
        self.git("reset", "-q", "--hard", "main")  # as if the branch were folded and merged elsewhere
        text = self.report().stdout
        self.assertIn("From `main..sdlc/x/raw`.", text)
        self.assertIn("| `M2: feat: x` | 1 | 1 | 1 |", text)

    def test_refusals_and_files(self):
        text = self.report().stdout
        self.assertIn("| sdlc-spec-writer | sdlc-spec-writer may not commit: the orchestrator commits ea… | "
                      "`cat .githooks/commit-msg \\| grep x` |", text)
        self.assertIn("- **sdlc-spec-writer** (1): `docs/specs/x.md`; and 1 outside the repository", text)

    def test_writes_next_to_the_run_log_by_default(self):
        env = dict(GIT_ENV, SDLC_RUNS_DIR=self.runs, CLAUDE_CONFIG_DIR=self.config, HOME=self.tmp.name)
        out = subprocess.run([sys.executable, REPORT, "x"], cwd=self.repo, capture_output=True, text=True, env=env,
                             timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)
        path = os.path.join(self.runs, "app", "x.md")
        self.assertEqual(out.stdout.strip(), path)
        with open(path) as f:
            self.assertTrue(f.read().startswith("# Pipeline report: x\n"))

    def test_unknown_slug_and_usage(self):
        env = dict(GIT_ENV, SDLC_RUNS_DIR=self.runs, CLAUDE_CONFIG_DIR=self.config)
        out = subprocess.run([sys.executable, REPORT, "nope", "--repo", self.repo], capture_output=True, text=True,
                             env=env, timeout=60)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("no agent in", out.stderr)
        out = subprocess.run([sys.executable, REPORT], capture_output=True, text=True, env=env, timeout=60)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("Usage: pipeline-report <slug>", out.stderr)


if __name__ == "__main__":
    unittest.main()

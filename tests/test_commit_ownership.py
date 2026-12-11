"""Tests for commit ownership (spec: docs/specs/commit-ownership.md). Run: python3 -m unittest discover -s tests"""
import os
import re
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:  # discover -s tests puts tests/ on sys.path; `-m unittest tests.test_commit_ownership` does not
    sys.path.insert(0, HERE)
from test_fold_fixups import TidyRepo, ENV, standard  # noqa: E402  (helpers only, no TestCase classes)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

STAGE_AGENTS = ("sdlc-test-writer", "sdlc-implementer", "sdlc-doc-writer", "sdlc-debugger")
# The rule bullet (Design, "Agent files"), whitespace collapsed.
RULE = ("- **Don't commit, stage or reset.** The orchestrator commits your changes; leave them uncommitted in the "
        "working tree, and list every file you changed in your report.")
UNCOMMITTED = "(left uncommitted; the orchestrator commits them)"
GROUND_RULES = "## Ground rules (shared by all sdlc- agents)"
RULES = "## Rules"
PROCESS = "## Process"
FINAL_REPORT = "## Final report (your reply)"
STEP_REPORT = "### Step report (your reply after each step, instead of the Final report)"
STEP_MODE = "## Step mode (default: one step at a time)"
# commit-ownership R2 kept "never commit to main"; changed later (docs/agents-never-commit): agents never commit.
GROUND_RULE_LINE = "- Never push, never open PRs, never commit, stage or reset: the orchestrator commits your work."

# Prose test patterns (Design, R2): a list item that starts with "Commit", "one commit", "commit on/the/it/them/your".
COMMIT_INSTRUCTIONS = (
    re.compile(r"^\s*(?:[-*]|\d+\.)\s+(?:\*\*)?commit\b", re.I),
    re.compile(r"\bone commit\b", re.I),
    re.compile(r"\bcommit (?:on|the|it|them|your)\b", re.I),
)

# R14: the stage-commit lookup, exactly as PIPELINE.md must give it.
LOOKUP = (r"git log --format='%H%x09%s' <base>..HEAD -- | awk -F '\t' -v want='<project-prefix><prefix>: <slug>' "
          r"'$2 == want { print $1 }'")
LOOKUP_RE = re.compile(r"`(git log --format='%H%x09%s' <base>\.\.HEAD -- \| awk [^`\n]*)`")

# Amendment 1 (R25, R26): every agent is told not to work around a guard denial. Amendment 2 replaced both lines.
GUARD_RULE = ("- If the guard denies a command, do not rephrase, split or wrap it, or reach its effect another way; "
              "stop and report the denial.")
GUARD_RULE_READ = ("- Reading with the Read, Grep or Glob tool instead of a denied read-only command is allowed and "
                   "not a work-around; carry on.")
GUARD_RULE_EDIT = ("- A file change the guard denied only because a word in the command matched (such as "
                   "`history.push` in a script) may be made with the Edit or Write tool instead, if you have it and "
                   "the file is yours to change; that is not a work-around: report the denial and carry on. A push, "
                   "commit, pull request, rebase or pull is never reached another way.")
GUARD_RULE_A1_TEXTS = ("split or wrap it to get past the guard", "- Using the Read, Grep or Glob tool")  # gone in A2
GUARD_RULE_LINES = (GUARD_RULE, GUARD_RULE_READ, GUARD_RULE_EDIT)  # in this order, on adjacent lines
GUARD_RULE_SECTION = {
    "sdlc-analyst": "## Ground rules (shared by all sdlc- agents)",
    "sdlc-spec-writer": "## Ground rules (shared by all sdlc- agents)",
    "sdlc-reviewer": "## Ground rules (shared by all sdlc- agents)",
    "sdlc-design-reviewer": "## Ground rules (shared by all sdlc- agents)",
    "sdlc-debugger": "## Ground rules (shared by all sdlc- agents)",
    "sdlc-test-writer": "## Rules",
    "sdlc-implementer": "## Rules",
    "sdlc-doc-writer": "## Rules",
    "sdlc-test-architect": "## Rules",
    "sdlc-api-contract": "## Rules",
}
README_A1 = ("Every agent is also told not to rephrase, split or wrap a denied command to get past the guard, "
             "or reach its effect another way; Claude Code's permission classifier, where it is enabled, and the "
             "orchestrator's HEAD check are the backstops.")  # A3 text (R26)
# G3 (R22, R26): the README limits bullet ends with this link to the spec's "Known issues".
KNOWN_ISSUES_LINK = '[docs/specs/commit-ownership.md](docs/specs/commit-ownership.md), "Known issues"'

# followups-guard-tidy R13: the slug rule's tag check (CLASH_CHECK), exactly as PIPELINE.md must give it.
CLASH_CHECK = ("git for-each-ref --format='%(refname)' refs/tags/sdlc | awk -v c='<slug>' "
               "'$0 == \"refs/tags/sdlc\" || $0 == \"refs/tags/sdlc/\" c || $0 == \"refs/tags/sdlc/\" c \"/raw\" || "
               "index($0, \"refs/tags/sdlc/\" c \"/raw/\") == 1'")
CLASH_CHECK_RE = re.compile(r"`(git for-each-ref --format='%\(refname\)' refs/tags/sdlc \| awk [^`\n]*)`")


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


def collapse(text):
    return " ".join(text.split())


def section(text, heading):
    """The text under a Markdown heading, up to the next heading of the same or a higher level."""
    level = len(heading) - len(heading.lstrip("#"))
    lines = text.splitlines()
    start = lines.index(heading)
    out = []
    for line in lines[start + 1:]:
        m = re.match(r"(#+) ", line)
        if m and len(m.group(1)) <= level:
            break
        out.append(line)
    return " ".join(" ".join(out).split())  # whitespace collapsed, so wrapped lines still match


def agent(name):
    return read(os.path.join("agents", name + ".md"))


def lookup_commands():
    return LOOKUP_RE.findall(read("PIPELINE.md"))


class AgentFiles(unittest.TestCase):
    def test_stage_agents_have_the_rule(self):  # Covers: R1, E11
        for name in STAGE_AGENTS:
            with self.subTest(agent=name):
                text = agent(name)
                self.assertEqual(collapse(text).count(RULE), 1, f"{name}: the rule bullet must appear exactly once")
                heading = GROUND_RULES if name == "sdlc-debugger" else RULES
                self.assertIn(heading, text.splitlines(), name)
                self.assertIn(RULE, section(text, heading), f"{name}: the rule bullet must be under {heading!r}")

    def test_stage_agents_are_not_told_to_commit(self):  # Covers: R2
        for name in STAGE_AGENTS:
            with self.subTest(agent=name):
                text = agent(name)
                for number, line in enumerate(text.splitlines(), 1):
                    for pattern in COMMIT_INSTRUCTIONS:
                        self.assertIsNone(pattern.search(line), f"agents/{name}.md:{number} tells the agent to "
                                                                f"commit: {line.strip()!r}")
                self.assertIn(GROUND_RULE_LINE, collapse(text), f"{name}: the ground-rule line must stay")

    def test_reports_say_the_changes_are_left_uncommitted(self):  # Covers: R3, E11
        for name in STAGE_AGENTS:
            with self.subTest(agent=name):
                text = agent(name)
                self.assertIn(FINAL_REPORT, text.splitlines(), name)
                self.assertIn(UNCOMMITTED, section(text, FINAL_REPORT), f"{name}: final report")
        text = agent("sdlc-debugger")
        self.assertIn(STEP_REPORT, text.splitlines())
        self.assertIn(UNCOMMITTED, section(text, STEP_REPORT), "sdlc-debugger: step report")

    def test_debugger_hands_over_instead_of_committing(self):  # Covers: R4, E32 (A2)
        text = agent("sdlc-debugger")
        process = section(text, PROCESS)
        for phrase in ("8. **Hand over.** Change nothing.",
                       "each path once, under the last step that changed it",  # A3, E43
                       "regression-test files (step 4)",
                       "fix files (steps 5 and 6)", "The orchestrator commits the test first, then the fix."):
            self.assertIn(phrase, process)
        self.assertNotIn("8. **Commit**", process)
        self.assertIn("none for steps 1–3, 7 and 8", section(text, STEP_REPORT))
        self.assertIn(STEP_MODE, text.splitlines())
        step_mode = section(text, STEP_MODE)
        self.assertIn("Code changes are allowed only in steps 4, 5 and 6", step_mode)
        self.assertIn("in step 6 only what verifying the fix needs", step_mode)

    def test_api_contract_still_commits(self):  # Covers: R5
        text = agent("sdlc-api-contract")
        self.assertIn("7. **Commit** on the current branch", text)
        self.assertNotIn(RULE, collapse(text))

    def test_every_agent_is_told_not_to_work_around_the_guard(self):  # Covers: R25, R5, E24, E25 (A1, A2)
        names = sorted(n[:-len(".md")] for n in os.listdir(os.path.join(ROOT, "agents")) if n.endswith(".md"))
        self.assertEqual(names, sorted(GUARD_RULE_SECTION), "every agent file needs an entry in GUARD_RULE_SECTION")
        for name in names:
            with self.subTest(agent=name):
                text = agent(name)
                for old in GUARD_RULE_A1_TEXTS:  # A2 replaced the A1 lines in place
                    self.assertFalse(old in text, f"{name}: still has the A1 text {old!r}")
                lines = text.splitlines()
                for line in GUARD_RULE_LINES:  # whole lines: not wrapped, no leading spaces
                    self.assertEqual(lines.count(line), 1, f"{name}: {line!r} must be a whole line, exactly once")
                after = lines.index(GUARD_RULE) + 1
                self.assertEqual(lines[after:after + 2], [GUARD_RULE_READ, GUARD_RULE_EDIT],
                                 f"{name}: the three lines must be adjacent, in GUARD_RULE_LINES order")
                heading = GUARD_RULE_SECTION[name]
                self.assertIn(heading, lines, name)
                self.assertIn(" ".join(GUARD_RULE_LINES), section(text, heading),
                              f"{name}: the three lines must be under {heading!r}")
                for line in GUARD_RULE_LINES:
                    self.assertEqual(collapse(text).count(line), 1, f"{name}: {line!r} must appear exactly once")


class Pipeline(unittest.TestCase):
    def assertAfter(self, text, phrase, anchor):
        self.assertIn(anchor, text)
        self.assertNotEqual(text.find(phrase, text.index(anchor)), -1, f"{phrase!r} must come after {anchor!r}")

    def assertBefore(self, text, phrase, anchor):
        self.assertIn(phrase, text)
        self.assertIn(anchor, text)
        self.assertLess(text.index(phrase), text.index(anchor), f"{phrase!r} must come before {anchor!r}")

    # Covers: R9, R10, R11, R12, R13, R14, R15, R16, R17, R18, R28, E1, E2, E4, E5, E6, E8, E10, E12, E18, E19, E22,
    # E23, E35, E37; followups-guard-tidy R13, R7
    def test_commits_section(self):
        text = read("PIPELINE.md")
        lines = text.splitlines()
        self.assertTrue("### Commits" in lines, "PIPELINE.md has no '### Commits' section")
        commits = section(text, "### Commits")
        for phrase in (
                "`spec: <slug>`", "`tests: <slug>`", "`feat: <slug>`", "`fix: <slug>`", "`docs: <slug>`",  # R9
                "with a fixed subject and no body",  # R9
                "starts with a letter or digit",  # R9, E18 (A2)
                "has only letters, digits, `.`, `_` and `-`",  # R9, E18 (A2)
                '`git check-ref-format "refs/tags/sdlc/<slug>/raw"` succeeds',  # R9, E18 (A2)
                "stop and ask me for one",  # R9, E18 (A2)
                "Commit a stage when the pipeline moves past it",  # R10
                "leave that work uncommitted",  # R10, E23
                "never an empty one",  # R10, E1, E2
                "Never `git add -A`, `git add .` or `git commit -a`",  # R11
                "lists exactly the reported files that are not committed yet",  # R12, E5 (A2)
                "HEAD is still the commit you made last",  # R12, E6
                "after a tidy: the new branch tip",  # R12, E37 (A2)
                "never rewrite or drop a commit you didn't make",  # R12, E6
                "`git commit --fixup=<hash>`",  # R13
                "a spec update",  # R13, E8
                "A role's first change is always its stage commit",  # R13, E1
                "None or more than one: stop and show me",  # R14, E4
                "makes the later fold conflict",  # R15, E19
                "Roles by path",  # R28 (A2)
                "a file name starting with `README` or `CHANGELOG` in any folder",  # R28 (A2)
                "other `*.md` files included",  # R28, E35 (A2)
                "A file outside its agent's role broke that agent's rules",  # R16, R28, E22 (A2)
                "`--allow-mixed`",  # R16, E22
                "~/.claude/bin/git-fold-fixups <slug> --show",  # R17
                "never use `--no-verify`",  # R18, E12
                "the guard still denies it",  # R18, E10
                # followups-guard-tidy R13, R7
                "no tag is in the way of `sdlc/<slug>/raw`",
                "If it prints `refs/tags/sdlc`, stop and show me",
                "`.sdlc/test-paths` (used as written)",
                # followups-guard-tidy A3 (R7): only Markdown under the top-level docs/ is exempt
                "never a Markdown (`.md`) file under the top-level `docs/` folder other than `docs/specs/`",
        ):
            self.assertIn(phrase, commits)
        for gone in ("letters, digits, `.`, `_` and `-`, stop and ask me for one",  # A2: replaced
                     "lists exactly the files the agent's report lists",
                     "Commit it as one fixup only if I say so"):
            self.assertNotIn(gone, commits)
        found = lookup_commands()
        self.assertEqual(found, [LOOKUP], "PIPELINE.md must give the lookup command (R14) exactly once, on one line")
        self.assertIn(LOOKUP, commits)
        self.assertIn("### Feature pipeline", lines)
        self.assertLess(lines.index("### Commits"), lines.index("### Feature pipeline"),
                        "'### Commits' must come before '### Feature pipeline'")

    def test_feature_pipeline_commit_points(self):  # Covers: R10, R11, R13, R19, R21, R28, E3, E7, E9, E36
        feature = section(read("PIPELINE.md"), "### Feature pipeline")
        self.assertAfter(feature, "commit `spec: <feature-slug>`", "GATE 2")  # R10
        self.assertAfter(feature, "then commit `tests: <feature-slug>`", "fail for the right reason")  # R10, E7
        self.assertIn("commit `feat: <feature-slug>`", feature)  # R10
        self.assertIn("with no file in both", feature)  # R11, E3
        self.assertIn("every test-writer file in the tests role and no implementer file in the spec or tests role",
                      feature)  # R11, R28, E36 (A2)
        self.assertBefore(feature, "`git status --porcelain --untracked-files=all` prints nothing",
                          "- sdlc-reviewer:")  # R19
        self.assertIn("a fixup of `feat: <feature-slug>`", feature)  # R13
        self.assertBefore(feature, "commit `docs: <feature-slug>`", "GATE 3")  # R10
        self.assertAfter(feature, "`git log --oneline <base>..HEAD`", "GATE 3")  # R21
        self.assertIn("outside the repository", feature)  # R21, E9
        self.assertIn("each fixup folds into its own stage", feature)  # R21

    # Covers: R19, R20, R29, E20, E21, E31, E32, E33, E34, E38, E43; followups-guard-tidy R13, E18
    def test_bug_pipeline_commit_points(self):
        bug = section(read("PIPELINE.md"), "### Bug pipeline")
        for phrase in ("siblings, hand-over", "`tests: <slug>` once step 4 is done",
                       "`fix: <slug>` once step 6 is done",
                       "(the code files from steps 4 to 6)",  # R20, E32, E38 (A2)
                       "(the tests files changed so far)",  # R20, E33 (A2)
                       "`<stem>-fix`, `<stem>-fix-2`",  # R29, E31 (A2)
                       # followups-guard-tidy R13 (replaces "the tag `sdlc/<candidate>/raw` does not exist")
                       "for which the tag check of the slug rule (with `<candidate>` for `<slug>`) prints nothing",
                       "If the tag check prints `refs/tags/sdlc`, stop and show me",  # followups-guard-tidy E18
                       "no subject `<project-prefix><prefix>: <candidate>`",  # R29, E31 (A2)
                       "A change to a file that is already in a commit is a fixup of that commit's role",  # E32 (A2)
                       "If no step-4 file is a tests file, stop and show me",  # E34 (A2)
                       "A spec file changed by the debugger: stop and show me",  # R20 (A2)
                       "my go-ahead at a step gate", "or from the step-8 hand-over",
                       "lists each file once, under the last step that changed it",  # E20, E43 (A3)
                       "the role still comes from the path",  # E43 (A3)
                       "on a clean tree as in feature step 5",
                       "test files of `tests: <slug>`", "the tidy as in feature step 8"):
            self.assertIn(phrase, bug)
        self.assertNotIn("siblings, commit", bug)
        self.assertNotIn("`*.md` and files under `docs/`", bug)  # A2: roles by path instead
        self.assertNotIn("the step-5 files that are not documentation", bug)  # A2
        self.assertNotIn("A file in both hand-over lists", bug)  # A3: each file is listed once
        # followups-guard-tidy R13: the tag check replaces the single rev-parse
        self.assertNotIn("`git rev-parse -q --verify refs/tags/sdlc/<candidate>/raw` fails", bug)

    def test_throughout_names_an_agent_commit(self):  # Covers: R21, E6
        self.assertIn("or an agent committed", section(read("PIPELINE.md"), "### Throughout"))


class Readme(unittest.TestCase):
    # Covers: R22, R27, E42 (A2, A3, G3); followups-guard-tidy R12 (A1, A2, A3: changed)
    def test_readme_describes_commit_ownership(self):
        text = read("README.md")
        hooks = section(text, "## Hooks and run log")
        for phrase in ("every sdlc agent except sdlc-api-contract", "git rebase", "--show",
                       "These are strict word rules, not a shell parser",  # A3
                       "`git stash push`, `git commit-graph`",  # A3
                       # followups-guard-tidy R12: the guard bullet
                       "the implementer may edit `docs/testing/*.md`",
                       "every edit by the implementer is denied",
                       "guard error",
                       # followups-guard-tidy A1 (R2)
                       "They read the command twice",
                       # followups-guard-tidy A2 (R3: K6 stays)
                       "a test run whose path or argument holds the word `push` or `commit`",
                       # followups-guard-tidy A3 (R4, R7)
                       "plain `--show` run of the installed script",
                       "never match a Markdown (`.md`) file under the top-level `docs/` folder"):
            self.assertIn(phrase, hooks)
        for gone in ("A test command such as `pytest tests/push/` passes",  # followups-guard-tidy A2: K6 reverted
                     "a word that may run git"):  # followups-guard-tidy A2: no git/gh condition any more
            self.assertNotIn(gone, hooks)
        # followups-guard-tidy R12: the "Rules that must hold are hooks" row
        self.assertIn("It fails closed: a call it cannot check is denied.", section(text, "## Design rules"))
        rules = section(text, "## Design rules")
        for phrase in ("The agents never commit", "`feat: <slug>`", "`fix: <slug>`", "`git commit --fixup`",
                       "a commit by any agent other than the one-off setup agent"):
            self.assertIn(phrase, rules)
        agents = section(text, "## The agents")
        self.assertIn("siblings, hand-over", agents)
        self.assertNotIn("siblings, commit", agents)
        self.assertNotIn("until the agents stop committing", text)  # K1 removed
        limits = section(text, "## What it does not do yet")
        for phrase in ("The rules for `push` and `commit` are word matches",  # A3
                       "an alias (`git ci`)",  # A3
                       "because the word is not whole in the command text",  # G3
                       "brace expansion",  # G3
                       "Quotes and backslashes that only wrap a whole word do not help, nor do git's own options",  # G3
                       "Over-blocking is the other side of this",  # G3
                       "commit message that mentions pull (rule 4)",  # G3
                       "not from a `-C` path",  # A3, E42
                       KNOWN_ISSUES_LINK,  # G3
                       # followups-guard-tidy R12: the new limits bullet
                       "A backslash-newline or `$'…'`/`$\"…\"` inside the word is caught",
                       "Rule 1 catches `gh pr new` and every `gh api … pulls` call",
                       "`gh pr list --search new`",
                       "[docs/specs/followups-guard-tidy.md](docs/specs/followups-guard-tidy.md)",
                       # followups-guard-tidy A1 (R2, finding 11)
                       "it also reads the text with every newline kept",
                       "`gh repo sync`, `gh pr reopen`",
                       # followups-guard-tidy A2 (R3: the bare word, K6 stays)
                       "is denied, whether or not it runs git",
                       "`pre-commit run`",
                       # guard/commit-word: a word after . / or - does not count
                       "A word right after `.`, `/` or `-` does not count, except after `git-`",
                       "`sed -n 10,20p`, `sort` without `-o`",
                       # followups-guard-tidy A3 (R2 comment gap, R4)
                       "Still missed: a word split by a real continuation right after such a comment",
                       "The `--show` exception accepts only `git-fold-fixups`, `~/.claude/bin/git-fold-fixups`"):
            self.assertIn(phrase, limits)
        for gone in ("Quoted values, git's own options and line continuations do not help",  # G3: false, see K2, K3
                     "it has no section titled",  # G3
                     "`git --no-pager commit`",  # A2: now caught, so no longer a limit
                     "The rules that deny `git push` and `git commit` match `git`",  # A3: the A2 bullet is replaced
                     "with quoted values",  # A3
                     "Rule 1 does not catch `gh pr new`",  # followups-guard-tidy R12: now caught
                     "(or any `$` or backtick), so `docker push`",  # followups-guard-tidy A1: more signs now
                     "count only when the command also has",  # followups-guard-tidy A2: the bare word again
                     "so a backslash that ends a comment cannot hide the next line",  # followups-guard-tidy A3: overclaim
                     "(the `--show` exception trusts the name)"):  # followups-guard-tidy A3: exact paths now
            self.assertNotIn(gone, limits)
        self.assertNotIn("Known issues in `git-fold-fixups`", text)  # followups-guard-tidy R12: the bullet is removed

    def test_readme_lists_the_remaining_limits(self):  # Covers: R12 (followups-guard-tidy A1; A3: changed)
        limits = section(read("README.md"), "## What it does not do yet")
        for phrase in ("rule 3 covers only the edit tools, not writes through Bash",
                       "`.sdlc/test-paths` itself is not a test path",
                       "a graphical helper may still show a dialog during the check",
                       "does not pass the guard's `--show` exception",
                       "without resolving symlinks"):  # A3
            self.assertIn(phrase, limits)

    def test_readme_says_agents_do_not_work_around_a_denial(self):  # Covers: R26, E24 (A1, A3 text, G3)
        limits = section(read("README.md"), "## What it does not do yet")
        self.assertIn(README_A1, limits)
        anchor = "stops if an agent committed anyway."
        self.assertIn(anchor, limits)
        self.assertGreater(limits.index(README_A1), limits.index(anchor),
                           f"README_A1 must come after {anchor!r}")
        self.assertIn(KNOWN_ISSUES_LINK, limits)  # G3
        self.assertLess(limits.index(README_A1), limits.index(KNOWN_ISSUES_LINK),
                        "README_A1 must come before the Known-issues link")


def run_lookup(repo, subject):
    """Runs PIPELINE.md's lookup command (R14) for <subject> in the repo; returns the hashes it prints."""
    found = lookup_commands()
    if len(found) != 1:
        raise AssertionError("lookup command not found in PIPELINE.md" if not found
                             else f"{len(found)} lookup commands in PIPELINE.md, expected one")
    template = found[0]
    placeholder = "<project-prefix><prefix>: <slug>"  # docs/commit-prefix: a project prefix before the stage
    if "<base>" not in template or placeholder not in template:
        raise AssertionError(f"the lookup command has no <base> or {placeholder} placeholder: {template!r}")
    command = template.replace("<base>", "main").replace(placeholder, subject)
    out = subprocess.run(["/bin/sh", "-c", command], cwd=repo.dir, capture_output=True, text=True, env=ENV,
                         timeout=60)
    if out.returncode != 0:
        raise AssertionError(f"the lookup command failed ({out.returncode}): {out.stderr}")
    return out.stdout.split()


class Lookup(unittest.TestCase):
    def test_documented_lookup_finds_exactly_the_stage_commit(self):  # Covers: R14, E4
        with TidyRepo() as repo:
            repo.commit({"docs/specs/x.md": "spec\n"}, "spec: x")
            tests = repo.commit({"tests/test_x.py": "test\n"}, "tests: x")
            repo.commit({"x.py": "impl\n"}, "feat: x-more\n\ntests: x")  # a body line equal to the subject
            self.assertEqual(run_lookup(repo, "tests: x"), [tests])
            repo.fixup(tests, {"tests/test_x.py": "test v2\n"})  # subject "fixup! tests: x"
            self.assertEqual(run_lookup(repo, "tests: x"), [tests])
            self.assertEqual(run_lookup(repo, "docs: x"), [])  # E4: none
            second = repo.commit({"tests/test_y.py": "test\n"}, "tests: x")
            self.assertEqual(sorted(run_lookup(repo, "tests: x")), sorted([tests, second]))  # E4: more than one

    def test_documented_lookup_with_a_project_prefix(self):  # docs/commit-prefix
        with TidyRepo() as repo:
            spec = repo.commit({"docs/specs/x.md": "spec\n"}, "M2: spec: x")
            repo.fixup(spec, {"docs/specs/x.md": "spec v2\n"})  # subject "fixup! M2: spec: x"
            self.assertEqual(run_lookup(repo, "M2: spec: x"), [spec])
            self.assertEqual(run_lookup(repo, "spec: x"), [])  # the prefix is part of the exact subject


class ClashCheck(unittest.TestCase):
    def test_documented_check_finds_every_clash(self):  # Covers: R13, E18 (followups-guard-tidy)
        text = read("PIPELINE.md")
        found = CLASH_CHECK_RE.findall(text)
        self.assertEqual(found, [CLASH_CHECK], "PIPELINE.md must give the tag check exactly once, on one line")
        self.assertIn(CLASH_CHECK, section(text, "### Commits"))
        command = found[0].replace("<slug>", "x")
        # (tag, whether git-fold-fixups refuses the slug x: M9 for sdlc/x/raw, M29 for the others)
        cases = ((None, False), ("sdlc", True), ("sdlc/x", True), ("sdlc/x/raw", True), ("sdlc/x/raw/old", True),
                 ("sdlc/y/raw", False), ("sdlc/x/rawx", False), ("sdlcx", False), ("sdlc/x.y/raw", False),
                 ("sdlc/xx/raw", False))
        for tag, clash in cases:
            with self.subTest(tag=tag), TidyRepo() as repo:
                standard(repo)
                if tag:
                    repo.git("tag", tag, "main")
                out = subprocess.run(["/bin/sh", "-c", command], cwd=repo.dir, capture_output=True, text=True, env=ENV,
                                     timeout=60)
                self.assertEqual(out.returncode, 0, out.stderr)
                printed = out.stdout.split()
                self.assertEqual(printed, ["refs/tags/" + tag] if clash else [], out.stdout)
                tidy = repo.tidy("x", "--no-tests")
                if clash:
                    self.assertEqual(tidy.returncode, 1, tidy.stdout + tidy.stderr)
                    self.assertTrue(tidy.stderr.startswith("git-fold-fixups: refused: "), tidy.stderr)
                    self.assertTrue("already exists" in tidy.stderr or "cannot be created" in tidy.stderr, tidy.stderr)
                else:
                    self.assertEqual(tidy.returncode, 0, tidy.stdout + tidy.stderr)
                    self.assertTrue(repo.tag_exists("sdlc/x/raw"))


class FixedSubjects(unittest.TestCase):
    """R24: git-fold-fixups, unchanged, folds `git commit --fixup=<hash>` of the fixed-subject stage commits."""

    def subjects(self, repo):
        return repo.git("log", "--format=%s", "main..HEAD", "--").splitlines()

    def test_tidy_folds_fixups_of_the_feature_subjects(self):  # Covers: R24, R9
        with TidyRepo() as repo:
            spec = repo.commit({"docs/specs/x.md": "spec v1\n"}, "spec: x")
            tests = repo.commit({"tests/test_x.py": "test v1\n"}, "tests: x")
            feat = repo.commit({"x.py": "impl v1\n"}, "feat: x")
            repo.commit({"README.md": "readme v1\n"}, "docs: x")
            repo.fixup(spec, {"docs/specs/x.md": "spec v2\n"})
            repo.fixup(tests, {"tests/test_x.py": "test v2\n"})
            repo.fixup(feat, {"x.py": "impl v2\n"})
            out = repo.tidy("x")
            self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
            self.assertIn("7 commits → 4", out.stdout)
            self.assertEqual(self.subjects(repo), ["docs: x", "feat: x", "tests: x", "spec: x"])
            self.assertEqual(repo.tree("HEAD"), repo.tree("refs/tags/sdlc/x/raw"))

    def test_tidy_folds_fixups_of_the_bug_subjects(self):  # Covers: R24, R20
        with TidyRepo() as repo:
            tests = repo.commit({"tests/test_bug.py": "test v1\n"}, "tests: bug-1")
            fix = repo.commit({"app.py": "fix v1\n"}, "fix: bug-1")
            repo.commit({"README.md": "readme v1\n"}, "docs: bug-1")
            repo.fixup(tests, {"tests/test_bug.py": "test v2\n"})
            repo.fixup(fix, {"app.py": "fix v2\n"})
            out = repo.tidy("bug-1")
            self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
            self.assertIn("5 commits → 3", out.stdout)
            self.assertEqual(self.subjects(repo), ["docs: bug-1", "fix: bug-1", "tests: bug-1"])
            self.assertEqual(repo.tree("HEAD"), repo.tree("refs/tags/sdlc/bug-1/raw"))


if __name__ == "__main__":
    unittest.main()

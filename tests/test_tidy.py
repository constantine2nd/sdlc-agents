"""Tests for bin/sdlc-tidy (spec: docs/specs/tidy-history.md). Run: python3 -m unittest discover -s tests

The script is a black box: every test runs it as a subprocess in a throwaway repository. No test needs network
access, a global git identity, or any global or system git config (R25).
"""
import os
import re
import shlex
import signal
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TIDY = os.path.join(ROOT, "bin", "sdlc-tidy")
PREFIX = "sdlc-tidy: refused: "
PROGRESS = "sdlc-tidy: running tests: "
INTERRUPTED = "sdlc-tidy: interrupted; nothing was changed"
TAG = "sdlc/x/raw"

# R3 (A3): the repository-location variables. Only the M28 test sets them, on purpose.
REPO_LOCATION_VARS = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY",
                      "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_NAMESPACE", "GIT_SHALLOW_FILE", "GIT_GRAFT_FILE",
                      "GIT_IMPLICIT_WORK_TREE")

# R25: no global or system git config, and nothing from the caller's GIT_* environment (which includes every
# R3 repository-location variable).
ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k not in REPO_LOCATION_VARS}
ENV.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")


class TidyRepo:
    """A throwaway repo: a base commit on <branch>, then (unless feature is None) the branch feature/x."""

    def __init__(self, branch="main", test_cmd="true", base_files=None, feature="feature/x"):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = os.path.realpath(self._tmp.name)
        self.dir = os.path.join(self.tmp, "repo")
        self.tmpdir = os.path.join(self.tmp, "tmpdir")  # TMPDIR for the script: its temporary folders land here
        os.makedirs(self.tmpdir)
        self._n = 0
        subprocess.run(["git", "init", "-q", "-b", branch, self.dir], env=ENV, check=True, capture_output=True)
        self.git("config", "user.name", "Tidy Test")
        self.git("config", "user.email", "tidy@example.com")
        self.git("config", "commit.gpgsign", "false")
        files = {"base.txt": "base\n"}
        if test_cmd is not None:
            files[".sdlc/test-cmd"] = test_cmd + "\n"
        files.update(base_files or {})
        self.commit(files, "Base")
        if feature:
            self.git("checkout", "-q", "-b", feature)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._tmp.cleanup()

    # git
    def git_run(self, *args, env=None, input=None):
        return subprocess.run(["git", "-C", self.dir, *args], capture_output=True, text=True, input=input,
                              env=dict(ENV, **(env or {})), timeout=60)

    def git(self, *args, env=None, input=None):
        out = self.git_run(*args, env=env, input=input)
        if out.returncode != 0:
            raise AssertionError(f"git {' '.join(args)} failed ({out.returncode}): {out.stderr}")
        return out.stdout.rstrip("\n")

    def write(self, files):
        for path, content in files.items():
            full = os.path.join(self.dir, path)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "w", encoding="utf-8", newline="") as f:
                f.write(content)

    def _dates(self):
        self._n += 1
        stamp = f"@{1767225600 + self._n * 3600} +0100"
        return {"GIT_AUTHOR_DATE": stamp, "GIT_COMMITTER_DATE": stamp}

    def commit(self, files, message, author=None):
        self.write(files)
        if files:
            self.git("add", "-A", "--", *files)
        args = ["commit", "-q", "-m", message] + (["--author", author] if author else [])
        if not files:
            args.append("--allow-empty")
        self.git(*args, env=self._dates())
        return self.sha("HEAD")

    def fixup(self, target, files):
        self.write(files)
        self.git("add", "-A", "--", *files)
        self.git("commit", "-q", f"--fixup={target}", env=self._dates())
        return self.sha("HEAD")

    def sha(self, rev):
        return self.git("rev-parse", "--verify", "-q", rev)

    def short(self, rev):
        return self.git("rev-parse", "--short", rev)

    def commits(self, rng):
        return self.git("rev-list", "--reverse", rng).split()

    def message(self, sha):
        return self.git("log", "-1", "--format=%B", sha)

    def author(self, sha):
        return self.git("log", "-1", "--format=%an <%ae> %ad", sha)

    def tree(self, rev):
        return self.git("rev-parse", rev + "^{tree}")

    def show(self, sha, path):
        return self.git_run("show", f"{sha}:{path}").stdout

    def merge_base(self, base="main"):
        return self.git("merge-base", "HEAD", base)

    def tag_exists(self, name=TAG):
        return self.git_run("rev-parse", "-q", "--verify", "refs/tags/" + name).returncode == 0

    def worktrees(self):
        return sum(1 for l in self.git("worktree", "list", "--porcelain").splitlines() if l.startswith("worktree "))

    def leftover_temp_dirs(self):
        return [n for n in os.listdir(self.tmpdir) if n.startswith("sdlc-tidy-")]

    # state
    def settle(self):
        """Make the index stat data stable (no racily clean entries), so that reading it does not rewrite it."""
        past = time.time() - 10
        for path in set(self.git("ls-files").splitlines()):
            full = os.path.join(self.dir, path)
            if os.path.lexists(full):
                os.utime(full, (past, past))
        self.git_run("update-index", "-q", "--refresh")
        self.git_run("status", "--porcelain")

    def snapshot(self):
        index = os.path.join(self.dir, self.git("rev-parse", "--git-path", "index"))
        with open(index, "rb") as f:
            index_bytes = f.read()
        return (self.git("for-each-ref", "--format=%(refname) %(objectname)"),
                self.git_run("symbolic-ref", "-q", "HEAD").stdout,
                self.git("rev-parse", "HEAD"),
                self.git("status", "--porcelain", "--untracked-files=all"),
                self.git("worktree", "list", "--porcelain"),
                index_bytes)

    def before(self):
        self.settle()
        return self.snapshot()

    # the script
    def tidy(self, *args, env=None, timeout=120, **kw):
        return subprocess.run([sys.executable, TIDY, *args], cwd=self.dir, capture_output=True, encoding="utf-8",
                              errors="replace", env=dict(ENV, TMPDIR=self.tmpdir, **(env or {})), timeout=timeout,
                              **kw)


def standard(repo, fixups=True):
    """The standard feature branch: four stage commits, then a fixup of the spec, tests and implementation."""
    c = {}
    c["A"] = repo.commit({"docs/specs/x.md": "spec v1\n"}, "Add spec for x\n\nCovers R1 and E1.",
                         author="Spec Writer <spec@example.com>")
    c["B"] = repo.commit({"tests/test_x.py": "test v1\n"}, "Add tests for x", author="Test Writer <tw@example.com>")
    c["C"] = repo.commit({"x.py": "impl v1\n"}, "Implement x\n\nStep 1 of 1.", author="Implementer <im@example.com>")
    c["D"] = repo.commit({"README.md": "readme v1\n"}, "Document x", author="Doc Writer <dw@example.com>")
    if fixups:
        c["FA"] = repo.fixup(c["A"], {"docs/specs/x.md": "spec v2\n"})
        c["FB"] = repo.fixup(c["B"], {"tests/test_x.py": "test v2\n"})
        c["FC"] = repo.fixup(c["C"], {"x.py": "impl v2\n"})
    return c


def lines_of(text):
    return text.splitlines()


def graph_lines(stdout):
    """The graph block: from the line after the header's blank line up to the next blank line."""
    lines = stdout.splitlines()
    end = lines.index("", 2)
    return lines[2:end]


def fold_lines(stdout, header):
    lines = stdout.splitlines()
    i = lines.index(header)
    out = []
    for line in lines[i + 1:]:
        if not line.startswith("    "):
            break
        out.append(line)
    return out


SUMMARY_FOLD_HEADER = "  fold map (tidy ← original + fixups):"
PREVIEW_FOLD_HEADER = "  fold map (original + fixups, to be folded):"


class TidyCase(unittest.TestCase):
    def assertRefused(self, out, phrase, repo=None, before=None, tag_made=False):
        """The checks every refusal must pass (test plan). Returns the refusal's lines (first line + details)."""
        self.assertEqual(out.returncode, 1, f"stdout:\n{out.stdout}\nstderr:\n{out.stderr}")
        lines = [l for l in out.stderr.splitlines() if not l.startswith(PROGRESS)]
        self.assertTrue(lines and lines[0].startswith(PREFIX), out.stderr)
        self.assertIn(phrase, lines[0])
        self.assertEqual(out.stdout, "")
        for detail in lines[1:]:
            self.assertTrue(detail.startswith("  "), f"detail line not indented two spaces: {detail!r}")
        if repo is not None:
            if before is not None:
                self.assertEqual(repo.snapshot(), before)
            self.assertEqual(repo.worktrees(), 1)
            self.assertEqual(repo.leftover_temp_dirs(), [])
            if not tag_made:
                self.assertFalse(repo.tag_exists())
        return lines

    def assertTidied(self, out):
        self.assertEqual(out.returncode, 0, f"stdout:\n{out.stdout}\nstderr:\n{out.stderr}")
        return out

    def assertNothingToTidy(self, out, repo, base="main"):
        self.assertEqual(out.returncode, 0, out.stderr)
        base_short = repo.short(repo.merge_base(base))
        branch = repo.git("rev-parse", "--abbrev-ref", "HEAD")
        self.assertIn(f"sdlc-tidy: nothing to tidy on {branch} (no fixup! commits after {base_short})",
                      out.stdout.splitlines())


class Usage(TidyCase):
    def test_missing_slug_or_bad_flags_exit_2(self):  # Covers: R1
        with TidyRepo() as repo:
            standard(repo)
            before = repo.before()
            for args in ([], ["x", "--test-cmd", "true", "--no-tests"], ["x", "--timeout", "0"],
                         ["x", "--timeout=-5"], ["x", "--timeout", "abc"], ["x", "--timeout", "1.5"],
                         ["x", "--bogus"], ["x", "--sh"], ["x", "--allow"]):
                with self.subTest(args=args):
                    out = repo.tidy(*args)
                    self.assertEqual(out.returncode, 2, out.stderr)
                    self.assertIn("usage: sdlc-tidy", out.stderr)
                    self.assertNotIn("preview for", out.stdout)  # --sh is not taken for --show
            self.assertEqual(repo.snapshot(), before)
            self.assertFalse(repo.tag_exists())

    def test_script_is_an_executable_python3_script(self):  # Covers: R1
        self.assertTrue(os.path.isfile(TIDY), TIDY)
        self.assertTrue(os.stat(TIDY).st_mode & 0o111, "bin/sdlc-tidy is not executable")
        with open(TIDY, encoding="utf-8") as f:
            self.assertEqual(f.readline().rstrip("\n"), "#!/usr/bin/env python3")

    def test_invalid_slug_is_refused(self):  # Covers: R2, E16
        with TidyRepo() as repo:
            standard(repo)
            before = repo.before()
            for slug in ("a/b", "a b", "a..b", "x.lock"):
                with self.subTest(slug=slug):
                    out = repo.tidy(slug, "--no-tests")
                    self.assertRefused(out, "is not a valid slug", repo, before)
                    self.assertEqual(repo.git("tag", "-l"), "")
            # A1 (E16): a slug starting with "-". `sdlc-tidy -- --show` is a real run that looks like a --show run.
            for args in (["--", "--show"], ["--", "-x"]):
                with self.subTest(args=args):
                    out = repo.tidy(*args)
                    self.assertRefused(out, "is not a valid slug", repo, before)
                    self.assertFalse(repo.tag_exists("sdlc/--show/raw"))
                    self.assertFalse(repo.tag_exists("sdlc/-x/raw"))
                    self.assertEqual(repo.git("tag", "-l"), "")


class Prechecks(TidyCase):
    def test_outside_a_git_repo_is_refused(self):  # Covers: R3
        with tempfile.TemporaryDirectory() as tmp:
            tmp = os.path.realpath(tmp)
            env = dict(ENV, GIT_CEILING_DIRECTORIES=os.path.dirname(tmp), TMPDIR=tmp)
            out = subprocess.run([sys.executable, TIDY, "x", "--no-tests"], cwd=tmp, capture_output=True,
                                 encoding="utf-8", env=env, timeout=60)
            self.assertRefused(out, "not inside a git work tree")

    def test_on_main_or_master_is_refused(self):  # Covers: R3, E1
        for branch in ("main", "master"):
            with self.subTest(branch=branch), TidyRepo(branch=branch, feature=None) as repo:
                a = repo.commit({"x.py": "v1\n"}, "Implement x")
                repo.fixup(a, {"x.py": "v2\n"})
                before = repo.before()
                self.assertRefused(repo.tidy("x", "--no-tests"), "only tidies a feature branch", repo, before)

    def test_detached_head_is_refused(self):  # Covers: R3, E3
        with TidyRepo() as repo:
            standard(repo)
            repo.git("checkout", "-q", "--detach")
            before = repo.before()
            self.assertRefused(repo.tidy("x", "--no-tests"), "HEAD is detached", repo, before)

    def _diverge_base_txt(self, repo):
        """A change to base.txt on main and a different one on the feature branch."""
        repo.git("checkout", "-q", "main")
        repo.commit({"base.txt": "main change\n"}, "Change base on main")
        repo.git("checkout", "-q", "feature/x")
        repo.commit({"base.txt": "feature change\n"}, "Change base on the branch")

    def test_operation_in_progress_is_refused(self):  # Covers: R3, E3 (M4 before M3 and before the clean-tree check)
        cases = ["merge", "rebase", "cherry-pick", "revert", "bisect"]
        for kind in cases:
            with self.subTest(kind=kind), TidyRepo() as repo:
                standard(repo)
                if kind == "merge":  # a conflicted merge: the tree is dirty, yet M4 is reported
                    self._diverge_base_txt(repo)
                    self.assertNotEqual(repo.git_run("merge", "-q", "main").returncode, 0)
                    marker = "MERGE_HEAD"
                elif kind == "rebase":  # a stopped rebase: HEAD is detached, yet M4 is reported
                    out = repo.git_run("rebase", "-i", "main", env={"GIT_SEQUENCE_EDITOR": "sed -i 1s/^pick/edit/"})
                    self.assertEqual(out.returncode, 0, out.stderr)
                    marker = "rebase-merge"
                elif kind == "cherry-pick":
                    self._diverge_base_txt(repo)
                    self.assertNotEqual(repo.git_run("cherry-pick", "main").returncode, 0)
                    marker = "CHERRY_PICK_HEAD"
                elif kind == "revert":
                    v1 = repo.commit({"base.txt": "v1\n"}, "Base v1")
                    repo.commit({"base.txt": "v2\n"}, "Base v2")
                    self.assertNotEqual(repo.git_run("revert", "--no-edit", v1).returncode, 0)
                    marker = "REVERT_HEAD"
                else:
                    repo.git("bisect", "start")
                    marker = "BISECT_LOG"
                path = os.path.join(repo.dir, repo.git("rev-parse", "--git-path", marker))
                self.assertTrue(os.path.exists(path), f"fixture: {marker} missing")
                before = repo.before()
                self.assertRefused(repo.tidy("x", "--no-tests"), "is in progress", repo, before)

    def test_base_defaults_to_main_then_master_and_base_flag_overrides(self):  # Covers: R3
        with self.subTest("master only"), TidyRepo(branch="master") as repo:
            standard(repo)
            head = repo.sha("HEAD")
            self.assertTidied(repo.tidy("x"))
            self.assertEqual(len(repo.commits("master..feature/x")), 4)
            self.assertEqual(repo.sha("refs/tags/" + TAG), head)
        with self.subTest("neither main nor master"), TidyRepo(branch="trunk") as repo:
            standard(repo)
            before = repo.before()
            self.assertRefused(repo.tidy("x"), "no base", repo, before)
        with self.subTest("--base overrides: trunk"), TidyRepo(branch="trunk") as repo:
            standard(repo)
            self.assertTidied(repo.tidy("x", "--base", "trunk"))
            self.assertEqual(len(repo.commits("trunk..feature/x")), 4)
        with self.subTest("--base overrides main"), TidyRepo() as repo:
            c = standard(repo)
            repo.git("branch", "release", c["A"])  # the spec commit is now below the base: its fixup has no target
            before = repo.before()
            self.assertRefused(repo.tidy("x", "--base", "release"), "no earlier commit", repo, before)
        with self.subTest("--base is not a commit"), TidyRepo() as repo:
            standard(repo)
            before = repo.before()
            self.assertRefused(repo.tidy("x", "--base", "nope"), "is not a commit", repo, before)
        with self.subTest("--base has no common history"), TidyRepo() as repo:
            standard(repo)
            empty_tree = repo.git("hash-object", "-t", "tree", "--stdin", input="")
            orphan = repo.git("commit-tree", empty_tree, "-m", "orphan", env=repo._dates())
            repo.git("branch", "other", orphan)
            before = repo.before()
            self.assertRefused(repo.tidy("x", "--base", "other"), "no common history", repo, before)

    def test_nothing_to_tidy_exits_0_and_creates_no_tag(self):  # Covers: R4, E5
        with self.subTest("no fixups"), TidyRepo() as repo:
            standard(repo, fixups=False)
            before = repo.before()
            out = repo.tidy("x")
            self.assertNothingToTidy(out, repo)
            self.assertEqual(repo.snapshot(), before)
            self.assertFalse(repo.tag_exists())
        with self.subTest("empty range"), TidyRepo() as repo:
            before = repo.before()
            out = repo.tidy("x")
            self.assertNothingToTidy(out, repo)
            self.assertEqual(repo.snapshot(), before)
            self.assertFalse(repo.tag_exists())

    def test_nothing_to_tidy_notes_squash_and_amend(self):  # Covers: R4, E26
        note = "  note: 2 squash!/amend! commits are not folded; sdlc-tidy folds only fixup! commits"
        with TidyRepo() as repo:
            c = standard(repo, fixups=False)
            repo.write({"x.py": "impl v2\n"})
            repo.git("add", "x.py")
            repo.git("commit", "-q", f"--squash={c['C']}", "-m", "more", env=repo._dates())
            repo.write({"tests/test_x.py": "test v2\n"})
            repo.git("add", "tests/test_x.py")
            repo.git("commit", "-q", f"--fixup=amend:{c['B']}", env=dict(repo._dates(), GIT_EDITOR=":"))
            base = repo.short(repo.merge_base())
            n1 = f"sdlc-tidy: nothing to tidy on feature/x (no fixup! commits after {base})"
            before = repo.before()
            for args in (["x"], ["x", "--show"]):
                with self.subTest(args=args):
                    out = repo.tidy(*args)
                    self.assertEqual(out.returncode, 0, out.stderr)
                    self.assertEqual(out.stdout.splitlines(), [n1, note])
                    self.assertEqual(repo.snapshot(), before)
                    self.assertFalse(repo.tag_exists())
        with self.subTest("no squash!/amend! commits: no note"), TidyRepo() as repo:
            standard(repo, fixups=False)
            base = repo.short(repo.merge_base())
            for args in (["x"], ["x", "--show"]):
                out = repo.tidy(*args)
                self.assertEqual(out.returncode, 0, out.stderr)
                self.assertEqual(out.stdout.splitlines(),
                                 [f"sdlc-tidy: nothing to tidy on feature/x (no fixup! commits after {base})"])

    def test_rerun_after_success_says_nothing_to_tidy(self):  # Covers: R4, R5, E5
        with TidyRepo() as repo:
            standard(repo)
            self.assertTidied(repo.tidy("x"))
            tag = repo.sha("refs/tags/" + TAG)
            before = repo.before()
            out = repo.tidy("x")
            self.assertNothingToTidy(out, repo)
            self.assertNotIn("refused", out.stderr)
            self.assertEqual(repo.snapshot(), before)
            self.assertEqual(repo.sha("refs/tags/" + TAG), tag)

    def test_existing_tag_is_refused_and_kept(self):  # Covers: R5, E4, R17
        with TidyRepo() as repo:
            standard(repo)
            repo.git("tag", TAG, "main")
            kept = repo.sha("refs/tags/" + TAG)
            before = repo.before()
            self.assertRefused(repo.tidy("x"), "already exists", repo, before, tag_made=True)
            self.assertEqual(repo.sha("refs/tags/" + TAG), kept)

    def test_repository_location_variables_are_refused(self):  # Covers: R3, R16, E32
        cases = (("GIT_DIR", "{repo}/.git"), ("GIT_WORK_TREE", "{repo}"), ("GIT_INDEX_FILE", "{repo}/.git/index"),
                 ("GIT_COMMON_DIR", "{repo}/.git"), ("GIT_NAMESPACE", "x"), ("GIT_DIR", ""))
        for name, value in cases:
            for mode in (["x", "--no-tests"], ["x", "--show"]):
                with self.subTest(variable=name, value=value, args=mode), TidyRepo() as repo:
                    standard(repo)
                    raw = repo.sha("HEAD")
                    before = repo.before()
                    out = repo.tidy(*mode, env={name: value.format(repo=repo.dir)})
                    lines = self.assertRefused(out, "the environment sets", repo, before)
                    self.assertIn(name, lines[0])
                    self.assertEqual(repo.sha("refs/heads/feature/x"), raw)  # the real branch did not move

    def test_default_base_is_the_branch_not_a_same_named_tag(self):  # Covers: R3, R28, E35
        with self.subTest("a tag named main"), TidyRepo() as repo:
            standard(repo)
            raw = repo.sha("HEAD")
            empty_tree = repo.git("hash-object", "-t", "tree", "--stdin", input="")
            orphan = repo.git("commit-tree", empty_tree, "-m", "orphan", env=repo._dates())
            repo.git("tag", "main", orphan)  # "main" is now ambiguous; a short name would pick the tag
            out = self.assertTidied(repo.tidy("x"))
            self.assertIn("  7 commits → 4", out.stdout.splitlines())
            self.assertEqual(len(repo.commits("refs/heads/main..refs/heads/feature/x")), 4)
            self.assertEqual(repo.sha("refs/tags/" + TAG), raw)
        with self.subTest("an orphan feature branch"), TidyRepo() as repo:
            empty_tree = repo.git("hash-object", "-t", "tree", "--stdin", input="")
            orphan = repo.git("commit-tree", empty_tree, "-m", "orphan", env=repo._dates())
            repo.git("checkout", "-q", "-B", "feature/x", orphan)
            before = repo.before()
            lines = self.assertRefused(repo.tidy("x", "--no-tests"), "no common history", repo, before)
            self.assertTrue(lines[0].startswith(PREFIX + "refs/heads/main and "), lines[0])

    def test_tag_name_clash_is_refused_before_any_work(self):  # Covers: R5, R19, E33
        for clash in ("sdlc", "sdlc/x", "sdlc/x/raw/old"):
            with self.subTest(clash=clash), TidyRepo() as repo:
                standard(repo)
                repo.git("tag", clash, "main")
                ref = "refs/tags/" + clash
                ran = os.path.join(repo.tmp, "ran")
                before = repo.before()
                with self.subTest("--show notes the clash"):
                    out = repo.tidy("x", "--show")
                    self.assertEqual(out.returncode, 0, out.stderr)
                    self.assertIn(f"  note: tag {TAG} cannot be created ({ref} exists); sdlc-tidy x would refuse",
                                  out.stdout.splitlines())
                    self.assertEqual(repo.snapshot(), before)
                with self.subTest("the tidy refuses before the rewrite and the tests"):
                    out = repo.tidy("x", "--test-cmd", f"touch {shlex.quote(ran)}")
                    lines = self.assertRefused(out, "cannot be created", repo, before)
                    self.assertIn(f": {ref} exists", lines[0])
                    self.assertNotIn(PROGRESS, out.stderr)
                    self.assertFalse(os.path.exists(ran), "the test command ran before the clash was refused")

    def test_dirty_tree_is_refused_but_ignored_files_are_fine(self):  # Covers: R6, E2
        cases = {"modified": ("x.py", False), "staged": ("x.py", True), "untracked": ("new.txt", False)}
        for kind, (path, stage) in cases.items():
            with self.subTest(kind=kind), TidyRepo() as repo:
                standard(repo)
                repo.write({path: "dirty\n"})
                if stage:
                    repo.git("add", path)
                before = repo.before()
                lines = self.assertRefused(repo.tidy("x"), "working tree is not clean", repo, before)
                self.assertTrue(any(l.endswith(path) for l in lines[1:]), lines)
        with self.subTest("at most 10 status lines"), TidyRepo() as repo:
            standard(repo)
            repo.write({f"u{i:02}.txt": "u\n" for i in range(12)})
            before = repo.before()
            lines = self.assertRefused(repo.tidy("x"), "working tree is not clean", repo, before)
            listed = [l for l in lines[1:] if re.search(r"u\d\d\.txt$", l)]
            self.assertTrue(1 <= len(listed) <= 10, lines)
        with self.subTest("ignored file"), TidyRepo(base_files={".gitignore": "*.log\n"}) as repo:
            standard(repo)
            repo.write({"build.log": "ignored\n"})
            self.assertTidied(repo.tidy("x"))
            self.assertTrue(repo.tag_exists())
            self.assertTrue(os.path.exists(os.path.join(repo.dir, "build.log")))

    def test_test_command_from_file_and_flag_overrides_it(self):  # Covers: R7
        with TidyRepo(test_cmd=None, base_files={".sdlc/test-cmd": "\n# run the suite\n  false  \ntrue\n"}) as repo:
            standard(repo)
            before = repo.before()
            lines = self.assertRefused(repo.tidy("x"), "tests failed", repo, before)
            self.assertIn("(exit 1): false;", lines[0])  # the first non-comment, non-blank line, stripped
            out = self.assertTidied(repo.tidy("x", "--test-cmd", "true"))
            self.assertIn("  tests: passed (true)", out.stdout.splitlines())

    def test_no_test_command_is_refused(self):  # Covers: R7, E13
        with self.subTest("no file"), TidyRepo(test_cmd=None) as repo:
            standard(repo)
            before = repo.before()
            self.assertRefused(repo.tidy("x"), "no test command", repo, before)
        with self.subTest("only comments"), TidyRepo(test_cmd=None,
                                                     base_files={".sdlc/test-cmd": "# nothing yet\n\n"}) as repo:
            standard(repo)
            before = repo.before()
            self.assertRefused(repo.tidy("x"), "no test command", repo, before)

    def test_empty_test_command_is_refused(self):  # Covers: R7, E31
        for value in ("", "   "):
            with self.subTest(test_cmd=value), TidyRepo() as repo:
                standard(repo)
                before = repo.before()
                out = repo.tidy("x", "--test-cmd", value)
                self.assertRefused(out, "no test command", repo, before)
                self.assertNotIn(PROGRESS, out.stderr)  # never run as sh -c ""
        with self.subTest("--show ignores it"), TidyRepo() as repo:
            standard(repo)
            before = repo.before()
            out = repo.tidy("x", "--show", "--test-cmd", "")
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertEqual(out.stdout.splitlines()[0], "sdlc-tidy: preview for feature/x; nothing changed")
            self.assertEqual(repo.snapshot(), before)
            self.assertFalse(repo.tag_exists())
        with self.subTest("a file with only blank and # lines"), \
                TidyRepo(test_cmd=None, base_files={".sdlc/test-cmd": "\n   \n# later\n\t\n"}) as repo:
            standard(repo)
            before = repo.before()
            self.assertRefused(repo.tidy("x"), "no test command", repo, before)


class Plan(TidyCase):
    def test_merge_commit_in_range_is_refused(self):  # Covers: R8, E10
        with TidyRepo() as repo:
            a = repo.commit({"docs/specs/x.md": "spec v1\n"}, "Add spec for x")
            repo.git("checkout", "-q", "-b", "side")
            repo.commit({"g.txt": "g\n"}, "Side work")
            repo.git("checkout", "-q", "feature/x")
            repo.commit({"x.py": "impl v1\n"}, "Implement x")
            repo.git("merge", "-q", "--no-ff", "side", "-m", "Merge side", env=repo._dates())
            repo.fixup(a, {"docs/specs/x.md": "spec v2\n"})
            before = repo.before()
            self.assertRefused(repo.tidy("x"), "merge commit", repo, before)

    def test_squash_and_amend_commits_are_refused(self):  # Covers: R8
        for kind in ("squash", "amend", "fixup of a squash"):
            with self.subTest(kind=kind), TidyRepo() as repo:
                c = standard(repo, fixups=False)
                repo.fixup(c["B"], {"tests/test_x.py": "test v2\n"})  # an ordinary fixup, so the range has one
                repo.write({"x.py": "impl v2\n"})
                repo.git("add", "x.py")
                if kind == "amend":
                    repo.git("commit", "-q", f"--fixup=amend:{c['C']}", env=dict(repo._dates(), GIT_EDITOR=":"))
                else:
                    repo.git("commit", "-q", f"--squash={c['C']}", "-m", "more", env=repo._dates())
                if kind == "fixup of a squash":
                    repo.fixup(repo.sha("HEAD"), {"x.py": "impl v3\n"})
                before = repo.before()
                self.assertRefused(repo.tidy("x"), "folds only fixup! commits", repo, before)

    def test_fixup_with_no_earlier_match_is_refused(self):  # Covers: R9, E6
        with self.subTest("no match at all"), TidyRepo() as repo:
            standard(repo, fixups=False)
            repo.commit({"x.py": "impl v2\n"}, "fixup! Nothing like this")
            before = repo.before()
            self.assertRefused(repo.tidy("x"), "no earlier commit", repo, before)
        with self.subTest("the match comes later"), TidyRepo() as repo:
            repo.commit({"docs/specs/x.md": "spec v1\n"}, "Add spec for x")
            repo.commit({"docs/specs/x.md": "spec v2\n"}, "fixup! Implement x")
            repo.commit({"x.py": "impl v1\n"}, "Implement x")
            before = repo.before()
            self.assertRefused(repo.tidy("x"), "no earlier commit", repo, before)

    def test_fixup_naming_a_commit_on_main_is_refused(self):  # Covers: R9, E6
        with TidyRepo() as repo:
            standard(repo, fixups=False)
            repo.commit({"x.py": "impl v2\n"}, "fixup! " + repo.short("main"))
            before = repo.before()
            self.assertRefused(repo.tidy("x"), "is not in", repo, before)

    def test_fixup_naming_a_later_commit_is_refused(self):  # Covers: R9, E6
        with TidyRepo() as repo:
            repo.commit({"docs/specs/x.md": "spec v1\n"}, "Add spec for x")
            repo.commit({"docs/specs/x.md": "spec v2\n"}, "fixup! later")  # "later" names a commit made after it
            later = repo.commit({"x.py": "impl v1\n"}, "Implement x")
            repo.git("tag", "later", later)
            before = repo.before()
            self.assertRefused(repo.tidy("x"), "comes after it", repo, before)

    def test_ambiguous_subject_is_refused(self):  # Covers: R9, E6
        with self.subTest("two exact matches"), TidyRepo() as repo:
            standard(repo, fixups=False)
            repo.commit({"x1.py": "a\n"}, "Fix review findings")
            second = repo.commit({"x2.py": "a\n"}, "Fix review findings")
            repo.fixup(second, {"x2.py": "b\n"})
            before = repo.before()
            self.assertRefused(repo.tidy("x"), "matches more than one commit", repo, before)
        with self.subTest("two prefix matches"), TidyRepo() as repo:
            repo.commit({"p.py": "a\n"}, "Implement x parser")
            repo.commit({"q.py": "a\n"}, "Implement x printer")
            repo.commit({"p.py": "b\n"}, "fixup! Implement x")
            before = repo.before()
            self.assertRefused(repo.tidy("x"), "matches more than one commit", repo, before)

    def test_fixup_of_a_fixup_folds_into_the_root(self):  # Covers: R9, E6
        for form in ("--fixup of a fixup", "fixup! <short hash of a fixup>"):
            with self.subTest(form=form), TidyRepo() as repo:
                a = repo.commit({"docs/specs/x.md": "spec v1\n"}, "Add spec for x")
                b = repo.commit({"tests/test_x.py": "test v1\n"}, "Add tests for x")
                f1 = repo.fixup(a, {"docs/specs/x.md": "spec v2\n"})
                if form.startswith("--fixup"):
                    f2 = repo.fixup(f1, {"docs/specs/x.md": "spec v3\n"})
                    self.assertTrue(repo.message(f2).startswith("fixup! fixup! Add spec for x"))
                else:
                    f2 = repo.commit({"docs/specs/x.md": "spec v3\n"}, "fixup! " + repo.short(f1))
                out = self.assertTidied(repo.tidy("x"))
                new = repo.commits("main..feature/x")
                self.assertEqual([repo.message(s) for s in new], [repo.message(a), repo.message(b)])
                self.assertEqual(repo.show(new[0], "docs/specs/x.md"), "spec v3\n")
                self.assertEqual(repo.git("diff-tree", "--no-commit-id", "--name-only", "-r", new[0]),
                                 "docs/specs/x.md")
                self.assertIn(f"    {repo.short(new[0])} ← {repo.short(a)} + {repo.short(f1)} + {repo.short(f2)}"
                              f"  Add spec for x", fold_lines(out.stdout, SUMMARY_FOLD_HEADER))

    def test_prefix_matching_an_earlier_fixup_is_ambiguous(self):  # Covers: R9, E23
        with TidyRepo() as repo:
            a = repo.commit({"x.py": "impl v1\n"}, "Implement x")
            repo.fixup(a, {"x.py": "impl v2\n"})  # "fixup! Implement x"
            c = repo.commit({"c.py": "c v1\n"}, "fixation")
            repo.commit({"c.py": "c v2\n"}, "fixup! fix")  # "fix" prefixes F1's subject (root A) and C's
            before = repo.before()
            for args in (["x"], ["x", "--show"]):
                with self.subTest(args=args):
                    lines = self.assertRefused(repo.tidy(*args), "matches more than one commit", repo, before)
                    self.assertIn(repo.short(a), lines[0])
                    self.assertIn(repo.short(c), lines[0])

    def test_prefix_through_a_fixup_to_the_same_root_is_fine(self):  # Covers: R9
        with TidyRepo() as repo:
            a = repo.commit({"x.py": "impl v1\n"}, "Implement x")
            f1 = repo.fixup(a, {"x.py": "impl v2\n"})
            f2 = repo.commit({"x.py": "impl v3\n"}, "fixup! Impl")  # prefixes A and F1, both with root A
            out = self.assertTidied(repo.tidy("x"))
            new = repo.commits("main..feature/x")
            self.assertEqual(len(new), 1)
            self.assertEqual(repo.message(new[0]), repo.message(a))
            self.assertEqual(repo.show(new[0], "x.py"), "impl v3\n")
            self.assertIn("  3 commits → 1", out.stdout.splitlines())
            self.assertEqual(fold_lines(out.stdout, SUMMARY_FOLD_HEADER),
                             [f"    {repo.short(new[0])} ← {repo.short(a)} + {repo.short(f1)} + {repo.short(f2)}"
                              f"  Implement x"])

    def test_mixed_role_fixup_is_refused_unless_allowed(self):  # Covers: R10, E9
        with self.subTest("spec and code"), TidyRepo() as repo:
            c = standard(repo, fixups=False)
            repo.fixup(c["C"], {"docs/specs/x.md": "spec v2\n", "x.py": "impl v2\n"})
            before = repo.before()
            lines = self.assertRefused(repo.tidy("x"), "touches more than one role", repo, before)
            self.assertEqual(lines[1:], ["  spec: docs/specs/x.md", "  code/docs: x.py"])
        with self.subTest("tests and code"), TidyRepo() as repo:
            c = standard(repo, fixups=False)
            repo.fixup(c["C"], {"tests/test_x.py": "test v2\n", "x.py": "impl v2\n"})
            before = repo.before()
            lines = self.assertRefused(repo.tidy("x"), "touches more than one role", repo, before)
            self.assertEqual(lines[1:], ["  tests: tests/test_x.py", "  code/docs: x.py"])
        with self.subTest("--allow-mixed"), TidyRepo() as repo:
            c = standard(repo, fixups=False)
            repo.fixup(c["C"], {"tests/test_x.py": "test v2\n", "x.py": "impl v2\n"})
            self.assertTidied(repo.tidy("x", "--allow-mixed"))
            self.assertEqual(len(repo.commits("main..feature/x")), 4)
            self.assertTrue(repo.tag_exists())

    def test_roles_follow_project_test_paths(self):  # Covers: R10, E9
        paths = {".sdlc/test-paths": "# this project's tests\n^checks/\n"}
        with self.subTest("tests/test_x.py counts as code/docs"), TidyRepo(base_files=paths) as repo:
            c = standard(repo, fixups=False)
            repo.fixup(c["C"], {"tests/test_x.py": "test v2\n", "x.py": "impl v2\n"})
            self.assertTidied(repo.tidy("x"))
            self.assertTrue(repo.tag_exists())
        with self.subTest("checks/a.js counts as tests"), TidyRepo(base_files=paths) as repo:
            c = standard(repo, fixups=False)
            repo.fixup(c["C"], {"checks/a.js": "check\n", "x.py": "impl v2\n"})
            before = repo.before()
            lines = self.assertRefused(repo.tidy("x"), "touches more than one role", repo, before)
            self.assertEqual(lines[1:], ["  tests: checks/a.js", "  code/docs: x.py"])


class Tidy(TidyCase):
    def test_folds_fixups_into_their_commits(self):  # Covers: R11, R12, R13, R15, R18
        with TidyRepo() as repo:
            c = standard(repo)
            raw = repo.sha("HEAD")
            refs_before = repo.git("for-each-ref", "--format=%(refname) %(objectname)").splitlines()
            self.assertTidied(repo.tidy("x"))
            new = repo.commits("main..feature/x")
            self.assertEqual(len(repo.commits(f"main..{raw}")), 7)
            self.assertEqual(len(new), 4)
            originals = [c["A"], c["B"], c["C"], c["D"]]
            self.assertEqual([repo.message(s) for s in new], [repo.message(s) for s in originals])
            self.assertEqual([repo.author(s) for s in new], [repo.author(s) for s in originals])
            expected = [("docs/specs/x.md", "spec v2\n"), ("tests/test_x.py", "test v2\n"), ("x.py", "impl v2\n"),
                        ("README.md", "readme v1\n")]
            for sha, (path, content) in zip(new, expected):
                self.assertEqual(repo.git("diff-tree", "--no-commit-id", "--name-only", "-r", sha), path)
                self.assertEqual(repo.show(sha, path), content)
            self.assertEqual(repo.tree("HEAD"), repo.tree(raw))
            self.assertEqual(repo.git("cat-file", "-t", "refs/tags/" + TAG), "commit")  # lightweight
            self.assertEqual(repo.sha("refs/tags/" + TAG), raw)
            self.assertNotEqual(repo.sha("HEAD"), raw)
            self.assertEqual(repo.git("symbolic-ref", "HEAD"), "refs/heads/feature/x")
            self.assertEqual(repo.git("status", "--porcelain", "--untracked-files=all"), "")
            self.assertEqual(repo.worktrees(), 1)
            self.assertEqual(repo.leftover_temp_dirs(), [])
            self.assertEqual(repo.git("log", "-g", "-1", "--format=%gs", "refs/heads/feature/x"), "sdlc-tidy x")
            refs_after = repo.git("for-each-ref", "--format=%(refname) %(objectname)").splitlines()
            others = lambda refs: [r for r in refs if not r.startswith(("refs/heads/feature/x ", f"refs/tags/{TAG} "))]
            self.assertEqual(others(refs_after), others(refs_before))
            self.assertEqual(len(refs_after), len(refs_before) + 1)

    def test_non_fixup_commits_stay_in_place(self):  # Covers: R12, E7
        with TidyRepo() as repo:
            a = repo.commit({"docs/specs/x.md": "spec v1\n"}, "Add spec for x")
            w1 = repo.commit({"notes.txt": "n\n"}, "wip: notes", author="Someone <someone@example.com>")
            c = repo.commit({"x.py": "impl v1\n"}, "Implement x")
            repo.fixup(a, {"docs/specs/x.md": "spec v2\n"})
            w2 = repo.commit({"notes2.txt": "n\n"}, "wip 2")
            repo.fixup(c, {"x.py": "impl v2\n"})
            out = self.assertTidied(repo.tidy("x"))
            new = repo.commits("main..feature/x")
            originals = [a, w1, c, w2]
            self.assertEqual([repo.message(s) for s in new], [repo.message(s) for s in originals])
            self.assertEqual([repo.author(s) for s in new], [repo.author(s) for s in originals])
            fold = fold_lines(out.stdout, SUMMARY_FOLD_HEADER)
            self.assertIn(f"    {repo.short(new[1])} ← {repo.short(w1)}  wip: notes", fold)
            self.assertIn(f"    {repo.short(new[3])} ← {repo.short(w2)}  wip 2", fold)

    def test_bug_pipeline_branch(self):  # Covers: R11, E19
        with TidyRepo() as repo:
            t = repo.commit({"tests/test_crash.py": "test\n"}, "Add regression test for crash")
            f = repo.commit({"x.py": "fixed\n"}, "Fix crash")
            repo.fixup(f, {"x.py": "fixed better\n"})
            raw = repo.sha("HEAD")
            out = self.assertTidied(repo.tidy("crash"))
            new = repo.commits("main..feature/x")
            self.assertEqual([repo.message(s) for s in new], [repo.message(t), repo.message(f)])
            self.assertEqual(repo.show(new[1], "x.py"), "fixed better\n")
            self.assertEqual(repo.sha("refs/tags/sdlc/crash/raw"), raw)
            self.assertIn("  3 commits → 2", out.stdout.splitlines())

    def test_conflict_aborts_and_changes_nothing(self):  # Covers: R11, R16, E8
        with TidyRepo(base_files={"f": "a\n"}) as repo:
            s1 = repo.commit({"f": "b\n"}, "S1")
            repo.commit({"f": "c\n"}, "S2")
            fix = repo.fixup(s1, {"f": "d\n"})
            before = repo.before()
            lines = self.assertRefused(repo.tidy("x"), "the rebase stopped at", repo, before)
            m = re.search(r'the rebase stopped at ([0-9a-f]{4,40}) "fixup! S1"', lines[0])
            self.assertTrue(m, lines[0])
            self.assertTrue(fix.startswith(m.group(1)), (fix, m.group(1)))

    def test_tree_difference_is_refused(self):  # Covers: R13, R16, E11
        with TidyRepo(base_files={"f": "base\n", ".gitattributes": "f merge=evil\n"}) as repo:
            done = os.path.join(repo.tmp, "done")
            repo.git("config", "merge.evil.name", "adds a line the first time")
            repo.git("config", "merge.evil.driver",
                     f"git merge-file %A %O %B; rc=$?; [ -e {done} ] || "
                     f"{{ sed -i '1i extra' %A; touch {done}; }}; exit $rc")
            s1 = repo.commit({"f": "A\nmid\n"}, "S1")
            repo.commit({"f": "A\nmid\nB\n"}, "S2")
            repo.fixup(s1, {"f": "A2\nmid\nB\n"})
            before = repo.before()
            lines = self.assertRefused(repo.tidy("x"), "differ from the raw history", repo, before)
            self.assertIn("  f", lines[1:])

    def test_empty_commit_after_the_fold_is_refused(self):  # Covers: R11, R12, R16, E24 (the M20 trigger)
        with TidyRepo(base_files={"f": "mid\n", ".gitattributes": "f merge=once\n"}) as repo:
            s1 = repo.commit({"f": "A\nmid\n"}, "S1")
            repo.commit({"f": "A\nmid\nB\n"}, "S2")
            repo.fixup(s1, {"f": "A2\nmid\nB\n"})
            # Set after the commits. The first call (the fixup step) merges for real, giving "A2\nmid\n"; the second
            # (the S2 pick) keeps ours, so S2 becomes empty and --empty=drop drops it.
            mark = os.path.join(repo.tmp, "m")
            repo.git("config", "merge.once.name", "merges once, then keeps ours")
            repo.git("config", "merge.once.driver", f"[ -e {mark} ] && exit 0; touch {mark}; git merge-file %A %O %B")
            before = repo.before()
            lines = self.assertRefused(repo.tidy("x"), "differs from the plan", repo, before)
            self.assertIn("2 commits expected, 1 found", lines[0])

    def test_locked_temporary_worktree_is_still_removed(self):  # Covers: R16, E21
        with TidyRepo() as repo:
            standard(repo)
            wt_file = os.path.join(repo.tmp, "wt")
            cmd = ("wt=$(git worktree list --porcelain | sed -n 's/^worktree //p' | grep sdlc-tidy-); "
                   f"printf '%s\\n' \"$wt\" > {shlex.quote(wt_file)}; "
                   "git worktree lock --reason test \"$wt\"; exit 1")
            before = repo.before()
            self.assertRefused(repo.tidy("x", "--test-cmd", cmd), "tests failed", repo, before)
            with open(wt_file, encoding="utf-8") as f:
                wt = f.read().strip()
            self.assertIn("sdlc-tidy-", wt, "fixture: the test command did not find the temporary worktree")
            self.assertFalse(os.path.exists(wt), wt)
            self.assertEqual(repo.worktrees(), 1)
            admin = os.path.join(repo.dir, ".git", "worktrees")
            self.assertEqual(os.listdir(admin) if os.path.isdir(admin) else [], [])

    def _filtered_repo(self, repo, name, smudge):
        """A stage commit and a fixup changing a.bin, which has `filter=<name>`; the filter is set up afterwards."""
        stage = repo.commit({"a.bin": "v1\n"}, "Change the data")
        repo.fixup(stage, {"a.bin": "v2\n"})
        repo.git("config", f"filter.{name}.clean", "cat")
        repo.git("config", f"filter.{name}.smudge", smudge)
        repo.git("config", f"filter.{name}.required", "true")
        return stage

    def test_lfs_smudge_is_skipped(self):  # Covers: R17, E22
        with TidyRepo(base_files={".gitattributes": "*.bin filter=fake\n", "a.bin": "v0\n"}) as repo:
            stage = self._filtered_repo(repo, "fake", 'test "$GIT_LFS_SKIP_SMUDGE" = 1 && cat')
            raw = repo.sha("HEAD")
            self.assertTidied(repo.tidy("x"))  # so GIT_LFS_SKIP_SMUDGE=1 reached every checkout
            new = repo.commits("main..feature/x")
            self.assertEqual([repo.message(s) for s in new], [repo.message(stage)])
            self.assertEqual(repo.show(new[0], "a.bin"), "v2\n")
            self.assertEqual(repo.sha("refs/tags/" + TAG), raw)
            self.assertEqual(repo.worktrees(), 1)

    def test_failing_required_smudge_filter_refuses_with_m27(self):  # Covers: R27, R16, E22
        with TidyRepo(base_files={".gitattributes": "*.bin filter=bad\n", "a.bin": "v0\n"}) as repo:
            self._filtered_repo(repo, "bad", "false")
            before = repo.before()
            lines = self.assertRefused(repo.tidy("x"), "git worktree failed:", repo, before)
            self.assertNotIn("Preparing worktree", lines[0])

    def test_failing_tests_refuse_and_change_nothing(self):  # Covers: R14, R16, E12
        with TidyRepo() as repo:
            standard(repo)
            before = repo.before()
            out = repo.tidy("x", "--test-cmd", "echo boom; exit 3")
            lines = self.assertRefused(out, "tests failed", repo, before)
            self.assertIn("(exit 3)", lines[0])
            self.assertIn("  boom", lines[1:])
            self.assertIn(PROGRESS + "echo boom; exit 3", out.stderr.splitlines())
        with self.subTest("the last 30 output lines"), TidyRepo() as repo:
            standard(repo)
            before = repo.before()
            out = repo.tidy("x", "--test-cmd", "for i in $(seq 1 40); do echo line$i; done; exit 3")
            lines = self.assertRefused(out, "tests failed", repo, before)
            self.assertIn("  line11", lines[1:])
            self.assertIn("  line40", lines[1:])
            self.assertNotIn("  line10", lines[1:])

    def test_tests_run_in_the_real_working_tree(self):  # Covers: R14
        with TidyRepo() as repo:
            standard(repo)
            where = os.path.join(repo.tmp, "where")
            cmd = f"pwd > {shlex.quote(where)}"
            out = self.assertTidied(repo.tidy("x", "--test-cmd", cmd))
            self.assertIn(PROGRESS + cmd, out.stderr.splitlines())
            with open(where, encoding="utf-8") as f:
                self.assertEqual(os.path.realpath(f.read().strip()), repo.dir)

    def test_unrunnable_test_command_is_refused(self):  # Covers: R14, E13
        for cmd in ("no-such-command-xyz", os.devnull):  # exit 127, then exit 126
            with self.subTest(cmd=cmd), TidyRepo() as repo:
                standard(repo)
                before = repo.before()
                self.assertRefused(repo.tidy("x", "--test-cmd", cmd), "test command not runnable", repo, before)

    def _wait_gone(self, pid, seconds=5):
        deadline = time.time() + seconds
        while time.time() < deadline:
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return True
            time.sleep(0.1)
        return False

    def test_test_timeout_is_refused(self):  # Covers: R14, E13
        with TidyRepo() as repo:
            standard(repo)
            pidfile = os.path.join(repo.tmp, "pid")
            before = repo.before()
            start = time.time()
            out = repo.tidy("x", "--timeout", "1", "--test-cmd", f"sleep 30 & echo $! > {pidfile}; wait")
            self.assertLess(time.time() - start, 20)
            self.assertRefused(out, "did not finish within", repo, before)
            with open(pidfile) as f:
                pid = int(f.read())
            self.assertTrue(self._wait_gone(pid), "the test command's process group was not killed")

    def test_tests_that_change_tracked_files_are_refused(self):  # Covers: R14, E14
        with TidyRepo() as repo:
            standard(repo)
            before = repo.before()
            lines = self.assertRefused(repo.tidy("x", "--test-cmd", "echo x >> x.py"), "changed tracked files", repo)
            self.assertIn("  x.py", lines[1:])
            after = repo.snapshot()
            self.assertEqual((after[0], after[1], after[2], after[4]), (before[0], before[1], before[2], before[4]))
            with open(os.path.join(repo.dir, "x.py"), encoding="utf-8") as f:
                self.assertEqual(f.read(), "impl v2\nx\n")  # the file stays as the tests left it

    def test_update_failure_changes_nothing(self):  # Covers: R15, R16 (M26: the tag and the branch move together)
        with TidyRepo() as repo:
            standard(repo)
            lock = os.path.join(repo.dir, ".git", "refs", "heads", "feature", "x.lock")
            with open(lock, "w"):
                pass
            before = repo.before()
            self.assertRefused(repo.tidy("x"), "update failed", repo, before)

    def test_user_git_config_does_not_change_the_result(self):  # Covers: R11, E17
        # E17 sets rebase.autoSquash=false; A1 adds rebase.autoSquash=true, so both values get a subtest.
        for autosquash in ("false", "true"):
            with self.subTest(autosquash=autosquash), TidyRepo() as repo:
                c = standard(repo)
                raw = repo.sha("HEAD")
                hooks = os.path.join(repo.tmp, "hooks")
                os.makedirs(hooks)
                for hook in ("post-checkout", "pre-commit", "post-rewrite", "reference-transaction", "pre-rebase",
                             "commit-msg", "prepare-commit-msg"):
                    path = os.path.join(hooks, hook)
                    with open(path, "w") as f:
                        f.write("#!/bin/sh\nexit 1\n")
                    os.chmod(path, 0o755)
                for key, value in (("core.hooksPath", hooks), ("commit.gpgsign", "true"), ("gpg.program", "false"),
                                   ("rebase.autoSquash", autosquash), ("rebase.instructionFormat", "%s (%an)"),
                                   # A1
                                   ("rebase.missingCommitsCheck", "warn"), ("rebase.rebaseMerges", "true")):
                    repo.git("config", key, value)
                self.assertTidied(repo.tidy("x", env={"GIT_EDITOR": "false", "GIT_SEQUENCE_EDITOR": "false"}))
                new = repo.commits("main..feature/x")
                originals = [c["A"], c["B"], c["C"], c["D"]]
                self.assertEqual([repo.message(s) for s in new], [repo.message(s) for s in originals])
                self.assertEqual([repo.author(s) for s in new], [repo.author(s) for s in originals])
                self.assertEqual(repo.tree("HEAD"), repo.tree(raw))
                self.assertEqual(repo.sha("refs/tags/" + TAG), raw)
                self.assertEqual(repo.worktrees(), 1)

    def test_interrupt_changes_nothing(self):  # Covers: R16, E18
        for sig in ("INT", "TERM"):
            with self.subTest(signal=sig), TidyRepo() as repo:
                standard(repo)
                pidfile = os.path.join(repo.tmp, "pid")
                before = repo.before()
                start = time.time()
                out = repo.tidy("x", "--test-cmd", f"sleep 30 & echo $! > {pidfile}; kill -{sig} $PPID; wait",
                                preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
                self.assertLess(time.time() - start, 20)
                self.assertEqual(out.returncode, 130, out.stderr)
                self.assertIn(INTERRUPTED, out.stderr.splitlines())
                self.assertEqual(out.stdout, "")
                self.assertEqual(repo.snapshot(), before)
                self.assertEqual(repo.worktrees(), 1)
                self.assertEqual(repo.leftover_temp_dirs(), [])
                self.assertFalse(repo.tag_exists())
                with open(pidfile) as f:
                    pid = int(f.read())
                self.assertTrue(self._wait_gone(pid), "the test command's process group was not killed")

    def test_never_pushes_or_touches_other_refs(self):  # Covers: R17, R18, E15
        with TidyRepo() as repo:
            standard(repo)
            remote = os.path.join(repo.tmp, "remote.git")
            subprocess.run(["git", "init", "-q", "--bare", remote], env=ENV, check=True, capture_output=True)
            repo.git("remote", "add", "upstream", remote)
            repo.git("tag", "v1", "main")
            repo.git("push", "-q", "-u", "upstream", "main", "feature/x", "v1")
            remote_refs = lambda: subprocess.run(["git", "-C", remote, "for-each-ref",
                                                  "--format=%(refname) %(objectname)"], env=ENV, capture_output=True,
                                                 text=True, check=True).stdout
            before_remote = remote_refs()
            v1 = repo.sha("refs/tags/v1")
            tracking = repo.sha("refs/remotes/upstream/feature/x")
            out = self.assertTidied(repo.tidy("x"))
            self.assertEqual(remote_refs(), before_remote)
            self.assertEqual(repo.sha("refs/tags/v1"), v1)
            self.assertEqual(repo.sha("refs/remotes/upstream/feature/x"), tracking)
            lines = out.stdout.splitlines()
            # The push lines follow R18's format (fully qualified refs since A2).
            self.assertIn("  push (yours):  git push --force-with-lease upstream refs/heads/feature/x", lines)
            self.assertIn(f"                 git push upstream refs/tags/{TAG}", lines)
            self.assertIn("  note: upstream/feature/x still has the raw history; the first push above replaces it",
                          lines)

    def test_needs_no_global_identity(self):  # Covers: R25
        with TidyRepo() as repo:
            standard(repo)
            home = os.path.join(repo.tmp, "home")
            os.makedirs(home)
            env = {"HOME": home, "XDG_CONFIG_HOME": os.path.join(home, ".config")}
            self.assertTidied(repo.tidy("x", env=env))
            self.assertTrue(repo.tag_exists())
            self.assertEqual(len(repo.commits("main..feature/x")), 4)


class Summary(TidyCase):
    def test_summary_lines(self):  # Covers: R18
        with TidyRepo() as repo:
            c = standard(repo)
            raw = repo.sha("HEAD")
            out = self.assertTidied(repo.tidy("x"))
            base = repo.short(repo.merge_base())
            new = repo.commits("main..feature/x")
            s = repo.short
            lines = out.stdout.splitlines()
            self.assertEqual(lines[0], f"sdlc-tidy: tidied feature/x; raw history kept as {TAG}")
            self.assertEqual(lines[1], "")
            graph = graph_lines(out.stdout)
            self.assertTrue(graph and all(l.startswith("  ") for l in graph), graph)
            self.assertTrue(any(f"{s(new[-1])} (HEAD -> feature/x) Document x" in l for l in graph), graph)
            self.assertTrue(any(f"{s(raw)} (tag: {TAG}) fixup! Implement x" in l for l in graph), graph)
            self.assertTrue(any(l.endswith("… 5 more raw commits") for l in graph), graph)  # 7 raw-only commits
            tail = lines[2 + len(graph):]
            self.assertEqual(tail, [
                "",
                "  7 commits → 4",
                f"  final files identical to {TAG} ✓",
                "  tests: passed (true)",
                "",
                SUMMARY_FOLD_HEADER,
                f"    {s(new[0])} ← {s(c['A'])} + {s(c['FA'])}  Add spec for x",
                f"    {s(new[1])} ← {s(c['B'])} + {s(c['FB'])}  Add tests for x",
                f"    {s(new[2])} ← {s(c['C'])} + {s(c['FC'])}  Implement x",
                f"    {s(new[3])} ← {s(c['D'])}  Document x",
                "",
                # A2 (R28): fully qualified refs, and the log command ends with --
                f"  see it again:  git log --graph --oneline --boundary {base}..refs/heads/feature/x "
                f"{base}..refs/tags/{TAG} --",
                "                 ~/.claude/bin/sdlc-tidy x --show",  # A3: the installed path
                f"  undo:          git reset --hard refs/tags/{TAG}",
                "  push (yours):  git push --force-with-lease origin refs/heads/feature/x",
                f"                 git push origin refs/tags/{TAG}",
            ])
            self.assertNotIn("note:", out.stdout)

    def test_no_tests_is_shown(self):  # Covers: R7, R18
        with TidyRepo(test_cmd=None) as repo:
            standard(repo)
            out = self.assertTidied(repo.tidy("x", "--no-tests"))
            self.assertIn("  tests: skipped (--no-tests)", out.stdout.splitlines())
            self.assertNotIn(PROGRESS, out.stderr)

    def test_long_raw_trail_is_shortened(self):  # Covers: R18
        with self.subTest("1 stage commit + 7 fixups"), TidyRepo() as repo:
            stage = repo.commit({"x.py": "0\n"}, "Implement x")
            fixups = [repo.fixup(stage, {"x.py": f"{i}\n"}) for i in range(1, 8)]
            out = self.assertTidied(repo.tidy("x"))
            graph = "\n".join(graph_lines(out.stdout))
            self.assertIn(repo.short(fixups[-1]), graph)  # the tag tip
            self.assertIn(repo.short(stage), graph)       # the oldest raw commit
            for hidden in fixups[:-1]:
                self.assertNotIn(repo.short(hidden), graph)
            self.assertIn("… 6 more raw commits", graph)
            hidden_line = next(l for l in graph_lines(out.stdout) if l.endswith("… 6 more raw commits"))
            prefix = hidden_line[:-len("… 6 more raw commits")]
            self.assertIn(":", prefix)
            self.assertNotIn("*", prefix)
        with self.subTest("1 stage commit + 3 fixups"), TidyRepo() as repo:
            stage = repo.commit({"x.py": "0\n"}, "Implement x")
            fixups = [repo.fixup(stage, {"x.py": f"{i}\n"}) for i in range(1, 4)]
            out = self.assertTidied(repo.tidy("x"))
            graph = "\n".join(graph_lines(out.stdout))
            for sha in [stage] + fixups:
                self.assertIn(repo.short(sha), graph)
            self.assertNotIn("more raw commits", out.stdout)

    def test_push_remote_follows_git_push_order(self):  # Covers: R18, E15, E20
        cases = [("only branch.<b>.remote", [("branch.feature/x.remote", "upstream")], "upstream"),
                 ("plus remote.pushDefault", [("branch.feature/x.remote", "upstream"),
                                              ("remote.pushDefault", "origin")], "origin"),
                 ("plus branch.<b>.pushRemote", [("branch.feature/x.remote", "upstream"),
                                                 ("remote.pushDefault", "origin"),
                                                 ("branch.feature/x.pushRemote", "mine")], "mine"),
                 ("branch.<b>.remote is .", [("branch.feature/x.remote", ".")], "origin")]
        for name, config, remote in cases:
            with self.subTest(name), TidyRepo() as repo:
                standard(repo)
                for key, value in config:
                    repo.git("config", key, value)
                lines = self.assertTidied(repo.tidy("x")).stdout.splitlines()
                self.assertIn(f"  push (yours):  git push --force-with-lease {remote} refs/heads/feature/x", lines)
                self.assertIn(f"                 git push {remote} refs/tags/{TAG}", lines)
                self.assertFalse(any(l.startswith("  note:") for l in lines), lines)
        with self.subTest("the note uses the push remote"), TidyRepo() as repo:
            standard(repo)
            repo.git("config", "branch.feature/x.remote", "upstream")
            repo.git("config", "branch.feature/x.pushRemote", "mine")
            repo.git("update-ref", "refs/remotes/mine/feature/x", "HEAD")
            lines = self.assertTidied(repo.tidy("x")).stdout.splitlines()
            self.assertIn("  push (yours):  git push --force-with-lease mine refs/heads/feature/x", lines)
            self.assertIn(f"                 git push mine refs/tags/{TAG}", lines)
            self.assertIn("  note: mine/feature/x still has the raw history; the first push above replaces it", lines)

    def test_branch_named_like_a_path(self):  # Covers: R28, R18, R19, E30
        with TidyRepo() as repo:
            standard(repo)
            repo.git("branch", "-m", "feature/x", "tests")  # "tests" is also the fixture's tests/ folder
            self.assertTrue(os.path.isdir(os.path.join(repo.dir, "tests")))
            raw = repo.sha("HEAD")
            out = repo.tidy("x", "--show")
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertEqual(out.stdout.splitlines()[0], "sdlc-tidy: preview for tests; nothing changed")
            self.assertIn(repo.short(raw), "\n".join(graph_lines(out.stdout)))
            out = self.assertTidied(repo.tidy("x"))
            self.assertNotIn("ambiguous argument", out.stderr)
            self.assertNotIn("warning", out.stderr)
            lines = out.stdout.splitlines()
            self.assertEqual(lines[0], f"sdlc-tidy: tidied tests; raw history kept as {TAG}")
            new_tip = repo.sha("refs/heads/tests")
            self.assertNotEqual(new_tip, raw)
            graph = "\n".join(graph_lines(out.stdout))
            self.assertIn(repo.short(new_tip), graph)
            self.assertIn(repo.short(raw), graph)
            self.assertIn("  7 commits → 4", lines)
            self.assertEqual(len(fold_lines(out.stdout, SUMMARY_FOLD_HEADER)), 4)
            see_again = next(l for l in lines if l.startswith("  see it again:  "))
            cmd = shlex.split(see_again[len("  see it again:  "):])
            ran = subprocess.run(cmd, cwd=repo.dir, capture_output=True, text=True, env=ENV, timeout=60)
            self.assertEqual(ran.returncode, 0, ran.stderr)
            self.assertNotIn("ambiguous argument", ran.stderr)
            out = repo.tidy("x", "--show")
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertEqual(out.stdout.splitlines()[0], f"sdlc-tidy: tests next to {TAG}; nothing changed")
            self.assertIn(f"  final files identical to {TAG} ✓", out.stdout.splitlines())

    def test_printed_commands_repeat_base_and_allow_mixed(self):  # Covers: R18, R19, E36
        def run_it(stdout):
            return [l for l in stdout.splitlines() if l.startswith("  run it:")]

        def see_again_second_line(stdout):
            lines = stdout.splitlines()
            i = next(k for k, l in enumerate(lines) if l.startswith("  see it again:  "))
            return lines[i + 1]

        flags = ["--base", "main", "--allow-mixed"]
        with self.subTest("with --base and --allow-mixed"), TidyRepo() as repo:
            standard(repo)
            out = repo.tidy("x", "--show", *flags)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertEqual(run_it(out.stdout), ["  run it:        ~/.claude/bin/sdlc-tidy x --base main --allow-mixed"])
            expected = "                 ~/.claude/bin/sdlc-tidy x --show --base main --allow-mixed"
            out = self.assertTidied(repo.tidy("x", *flags))
            self.assertEqual(see_again_second_line(out.stdout), expected)
            out = repo.tidy("x", "--show", *flags)  # the after-view
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertEqual(out.stdout.splitlines()[0], f"sdlc-tidy: feature/x next to {TAG}; nothing changed")
            self.assertEqual(see_again_second_line(out.stdout), expected)
        with self.subTest("defaulted base: no --base printed"), TidyRepo() as repo:
            standard(repo)
            out = repo.tidy("x", "--show")
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertEqual(len(run_it(out.stdout)), 1)
            self.assertNotIn("--base", run_it(out.stdout)[0])
            out = self.assertTidied(repo.tidy("x"))
            self.assertNotIn("--base", see_again_second_line(out.stdout))
            self.assertEqual(see_again_second_line(out.stdout), "                 ~/.claude/bin/sdlc-tidy x --show")

    def test_summary_failure_after_the_update_is_a_warning(self):  # Covers: R26, E25
        with TidyRepo() as repo:
            standard(repo)
            raw = repo.sha("HEAD")
            read_end, write_end = os.pipe()
            os.close(read_end)  # stdout is a pipe nobody reads: every write to it fails
            try:
                out = subprocess.run([sys.executable, TIDY, "x"], cwd=repo.dir, stdout=write_end,
                                     stderr=subprocess.PIPE, encoding="utf-8", errors="replace",
                                     env=dict(ENV, TMPDIR=repo.tmpdir), timeout=120)
            finally:
                os.close(write_end)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertIn("sdlc-tidy: warning: the tidy is done, but the summary failed:", out.stderr)
            self.assertNotIn("refused", out.stderr)
            self.assertEqual(repo.sha("refs/tags/" + TAG), raw)
            self.assertNotEqual(repo.sha("refs/heads/feature/x"), raw)
            self.assertEqual(len(repo.commits("main..feature/x")), 4)
            self.assertEqual(repo.worktrees(), 1)

    def test_refusals_go_to_stderr_only(self):  # Covers: R20
        with self.subTest("M5"), TidyRepo(feature=None) as repo:
            a = repo.commit({"x.py": "v1\n"}, "Implement x")
            repo.fixup(a, {"x.py": "v2\n"})
            out = repo.tidy("x")
            self.assertRefused(out, "only tidies a feature branch", repo)
            self.assertTrue(out.stderr.splitlines()[0].startswith(PREFIX), out.stderr)  # the very first line
        with self.subTest("M9"), TidyRepo() as repo:
            standard(repo)
            repo.git("tag", TAG, "main")
            out = repo.tidy("x")
            self.assertRefused(out, "already exists", repo, tag_made=True)
            self.assertTrue(out.stderr.splitlines()[0].startswith(PREFIX), out.stderr)
        with self.subTest("M23"), TidyRepo() as repo:
            standard(repo)
            out = repo.tidy("x", "--test-cmd", "exit 1")
            self.assertRefused(out, "tests failed", repo)
            lines = out.stderr.splitlines()
            self.assertEqual(lines[0], PROGRESS + "exit 1")  # the progress line comes first (R20, A1)
            self.assertTrue(lines[1].startswith(PREFIX) and "tests failed" in lines[1], out.stderr)


class Show(TidyCase):
    def test_preview_changes_nothing(self):  # Covers: R19
        with TidyRepo() as repo:
            c = standard(repo)
            repo.write({"x.py": "dirty\n", "untracked.txt": "u\n"})  # a dirty tree is allowed
            before = repo.before()
            out = repo.tidy("x", "--show")
            self.assertEqual(out.returncode, 0, out.stderr)
            s = repo.short
            lines = out.stdout.splitlines()
            self.assertEqual(lines[0], "sdlc-tidy: preview for feature/x; nothing changed")
            self.assertEqual(lines[1], "")
            graph = "\n".join(graph_lines(out.stdout))
            for key in ("A", "B", "C", "D", "FA", "FB", "FC"):  # the preview is never shortened
                self.assertIn(s(c[key]), graph)
            self.assertIn("  7 commits → 4", lines)
            self.assertIn("  tests: not run (--show)", lines)
            self.assertEqual(fold_lines(out.stdout, PREVIEW_FOLD_HEADER), [
                f"    {s(c['A'])} + {s(c['FA'])}  Add spec for x",
                f"    {s(c['B'])} + {s(c['FB'])}  Add tests for x",
                f"    {s(c['C'])} + {s(c['FC'])}  Implement x",
                f"    {s(c['D'])}  Document x",
            ])
            self.assertIn("  run it:        ~/.claude/bin/sdlc-tidy x", lines)  # A3: exactly this line
            self.assertFalse(any(l.startswith("  run it:") and l != "  run it:        ~/.claude/bin/sdlc-tidy x"
                                 for l in lines), lines)
            self.assertNotIn("note:", out.stdout)
            self.assertEqual(repo.snapshot(), before)
            self.assertFalse(repo.tag_exists())
            self.assertEqual(repo.worktrees(), 1)
            self.assertEqual(repo.leftover_temp_dirs(), [])

    def test_preview_skips_the_test_command_check(self):  # Covers: R19 (R7 is skipped)
        with TidyRepo(test_cmd=None) as repo:
            standard(repo)
            out = repo.tidy("x", "--show")
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertEqual(out.stdout.splitlines()[0], "sdlc-tidy: preview for feature/x; nothing changed")

    def test_preview_runs_the_prechecks(self):  # Covers: R19 (R2-R3 still apply)
        with TidyRepo(feature=None) as repo:
            a = repo.commit({"x.py": "v1\n"}, "Implement x")
            repo.fixup(a, {"x.py": "v2\n"})
            before = repo.before()
            self.assertRefused(repo.tidy("x", "--show"), "only tidies a feature branch", repo, before)
            self.assertRefused(repo.tidy("a/b", "--show"), "is not a valid slug", repo, before)

    def test_preview_notes_an_existing_tag(self):  # Covers: R19, E4
        with TidyRepo() as repo:
            standard(repo)
            repo.git("tag", TAG, "main")
            before = repo.before()
            out = repo.tidy("x", "--show")
            self.assertEqual(out.returncode, 0, out.stderr)
            lines = out.stdout.splitlines()
            self.assertEqual(lines[0], "sdlc-tidy: preview for feature/x; nothing changed")
            self.assertIn(f"  note: tag {TAG} already exists; sdlc-tidy x would refuse", lines)
            self.assertEqual(repo.snapshot(), before)

    def test_preview_refuses_like_tidy(self):  # Covers: R19, R9
        with TidyRepo() as repo:
            standard(repo, fixups=False)
            repo.commit({"x1.py": "a\n"}, "Fix review findings")
            second = repo.commit({"x2.py": "a\n"}, "Fix review findings")
            repo.fixup(second, {"x2.py": "b\n"})
            before = repo.before()
            self.assertRefused(repo.tidy("x", "--show"), "matches more than one commit", repo, before)

    def test_after_view_from_the_raw_tag(self):  # Covers: R19
        with TidyRepo() as repo:
            standard(repo)
            summary = self.assertTidied(repo.tidy("x"))
            before = repo.before()
            out = repo.tidy("x", "--show")
            self.assertEqual(out.returncode, 0, out.stderr)
            lines = out.stdout.splitlines()
            self.assertEqual(lines[0], f"sdlc-tidy: feature/x next to {TAG}; nothing changed")
            self.assertIn("  7 commits → 4", lines)
            self.assertIn(f"  final files identical to {TAG} ✓", lines)
            self.assertIn("  tests: not run (--show)", lines)
            self.assertEqual(fold_lines(out.stdout, SUMMARY_FOLD_HEADER),
                             fold_lines(summary.stdout, SUMMARY_FOLD_HEADER))
            self.assertNotIn("note:", out.stdout)
            self.assertEqual(repo.snapshot(), before)
            repo.commit({"x.py": "changed after the tidy\n"}, "Later change")
            out = repo.tidy("x", "--show")
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertIn(f"  final files differ from {TAG} ✗ (the branch changed after the tidy)",
                          out.stdout.splitlines())

    def test_nothing_to_show(self):  # Covers: R19, E5
        with TidyRepo() as repo:
            standard(repo, fixups=False)
            before = repo.before()
            out = repo.tidy("x", "--show")
            self.assertNothingToTidy(out, repo)
            self.assertEqual(repo.snapshot(), before)
            self.assertFalse(repo.tag_exists())

    def test_show_with_other_flags_changes_nothing(self):  # Covers: R19, R21
        with TidyRepo() as repo:
            standard(repo)
            ran = os.path.join(repo.tmp, "ran")
            before = repo.before()
            for args in (["--show", "--test-cmd", f"touch {ran}", "--timeout", "1", "--allow-mixed", "--base", "main"],
                         ["--show", "--no-tests"]):
                with self.subTest(args=args):
                    out = repo.tidy("x", *args)
                    self.assertEqual(out.returncode, 0, out.stderr)
                    self.assertEqual(out.stdout.splitlines()[0], "sdlc-tidy: preview for feature/x; nothing changed")
                    self.assertFalse(os.path.exists(ran))
                    self.assertNotIn(PROGRESS, out.stderr)
                    self.assertEqual(repo.snapshot(), before)
                    self.assertFalse(repo.tag_exists())
                    self.assertEqual(repo.worktrees(), 1)
                    self.assertEqual(repo.leftover_temp_dirs(), [])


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


class Docs(unittest.TestCase):
    def read(self, name):
        with open(os.path.join(ROOT, name), encoding="utf-8") as f:
            return f.read()

    def test_pipeline_has_the_tidy_step(self):  # Covers: R23
        text = self.read("PIPELINE.md")
        feature = section(text, "### Feature pipeline")
        self.assertIn("~/.claude/bin/sdlc-tidy <feature-slug> --show", feature)
        run = re.search(r"~/\.claude/bin/sdlc-tidy <feature-slug>(?! --show)", feature)
        self.assertTrue(run, "the feature pipeline has no tidy run (only --show)")
        self.assertLess(feature.index("GATE 3"), run.start(), "the tidy step must come after gate 3")
        self.assertIn("the tidy as in feature step 8", section(text, "### Bug pipeline"))

    def test_readme_describes_the_tidy(self):  # Covers: R24
        text = self.read("README.md")
        self.assertIn("## Tidy the history", text.splitlines())
        self.assertTrue("sdlc/<slug>/raw" in text or "sdlc/#lt;slug#gt;/raw" in text)
        self.assertIn("~/.claude/bin/sdlc-runs", text)
        self.assertIn("git rebase", text)
        diagram = text[text.index("```mermaid"):]
        diagram = diagram[:diagram.index("```", 3)]
        self.assertIn("sdlc-tidy", diagram)
        self.assertIn("sdlc-tidy", section(text, "## Design rules"))
        hooks = section(text, "## Hooks and run log")
        self.assertIn("git rebase", hooks)
        self.assertIn("--show", hooks)
        tidy = section(text, "## Tidy the history")
        for flag in ("--base", "--test-cmd", "--no-tests", "--timeout", "--allow-mixed", "--show"):
            self.assertIn(flag, tidy)
        self.assertIn(".sdlc/test-cmd", tidy)
        self.assertIn("git reset --hard refs/tags/sdlc/<slug>/raw", tidy)  # A2: fully qualified, as printed
        self.assertIn("bin/", section(text, "## Install"))


if __name__ == "__main__":
    unittest.main()

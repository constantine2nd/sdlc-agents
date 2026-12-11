"""Tests for bin/git-fold-fixups (spec: docs/specs/tidy-history.md). Run: python3 -m unittest discover -s tests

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
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TIDY = os.path.join(ROOT, "bin", "git-fold-fixups")
PREFIX = "git-fold-fixups: refused: "
PROGRESS = "git-fold-fixups: running tests: "
INTERRUPTED = "git-fold-fixups: interrupted; nothing was changed"
TAG = "sdlc/x/raw"

# R3 (A3): the repository-location variables. Only the M28 test sets them, on purpose.
REPO_LOCATION_VARS = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY",
                      "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_NAMESPACE", "GIT_SHALLOW_FILE", "GIT_GRAFT_FILE",
                      "GIT_IMPLICIT_WORK_TREE")

# R25: no global or system git config, and nothing from the caller's GIT_* environment (which includes every
# R3 repository-location variable). followups-guard-tidy R23: no CLAUDE_CONFIG_DIR either, so the developer's setting
# cannot change the printed lines.
ENV = {k: v for k, v in os.environ.items()
       if not k.startswith("GIT_") and k not in REPO_LOCATION_VARS and k != "CLAUDE_CONFIG_DIR"}
ENV.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
GUARD = os.path.join(ROOT, "hooks", "guard.py")
q = shlex.quote
# followups-guard-tidy N2 and M30
CHECKING = "git-fold-fixups: checking whether {} has {}"
UNREADABLE_TEST_CMD = 'cannot read .sdlc/test-cmd ({}); fix it, or pass --test-cmd "<command>" or --no-tests'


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
        return [n for n in os.listdir(self.tmpdir) if n.startswith("git-fold-fixups-")]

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


# --- followups-guard-tidy helpers ------------------------------------------------------------------------------------

def raw_tag_block(status, remote, base, tag=TAG):
    """R16: the blank line and the raw-tag block, for names that need no quoting."""
    return ["",
            f"  raw tag:       {status}",
            f"  keep it:       git push {remote} refs/tags/{tag}",
            f"  drop it:       git tag -d {tag}  # undo stops working after this",
            f"  view trail:    git log --oneline {base}..refs/tags/{tag} --"]


def bare_remote(repo, name="origin", push=("HEAD:refs/heads/feature/x",)):
    """R23: a local bare repository as remote <name>, with `push` pushed to it by name; returns its path."""
    path = os.path.join(repo.tmp, f"{name}.git")
    subprocess.run(["git", "init", "-q", "--bare", path], env=ENV, check=True, capture_output=True)
    repo.git("remote", "add", name, path)
    for refspec in push:
        repo.git("push", "-q", name, refspec)
    return path


def bare_git(path, *args):
    return subprocess.run(["git", "-C", path, *args], env=ENV, capture_output=True, text=True, check=True,
                          timeout=60).stdout.strip()


def remote_refs(path):
    return bare_git(path, "for-each-ref", "--format=%(refname) %(objectname)")


def shell_script(repo, name, body):
    """An executable /bin/sh script in repo.tmp (a fake server); returns its path."""
    path = os.path.join(repo.tmp, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write("#!/bin/sh\n" + body + "\n")
    os.chmod(path, 0o755)
    return path


def fake_ssh_remote(repo, body, name="origin"):
    """A1 (R23): remote <name> fetches from a local bare repo, but pushes to ssh://example.invalid/x.git, served by a
    fake ssh (the repo-local core.sshCommand) that runs `body`. Returns the bare repo's path."""
    path = bare_remote(repo, name)  # pushes first, while the push URL is still the bare repo
    repo.git("config", f"remote.{name}.pushurl", "ssh://example.invalid/x.git")
    repo.git("config", "core.sshCommand", shell_script(repo, "fake-ssh", body))
    return path


def commit_bytes(repo, path, data, message):
    """Commits a file with exactly these bytes (TidyRepo.commit writes text)."""
    full = os.path.join(repo.dir, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "wb") as f:
        f.write(data)
    repo.git("add", "--", path)
    repo.git("commit", "-q", "-m", message, env=repo._dates())


def wait_gone(pid, seconds=5):
    deadline = time.time() + seconds
    while time.time() < deadline:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        time.sleep(0.1)
    return False


def regex_error(pattern):
    try:
        re.compile(pattern)
    except re.error as e:
        return str(e)
    raise AssertionError(f"{pattern!r} compiles")


def guard_show_run(command):
    """The guard's show_run (rule 4's --show exception), loaded in-process from hooks/guard.py."""
    import importlib.util
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("sdlc_guard_for_tidy_tests", GUARD)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.show_run(command)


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
        self.assertIn(f"git-fold-fixups: nothing to tidy on {branch} (no fixup! commits after {base_short})",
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
                    self.assertIn("usage: git-fold-fixups", out.stderr)
                    self.assertNotIn("preview for", out.stdout)  # --sh is not taken for --show
            self.assertEqual(repo.snapshot(), before)
            self.assertFalse(repo.tag_exists())

    def test_script_is_an_executable_python3_script(self):  # Covers: R1
        self.assertTrue(os.path.isfile(TIDY), TIDY)
        self.assertTrue(os.stat(TIDY).st_mode & 0o111, "bin/git-fold-fixups is not executable")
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
            # A1 (E16): a slug starting with "-". `git-fold-fixups -- --show` is a real run that looks like a --show run.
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
        note = "  note: 2 squash!/amend! commits are not folded; git-fold-fixups folds only fixup! commits"
        with TidyRepo() as repo:
            c = standard(repo, fixups=False)
            repo.write({"x.py": "impl v2\n"})
            repo.git("add", "x.py")
            repo.git("commit", "-q", f"--squash={c['C']}", "-m", "more", env=repo._dates())
            repo.write({"tests/test_x.py": "test v2\n"})
            repo.git("add", "tests/test_x.py")
            repo.git("commit", "-q", f"--fixup=amend:{c['B']}", env=dict(repo._dates(), GIT_EDITOR=":"))
            base = repo.short(repo.merge_base())
            n1 = f"git-fold-fixups: nothing to tidy on feature/x (no fixup! commits after {base})"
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
                                 [f"git-fold-fixups: nothing to tidy on feature/x (no fixup! commits after {base})"])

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
                    self.assertIn(f"  note: tag {TAG} cannot be created ({ref} exists); git-fold-fixups x would refuse",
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
            self.assertEqual(out.stdout.splitlines()[0], "git-fold-fixups: preview for feature/x; nothing changed")
            self.assertEqual(repo.snapshot(), before)
            self.assertFalse(repo.tag_exists())
        with self.subTest("a file with only blank and # lines"), \
                TidyRepo(test_cmd=None, base_files={".sdlc/test-cmd": "\n   \n# later\n\t\n"}) as repo:
            standard(repo)
            before = repo.before()
            self.assertRefused(repo.tidy("x"), "no test command", repo, before)

    def test_unusable_test_command_file_is_refused(self):  # Covers: R20, E27 (followups-guard-tidy; A1: changed)
        def bad_repo():
            repo = TidyRepo(test_cmd=None)
            commit_bytes(repo, ".sdlc/test-cmd", b"\xff true\n", "Add a test command that is not UTF-8")
            standard(repo)
            return repo

        with self.subTest("not UTF-8: M30"), bad_repo() as repo:
            before = repo.before()
            lines = self.assertRefused(repo.tidy("x"), "cannot read .sdlc/test-cmd (not valid UTF-8)", repo, before)
            self.assertEqual(lines[0], PREFIX + UNREADABLE_TEST_CMD.format("not valid UTF-8"))
            self.assertEqual(lines[1:], [])
        for flags in (["--test-cmd", "true"], ["--no-tests"]):  # the file is not read
            with self.subTest(flags=flags), bad_repo() as repo:
                raw = repo.sha("HEAD")
                self.assertTidied(repo.tidy("x", *flags))
                self.assertEqual(repo.sha("refs/tags/" + TAG), raw)
        with self.subTest("--show does not read it"), bad_repo() as repo:
            before = repo.before()
            out = repo.tidy("x", "--show")
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertEqual(out.stdout.splitlines()[0], "git-fold-fixups: preview for feature/x; nothing changed")
            self.assertEqual(repo.snapshot(), before)
        # A1: a path that is not a regular file is M30, no longer M11, and is never opened
        def ignored_folder(repo):
            repo.write({".sdlc/test-cmd/keep": "true\n"})

        def dangling_symlink(repo):
            os.makedirs(os.path.join(repo.dir, ".sdlc"), exist_ok=True)
            os.symlink(os.path.join(repo.tmp, "nowhere"), os.path.join(repo.dir, ".sdlc", "test-cmd"))

        for name, setup in (("an ignored folder", ignored_folder), ("a dangling symlink", dangling_symlink)):
            with self.subTest(f"not a regular file: M30 ({name})"), \
                    TidyRepo(test_cmd=None, base_files={".gitignore": ".sdlc/test-cmd\n"}) as repo:
                standard(repo)
                setup(repo)  # git-ignored and untracked, so the tree stays clean
                before = repo.before()
                lines = self.assertRefused(repo.tidy("x"), "cannot read .sdlc/test-cmd (not a regular file)", repo,
                                           before)
                self.assertEqual(lines[0], PREFIX + UNREADABLE_TEST_CMD.format("not a regular file"))
        with self.subTest("a leading UTF-8 BOM is not part of the command (A1)"), TidyRepo(test_cmd=None) as repo:
            commit_bytes(repo, ".sdlc/test-cmd", b"\xef\xbb\xbftrue\n", "Add a test command with a BOM")
            standard(repo)
            out = self.assertTidied(repo.tidy("x"))
            self.assertIn("  tests: passed (true)", out.stdout.splitlines())
            self.assertIn(PROGRESS + "true", out.stderr.splitlines())

    @unittest.skipIf(os.geteuid() == 0, "root can read a file with mode 000")
    def test_unreadable_test_command_file_is_refused(self):  # Covers: R20, E27 (followups-guard-tidy)
        with TidyRepo(test_cmd=None, base_files={".gitignore": ".sdlc/test-cmd\n"}) as repo:
            standard(repo)
            repo.write({".sdlc/test-cmd": "true\n"})  # git-ignored and untracked
            path = os.path.join(repo.dir, ".sdlc", "test-cmd")
            os.chmod(path, 0)
            try:
                before = repo.before()
                lines = self.assertRefused(repo.tidy("x"), "cannot read .sdlc/test-cmd (Permission denied)", repo,
                                           before)
                self.assertEqual(lines[0], PREFIX + UNREADABLE_TEST_CMD.format("Permission denied"))
            finally:
                os.chmod(path, 0o644)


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

    def test_bad_test_paths_are_refused_before_any_change(self):  # Covers: R21, E17 (followups-guard-tidy)
        cases = (
            ("invalid regex", lambda r: commit_bytes(r, ".sdlc/test-paths", b"^a/\n(\n", "Add test paths"),
             f".sdlc/test-paths line 2 is not a valid regular expression ({regex_error('(')}); fix it first"),
            ("not UTF-8", lambda r: commit_bytes(r, ".sdlc/test-paths", b"^a/\n\xff\n", "Add test paths"),
             ".sdlc/test-paths line 2 is not valid UTF-8; fix it first"),
            ("a directory", lambda r: r.commit({".sdlc/test-paths/keep": "x\n"}, "Add a folder"),
             ".sdlc/test-paths is not a regular file; fix it first"),
        )
        for name, setup, message in cases:
            for args in (["x"], ["x", "--show"]):
                with self.subTest(name, args=args), TidyRepo() as repo:
                    setup(repo)
                    standard(repo)
                    ran = os.path.join(repo.tmp, "ran")
                    before = repo.before()
                    out = repo.tidy(*args, "--test-cmd", f"touch {shlex.quote(ran)}")
                    lines = self.assertRefused(out, ".sdlc/test-paths", repo, before)
                    self.assertEqual(lines[0], PREFIX + message)
                    self.assertNotIn(PROGRESS, out.stderr)
                    self.assertFalse(os.path.exists(ran), "the test command ran")
            with self.subTest(name, fixups="none"), TidyRepo() as repo:  # the patterns are not loaded
                setup(repo)
                standard(repo, fixups=False)
                before = repo.before()
                for args in (["x"], ["x", "--show"]):
                    self.assertNothingToTidy(repo.tidy(*args), repo)
                    self.assertEqual(repo.snapshot(), before)

    def test_docs_outside_specs_is_code_docs_by_default(self):  # Covers: R7, E16 (followups-guard-tidy; A3: changed)
        with self.subTest("docs/testing/ and code"), TidyRepo() as repo:
            c = standard(repo, fixups=False)
            repo.fixup(c["C"], {"docs/testing/test-strategy.md": "strategy\n", "x.py": "impl v2\n"})
            self.assertTidied(repo.tidy("x"))
            self.assertTrue(repo.tag_exists())
            self.assertEqual(len(repo.commits("main..feature/x")), 4)
        with self.subTest("docs/testing/ and tests"), TidyRepo() as repo:
            c = standard(repo, fixups=False)
            repo.fixup(c["C"], {"docs/testing/test-strategy.md": "strategy\n", "tests/test_x.py": "test v2\n"})
            before = repo.before()
            lines = self.assertRefused(repo.tidy("x"), "touches more than one role", repo, before)
            self.assertEqual(lines[1:], ["  tests: tests/test_x.py", "  code/docs: docs/testing/test-strategy.md"])
        with self.subTest("a real test under docs/ and code (A3)"), TidyRepo() as repo:  # only .md files are exempt
            c = standard(repo, fixups=False)
            repo.fixup(c["C"], {"docs/tests/test_a.py": "test\n", "x.py": "impl v2\n"})
            before = repo.before()
            lines = self.assertRefused(repo.tidy("x"), "touches more than one role", repo, before)
            self.assertEqual(lines[1:], ["  tests: docs/tests/test_a.py", "  code/docs: x.py"])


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
            self.assertEqual(repo.git("log", "-g", "-1", "--format=%gs", "refs/heads/feature/x"), "git-fold-fixups x")
            refs_after = repo.git("for-each-ref", "--format=%(refname) %(objectname)").splitlines()
            others = lambda refs: [r for r in refs if not r.startswith(("refs/heads/feature/x ", f"refs/tags/{TAG} "))]
            self.assertEqual(others(refs_after), others(refs_before))
            self.assertEqual(len(refs_after), len(refs_before) + 1)

    def test_stage_subjects_with_a_project_prefix(self):  # docs/commit-prefix: a project's own subject rule
        # attested-capture's commit-msg hook wants "M<n>: " first, so the stages were "M2: spec: <slug>" and so on.
        with TidyRepo() as repo:
            a = repo.commit({"docs/specs/x.md": "spec v1\n"}, "M2: spec: x")
            b = repo.commit({"tests/test_x.py": "test v1\n"}, "M2: tests: x")
            c = repo.commit({"x.py": "impl v1\n"}, "M2: feat: x")
            repo.fixup(c, {"x.py": "impl v2\n"})
            repo.fixup(a, {"docs/specs/x.md": "spec v2\n"})
            repo.fixup(b, {"tests/test_x.py": "test v2\n"})
            repo.commit({"README.md": "readme v1\n"}, "M2: docs: x")
            self.assertEqual(repo.message(repo.sha("HEAD~1")), "fixup! M2: tests: x")
            raw = repo.sha("HEAD")
            self.assertTidied(repo.tidy("x"))
            new = repo.commits("main..feature/x")
            self.assertEqual([repo.message(s) for s in new], ["M2: spec: x", "M2: tests: x", "M2: feat: x", "M2: docs: x"])
            for sha, (path, content) in zip(new, [("docs/specs/x.md", "spec v2\n"), ("tests/test_x.py", "test v2\n"),
                                                  ("x.py", "impl v2\n"), ("README.md", "readme v1\n")]):
                self.assertEqual(repo.git("diff-tree", "--no-commit-id", "--name-only", "-r", sha), path)
                self.assertEqual(repo.show(sha, path), content)
            self.assertEqual(repo.tree("HEAD"), repo.tree(raw))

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
            cmd = ("wt=$(git worktree list --porcelain | sed -n 's/^worktree //p' | grep git-fold-fixups-); "
                   f"printf '%s\\n' \"$wt\" > {shlex.quote(wt_file)}; "
                   "git worktree lock --reason test \"$wt\"; exit 1")
            before = repo.before()
            self.assertRefused(repo.tidy("x", "--test-cmd", cmd), "tests failed", repo, before)
            with open(wt_file, encoding="utf-8") as f:
                wt = f.read().strip()
            self.assertIn("git-fold-fixups-", wt, "fixture: the test command did not find the temporary worktree")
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

    # Covers: R17, R18, E15; followups-guard-tidy R15, R16, R18, E24 (the pinned lease, the block; ls-remote only reads)
    def test_never_pushes_or_touches_other_refs(self):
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
            # followups-guard-tidy R18: the remote branch, the lease pinned to the remote-tracking commit; R16: the block
            self.assertIn(f"  push (yours):  git push --force-with-lease=refs/heads/feature/x:{tracking} upstream "
                          "refs/heads/feature/x:refs/heads/feature/x", lines)
            self.assertIn("  note: upstream/feature/x still has the raw history; the push above replaces it", lines)
            self.assertIn(f"  raw tag:       {TAG} exists only in this clone", lines)
            self.assertIn(f"  keep it:       git push upstream refs/tags/{TAG}", lines)
            self.assertNotIn(f"                 git push upstream refs/tags/{TAG}", lines)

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
    def test_summary_lines(self):  # Covers: R18; followups-guard-tidy R16, R18 (no remote configured)
        with TidyRepo() as repo:
            c = standard(repo)
            raw = repo.sha("HEAD")
            out = self.assertTidied(repo.tidy("x"))
            base = repo.short(repo.merge_base())
            new = repo.commits("main..feature/x")
            s = repo.short
            lines = out.stdout.splitlines()
            self.assertEqual(lines[0], f"git-fold-fixups: tidied feature/x; raw history kept as {TAG}")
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
                "                 ~/.claude/bin/git-fold-fixups x --show",  # A3: the installed path
                f"  undo:          git reset --hard refs/tags/{TAG}",
                # followups-guard-tidy R18: no remote-tracking branch, so a plain push to the remote branch
                "  push (yours):  git push origin refs/heads/feature/x:refs/heads/feature/x",
                # R16: no remote is configured, so the check cannot tell
                "",
                f"  raw tag:       could not check origin; {TAG} may exist only in this clone",
                f"  keep it:       git push origin refs/tags/{TAG}",
                f"  drop it:       git tag -d {TAG}  # undo stops working after this",
                f"  view trail:    git log --oneline {base}..refs/tags/{TAG} --",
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

    # Covers: R18, E15, E20; followups-guard-tidy R18, E24 (the push names the remote branch; the lease is pinned)
    def test_push_remote_follows_git_push_order(self):
        cases =[("only branch.<b>.remote", [("branch.feature/x.remote", "upstream")], "upstream"),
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
                self.assertIn(f"  push (yours):  git push {remote} refs/heads/feature/x:refs/heads/feature/x", lines)
                self.assertIn(f"  keep it:       git push {remote} refs/tags/{TAG}", lines)
                self.assertFalse(any(l.startswith("  note:") for l in lines), lines)
        with self.subTest("the note uses the push remote"), TidyRepo() as repo:
            standard(repo)
            raw = repo.sha("HEAD")
            repo.git("config", "branch.feature/x.remote", "upstream")
            repo.git("config", "branch.feature/x.pushRemote", "mine")
            repo.git("update-ref", "refs/remotes/mine/feature/x", "HEAD")
            lines = self.assertTidied(repo.tidy("x")).stdout.splitlines()
            self.assertIn(f"  push (yours):  git push --force-with-lease=refs/heads/feature/x:{raw} mine "
                          "refs/heads/feature/x:refs/heads/feature/x", lines)
            self.assertIn(f"  keep it:       git push mine refs/tags/{TAG}", lines)
            self.assertIn("  note: mine/feature/x still has the raw history; the push above replaces it", lines)

    # Covers: R18, E23, E24 (followups-guard-tidy; A1: replaces test_push_uses_the_remote_branch_and_pins_the_lease;
    # A2: short merge names added)
    def test_push_goes_to_the_same_branch_and_pins_the_lease(self):
        push_lines = lambda lines: [l for l in lines if l.startswith("  push (yours):")]
        notes = lambda lines: [l for l in lines if l.startswith("  note:")]
        tracks = "  note: feature/x tracks {0}/{1}; the push above goes to {0}/feature/x instead"
        raw_note = "  note: origin/feature/x still has the raw history; the push above replaces it"
        upstream_other = [("branch.feature/x.remote", "origin"), ("branch.feature/x.merge", "refs/heads/other")]
        # E23: (name, config, push remote, the tracking note or None); no remote-tracking ref, so always a plain push
        cases = [
            ("merge names another branch", upstream_other, "origin", tracks.format("origin", "other")),
            ("made from origin/main", [("branch.feature/x.remote", "origin"),
                                       ("branch.feature/x.merge", "refs/heads/main")],
             "origin", tracks.format("origin", "main")),
            ("the push remote is not the upstream remote", upstream_other + [("branch.feature/x.pushRemote", "fork")],
             "fork", None),
            ("merge is not a branch", [("branch.feature/x.remote", "origin"),
                                       ("branch.feature/x.merge", "refs/tags/v1")], "origin", None),
            ("merge has no name after refs/heads/", [("branch.feature/x.remote", "origin"),
                                                     ("branch.feature/x.merge", "refs/heads/")], "origin", None),
            ("merge names the same branch", [("branch.feature/x.remote", "origin"),
                                             ("branch.feature/x.merge", "refs/heads/feature/x")], "origin", None),
            ("merge unset", [("branch.feature/x.remote", "origin")], "origin", None),
            # A2: a short merge name (no refs/ prefix) is a branch name
            ("merge is a short name", [("branch.feature/x.remote", "origin"), ("branch.feature/x.merge", "main")],
             "origin", tracks.format("origin", "main")),
            ("merge is the short same name", [("branch.feature/x.remote", "origin"),
                                              ("branch.feature/x.merge", "feature/x")], "origin", None),
            ("remote.pushDefault is the upstream remote", [("remote.pushDefault", "origin")] + upstream_other,
             "origin", tracks.format("origin", "other")),
        ]
        for name, config, remote, note in cases:
            with self.subTest(name), TidyRepo() as repo:
                standard(repo)
                for key, value in config:
                    repo.git("config", key, value)
                lines = self.assertTidied(repo.tidy("x")).stdout.splitlines()
                push = f"  push (yours):  git push {remote} refs/heads/feature/x:refs/heads/feature/x"
                self.assertEqual(push_lines(lines), [push])
                self.assertEqual(notes(lines), [note] if note else [])
                if note:
                    self.assertEqual(lines[lines.index(push) + 1], note)
                if name == "made from origin/main":  # no printed line pushes to (or names) refs/heads/main
                    self.assertFalse([l for l in lines if "refs/heads/main" in l], lines)
                    out = repo.tidy("x", "--show")  # the after-view shows the same note
                    self.assertEqual(out.returncode, 0, out.stderr)
                    after = out.stdout.splitlines()
                    self.assertEqual(notes(after), [note])
                    self.assertFalse([l for l in after if "refs/heads/main" in l], after)
        # E24: refs/remotes/origin/feature/x exists: the lease is pinned to its full sha, then the tracking note, then
        # the raw-history note (tidy mode only)
        with self.subTest("a remote-tracking ref for the branch"), TidyRepo() as repo:
            standard(repo)
            raw = repo.sha("HEAD")
            for key, value in upstream_other:
                repo.git("config", key, value)
            repo.git("update-ref", "refs/remotes/origin/feature/x", "HEAD")
            lines = self.assertTidied(repo.tidy("x")).stdout.splitlines()
            push = (f"  push (yours):  git push --force-with-lease=refs/heads/feature/x:{raw} origin "
                    "refs/heads/feature/x:refs/heads/feature/x")
            self.assertEqual(push_lines(lines), [push])
            at = lines.index(push)
            self.assertEqual(lines[at + 1:at + 3], [tracks.format("origin", "other"), raw_note])
            self.assertEqual(repo.sha("refs/remotes/origin/feature/x"), raw)
            out = repo.tidy("x", "--show")  # the after-view: the tracking note, no raw-history note
            self.assertEqual(out.returncode, 0, out.stderr)
            after = out.stdout.splitlines()
            self.assertEqual(push_lines(after), [push])
            self.assertEqual(notes(after), [tracks.format("origin", "other")])
        with self.subTest("a remote-tracking ref only for the tracked branch"), TidyRepo() as repo:
            standard(repo)
            for key, value in upstream_other:
                repo.git("config", key, value)
            repo.git("update-ref", "refs/remotes/origin/other", "main")  # not the branch the push names
            lines = self.assertTidied(repo.tidy("x")).stdout.splitlines()
            self.assertEqual(push_lines(lines),
                             ["  push (yours):  git push origin refs/heads/feature/x:refs/heads/feature/x"])
            self.assertEqual(notes(lines), [tracks.format("origin", "other")])
            self.assertNotIn(raw_note, lines)

    def test_plain_push_without_tracking_refs_notes_the_lease(self):  # Covers: R17, R18, E37 (followups-guard-tidy A3)
        n6 = ("  note: up may still have the raw history; if the push above is refused, use git push "
              "--force-with-lease=refs/heads/feature/x:{} up refs/heads/feature/x:refs/heads/feature/x")
        plain = "  push (yours):  git push up refs/heads/feature/x:refs/heads/feature/x"
        notes = lambda lines: [l for l in lines if l.startswith("  note:")]

        def up_remote(repo, standard_refspec):
            b = os.path.join(repo.tmp, "b.git")
            subprocess.run(["git", "init", "-q", "--bare", b], env=ENV, check=True, capture_output=True)
            repo.git("remote", "add", "up", b)
            if not standard_refspec:  # no refs/remotes/up/* can ever exist
                repo.git("config", "--unset-all", "remote.up.fetch")
                repo.git("config", "remote.up.fetch", "+refs/heads/*:refs/other/up/*")
            repo.git("config", "branch.feature/x.pushRemote", "up")

        with self.subTest("a fetch refspec that makes no remote-tracking refs"), TidyRepo() as repo:
            standard(repo)
            up_remote(repo, standard_refspec=False)
            lines = self.assertTidied(repo.tidy("x")).stdout.splitlines()
            note = n6.format(repo.sha("refs/tags/" + TAG))
            self.assertEqual(lines[lines.index(plain) + 1], note)
            self.assertEqual(notes(lines), [note])
            out = repo.tidy("x", "--show")  # the after-view shows the same note
            self.assertEqual(out.returncode, 0, out.stderr)
            after = out.stdout.splitlines()
            self.assertEqual(after[after.index(plain) + 1], note)
            self.assertEqual(notes(after), [note])
        with self.subTest("the standard refspec, no tracking ref yet"), TidyRepo() as repo:
            standard(repo)
            up_remote(repo, standard_refspec=True)
            lines = self.assertTidied(repo.tidy("x")).stdout.splitlines()
            self.assertIn(plain, lines)
            self.assertEqual(notes(lines), [])
        with self.subTest("no remote configured"), TidyRepo() as repo:
            standard(repo)
            lines = self.assertTidied(repo.tidy("x")).stdout.splitlines()
            self.assertIn("  push (yours):  git push origin refs/heads/feature/x:refs/heads/feature/x", lines)
            self.assertEqual(notes(lines), [])
        with self.subTest("a remote-tracking ref present"), TidyRepo() as repo:
            standard(repo)
            raw = repo.sha("HEAD")
            up_remote(repo, standard_refspec=False)
            repo.git("update-ref", "refs/remotes/up/feature/x", "HEAD")
            lines = self.assertTidied(repo.tidy("x")).stdout.splitlines()
            self.assertIn(f"  push (yours):  git push --force-with-lease=refs/heads/feature/x:{raw} up "
                          "refs/heads/feature/x:refs/heads/feature/x", lines)
            self.assertEqual(notes(lines), ["  note: up/feature/x still has the raw history; the push above replaces it"])

    def test_printed_commands_are_shell_quoted(self):  # Covers: R17, E22 (followups-guard-tidy)
        slug, branch, remote = "a$b", "feature/a;b", "my fork"
        tag = f"sdlc/{slug}/raw"
        with TidyRepo(feature=branch) as repo:
            standard(repo)
            repo.git("config", f"branch.{branch}.pushRemote", remote)
            # the preview's run-it line
            out = repo.tidy(slug, "--show")
            self.assertEqual(out.returncode, 0, out.stderr)
            run_it = [l for l in out.stdout.splitlines() if l.startswith("  run it:")]
            self.assertEqual(run_it, [f"  run it:        ~/.claude/bin/git-fold-fixups {q(slug)}"])
            self.assertEqual(shlex.split(run_it[0][len("  run it:        "):]), ["~/.claude/bin/git-fold-fixups", slug])
            # the summary
            out = self.assertTidied(repo.tidy(slug))
            b = repo.short(repo.merge_base())
            lines = out.stdout.splitlines()
            see = lines.index(next(l for l in lines if l.startswith("  see it again:  ")))
            self.assertEqual(lines[see:], [
                f"  see it again:  git log --graph --oneline --boundary {q(f'{b}..refs/heads/{branch}')} "
                f"{q(f'{b}..refs/tags/{tag}')} --",
                f"                 ~/.claude/bin/git-fold-fixups {q(slug)} --show",
                f"  undo:          git reset --hard {q(f'refs/tags/{tag}')}",
                f"  push (yours):  git push {q(remote)} {q(f'refs/heads/{branch}:refs/heads/{branch}')}",
                "",
                f"  raw tag:       could not check {remote}; {tag} may exist only in this clone",  # prose: unquoted
                f"  keep it:       git push {q(remote)} {q(f'refs/tags/{tag}')}",
                f"  drop it:       git tag -d {q(tag)}  # undo stops working after this",
                f"  view trail:    git log --oneline {q(f'{b}..refs/tags/{tag}')} --",
            ])
            # every printed command, split as a shell would, gives exactly the intended arguments
            words = lambda line: shlex.split(line[17:], comments=True)
            see_again = words(lines[see])
            view_trail = words(lines[see + 8])
            self.assertEqual(see_again, ["git", "log", "--graph", "--oneline", "--boundary",
                                         f"{b}..refs/heads/{branch}", f"{b}..refs/tags/{tag}", "--"])
            self.assertEqual(words(lines[see + 1]), ["~/.claude/bin/git-fold-fixups", slug, "--show"])
            self.assertEqual(words(lines[see + 2]), ["git", "reset", "--hard", f"refs/tags/{tag}"])
            self.assertEqual(words(lines[see + 3]), ["git", "push", remote, f"refs/heads/{branch}:refs/heads/{branch}"])
            self.assertEqual(words(lines[see + 6]), ["git", "push", remote, f"refs/tags/{tag}"])
            self.assertEqual(words(lines[see + 7]), ["git", "tag", "-d", tag])
            self.assertEqual(view_trail, ["git", "log", "--oneline", f"{b}..refs/tags/{tag}", "--"])
            for cmd in (see_again, view_trail):  # the read-only ones run without error
                ran = subprocess.run(cmd, cwd=repo.dir, capture_output=True, text=True, env=ENV, timeout=60)
                self.assertEqual(ran.returncode, 0, f"{cmd}: {ran.stderr}")
                self.assertTrue(ran.stdout.strip(), cmd)
            # the after-view quotes the same way
            out = repo.tidy(slug, "--show")
            self.assertEqual(out.returncode, 0, out.stderr)
            lines = out.stdout.splitlines()
            self.assertIn(f"                 ~/.claude/bin/git-fold-fixups {q(slug)} --show", lines)
            self.assertIn(f"  raw tag:       not checked (--show stays offline); {tag} may exist only in this clone",
                          lines)
            self.assertIn(f"  keep it:       git push {q(remote)} {q(f'refs/tags/{tag}')}", lines)

    # Covers: R19, E25 (followups-guard-tidy; A1: a case added; A2: a relative value is made absolute; A3: the guard
    # check runs with the same CLAUDE_CONFIG_DIR, HOME and current folder)
    def test_printed_path_follows_claude_config_dir(self):
        cases = ((None, "~/.claude/bin/git-fold-fixups"), ("", "~/.claude/bin/git-fold-fixups"),
                 ("/home/u/.config/claude", "/home/u/.config/claude/bin/git-fold-fixups"), ("/x/", "/x/bin/git-fold-fixups"),
                 ("/a b/cfg", "'/a b/cfg/bin/git-fold-fixups'"),
                 ("cfg", None),  # A2: made absolute against the folder git-fold-fixups runs in (repo.dir)
                 ("~/cfg", None))  # A1: ~ is expanded with HOME; the expected path depends on the repo
        for value, printed in cases:
            with self.subTest(CLAUDE_CONFIG_DIR=value), TidyRepo() as repo:
                standard(repo)
                env = {} if value is None else {"CLAUDE_CONFIG_DIR": value}
                home = os.path.join(repo.tmp, "home")
                if value == "cfg":
                    printed = q(os.path.join(repo.dir, "cfg", "bin", "git-fold-fixups"))
                if value == "~/cfg":
                    env["HOME"] = home
                    printed = q(os.path.join(home, "cfg", "bin", "git-fold-fixups"))
                out = repo.tidy("x", "--show", env=env)
                self.assertEqual(out.returncode, 0, out.stderr)
                self.assertIn(f"  run it:        {printed} x", out.stdout.splitlines())
                out = self.assertTidied(repo.tidy("x", env=env))
                see_again = f"                 {printed} x --show"
                self.assertIn(see_again, out.stdout.splitlines())
                if "'" not in printed:  # a path made of the guard's --show characters passes its show_run
                    # A3 (R19): with the guard's environment and current folder the same as git-fold-fixups's
                    with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": value or "", "HOME": home}):
                        if not value:
                            del os.environ["CLAUDE_CONFIG_DIR"]
                        cwd = os.getcwd()
                        os.chdir(repo.dir)
                        try:
                            accepted = guard_show_run(see_again.strip())
                        finally:
                            os.chdir(cwd)
                    self.assertTrue(accepted, see_again.strip())

    def test_branch_named_like_a_path(self):  # Covers: R28, R18, R19, E30
        with TidyRepo() as repo:
            standard(repo)
            repo.git("branch", "-m", "feature/x", "tests")  # "tests" is also the fixture's tests/ folder
            self.assertTrue(os.path.isdir(os.path.join(repo.dir, "tests")))
            raw = repo.sha("HEAD")
            out = repo.tidy("x", "--show")
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertEqual(out.stdout.splitlines()[0], "git-fold-fixups: preview for tests; nothing changed")
            self.assertIn(repo.short(raw), "\n".join(graph_lines(out.stdout)))
            out = self.assertTidied(repo.tidy("x"))
            self.assertNotIn("ambiguous argument", out.stderr)
            self.assertNotIn("warning", out.stderr)
            lines = out.stdout.splitlines()
            self.assertEqual(lines[0], f"git-fold-fixups: tidied tests; raw history kept as {TAG}")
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
            self.assertEqual(out.stdout.splitlines()[0], f"git-fold-fixups: tests next to {TAG}; nothing changed")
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
            self.assertEqual(run_it(out.stdout), ["  run it:        ~/.claude/bin/git-fold-fixups x --base main --allow-mixed"])
            expected = "                 ~/.claude/bin/git-fold-fixups x --show --base main --allow-mixed"
            out = self.assertTidied(repo.tidy("x", *flags))
            self.assertEqual(see_again_second_line(out.stdout), expected)
            out = repo.tidy("x", "--show", *flags)  # the after-view
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertEqual(out.stdout.splitlines()[0], f"git-fold-fixups: feature/x next to {TAG}; nothing changed")
            self.assertEqual(see_again_second_line(out.stdout), expected)
        with self.subTest("defaulted base: no --base printed"), TidyRepo() as repo:
            standard(repo)
            out = repo.tidy("x", "--show")
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertEqual(len(run_it(out.stdout)), 1)
            self.assertNotIn("--base", run_it(out.stdout)[0])
            out = self.assertTidied(repo.tidy("x"))
            self.assertNotIn("--base", see_again_second_line(out.stdout))
            self.assertEqual(see_again_second_line(out.stdout), "                 ~/.claude/bin/git-fold-fixups x --show")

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
            self.assertIn("git-fold-fixups: warning: the tidy is done, but the summary failed:", out.stderr)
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
            self.assertEqual(lines[0], "git-fold-fixups: preview for feature/x; nothing changed")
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
            self.assertIn("  run it:        ~/.claude/bin/git-fold-fixups x", lines)  # A3: exactly this line
            self.assertFalse(any(l.startswith("  run it:") and l != "  run it:        ~/.claude/bin/git-fold-fixups x"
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
            self.assertEqual(out.stdout.splitlines()[0], "git-fold-fixups: preview for feature/x; nothing changed")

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
            self.assertEqual(lines[0], "git-fold-fixups: preview for feature/x; nothing changed")
            self.assertIn(f"  note: tag {TAG} already exists; git-fold-fixups x would refuse", lines)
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
            self.assertEqual(lines[0], f"git-fold-fixups: feature/x next to {TAG}; nothing changed")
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
                    self.assertEqual(out.stdout.splitlines()[0], "git-fold-fixups: preview for feature/x; nothing changed")
                    self.assertFalse(os.path.exists(ran))
                    self.assertNotIn(PROGRESS, out.stderr)
                    self.assertEqual(repo.snapshot(), before)
                    self.assertFalse(repo.tag_exists())
                    self.assertEqual(repo.worktrees(), 1)
                    self.assertEqual(repo.leftover_temp_dirs(), [])


class RemoteCheck(TidyCase):
    """followups-guard-tidy R15, R16: one read-only `git ls-remote` of the push remote after a successful tidy.

    Remotes are local bare repositories; a broken or hanging server is a fake ssh reached through an
    ssh://example.invalid push URL (R23, A1).
    """

    def assertMoved(self, repo, raw, out=None):
        """The refs moved as for any tidy; the check never refused, warned or changed the exit code (R15)."""
        if out is not None:
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertNotIn("git-fold-fixups: warning", out.stderr)
            self.assertNotIn("refused", out.stderr)
        self.assertEqual(repo.sha("refs/tags/" + TAG), raw)
        self.assertNotEqual(repo.sha("refs/heads/feature/x"), raw)
        self.assertEqual(len(repo.commits("main..feature/x")), 4)

    def test_local_only_tag_prints_the_block(self):  # Covers: R15, R16, R23, E20
        with TidyRepo() as repo:
            standard(repo)
            raw = repo.sha("HEAD")
            remote = bare_remote(repo)  # origin, with feature/x pushed by name: refs/remotes/origin/feature/x exists
            bare_git(remote, "update-ref", "refs/tags/a/refs/tags/sdlc/x/raw", raw)  # E20: ls-remote matches tails
            remote_before = remote_refs(remote)
            out = self.assertTidied(repo.tidy("x"))
            base = repo.short(repo.merge_base())
            lines = out.stdout.splitlines()
            self.assertEqual(lines[-7:], [
                f"  push (yours):  git push --force-with-lease=refs/heads/feature/x:{raw} origin "
                "refs/heads/feature/x:refs/heads/feature/x",
                "  note: origin/feature/x still has the raw history; the push above replaces it",
            ] + raw_tag_block(f"{TAG} exists only in this clone", "origin", base))
            self.assertIn(CHECKING.format("origin", TAG), out.stderr.splitlines())
            self.assertNotIn("refs/tags/a/", out.stdout + out.stderr)  # nothing from the remote's output
            self.assertEqual(remote_refs(remote), remote_before)
            self.assertMoved(repo, raw, out)

    def test_tag_on_the_remote_prints_no_block(self):  # Covers: R15, R16, E21
        for tracking in (True, False):
            with self.subTest(remote_tracking_ref=tracking), TidyRepo() as repo:
                standard(repo)
                raw = repo.sha("HEAD")
                remote = bare_remote(repo)
                bare_git(remote, "update-ref", f"refs/tags/{TAG}", raw)  # the remote has the raw tag already
                if not tracking:
                    repo.git("update-ref", "-d", "refs/remotes/origin/feature/x")
                out = self.assertTidied(repo.tidy("x"))
                lines = out.stdout.splitlines()
                self.assertIn(CHECKING.format("origin", TAG), out.stderr.splitlines())
                for label in ("raw tag:", "keep it:", "drop it:", "view trail:"):
                    self.assertNotIn(label, out.stdout)
                if tracking:  # the summary ends with the note
                    self.assertEqual(lines[-2:], [
                        f"  push (yours):  git push --force-with-lease=refs/heads/feature/x:{raw} origin "
                        "refs/heads/feature/x:refs/heads/feature/x",
                        "  note: origin/feature/x still has the raw history; the push above replaces it"])
                else:  # or with the push line
                    self.assertEqual(lines[-1], "  push (yours):  git push origin refs/heads/feature/x:refs/heads/feature/x")
                self.assertMoved(repo, raw, out)

    def test_remote_with_a_different_tag_is_named(self):  # Covers: R15, R16, E28 (A1: changed)
        with TidyRepo() as repo:
            standard(repo)
            raw = repo.sha("HEAD")
            remote = bare_remote(repo, "up", push=("main:refs/heads/main", "HEAD:refs/heads/feature/x"))
            repo.git("config", "remote.pushDefault", "up")  # so `up` is the push remote
            main = repo.sha("main")
            bare_git(remote, "update-ref", f"refs/tags/{TAG}", main)  # a different object of the same name
            remote_before = remote_refs(remote)
            out = self.assertTidied(repo.tidy("x"))
            base = repo.short(repo.merge_base())
            lines = out.stdout.splitlines()
            self.assertIn(f"  raw tag:       up has a different {TAG} ({main[:7]})", lines)
            # A1: a warning replaces the keep line, a push the remote would reject
            self.assertEqual(lines[-5:], [
                "",
                f"  raw tag:       up has a different {TAG} ({main[:7]})",
                f"  warning:       up already has a different {TAG}: keep this trail under another tag name, "
                "or delete that tag on up yourself",
                f"  drop it:       git tag -d {TAG}  # undo stops working after this",
                f"  view trail:    git log --oneline {base}..refs/tags/{TAG} --"])
            self.assertFalse([l for l in lines if l.startswith("  keep it:")], lines)
            self.assertIn(CHECKING.format("up", TAG), out.stderr.splitlines())
            self.assertNotIn(main, out.stdout + out.stderr)  # only its first 7 hex digits
            self.assertEqual(remote_refs(remote), remote_before)
            self.assertEqual(bare_git(remote, "rev-parse", f"refs/tags/{TAG}"), main)
            self.assertMoved(repo, raw, out)

    def test_unreachable_or_broken_remote_cannot_be_checked(self):  # Covers: R15, R16, R23, E19 (A1: changed)
        status = f"could not check origin; {TAG} may exist only in this clone"
        with self.subTest("no remote configured"), TidyRepo() as repo:
            standard(repo)
            raw = repo.sha("HEAD")
            out = self.assertTidied(repo.tidy("x"))
            self.assertEqual(out.stdout.splitlines()[-5:], raw_tag_block(status, "origin", repo.short(repo.merge_base())))
            self.assertIn(CHECKING.format("origin", TAG), out.stderr.splitlines())
            self.assertMoved(repo, raw, out)
        with self.subTest("a fake ssh that prints garbage"), TidyRepo() as repo:
            standard(repo)
            raw = repo.sha("HEAD")
            asked = os.path.join(repo.tmp, "asked")
            fake_ssh_remote(repo, f"touch {q(asked)}; printf 'zzzz\\033[31mhostile\\n'")
            out = self.assertTidied(repo.tidy("x"))
            self.assertTrue(os.path.exists(asked), "the push URL was never asked")
            self.assertEqual(out.stdout.splitlines()[-5:], raw_tag_block(status, "origin", repo.short(repo.merge_base())))
            for stream in (out.stdout, out.stderr):  # E20: the remote's output never appears
                self.assertNotIn("hostile", stream)
                self.assertNotIn("\x1b", stream)
                self.assertNotIn("zzzz", stream)
            self.assertMoved(repo, raw, out)
        with self.subTest("a fake ssh that fails, run without a terminal"), TidyRepo() as repo:
            standard(repo)
            raw = repo.sha("HEAD")
            seen = os.path.join(repo.tmp, "seen")
            fake_ssh_remote(repo, f"{{ printf 'prompt=%s\\n' \"${{GIT_TERMINAL_PROMPT-unset}}\"; "
                                  f"printf 'sid=%s\\n' \"$(ps -o sid= -p $$ 2>/dev/null | tr -d ' ')\"; }} "
                                  f"> {q(seen)}; echo boom >&2; exit 1")
            out = self.assertTidied(repo.tidy("x"))
            self.assertEqual(out.stdout.splitlines()[-5:], raw_tag_block(status, "origin", repo.short(repo.merge_base())))
            self.assertNotIn("boom", out.stdout + out.stderr)  # its stderr is discarded
            self.assertTrue(os.path.exists(seen), "the remote was never asked")
            with open(seen, encoding="utf-8") as f:
                facts = dict(line.split("=", 1) for line in f.read().splitlines())
            self.assertEqual(facts["prompt"], "0")  # GIT_TERMINAL_PROMPT=0
            if facts["sid"]:  # its own session: not the test's (ps may be missing)
                self.assertNotEqual(int(facts["sid"]), os.getsid(0))
            self.assertMoved(repo, raw, out)

    def test_hanging_remote_gives_up_after_10_seconds(self):  # Covers: R15, R23, E19 (A1: changed)
        with TidyRepo() as repo:
            standard(repo)
            raw = repo.sha("HEAD")
            marker, pidfile = os.path.join(repo.tmp, "asked"), os.path.join(repo.tmp, "pid")
            fake_ssh_remote(repo, f"touch {q(marker)}; sleep 60 & echo $! > {q(pidfile)}; wait")
            start = time.monotonic()
            out = repo.tidy("x", timeout=60)
            elapsed = time.monotonic() - start
            self.assertTidied(out)
            self.assertTrue(os.path.exists(marker), "the remote was never asked")
            self.assertGreaterEqual(elapsed, 9.5, "git-fold-fixups gave up before 10 s")
            self.assertLess(elapsed, 30)
            status = f"could not check origin; {TAG} may exist only in this clone"
            self.assertEqual(out.stdout.splitlines()[-5:], raw_tag_block(status, "origin", repo.short(repo.merge_base())))
            with open(pidfile) as f:
                pid = int(f.read())
            self.assertTrue(wait_gone(pid), "the hanging server's process group was not killed")
            self.assertMoved(repo, raw, out)

    def test_the_check_asks_the_push_url(self):  # Covers: R15, R18, E32 (A1; A2, A3: changed)
        def two_urls(repo, tag_in):
            """origin fetches from bare repo A and pushes to bare repo B; the raw commit's tag goes into `tag_in`."""
            a = bare_remote(repo)
            b = os.path.join(repo.tmp, "b.git")
            subprocess.run(["git", "init", "-q", "--bare", b], env=ENV, check=True, capture_output=True)
            repo.git("push", "-q", b, "HEAD:refs/heads/feature/x")
            bare_git({"A": a, "B": b}[tag_in], "update-ref", f"refs/tags/{TAG}", repo.sha("HEAD"))
            repo.git("config", "remote.origin.pushurl", b)
            return a, b

        with self.subTest("the push URL has the tag, the fetch URL has not"), TidyRepo() as repo:
            standard(repo)
            raw = repo.sha("HEAD")
            two_urls(repo, "B")
            out = self.assertTidied(repo.tidy("x"))
            self.assertIn(CHECKING.format("origin", TAG), out.stderr.splitlines())
            for label in ("raw tag:", "keep it:", "drop it:", "view trail:"):  # B was asked: the tag is there
                self.assertNotIn(label, out.stdout)
            self.assertMoved(repo, raw, out)
        with self.subTest("the fetch URL has the tag, the push URL has not"), TidyRepo() as repo:
            standard(repo)
            raw = repo.sha("HEAD")
            two_urls(repo, "A")
            out = self.assertTidied(repo.tidy("x"))
            self.assertEqual(out.stdout.splitlines()[-5:],
                             raw_tag_block(f"{TAG} exists only in this clone", "origin", repo.short(repo.merge_base())))
            self.assertMoved(repo, raw, out)
        # A2: a push remote given as a path or URL is asked directly, with no lease and no notes
        with self.subTest("a push remote given as a path"), TidyRepo() as repo:
            standard(repo)
            raw = repo.sha("HEAD")
            _, b = two_urls(repo, "B")  # B holds the tag at the raw commit
            repo.git("config", "branch.feature/x.pushRemote", b)
            out = self.assertTidied(repo.tidy("x"))
            lines = out.stdout.splitlines()
            self.assertIn(CHECKING.format(b, TAG), out.stderr.splitlines())
            self.assertFalse([l for l in lines if l.startswith("  raw tag:")], lines)  # B was asked: it has the tag
            tag_sha = repo.sha("refs/tags/" + TAG)
            # A3 (N6): no remote-tracking ref can exist for a path, so the note gives the lease to use
            self.assertEqual(lines[-2:], [
                f"  push (yours):  git push {q(b)} refs/heads/feature/x:refs/heads/feature/x",
                f"  note: {b} may still have the raw history; if the push above is refused, use git push "
                f"{q(f'--force-with-lease=refs/heads/feature/x:{tag_sha}')} {q(b)} "
                "refs/heads/feature/x:refs/heads/feature/x"])
            self.assertEqual([l for l in lines if l.startswith("  note:")], lines[-1:])  # no N5, no raw-history note
            self.assertMoved(repo, raw, out)
        probe_and_garbage = "touch {}; printf 'zzzz\\033[31mhostile\\n'"
        with self.subTest("an scp-like push remote"), TidyRepo() as repo:
            standard(repo)
            raw = repo.sha("HEAD")
            probe = os.path.join(repo.tmp, "probe")
            repo.git("config", "core.sshCommand", shell_script(repo, "fake-ssh", probe_and_garbage.format(q(probe))))
            repo.git("config", "branch.feature/x.pushRemote", "example.invalid:x.git")
            out = self.assertTidied(repo.tidy("x"))
            self.assertIn(f"  raw tag:       could not check example.invalid:x.git; {TAG} may exist only in this clone",
                          out.stdout.splitlines())
            self.assertTrue(os.path.exists(probe), "the scp-like URL was never asked")
            self.assertNotIn("hostile", out.stdout + out.stderr)
            self.assertMoved(repo, raw, out)
        with self.subTest("a push remote that is neither a remote nor URL-like"), TidyRepo() as repo:
            standard(repo)
            raw = repo.sha("HEAD")
            probe = os.path.join(repo.tmp, "probe")
            repo.git("config", "core.sshCommand", shell_script(repo, "fake-ssh", probe_and_garbage.format(q(probe))))
            repo.git("config", "branch.feature/x.pushRemote", "nosuch")
            out = self.assertTidied(repo.tidy("x"))
            self.assertIn(f"  raw tag:       could not check nosuch; {TAG} may exist only in this clone",
                          out.stdout.splitlines())
            self.assertFalse(os.path.exists(probe), "the fake ssh was run for a name that is not a remote")
            self.assertMoved(repo, raw, out)

    def test_show_and_refusals_never_touch_the_network(self):  # Covers: R15, R16, R23, E26 (A1: changed)
        def hanging_remote(repo):
            marker = os.path.join(repo.tmp, "asked")
            fake_ssh_remote(repo, f"touch {q(marker)}; sleep 60 & wait")
            return marker

        def run_offline(repo, marker, *args):
            start = time.monotonic()
            out = repo.tidy(*args, timeout=60)
            self.assertLess(time.monotonic() - start, 5, f"{args}: took too long")
            self.assertFalse(os.path.exists(marker), f"{args}: the remote was asked")
            self.assertNotIn("git-fold-fixups: checking whether", out.stderr)
            return out

        with self.subTest("--show (preview)"), TidyRepo() as repo:
            standard(repo)
            marker = hanging_remote(repo)
            out = run_offline(repo, marker, "x", "--show")
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertEqual(out.stdout.splitlines()[0], "git-fold-fixups: preview for feature/x; nothing changed")
        with self.subTest("--show (after-view)"), TidyRepo() as repo:
            standard(repo)
            self.assertTidied(repo.tidy("x"))  # no remote yet: the check fails at once
            marker = hanging_remote(repo)
            out = run_offline(repo, marker, "x", "--show")
            self.assertEqual(out.returncode, 0, out.stderr)
            lines = out.stdout.splitlines()
            self.assertEqual(lines[0], f"git-fold-fixups: feature/x next to {TAG}; nothing changed")
            self.assertEqual(lines[-5:], raw_tag_block(f"not checked (--show stays offline); {TAG} may exist only in "
                                                       "this clone", "origin", repo.short(repo.merge_base())))
        with self.subTest("a refusal (M10, dirty tree)"), TidyRepo() as repo:
            standard(repo)
            marker = hanging_remote(repo)
            repo.write({"untracked.txt": "u\n"})
            before = repo.before()
            self.assertRefused(run_offline(repo, marker, "x"), "working tree is not clean", repo, before)
        with self.subTest("a refusal (M23, failing tests)"), TidyRepo() as repo:
            standard(repo)
            marker = hanging_remote(repo)
            before = repo.before()
            self.assertRefused(run_offline(repo, marker, "x", "--test-cmd", "exit 1"), "tests failed", repo, before)
        with self.subTest("nothing to tidy"), TidyRepo() as repo:
            standard(repo, fixups=False)
            marker = hanging_remote(repo)
            for args in (["x"], ["x", "--show"]):
                self.assertNothingToTidy(run_offline(repo, marker, *args), repo)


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

    def test_pipeline_has_the_tidy_step(self):  # Covers: R23; followups-guard-tidy R13
        text = self.read("PIPELINE.md")
        feature = section(text, "### Feature pipeline")
        self.assertIn("~/.claude/bin/git-fold-fixups <feature-slug> --show", feature)
        run = re.search(r"~/\.claude/bin/git-fold-fixups <feature-slug>(?! --show)", feature)
        self.assertTrue(run, "the feature pipeline has no tidy run (only --show)")
        self.assertLess(feature.index("GATE 3"), run.start(), "the tidy step must come after gate 3")
        self.assertIn("the tidy as in feature step 8", section(text, "### Bug pipeline"))
        self.assertIn("Never run the push, keep or drop commands it prints", feature)  # followups-guard-tidy R13

    def test_this_repo_has_a_test_command(self):  # Covers: R14 (followups-guard-tidy)
        with open(os.path.join(ROOT, ".sdlc", "test-cmd"), "rb") as f:
            self.assertEqual(f.read(), b"python3 -m unittest discover -s tests\n")

    def test_tidy_step_lines_fit_120_columns(self):  # Covers: R13 (followups-guard-tidy A1)
        lines = self.read("PIPELINE.md").splitlines()
        start = next((i for i, l in enumerate(lines) if l.lstrip().startswith("8. **Tidy the history**")), None)
        self.assertIsNotNone(start, "PIPELINE.md has no step 8 (Tidy the history)")
        end = next((i for i in range(start, len(lines)) if not lines[i].strip()), len(lines))
        for number in range(start, end):
            self.assertLessEqual(len(lines[number]), 120, f"PIPELINE.md:{number + 1} is {len(lines[number])} long")

    # Covers: R22 (followups-guard-tidy; A1, A2: changed)
    def test_readme_describes_the_network_check_and_push(self):
        tidy = section(self.read("README.md"), "## Tidy the history")
        for phrase in ("no network command except one read-only `git ls-remote` at the end of a successful tidy",
                       "`--show` and refusals never touch the network",
                       "pins the lease to the remote-tracking commit",
                       "`$CLAUDE_CONFIG_DIR/bin/git-fold-fixups`",
                       "undo stops working",
                       "the remote has a different tag of that name",
                       "keep it: git push origin refs/tags/sdlc/x/raw",
                       "drop it: git tag -d sdlc/x/raw # undo stops working after this",
                       # Design, "README.md, Part B": the example's raw-tag line and the refusal sentence
                       "raw tag: sdlc/x/raw exists only in this clone",
                       "`.sdlc/test-cmd` or `.sdlc/test-paths` cannot be used",
                       # A1
                       "`git remote get-url --push`",
                       "a note says so instead of pushing to it",
                       "it warns instead of offering the push",
                       # A2
                       "(with `~` expanded and made absolute)",
                       "A push remote given as a URL or a path is asked directly"):
            self.assertIn(phrase, tidy)
        self.assertNotIn("git push --force-with-lease origin refs/heads/feature/x", tidy)
        self.assertNotIn("names the remote branch the branch tracks", tidy)  # A1: the push no longer follows it

    def test_readme_describes_the_tidy(self):  # Covers: R24
        text = self.read("README.md")
        self.assertIn("## Tidy the history", text.splitlines())
        self.assertTrue("sdlc/<slug>/raw" in text or "sdlc/#lt;slug#gt;/raw" in text)
        self.assertIn("~/.claude/bin/pipeline-runs", text)
        self.assertIn("git rebase", text)
        diagram = text[text.index("```mermaid"):]
        diagram = diagram[:diagram.index("```", 3)]
        self.assertIn("git-fold-fixups", diagram)
        self.assertIn("git-fold-fixups", section(text, "## Design rules"))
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

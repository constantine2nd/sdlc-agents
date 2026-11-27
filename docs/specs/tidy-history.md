# Tidy the branch history at gate 3 (`bin/sdlc-tidy`)
Status: draft · Author: sdlc-spec-writer · Date: 2026-11-27

## Summary
A new script, `bin/sdlc-tidy <slug>`, folds the `fixup!` commits on a feature branch into the commits they fix. It keeps
the raw history as the tag `sdlc/<slug>/raw` and moves the branch only after it has checked that the files are identical
and the tests pass. The orchestrator runs it at gate 3 after the person's OK, so the branch the person pushes reads as
one commit per stage, while the raw record stays one tag away. If any check fails, the script refuses and leaves the
branch, the refs and the working tree as they were. It never pushes.

This is spec 1 of 2. It covers the script, its tests, installing `bin/` scripts, a guard rule, and the gate-3 text in
PIPELINE.md and README.md. Spec 2 (later) changes the agent files and the fix-round rules so that the fixups are made
automatically. Spec 1 works on any branch that already has fixup commits, for example ones made by hand with
`git commit --fixup=<hash>`.

## Context
- `bin/sdlc-runs` (bin/sdlc-runs:1-48) is the only existing `bin/` script: Python 3, standard library only, usage in the
  module docstring (bin/sdlc-runs:2-7), a fatal error via `sys.exit("<message>")` (bin/sdlc-runs:24). Nothing installs it
  today: install.sh links only agents, skills and hooks (install.sh:32-36). The README calls it `bin/sdlc-runs`
  (README.md:90).
- `hooks/guard.py` is the `PreToolUse` hook for every sdlc agent. The rules are module-level regexes (hooks/guard.py:19-20)
  checked against Bash commands (hooks/guard.py:87-93). A denial goes through `deny(reason)` (hooks/guard.py:32-38) with a
  reason that tells the agent to stop and report (hooks/guard.py:90-92). The main session and agents not named `sdlc-*`
  are not governed (hooks/guard.py:79-81).
- The test-path rules are `DEFAULT_TEST_PATHS` (hooks/guard.py:23-29) and `test_patterns(project)` (hooks/guard.py:41-48),
  which reads `<project>/.sdlc/test-paths` (one regex per line, `#` for comments) and falls back to the defaults. The
  defaults include `(^|/)docs/specs/` (hooks/guard.py:28). Importing guard.py is safe: `main()` runs only under
  `if __name__ == "__main__"` (hooks/guard.py:104-105).
- `tests/test_hooks.py` is the only test module: unittest, scripts run as subprocesses with `sys.executable`
  (tests/test_hooks.py:14-17), and a `GitRepo` helper that makes a throwaway repo (tests/test_hooks.py:26-38).
  `GuardBash` (tests/test_hooks.py:41-69) tests the Bash rules.
- CI (.github/workflows/test.yml:8-12) uses Python 3.12, sets only `init.defaultBranch main` globally (no user identity),
  and runs `python -m unittest discover -s tests -v`. The local machine has Python 3.10.12 and git 2.34.1.
- `install.sh` links each source with `link <src> <dst>` (install.sh:16-29). Anything in the way is moved to
  `~/.claude/backups/sdlc-agents-<stamp>/`. `CLAUDE_CONFIG_DIR` overrides `~/.claude` (install.sh:9).
- PIPELINE.md: gate 3 of the feature pipeline is at PIPELINE.md:53-55, the fix round at PIPELINE.md:48-50, and the
  bug pipeline's final gate at PIPELINE.md:69-72. README.md has the pipeline diagram (README.md:15-33), the design rules
  (README.md:38-53), the hooks section (README.md:77-100) and install (README.md:102-115).
- Today the stage agents commit with plain subjects: the test writer "Add tests for <feature>" (agents/sdlc-test-writer.md:38),
  the implementer one commit per step (agents/sdlc-implementer.md:33), the doc writer "Document <feature>"
  (agents/sdlc-doc-writer.md:40), and the debugger the test and then the fix (agents/sdlc-debugger.md:61). The script
  does not depend on these subjects.

Git facts this design relies on (checked with git 2.34.1):
- `git commit --fixup=<hash>` writes the subject `fixup! <target subject>`. Run on a fixup, it writes
  `fixup! fixup! <subject>`. Before git 2.44, `--autosquash` works only with `-i`, so "non-interactive" here means
  `rebase -i --autosquash` with the sequence editor set to `:`.
- An autosquash rebase keeps the hashes of the commits before the first rewritten one. The tidy branch and the raw tag
  therefore fork at the first commit that receives a fixup.
- During a stopped rebase in a linked worktree, `REBASE_HEAD`, `ORIG_HEAD` and `rebase-merge/` sit in that worktree's
  private git dir. The main worktree's state is not touched.
- `git update-ref --stdin` applies all of its lines atomically.

## Goals / Non-goals
Goals
- One command folds every `fixup!` commit into its target and keeps the raw history as a tag.
- The script cannot leave a half-done state: everything is rewritten in a temporary worktree, and the real refs change
  in one atomic step after every check has passed.
- A summary shows what happened and gives the commands to see it again, undo it and push it.
- A preview (`--show`) shows the same view without changing anything.
- The sdlc agents cannot rebase or run the script, except its read-only `--show`. Only the orchestrator tidies, at
  gate 3.

Non-goals (do not build these)
- Interactive conflict resolution. On a conflict the script refuses and the person folds by hand.
- `--rebase-merges`, or support for merge commits in the range.
- Rewording, reordering, or squashing stage commits into each other. `squash!` and `amend!` commits are refused.
- Pushing, fetching, or any other network access.
- Guessing the test command from the project's files.
- CI integration of the script itself.
- An undo command. Undo is a documented `git reset --hard <tag>`.
- Changing the agent files, or the PIPELINE.md fix-round rules that tell agents to make fixup commits (spec 2).
- Moving the branch onto a newer main (no rebase onto a new base). The base stays the merge base.

## Requirements
R1. The script must be `bin/sdlc-tidy` (no extension, mode 100755, shebang `#!/usr/bin/env python3`, standard library
    only, running on Python 3.10 and 3.12 with git 2.34 or newer). Its command line is exactly
    `sdlc-tidy <slug> [--base REF] [--test-cmd CMD | --no-tests] [--timeout SECONDS] [--allow-mixed] [--show]`.
    A missing slug, an unknown option, `--test-cmd` together with `--no-tests`, or a non-positive or non-integer
    `--timeout` is a usage error: exit code 2 and argparse's usage message on stderr. Options must be spelled in full
    (argparse `allow_abbrev=False`), so `--sh` is a usage error, not `--show`. The guard relies on this (R21).
R2. The slug must be one path component (no `/`), and `git check-ref-format refs/tags/sdlc/<slug>/raw` must succeed.
    Otherwise the script refuses (message M1). The raw tag name is always `sdlc/<slug>/raw` (`<tag>` below).
R3. Before anything else, the script must check, in this order: it is inside a git work tree (M2); no rebase, merge,
    cherry-pick, revert or bisect is in progress (M4; checked before M3 because a stopped rebase detaches HEAD); HEAD is
    on a branch, not detached (M3); the branch is not `main` or `master` (M5); the base can be determined (M6, M7, M8).
    The base is the merge base of HEAD and the `--base` ref,
    or of HEAD and the first existing local branch among `main` and `master`.
R4. The range is `<base>..HEAD`. A fixup commit is a commit whose subject starts with `fixup! `. If the range has no
    fixup commit, the script prints the "nothing to tidy" line (message N1) on stdout and exits 0. It creates no tag and
    changes nothing. This check comes before every check in R5 to R10, so a re-run after a successful tidy also says
    "nothing to tidy".
R5. If `refs/tags/<tag>` already exists, the script refuses (M9). It never overwrites the tag and never picks another name.
R6. The working tree must be clean: `git status --porcelain --untracked-files=normal` prints nothing (ignored files are
    allowed). Otherwise the script refuses (M10) and lists up to 10 status lines.
R7. The test command is `--test-cmd CMD` if given. Otherwise it is the first line of `<toplevel>/.sdlc/test-cmd` that is
    not empty and does not start with `#`, stripped. With `--no-tests` no tests run, and the summary says so. With
    none of these, the script refuses (M11). This check is skipped with `--show`.
R8. The range must be linear: a commit with more than one parent refuses (M12). A commit whose subject starts with
    `squash! ` or `amend! `, or a fixup whose subject has one of those after its `fixup! ` prefixes, refuses (M13).
R9. Each fixup's target is resolved the way git's autosquash does it, and the script refuses whenever git would
    guess. Let `p` be the subject with every leading `fixup! ` removed. Look only at the commits in the range that come
    before the fixup:
    (a) If one or more non-fixup commits have exactly the subject `p`: if there is exactly one, it is the target;
        if there are several, refuse (M17).
    (b) Otherwise, if `p` has no space and `git rev-parse --verify -q <p>^{commit}` resolves it: if that commit is
        in the range and earlier, it is the target (a fixup there resolves to that fixup's own target); if it is in the
        range but not earlier, refuse (M16); if it is not in the range, refuse (M15).
    (c) Otherwise, if exactly one earlier non-fixup commit's subject starts with `p`, it is the target. If several do,
        refuse (M17).
    (d) Otherwise refuse (M14).
    A fixup of a fixup ends up with the root non-fixup commit as its target.
R10. Each fixup's changed files (`git diff-tree --no-commit-id --name-only -r --no-renames <fixup>`) are sorted into
    roles: **spec** if the path matches `(^|/)docs/specs/`; otherwise **tests** if it matches any pattern from guard.py's
    `test_patterns(<toplevel>)` (`.sdlc/test-paths` or the defaults); otherwise **code/docs**. A fixup with files in more
    than one role refuses (M18) unless `--allow-mixed` is given. The patterns are loaded from `hooks/guard.py`, found
    next to the script's real path (`os.path.realpath(__file__)/../../hooks/guard.py`), not copied.
R11. The rewrite must happen in a temporary detached worktree, made with `git worktree add --detach <tmp> HEAD` in a
    new `tempfile.mkdtemp(prefix="sdlc-tidy-")` directory, by running `git rebase -i --autosquash <base>` there. The
    environment sets `GIT_EDITOR=:` and `GIT_SEQUENCE_EDITOR=:`. Every git command that writes (worktree add and remove,
    rebase, rebase --abort, update-ref) gets the overrides in "Determinism" below. If the rebase exits non-zero or a
    rebase is still in progress, the script runs `git rebase --abort` in the worktree and refuses (M19), naming the
    commit in `REBASE_HEAD`.
R12. After the rebase, the commits in `<base>..<new tip>` must be the non-fixup commits of the range, in the same
    order, each with the same full message (`%B`) and the same author (`%an <%ae> %ad`) as the original. Otherwise the
    script refuses (M20).
R13. The new tip's tree must equal the raw HEAD's tree (`<sha>^{tree}`). Otherwise the script refuses (M21) and lists
    the paths from `git diff --name-only <raw> <new>`.
R14. Unless `--no-tests` is given, the script runs the test command with `/bin/sh -c` in the real working tree (the
    top level), after R13 has passed. That tree is byte-for-byte the tidied tree. The command runs in its own process
    group (`start_new_session=True`), with its stdout and stderr captured to a temporary file. Before it starts, the
    script prints `sdlc-tidy: running tests: <cmd>` on stderr. The outcome:
    - exit 126 or 127: refuse (M22);
    - any other non-zero exit: refuse (M23), followed by the last 30 lines of the output;
    - still running after `--timeout` seconds (default 1800): kill the process group and refuse (M24);
    - exit 0, but `git status --porcelain --untracked-files=no` is not empty afterwards: refuse (M25) and list the paths.
R15. When every check has passed, the script makes the change in one `git update-ref --stdin -m "sdlc-tidy <slug>"`
    call with exactly two lines: `create refs/tags/<tag> <raw>` and `update refs/heads/<branch> <new> <raw>`. The tag
    is lightweight and points at the raw HEAD. If the call fails, the script refuses (M26). No other ref, the index and
    the working tree are left alone (the tree is identical, so the index and files already match the new tip).
R16. Whenever the script refuses, or is interrupted (SIGINT or SIGTERM), the branch, HEAD, every ref, the index and the
    working tree must be exactly as before, apart from changes the test command made to the files itself (R14, M25).
    The temporary worktree must be gone: no entry is left in `git worktree list` and the temporary folder is deleted.
    This cleanup runs in a `finally` block. A refusal exits 1. An interrupt kills the test command's process group,
    prints `sdlc-tidy: interrupted; nothing was changed` on stderr, and exits 130.
R17. The script must never run `git push`, `git fetch` or any other network command. It never deletes or moves an
    existing tag, and it never moves the raw tag once it exists.
R18. After a successful tidy, the script prints the summary in "Output formats" on stdout and exits 0. The summary has
    the graph, the counts line, the files-identical line, the test line, the fold map, the commands, and the
    pushed-branch note when it applies.
R19. `sdlc-tidy <slug> --show` changes nothing and never creates a tag or a worktree. It runs the R2-R3 checks and then:
    - if the range has fixups, it runs the R8-R10 checks (refusing the same way) and prints the preview;
    - else, if `<tag>` exists, it prints the after-view computed from the tag;
    - else it prints N1 and exits 0.
    It skips R5-R7. When the range has fixups and the tag already exists, the preview includes the tag-exists note.
    No combination of flags with `--show` changes state. `--test-cmd`, `--no-tests` and `--timeout` are still
    validated as in R1, but are otherwise ignored, and the test command never runs. `--base` and `--allow-mixed` only
    change what is shown. `--show` never reaches R11-R15.
R20. Every refusal prints on stderr a first line that starts with `sdlc-tidy: refused: ` followed by the message text
    from the "Messages" table. Detail lines, if any, follow, each indented two spaces. Nothing about a refusal goes to
    stdout.
R21. `hooks/guard.py` must deny every sdlc agent:
    (a) `git rebase` with any options, including `-c`/`-C` before the subcommand;
    (b) any run of `sdlc-tidy` that is not a `--show` run.
    A run is a match of `sdlc-tidy` in command position: at the start of the command, or after `;`, `&`, `|`, `(`, a
    backtick, a newline or `$(`. Any path prefix is allowed, and so are leading `VAR=value` assignments and a
    `python`/`python3`/`sh`/`bash`/`env` launcher with its options. A run counts as `--show` only if its arguments
    contain a token exactly equal to `--show`. The arguments are the text from the match up to the next `;`, `&`, `|`,
    backtick, `)` or newline, split with `shlex.split`. If that text cannot be split (for example an unclosed quote,
    or a separator inside quotes that cut it), the run is denied. Every run in one command must pass on its own. So
    `sdlc-tidy x --show` passes, while `sdlc-tidy x --test-cmd "echo --show"`, `sdlc-tidy x --test-cmd=--show`,
    `sdlc-tidy x --sh` and `sdlc-tidy x --show; sdlc-tidy x` are denied. By R19, no flag combined with `--show`
    changes state, so a `--show` run with any other flags passes. Commands that only mention the script or the word
    "rebase" pass, for example `cat bin/sdlc-tidy`, `git log -p bin/sdlc-tidy` and `git pull --rebase`. The main
    session and agents not named `sdlc-*` are not governed. The reason text is given in the Design.
R22. `install.sh` must link every file in `bin/` into `$CLAUDE_DIR/bin/` (creating the folder), with the existing
    `link` function, so that `~/.claude/bin/sdlc-tidy` and `~/.claude/bin/sdlc-runs` exist after install.
R23. PIPELINE.md must have a tidy step after gate 3 of the feature pipeline, and the bug pipeline's final gate must
    refer to it. Both use the text in "PIPELINE.md text" below.
R24. README.md must describe the tidy step: the diagram, a design-rules row, the guard bullet, a "Tidy the history"
    section, the installed `~/.claude/bin/` paths, and install.sh linking `bin/` scripts.
R25. The new tests must need no network, no global git identity and no global or system git config. They set
    `GIT_CONFIG_GLOBAL=/dev/null` and `GIT_CONFIG_NOSYSTEM=1`, plus a repo-local `user.name`, `user.email` and
    `commit.gpgsign=false`. `python -m unittest discover -s tests -v` must pick them up with no CI change.

## Design

### Files
| File | Change |
|---|---|
| `bin/sdlc-tidy` (new) | The script. Mode 100755. |
| `hooks/guard.py` | Rule 4: deny `git rebase` and any `sdlc-tidy` run other than `--show`. |
| `install.sh` | Link `bin/*` into `$CLAUDE_DIR/bin/`. |
| `PIPELINE.md` | Tidy step at gate 3, and a reference to it from the bug pipeline. |
| `README.md` | Diagram, design rule, guard bullet, new section, install text. |
| `tests/test_tidy.py` (new) | Script tests plus the doc checks. |
| `tests/test_install.py` (new) | The install test. |
| `tests/test_hooks.py` | New `GuardBash` cases for rule 4. |

### Conventions to follow
- Script style: module docstring with `Usage:` (bin/sdlc-runs:2-7); `def main(argv)` plus `if __name__ == "__main__":`
  (bin/sdlc-runs:14, 47-48); standard library only. Use `argparse` with `prog="sdlc-tidy"` and
  `allow_abbrev=False` (it gives exit 2 on usage errors, which R1 needs).
- Regex rules are module-level constants in guard.py (hooks/guard.py:19-20). Deny reasons say what is denied and
  "Stop and report: ..." (hooks/guard.py:90).
- Tests: unittest classes, scripts run with `subprocess.run([sys.executable, SCRIPT, ...], capture_output=True, ...)`
  and a timeout (tests/test_hooks.py:14-17), and throwaway repos under `tempfile.TemporaryDirectory()`
  (tests/test_hooks.py:26-38). Test names are sentences: `test_<what happens>` (tests/test_hooks.py:46-69).
- install.sh: `run mkdir -p` and then a `for` loop calling `link` (install.sh:32-34).

### Determinism (E17)
Every git command that writes is run as `git -C <dir> <OVERRIDES> <subcommand> ...`, where OVERRIDES is:
```
-c core.hooksPath=/dev/null -c commit.gpgsign=false -c gc.auto=0 -c core.editor=: -c sequence.editor=:
-c rebase.autoSquash=true -c rebase.autoStash=false -c rebase.updateRefs=false -c rebase.forkPoint=false
-c rebase.missingCommitsCheck=ignore -c rebase.abbreviateCommands=false -c advice.detachedHead=false
```
The rebase environment also sets `GIT_EDITOR=:` and `GIT_SEQUENCE_EDITOR=:`. Environment variables beat config, so the
user's own `GIT_SEQUENCE_EDITOR` must be overridden. The command is `git rebase -i --autosquash --no-fork-point <base>`.
Git 2.34 ignores `rebase.updateRefs`, which is harmless; do not use the `--no-update-refs` flag (2.38 and newer only).
Read-only git calls that render output use `--no-pager`, `--color=never` and `-c log.showSignature=false`.

### Order of operations (tidy mode)
1. Parse args (R1). Validate the slug (R2).
2. Pre-checks (R3): work tree; operations in progress (look for `rebase-merge`, `rebase-apply`, `MERGE_HEAD`,
   `CHERRY_PICK_HEAD`, `REVERT_HEAD` and `BISECT_LOG` via `git rev-parse --git-path <name>`); attached HEAD;
   not main/master; base.
3. List the range (`git rev-list --reverse --topo-order --parents <base>..HEAD`), with each commit's subject. If there
   is no fixup, print N1 and exit 0 (R4).
4. Tag exists? (R5). Clean tree? (R6). Test command? (R7).
5. Plan: merges and squash/amend (R8); resolve the targets (R9); sort into roles (R10). The plan is the ordered list of
   non-fixup commits, each with the fixups (in branch order) that fold into it.
6. Make the temporary worktree; rebase (R11); check the result against the plan (R12); compare the trees (R13).
7. Run the tests in the real working tree (R14).
8. Run the atomic update-ref (R15).
9. `finally`: if a rebase is in progress in the worktree, abort it; `git worktree remove --force <tmp>`;
   `git worktree prune`; remove the temporary folder (R16).
10. Print the summary (R18).

SIGTERM is turned into `KeyboardInterrupt` with `signal.signal`. `KeyboardInterrupt` is caught in `main`: kill the test
process group if one is running (`os.killpg(pgid, SIGKILL)`), run the cleanup, print the interrupt line, and exit 130.
Refusals are an exception (for example `class Refused(Exception)` carrying the message and the detail lines), caught in
`main`. It prints the R20 lines and exits 1. The internal function names are not part of the interface: tests treat the
script as a black box.

### Messages
`<branch>` is the branch's short name. `<base>` is the merge base, abbreviated with `git rev-parse --short`; every
`<short>` is abbreviated the same way. `<tag>` is `sdlc/<slug>/raw`. `<subject>` is a commit's subject line. Tests
assert on the **key phrase** column (plus the `sdlc-tidy: refused: ` prefix). The full text is what the script prints.

| ID | Full text (after `sdlc-tidy: refused: `) | Key phrase |
|---|---|---|
| M1 | `"<slug>" is not a valid slug (one path component, and refs/tags/sdlc/<slug>/raw must be a valid ref)` | `is not a valid slug` |
| M2 | `not inside a git work tree` | `not inside a git work tree` |
| M3 | `HEAD is detached; check out the feature branch first` | `HEAD is detached` |
| M4 | `a <op> is in progress; finish or abort it first` (`<op>` is rebase, merge, cherry-pick, revert or bisect) | `is in progress` |
| M5 | `on <branch>; sdlc-tidy only tidies a feature branch` | `only tidies a feature branch` |
| M6 | `no base: neither main nor master exists; pass --base <ref>` | `no base` |
| M7 | `--base <ref> is not a commit` | `is not a commit` |
| M8 | `<ref> and <branch> have no common history` | `no common history` |
| M9 | `tag <tag> already exists (at <short>); choose another slug or remove the tag yourself` | `already exists` |
| M10 | `the working tree is not clean; commit or stash first` + up to 10 status lines | `working tree is not clean` |
| M11 | `no test command: add .sdlc/test-cmd, or pass --test-cmd "<command>" or --no-tests` | `no test command` |
| M12 | `merge commit <short> in <base>..<branch>; sdlc-tidy needs a linear branch` | `merge commit` |
| M13 | `<short> "<subject>" is a squash!/amend! commit; sdlc-tidy folds only fixup! commits` | `folds only fixup! commits` |
| M14 | `fixup <short> "<subject>": no earlier commit in <base>..<branch> matches "<p>"` | `no earlier commit` |
| M15 | `fixup <short> "<subject>": its target <p> is not in <base>..<branch>` | `is not in` |
| M16 | `fixup <short> "<subject>": its target <p> comes after it` | `comes after it` |
| M17 | `fixup <short> "<subject>": "<p>" matches more than one commit (<s1>, <s2>, ...)` | `matches more than one commit` |
| M18 | `fixup <short> touches more than one role; split it or pass --allow-mixed` + one detail line per role it touches, in the order spec, tests, code/docs: `<role>: <path>, <path>` | `touches more than one role` |
| M19 | `the rebase stopped at <short> "<subject>"; fold it by hand` (without `REBASE_HEAD`: `the rebase failed`, plus the last 10 lines of git's output) | `the rebase stopped at` / `the rebase failed` |
| M20 | `the rebase result differs from the plan: <detail>` | `differs from the plan` |
| M21 | `the tidied files differ from the raw history` + one line per differing path | `differ from the raw history` |
| M22 | `test command not runnable (exit <n>): <cmd>` | `test command not runnable` |
| M23 | `tests failed (exit <n>): <cmd>; the files are identical to the branch as it is, so they fail there too` + the last 30 output lines | `tests failed` |
| M24 | `tests did not finish within <N>s: <cmd>` | `did not finish within` |
| M25 | `the test command changed tracked files; the branch and tags are unchanged` + one line per path | `changed tracked files` |
| M26 | `update failed: <first line of git's stderr>` | `update failed` |

Non-refusal lines:
- N1 (stdout, exit 0): `sdlc-tidy: nothing to tidy on <branch> (no fixup! commits after <base>)`
- Interrupt (stderr, exit 130): `sdlc-tidy: interrupted; nothing was changed`
- Progress (stderr): `sdlc-tidy: running tests: <cmd>`

### Output formats
stdout is written as UTF-8 (`sys.stdout.reconfigure(encoding="utf-8")` at start-up). Tests decode it as UTF-8.

**Graph.** The script runs
`git --no-pager -c log.showSignature=false log --graph --topo-order --boundary --color=never --decorate=short --format=<fmt> <tips> ^<base>`,
where the tips are `<branch> <tag>` in the summary and after-view, and `HEAD` in the preview. Each commit line is shown
as git's graph prefix followed by `<short><decorations> <subject>`, as `--oneline --decorate=short` would show it. To
know which commit a line belongs to, `<fmt>` may carry the full hash in a marker that the script removes before
printing. Each graph line is indented two spaces. Shortening applies only in the summary and the after-view: the
"raw-only" commits are those in `git rev-list <tag> ^<branch>`. If there are more than 5 of them, keep the first and
the last raw-only commit lines. Replace everything between them with one line: the graph prefix of the first hidden
commit line with its `*` replaced by `:`, followed by `… <K> more raw commits`, where K is the number of hidden commits.
With 5 or fewer, nothing is shortened. The preview is never shortened.

**Summary after a successful tidy** (stdout), line by line, with blank lines exactly as shown:
```
sdlc-tidy: tidied <branch>; raw history kept as <tag>

  <graph lines>

  <N> commits → <M>
  final files identical to <tag> ✓
  tests: passed (<cmd>)                        ← or: tests: skipped (--no-tests)

  fold map (tidy ← original + fixups):
    <tidy> ← <orig> + <fix1> + <fix2>  <subject>
    <tidy> ← <orig>  <subject>                 ← a commit with no fixups (it stays in place, its diff unchanged)

  see it again:  git log --graph --oneline --boundary <base>..<branch> <base>..<tag>
                 sdlc-tidy <slug> --show
  undo:          git reset --hard <tag>
  push (yours):  git push --force-with-lease <remote> <branch>
                 git push <remote> <tag>
  note: <remote>/<branch> still has the raw history; the first push above replaces it
```
- N = `git rev-list --count <base>..<tag>`; M = `git rev-list --count <base>..<branch>`.
- The fold map has one line per tidy commit, oldest first. The fixups are listed in branch order, including
  fixups of fixups. `<subject>` is the original commit's subject, after two spaces.
- `<remote>` is `git config branch.<branch>.remote` if it is set, otherwise `origin`.
- The `note:` line appears only if `refs/remotes/<remote>/<branch>` exists (E15).
- The `←` text after the code lines above is explanation, not output.

**Preview** (`--show` when the branch has fixups):
```
sdlc-tidy: preview for <branch>; nothing changed

  <graph lines of HEAD from base>

  <N> commits → <M>
  tests: not run (--show)

  fold map (original + fixups, to be folded):
    <orig> + <fix1>  <subject>
    <orig>  <subject>

  run it:        sdlc-tidy <slug>
  note: tag <tag> already exists; sdlc-tidy <slug> would refuse
```
Here N is the commit count of `<base>..HEAD` and M is N minus the number of fixups. The `note:` line appears only if the
tag exists.

**After-view** (`--show` with no fixups, when the tag exists). It is the summary layout with these differences:
- the header is `sdlc-tidy: <branch> next to <tag>; nothing changed`;
- the base is the merge base of the base ref and the tag;
- the plan is computed from `<base>..<tag>`;
- the files line is `final files identical to <tag> ✓` if HEAD's tree equals the tag's tree, else
  `final files differ from <tag> ✗ (the branch changed after the tidy)`;
- the test line is `tests: not run (--show)`;
- in the fold map, the tidy hash at position i is the i-th commit of `<base>..<branch>` if its full message equals the
  i-th planned commit's message, else `?` repeated to the width of `<orig>`;
- the pushed-branch note is omitted.

### Guard rule (R21)
Add `import shlex`, and add these beside PUSH_OR_PR and COMMIT in hooks/guard.py:
```python
REBASE = re.compile(r"\bgit\b(?:\s+-[cC]\s+\S+)*\s+rebase\b")
TIDY = re.compile(r"(?:^|[;&|(`\n]|\$\()\s*(?:\w+=\S*\s+)*"
                  r"(?:(?:python3?|bash|sh|env)\s+(?:-\S+\s+)*(?:\w+=\S*\s+)*)?(?:\S*/)?sdlc-tidy\b")
END_OF_COMMAND = re.compile(r"[;&|`)\n]")


def tidy_changes_state(command):
    """True if any sdlc-tidy run in the command is not a read-only --show run."""
    for m in TIDY.finditer(command):
        rest = command[m.end():]
        end = END_OF_COMMAND.search(rest)
        try:
            tokens = shlex.split(rest[:end.start()] if end else rest)
        except ValueError:
            return True  # can't tell what it runs: deny
        if "--show" not in tokens:
            return True
    return False
```
In `main()`, inside the Bash branch and after the push and commit rules:
```python
if REBASE.search(command) or tidy_changes_state(command):
    deny(f"{agent} may not rebase or run sdlc-tidy (only `sdlc-tidy <slug> --show` is allowed). Stop and report: "
         "the orchestrator tidies the history at the final gate, after the person's OK.")
```
Add rule 4 to the module docstring: "No sdlc agent may rebase or run sdlc-tidy, except the read-only
`sdlc-tidy <slug> --show` (the orchestrator tidies at the final gate)."

This rule has been checked against every command in the GuardBash test rows below (all deny/allow outcomes as listed).
A `--show` run that only fails to parse is denied. That costs a read-only call (for example `--test-cmd "a|b"`, which
`--show` ignores anyway) and never lets a real tidy through.

### install.sh (R22)
After the hooks link (install.sh:35-36):
```bash
run mkdir -p "$CLAUDE_DIR/bin"
for f in "$REPO"/bin/*; do link "$f" "$CLAUDE_DIR/bin/$(basename "$f")"; done
```
Change the header comment (install.sh:2) to "Link the sdlc agents, skills, hooks and bin scripts into ~/.claude, ...".

### PIPELINE.md text (R23)
Replace PIPELINE.md:53-55 (feature step 7) with:
```
7. **sdlc-doc-writer**: pass the spec path and the base branch.
   → **GATE 3:** show me a summary: commits on the branch, R#/E# coverage, test results, the assumptions
   made along the way, and docs changed. If the branch has `fixup!` commits, add the preview from
   `~/.claude/bin/sdlc-tidy <feature-slug> --show`. Don't push or open a PR. I do that (or the project's `/project-integrate`).
8. **Tidy the history**, only if the branch has `fixup!` commits and only after my OK at gate 3: run
   `~/.claude/bin/sdlc-tidy <feature-slug>` yourself, in the main session (sdlc agents may only run its `--show`; the
   guard denies the rest).
   It folds each fixup into its commit, keeps the raw history as the tag `sdlc/<feature-slug>/raw`, and moves the branch
   only if the files are identical and the tests pass. It reads the test command from the project's `.sdlc/test-cmd`;
   if there is none, pass the command the reviewer ran with `--test-cmd "<command>"`. Use `--no-tests` only if I ask.
   Show me its summary as printed. If it refuses, show me the reason and stop: it changed nothing. Never run the push
   commands it prints; they are mine. To undo, I run the `git reset --hard` line it prints.
```
In the bug pipeline (PIPELINE.md:71), change "then **GATE:** a summary as in gate 3." to "then **GATE:** a summary as
in gate 3, and the tidy as in feature step 8 (slug: the spec's slug if the debugger named a spec, else the branch name
after its last `/`)."

### README.md (R24)
- Diagram (README.md:32): replace the G3 line with
  ```
      D --> G3{{Gate 3<br/>person reviews}}
      G3 -- OK --> TD[sdlc-tidy<br/>fold the fixups, keep sdlc/#lt;slug#gt;/raw]
      TD --> P([person pushes, opens the PR])
  ```
- Design rules table: add the row
  `| **Clean history, raw kept** | Corrections made as \`git commit --fixup\` commits are folded into the commits they fix at the end, after the person's OK, by \`sdlc-tidy\`. The raw history stays as a tag, and the branch moves only if the files are identical and the tests pass. |`
- Hooks section (README.md:82-85): add to the guard bullet that it also denies every sdlc agent `git rebase` and any
  `sdlc-tidy` run other than the read-only `sdlc-tidy <slug> --show`.
- README.md:90: `bin/sdlc-runs` becomes `~/.claude/bin/sdlc-runs` (installed by install.sh).
- A new section `## Tidy the history`, after "Hooks and run log", containing: what it does (one paragraph); the usage
  line from R1; a flags table (`--base`, `--test-cmd`, `--no-tests`, `--timeout`, `--allow-mixed`, `--show`);
  `.sdlc/test-cmd` (one line, committed or git-ignored, because an untracked file makes the tree dirty); an example
  summary in the "Output formats" layout; undo with `git reset --hard sdlc/<slug>/raw`; and that it never pushes.
- Install section (README.md:110): "links the agents, skills, hooks and `bin/` scripts into `~/.claude`".

### Test helpers (tests/test_tidy.py)
- `TIDY = os.path.join(ROOT, "bin", "sdlc-tidy")`, run as `[sys.executable, TIDY, ...]` with `cwd=<repo>`,
  `capture_output=True`, `encoding="utf-8"`, timeout 120.
- `ENV = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")`, used for every git and script call.
  To check that no global identity is needed, also set `HOME` to an empty temporary folder.
- `TidyRepo` (context manager): `git init -q -b main`; local `user.name`, `user.email`, `commit.gpgsign=false`; a base
  commit on main; `git checkout -q -b feature/x`. Methods: `commit(path_to_content: dict, message)`,
  `fixup(target_sha, path_to_content)` (runs `git commit -q --fixup=<sha>`), `sha(rev)`, `git(*args)` and
  `snapshot()`. `snapshot()` returns: the output of `git for-each-ref --format=%(refname) %(objectname)`;
  `git symbolic-ref -q HEAD`; `git rev-parse HEAD`; `git status --porcelain --untracked-files=all`;
  `git worktree list --porcelain`; and the bytes of `.git/index`. A test that expects "nothing changed" asserts
  `snapshot()` is equal before and after.
- A standard feature branch fixture: commits "Add spec for x" (docs/specs/x.md), "Add tests for x" (tests/test_x.py),
  "Implement x" (x.py), "Document x" (README.md), then fixups of the spec, tests and implementation commits, each
  touching only that commit's file. Also `.sdlc/test-cmd` containing `true` (committed in the base commit).

## Edge cases
E1. On `main` or `master` → M5, exit 1, nothing changed.
E2. The working tree has a modified tracked file, a staged change, or an untracked non-ignored file → M10 listing them;
    an ignored untracked file is allowed.
E3. HEAD detached → M3. A rebase, merge, cherry-pick, revert or bisect in progress → M4. This is checked before M3 and
    before E2, so a stopped rebase (detached HEAD) and a conflicted merge (dirty tree) both report M4.
E4. `sdlc/<slug>/raw` already exists and the branch has fixups → M9; the tag keeps its value.
E5. No fixup commits in the range, including a re-run right after a successful tidy when the tag exists → N1, exit 0,
    no tag created. An empty range (HEAD is the base) also gives N1.
E6. Fixup target problems: no earlier match → M14; the hash form names a commit on main → M15; the hash form names a
    later commit in the range → M16; the subject matches two earlier commits → M17; a fixup of a fixup
    (`fixup! fixup! X`, or `fixup! <hash of a fixup>`) → folds into the root commit X, and the summary lists it under X.
E7. Non-fixup commits between or after the stage commits (for example a "wip" commit) → kept in their original order,
    message and author, shown in the fold map with no `+`.
E8. Folding causes a conflict → the rebase is aborted, M19 names the fixup (`REBASE_HEAD`), nothing changed, no
    temporary worktree is left.
E9. A fixup touching files of two roles (for example `tests/test_x.py` and `x.py`) → M18 with the detail lines;
    with `--allow-mixed` the tidy goes ahead. With `.sdlc/test-paths` listing `^checks/`, `checks/a.js` counts as tests
    and `tests/test_x.py` counts as code/docs.
E10. A merge commit in the range → M12.
E11. The rebase succeeds but the tree differs from the raw HEAD (for example because of a user merge driver) → M21
     listing the paths; nothing changed.
E12. The tests fail → M23 with the output tail. Because the files are identical, they also fail on the raw branch; the
     message says so. Nothing changed.
E13. The test command is missing → M11. It cannot be run (exit 126 or 127) → M22. It runs longer than `--timeout` →
     its process group is killed, then M24.
E14. The tests pass but modify a tracked file → M25 listing it. The branch and tags are unchanged; the file stays as
     the tests left it.
E15. `refs/remotes/<remote>/<branch>` exists → the summary's `note:` line. Nothing is pushed.
E16. A slug containing `/`, a space, `..`, or ending in `.lock` → M1.
E17. The user's git setup has failing hooks (`core.hooksPath` with failing `post-checkout`, `pre-commit`,
     `post-rewrite` and `reference-transaction` hooks), `commit.gpgsign=true` with `gpg.program=false`,
     `rebase.autoSquash=false`, `rebase.instructionFormat`, and `GIT_EDITOR=false` / `GIT_SEQUENCE_EDITOR=false` in
     the environment → the tidy succeeds exactly as without them.
E18. SIGINT or SIGTERM during the test run → the test process group is killed, the temporary worktree is removed, the
     interrupt line is printed, exit 130, nothing changed.
E19. A bug-pipeline branch with only the debugger's commits ("Add regression test for <bug>", then "Fix <bug>") and a
     fixup of the fix → 3 commits become 2, with the same behaviour as a feature branch.

## Test plan
All script tests live in `tests/test_tidy.py` (new) and are black-box: they run the script as a subprocess in a
`TidyRepo`. Every test that expects a refusal also asserts: exit code 1; stderr's first line starts with
`sdlc-tidy: refused: ` and contains the key phrase; stdout is empty; `snapshot()` is unchanged; `git worktree list`
has one entry; `refs/tags/sdlc/x/raw` does not exist (unless the test made it).

| Test | Covers (R#/E#) | Type | File |
|---|---|---|---|
| `Usage.test_missing_slug_or_bad_flags_exit_2` (no slug; `--test-cmd x --no-tests`; `--timeout 0`; `--bogus`; `--sh` is not taken for `--show`) | R1 | integration | tests/test_tidy.py |
| `Usage.test_invalid_slug_is_refused` (`a/b`, `a b`, `a..b`, `x.lock`) | R2, E16 | integration | tests/test_tidy.py |
| `Prechecks.test_outside_a_git_repo_is_refused` | R3 | integration | tests/test_tidy.py |
| `Prechecks.test_on_main_or_master_is_refused` | R3, E1 | integration | tests/test_tidy.py |
| `Prechecks.test_detached_head_is_refused` | R3, E3 | integration | tests/test_tidy.py |
| `Prechecks.test_operation_in_progress_is_refused` (a conflicted `git merge`; a stopped `git rebase -i`) | R3, E3 | integration | tests/test_tidy.py |
| `Prechecks.test_base_defaults_to_main_then_master_and_base_flag_overrides` (master-only repo works; no main/master → M6; `--base nope` → M7; `--base` an orphan branch → M8) | R3 | integration | tests/test_tidy.py |
| `Prechecks.test_nothing_to_tidy_exits_0_and_creates_no_tag` (also an empty range) | R4, E5 | integration | tests/test_tidy.py |
| `Prechecks.test_rerun_after_success_says_nothing_to_tidy` (the tag exists, no fixups → N1, not M9) | R4, R5, E5 | integration | tests/test_tidy.py |
| `Prechecks.test_existing_tag_is_refused_and_kept` | R5, E4 | integration | tests/test_tidy.py |
| `Prechecks.test_dirty_tree_is_refused_but_ignored_files_are_fine` (modified, staged, untracked; then a file in `.gitignore` passes) | R6, E2 | integration | tests/test_tidy.py |
| `Prechecks.test_test_command_from_file_and_flag_overrides_it` (the file says `false`, `--test-cmd true` passes; comment and blank lines in the file are skipped) | R7 | integration | tests/test_tidy.py |
| `Prechecks.test_no_test_command_is_refused` | R7, E13 | integration | tests/test_tidy.py |
| `Plan.test_merge_commit_in_range_is_refused` | R8, E10 | integration | tests/test_tidy.py |
| `Plan.test_squash_and_amend_commits_are_refused` (`git commit --squash=`, `--fixup=amend:`) | R8 | integration | tests/test_tidy.py |
| `Plan.test_fixup_with_no_earlier_match_is_refused` | R9, E6 | integration | tests/test_tidy.py |
| `Plan.test_fixup_naming_a_commit_on_main_is_refused` (`fixup! <hash of a main commit>`) | R9, E6 | integration | tests/test_tidy.py |
| `Plan.test_fixup_naming_a_later_commit_is_refused` | R9, E6 | integration | tests/test_tidy.py |
| `Plan.test_ambiguous_subject_is_refused` (two commits "Fix review findings", then a fixup of either one) | R9, E6 | integration | tests/test_tidy.py |
| `Plan.test_fixup_of_a_fixup_folds_into_the_root` (both `--fixup=<fixup hash>` and a `fixup! <short hash>` subject) | R9, E6 | integration | tests/test_tidy.py |
| `Plan.test_mixed_role_fixup_is_refused_unless_allowed` (spec+code, tests+code; then `--allow-mixed` succeeds) | R10, E9 | integration | tests/test_tidy.py |
| `Plan.test_roles_follow_project_test_paths` (`.sdlc/test-paths` = `^checks/`) | R10, E9 | integration | tests/test_tidy.py |
| `Tidy.test_folds_fixups_into_their_commits` (standard fixture: exit 0; 7 → 4 commits; messages and authors equal the originals; the new tip's tree equals the tag's; the tag is at the old HEAD; the branch moved; `git status` clean; one worktree) | R11, R12, R13, R15, R18 | integration | tests/test_tidy.py |
| `Tidy.test_non_fixup_commits_stay_in_place` | R12, E7 | integration | tests/test_tidy.py |
| `Tidy.test_bug_pipeline_branch` | R11, E19 | integration | tests/test_tidy.py |
| `Tidy.test_conflict_aborts_and_changes_nothing` (S1 f=b, S2 f=c, fixup of S1 f=d) | R11, R16, E8 | integration | tests/test_tidy.py |
| `Tidy.test_tree_difference_is_refused` (base commits `f` and `.gitattributes` with `f merge=evil`. Local config `merge.evil.driver` = `git merge-file %A %O %B; rc=$?; [ -e <tmp>/done ] \|\| { sed -i '1i extra' %A; touch <tmp>/done; }; exit $rc`. S1 f=`A\nmid\n`, S2 f=`A\nmid\nB\n`, fixup of S1 f=`A2\nmid\nB\n`. Expect M21 listing `f`. Checked on git 2.34.1) | R13, R16, E11 | integration | tests/test_tidy.py |
| `Tidy.test_failing_tests_refuse_and_change_nothing` (`--test-cmd 'echo boom; exit 3'`: M23 contains `exit 3` and `boom`) | R14, R16, E12 | integration | tests/test_tidy.py |
| `Tidy.test_unrunnable_test_command_is_refused` (`--test-cmd no-such-command-xyz`) | R14, E13 | integration | tests/test_tidy.py |
| `Tidy.test_test_timeout_is_refused` (`--timeout 1 --test-cmd 'sleep 30'`, finishes in under 20 s) | R14, E13 | integration | tests/test_tidy.py |
| `Tidy.test_tests_that_change_tracked_files_are_refused` (`--test-cmd 'echo x >> x.py'`: M25 lists `x.py`; refs unchanged, so compare `snapshot()` without the status and index parts) | R14, E14 | integration | tests/test_tidy.py |
| `Tidy.test_user_git_config_does_not_change_the_result` (E17's settings in the repo's local config, set after the fixture commits, plus `GIT_EDITOR=false GIT_SEQUENCE_EDITOR=false` in the env) | R11, E17 | integration | tests/test_tidy.py |
| `Tidy.test_interrupt_changes_nothing` (`--test-cmd 'kill -INT $PPID; sleep 30'`: exit 130, the interrupt line, `snapshot()` unchanged, one worktree, no tag) | R16, E18 | integration | tests/test_tidy.py |
| `Tidy.test_never_pushes_or_touches_other_refs` (a bare repo as `origin` with the branch pushed and another tag `v1`: after the tidy, the remote's refs and `v1` are unchanged; the `note:` line appears) | R17, R18, E15 | integration | tests/test_tidy.py |
| `Tidy.test_needs_no_global_identity` (`HOME` = an empty folder, `GIT_CONFIG_GLOBAL=/dev/null`: the tidy succeeds) | R25 | integration | tests/test_tidy.py |
| `Summary.test_summary_lines` (the standard fixture: the header; `7 commits → 4`; `final files identical to sdlc/x/raw ✓`; `tests: passed (true)`; the fold-map header and one line per tidy commit with `<tidy> ← <orig> + <fix>  <subject>`; the exact see-again, undo and push lines with `origin`; no `note:` line) | R18 | integration | tests/test_tidy.py |
| `Summary.test_no_tests_is_shown` (`--no-tests` → `tests: skipped (--no-tests)`) | R7, R18 | integration | tests/test_tidy.py |
| `Summary.test_long_raw_trail_is_shortened` (1 stage commit + 7 fixups: the tag tip's hash and the oldest raw hash appear, the middle ones don't, `… 6 more raw commits` appears; with 1 stage + 3 fixups nothing is shortened) | R18 | integration | tests/test_tidy.py |
| `Summary.test_refusals_go_to_stderr_only` (M5, M9, M23: stdout empty, prefix on stderr's first line) | R20 | integration | tests/test_tidy.py |
| `Show.test_preview_changes_nothing` (header `preview for feature/x; nothing changed`, `7 commits → 4`, the fold-map lines `<orig> + <fix>  <subject>`, `run it:` line, `snapshot()` unchanged, no tag; a dirty tree is allowed) | R19 | integration | tests/test_tidy.py |
| `Show.test_preview_notes_an_existing_tag` | R19, E4 | integration | tests/test_tidy.py |
| `Show.test_preview_refuses_like_tidy` (an ambiguous fixup → M17, exit 1) | R19, R9 | integration | tests/test_tidy.py |
| `Show.test_after_view_from_the_raw_tag` (after a tidy: header `feature/x next to sdlc/x/raw; nothing changed`, the same fold map as the summary, `✓`; after one more commit with a changed file, the `✗` line) | R19 | integration | tests/test_tidy.py |
| `Show.test_nothing_to_show` (no fixups, no tag → N1, exit 0) | R19, E5 | integration | tests/test_tidy.py |
| `Show.test_show_with_other_flags_changes_nothing` (standard fixture, `--show --test-cmd 'touch <tmp>/ran' --timeout 1 --allow-mixed --base main`, then `--show --no-tests`: exit 0, the preview header, `<tmp>/ran` does not exist, `snapshot()` unchanged, no tag, one worktree) | R19, R21 | integration | tests/test_tidy.py |
| `GuardBash.test_rebase_and_sdlc_tidy_are_denied` (for each of sdlc-implementer, sdlc-reviewer, sdlc-debugger, sdlc-doc-writer: `git rebase -i --autosquash main`, `git -C /x rebase main`, `git -c a=b rebase --continue`, `cd x && git rebase main`, `sdlc-tidy x`, `~/.claude/bin/sdlc-tidy x`, `python3 bin/sdlc-tidy x`, `python3 -I bin/sdlc-tidy x --no-tests`, `cd r && ~/.claude/bin/sdlc-tidy x`, `true \|\| sdlc-tidy x`, `FOO=1 sdlc-tidy x`, `env FOO=1 sdlc-tidy x`) | R21 | unit | tests/test_hooks.py |
| `GuardBash.test_only_a_real_show_run_of_sdlc_tidy_passes` (denied for every sdlc agent: `sdlc-tidy x --sh`, `sdlc-tidy x --test-cmd "echo --show"`, `sdlc-tidy x --test-cmd=--show`, `sdlc-tidy x --show; sdlc-tidy x`, `sdlc-tidy x --show && ~/.claude/bin/sdlc-tidy x --no-tests`, `sdlc-tidy x` + newline + `sdlc-tidy x --show`, `echo $(sdlc-tidy x)`, ``echo `sdlc-tidy x` ``, `sdlc-tidy x --show $(sdlc-tidy x)`, `sdlc-tidy x --show --test-cmd "a\|b"`, `sdlc-tidy x --show 'unterminated`) | R21 | unit | tests/test_hooks.py |
| `GuardBash.test_sdlc_tidy_show_passes` (no decision for every sdlc agent: `sdlc-tidy x --show`, `sdlc-tidy --show x`, `~/.claude/bin/sdlc-tidy x --show`, `python3 -I bin/sdlc-tidy x --show --base main`, `cd r && ~/.claude/bin/sdlc-tidy x --show --allow-mixed`, `~/.claude/bin/sdlc-tidy x --show \| head -40`, `sdlc-tidy x --show --test-cmd "npm test"`) | R21 | unit | tests/test_hooks.py |
| `GuardBash.test_mentioning_rebase_or_sdlc_tidy_passes` (`cat bin/sdlc-tidy`, `ls ~/.claude/bin/sdlc-tidy`, `grep -rn sdlc-tidy README.md`, `git log -p bin/sdlc-tidy`, `git diff main -- bin/sdlc-tidy`, `grep -n rebase PIPELINE.md`, `git pull --rebase`, `git config rebase.autoSquash true`, `python3 -m unittest discover -s tests`) | R21 | unit | tests/test_hooks.py |
| `GuardBash.test_main_session_may_tidy` (agent "" and "Explore", `~/.claude/bin/sdlc-tidy x`) | R21 | unit | tests/test_hooks.py |
| `Install.test_links_bin_scripts` (`bash install.sh` with `CLAUDE_CONFIG_DIR` and `HOME` set to a temp folder: `bin/sdlc-tidy` and `bin/sdlc-runs` are symlinks resolving to the repo files; a second run prints `ok       bin/sdlc-tidy`) | R22 | integration | tests/test_install.py |
| `Docs.test_pipeline_has_the_tidy_step` (PIPELINE.md's feature-pipeline section contains `~/.claude/bin/sdlc-tidy <feature-slug> --show` and `~/.claude/bin/sdlc-tidy <feature-slug>`; the bug-pipeline section contains `the tidy as in feature step 8`) | R23 | unit | tests/test_tidy.py |
| `Docs.test_readme_describes_the_tidy` (README.md contains `## Tidy the history`, `sdlc/<slug>/raw` or `sdlc/#lt;slug#gt;/raw`, `~/.claude/bin/sdlc-runs` and `git rebase`) | R24 | unit | tests/test_tidy.py |
| CI run: `python -m unittest discover -s tests -v` picks up test_tidy.py and test_install.py with no workflow change | R25 | integration | .github/workflows/test.yml (unchanged) |

## Implementation steps
1. **Guard rule.** Add `import shlex`, `REBASE`, `TIDY`, `END_OF_COMMAND`, `tidy_changes_state`, the deny call and
   docstring rule 4 to hooks/guard.py (Design, "Guard rule").
   Verify: `python3 -m unittest tests.test_hooks -v` passes (including the new GuardBash cases once they exist). Also
   `echo '{"agent_type":"sdlc-reviewer","tool_name":"Bash","tool_input":{"command":"git rebase main"}}' | python3 hooks/guard.py`
   prints a deny, and so does `"sdlc-tidy x"`. The same with `"cat bin/sdlc-tidy"` or `"sdlc-tidy x --show"` prints
   nothing.
2. **Install.** Add the bin loop to install.sh and change its header comment. Verify:
   `CLAUDE_CONFIG_DIR=$(mktemp -d) ./install.sh` prints `link     bin/sdlc-runs`; a second run with the same folder
   prints `ok       bin/sdlc-runs`.
3. **Script skeleton.** Create bin/sdlc-tidy (mode 755): docstring, argparse (R1), the `Refused` exception and the R20
   printing, UTF-8 stdout, the slug check (R2) and the pre-checks (R3). Add `chmod +x` so git records 100755. Verify:
   `bin/sdlc-tidy` exits 2; `bin/sdlc-tidy a/b` gives M1; running it on main of a throwaway repo gives M5.
4. **Range and plan.** Range listing, N1 (R4), tag (R5), clean tree (R6), test command (R7), merges and squash/amend
   (R8), target resolution (R9), roles (R10), loading `test_patterns` from hooks/guard.py with `importlib.util`.
   Verify: the `Prechecks` and `Plan` tests pass.
5. **Preview.** `--show` before a tidy (R19, preview branch): graph, counts, the fold map without tidy hashes, the
   `run it:` line, the tag note. Verify: `Show.test_preview_*` and `Show.test_nothing_to_show` pass.
6. **Rewrite.** The temporary worktree and the rebase with OVERRIDES and editor env (R11); abort on a stop; check the
   result against the plan (R12); compare the trees (R13); the `finally` cleanup and the signal handling (R16).
   Temporarily stop before the update so nothing moves, and run the script by hand on a throwaway repo.
   Verify: the branch is unchanged, `git worktree list` shows one entry, the temporary folder is gone, and
   `Tidy.test_conflict_aborts_and_changes_nothing` and `Tidy.test_tree_difference_is_refused` pass.
7. **Tests run.** R14: shell, process group, timeout, output tail, tracked-files check. Verify:
   `Tidy.test_failing_tests_*`, `test_unrunnable_*`, `test_test_timeout_*`, `test_tests_that_change_*` and
   `test_interrupt_*` pass.
8. **Update and summary.** The atomic update-ref (R15); the summary with graph shortening, fold map, commands and note
   (R18); the after-view (R19). Verify: all of tests/test_tidy.py passes.
9. **PIPELINE.md.** Apply the "PIPELINE.md text" edits. Verify: `Docs.test_pipeline_has_the_tidy_step` passes, and
   `grep -n "sdlc-tidy" PIPELINE.md` shows step 8 and the --show line in gate 3.
10. **README.md.** Apply the README edits. Verify: `Docs.test_readme_describes_the_tidy` passes; the mermaid block still
    has a single `flowchart TD` with nodes G3, TD and P.
11. **Full run.** Verify the acceptance criteria below.

## Acceptance criteria
- `python3 -m unittest discover -s tests -v` (Python 3.10, git 2.34.1 locally) → all tests pass, including
  tests/test_tidy.py and tests/test_install.py; no test needs network access.
- The same command under Python 3.12 in CI (.github/workflows/test.yml, unchanged) → passes, and so does the
  agent-frontmatter step.
- `git ls-files -s bin/sdlc-tidy` → mode `100755`.
- `python3 bin/sdlc-tidy` → exit 2 with a usage line starting `usage: sdlc-tidy`.
- `python3 bin/sdlc-tidy tidy-history --show` on this repo's own `feature/tidy-history` branch, while it has no fixup
  commits and no `sdlc/tidy-history/raw` tag →
  `sdlc-tidy: nothing to tidy on feature/tidy-history (no fixup! commits after <base>)`, exit 0.
- `grep -n "^import\|^from" bin/sdlc-tidy` shows only standard-library modules; guard.py is loaded through
  `importlib.util`, not imported by name.
- `git diff main --stat` touches only the files in the Design's file table (plus this spec).

## Assumptions
- **Tests run in the real working tree, not in the temporary worktree.** After R13 the tidied tree equals the raw tree
  byte for byte, and the real tree is clean, so running there tests exactly the tidied files. It also keeps the
  project's ignored build state (node_modules, venvs, build caches) that a fresh worktree would lack. As a result,
  E12's "also on the raw tip" needs no second run: the message says so.
- **The tag and the branch move in one atomic `update-ref --stdin`.** This makes "the tag only after all checks" and
  "nothing changed on failure" true by construction. The tag is lightweight: no identity is needed and none is signed.
- **`commit.gpgsign=false` and `core.hooksPath=/dev/null` for the rewrite.** The rewritten commits are unsigned, and
  the user's hooks (including `reference-transaction`) do not run. Confirmed at gate 2: the user does not sign
  commits.
- **A fixup of a fixup is accepted.** It folds into the root commit, as git itself does. It is not refused.
- **`squash!` and `amend!` commits are refused.** They need a message editor or replace messages, which the request does
  not cover.
- **Ambiguity is refused where git would silently pick the first match** (several commits with the same subject, or
  several prefix matches). This is the safe choice.
- **The "see it again" command is bounded:** `git log --graph --oneline --boundary <base>..<branch> <base>..<tag>`.
  The brief's literal `git log --graph --oneline <base> <branch> <tag>` would print the whole history down to the root
  commit, because `<base>` as a positive ref includes all of its ancestors. `sdlc-tidy <slug> --show` is printed as a
  second option. Confirmed at gate 2.
- **The push remote** is the branch's configured remote, else `origin`. The brief said `origin`, which is what the
  script prints in every repo without an upstream setting.
- **The default base** is the merge base with local `main`, else local `master`. Remote-tracking branches are not
  consulted (no fetch, no network). `--base` covers forks and other targets.
- **The default test timeout is 1800 s (30 minutes).** Confirmed at gate 2.
- **Shortening applies when the raw-only trail has more than 5 commits** (first and last shown, plus a count), and
  only to the raw side.
- **Agents may run `sdlc-tidy <slug> --show`** (decided at gate 2), so for example the reviewer can preview the
  fold. Any other run is denied. Because `--show` with any other flag is read-only (R19) and abbreviations are off
  (R1), the only check needed is a literal `--show` token in that run's arguments.
- **The guard's `sdlc-tidy` match is limited to command positions.** Agents can still read, diff and grep the script
  (needed when reviewing this repo). Leading `VAR=value` assignments and `env` are now caught. A call hidden inside a
  quoted string (`bash -c "sdlc-tidy x"`) or passed through another program (`xargs sdlc-tidy`) is not caught, in
  line with README's "the guard sees tool calls, not intent".
- **The bug-pipeline slug** is the spec's slug if there is one, else the branch name after its last `/`.
- **`.sdlc/test-cmd` must be committed or git-ignored.** An untracked one makes the tree dirty (R6). The README says so.
- **PIPELINE.md and README.md edits are part of the implementation.** In this repo PIPELINE.md is the orchestration
  itself. The doc writer may polish README wording afterwards but must keep the phrases the Docs tests check.

## Open questions
None open. Answered at gate 2:
1. Signing: off during the rewrite (`commit.gpgsign=false`); the user does not sign commits.
2. `--timeout` default: 1800 s.
3. "See it again": the bounded command `git log --graph --oneline --boundary <base>..<branch> <base>..<tag>`.
4. sdlc agents may run `sdlc-tidy <slug> --show`; every other `sdlc-tidy` run, and `git rebase`, stay denied (R21).

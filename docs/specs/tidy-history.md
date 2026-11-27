# Tidy the branch history at gate 3 (`bin/sdlc-tidy`)
Status: approved at gate 2; Amendment 1 (fix round) · Author: sdlc-spec-writer · Date: 2026-11-27

Amendment 1 changes R2, R4, R9, R11, R12, R16, R17, R18, R20 and R21, and adds R26, R27, E20-E29, M27 and the
"Amendment 1" section (separate steps for the test writer and the implementer). Changed or new items are marked (A1).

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
  `fixup! fixup! <subject>`.
- (A1) Git's autosquash matching is not used. In git 2.34 its prefix rule also matches earlier `fixup!` subjects, so it
  can fold a fixup somewhere other than where the script planned it, and neither R12 nor R13 would notice. Instead the
  script writes the todo list itself (R11), and git resolves no targets. The rebase is still non-interactive: the
  sequence editor is a copy command.
- A `rebase -i` keeps the hashes of the leading commits whose parent is unchanged. The tidy branch and the raw tag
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
R2. (A1) The slug must be one path component (no `/`), must not start with `-`, and
    `git check-ref-format refs/tags/sdlc/<slug>/raw` must succeed. Otherwise the script refuses (message M1). The `-`
    rule covers `sdlc-tidy -- --show`: argparse reads `--show` after `--` as the slug, and
    `refs/tags/sdlc/--show/raw` is a valid ref. The raw tag name is always `sdlc/<slug>/raw` (`<tag>` below).
R3. Before anything else, the script must check, in this order: it is inside a git work tree (M2); no rebase, merge,
    cherry-pick, revert or bisect is in progress (M4; checked before M3 because a stopped rebase detaches HEAD); HEAD is
    on a branch, not detached (M3); the branch is not `main` or `master` (M5); the base can be determined (M6, M7, M8).
    The base is the merge base of HEAD and the `--base` ref,
    or of HEAD and the first existing local branch among `main` and `master`.
R4. The range is `<base>..HEAD`. A fixup commit is a commit whose subject starts with `fixup! `. If the range has no
    fixup commit, the script prints the "nothing to tidy" line (message N1) on stdout and exits 0. It creates no tag and
    changes nothing. This check comes before every check in R5 to R10, so a re-run after a successful tidy also says
    "nothing to tidy". (A1) If the range has `squash!` or `amend!` commits (subject prefix, as in R8), N1 is followed by
    the line N1-note on stdout, in both tidy and `--show` mode.
R5. If `refs/tags/<tag>` already exists, the script refuses (M9). It never overwrites the tag and never picks another name.
R6. The working tree must be clean: `git status --porcelain --untracked-files=normal` prints nothing (ignored files are
    allowed). Otherwise the script refuses (M10) and lists up to 10 status lines.
R7. The test command is `--test-cmd CMD` if given. Otherwise it is the first line of `<toplevel>/.sdlc/test-cmd` that is
    not empty and does not start with `#`, stripped. With `--no-tests` no tests run, and the summary says so. With
    none of these, the script refuses (M11). This check is skipped with `--show`.
R8. The range must be linear: a commit with more than one parent refuses (M12). A commit whose subject starts with
    `squash! ` or `amend! `, or a fixup whose subject has one of those after its `fixup! ` prefixes, refuses (M13).
R9. (A1) Each fixup's target is resolved by the script, following git's autosquash rules but refusing wherever git
    would guess or would differ. Git itself resolves nothing (R11). Let `p` be the subject with every leading `fixup! ` removed. Look only at the commits in the range that come
    before the fixup:
    (a) If one or more non-fixup commits have exactly the subject `p`: if there is exactly one, it is the target;
        if there are several, refuse (M17).
    (b) Otherwise, if `p` has no space and `git rev-parse --verify -q <p>^{commit}` resolves it: if that commit is
        in the range and earlier, it is the target (a fixup there resolves to that fixup's own target); if it is in the
        range but not earlier, refuse (M16); if it is not in the range, refuse (M15).
    (c) (A1) Otherwise, take every earlier commit whose full subject starts with `p`, fixups included (git 2.34
        matches those too). Map each one to its root: a non-fixup maps to itself, and a fixup maps to its own resolved
        target. If they all map to one root, that root is the target. If they map to several, refuse (M17), listing
        the roots. Example: A "Implement x", F1 "fixup! Implement x", C "fixation", G "fixup! fix": F1 maps to A
        and C maps to C, so G is refused.
    (d) Otherwise refuse (M14).
    A fixup of a fixup ends up with the root non-fixup commit as its target.
R10. Each fixup's changed files (`git diff-tree --no-commit-id --name-only -r --no-renames <fixup>`) are sorted into
    roles: **spec** if the path matches `(^|/)docs/specs/`; otherwise **tests** if it matches any pattern from guard.py's
    `test_patterns(<toplevel>)` (`.sdlc/test-paths` or the defaults); otherwise **code/docs**. A fixup with files in more
    than one role refuses (M18) unless `--allow-mixed` is given. The patterns are loaded from `hooks/guard.py`, found
    next to the script's real path (`os.path.realpath(__file__)/../../hooks/guard.py`), not copied.
R11. (A1) The rewrite must happen in a temporary detached worktree. `<tmp>` is a new
    `tempfile.mkdtemp(prefix="sdlc-tidy-")` folder, and the worktree is made with
    `git worktree add --quiet --detach <tmp>/worktree <raw>`.
    - **The todo.** The script writes `<tmp>/todo`, one line per commit in plan order: `pick <sha>` for each non-fixup
      commit, followed directly by `fixup <sha>` for each of its fixups in branch order. Each line is a full 40-hex
      hash and nothing else, ending in `\n`.
    - **The rebase.** In the worktree it runs `git rebase -i --no-autosquash --no-rebase-merges --empty=drop
      --no-fork-point <base>`. The environment sets `GIT_SEQUENCE_EDITOR="cp <shlex.quote(<tmp>/todo)>"`,
      `GIT_EDITOR=:` and `GIT_LFS_SKIP_SMUDGE=1`. Git runs the sequence editor through the shell with its todo path
      appended, so the plan replaces git's todo, and git resolves no fixup targets itself.
      `rebase.missingCommitsCheck=error` (Determinism) makes git stop if the todo ever misses a commit.
    - **Overrides.** Every git command that writes (worktree add, unlock and remove, rebase, rebase --abort,
      update-ref) gets the overrides in "Determinism" below.
    - **A stopped rebase.** If the rebase exits non-zero or is still in progress, the script runs `git rebase --abort`
      in the worktree and refuses (M19), naming the commit in `REBASE_HEAD`.
R12. (A1) After the rebase, the script checks the result against the plan and refuses (M20) at the first difference.
    The checks, in order:
    (a) `<base>..<new tip>` has exactly as many commits as the plan has entries (detail
        `<m> commits expected, <k> found`);
    (b) commit n (1-based, oldest first) has the same full message (`%B`) as plan entry n's original (detail
        `commit <n> (<short>) has a different message than <orig>`);
    (c) commit n has the same author (`%an <%ae> %ad`) as that original (detail
        `commit <n> (<short>) has a different author than <orig>`).
    Because `--empty=drop` (R11) drops a commit that becomes empty during the fold, (a) is how such a fold is refused.
    There is deliberately no per-commit path check: a fixup that renames a file the stage commit created makes the
    later commits change the new path, which is correct.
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
    (A1) The cleanup also works when the worktree is locked. A kill during `git worktree add` leaves
    `.git/worktrees/<name>/locked`, which `remove --force` and `prune` skip. SIGINT and SIGTERM are ignored during the
    cleanup. Every step ignores its own failure. The steps, in this order:
    1. if a rebase is in progress in the worktree, `git rebase --abort`;
    2. `git worktree unlock <tmp>/worktree`;
    3. `git worktree remove --force --force <tmp>/worktree` (a double `--force` removes a locked worktree);
    4. `git worktree prune`;
    5. if `git worktree list --porcelain` still lists `<tmp>/worktree`: delete the folder
       `<git-common-dir>/worktrees/<name>` whose `gitdir` file reads `<tmp>/worktree/.git`, then run
       `git worktree prune` again;
    6. delete `<tmp>`.
R17. The script must never run `git push`, `git fetch` or any other network command. It never deletes or moves an
    existing tag, and it never moves the raw tag once it exists. (A1) Every git command that writes runs with
    `GIT_LFS_SKIP_SMUDGE=1`, so Git LFS leaves pointer files in the temporary worktree instead of downloading content.
    The commits and trees are the same either way, and the tests run in the real working tree (R14). Git has no general
    switch for other smudge filters. They still run, and a required filter that fails refuses with M27.
R18. After a successful tidy, the script prints the summary in "Output formats" on stdout and exits 0. The summary has
    the graph, the counts line, the files-identical line, the test line, the fold map, the commands, and the
    pushed-branch note when it applies. (A1) The push lines and the note use the push remote, determined in git's own
    order (see `<remote>` in "Output formats").
R19. `sdlc-tidy <slug> --show` changes nothing and never creates a tag or a worktree. It runs the R2-R3 checks and then:
    - if the range has fixups, it runs the R8-R10 checks (refusing the same way) and prints the preview;
    - else, if `<tag>` exists, it prints the after-view computed from the tag;
    - else it prints N1 and exits 0.
    It skips R5-R7. When the range has fixups and the tag already exists, the preview includes the tag-exists note.
    No combination of flags with `--show` changes state. `--test-cmd`, `--no-tests` and `--timeout` are still
    validated as in R1, but are otherwise ignored, and the test command never runs. `--base` and `--allow-mixed` only
    change what is shown. `--show` never reaches R11-R15.
R20. (A1) Every refusal prints on stderr a line that starts with `sdlc-tidy: refused: `, followed by the message text
    from the "Messages" table. It is the first stderr line, except that the R14 progress line
    (`sdlc-tidy: running tests: <cmd>`) may come before it. Detail lines, if any, follow it, each indented two spaces.
    Nothing about a refusal goes to stdout.
R21. (A1) `hooks/guard.py` must deny every sdlc agent a Bash command that (a) runs `git rebase`, (b) runs a `git pull`
    that rebases, or (c) runs `sdlc-tidy` other than as a genuine `--show` run. It decides on shell words, not raw
    text. Rules 1-3 are unchanged. Precisely:
    - **Splitting.** The lexer in "Guard rule" splits the command into simple commands (lists of words, quotes
      removed). Unquoted `;`, `&`, `|`, `(`, `)` and newlines separate commands. The bodies of `$(...)` and of
      backticks, unquoted or inside double quotes, are commands of their own. Heredoc bodies, comments and redirection
      targets are data and are dropped. A backslash-newline joins lines.
    - **Read-only commands.** In each simple command, leading `NAME=value` words are skipped. If the command word's
      basename is in the read-only list (`cat less more head tail ls stat file wc grep egrep fgrep rg diff cmp
      readlink realpath basename dirname echo printf test [ chmod`), the command is allowed. If it is `eval`, its
      arguments joined with spaces are checked as a command.
    - **The deciding word.** Otherwise the first word, from the command word on, whose basename is `git`, `sdlc-tidy`
      or a shell (`sh bash dash zsh ksh`) decides. Words containing `=` are skipped.
      - `git`: skip the global options. `-C`, `-c`, `--git-dir`, `--work-tree`, `--namespace`, `--super-prefix` and
        `--config-env` take the next word; any other word starting with `-` is a flag. The next word is the
        subcommand. `rebase` is denied. `pull` is denied if it rebases. Whether it rebases is decided by the first of
        these that applies:
        1. the last of `--rebase`, `--rebase=<v>`, `--no-rebase`, or `-r` (or a short-flag cluster containing `r`)
           before a bare `--`;
        2. the last global `-c pull.rebase[=<v>]` or `-c branch.<x>.rebase[=<v>]`, where no value means true;
        3. the repository's `branch.<current>.rebase`, then `pull.rebase`, read with `git -C <dir> config --get`.
           `<dir>` is the hook's cwd, joined with the last `-C` value if there is one. Unset means no rebase.
        A value of `false`, `no`, `off` or `0` (any case) means no rebase. Any other value means it rebases.
      - `sdlc-tidy`: this is a run. It is allowed only if the words after it contain `--show` before any bare `--`.
      - A shell: if its options contain `-c`, alone or in a short cluster such as `-lc` (`-o` and `+o` take a value),
        the word after it is checked as a command. Otherwise scanning goes on with the next word, so
        `bash bin/sdlc-tidy x` is a run.
    - **Nesting.** Checks through `sh -c` and `eval` nest at most 5 levels; anything deeper is denied.
    - **Unparseable commands.** If the lexer cannot split the command (an unterminated quote, `$(` or backtick), it is
      denied only if its raw text contains `sdlc-tidy` or `rebase`. Otherwise this rule makes no decision.
    - **Not governed.** The main session and agents not named `sdlc-*`. The reason text is given in the Design.
    Every example in the GuardBash test rows behaves as listed there.
R22. `install.sh` must link every file in `bin/` into `$CLAUDE_DIR/bin/` (creating the folder), with the existing
    `link` function, so that `~/.claude/bin/sdlc-tidy` and `~/.claude/bin/sdlc-runs` exist after install.
R23. PIPELINE.md must have a tidy step after gate 3 of the feature pipeline, and the bug pipeline's final gate must
    refer to it. Both use the text in "PIPELINE.md text" below.
R24. README.md must describe the tidy step: the diagram, a design-rules row, the guard bullet, a "Tidy the history"
    section, the installed `~/.claude/bin/` paths, and install.sh linking `bin/` scripts.
R25. The new tests must need no network, no global git identity and no global or system git config. They set
    `GIT_CONFIG_GLOBAL=/dev/null` and `GIT_CONFIG_NOSYSTEM=1`, plus a repo-local `user.name`, `user.email` and
    `commit.gpgsign=false`. `python -m unittest discover -s tests -v` must pick them up with no CI change.
R26. (A1) Once the update-ref (R15) has succeeded, the script must never report a refusal. If producing or printing the
    summary fails (a failing git call, or an `OSError` such as a closed stdout pipe), it must:
    - print on stderr `sdlc-tidy: warning: the tidy is done, but the summary failed: <reason>`;
    - try to print on stdout the summary's header line and its `undo:` line (both need no git call), ignoring any
      error;
    - exit 0.
    After a `BrokenPipeError`, it points stdout at `/dev/null` (`os.dup2`) so that Python's flush at exit cannot turn
    the exit code into 120.
R27. (A1) Any git command that fails before the update, and is not covered by another message, refuses with M27:
    `git <subcommand> failed: <detail>`. `<subcommand>` is the first git argument after the global options. `<detail>`
    is the first stderr line that starts with `fatal:` or `error:`, else the first non-empty stderr line, else
    `exit <code>`. `git worktree add` runs with `--quiet`, so that its "Preparing worktree" line is never the reason.

## Design

### Files
| File | Change |
|---|---|
| `bin/sdlc-tidy` (new) | The script. Mode 100755. |
| `hooks/guard.py` | Rule 4 (A1): a small shell lexer; deny `git rebase`, a `git pull` that rebases, and any `sdlc-tidy` run other than a genuine `--show` run. |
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
-c rebase.autoSquash=false -c rebase.autoStash=false -c rebase.updateRefs=false -c rebase.forkPoint=false
-c rebase.rebaseMerges=false -c rebase.missingCommitsCheck=error -c rebase.abbreviateCommands=false
-c advice.detachedHead=false
```
(A1) Every git command that writes also runs with `GIT_LFS_SKIP_SMUDGE=1` in its environment (R17). The rebase
environment also sets `GIT_EDITOR=:` and `GIT_SEQUENCE_EDITOR="cp <shlex.quote(<tmp>/todo)>"`. Environment variables
beat config, so the user's own `GIT_SEQUENCE_EDITOR` must be overridden. The command is
`git rebase -i --no-autosquash --no-rebase-merges --empty=drop --no-fork-point <base>` (R11). Git 2.34 ignores
`rebase.updateRefs` and `rebase.rebaseMerges` as config keys, which is harmless. Do not use the `--no-update-refs` flag
(2.38 and newer only). `--empty=drop` is given explicitly because `-i` would otherwise imply `--empty=ask`, which
stops the rebase.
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
6. (A1) Write `<tmp>/todo` from the plan; make the temporary worktree (`--quiet`); rebase with the plan as the todo
   (R11); check the result against the plan (R12); compare the trees (R13).
7. Run the tests in the real working tree (R14).
8. Run the atomic update-ref (R15).
9. `finally`: the R16 cleanup steps (A1: abort, unlock, remove with a double `--force`, prune, admin-folder fallback,
   delete `<tmp>`).
10. Print the summary (R18). (A1) From here on, failures are warnings and the exit code is 0 (R26).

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
| M1 | (A1) `"<slug>" is not a valid slug (one path component, not starting with -, and refs/tags/sdlc/<slug>/raw must be a valid ref)` | `is not a valid slug` |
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
| M20 | `the rebase result differs from the plan: <detail>`, with `<detail>` one of the three R12 texts | `differs from the plan` |
| M21 | `the tidied files differ from the raw history` + one line per differing path | `differ from the raw history` |
| M22 | `test command not runnable (exit <n>): <cmd>` | `test command not runnable` |
| M23 | `tests failed (exit <n>): <cmd>; the files are identical to the branch as it is, so they fail there too` + the last 30 output lines | `tests failed` |
| M24 | `tests did not finish within <N>s: <cmd>` | `did not finish within` |
| M25 | `the test command changed tracked files; the branch and tags are unchanged` + one line per path | `changed tracked files` |
| M26 | `update failed: <first line of git's stderr>` | `update failed` |
| M27 | (A1) `git <subcommand> failed: <detail>` (R27) | `failed:` together with `git <subcommand>` |

Non-refusal lines:
- N1 (stdout, exit 0): `sdlc-tidy: nothing to tidy on <branch> (no fixup! commits after <base>)`
- N1-note (A1, stdout, the line after N1, only when the range has squash!/amend! commits):
  `  note: <k> squash!/amend! commits are not folded; sdlc-tidy folds only fixup! commits`
- Warning (A1, stderr, after the update only, exit 0): `sdlc-tidy: warning: the tidy is done, but the summary failed: <reason>`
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
- (A1) `<remote>` is the push remote, in git's own order: the first set value of `branch.<branch>.pushRemote`, then
  `remote.pushDefault`, then `branch.<branch>.remote`. Each is read with `git config --get`, and empty values and `.`
  (a local upstream) are skipped. If none is set, it is `origin`. In a fork (branch made from `upstream/main`, with
  `remote.pushDefault=origin`), this prints `origin`, not `upstream`.
- The `note:` line appears only if `refs/remotes/<remote>/<branch>` exists (E15), with the same `<remote>`.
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

### Guard rule (R21, A1)
Replace `REBASE`, `TIDY`, `END_OF_COMMAND`, `tidy_changes_state` and `import shlex` in hooks/guard.py with the code
below. Keep `PUSH_OR_PR`, `COMMIT`, rules 1-3 and the existing `current_branch(cwd)` helper, which `pull_rebases`
reuses. Python's `shlex` alone is not enough here: it treats newlines as spaces and knows nothing of heredocs, so a
commit message passed by heredoc would be read as commands.
```python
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
```
In `main()`, inside the Bash branch and after the push and commit rules:
```python
if rule4_violation(command, cwd):
    deny(f"{agent} may not rebase (git rebase, or a git pull that rebases) or run sdlc-tidy other than "
         "`sdlc-tidy <slug> --show`. Stop and report: the orchestrator tidies the history at the final gate, "
         "after the person's OK.")
```
Module docstring, rule 4: "No sdlc agent may rebase (`git rebase`, or a `git pull` that rebases) or run sdlc-tidy,
except the read-only `sdlc-tidy <slug> --show`. Commands are read as shell words: quoted text, heredoc bodies and
comments are data."

This code was run against every command in the GuardBash rows of the test plan (50 denied, 35 allowed, no mismatch).
The config-dependent `git pull` cases in `GuardBash.test_pull_follows_the_repository_config` were also checked, on
git 2.34.1 in throwaway repos.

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
- Hooks section (README.md:82-85): add to the guard bullet that it also denies every sdlc agent `git rebase`, a
  `git pull` that rebases, and any `sdlc-tidy` run other than the read-only `sdlc-tidy <slug> --show`. (A1) Add that
  it reads commands as shell words, so a commit message, heredoc or comment that mentions them is fine.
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
E16. A slug containing `/`, a space, `..`, or ending in `.lock` → M1. (A1) So does a slug starting with `-`
     (`sdlc-tidy -- --show`, `sdlc-tidy -- -x`).
E17. The user's git setup has failing hooks (`core.hooksPath` with failing `post-checkout`, `pre-commit`,
     `post-rewrite` and `reference-transaction` hooks), `commit.gpgsign=true` with `gpg.program=false`,
     `rebase.autoSquash=false`, `rebase.instructionFormat`, and `GIT_EDITOR=false` / `GIT_SEQUENCE_EDITOR=false` in
     the environment → the tidy succeeds exactly as without them.
E18. SIGINT or SIGTERM during the test run → the test process group is killed, the temporary worktree is removed, the
     interrupt line is printed, exit 130, nothing changed.
E19. A bug-pipeline branch with only the debugger's commits ("Add regression test for <bug>", then "Fix <bug>") and a
     fixup of the fix → 3 commits become 2, with the same behaviour as a feature branch.
E20. (A1) Fork setup: `branch.<b>.remote=upstream` → the push lines say `upstream` if nothing else is set. Adding
     `remote.pushDefault=origin` makes them say `origin`, and `branch.<b>.pushRemote=mine` makes them say `mine`. A
     `branch.<b>.remote` of `.` is skipped (→ `origin`). The `note:` line checks `refs/remotes/<that remote>/<b>`.
E21. (A1) The temporary worktree is locked when the cleanup runs (for example after a kill during `git worktree add`)
     → it is still removed. `git worktree list` has one entry and `<tmp>` is gone.
E22. (A1) Smudge filters: Git LFS is told to skip smudging (`GIT_LFS_SKIP_SMUDGE=1`) for every git command that writes,
     so it downloads nothing. A required smudge filter that fails → M27 naming `git worktree`, and nothing changed.
E23. (A1) Git's prefix quirk: A "Implement x", F1 "fixup! Implement x", C "fixation", G "fixup! fix" → M17 (the
     prefix "fix" leads to A through F1 and to C). Without the A1 rule, git would have folded G into A while the
     preview showed C.
E24. (A1) A commit becomes empty during the fold (for example a merge driver resolves its change away) → git drops
     it (`--empty=drop`) → M20 `2 commits expected, 1 found`, and nothing changed.
E25. (A1) The summary cannot be printed after the refs moved (stdout is a closed pipe, or a git call in the summary
     fails) → the warning on stderr, exit 0. The tag and the moved branch stand.
E26. (A1) The range has `squash!`/`amend!` commits but no fixups → N1 plus N1-note, exit 0 (in `--show` too).
E27. (A1) Guard, data versus runs: `sdlc-tidy` or `rebase` appearing only as data (a commit message, heredoc body,
     comment, assignment, quoted argument, or an argument of a read-only command) → no decision. Through a wrapper
     (`timeout`, `nohup`, `time`, `exec`, `xargs`, `command`, `env`, an interpreter, `sh -c`, `eval`, `$(...)`, backticks)
     → it counts as a run.
E28. (A1) Guard, `sdlc-tidy -- --show` (or `--show` only after `--`) → denied: it is not a genuine `--show` run.
E29. (A1) Guard, a `git pull` that rebases (flag, `-c` config or repository config) → denied. `git pull --no-rebase`,
     `--rebase=false`, and a plain `git pull` with no rebase config → allowed.

## Test plan
All script tests live in `tests/test_tidy.py` (new) and are black-box: they run the script as a subprocess in a
`TidyRepo`. Every test that expects a refusal also asserts: exit code 1; stderr's first line starts with
`sdlc-tidy: refused: ` and contains the key phrase; stdout is empty; `snapshot()` is unchanged; `git worktree list`
has one entry; `refs/tags/sdlc/x/raw` does not exist (unless the test made it).

| Test | Covers (R#/E#) | Type | File |
|---|---|---|---|
| `Usage.test_missing_slug_or_bad_flags_exit_2` (no slug; `--test-cmd x --no-tests`; `--timeout 0`; `--bogus`; `--sh` is not taken for `--show`) | R1 | integration | tests/test_tidy.py |
| **A1 changed:** `Usage.test_invalid_slug_is_refused` (`a/b`, `a b`, `a..b`, `x.lock`; and in a TidyRepo with the standard fixture, `sdlc-tidy -- --show` and `sdlc-tidy -- -x` → M1, exit 1, `snapshot()` unchanged, no tag `sdlc/--show/raw`) | R2, E16 | integration | tests/test_tidy.py |
| `Prechecks.test_outside_a_git_repo_is_refused` | R3 | integration | tests/test_tidy.py |
| `Prechecks.test_on_main_or_master_is_refused` | R3, E1 | integration | tests/test_tidy.py |
| `Prechecks.test_detached_head_is_refused` | R3, E3 | integration | tests/test_tidy.py |
| `Prechecks.test_operation_in_progress_is_refused` (a conflicted `git merge`; a stopped `git rebase -i`) | R3, E3 | integration | tests/test_tidy.py |
| `Prechecks.test_base_defaults_to_main_then_master_and_base_flag_overrides` (master-only repo works; no main/master → M6; `--base nope` → M7; `--base` an orphan branch → M8) | R3 | integration | tests/test_tidy.py |
| `Prechecks.test_nothing_to_tidy_exits_0_and_creates_no_tag` (also an empty range) | R4, E5 | integration | tests/test_tidy.py |
| **A1 new:** `Prechecks.test_nothing_to_tidy_notes_squash_and_amend` (a `git commit --squash=<sha>` and a `--fixup=amend:<sha>` commit, no fixups: exit 0, N1, then `  note: 2 squash!/amend! commits are not folded; sdlc-tidy folds only fixup! commits`; the same two lines with `--show`; with no such commits there is no note line) | R4, E26 | integration | tests/test_tidy.py |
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
| **A1 new:** `Plan.test_prefix_matching_an_earlier_fixup_is_ambiguous` (A "Implement x", F1 `fixup! Implement x`, C "fixation", then a commit with the subject `fixup! fix` made with `git commit -m`: M17 naming the short hashes of A and C; `--show` refuses the same way) | R9, E23 | integration | tests/test_tidy.py |
| **A1 new:** `Plan.test_prefix_through_a_fixup_to_the_same_root_is_fine` (A "Implement x", F1 `fixup! Implement x`, then `fixup! Impl`: both fold into A, 3 → 1 commit) | R9 | integration | tests/test_tidy.py |
| `Plan.test_mixed_role_fixup_is_refused_unless_allowed` (spec+code, tests+code; then `--allow-mixed` succeeds) | R10, E9 | integration | tests/test_tidy.py |
| `Plan.test_roles_follow_project_test_paths` (`.sdlc/test-paths` = `^checks/`) | R10, E9 | integration | tests/test_tidy.py |
| `Tidy.test_folds_fixups_into_their_commits` (standard fixture: exit 0; 7 → 4 commits; messages and authors equal the originals; the new tip's tree equals the tag's; the tag is at the old HEAD; the branch moved; `git status` clean; one worktree) | R11, R12, R13, R15, R18 | integration | tests/test_tidy.py |
| `Tidy.test_non_fixup_commits_stay_in_place` | R12, E7 | integration | tests/test_tidy.py |
| `Tidy.test_bug_pipeline_branch` | R11, E19 | integration | tests/test_tidy.py |
| `Tidy.test_conflict_aborts_and_changes_nothing` (S1 f=b, S2 f=c, fixup of S1 f=d) | R11, R16, E8 | integration | tests/test_tidy.py |
| `Tidy.test_tree_difference_is_refused` (unchanged after A1: the own todo is `pick S1, fixup F, pick S2`, the order autosquash produced; base commits `f` and `.gitattributes` with `f merge=evil`. Local config `merge.evil.driver` = `git merge-file %A %O %B; rc=$?; [ -e <tmp>/done ] \|\| { sed -i '1i extra' %A; touch <tmp>/done; }; exit $rc`. S1 f=`A\nmid\n`, S2 f=`A\nmid\nB\n`, fixup of S1 f=`A2\nmid\nB\n`. Expect M21 listing `f`. Checked on git 2.34.1) | R13, R16, E11 | integration | tests/test_tidy.py |
| `Tidy.test_failing_tests_refuse_and_change_nothing` (`--test-cmd 'echo boom; exit 3'`: M23 contains `exit 3` and `boom`) | R14, R16, E12 | integration | tests/test_tidy.py |
| `Tidy.test_unrunnable_test_command_is_refused` (`--test-cmd no-such-command-xyz`) | R14, E13 | integration | tests/test_tidy.py |
| `Tidy.test_test_timeout_is_refused` (`--timeout 1 --test-cmd 'sleep 30'`, finishes in under 20 s) | R14, E13 | integration | tests/test_tidy.py |
| `Tidy.test_tests_that_change_tracked_files_are_refused` (`--test-cmd 'echo x >> x.py'`: M25 lists `x.py`; refs unchanged, so compare `snapshot()` without the status and index parts) | R14, E14 | integration | tests/test_tidy.py |
| **A1 changed:** `Tidy.test_user_git_config_does_not_change_the_result` (E17's settings in the repo's local config, set after the fixture commits, plus `GIT_EDITOR=false GIT_SEQUENCE_EDITOR=false` in the env; A1 adds `rebase.autoSquash=true`, `rebase.missingCommitsCheck=warn` and `rebase.rebaseMerges=true` to the local config) | R11, E17 | integration | tests/test_tidy.py |
| **A1 new:** `Tidy.test_empty_commit_after_the_fold_is_refused` (the M20 trigger. Base `f`=`mid\n` and `.gitattributes` `f merge=once`. Local config `merge.once.driver` = `[ -e <tmp>/m ] && exit 0; touch <tmp>/m; git merge-file %A %O %B`, set after the commits. S1 f=`A\nmid\n`, S2 f=`A\nmid\nB\n`, fixup of S1 f=`A2\nmid\nB\n`. The fixup step merges for real, giving `A2\nmid\n`. The S2 pick calls the driver again, which keeps ours, so S2 becomes empty and `--empty=drop` drops it. Expect M20 with `2 commits expected, 1 found`, `snapshot()` unchanged, one worktree, no tag. Not yet run on git 2.34: the test writer confirms it; if git does not drop the commit, report a test dispute instead of adding a test seam) | R11, R12, R16, E24 | integration | tests/test_tidy.py |
| **A1 new:** `Tidy.test_locked_temporary_worktree_is_still_removed` (`--test-cmd` that finds the temporary worktree with `git worktree list --porcelain` (the path containing `sdlc-tidy-`), writes its path to `<tmp>/wt`, runs `git worktree lock --reason test "$wt"`, and exits 1: M23, then `git worktree list` has one entry, the path in `<tmp>/wt` no longer exists, and `.git/worktrees/` has no entry left) | R16, E21 | integration | tests/test_tidy.py |
| **A1 new:** `Tidy.test_lfs_smudge_is_skipped` (base commits `.gitattributes` `*.bin filter=fake` and `a.bin`; a stage commit and a fixup change `a.bin`. Set after the commits: `filter.fake.clean=cat`, `filter.fake.smudge=test "$GIT_LFS_SKIP_SMUDGE" = 1 && cat`, `filter.fake.required=true`. The tidy succeeds, so the variable reached every checkout) | R17, E22 | integration | tests/test_tidy.py |
| **A1 new:** `Tidy.test_failing_required_smudge_filter_refuses_with_m27` (as above, but `filter.bad.smudge=false`, `filter.bad.clean=cat`, `filter.bad.required=true`, `*.bin filter=bad`: refusal whose first line contains `git worktree failed:` and does not contain `Preparing worktree`; `snapshot()` unchanged, one worktree, no tag) | R27, R16, E22 | integration | tests/test_tidy.py |
| `Tidy.test_interrupt_changes_nothing` (`--test-cmd 'kill -INT $PPID; sleep 30'`: exit 130, the interrupt line, `snapshot()` unchanged, one worktree, no tag) | R16, E18 | integration | tests/test_tidy.py |
| `Tidy.test_never_pushes_or_touches_other_refs` (a bare repo as `origin` with the branch pushed and another tag `v1`: after the tidy, the remote's refs and `v1` are unchanged; the `note:` line appears) | R17, R18, E15 | integration | tests/test_tidy.py |
| `Tidy.test_needs_no_global_identity` (`HOME` = an empty folder, `GIT_CONFIG_GLOBAL=/dev/null`: the tidy succeeds) | R25 | integration | tests/test_tidy.py |
| **A1 new:** `Summary.test_push_remote_follows_git_push_order` (standard fixture, one subtest each, the push lines checked exactly: only `branch.feature/x.remote=upstream` → `upstream`; plus `remote.pushDefault=origin` → `origin`; plus `branch.feature/x.pushRemote=mine` → `mine`; only `branch.feature/x.remote=.` → `origin`; and with `refs/remotes/mine/feature/x` created by `git update-ref` and pushRemote `mine`, the note names `mine/feature/x`) | R18, E15, E20 | integration | tests/test_tidy.py |
| **A1 new:** `Summary.test_summary_failure_after_the_update_is_a_warning` (stdout is a pipe whose read end the test closes before the run: exit 0, stderr contains `sdlc-tidy: warning: the tidy is done, but the summary failed:` and no `refused`; the tag exists at the old HEAD and the branch has moved) | R26, E25 | integration | tests/test_tidy.py |
| `Summary.test_summary_lines` (the standard fixture: the header; `7 commits → 4`; `final files identical to sdlc/x/raw ✓`; `tests: passed (true)`; the fold-map header and one line per tidy commit with `<tidy> ← <orig> + <fix>  <subject>`; the exact see-again, undo and push lines with `origin`; no `note:` line) | R18 | integration | tests/test_tidy.py |
| `Summary.test_no_tests_is_shown` (`--no-tests` → `tests: skipped (--no-tests)`) | R7, R18 | integration | tests/test_tidy.py |
| `Summary.test_long_raw_trail_is_shortened` (1 stage commit + 7 fixups: the tag tip's hash and the oldest raw hash appear, the middle ones don't, `… 6 more raw commits` appears; with 1 stage + 3 fixups nothing is shortened) | R18 | integration | tests/test_tidy.py |
| **A1 changed:** `Summary.test_refusals_go_to_stderr_only` (M5, M9, M23: stdout empty; for M5 and M9 the prefix is on stderr's first line; for M23 the first line is the progress line and the prefix is on the second) | R20 | integration | tests/test_tidy.py |
| `Show.test_preview_changes_nothing` (header `preview for feature/x; nothing changed`, `7 commits → 4`, the fold-map lines `<orig> + <fix>  <subject>`, `run it:` line, `snapshot()` unchanged, no tag; a dirty tree is allowed) | R19 | integration | tests/test_tidy.py |
| `Show.test_preview_notes_an_existing_tag` | R19, E4 | integration | tests/test_tidy.py |
| `Show.test_preview_refuses_like_tidy` (an ambiguous fixup → M17, exit 1) | R19, R9 | integration | tests/test_tidy.py |
| `Show.test_after_view_from_the_raw_tag` (after a tidy: header `feature/x next to sdlc/x/raw; nothing changed`, the same fold map as the summary, `✓`; after one more commit with a changed file, the `✗` line) | R19 | integration | tests/test_tidy.py |
| `Show.test_nothing_to_show` (no fixups, no tag → N1, exit 0) | R19, E5 | integration | tests/test_tidy.py |
| `Show.test_show_with_other_flags_changes_nothing` (standard fixture, `--show --test-cmd 'touch <tmp>/ran' --timeout 1 --allow-mixed --base main`, then `--show --no-tests`: exit 0, the preview header, `<tmp>/ran` does not exist, `snapshot()` unchanged, no tag, one worktree) | R19, R21 | integration | tests/test_tidy.py |
| **A1 changed:** `GuardBash.test_rebase_and_sdlc_tidy_are_denied` (for each of sdlc-implementer, sdlc-reviewer, sdlc-debugger, sdlc-doc-writer, sdlc-test-writer: `git rebase -i --autosquash main`, `git -C /x rebase main`, `git -c a=b rebase --continue`, `cd x && git rebase main`, `sdlc-tidy x`, `~/.claude/bin/sdlc-tidy x`, `python3 bin/sdlc-tidy x`, `python3 -I bin/sdlc-tidy x --no-tests`, `cd r && ~/.claude/bin/sdlc-tidy x`, `true \|\| sdlc-tidy x`, `FOO=1 sdlc-tidy x`, `env FOO=1 sdlc-tidy x`; A1 adds `timeout 600 sdlc-tidy x`, `nohup sdlc-tidy x`, `time sdlc-tidy x`, `exec sdlc-tidy x`, `xargs sdlc-tidy x`, `echo x \| xargs sdlc-tidy`, `command sdlc-tidy x`, `bash -c "sdlc-tidy x"`, `sh -lc 'cd r && sdlc-tidy x'`, `bash -o pipefail -c 'sdlc-tidy x'`, `env python3 ~/.claude/bin/sdlc-tidy x`, `/usr/bin/python3 bin/sdlc-tidy x`, `eval "sdlc-tidy x"`, `"$HOME/.claude/bin/sdlc-tidy" x`, `timeout 60 git rebase main`, `bash -c "git rebase main"`) | R21, E27 | unit | tests/test_hooks.py |
| **A1 changed:** `GuardBash.test_only_a_real_show_run_of_sdlc_tidy_passes` (denied for every sdlc agent: `sdlc-tidy x --sh`, `sdlc-tidy x --test-cmd "echo --show"`, `sdlc-tidy x --test-cmd=--show`, `sdlc-tidy x --show; sdlc-tidy x`, `sdlc-tidy x --show && ~/.claude/bin/sdlc-tidy x --no-tests`, `sdlc-tidy x` + newline + `sdlc-tidy x --show`, `echo $(sdlc-tidy x)`, ``echo `sdlc-tidy x` ``, `echo "$(sdlc-tidy x)"`, `sdlc-tidy x --show $(sdlc-tidy x)`, `sdlc-tidy x --show 'unterminated`, `echo 'git rebase` (unterminated, mentions the rule's word); A1 adds `sdlc-tidy -- --show` and `sdlc-tidy x -- --show`; A1 removes `sdlc-tidy x --show --test-cmd "a\|b"`, now allowed) | R21, E27, E28 | unit | tests/test_hooks.py |
| **A1 changed:** `GuardBash.test_sdlc_tidy_show_passes` (no decision for every sdlc agent: `sdlc-tidy x --show`, `sdlc-tidy --show x`, `~/.claude/bin/sdlc-tidy x --show`, `python3 -I bin/sdlc-tidy x --show --base main`, `cd r && ~/.claude/bin/sdlc-tidy x --show --allow-mixed`, `~/.claude/bin/sdlc-tidy x --show \| head -40`, `sdlc-tidy x --show --test-cmd "npm test"`; A1 adds `sdlc-tidy x --show --test-cmd "a\|b"`, `timeout 600 sdlc-tidy x --show`, `bash -c "sdlc-tidy x --show"`, `env python3 ~/.claude/bin/sdlc-tidy x --show`, `"$HOME/.claude/bin/sdlc-tidy" x --show`) | R21, E27 | unit | tests/test_hooks.py |
| **A1 changed:** `GuardBash.test_mentioning_rebase_or_sdlc_tidy_passes` (no decision: `cat bin/sdlc-tidy`, `ls ~/.claude/bin/sdlc-tidy`, `grep -rn sdlc-tidy README.md`, `git log -p bin/sdlc-tidy`, `git diff main -- bin/sdlc-tidy`, `grep -n rebase PIPELINE.md`, `git config rebase.autoSquash true`, `python3 -m unittest discover -s tests`; A1 removes `git pull --rebase`, now denied; A1 adds `git commit -m "Guard: deny git rebase for sdlc agents"`, `git commit -m "sdlc-tidy: refuse a slug that starts with -"`, the heredoc commit `git commit -F - <<'EOF'` + newline + `sdlc-tidy: fold fixups into their stage commits` + newline + `sdlc-tidy x` + newline + `git rebase main` + newline + `EOF`, `cat <<-EOF > notes.txt` + newline + tab + `sdlc-tidy x` + newline + tab + `EOF` + newline + `git status`, `VAR=/path/bin/sdlc-tidy`, `p="bin/sdlc-tidy"`, `echo git rebase`, `git log --grep rebase`, `# sdlc-tidy x`, `echo 'sdlc-tidy x'`, `printf '%s\n' 'git rebase main'`, `git stash push -m "wip: rebase later"`, `git pull --no-rebase`, `git pull --rebase=false`, `echo 'unterminated`) | R21, E27, E29 | unit | tests/test_hooks.py |
| **A1 new:** `GuardBash.test_pull_that_rebases_is_denied` (for every sdlc agent: `git pull --rebase`, `git pull -r`, `git pull --rebase=interactive`, `git pull --rebase=merges origin main`, `git -c pull.rebase=true pull`, `git -c pull.rebase pull`, `git -c branch.feature/x.rebase=true pull`, `git pull --no-rebase --rebase`) | R21, E29 | unit | tests/test_hooks.py |
| **A1 new:** `GuardBash.test_pull_follows_the_repository_config` (a `GitRepo("feature/x")`; the guard runs with `GIT_CONFIG_GLOBAL=/dev/null` and `GIT_CONFIG_NOSYSTEM=1` added to its env, and `cwd` = the repo. Plain `git pull` with no config → no decision. After `pull.rebase=true`: `git pull` → deny, `git pull --ff-only` → deny, `git pull --no-rebase` → no decision, `git -c pull.rebase=false pull` → no decision. After `branch.feature/x.rebase=false`: `git pull` → no decision, and `git -C <repo> pull` with cwd `/` → no decision. After `branch.feature/x.rebase=merges`: `git pull` → deny) | R21, E29 | unit | tests/test_hooks.py |
| `GuardBash.test_main_session_may_tidy` (agent "" and "Explore", `~/.claude/bin/sdlc-tidy x`) | R21 | unit | tests/test_hooks.py |
| `Install.test_links_bin_scripts` (`bash install.sh` with `CLAUDE_CONFIG_DIR` and `HOME` set to a temp folder: `bin/sdlc-tidy` and `bin/sdlc-runs` are symlinks resolving to the repo files; a second run prints `ok       bin/sdlc-tidy`) | R22 | integration | tests/test_install.py |
| `Docs.test_pipeline_has_the_tidy_step` (PIPELINE.md's feature-pipeline section contains `~/.claude/bin/sdlc-tidy <feature-slug> --show` and `~/.claude/bin/sdlc-tidy <feature-slug>`; the bug-pipeline section contains `the tidy as in feature step 8`) | R23 | unit | tests/test_tidy.py |
| `Docs.test_readme_describes_the_tidy` (README.md contains `## Tidy the history`, `sdlc/<slug>/raw` or `sdlc/#lt;slug#gt;/raw`, `~/.claude/bin/sdlc-runs` and `git rebase`) | R24 | unit | tests/test_tidy.py |
| CI run: `python -m unittest discover -s tests -v` picks up test_tidy.py and test_install.py with no workflow change | R25 | integration | .github/workflows/test.yml (unchanged) |

## Implementation steps
(The original plan, already carried out in 7cf3f95. Where it differs from Amendment 1, follow the
"Amendment 1" section below.)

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

## Amendment 1 (fix round after review)
Starting point: branch `feature/tidy-history` at 7cf3f95 (spec 367e4d5, tests 7438497, implementation 7cf3f95).
Findings G1-G4 (guard) and S1-S5 (script), plus the spec wording items, are addressed by the (A1) items above. The test
writer touches only tests/test_hooks.py and tests/test_tidy.py; the implementer touches only hooks/guard.py,
bin/sdlc-tidy and README.md. Both work from this spec alone and can run in parallel: the spec fixes every new
interface (messages, warning, push-remote order, guard decisions). Note that both are sdlc agents. R21 denies them
`git rebase` and running `sdlc-tidy` directly, so they exercise both only through `python3 -m unittest`.

### Test-writer steps (A1)
T1. tests/test_hooks.py: apply the four "A1 changed" GuardBash rows exactly. Move `git pull --rebase` from the allowed
    test to the denied list, and `sdlc-tidy x --show --test-cmd "a|b"` from the denied test to the allowed list. Add
    `test_pull_that_rebases_is_denied` and `test_pull_follows_the_repository_config`. Run the guard subprocess with
    env `GIT_CONFIG_GLOBAL=/dev/null` and `GIT_CONFIG_NOSYSTEM=1` in the config test only. Verify: against 7cf3f95,
    the G1, G2, G3 and G4 cases fail (allowed where denial is expected, or denied where no decision is expected), and
    every row that is unchanged since 7438497 still passes.
T2. tests/test_tidy.py: add the "A1 new" rows and apply the "A1 changed" rows (`Usage.test_invalid_slug_is_refused`,
    `Tidy.test_user_git_config_does_not_change_the_result`, `Summary.test_refusals_go_to_stderr_only`). Use the
    existing helpers (`TidyRepo`, `standard`, `assertRefused`, `snapshot`). For the closed-pipe test, call
    `subprocess.run` yourself with `stdout=<write end>` after closing the read end. Verify: against 7cf3f95 each new
    test fails for the finding it targets:
    - the `-- --show` slug case is not refused (G1);
    - the prefix case folds instead of refusing (S4);
    - the push-remote case prints the upstream remote (S1);
    - the lock case leaves a worktree (S2);
    - the LFS case fails in `git worktree add` (S3);
    - the closed-pipe case does not exit 0 (S5);
    - the squash/amend note is missing (N1-note);
    - the M27 case's first line contains "Preparing worktree".
    `Tidy.test_empty_commit_after_the_fold_is_refused` may fail in another way at 7cf3f95, which has no
    `--empty=drop`.
T3. Confirm the M20 construction (`Tidy.test_empty_commit_after_the_fold_is_refused`) behaves as the row says once the
    implementation lands. If git 2.34 does not drop the emptied commit, report it as a test dispute; do not change the
    construction to need a test-only hook in the script.
T4. Keep every row without an A1 mark unchanged.

### Implementer steps (A1)
I1. hooks/guard.py: replace rule 4 with the code in "Guard rule (R21, A1)". Remove `import shlex`, `REBASE`, `TIDY`,
    `END_OF_COMMAND` and `tidy_changes_state`, and update the docstring. Verify: `python3 -m unittest tests.test_hooks -v`
    passes.
I2. bin/sdlc-tidy, plan and messages: the slug must not start with `-` (R2, M1 text); N1-note (R4); R9(c) counts
    earlier fixup subjects and maps them to roots. Verify: `Usage.test_invalid_slug_is_refused`,
    `Prechecks.test_nothing_to_tidy_notes_squash_and_amend` and `Plan.test_prefix_*` pass.
I3. bin/sdlc-tidy, rewrite:
    - write `<tmp>/todo` and set `GIT_SEQUENCE_EDITOR="cp <quoted path>"`;
    - change the rebase flags to `-i --no-autosquash --no-rebase-merges --empty=drop --no-fork-point`;
    - change OVERRIDES (`rebase.autoSquash=false`, `rebase.rebaseMerges=false`, `rebase.missingCommitsCheck=error`);
    - add `GIT_LFS_SKIP_SMUDGE=1` to the environment of every write call;
    - use `worktree add --quiet`, and pick the M27 detail line as R27 says.
    Verify: `Tidy.test_empty_commit_after_the_fold_is_refused`, `Tidy.test_lfs_smudge_is_skipped`,
    `Tidy.test_failing_required_smudge_filter_refuses_with_m27` and every earlier Tidy test pass.
I4. bin/sdlc-tidy, cleanup: the six R16 steps, with signals ignored during them. Verify:
    `Tidy.test_locked_temporary_worktree_is_still_removed` and `Tidy.test_interrupt_changes_nothing` pass.
I5. bin/sdlc-tidy, push remote: git's push-remote order for the push lines and the note. Verify:
    `Summary.test_push_remote_follows_git_push_order` and `Tidy.test_never_pushes_or_touches_other_refs` pass.
I6. bin/sdlc-tidy, after the update: wrap the summary as R26 says (warning, fallback lines, `os.dup2` to /dev/null
    after a `BrokenPipeError`, exit 0). Verify: `Summary.test_summary_failure_after_the_update_is_a_warning` passes.
I7. README.md: the guard bullet as in "README.md (R24)" (A1 sentence). Verify: `Docs.test_readme_describes_the_tidy`
    passes.
I8. Full run: `python3 -m unittest discover -s tests -v` passes.

## Acceptance criteria
- `python3 -m unittest discover -s tests -v` (Python 3.10, git 2.34.1 locally) → all tests pass, including
  tests/test_tidy.py and tests/test_install.py; no test needs network access.
- The same command under Python 3.12 in CI (.github/workflows/test.yml, unchanged) → passes, and so does the
  agent-frontmatter step.
- `git ls-files -s bin/sdlc-tidy` → mode `100755`.
- `python3 bin/sdlc-tidy` → exit 2 with a usage line starting `usage: sdlc-tidy`. This is run by the person or the
  orchestrator: R21 denies it to the sdlc agents, who rely on `Usage.test_missing_slug_or_bad_flags_exit_2`.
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
- **(A1, new) The script writes git's todo list itself;** git resolves no fixup targets. R9(c) now also counts earlier
  fixup subjects, as git 2.34 does, and refuses when they lead to different roots. So the preview, the fold map and
  the actual fold always agree, and nothing is folded where git and the script would disagree.
- **(A1, new) `--empty=drop`.** A commit that becomes empty during the fold is dropped by git and then refused by
  R12(a) (M20). Without it, `-i` implies `--empty=ask`, which stops the rebase (M19). Either way nothing changes;
  `drop` gives the clearer message and makes M20 testable.
- **(A1, new) No per-commit path check in R12.** It was considered and rejected: a fixup that renames a file the stage
  commit created makes later commits correctly change the new path, which such a check would refuse. The final tree
  check (R13) stays the real safety net.
- **(A1, new) The M20 test construction (stateful merge driver) was not run before writing this amendment.** The
  installed guard denies `git rebase` to the spec writer too, so the scratch experiment was blocked. T3 makes the test
  writer confirm it.
- **(A1, new) `GIT_LFS_SKIP_SMUDGE=1` for every git command that writes.** LFS content is never downloaded into the
  temporary worktree. Pointer files there do not matter, because commits are built from blobs and the tests run in the
  real working tree. Other smudge filters still run (git has no general switch); a required one that fails gives M27.
- **(A1, new) Cleanup survives a locked worktree:** unlock, `remove --force --force`, prune, and as a last resort the
  admin folder whose `gitdir` points at the temporary worktree.
- **(A1, new) After the refs have moved, nothing is a refusal.** Summary failures are warnings with exit 0, plus a
  minimal header and undo line.
- **(A1, new) A slug may not start with `-`.** This closes `sdlc-tidy -- --show`, a real tidy that looks like a
  `--show` run.
- **(A1, new) N1-note:** when nothing is tidied but `squash!`/`amend!` commits exist, one extra stdout line says they are
  not folded.
- **The "see it again" command is bounded:** `git log --graph --oneline --boundary <base>..<branch> <base>..<tag>`.
  The brief's literal `git log --graph --oneline <base> <branch> <tag>` would print the whole history down to the root
  commit, because `<base>` as a positive ref includes all of its ancestors. `sdlc-tidy <slug> --show` is printed as a
  second option. Confirmed at gate 2.
- **(A1, changed) The push remote** follows git's push order: `branch.<b>.pushRemote`, then `remote.pushDefault`, then
  `branch.<b>.remote` (skipping `.`), else `origin`. The `note:` check uses the same remote. This replaces "the
  branch's configured remote", which pointed fork users at `upstream`.
- **The default base** is the merge base with local `main`, else local `master`. Remote-tracking branches are not
  consulted (no fetch, no network). `--base` covers forks and other targets.
- **The default test timeout is 1800 s (30 minutes).** Confirmed at gate 2.
- **Shortening applies when the raw-only trail has more than 5 commits** (first and last shown, plus a count), and
  only to the raw side.
- **Agents may run `sdlc-tidy <slug> --show`** (decided at gate 2), so for example the reviewer can preview the
  fold. Any other run is denied. Because `--show` with any other flag is read-only (R19) and abbreviations are off
  (R1), the check is a literal `--show` word before any bare `--` (A1: words after `--` do not count).
- **(A1, changed) The guard reads commands as shell words** with its own small lexer: quotes, `;` `&` `|` `(` `)`,
  newlines, `$(...)`, backticks, heredocs, comments and redirections. `shlex` alone treats newlines as spaces and has
  no heredocs. Quoted text, heredoc bodies, comments and assignments are data, so commit messages and this repo's own
  `sdlc-tidy: ...` subjects pass. Quoted script paths work.
- **(A1, new) Any word whose basename is `sdlc-tidy` is a run, unless the command is in the read-only list** (`cat`,
  `less`, `more`, `head`, `tail`, `ls`, `stat`, `file`, `wc`, `grep`, `egrep`, `fgrep`, `rg`, `diff`, `cmp`,
  `readlink`, `realpath`, `basename`, `dirname`, `echo`, `printf`, `test`, `[`, `chmod`) or is `git` running some other
  subcommand. This is fail-closed for wrappers (`timeout`, `nohup`, `time`, `exec`, `xargs`, `command`, `env`,
  interpreters). As a side effect, other commands that merely name the script are denied too, for example
  `find . -name sdlc-tidy`, `sed -n 1p bin/sdlc-tidy` and `python3 -m py_compile bin/sdlc-tidy`. Agents use the Read
  tool or a read-only command instead.
- **(A1, new) Unparseable commands** (an unterminated quote, `$(` or backtick) are denied only if their raw text
  contains `sdlc-tidy` or `rebase`. Bash would refuse such a command with a syntax error anyway. This keeps unrelated
  broken commands out of rule 4 and stays closed where the rule applies.
- **(A1, new) `git pull` is denied when it would rebase:** by flag (`--rebase[=<v>]`, `-r`), by `-c pull.rebase` or
  `-c branch.<x>.rebase`, or by the repository's `branch.<current>.rebase` / `pull.rebase` (read in the hook's cwd
  plus `-C`, the way rule 2 reads the branch). `--ff-only` does not exempt a pull that the config makes a rebase (it
  is denied). A plain `git pull` without rebase config stays allowed. This closes G4: an agent can no longer start a
  rebase it is not allowed to continue or abort.
- **(A1, new) Nesting through `sh -c` and `eval` is checked up to 5 levels;** deeper is denied.
- **(A1, changed) Still not caught**, in line with README's "the guard sees tool calls, not intent":
  - git aliases (`git -c alias.r=rebase r`, or a user alias);
  - programs that run commands from their own arguments other than shells and `eval` (`find -exec`, `make`,
    `python -c`);
  - a command piped into a shell's stdin (`echo "sdlc-tidy x" | sh`).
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

Amendment 1, open (none blocking):
5. Rules 1 and 2 (push/PR and commit on main) still match raw text, so `git commit -m "never git push here"` is denied
   by rule 1. Should they move to the same word-based reading as rule 4? This would be a separate change, because it
   touches the most important rule.
6. If T3 shows that git 2.34 does not drop the emptied commit, which trigger should M20's test use instead?

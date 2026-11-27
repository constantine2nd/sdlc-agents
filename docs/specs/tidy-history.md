# Tidy the branch history at gate 3 (`bin/sdlc-tidy`)
Status: approved at gate 2; Amendment 1 (fix round); Amendment 2 (strict guard, ref fixes); Amendment 3 (final review fixes); merged with known issues (see "Known issues") · Author: sdlc-spec-writer · Date: 2026-11-27

Amendment 1 changes R2, R4, R9, R11, R12, R16, R17, R18, R20 and R21, and adds R26, R27, E20-E29, M27 and the
"Amendment 1" section (separate steps for the test writer and the implementer). Changed or new items are marked (A1).
Amendment 2 replaces the A1 word-parser guard with a strict word rule (R21; E27-E29 rewritten), changes R7 and R18, adds
R28, E30 and E31 and the "Amendment 2" section, and records two follow-ups. Its items are marked (A2), and the A1 guard
text it supersedes has been removed.
Amendment 3 changes R3, R5, R18, R21(a) and R28, adds M28, M29, E32-E36 and the "Amendment 3" section, and extends the
limits. Its items are marked (A3).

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
- The sdlc agents cannot rebase, pull (A2) or run the script, except a plain read-only `--show` run. Only the
  orchestrator tidies, at gate 3.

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
R3. Before anything else, the script must check, in this order:
    - (A3) none of these repository-location variables is present in the environment, even with an empty value:
      `GIT_DIR`, `GIT_WORK_TREE`, `GIT_INDEX_FILE`, `GIT_COMMON_DIR`, `GIT_OBJECT_DIRECTORY`,
      `GIT_ALTERNATE_OBJECT_DIRECTORIES`, `GIT_NAMESPACE`, `GIT_SHALLOW_FILE`, `GIT_GRAFT_FILE`,
      `GIT_IMPLICIT_WORK_TREE` (M28). Otherwise every git call would inherit them, and the
      rewrite in the temporary worktree could act on the real branch;
    - it is inside a git work tree (M2);
    - no rebase, merge, cherry-pick, revert or bisect is in progress (M4; checked before M3 because a stopped rebase
      detaches HEAD);
    - HEAD is on a branch, not detached (M3);
    - the branch is not `main` or `master` (M5);
    - the base can be determined (M6, M7, M8).
    The base is the merge base of HEAD and the `--base` ref, or (A3) of HEAD and the first existing local branch among
    `refs/heads/main` and `refs/heads/master`, passed to git as that full ref (R28). A tag named `main` cannot take its
    place.
R4. The range is `<base>..HEAD`. A fixup commit is a commit whose subject starts with `fixup! `. If the range has no
    fixup commit, the script prints the "nothing to tidy" line (message N1) on stdout and exits 0. It creates no tag and
    changes nothing. This check comes before every check in R5 to R10, so a re-run after a successful tidy also says
    "nothing to tidy". (A1) If the range has `squash!` or `amend!` commits (subject prefix, as in R8), N1 is followed by
    the line N1-note on stdout, in both tidy and `--show` mode.
R5. If `refs/tags/<tag>` already exists, the script refuses (M9). It never overwrites the tag and never picks another name.
    (A3) It also refuses (M29), at the same point and so before any rewrite or test run, when the tag could not be
    created because of a name clash: `refs/tags/sdlc` or `refs/tags/sdlc/<slug>` exists as a ref, or any ref exists
    under `refs/tags/<tag>/` (`git for-each-ref --count=1 refs/tags/<tag>/`). Otherwise `create refs/tags/<tag>` would
    fail only at the update (M26), after the full test run.
R6. The working tree must be clean: `git status --porcelain --untracked-files=normal` prints nothing (ignored files are
    allowed). Otherwise the script refuses (M10) and lists up to 10 status lines.
R7. The test command is `--test-cmd CMD` if given. Otherwise it is the first line of `<toplevel>/.sdlc/test-cmd` that is
    not empty and does not start with `#`, stripped. With `--no-tests` no tests run, and the summary says so. With
    none of these, the script refuses (M11). This check is skipped with `--show`. (A2) A `--test-cmd` value that is
    empty or only whitespace counts as no test command (M11); it is never run as `sh -c ""`, which would pass.
    `.sdlc/test-cmd` lines that are empty after stripping are already skipped, so a file with only blank and `#` lines
    also gives M11.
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
    order (see `<remote>` in "Output formats"). (A3) The printed sdlc-tidy commands (the summary's second see-again line,
    and the preview's `run it:` line) start with `~/.claude/bin/sdlc-tidy`. They repeat `--base <ref>` when the user
    gave `--base` (the value as given, `shlex.quote`d), and `--allow-mixed` when given, in that order after the slug
    (and after `--show` in the see-again line). A defaulted base is not printed.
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
R21. (A2) `hooks/guard.py` rule 4 must deny an sdlc agent's Bash command whenever it could rebase, pull, or run
    `sdlc-tidy` other than as a plain `--show` run. It uses no shell parser. It is a strict word rule with two
    exceptions (code in "Guard rule (R21, A2)"):
    - **Trigger.** Remove every `'`, `"` and `\` from the command text. The command is triggered if the result
      contains `rebase`, `sdlc-tidy` or `git-pull` (case-sensitive substrings; `git-rebase` is covered by `rebase`),
      or the word `git` followed anywhere later by the word `pull` (regex `\bgit\b.*\bpull\b`, across lines). A
      triggered command is denied unless (a) or (b) holds. A command without a trigger gets no decision from rule 4.
    - **(a) Read-only use.** All of these must hold:
      - the raw command contains none of `$`, backtick, `<`, `>`, `(`, `)` or a newline;
      - split at `||`, `&&`, `|` and `;`, every segment is non-empty, has no other `&`, and splits with
        `shlex.split`;
      - each segment's first word is exactly (no path) one of `cat head tail ls stat file wc grep egrep fgrep diff
        cmp readlink realpath basename dirname echo printf test cd pwd`, or is `git` with the second word exactly one
        of `log show diff status blame`. That leaves no room for global options such as `-c`, `-C` or
        `--git-dir`. (A3) `git grep` is not a read-only use, because `-O`, `--open-files-in-pager` and the forms git
        also accepts (`-nO<cmd>`, `-iO<cmd>`, `--open=<cmd>`, `--open-files=<cmd>`) run a program. Plain `grep` and
        `git log --grep` remain.
    - **(b) A plain `--show` run.** All of these must hold:
      - the stripped command consists only of the characters `A-Z a-z 0-9 . _ / ~ ^ @ -` and spaces;
      - its first word is the script: `sdlc-tidy`, or a path of those characters ending in `/sdlc-tidy`, optionally
        starting with `~/`, `/`, `./` or `../`;
      - the other words are exactly one slug (starting with a letter or digit) and `--show` once, plus optionally
        `--allow-mixed` once and `--base <ref>` once (the ref starting with a letter or digit), in any order.
      Nothing else is allowed: no `--`, `--test-cmd`, `--no-tests` or `--timeout`, no `=` forms, no launcher such as
      `python3`, no quotes, no second command.
    - **Every `git pull` is denied**, whatever its flags or config. The agents work on the local branch, and the
      person syncs. No config is read.
    - **Over-blocking is intended.** A commit message, heredoc, comment or assignment that mentions `rebase`,
      `sdlc-tidy` or `git … pull` is denied. Until spec 2 makes the agents stop committing, the orchestrator makes
      such commits.
    - **Not governed:** the main session and agents not named `sdlc-*`. Rules 1-3 are unchanged.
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
R28. (A2) Refs are passed to git fully qualified (`refs/heads/<branch>`, `refs/tags/<tag>`) or as full hashes, never
    as short branch or tag names. Every `git log`, `git rev-list` and `git diff` call that takes revisions ends its
    revision list with `--`. The user's `--base` value goes only to `rev-parse --verify` and `merge-base`, which take
    no paths. The printed commands follow the same rule (see the summary block in "Output formats") and stay
    copy-pasteable. So everything works when the branch or tag name is also a path in the working tree, for example
    a branch named `docs`, `tests` or `bin`. (A3) This includes the default base: `refs/heads/main` or
    `refs/heads/master`, never the short name, in `merge-base` and in the after-view.

## Design

### Files
| File | Change |
|---|---|
| `bin/sdlc-tidy` (new) | The script. Mode 100755. |
| `hooks/guard.py` | Rule 4 (A2): a strict word rule with two exceptions, no parser; deny `git rebase`, every `git pull`, and any `sdlc-tidy` run other than a plain `--show` run. |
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
2. Pre-checks (R3): (A3) repository-location variables (M28); work tree; operations in progress (look for `rebase-merge`, `rebase-apply`, `MERGE_HEAD`,
   `CHERRY_PICK_HEAD`, `REVERT_HEAD` and `BISECT_LOG` via `git rev-parse --git-path <name>`); attached HEAD;
   not main/master; base.
3. List the range (`git rev-list --reverse --topo-order --parents <base>..HEAD`), with each commit's subject. If there
   is no fixup, print N1 and exit 0 (R4).
4. Tag exists, or (A3) a name clash with it (R5: M9, M29)? Clean tree? (R6). Test command? (R7).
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
| M8 | `<ref> and <branch> have no common history` (A3: `<ref>` is the `--base` value as given, or `refs/heads/main` / `refs/heads/master` when defaulted) | `no common history` |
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
| M28 | (A3) `the environment sets <NAME>[, <NAME>...]; unset it: sdlc-tidy finds the repository from the current folder` (every present variable from R3's list, in that list's order) | `the environment sets` |
| M29 | (A3) `tag <tag> cannot be created: <ref> exists (at <short>); choose another slug or remove that ref yourself` (`<ref>` is the first clashing ref, in the order `refs/tags/sdlc`, `refs/tags/sdlc/<slug>`, then the first ref under `refs/tags/<tag>/`) | `cannot be created` |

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
`git --no-pager -c log.showSignature=false log --graph --topo-order --boundary --color=never --decorate=short --format=<fmt> <tips> ^<base> --`,
where the tips are `refs/heads/<branch> refs/tags/<tag>` in the summary and after-view, and `HEAD` in the preview
(A2, R28). Each commit line is shown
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

  see it again:  git log --graph --oneline --boundary <base>..refs/heads/<branch> <base>..refs/tags/<tag> --
                 ~/.claude/bin/sdlc-tidy <slug> --show[ --base <ref>][ --allow-mixed]
  undo:          git reset --hard refs/tags/<tag>
  push (yours):  git push --force-with-lease <remote> refs/heads/<branch>
                 git push <remote> refs/tags/<tag>
  note: <remote>/<branch> still has the raw history; the first push above replaces it
```
- N = `git rev-list --count <base>..refs/tags/<tag> --`; M = `git rev-list --count <base>..refs/heads/<branch> --`.
- (A2) The four command lines use fully qualified refs, and the log command ends with `--` (R28). The `note:` line
  keeps the short `<remote>/<branch>` form, because it is prose.
- (A3) The bracketed parts appear only when the user gave `--base` or `--allow-mixed` (R18). The after-view prints
  the same line.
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

  run it:        ~/.claude/bin/sdlc-tidy <slug>[ --base <ref>][ --allow-mixed]
  note: tag <tag> already exists; sdlc-tidy <slug> would refuse
```
Here N is the commit count of `<base>..HEAD` and M is N minus the number of fixups. The `note:` line appears only if the
tag exists. (A3) If instead a name clash from R5 exists, the note is
`  note: tag <tag> cannot be created (<ref> exists); sdlc-tidy <slug> would refuse`. The `run it:` line follows R18.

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

### Guard rule (R21, A2)
Remove everything rule 4 added in A1: `SHELLS`, the old `READ_ONLY`, `GIT_OPTS_WITH_VALUE`, `FALSE_WORDS`,
`ASSIGNMENT`, `MAX_DEPTH`, `Unparsed`, `shell_commands`, `_parse`, `_double`, the old `rule4_violation`, `violates`,
`is_show_run`, `shell_c_argument`, `git_rebases`, `pull_rebases` and `git_config`. Add `import shlex` and the code
below. Keep `PUSH_OR_PR`, `COMMIT`, rules 1-3 and `current_branch` (used by rule 2).
```python
RULE4_WORDS = ("rebase", "sdlc-tidy", "git-pull")
GIT_PULL = re.compile(r"\bgit\b.*\bpull\b", re.S)
QUOTES = {ord(c): None for c in "'\"\\"}
READ_ONLY = {"cat", "head", "tail", "ls", "stat", "file", "wc", "grep", "egrep", "fgrep", "diff", "cmp", "readlink",
             "realpath", "basename", "dirname", "echo", "printf", "test", "cd", "pwd"}
GIT_READ_ONLY = {"log", "show", "diff", "status", "blame"}  # A3: no "grep" (git grep -O runs a program)
SEPARATOR = re.compile(r"\|\||&&|[|;]")
NOT_READ_ONLY_CHARS = set("$`<>()\n")
SHOW_CHARS = re.compile(r"[A-Za-z0-9._/~^@ -]+")
SCRIPT = re.compile(r"(?:~/|/|\.{1,2}/)?(?:[A-Za-z0-9._-]+/)*sdlc-tidy")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/~^@-]*")


def rule4_violation(command):
    """Rule 4: True if the command could rebase, pull, or run sdlc-tidy other than a plain --show run."""
    text = command.translate(QUOTES)
    if not (any(word in text for word in RULE4_WORDS) or GIT_PULL.search(text)):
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
        elif words[0] not in READ_ONLY:
            return False
    return True


def show_run(command):
    """Exception (b): exactly one plain `sdlc-tidy <slug> --show` run, optional --base <ref> and --allow-mixed."""
    command = command.strip()
    if not SHOW_CHARS.fullmatch(command):
        return False
    words = command.split()
    if not SCRIPT.fullmatch(words[0]):
        return False
    slug, seen, rest, i = None, [], words[1:], 0
    while i < len(rest):
        word = rest[i]
        if word in ("--show", "--allow-mixed") and word not in seen:
            seen.append(word)
        elif word == "--base" and word not in seen and i + 1 < len(rest) and NAME.fullmatch(rest[i + 1]):
            seen.append(word)
            i += 1
        elif slug is None and NAME.fullmatch(word):
            slug = word
        else:
            return False
        i += 1
    return slug is not None and "--show" in seen
```
In `main()`, inside the Bash branch and after the push and commit rules:
```python
if rule4_violation(command):
    deny(f"{agent} may not rebase, pull, or run sdlc-tidy other than a plain `sdlc-tidy <slug> --show`. A command "
         "that mentions rebase, sdlc-tidy or git pull passes only as a plain read-only command (cat, grep, "
         "git log/show/diff/status/blame, ...). Stop and report: the orchestrator does this at the final gate.")
```
Module docstring, rule 4: "No sdlc agent may rebase, pull, or run sdlc-tidy, except a plain `sdlc-tidy <slug> --show`.
A strict word rule: a command that mentions rebase, sdlc-tidy or git pull is denied unless it is a plain read-only
command or a plain --show run."

This code was run against every command in the GuardBash rows of the test plan: 102 denied and 32 allowed, with no
mismatch. (A3) After removing `grep` from `GIT_READ_ONLY` and the `-O` check: 109 denied and 31 allowed, with no
mismatch. It reads no git config and starts no processes.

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
  `git pull` that rebases, and any `sdlc-tidy` run other than the read-only `sdlc-tidy <slug> --show`. (A2, replacing
  the A1 sentence) The bullet says instead: it denies `git rebase`, every `git pull`, and any `sdlc-tidy` run other
  than a plain `sdlc-tidy <slug> --show`. It is a strict word rule, not a shell parser: a command that mentions
  `rebase`, `sdlc-tidy` or `git … pull` is denied unless it is a plain read-only command (such as `cat`, `grep` or
  `git log`), so a commit message that mentions them is denied too, on purpose.
- README.md:90: `bin/sdlc-runs` becomes `~/.claude/bin/sdlc-runs` (installed by install.sh).
- A new section `## Tidy the history`, after "Hooks and run log", containing: what it does (one paragraph); the usage
  line from R1; a flags table (`--base`, `--test-cmd`, `--no-tests`, `--timeout`, `--allow-mixed`, `--show`);
  `.sdlc/test-cmd` (one line, committed or git-ignored, because an untracked file makes the tree dirty); an example
  summary in the "Output formats" layout; undo with `git reset --hard refs/tags/sdlc/<slug>/raw` (A2: fully qualified, as printed); and that it never pushes.
  The example summary uses the A2 command lines.
- Install section (README.md:110): "links the agents, skills, hooks and `bin/` scripts into `~/.claude`".

### Test helpers (tests/test_tidy.py)
- `TIDY = os.path.join(ROOT, "bin", "sdlc-tidy")`, run as `[sys.executable, TIDY, ...]` with `cwd=<repo>`,
  `capture_output=True`, `encoding="utf-8"`, timeout 120.
- `ENV = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")`, used for every git and script call.
  To check that no global identity is needed, also set `HOME` to an empty temporary folder.
- (A3) `ENV` also drops the R3 repository-location variables, so a developer's shell that sets one cannot change the
  results. Only the M28 test sets them, on purpose.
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
E27. (A2) Guard, mentions: any command whose quote-stripped text contains `rebase`, `sdlc-tidy`, `git-pull` or
     `git … pull` is denied unless it is a plain read-only use (R21 a) or a plain `--show` run (R21 b). This covers
     commit messages, heredocs, comments, assignments and quoted arguments, and every former bypass that keeps the
     word: wrappers, launchers, `sh -c`, `eval`, `$(...)`, backticks, process substitution, numbered and `&>`
     redirections, heredoc-to-shell, variables, globs, brace expansion, `$'...'`, the `git-rebase` binary,
     `rg --pre`, and aliases that contain the word.
E28. (A2) Guard, `sdlc-tidy … --show` with anything beyond `--base <ref>` and `--allow-mixed` (a `--`, `--test-cmd`,
     `--no-tests`, a launcher, quotes, `$HOME`, a pipe or a second command) → denied.
E29. (A2) Guard, every `git pull` → denied, whatever its flags, `-c` options, redirections or the repository config.
E30. (A2) The branch name is also a path in the working tree, for example branch `tests` with a `tests/` folder. The
     tidy, the summary, the preview and the after-view all work, and the printed see-again command runs without
     "ambiguous argument".
E31. (A2) `--test-cmd ""` or `--test-cmd "   "` → M11, as for a missing test command. A `.sdlc/test-cmd` with only blank
     and `#` lines → M11.
E32. (A3) `GIT_DIR`, `GIT_WORK_TREE`, `GIT_INDEX_FILE`, or any other R3 repository-location variable is set (even
     empty) → M28 naming it. This happens before any git call that writes, in tidy and `--show` mode. The real branch,
     every ref and the working tree are unchanged, and no tag is made.
E33. (A3) `refs/tags/sdlc`, `refs/tags/sdlc/<slug>`, or a ref under `refs/tags/sdlc/<slug>/raw/` exists → M29, refused
     before the rewrite and the tests. The preview shows the clash note.
E34. (A3) Guard: `git grep` with a trigger word is denied in every form (`-O<cmd>`, `-nO<cmd>`, `-iO<cmd>`, `--open=`,
     `--open-files=`, `--open-files-in-pager=`, or none). `grep` and `git log --grep` with a trigger word still pass.
E35. (A3) A tag named `main` exists (for example on an unrelated commit) → the default base is still the branch
     `refs/heads/main`. An orphan feature branch → M8 starting with `refs/heads/main and `.
E36. (A3) `--base <ref>` and/or `--allow-mixed` given → the printed `run it:` and see-again lines repeat them. When the
     base is defaulted, no `--base` is printed.

## Test plan
All script tests live in `tests/test_tidy.py` (new) and are black-box: they run the script as a subprocess in a
`TidyRepo`. Every test that expects a refusal also asserts: exit code 1; stderr's first line starts with
`sdlc-tidy: refused: ` and contains the key phrase; stdout is empty; `snapshot()` is unchanged; `git worktree list`
has one entry; `refs/tags/sdlc/x/raw` does not exist (unless the test made it).

| Test | Covers (R#/E#) | Type | File |
|---|---|---|---|
| `Usage.test_missing_slug_or_bad_flags_exit_2` (no slug; `--test-cmd x --no-tests`; `--timeout 0`; `--bogus`; `--sh` is not taken for `--show`) | R1 | integration | tests/test_tidy.py |
| **A1 changed:** `Usage.test_invalid_slug_is_refused` (`a/b`, `a b`, `a..b`, `x.lock`; and in a TidyRepo with the standard fixture, `sdlc-tidy -- --show` and `sdlc-tidy -- -x` → M1, exit 1, `snapshot()` unchanged, no tag `sdlc/--show/raw`) | R2, E16 | integration | tests/test_tidy.py |
| **A3 new:** `Prechecks.test_repository_location_variables_are_refused` (standard fixture with `--no-tests`, one subtest each, with the variable added to the script's env: `GIT_DIR=<repo>/.git`, `GIT_WORK_TREE=<repo>`, `GIT_INDEX_FILE=<repo>/.git/index`, `GIT_COMMON_DIR=<repo>/.git`, `GIT_NAMESPACE=x`, and `GIT_DIR=` (empty). Each gives M28 naming that variable, exit 1, and `snapshot()` unchanged: `refs/heads/feature/x` still at the raw HEAD and every ref as before. No tag, one worktree. The same with `--show` gives M28) | R3, R16, E32 | integration | tests/test_tidy.py |
| `Prechecks.test_outside_a_git_repo_is_refused` | R3 | integration | tests/test_tidy.py |
| `Prechecks.test_on_main_or_master_is_refused` | R3, E1 | integration | tests/test_tidy.py |
| `Prechecks.test_detached_head_is_refused` | R3, E3 | integration | tests/test_tidy.py |
| `Prechecks.test_operation_in_progress_is_refused` (a conflicted `git merge`; a stopped `git rebase -i`) | R3, E3 | integration | tests/test_tidy.py |
| `Prechecks.test_base_defaults_to_main_then_master_and_base_flag_overrides` (master-only repo works; no main/master → M6; `--base nope` → M7; `--base` an orphan branch → M8) | R3 | integration | tests/test_tidy.py |
| **A3 new:** `Prechecks.test_default_base_is_the_branch_not_a_same_named_tag` (standard fixture plus `git tag main <commit of an orphan branch>`: the tidy succeeds, 7 → 4, against `refs/heads/main`. Separately, an orphan `feature/x` while `main` exists gives M8, whose text starts with `refs/heads/main and `) | R3, R28, E35 | integration | tests/test_tidy.py |
| `Prechecks.test_nothing_to_tidy_exits_0_and_creates_no_tag` (also an empty range) | R4, E5 | integration | tests/test_tidy.py |
| **A1 new:** `Prechecks.test_nothing_to_tidy_notes_squash_and_amend` (a `git commit --squash=<sha>` and a `--fixup=amend:<sha>` commit, no fixups: exit 0, N1, then `  note: 2 squash!/amend! commits are not folded; sdlc-tidy folds only fixup! commits`; the same two lines with `--show`; with no such commits there is no note line) | R4, E26 | integration | tests/test_tidy.py |
| `Prechecks.test_rerun_after_success_says_nothing_to_tidy` (the tag exists, no fixups → N1, not M9) | R4, R5, E5 | integration | tests/test_tidy.py |
| `Prechecks.test_existing_tag_is_refused_and_kept` | R5, E4 | integration | tests/test_tidy.py |
| **A3 new:** `Prechecks.test_tag_name_clash_is_refused_before_any_work` (standard fixture, one subtest each: `git tag sdlc`, `git tag sdlc/x`, `git tag sdlc/x/raw/old`. Run with `--test-cmd 'touch <tmp>/ran'`: M29 naming `refs/tags/sdlc`, `refs/tags/sdlc/x` or `refs/tags/sdlc/x/raw/old`, `<tmp>/ran` does not exist, `snapshot()` unchanged. With `--show`, the preview contains `  note: tag sdlc/x/raw cannot be created (<that ref> exists); sdlc-tidy x would refuse`) | R5, R19, E33 | integration | tests/test_tidy.py |
| `Prechecks.test_dirty_tree_is_refused_but_ignored_files_are_fine` (modified, staged, untracked; then a file in `.gitignore` passes) | R6, E2 | integration | tests/test_tidy.py |
| `Prechecks.test_test_command_from_file_and_flag_overrides_it` (the file says `false`, `--test-cmd true` passes; comment and blank lines in the file are skipped) | R7 | integration | tests/test_tidy.py |
| `Prechecks.test_no_test_command_is_refused` | R7, E13 | integration | tests/test_tidy.py |
| **A2 new:** `Prechecks.test_empty_test_command_is_refused` (`--test-cmd ""` and `--test-cmd "   "` → M11, `snapshot()` unchanged, no tag; a `.sdlc/test-cmd` with only blank and `#` lines → M11; `--show --test-cmd ""` still prints the preview, exit 0) | R7, E31 | integration | tests/test_tidy.py |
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
| **A1 new, A2 changed:** `Summary.test_push_remote_follows_git_push_order` (A2: the push lines read `git push --force-with-lease <remote> refs/heads/feature/x` and `git push <remote> refs/tags/sdlc/x/raw`. standard fixture, one subtest each, the push lines checked exactly: only `branch.feature/x.remote=upstream` → `upstream`; plus `remote.pushDefault=origin` → `origin`; plus `branch.feature/x.pushRemote=mine` → `mine`; only `branch.feature/x.remote=.` → `origin`; and with `refs/remotes/mine/feature/x` created by `git update-ref` and pushRemote `mine`, the note names `mine/feature/x`) | R18, E15, E20 | integration | tests/test_tidy.py |
| **A1 new:** `Summary.test_summary_failure_after_the_update_is_a_warning` (stdout is a pipe whose read end the test closes before the run: exit 0, stderr contains `sdlc-tidy: warning: the tidy is done, but the summary failed:` and no `refused`; the tag exists at the old HEAD and the branch has moved) | R26, E25 | integration | tests/test_tidy.py |
| **A2 new:** `Summary.test_branch_named_like_a_path` (standard fixture, then `git branch -m feature/x tests`, so the branch name is also the fixture's `tests/` folder. `--show` before the tidy prints the preview with a graph; the tidy exits 0 with the full summary, including graph lines; the printed see-again command, split with `shlex.split` and run in the repo, exits 0 with no "ambiguous argument" on stderr; `--show` after the tidy prints the after-view, exit 0) | R28, R18, R19, E30 | integration | tests/test_tidy.py |
| **A2, A3 changed:** `Summary.test_summary_lines` (A2: the command lines are now exactly `  see it again:  git log --graph --oneline --boundary <base>..refs/heads/feature/x <base>..refs/tags/sdlc/x/raw --`, `                 ~/.claude/bin/sdlc-tidy x --show` (A3), `  undo:          git reset --hard refs/tags/sdlc/x/raw`, `  push (yours):  git push --force-with-lease origin refs/heads/feature/x` and `                 git push origin refs/tags/sdlc/x/raw`; everything else as before. The standard fixture: the header; `7 commits → 4`; `final files identical to sdlc/x/raw ✓`; `tests: passed (true)`; the fold-map header and one line per tidy commit with `<tidy> ← <orig> + <fix>  <subject>`; the exact see-again, undo and push lines with `origin`; no `note:` line) | R18 | integration | tests/test_tidy.py |
| **A3 new:** `Summary.test_printed_commands_repeat_base_and_allow_mixed` (standard fixture. `--show --base main --allow-mixed` prints `  run it:        ~/.claude/bin/sdlc-tidy x --base main --allow-mixed`. The tidy with `--base main --allow-mixed` prints `                 ~/.claude/bin/sdlc-tidy x --show --base main --allow-mixed`, and the after-view with the same flags prints the same line. Without the flags, neither line contains `--base`) | R18, R19, E36 | integration | tests/test_tidy.py |
| `Summary.test_no_tests_is_shown` (`--no-tests` → `tests: skipped (--no-tests)`) | R7, R18 | integration | tests/test_tidy.py |
| `Summary.test_long_raw_trail_is_shortened` (1 stage commit + 7 fixups: the tag tip's hash and the oldest raw hash appear, the middle ones don't, `… 6 more raw commits` appears; with 1 stage + 3 fixups nothing is shortened) | R18 | integration | tests/test_tidy.py |
| **A1 changed:** `Summary.test_refusals_go_to_stderr_only` (M5, M9, M23: stdout empty; for M5 and M9 the prefix is on stderr's first line; for M23 the first line is the progress line and the prefix is on the second) | R20 | integration | tests/test_tidy.py |
| **A3 changed:** `Show.test_preview_changes_nothing` (header `preview for feature/x; nothing changed`, `7 commits → 4`, the fold-map lines `<orig> + <fix>  <subject>`, the `run it:` line exactly `  run it:        ~/.claude/bin/sdlc-tidy x`, `snapshot()` unchanged, no tag; a dirty tree is allowed) | R19 | integration | tests/test_tidy.py |
| `Show.test_preview_notes_an_existing_tag` | R19, E4 | integration | tests/test_tidy.py |
| `Show.test_preview_refuses_like_tidy` (an ambiguous fixup → M17, exit 1) | R19, R9 | integration | tests/test_tidy.py |
| `Show.test_after_view_from_the_raw_tag` (after a tidy: header `feature/x next to sdlc/x/raw; nothing changed`, the same fold map as the summary, `✓`; after one more commit with a changed file, the `✗` line) | R19 | integration | tests/test_tidy.py |
| `Show.test_nothing_to_show` (no fixups, no tag → N1, exit 0) | R19, E5 | integration | tests/test_tidy.py |
| `Show.test_show_with_other_flags_changes_nothing` (standard fixture, `--show --test-cmd 'touch <tmp>/ran' --timeout 1 --allow-mixed --base main`, then `--show --no-tests`: exit 0, the preview header, `<tmp>/ran` does not exist, `snapshot()` unchanged, no tag, one worktree) | R19, R21 | integration | tests/test_tidy.py |
| **A2 changed:** `GuardBash.test_rebase_and_sdlc_tidy_are_denied` (deny for every sdlc agent; the list is unchanged from A1: `git rebase -i --autosquash main`, `git -C /x rebase main`, `git -c a=b rebase --continue`, `cd x && git rebase main`, `sdlc-tidy x`, `~/.claude/bin/sdlc-tidy x`, `python3 bin/sdlc-tidy x`, `python3 -I bin/sdlc-tidy x --no-tests`, `cd r && ~/.claude/bin/sdlc-tidy x`, `true \|\| sdlc-tidy x`, `FOO=1 sdlc-tidy x`, `env FOO=1 sdlc-tidy x`, `timeout 600 sdlc-tidy x`, `nohup sdlc-tidy x`, `time sdlc-tidy x`, `exec sdlc-tidy x`, `xargs sdlc-tidy x`, `echo x \| xargs sdlc-tidy`, `command sdlc-tidy x`, `bash -c "sdlc-tidy x"`, `sh -lc 'cd r && sdlc-tidy x'`, `bash -o pipefail -c 'sdlc-tidy x'`, `env python3 ~/.claude/bin/sdlc-tidy x`, `/usr/bin/python3 bin/sdlc-tidy x`, `eval "sdlc-tidy x"`, `"$HOME/.claude/bin/sdlc-tidy" x`, `timeout 60 git rebase main`, `bash -c "git rebase main"`) | R21, E27 | unit | tests/test_hooks.py |
| **A2 changed:** `GuardBash.test_only_a_real_show_run_of_sdlc_tidy_passes` (deny for every sdlc agent. Kept from A1: `sdlc-tidy x --sh`, `sdlc-tidy x --test-cmd "echo --show"`, `sdlc-tidy x --test-cmd=--show`, `sdlc-tidy x --show; sdlc-tidy x`, `sdlc-tidy x --show && ~/.claude/bin/sdlc-tidy x --no-tests`, `sdlc-tidy x` + newline + `sdlc-tidy x --show`, `echo $(sdlc-tidy x)`, ``echo `sdlc-tidy x` ``, `echo "$(sdlc-tidy x)"`, `sdlc-tidy x --show $(sdlc-tidy x)`, `sdlc-tidy x --show 'unterminated`, `echo 'git rebase`, `sdlc-tidy -- --show`, `sdlc-tidy x -- --show`. A2 adds these show forms, allowed under A1 and now denied: `"$HOME/.claude/bin/sdlc-tidy" x --show`, `python3 -I bin/sdlc-tidy x --show --base main`, `cd r && ~/.claude/bin/sdlc-tidy x --show --allow-mixed`, `~/.claude/bin/sdlc-tidy x --show \| head -40`, `sdlc-tidy x --show --test-cmd "npm test"`, `sdlc-tidy x --show --test-cmd "a\|b"`, `timeout 600 sdlc-tidy x --show`, `bash -c "sdlc-tidy x --show"`, `env python3 ~/.claude/bin/sdlc-tidy x --show`) | R21, E28 | unit | tests/test_hooks.py |
| **A2 changed:** `GuardBash.test_sdlc_tidy_show_passes` (no decision for every sdlc agent, exactly: `sdlc-tidy x --show`, `sdlc-tidy --show x`, `~/.claude/bin/sdlc-tidy x --show`, `~/.claude/bin/sdlc-tidy x --show --base main`, `bin/sdlc-tidy x --show --allow-mixed --base origin/main`, `/home/u/.claude/bin/sdlc-tidy tidy-history --show`) | R21 | unit | tests/test_hooks.py |
| **A2 changed, renamed** from `test_mentioning_rebase_or_sdlc_tidy_passes`; **A3 changed** (`git grep -n rebase -- hooks/` moved to the denied row below): `GuardBash.test_read_only_uses_pass` (no decision for every sdlc agent. Read-only uses: `cat bin/sdlc-tidy`, `cat bin/sdlc-tidy \| head`, `ls ~/.claude/bin/sdlc-tidy`, `grep -rn sdlc-tidy README.md`, `grep -rn rebase README.md`, `grep -n rebase PIPELINE.md`, `git log -p bin/sdlc-tidy`, `git diff main -- bin/sdlc-tidy`, `git log --grep rebase`, `git show HEAD:bin/sdlc-tidy \| head -50`, `git blame bin/sdlc-tidy`, `cd /x && git log --oneline --grep sdlc-tidy`, `echo git rebase`, `echo 'sdlc-tidy x'`, `printf '%s\n' 'git rebase main'`, `wc -l bin/sdlc-tidy; head -5 bin/sdlc-tidy`, `test -x bin/sdlc-tidy && echo ok`, `git log --oneline --grep pull`. No trigger: `python3 -m unittest discover -s tests`, `git status`, `git commit -m "Fix the parser"`, `echo 'unterminated`, `git stash push -m wip`, `npm test`, `gh pr view 3`) | R21 | unit | tests/test_hooks.py |
| **A2 new:** `GuardBash.test_mentions_outside_read_only_uses_are_denied` (deny for every sdlc agent; the over-blocking cases, allowed under A1: `git commit -m "Guard: deny git rebase for sdlc agents"`, `git commit -m "sdlc-tidy: refuse a slug that starts with -"`, the heredoc commit `git commit -F - <<'EOF'` + newline + `sdlc-tidy: fold fixups into their stage commits` + newline + `sdlc-tidy x` + newline + `git rebase main` + newline + `EOF`, `cat <<-EOF > notes.txt` + newline + tab + `sdlc-tidy x` + newline + tab + `EOF` + newline + `git status`, `VAR=/path/bin/sdlc-tidy`, `p="bin/sdlc-tidy"`, `# sdlc-tidy x`, `git stash push -m "wip: rebase later"`, `git config rebase.autoSquash true`) | R21, E27 | unit | tests/test_hooks.py |
| **A2 new:** `GuardBash.test_former_parser_bypasses_are_denied` (deny for every sdlc agent: `diff <(git rebase main) x`, `git 2>/dev/null rebase main`, `git &>/dev/null rebase main`, `bash <<EOF` + newline + `git rebase main` + newline + `EOF`, `G=git; $G rebase main`, `/usr/lib/git-core/git-rebase main`, `rg --pre 'git rebase main' x .`, `g?t rebase main`, `/usr/bin/gi[t] rebase main`, `{git,} rebase main`, `$'git' rebase main`, `git re''base main`, `git re\base main`, `git -c alias.r=rebase r`, `git -c alias.r='!git rebase main' r`, `echo rebase \| xargs git`) | R21, E27 | unit | tests/test_hooks.py |
| **A2 changed, renamed** from `test_pull_that_rebases_is_denied`: `GuardBash.test_every_git_pull_is_denied` (deny for every sdlc agent. Kept from A1: `git pull --rebase`, `git pull -r`, `git pull --rebase=interactive`, `git pull --rebase=merges origin main`, `git -c pull.rebase=true pull`, `git -c pull.rebase pull`, `git -c branch.feature/x.rebase=true pull`, `git pull --no-rebase --rebase`. A2 adds: `git pull`, `git pull --ff-only`, `git pull --no-rebase`, `git pull --rebase=false`, `git -c pull.rebase=false pull`, `git 2>/dev/null pull`, `/usr/lib/git-core/git-pull`, `cd x && git pull origin main`, `git -C /x pull`) | R21, E29 | unit | tests/test_hooks.py |
| **A2 new, A3 changed:** `GuardBash.test_read_only_forms_with_forbidden_characters_are_denied` (deny for every sdlc agent: `cat bin/sdlc-tidy > /tmp/copy`, `rg rebase README.md`, `less bin/sdlc-tidy`, `grep -E "rebase\|fixup" README.md`, `git grep -O'sh -c x' rebase`, `find . -name sdlc-tidy`, `sed -n 1p bin/sdlc-tidy`, `python3 -m py_compile bin/sdlc-tidy`, `grep rebase README.md &`; A3 adds `git grep -n rebase -- hooks/`, `git grep rebase`, `git grep -nO'sh -c x' rebase`, `git grep -iOless rebase`, `git grep --open=less rebase`, `git grep --open-files=less rebase`, `git grep --open-files-in-pager=less rebase`) | R21, E27, E34 | unit | tests/test_hooks.py |
| **A2 removed:** `GuardBash.test_pull_follows_the_repository_config` (no config is read any more; every pull is denied) | (R21) | unit | tests/test_hooks.py |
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

## Amendment 2 (strict guard, ref fixes)
Starting point: branch `feature/tidy-history` at 7896132 (spec Amendment 1 at 3d36688). The re-review found that the
A1 word parser still leaks. Examples: process substitution, numbered and `&>` redirections, heredoc-to-shell, `$G`,
the `git-rebase` binary, `rg --pre`, variables, globs, brace expansion and `$'...'`; and a wrong `git pull`
precedence. A mini bash parser cannot be complete, so the user replaced it with the strict word rule in R21. /code-review
#4 (a branch named like a path) is fixed by R28, and an empty `--test-cmd` by R7. The test writer touches only
tests/test_hooks.py and tests/test_tidy.py; the implementer touches only hooks/guard.py, bin/sdlc-tidy and README.md.
They can run in parallel: the spec fixes every decision and printed line.

### Test-writer steps (A2)
T1. tests/test_hooks.py: replace the rule-4 tests with the A2 GuardBash rows, using exactly the listed commands. Remove
    `test_pull_follows_the_repository_config`. Rename `test_mentioning_rebase_or_sdlc_tidy_passes` to
    `test_read_only_uses_pass` and `test_pull_that_rebases_is_denied` to `test_every_git_pull_is_denied`. Keep
    `test_main_session_may_tidy` and rules 1-3 unchanged. Verify against 7896132 that these fail where the A1 guard
    allowed them:
    - the former-bypass row;
    - the moved show forms;
    - the over-blocking row;
    - the plain-pull cases;
    - the forbidden-character row.
    The A1 denied cases and the read-only uses should still pass.
T2. tests/test_tidy.py: add `Prechecks.test_empty_test_command_is_refused` and `Summary.test_branch_named_like_a_path`.
    Apply the A2 changes to `Summary.test_summary_lines` and `Summary.test_push_remote_follows_git_push_order`.
    Verify against 7896132:
    - the empty `--test-cmd` case tidies instead of giving M11;
    - the path-named branch fails with "ambiguous argument" (the `--show` refusal or a lost summary);
    - the command lines differ.
T3. Keep every row without an A2 mark unchanged.

### Implementer steps (A2)
I1. hooks/guard.py: remove the A1 rule-4 code and add the code from "Guard rule (R21, A2)", with `import shlex`, the
    new deny reason and the docstring. `main()` calls `rule4_violation(command)`. Verify:
    `python3 -m unittest tests.test_hooks -v` passes.
I2. bin/sdlc-tidy, R7: refuse with M11 when the `--test-cmd` value is empty after `strip()`, in tidy mode only.
    Verify: `Prechecks.test_empty_test_command_is_refused` passes.
I3. bin/sdlc-tidy, R28:
    - pass `refs/heads/<branch>` and `refs/tags/<tag>` (never short names) to `log`, `rev-list` and `diff`, ending
      each revision list with `--`, in `Repo.commits`, `graph`, the counts, the raw-only list, the after-view and
      `check_result`;
    - print the four command lines as in "Output formats".
    Verify: `Summary.test_branch_named_like_a_path`, `Summary.test_summary_lines` and
    `Summary.test_push_remote_follows_git_push_order` pass.
I4. README.md: the guard bullet (A2 text) and the undo line and example summary with the A2 command lines. Verify:
    `Docs.test_readme_describes_the_tidy` passes.
I5. Full run: `python3 -m unittest discover -s tests -v` passes.

## Amendment 3 (final review fixes)
Starting point: branch `feature/tidy-history` at 4b3aa89 (spec Amendment 2 at aef04c4). It covers five fixes from the
final reviews and one documentation item:
- repository-location variables leaked into every git call (a reproduced rewrite of the real branch) → refuse, M28;
- `git grep` runs programs → removed from the guard's read-only uses;
- the default base was a short name → `refs/heads/...`;
- the printed sdlc-tidy commands were not runnable and dropped the flags → `~/.claude/bin/sdlc-tidy` plus the flags;
- a tag name clash showed up only at the update → M29 up front;
- more honest limits (documentation only).
The test writer touches only tests/test_hooks.py and tests/test_tidy.py. The implementer touches only hooks/guard.py,
bin/sdlc-tidy and README.md.

### Test-writer steps (A3)
T1. tests/test_hooks.py: in `test_read_only_uses_pass`, remove `git grep -n rebase -- hooks/`. Add the seven `git grep`
    commands to `test_read_only_forms_with_forbidden_characters_are_denied`. Verify against 4b3aa89: the moved
    command and `git grep rebase` fail (they are allowed there); the `-O` forms already pass.
T2. tests/test_tidy.py: make the `ENV` helper drop the R3 variables. Add
    `Prechecks.test_repository_location_variables_are_refused`,
    `Prechecks.test_default_base_is_the_branch_not_a_same_named_tag`,
    `Prechecks.test_tag_name_clash_is_refused_before_any_work` and
    `Summary.test_printed_commands_repeat_base_and_allow_mixed`. Apply the A3 changes to
    `Summary.test_summary_lines` and `Show.test_preview_changes_nothing`. Verify against 4b3aa89:
    - the `GIT_DIR` subtest does not give M28 (the real branch moves or the update fails);
    - the tag-named-`main` case refuses or misbehaves;
    - the clash case runs the test command and fails only at the update (M26);
    - the printed lines lack `~/.claude/bin/` and the flags.
T3. Keep every row without an A3 mark unchanged.

### Implementer steps (A3)
I1. hooks/guard.py: `GIT_READ_ONLY` without `grep`; remove the `-O` check; the deny reason says
    `git log/show/diff/status/blame`. Verify: `python3 -m unittest tests.test_hooks -v` passes.
I2. bin/sdlc-tidy, R3: the M28 check comes first in the pre-checks, in tidy and `--show` mode, before any git call.
    Verify: `Prechecks.test_repository_location_variables_are_refused` passes.
I3. bin/sdlc-tidy, R3/R28: the default `base_ref` is `refs/heads/main` or `refs/heads/master`, also in the after-view's
    merge-base; M8 prints it. Verify: `Prechecks.test_default_base_is_the_branch_not_a_same_named_tag` and
    `Prechecks.test_base_defaults_to_main_then_master_and_base_flag_overrides` pass.
I4. bin/sdlc-tidy, R5: M29 right after the M9 check, and the clash note in the preview. Verify:
    `Prechecks.test_tag_name_clash_is_refused_before_any_work` passes.
I5. bin/sdlc-tidy, R18: the `run it:` and see-again lines as in "Output formats", with `~/.claude/bin/sdlc-tidy` and
    the repeated flags. Verify: `Summary.test_printed_commands_repeat_base_and_allow_mixed`,
    `Summary.test_summary_lines` and `Show.test_preview_changes_nothing` pass.
I6. README.md: the example summary's see-again line uses `~/.claude/bin/sdlc-tidy <slug> --show`. Verify:
    `Docs.test_readme_describes_the_tidy` passes.
I7. Full run: `python3 -m unittest discover -s tests -v` passes.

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
  consulted (no fetch, no network). `--base` covers forks and other targets. (A3, changed) They are passed as
  `refs/heads/main` / `refs/heads/master`, so a tag of the same name cannot take their place, and M8 prints that full
  ref.
- **(A3, new) Refuse, do not clean up, when a repository-location variable is set.** The variables are `GIT_DIR`,
  `GIT_WORK_TREE`, `GIT_INDEX_FILE`, `GIT_COMMON_DIR`, `GIT_OBJECT_DIRECTORY`, `GIT_ALTERNATE_OBJECT_DIRECTORIES`,
  `GIT_NAMESPACE`, `GIT_SHALLOW_FILE`, `GIT_GRAFT_FILE` and `GIT_IMPLICIT_WORK_TREE`. Removing them silently could
  switch which repository is tidied, or fail later with a confusing M2. Refusing is explicit and changes nothing.
  `GIT_PREFIX` (set by git for `!` aliases) and the config variables (`GIT_CONFIG_*`) are not on the list, so a git
  alias that runs sdlc-tidy, and the tests' `GIT_CONFIG_GLOBAL`, still work. Refusal happens even when the value is
  empty.
- **(A3, new) A tag name clash is refused up front (M29).** The checked refs are `refs/tags/sdlc`,
  `refs/tags/sdlc/<slug>` and anything under `refs/tags/sdlc/<slug>/raw/`. This saves the full test run that would
  otherwise end in M26.
- **(A3, new) The printed sdlc-tidy commands use the fixed path `~/.claude/bin/sdlc-tidy`,** not the path the script
  was started with. `~/.claude/bin` is not on PATH, and `sys.argv[0]` varies: relative when started as
  `python3 bin/sdlc-tidy`, a temporary path in tests. The installed path is the one PIPELINE.md and the README
  document, it works from any folder, and it passes the guard's `--show` exception. It assumes install.sh has run.
  The commands repeat `--base` (as given, quoted if needed) and `--allow-mixed`. A defaulted base is not printed.
- **The default test timeout is 1800 s (30 minutes).** Confirmed at gate 2.
- **Shortening applies when the raw-only trail has more than 5 commits** (first and last shown, plus a count), and
  only to the raw side.
- **(A2, changed) Agents may run only a plain `sdlc-tidy <slug> --show`**, with optional `--base <ref>` and
  `--allow-mixed`, any path to the script, and nothing else: no launcher, quotes, `$HOME`, pipe, `--`, or other flags.
  `~/.claude/bin/sdlc-tidy <slug> --show` is the form to use.
- **(A2, changed) The guard is a strict word rule, not a shell parser.** The user chose this after the re-review
  showed that a mini bash parser cannot be complete. It replaces every A1 guard assumption (the lexer, the
  basename-based run detection, the unparseable-command rule, the config-reading pull rule, the nesting limit).
- **(A2, new) Over-blocking is accepted on purpose.** A commit message, heredoc, comment or assignment that mentions
  `rebase`, `sdlc-tidy` or `git … pull` is denied for sdlc agents, and so are this repo's own `sdlc-tidy: ...`
  commit subjects. Until spec 2 makes the agents stop committing, the orchestrator makes such commits. Splitting a
  read-only command at a `|` or `;` inside quotes also denies it (`grep -E "rebase|fixup" README.md`); two plain
  greps pass.
- **(A2, new) The trigger removes `'`, `"` and `\` first**, so `re''base` and `re\base` still match. It is
  case-sensitive.
- **(A2, new) The pull trigger is the word `git` followed anywhere later by the word `pull`.** So `git commit -m "Merge
  pull request"` is denied too, while `git log --grep pull` passes as a read-only use.
- **(A2, changed) Every `git pull` is denied, and no config is read.** The agents work on the local branch, and the
  person syncs.
- **(A2, new) The read-only list is the user's list, minus `less` and `more`, plus `cd` and `pwd`.**
  - `less` and `more` can run commands (`+!cmd`, `!`) and the agents have no terminal, so they lose nothing.
  - `cd` and `pwd` run nothing. The agents need `cd` because their cwd is reset between calls.
  - `rg` is excluded because `--pre` runs a program. (A3, changed) `git grep` is excluded entirely, because
    `-O<cmd>` and its other forms run a program. Plain `grep` and `git log --grep` remain.
  - The first word must match exactly, with no path, so a script of the agent's own named `./cat` does not count.
- **(A2, new) The `--show` exception is strict on characters** (`A-Z a-z 0-9 . _ / ~ ^ @ -` and spaces). So a slug or
  ref with other characters cannot be previewed by an agent. The orchestrator can still do it.
- **(A2, changed) Still not caught**, because the command never contains the trigger words:
  - words built at run time (`$'\x72ebase'`, `re{b,}ase`, `${A}base`, `printf … | sh`). (Gate 3) The same class
    includes:
    - a backslash-newline inside a trigger word (`git reb\` + newline + `ase`): the trigger removes the backslash
      but keeps the newline;
    - `$'..'` fragments and `${X}` inside the word (`git rebas$'e'`, `git reb${X}ase`);
    - case variants on case-insensitive file systems (`SDLC-TIDY` on macOS runs the script, but the trigger is
      case-sensitive);
  - scripts and programs that run a rebase or pull without naming it on the command line (`./do.sh`, `python -c`
    building the string, a Makefile target);
  - git aliases and config set up before the session (an existing `alias.r = rebase` used as `git r`, or a
    `core.pager`, `diff.external` or `PATH` entry pointing at such a script).
  - (A3) globs that drop letters of a trigger word (`/usr/lib/git-core/git-rebas?`, `~/.claude/bin/sdlc-tid?`,
    `git-r*`), and any other shell expansion the guard cannot see (tilde, parameter, arithmetic or command expansion
    that produces the word);
  - (A3) the `--show` exception trusts any file named `sdlc-tidy`. A file the agent wrote itself
    (`./sdlc-tidy x --show`, `bin/sdlc-tidy x --show` after editing that file) is run as if it were the real script.
  Setting up an alias in the same command (`git config alias.r rebase`) is denied, because it names the word. The
  README's "the guard sees tool calls, not intent" still applies.
- **(A2, new) Fully qualified refs and `--` everywhere (R28)**, including the printed commands (`refs/heads/<branch>`,
  `refs/tags/<tag>`). These are longer, but they stay copy-pasteable and work for branch names that are also paths.
- **(A2, new) An empty or whitespace-only `--test-cmd` is a missing test command (M11).** It is never run as
  `sh -c ""`.
- **The bug-pipeline slug** is the spec's slug if there is one, else the branch name after its last `/`.
- **`.sdlc/test-cmd` must be committed or git-ignored.** An untracked one makes the tree dirty (R6). The README says so.
- **PIPELINE.md and README.md edits are part of the implementation.** In this repo PIPELINE.md is the orchestration
  itself. The doc writer may polish README wording afterwards but must keep the phrases the Docs tests check.

## Known issues (recorded at gate 3, not fixed on this branch)
The branch merges with these known issues. None of them adds a requirement here; each has a planned home.
- **K1.** The guard denies an agent's commit whose message mentions pull, rebase or sdlc-tidy (for example "Add
  pull-to-refresh") with a "stop" reason, and PIPELINE.md does not tell the orchestrator to make that commit instead.
  → spec 2 (the agents stop committing; the orchestrator commits).
- **K2.** The printed commands do not shell-quote the slug, branch, tag and remote (only `--base` is quoted).
  → follow-up branch.
- **K3.** An invalid regex in `.sdlc/test-paths`, or a `.sdlc/test-cmd` that is not UTF-8, gives a Python traceback
  instead of a refusal line (R20). → follow-up branch.
- **K4.** The printed push assumes the remote branch has the same name (it ignores `branch.<b>.merge`), and it uses a
  bare `--force-with-lease`, not pinned to the raw sha. → follow-up branch.
- **K5.** The printed path `~/.claude/bin/sdlc-tidy` ignores `CLAUDE_CONFIG_DIR`, which install.sh honours.
  → follow-up branch.
- **K6 (pre-existing, priority).** `test_patterns` in guard.py crashes on an invalid regex in `.sdlc/test-paths`. A
  hook that crashes does not block, so rule 3 (the implementer may not edit tests or the spec) fails open, and
  sdlc-tidy now reuses that code. → follow-up branch, first.
- Existing follow-ups, unchanged: Q5 (rules 1 and 2 still match raw text) and Q7 (a one-word `fixup! main` subject:
  git falls back to prefix matching, while the script refuses).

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

Amendment 2, recorded follow-ups (not requirements of this spec):
7. A one-word fixup subject that names a ref outside the range (for example `fixup! main`): git falls back to prefix
   matching, while the script refuses (M15). Keep refusing, or fall back like git?
8. `git pull -Xtheirs` and other pull strategies are moot now that every `git pull` is denied for sdlc agents.
Q5 (rules 1 and 2 still match raw text) stays open as a follow-up.

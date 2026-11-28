# Follow-ups: guard word rules, fail-closed test paths, and sdlc-tidy's printed commands
Status: approved at gate 2 (open questions answered, B1/B6 clarified, remote-differs line added); Amendment 1 (review round, after 8211aeb) approved; Amendment 2 (second review, after f7e8373) · Author: sdlc-spec-writer · Date: 2026-11-28

Amendment 1 (A1) is the fix round after the spec review and /code-review of 8211aeb. Amendment 2 (A2) follows the
second review of f7e8373, which failed. The R3 git/gh condition (the K6 relaxation) left holes, so the user dropped
it: push and commit are bare word rules again, as on main, and commit-ownership K6 stays a known issue. A2 also makes
three small sdlc-tidy fixes. Changed or new items are marked (A1) or (A2). The sections "Amendment 1 (review round)"
and "Amendment 2 (second review)" at the end list every change and give the steps.

## Summary
This branch fixes, in one pass, most of the known issues that specs 1 and 2 left open. Part A is the guard
(hooks/guard.py) with its documentation and configuration. Its push and commit rules no longer miss a word split by a
line continuation or by `$'…'`. A plain `sdlc-tidy … --show` passes again whatever the slug. `gh pr new` and
`gh api … pulls` are denied. A broken `.sdlc/test-paths` file, or any guard error, now denies the call instead of
crashing the hook (failing open). (A2) Test runs whose paths contain `push` or `commit` stay over-blocked
(commit-ownership K6).
Part B is bin/sdlc-tidy. Its printed commands are shell-quoted, push to the same branch name with a pinned lease, and
honour `CLAUDE_CONFIG_DIR`. One read-only `git ls-remote` of the push URL at the end of a successful tidy tells the
person whether the raw tag exists only in this clone. Unreadable configuration files are refused cleanly.

One slug for the whole branch: `followups-guard-tidy`.

## Context
Sources: docs/specs/commit-ownership.md, "Known issues" (commit-ownership.md:1276-1311), and docs/specs/tidy-history.md,
"Known issues" (tidy-history.md:1126-1143). Both specs stay unchanged (the user's Q8). The README becomes the place
that describes the current limits.

**Guard, at the base 0c4a7e8** (hooks/guard.py):
- The module docstring lists rules 1-5 (guard.py:6-18). The word constants are at guard.py:29-34 (`WORD_CHARS`,
  `COMMIT_WORD`, `PUSH_WORD`, `GH_WORD`, `PR_WORD`, `PR_WRITE`). `MAY_COMMIT` is at :35.
- `DEFAULT_TEST_PATHS` is at :38-44. `test_patterns(project)` is at :56-63: it reads `.sdlc/test-paths` with
  `open(..., encoding="utf-8")` and calls `re.compile` on each line. An invalid regex or a non-UTF-8 byte raises, and
  the hook crashes. A crashing hook does not block, so rule 3 fails open (tidy-history K6). A directory named
  `.sdlc/test-paths` is skipped silently (`os.path.isfile`).
- Rule 4's constants are at :75-86, `QUOTES` at :78 and `rule4_violation` at :89-94. It strips quotes with
  `command.translate(QUOTES)`, which removes a backslash but keeps the newline after it (K2). It also leaves the `$`
  of `$'…'` in place (K3).
- `read_only_use` is at :97-115 and `show_run` at :118-139, both unchanged by this spec. `git_then_pull` is at
  :156-159 and `gh_pr_write` at :162-166.
- `pushes` (:169-172) and `commits` (:175-178) are true on the word alone, unless `read_only_use` holds. They lack the
  `show_run` exception (K1). Any path or argument word `push`/`commit` triggers them (K6).
- `main()` is at :181-217. It returns on bad JSON (:182-185) and ignores agents not named `sdlc-*` (:186-188). Bash
  rules run in the order 1, 2, 5, 4 (:194-209), then rule 3 for sdlc-implementer edits (:211-217). Nothing catches an
  exception, so any error fails open.
- **This guard is live for every agent on this branch.** `~/.claude/hooks/sdlc-agents` resolves to this checkout's
  `hooks/` (checked with `readlink -f`), so an edit to hooks/guard.py applies to the next tool call of every sdlc agent,
  the implementer that edits it included.

**sdlc-tidy, at the base** (bin/sdlc-tidy):
- The docstring (:2-15) says "It never pushes."
- `prechecks` builds `ctx.flags` with `--base` quoted (:206-208). `tag_clash` is at :212-222.
- `NO_TEST_COMMAND` is at :244. `test_command` (:247-261) reads `.sdlc/test-cmd` as UTF-8 text, so a non-UTF-8 byte
  raises `UnicodeDecodeError`, a traceback (K3).
- `load_test_patterns` (:266-272) executes hooks/guard.py and calls `test_patterns`, so a bad `.sdlc/test-paths`
  crashes sdlc-tidy too. It is called lazily from `make_plan` (:290-297), only when the range has fixups and roles are
  checked (tidy, and the `--show` preview).
- `kill_group` is at :471-476. `push_remote` (:535-541) follows git's push order.
- `after_view` (:544-565) prints the see-again, undo and two push lines with names unquoted (K2). The push is
  `git push --force-with-lease <remote> refs/heads/<branch>`, with the same branch name and an unpinned lease (K4). The
  tag push line follows it, and then a `note:` line when `refs/remotes/<remote>/<branch>` exists. The printed
  sdlc-tidy path is the fixed `~/.claude/bin/sdlc-tidy` (:559, :578) (K5).
- `tidy()` (:620-669) ignores SIGINT and SIGTERM before the update-ref (:648-649), sets `committed` (:655) and from then
  on never refuses: summary failures go to `summary_failed` (:672-688).

**(A1) At 8211aeb:**
- hooks/guard.py is exactly the original full text of this spec.
- bin/sdlc-tidy has B1-B9:
  - `test_command` at :252-272;
  - `tidy_command` at :558-561;
  - `push_target` at :564-572;
  - `remote_tag_state` at :575-605;
  - `after_view` at :608-644.
- `RemoteCheck` (tests/test_tidy.py:1654-1845) fakes broken and hanging servers with `remote.origin.uploadpack`.

**(A2) At f7e8373:**
- hooks/guard.py is the A1 text.
- bin/sdlc-tidy has B1-B9 plus the A1 edits C1-C5.

**Docs and configuration:**
- README.md:
  - the "Rules that must hold are hooks" row is at :54, and the guard bullet at :86-97;
  - in "Tidy the history" (:114-177), the example summary is at :147-175 and the last paragraph at :177;
  - in "What it does not do yet", the push/commit limits bullet is at :213-227 and the sdlc-tidy known-issues bullet
    at :228-233.

  Later commits move these lines; the texts to replace are quoted in Design.
- PIPELINE.md:
  - the slug rule is at :34-36 and "Roles by path" at :57-61;
  - feature step 8 is at :111-119;
  - the bug-pipeline slug candidate loop is at :134-139.
- install.sh uses `CLAUDE_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"` (install.sh:9), so it takes the value as given
  when it is set and not empty.
- This repo has no `.sdlc/` folder at the base. `.gitignore` ignores `__pycache__/` and `*.pyc`.

**Tests:**
- tests/test_hooks.py:
  - `run()` uses `GIT_ENV` (:16-21); `GitRepo` is at :49-61 and `GuardBash` at :64-389;
  - `test_guard_decides_quickly_on_long_commands` (:261-279) times the guard subprocess against 0.5 s, start-up
    included (K10);
  - `GuardEdits` is at :392-424.
- tests/test_tidy.py: `ENV` (:30-31) keeps every non-`GIT_` variable, `CLAUDE_CONFIG_DIR` included; `TidyRepo` is at
  :34-164; `Docs` is at :1360-1392.
- tests/test_commit_ownership.py: `Readme.test_readme_describes_commit_ownership` requires the limits phrases, and
  `run_lookup` (:318-332) is the pattern for running a documented command.
- CI runs `python -m unittest discover -s tests -v` on Python 3.12 as a non-root user (.github/workflows/test.yml:8-12).

### Conventions to follow
- Guard: rule regexes and sets are module-level constants (guard.py:29-44). Deny reasons say what is denied and end
  with what to do (guard.py:197, :203-204). Each rule is listed in the module docstring (guard.py:6-18).
- sdlc-tidy: refusals are `raise Refused(message, details)` (sdlc-tidy:49-53), printed as `sdlc-tidy: refused: …` on
  stderr (:709-711). Progress lines go to stderr with `flush=True` (:480). Message texts are module constants when
  reused (:244).
- Tests: unittest, with scripts run as subprocesses with `sys.executable` and a timeout (test_hooks.py:16-21,
  test_tidy.py:161-164). Test names are sentences, with `# Covers: R#, E#` comments (test_hooks.py:90,
  test_tidy.py:1365). Throwaway repos come from `GitRepo` and `TidyRepo`. Doc checks use the whitespace-collapsed
  `section()` (test_commit_ownership.py:74-85).
- Markdown: wrap near 120 characters, with list continuations indented as in the existing text (PIPELINE.md:34-36).

## Goals / Non-goals
Goals
- K1: an agent's plain `sdlc-tidy <slug> --show` passes whatever words the slug or path holds.
- K2/K3: a backslash-newline, `$'…'` or `$"…"` inside a trigger word no longer gets past rules 1, 2, 4 and 5.
  (A1) A backslash that ends a comment does not hide the next line's push or commit either.
- K5 (commit-ownership): rule 1 denies `gh pr new` and every `gh api … pulls` call.
- K8: `docs/testing/test-strategy.md`, and any path under the top-level `docs/` folder other than `docs/specs/`, is not
  a default test path. The guard and sdlc-tidy agree on this.
- K9: the pipeline's slug checks test every ref that sdlc-tidy's tag check refuses.
- K10: the timing test measures the decision functions in-process.
- Fail closed: an unusable `.sdlc/test-paths` file denies every implementer edit and refuses in sdlc-tidy. Any other
  guard error denies the sdlc agent's call.
- sdlc-tidy:
  - every printed command is shell-quoted;
  - (A1) the push goes to the same branch name, with the lease pinned to its remote-tracking commit, and never to
    another branch the local branch tracks;
  - the printed path honours `CLAUDE_CONFIG_DIR`;
  - an unreadable, non-regular or non-UTF-8 `.sdlc/test-cmd` is a refusal;
  - one read-only `git ls-remote` of the push URL tells the person whether the raw tag is only in this clone, or
    whether the remote has a different tag of that name, with how to keep, drop or view it.
- This repo gets `.sdlc/test-cmd`, so the gate-3 tidy finds its test command.

Non-goals (do not build these)
- (A2) No fix for commit-ownership K6. The push and commit rules stay bare word rules, so a test run whose path or
  argument holds `push` or `commit` stays denied. K6 remains a known issue. The A1 git/gh condition and its run-time
  signs are removed, because the second review found holes in them (case variants, symlinked git, interpreter
  forms).
- No brace-expansion handling (`git co{m,}mit`, commit-ownership K4). No decoding of `$'\x…'` escapes. No `${X}`,
  aliases, scripts or other run-time words. These stay documented limits.
- No fix for K7: sdlc-api-contract commit messages that mention pull stay denied by rule 4.
- No change to `read_only_use`, `show_run`, rule 4's trigger words, `MAY_COMMIT`, any deny reason that exists today,
  the order of the rules, or rule 2 reading the branch from the payload's `cwd`.
- No guard rule for `gh api graphql`, `gh repo sync`, `gh pr reopen`, or `gh api` writes to endpoints other than
  `pulls`. These are documented in the README.
- No comment-aware parsing (A1). The guard reads two texts instead (R2). The gap that remains for the ordered patterns
  is a known issue for a later branch (open question 4).
- No network access in `--show`, in a refusal, or in a "nothing to tidy" run. No fetch and no push from sdlc-tidy. No
  ssh or credential configuration beyond what R15 lists: sdlc-tidy sets no `GIT_SSH_COMMAND`, does not override
  `core.sshCommand`, and does not disable credential helpers or `SSH_ASKPASS`.
- No new sdlc-tidy flag or environment variable.
- No `.sdlc/test-paths` for this repo.
- No change to install.sh, the agent files, .github/workflows/test.yml, docs/specs/commit-ownership.md or
  docs/specs/tidy-history.md.

## Requirements

### Part A: the guard, its docs and configuration
R1. hooks/guard.py must have `normalise(command)`, the text the word rules see. It makes three passes, in this order:
    1. Remove each backslash-newline whose backslash is not itself escaped. In a run of k backslashes directly before
       a newline, if k is odd, the last backslash and the newline are removed and the other k-1 backslashes stay. If
       k is even, nothing is removed.
    2. Delete each `$` directly before `'` or `"`.
    3. Remove every `'`, `"` and `\` (the existing `QUOTES` translation).

    For example: `"git com\\\nmit"` → `"git commit"`; `"echo a\\\\\ngit push"` → `"echo a\ngit push"`;
    `"echo a\\\\\\\ngit push"` → `"echo agit push"`; `"git com$'m'it"` → `"git commit"`; `'git com$"m"it'` →
    `"git commit"` (Python literals).
R2. (A1, A2) Rules 1, 2, 4 and 5 must read two texts, `word_texts(command)`:
    - `normalise(command)`;
    - `command.translate(QUOTES)`, which keeps every newline.

    Each word check counts a hit in either text: the push and commit words, rule 4's substrings and `git_then_pull`,
    and both gh patterns. A multi-word pattern (`after`, `git_then_pull`) must match within one text. So a backslash
    at the end of a comment (`echo hi # x\` + newline + `git push`) cannot glue the next line's first word onto the
    comment and hide a push or commit. `read_only_use(command)` and `show_run(command)` still read the raw command.
R3. (A2, replaces the K6 and A1 text) The word `push` (rule 1) and the word `commit` (rules 2 and 5) count on their
    own, in either text, as on main. A word here is as in `WORD_CHARS`: no ASCII letter, digit or underscore right
    before or after it, case-sensitive. No other word or character is needed. hooks/guard.py has no `GIT_OR_GH_WORD`,
    `MAYBE_GIT`, `MAYBE_GIT_WORD` or `names_git`. Commit-ownership K6 is not fixed.
R4. (K1) `pushes(command)` and `commits(command)` must be false whenever `read_only_use(command)` or
    `show_run(command)` is true.
R5. (commit-ownership K5, A2) Rule 1 must also apply:
    - when either text has the word `gh`, later the word `pr`, and later the word `new` (as for `create` and `merge`
      today);
    - when either text has the word `gh`, later the word `api`, and later the word `pulls`. This covers every method,
      GET included.

    The R4 exceptions apply to both forms. Word order, not adjacency, is intended, like `create`/`merge`: the
    over-block of reads such as `gh pr list --search new` is accepted (gate 2) and listed under over-blocking.
R6. The deny reasons, the order of the Bash rules (1, 2, 5, 4) and who is governed must stay as they are today. Rule 2
    still applies to every sdlc agent, and sdlc-api-contract still commits on a feature branch with no decision.
R7. (K8, Q5) With no usable custom file, `test_patterns(project)` must return patterns that never match a path under
    the top-level `docs/` folder, other than under `docs/specs/`. Patterns from `.sdlc/test-paths` are used as
    written. The `DEFAULT_TEST_PATHS` list itself keeps its five entries. Because sdlc-tidy sorts roles with
    `test_patterns`, its roles change the same way.
R8. (Q3a, A1) `test_patterns(project)` must raise `BadTestPaths` (an `Exception` subclass in guard.py) when
    `<project>/.sdlc/test-paths` exists (`os.path.lexists`) but cannot be used. `str(e)` must be exactly:
    - `.sdlc/test-paths is not a regular file`: a directory, a dangling symlink, a FIFO or a device;
    - `.sdlc/test-paths cannot be read (<strerror>)`: an `OSError` on open or read;
    - `.sdlc/test-paths line <n> is not valid UTF-8`: the first line, 1-based and split at `\n`, that does not decode;
    - `.sdlc/test-paths line <n> is not a valid regular expression (<re.error text>)`: the first line that does not
      compile.

    Blank lines and `#` lines are skipped. A file with no pattern line still gives the defaults. A leading UTF-8
    byte-order mark (`EF BB BF`) is removed before the lines are split, so line numbers do not change.
R9. (Q3a) For sdlc-implementer, an Edit, Write, MultiEdit or NotebookEdit call must be denied, whatever the path,
    while `test_patterns` raises `BadTestPaths`. The reason is exactly:
    `sdlc-implementer may not edit any file: <str(e)>. The guard cannot tell test files from code until it is fixed. Stop and report.`
    The calls of other agents and every Bash call are decided as if the file were fine.
R10. (Q3b) Once the input is a JSON object whose `agent_type` is a string starting with `sdlc-`, any `Exception`
    while checking the call must deny it. The reason is exactly:
    `guard error (<ExceptionType>: <message>): <agent>'s call is denied because the guard could not check it. Stop and report.`
    The guard gives no decision when:
    - the input is not JSON;
    - the JSON is not an object;
    - `agent_type` is missing, not a string, or does not start with `sdlc-`.

    The guard always exits 0.
R11. (K10) Each of the seven commands L1-L7 (Design, "Timing rows") must take less than 1.0 s for `pushes`, `commits`
    and `rule4_violation` together. This is measured in-process, with no interpreter start-up, and each row gives the
    listed results. Run as a guard subprocess with the default 20 s timeout, L1, L3, L4 and L7 must give the listed
    decisions.
R12. (A1, A2) README.md must contain the texts in Design, "README.md, Part A":
    - the guard bullet;
    - the "Rules that must hold are hooks" row;
    - the first limits bullet (rule 3 and Bash writes, `.sdlc/test-paths`);
    - the push/commit limits bullet;
    - the sdlc-tidy limits bullet (credential dialogs, quoted path).

    The base's sdlc-tidy "Known issues" bullet is removed.
R13. PIPELINE.md must contain the texts in Design, "PIPELINE.md":
    - the slug rule with the tag check CLASH_CHECK, exactly once in the file and inside "### Commits";
    - the stop when the check prints `refs/tags/sdlc`;
    - the bug-pipeline candidate loop that uses the tag check;
    - the roles text that excludes `docs/` from the default test paths;
    - feature step 8 forbidding the keep and drop commands.

    Run with `<slug>` replaced, CLASH_CHECK must print a ref exactly when sdlc-tidy would refuse that slug with M9 or
    M29. (A1) Every line of feature step 8, from the line starting `8. **Tidy the history**` up to the next blank
    line, is at most 120 characters long.
R14. The repo must have `.sdlc/test-cmd` whose only line is `python3 -m unittest discover -s tests`, ending in a
    newline.

### Part B: sdlc-tidy
R15. (Q2, A1, A2) At the end of a successful tidy only, after the update-ref has succeeded, sdlc-tidy must run exactly
    one network command: `git -C <top> --no-pager -c log.showSignature=false -c color.ui=never ls-remote --tags --
    <url> refs/tags/<tag>`.
    - `<remote>` is the push remote (`push_remote`).
    - `<url>` is the first line of the local, read-only `git remote get-url --push -- <remote>`, which applies
      `remote.<remote>.pushurl` and `pushInsteadOf`.
    - (A2) If that command fails or prints nothing, and `<remote>` looks like a URL or a path (`looks_like_url`), then
      `<url>` is `<remote>` itself. A value looks like a URL or path if:
      - it contains `://`;
      - it starts with `/`, `./` or `../`;
      - or it has a `:` at index 1 or later, before any `/` (scp-like, `host:path`).
    - Otherwise the state is unknown, and `ls-remote` is not run.

    The `ls-remote` run must:
    - have stdin from `/dev/null`, stderr discarded, `GIT_TERMINAL_PROMPT=0`, and its own session
      (`start_new_session=True`, so it has no controlling terminal);
    - be limited to 10 s, after which its process group is killed;
    - never refuse, warn or change the exit code.

    Before resolving the URL, sdlc-tidy prints `sdlc-tidy: checking whether <remote> has <tag>` on stderr. The result
    is decided by the stdout line whose ref field is exactly `refs/tags/<tag>`:
    - **on the remote**: there is such a line, and its object is the local tag's object;
    - **different on the remote**: there is such a line, and its object is a different, well-formed object name
      (40 or 64 lowercase hex digits);
    - **local only**: exit 0 and no such line;
    - **unknown**: no URL, a non-zero exit, a timeout, an `OSError`, or such a line whose object name is not
      well-formed.

    `--show`, refusals, interrupts and "nothing to tidy" never run `ls-remote` or print the progress line. Nothing
    from the remote's output is printed, except the first 7 hex digits of a well-formed object name in the "different
    on the remote" line.
R16. (Q2, A1) The second push line of the base (`git push <remote> refs/tags/<tag>`) is removed. After the push line
    and the optional notes, the summary and the after-view print a blank line and the raw-tag block, unless the tag is
    on the remote:
    ```
      raw tag:       <status>
      keep it:       git push <remote> refs/tags/<tag>
      drop it:       git tag -d <tag>  # undo stops working after this
      view trail:    git log --oneline <base>..refs/tags/<tag> --
    ```
    `<status>` is:
    - `<tag> exists only in this clone` when local only;
    - `<remote> has a different <tag> (<short>)` when different on the remote, where `<short>` is the first 7 hex
      digits of the remote's object name;
    - `could not check <remote>; <tag> may exist only in this clone` when unknown;
    - `not checked (--show stays offline); <tag> may exist only in this clone` in the after-view.

    When the tag is different on the remote, the `keep it:` line is replaced by exactly:
    `  warning:       <remote> already has a different <tag>: keep this trail under another tag name, or delete that tag on <remote> yourself`
    The labels end at column 17, like `  undo:          `. When the tag is on the remote (tidy mode only), the blank
    line and the block are omitted.
R17. (tidy-history K2) Every name and ref in a printed command must be shell-quoted with `shlex.quote`, one quoted
    word per argument: slug, branch, tag, remote, and the refs and ranges built from them. A name that needs no
    quoting prints unchanged. This covers the see-again lines, `run it:`, `undo:` (also in the summary-failure path),
    `push (yours):` and the block. `~/.claude/bin/sdlc-tidy` itself stays unquoted. Prose stays as it is: the
    headers, the `note:` and `warning:` lines, `<status>` and the fold map.
R18. (tidy-history K4, Q7, A1, A2) The push line always goes to the same branch name on the push remote. It never goes
    to another branch that the local branch tracks.
    - If `refs/remotes/<remote>/<branch>` exists, with full sha `<sha>`:
      `  push (yours):  git push --force-with-lease=refs/heads/<branch>:<sha> <remote> refs/heads/<branch>:refs/heads/<branch>`
    - Otherwise: `  push (yours):  git push <remote> refs/heads/<branch>:refs/heads/<branch>`.
    - (A2) When the push remote looks like a URL or path (R15), no remote-tracking ref is looked up: the push is plain,
      and neither note below is printed.
    - The next lines, in this order and only when they apply:
      - (tidy mode and after-view) when `branch.<branch>.remote` equals the push remote and `branch.<branch>.merge`
        names another branch `<other>`:
        `  note: <branch> tracks <remote>/<other>; the push above goes to <remote>/<branch> instead`
        `<other>` is `merge` with `refs/heads/` removed. (A2) A short `merge` value with no `refs/` prefix (for
        example `main`) is itself the branch name. A value under another `refs/` folder (`refs/tags/v1`), an empty
        name, or the branch's own name gives no note.
      - in tidy mode only, when the lease is printed:
        `  note: <remote>/<branch> still has the raw history; the push above replaces it`

    The branch is never `main` or `master`, because M5 refuses both, so no printed push names `refs/heads/main` or
    `refs/heads/master` as its destination. As a second guard, if the branch were `main` or `master`, the push line
    would be replaced by `  note: no push line: sdlc-tidy prints no push to <remote>/<branch>`.
R19. (tidy-history K5, Q9, A1, A2) The printed sdlc-tidy path is
    `shlex.quote(os.path.join(os.path.abspath(os.path.expanduser(os.environ["CLAUDE_CONFIG_DIR"])), "bin", "sdlc-tidy"))`
    when `CLAUDE_CONFIG_DIR` is set and not empty. Otherwise it is `~/.claude/bin/sdlc-tidy`.
    - A leading `~` or `~user` is expanded.
    - (A2) A relative value is made absolute against sdlc-tidy's current folder, so the printed command works from
      anywhere.

    For a path made of the guard's `--show` characters, the printed see-again command `<path> <slug> --show` passes
    the guard's `show_run`.
R20. (tidy-history K3, A1) In tidy mode, when the test command comes from `.sdlc/test-cmd`, sdlc-tidy must refuse with
    M30 `cannot read .sdlc/test-cmd (<reason>); fix it, or pass --test-cmd "<command>" or --no-tests` in these cases:
    - the path exists (`os.path.lexists`) but is not a regular file: `<reason>` is `not a regular file`, and the
      path is never opened;
    - the file cannot be opened or read: `<reason>` is the `OSError`'s strerror;
    - the file is not valid UTF-8 as a whole: `<reason>` is `not valid UTF-8`.

    A leading UTF-8 byte-order mark is removed (`utf-8-sig`). With `--test-cmd`, `--no-tests` or `--show`, the path
    is not looked at. M11 remains for a missing path and for a file with no command line.
R21. (tidy-history K3/K6) When sdlc-tidy loads the test paths (a range with fixups, in tidy mode and in the `--show`
    preview), a `BadTestPaths` must refuse with M31: `<str(e)>; fix it first`. The refusal comes before any worktree,
    rewrite, test run or ref change, and changes nothing. With no fixups the patterns are not loaded, so there is no
    refusal.
R22. (A1, A2) README.md's "Tidy the history" section must contain the texts in Design, "README.md, Part B":
    - the example summary lines;
    - the network sentence, which includes the phrase "no network command except one read-only `git ls-remote` at
      the end of a successful tidy" and names `git remote get-url --push`;
    - the push sentence;
    - the refusal sentence.
R23. (A1) All new and changed tests must follow tidy-history R25: no network, no global git identity, and no global or
    system git config.
    - Remotes are local bare repositories.
    - A broken or hanging server is a fake ssh program set with the repo-local `core.sshCommand`, reached through an
      `ssh://example.invalid/x.git` push URL, or (A2) a scp-like `example.invalid:x.git` push remote.
    - test_tidy.py's `ENV` drops `CLAUDE_CONFIG_DIR`.
    - Tests that need an unreadable file skip when run as root.

## Design

### Files
| File | Change |
|---|---|
| `hooks/guard.py` | (A2) Replaced as a whole by the A2 text below (R1-R11). |
| `bin/sdlc-tidy` | B1-B9 (original), C1-C5 (A1), D1-D4 (A2). |
| `.sdlc/test-cmd` (new) | One line: `python3 -m unittest discover -s tests` (R14). |
| `PIPELINE.md` | Slug rule, roles text, step 8, bug-pipeline loop (R13). No A2 change. |
| `README.md` | Guard bullet, design-rules row, limits bullets, tidy section (R12, R22). (A2) Guard bullet, push/commit limits bullet and tidy paragraph replaced. |
| `tests/test_hooks.py` | (A2) See the A2 test list. |
| `tests/test_tidy.py` | (A2) See the A2 test list. |
| `tests/test_commit_ownership.py` | (A2) One changed test. |

Roles (PIPELINE.md, Commits): the test writer's files are all tests. The implementer's files are code (hooks/guard.py,
bin/sdlc-tidy, PIPELINE.md, .sdlc/test-cmd) and docs (README.md). No file is in both lists.

### hooks/guard.py, full text (A2)
This is the A2 text, which replaces the A1 text. Write it in **one Write call** (Implementation steps, I1). Compared
with f7e8373 (the A1 text) it changes:
- the docstring's word-rule paragraph;
- it removes `GIT_OR_GH_WORD`, `MAYBE_GIT`, `MAYBE_GIT_WORD` and `names_git`;
- `pushes` and `commits` become bare word checks over both texts.

Every other line is as at f7e8373. The spec writer did not run this text (Assumptions, "Verification").

```python
#!/usr/bin/env python3
"""PreToolUse hook for the sdlc- agents: rules that must hold go here, not in prompts.

Reads the hook input (JSON) on stdin. Denies the call with a reason the agent sees, or stays silent (no decision).

Rules:
  1. No sdlc agent may push, open or merge a pull request.
  2. No sdlc agent may commit on main or master.
  3. sdlc-implementer may not edit test files or the spec (it reports test disputes instead).
  4. No sdlc agent may rebase, pull, or run sdlc-tidy, except a plain `sdlc-tidy <slug> --show`. A strict word
     rule: a command that mentions rebase, sdlc-tidy or git pull is denied unless it is a plain read-only
     command or a plain --show run.
  5. Only sdlc-api-contract may commit (rule 2 still applies to it). Every other sdlc agent leaves its changes in
     the working tree for the orchestrator. A plain read-only command that only mentions `git commit` passes, as in
     rule 4. Checked after rule 2 and before rule 4.
  Rules 1, 2 and 5 are strict word rules like rule 4. Every word rule reads two texts, and a hit in either counts:
  the normalised text (line continuations removed, a $ before a quote dropped, quotes and backslashes removed) and
  the text with only quotes and backslashes removed. A command that has the word push or commit, or the words
  gh ... pr ... create/merge/new, or gh ... api ... pulls, is denied unless it is a plain read-only command or a
  plain --show run. They parse no git options.
  Fail closed: an unusable .sdlc/test-paths denies every sdlc-implementer edit, and any other error while checking
  an sdlc agent's call denies that call.

Test paths: the defaults below, or one regular expression per line in <project>/.sdlc/test-paths (# for comments).
The defaults never match a path under the top-level docs/ folder, other than docs/specs/.
"""
import json
import os
import re
import shlex
import subprocess
import sys

WORD_CHARS = "A-Za-z0-9_"  # a word is not touched by one of these on either side
COMMIT_WORD = re.compile(rf"(?<![{WORD_CHARS}])commit(?![{WORD_CHARS}])")  # rules 2 and 5
PUSH_WORD = re.compile(rf"(?<![{WORD_CHARS}])push(?![{WORD_CHARS}])")      # rule 1
GH_WORD = re.compile(r"\bgh\b")
PR_WORD = re.compile(r"\bpr\b")
PR_WRITE = re.compile(r"\b(?:create|merge|new)\b")
API_WORD = re.compile(r"\bapi\b")
PULLS_WORD = re.compile(r"\bpulls\b")
DOLLAR_QUOTE = re.compile(r"\$(?=['\"])")
MAY_COMMIT = {"sdlc-api-contract"}  # rule 5: the one-off setup agent outside the pipelines commits its own work
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}

DEFAULT_TEST_PATHS = [
    r"(^|/)(test|tests|__tests__|testing|spec|src/test)/",  # test folders
    r"\.(test|spec)\.[^/]+$",                               # x.test.js, x.spec.ts
    r"(^|/)test_[^/]+\.py$|_test\.(py|go|rb|exs?)$",        # test_x.py, x_test.go
    r"(Test|Tests|Spec|IT)\.(java|kt|scala)$",              # XTest.java, XSpec.scala
    r"(^|/)docs/specs/",                                    # the spec itself
]
NOT_UNDER_DOCS = r"^(?!docs/(?!specs/))(?s:.*?)"  # the defaults skip docs/..., except docs/specs/
TEST_PATHS_FILE = ".sdlc/test-paths"
UTF8_BOM = b"\xef\xbb\xbf"


class BadTestPaths(Exception):
    """.sdlc/test-paths exists but cannot be used. str() names the file, and the line when there is one."""

    def __init__(self, problem, line=None):
        self.problem, self.line = problem, line
        where = f"{TEST_PATHS_FILE} line {line}" if line else TEST_PATHS_FILE
        super().__init__(f"{where} {problem}")


def deny(reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": reason,
    }}))
    sys.exit(0)


def test_patterns(project):
    """The test-path regexes: .sdlc/test-paths as written, else the defaults. Raises BadTestPaths."""
    custom = os.path.join(project, ".sdlc", "test-paths")
    if os.path.lexists(custom):
        if not os.path.isfile(custom):
            raise BadTestPaths("is not a regular file")
        try:
            with open(custom, "rb") as f:
                data = f.read()
        except OSError as e:
            raise BadTestPaths(f"cannot be read ({e.strerror or type(e).__name__})")
        if data.startswith(UTF8_BOM):
            data = data[len(UTF8_BOM):]  # a leading byte-order mark is not part of the first pattern
        patterns = []
        for number, raw in enumerate(data.split(b"\n"), 1):
            try:
                line = raw.decode("utf-8").strip()
            except UnicodeDecodeError:
                raise BadTestPaths("is not valid UTF-8", number)
            if not line or line.startswith("#"):
                continue
            try:
                patterns.append(re.compile(line))
            except re.error as e:
                raise BadTestPaths(f"is not a valid regular expression ({e})", number)
        if patterns:
            return patterns
    return [re.compile(NOT_UNDER_DOCS + f"(?:{p})") for p in DEFAULT_TEST_PATHS]


def current_branch(cwd):
    try:
        out = subprocess.run(["git", "-C", cwd, "rev-parse", "--abbrev-ref", "HEAD"],
                             capture_output=True, text=True, timeout=5)
        return out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


RULE4_WORDS = ("rebase", "sdlc-tidy", "git-pull")
GIT_NAME = re.compile(r"\bgit\b")
PULL_WORD = re.compile(r"\bpull\b")
QUOTES = {ord(c): None for c in "'\"\\"}
READ_ONLY = {"cat", "head", "tail", "ls", "stat", "file", "wc", "grep", "egrep", "fgrep", "diff", "cmp", "readlink",
             "realpath", "basename", "dirname", "echo", "printf", "test", "cd", "pwd"}
GIT_READ_ONLY = {"log", "show", "diff", "status", "blame"}
SEPARATOR = re.compile(r"\|\||&&|[|;]")
NOT_READ_ONLY_CHARS = set("$`<>()\n")
SHOW_CHARS = re.compile(r"[A-Za-z0-9._/~^@ -]+")
SCRIPT = re.compile(r"(?:~/|/|\.{1,2}/)?(?:[A-Za-z0-9._-]+/)*sdlc-tidy")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/~^@-]*")


def normalise(command):
    """The text the word rules see (K2, K3): line continuations removed, then a $ before a quote, then the quotes."""
    out, i, n = [], 0, len(command)
    while i < n:
        j = command.find("\\", i)
        if j < 0:
            out.append(command[i:])
            break
        out.append(command[i:j])
        k = j
        while k < n and command[k] == "\\":
            k += 1
        run = k - j
        if k < n and command[k] == "\n" and run % 2 == 1:
            out.append("\\" * (run - 1))  # the last backslash escapes the newline: a line continuation
            i = k + 1
        else:
            out.append("\\" * run)
            i = k
    text = DOLLAR_QUOTE.sub("", "".join(out))
    return text.translate(QUOTES)


def word_texts(command):
    """The two texts every word rule reads; a hit in either counts. The second one keeps every newline, so a
    backslash at the end of a comment cannot glue the next line's first word onto the comment."""
    return normalise(command), command.translate(QUOTES)


def rule4_violation(command):
    """Rule 4: True if the command could rebase, pull, or run sdlc-tidy other than a plain --show run."""
    texts = word_texts(command)
    if not any(any(word in text for word in RULE4_WORDS) or git_then_pull(text) for text in texts):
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


def relative(path, project):
    path = os.path.normpath(path)
    project = os.path.normpath(project)
    if os.path.isabs(path) and (path == project or path.startswith(project + os.sep)):
        path = os.path.relpath(path, project)
    return path.replace(os.sep, "/")


def edited_paths(tool, tool_input):
    if tool == "NotebookEdit":
        return [tool_input.get("notebook_path", "")]
    return [tool_input.get("file_path", "")]


def git_then_pull(text):
    """Rule 4 trigger: the word git, and later the word pull. Same as \\bgit\\b.*\\bpull\\b, but linear."""
    git = GIT_NAME.search(text)
    return bool(git and PULL_WORD.search(text, git.end()))


def after(text, *words):
    """True if the regexes match in this order, each after the end of the one before (one search each: linear)."""
    end = 0
    for word in words:
        m = word.search(text, end)
        if not m:
            return False
        end = m.end()
    return True


def pushes(command):
    """Rule 1: the word push, gh ... pr ... create/merge/new, or gh ... api ... pulls; unless excepted."""
    hit = any(PUSH_WORD.search(t) or after(t, GH_WORD, PR_WORD, PR_WRITE) or after(t, GH_WORD, API_WORD, PULLS_WORD)
              for t in word_texts(command))
    return bool(hit) and not (read_only_use(command) or show_run(command))


def commits(command):
    """Rules 2 and 5: the word commit in either text, unless plain read-only or a --show run."""
    hit = any(COMMIT_WORD.search(t) for t in word_texts(command))
    return bool(hit) and not (read_only_use(command) or show_run(command))


def check(data):
    agent = data.get("agent_type") or ""
    tool = data.get("tool_name", "")
    tool_input = data.get("tool_input") or {}
    cwd = data.get("cwd") or os.getcwd()
    project = os.environ.get("CLAUDE_PROJECT_DIR") or cwd

    if tool == "Bash":
        command = tool_input.get("command", "")
        if pushes(command):
            deny(f"{agent} may not push or open/merge a pull request. Stop and report: the person does that at the final gate.")
        if commits(command):
            branch = current_branch(cwd)
            if branch in ("main", "master"):
                deny(f"{agent} may not commit on {branch}. Stop and report: work happens on a feature branch.")
            if agent not in MAY_COMMIT:
                deny(f"{agent} may not commit: the orchestrator commits each stage (spec:, tests:, feat:/fix:, docs:). "
                     "Leave your changes in the working tree and report.")
        if rule4_violation(command):
            deny(f"{agent} may not rebase, pull, or run sdlc-tidy other than a plain `sdlc-tidy <slug> --show`. A command "
                 "that mentions rebase, sdlc-tidy or git pull passes only as a plain read-only command (cat, grep, "
                 "git log/show/diff/status/blame, ...). Stop and report: the orchestrator does this at the final gate.")
        return

    if tool in EDIT_TOOLS and agent == "sdlc-implementer":
        try:
            patterns = test_patterns(project)
        except BadTestPaths as e:
            deny(f"sdlc-implementer may not edit any file: {e}. The guard cannot tell test files from code "
                 "until it is fixed. Stop and report.")
        for path in edited_paths(tool, tool_input):
            rel = relative(path, project)
            if any(p.search(rel) for p in patterns):
                deny(f"sdlc-implementer may not change {rel}: tests and the spec are written by other agents. "
                     "If a test or the spec looks wrong, leave it and report it as a test dispute or spec gap.")


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return  # not our input: no decision
    if not isinstance(data, dict):
        return  # not our input either
    agent = data.get("agent_type") or ""
    if not isinstance(agent, str) or not agent.startswith("sdlc-"):
        return  # the main session and other agents are not governed here
    try:
        check(data)
    except Exception as e:  # deny() raises SystemExit, which is not an Exception, so a decision passes through
        deny(f"guard error ({type(e).__name__}: {e}): {agent}'s call is denied because the guard could not check it. "
             "Stop and report.")


if __name__ == "__main__":
    main()
```

Notes on the design:
- **Linear time.** `normalise` makes one pass with `str.find`, then one `re.sub` with a fixed-width lookahead, then
  one `translate`. `word_texts` makes two texts, so every search runs at most twice. Every regex is a fixed word with
  lookarounds, or `NOT_UNDER_DOCS` applied to short paths. `after` runs one `search` per word, each from the end of
  the last match. Nothing backtracks over the command.
- **(A2) Why bare words again.** A1's condition ("push or commit only with a git/gh word or a run-time sign") cannot
  be complete. The second review got past it with:
  - a `git` word split after a comment backslash;
  - case variants (`GIT`, `Git`);
  - a symlink to git (`/tmp/g push`);
  - interpreter options the `-c`/`-e` rule misses (`python3 -Ic`, `-c'…'`, `perl -we`, `perl -E`, `node -p`, and
    `printf … | python3`).

  Without the condition, each of these is denied by the word itself, as on main.
- **Why two texts (R2).** In bash, a backslash at the end of a comment does not continue the line. `normalise`
  cannot see comments, so in `echo hi # x\` + newline + `git push` it glues `git` to `x`. The second text keeps every
  newline. For push and commit, only one word is needed, so either text suffices. A multi-word order (`git` … `pull`,
  `gh` … `pr` … `create`) is matched within one text, so the comment shape can still hide those two patterns
  ("Still not caught").
- **`NOT_UNDER_DOCS` (R7).** The lookahead `^(?!docs/(?!specs/))` is checked once, at the start of the path. The lazy
  `(?s:.*?)` then lets the default pattern match anywhere, as `search` did before. A `^` inside a default pattern
  still matches only at position 0, because `MULTILINE` is not set.
- **Fail closed (R9, R10).** `deny()` raises `SystemExit`, which is a `BaseException`, so the `except Exception` in
  `main()` never swallows a decision. "Not a regular file" is checked before `open`, so a FIFO at `.sdlc/test-paths`
  cannot hang the hook.

### Guard decisions (A2)
The rows were reasoned from the A2 text, not run. Checks: `pushes` → "rule 1"; else `commits` → "rule 5" (rule 2 on
main); else `rule4_violation` → "rule 4"; else none. A feature-branch repo is assumed for rules 2 and 5, and
sdlc-api-contract gets no decision for rule-5 rows there.

| Command | Decision |
|---|---|
| `git com\` + newline + `mit -m x`, `git com$'m'it -m x`, `git com$"m"it -m x`, `git co''mmit -m x`, `git-commit -m x`, `/usr/lib/git-core/git-commit -m x`, `commit \| xargs git`, `pytest tests/commit/ -k $K`, `git commit-graph write`, `sdlc-tidy git-commit --show; git commit -m x`, `x\` + newline + `commit` (A2: the second text has `commit`), `echo hi # x\` + newline + `git commit -m y`, `g?t commit -m x`, `python3 -c "import os; os.system('gi'+'t commit -m x')"`, `pytest tests/commit/*`, (A2) `hg commit -m x`, `svn commit`, `pre-commit run`, and the E33 commit rows | rule 5 |
| `git pu\` + newline + `sh`, `g\` + newline + `it push`, `echo a\\` + newline + `git push`, `echo a\` + newline + `git push`, `echo a\\\` + newline + `git push`, `git pu$'s'h`, `$'git' push`, `echo push \| xargs git`, `G=git; $G push`, `$G push`, `` `echo git` push ``, `/usr/lib/git-core/git-push`, `gh repo sync --source x push`, `pytest tests/push/ && git status`, `cd /home/u/git/app && pytest tests/push`, `pytest --rootdir=.git tests/push`, `push.sh; gh pr view 1`, `git stash push -m wip`, `echo hi # x\` + newline + `git push`, `# x\` + newline + `git pu\` + newline + `sh`, `g[i]t push`, `gi{t,} push`, `printf '\x67it push' \| sh`, `echo push \| xargs hub`, `echo push \| xargs sh -c 'hub "$0"'`, `python3 -c "import os; os.system('gi'+'t push')"`, `node -e "require('child_process').execSync('gi'+'t push')"`, `eval hub push`, `gh pr new --fill`, `gh -R o/r pr new`, `gh api repos/o/r/pulls -f title=x`, `gh api -X POST repos/o/r/pulls`, `gh api repos/o/r/pulls/12/merge -X PUT`, `gh api repos/o/r/pulls`, `gh api --method GET repos/o/r/pulls`, `gh pr list --search new`, `~/.claude/bin/sdlc-tidy git-push`, `~/.claude/bin/sdlc-tidy git-push --show $(x)`; (A2, K6 over-blocks) `go test ./internal/push/...`, `go test ./internal/push/... $X`, `pytest tests/push/`, ``pytest tests/push/ `x` ``, `npm run push`, `npm run push -- --ci`, `make push`, `make -C build push`, `make -e push`, `docker push img`, `curl https://github.com/o/r/push`, `python3 -m pytest tests/push`, `pytest -k push`, `pytest tests/push/*.py`, `bash scripts/test.sh tests/push`, `set -e; make push`, `pytest -c setup.cfg tests/push`, `./scripts/push.sh`; and the E33 push rows | rule 1 |
| `git reb\` + newline + `ase main`, `sdlc-ti\` + newline + `dy x`, `git pu\` + newline + `ll`, `git reba$'s'e`, `sdlc-tid$'y' x`, `echo hi # x\` + newline + `git pull` | rule 4 |
| `pytest tests/test_commit.py`, `python3 -m unittest tests.test_commit_ownership` (the underscore joins the word), `ls tests/push/*` (a read-only use), `gh api repos/o/r/issues`, `gh pr view 3`, `gh pr list`, `echo gh api repos/o/r/pulls`, `grep -n 'gh pr new' README.md`, `~/.claude/bin/sdlc-tidy commit-ownership --show`, `~/.claude/bin/sdlc-tidy push-fix --show`, `/home/u/git/x/bin/sdlc-tidy push-fix --show`, `sdlc-tidy git-commit --show --base main`, `/home/u/git/x/bin/sdlc-tidy push-fix --show --allow-mixed --base origin/main`, `echo git push`, `grep -n 'git commit' README.md`, `git log --grep commit`, `pushd /tmp`, `git status` | none |

Here `\` is one backslash and `\\` two.

### Timing rows (R11)
Python expressions. The expected result is (`pushes`, `commits`, `rule4_violation`).

| Row | Command | Expected | Measured on the original text (Python 3.10) |
|---|---|---|---|
| L1 | `"git" + " --git-dir=v" * 20000 + " status"` | (False, False, False) | 0.014 s |
| L2 | `"git" + " --git-dir=v" * 40 + " x"` | (False, False, False) | 0.000 s |
| L3 | `"git" + " --git-dir=v" * 20000 + " commit"` | (False, True, False) | 0.137 s |
| L4 | `"git com" + "\\\n" * 50000 + "mit"` | (False, True, False) | 0.051 s |
| L5 | `"\\" * 100001 + "\n" + "git status"` | (False, False, False) | 0.013 s |
| L6 | `"git status " + "$'" * 50000` | (False, False, False) | 0.011 s |
| L7 | `"git " + "\\'" * 50000 + " push"` | (True, False, False) | 0.105 s |

The pre-A3 quadratic `\bgit\b.*\bpull\b` took 26.3 s on L1's text, so the 1.0 s bound tells linear from quadratic. In
the subprocess run (implementer agent, feature-branch repo, `timeout=20`): L1 gives no decision, L3 and L4 give
`COMMIT_REASON`, and L7 gives `PUSH_REASON`. (A2) The rows and results are unchanged.

### bin/sdlc-tidy edits (R15-R21)
B1-B9 are the original edits, as at 8211aeb. C1-C5 are the A1 edits, as at f7e8373. D1-D4 are the A2 edits, in
"Amendment 2". In brief:
- B1 is the docstring line about the one network command.
- B2 adds `LS_REMOTE_TIMEOUT`, `HEX_OID` and `q`.
- B3/C1 cover `test_command` and M30.
- B4 covers M31.
- B5, C2, C3, C4, D1, D2, D3 and D4 cover `tidy_command`, `push_target`, `looks_like_url` and `remote_tag_state`.
- B6/C5 cover the after-view lines.
- B7 and B8 are the quoted `run it:` and summary-failure undo lines.
- B9: nothing else changes.

Summary after a tidy (stdout), from the see-again line on:
```
  see it again:  git log --graph --oneline --boundary <base>..refs/heads/<branch> <base>..refs/tags/<tag> --
                 <tidy-path> <slug> --show[ --base <ref>][ --allow-mixed]
  undo:          git reset --hard refs/tags/<tag>
  push (yours):  git push --force-with-lease=refs/heads/<branch>:<sha> <remote> refs/heads/<branch>:refs/heads/<branch>
  note: <branch> tracks <remote>/<other>; the push above goes to <remote>/<branch> instead
  note: <remote>/<branch> still has the raw history; the push above replaces it

  raw tag:       <status>
  keep it:       git push <remote> refs/tags/<tag>
  drop it:       git tag -d <tag>  # undo stops working after this
  view trail:    git log --oneline <base>..refs/tags/<tag> --
```
Each name is quoted per R17, and each note line appears only when R18 says. With no remote-tracking ref, or (A2) a
push remote that looks like a URL or path, the push is `git push <remote> refs/heads/<branch>:refs/heads/<branch>`.

Message and line IDs (continuing tidy-history's table):

| ID | Text | Key phrase |
|---|---|---|
| M30 | `cannot read .sdlc/test-cmd (<reason>); fix it, or pass --test-cmd "<command>" or --no-tests`; `<reason>` is `not a regular file`, the strerror, or `not valid UTF-8` | `cannot read .sdlc/test-cmd` |
| M31 | `<str(BadTestPaths)>; fix it first` | `.sdlc/test-paths` |
| N2 | (stderr, tidy mode only, after the update) `sdlc-tidy: checking whether <remote> has <tag>` | `checking whether` |
| N3 | `<remote> has a different <tag> (<first 7 hex digits of the remote's object name>)` | `has a different` |
| N4 | `  warning:       <remote> already has a different <tag>: keep this trail under another tag name, or delete that tag on <remote> yourself` | `already has a different` |
| N5 | `  note: <branch> tracks <remote>/<other>; the push above goes to <remote>/<branch> instead` | `tracks` |

### PIPELINE.md (R13)
CLASH_CHECK, exactly this text, on one line:
```
git for-each-ref --format='%(refname)' refs/tags/sdlc | awk -v c='<slug>' '$0 == "refs/tags/sdlc" || $0 == "refs/tags/sdlc/" c || $0 == "refs/tags/sdlc/" c "/raw" || index($0, "refs/tags/sdlc/" c "/raw/") == 1'
```
The spec writer ran it, with `<slug>` = `x`, in throwaway repos. It printed the ref for `refs/tags/sdlc`,
`refs/tags/sdlc/x`, `refs/tags/sdlc/x/raw` and `refs/tags/sdlc/x/raw/old`. It printed nothing for no refs, and for
`refs/tags/sdlc/y/raw`, `refs/tags/sdlc/x/rawx`, `refs/tags/sdlcx`, `refs/tags/sdlc/x.y/raw` and
`refs/tags/sdlc/xx/raw`.

1. The slug rule: the base text, then "Then check that no tag is in the way of `sdlc/<slug>/raw` (sdlc-tidy would
   refuse the slug): this read-only command must print nothing:" with CLASH_CHECK in backticks, then "If it prints
   `refs/tags/sdlc`, stop and show me: no slug can work until that tag is gone. If any other check fails, stop and ask
   me for one."
2. "Roles by path": the tests role reads "a match for a pattern in the project's `.sdlc/test-paths` (used as written)
   or, without that file, the guard's default test paths (… ; never a path under the top-level `docs/` folder other
   than `docs/specs/`, so `docs/testing/test-strategy.md` is docs)".
3. Feature step 8: "Never run the push, keep or drop commands it prints; they are mine.", wrapped to 120 characters
   at most (A1).
4. The bug-pipeline slug loop: "for which the tag check of the slug rule (with `<candidate>` for `<slug>`) prints
   nothing, and that passes the rest of the slug rule. If the tag check prints `refs/tags/sdlc`, stop and show me."

All four are in place at f7e8373. A2 does not change PIPELINE.md. Its Roles text still names `DEFAULT_TEST_PATHS`
and is unaffected by R3.

### README.md, Part A (R12)
1. (A2) The guard bullet becomes:
```
- [hooks/guard.py](hooks/guard.py) (`PreToolUse`): denies every sdlc agent `git push`, `gh pr create` / `merge` /
  `new`, `gh api … pulls` and a `git commit` on main or master. It denies `git commit` on any branch to every sdlc
  agent except sdlc-api-contract, the one-off setup agent outside the pipelines: the orchestrator commits each stage
  (`spec:`, `tests:`, `feat:`/`fix:`, `docs:`) and every later correction as a fixup. It also denies every sdlc agent
  `git rebase`, every `git pull`, and any `sdlc-tidy` run other than a plain `sdlc-tidy <slug> --show`. These are
  strict word rules, not a shell parser. They read the command twice, with quotes and backslashes removed: once with
  line continuations and a `$` before a quote removed too, and once with every newline kept; a hit in either counts.
  A command that has the word `push`, `commit` (for the agents that may not commit, and on main or master), `rebase`
  or `sdlc-tidy`, the word `git` followed later by `pull`, `gh` … `pr` … `create`/`merge`/`new`, or
  `gh` … `api` … `pulls` is denied unless it is a plain read-only command (such as `cat`, `grep` or `git log`) or a
  plain `--show` run. Over-blocking is on purpose: `git stash push`, `git commit-graph`, a commit message that
  mentions push, rebase or sdlc-tidy, and a test run whose path or argument holds the word `push` or `commit`
  (`go test ./internal/push/...`) are denied too. It denies the implementer any edit to test files or `docs/specs/`.
  Test paths have sensible defaults (test folders, `*.test.*`, `*_test.go`, `*Test.java`, …), which never match a
  path under the top-level `docs/` folder other than `docs/specs/`, so the implementer may edit `docs/testing/*.md`;
  a project can list its own regular expressions in `.sdlc/test-paths`, used as written (a leading UTF-8 byte-order
  mark is ignored). The guard fails closed: if `.sdlc/test-paths` cannot be used (an invalid regular expression,
  not UTF-8, unreadable, or not a file), every edit by the implementer is denied, with the file and line in the
  reason, and any other error while checking an sdlc agent's call denies it as a "guard error".
```
2. The "Rules that must hold are hooks" row: after "and the implementer editing tests or the spec." insert
   `It fails closed: a call it cannot check is denied.` (in place at f7e8373)
3. The first limits bullet (A1, in place at f7e8373):
```
- The guard sees tool calls, not intent: an agent could still change a test through a shell command (`sed -i`) instead
  of the Edit tool, because rule 3 covers only the edit tools, not writes through Bash. `.sdlc/test-paths` itself is
  not a test path, so the implementer may edit it. The reviewer's check and the person at the gate are the second
  line.
```
4. (A2) The push/commit limits bullet becomes:
```
- The rules for `push` and `commit` are word matches of the same kind as the rule above, with the same limits: a
  word built at run time, an alias (`git ci`) or a script that commits or pushes without naming it, and commands
  that make commits under another name (`git merge`, `cherry-pick`, `revert`, `am`) are not caught. Also not caught,
  because the word is not whole in the command text: brace expansion inside the word (`git co{m,}mit`), and `$'\x…'`
  escapes or `${X}` inside it. A backslash-newline or `$'…'`/`$"…"` inside the word is caught: the guard removes
  line continuations and a `$` before a quote before it looks for words, and it also reads the text with every
  newline kept, so a backslash that ends a comment cannot hide the next line. Rule 1 catches `gh pr new` and every
  `gh api … pulls` call, reads included, but not a pull request opened through `gh api graphql`, and not
  `gh repo sync`, `gh pr reopen`, or `gh api -X POST`/`PATCH` (or `-f`/`-F`) calls to other endpoints. Quotes and
  backslashes that only wrap a whole word do not help, nor do git's own options, because only the word counts.
  Over-blocking is the other side of this: any command with `push` or `commit` as a word, other than a plain
  read-only command or `--show` run, is denied, whether or not it runs git, for example
  `go test ./internal/push/...`, `pytest tests/push/`, `pre-commit run`, `docker push` and `make push`; so is
  `gh pr list --search new`, and so is a sdlc-api-contract commit message that mentions pull (rule 4). Rule 2 reads
  the branch from the folder the command runs in, not from a `-C` path. Staging and resetting are forbidden only in
  the agent files. Before each commit, the orchestrator checks that HEAD is still the commit it made last, and
  stops if an agent committed anyway. Every agent is also told not to rephrase, split or wrap a denied command to
  get past the guard, or reach its effect another way; Claude Code's permission classifier, where it is enabled, and
  the orchestrator's HEAD check are the backstops. Details:
  [docs/specs/followups-guard-tidy.md](docs/specs/followups-guard-tidy.md), "Still not caught", and
  [docs/specs/commit-ownership.md](docs/specs/commit-ownership.md), "Known issues".
```
5. The sdlc-tidy limits bullet (A1, in place at f7e8373):
```
- `sdlc-tidy`'s one network check leaves credential helpers and `SSH_ASKPASS` alone, so private remotes keep working,
  but a graphical helper may still show a dialog during the check (at most 10 seconds). A printed `sdlc-tidy` path
  that needs quoting (a `CLAUDE_CONFIG_DIR` with a space or another such character) does not pass the guard's
  `--show` exception, so an agent cannot run that `--show` line; the orchestrator can.
```

### README.md, Part B (R22)
1. The refusal sentence: "It also refuses if the tag already exists, the working tree is not clean, a fixup matches
   no single earlier commit, the branch has merge or `squash!`/`amend!` commits, or `.sdlc/test-cmd` or
   `.sdlc/test-paths` cannot be used (the refusal names the file, and the line for `.sdlc/test-paths`)." (in place)
2. The example summary ends with the push line, the raw-history note and the four block lines, as at f7e8373.
3. (A2) The paragraph after the example becomes:
```
To undo, run `git reset --hard refs/tags/sdlc/<slug>/raw`. It never pushes: the push commands are printed for the
person. The push line goes to the same branch name on the push remote, pins the lease to the remote-tracking commit
(`--force-with-lease=refs/heads/<branch>:<sha>`), and is a plain push when there is no remote-tracking branch; if the
branch tracks a differently named branch there (say `origin/main`), a note says so instead of pushing to it. Every
name in a printed command is shell-quoted where it needs it, and the printed `sdlc-tidy` path is
`$CLAUDE_CONFIG_DIR/bin/sdlc-tidy` (with `~` expanded and made absolute) when that variable is set, as install.sh
uses it. It runs no network command except one read-only `git ls-remote` at the end of a successful tidy: it asks the
push remote's push URL (`git remote get-url --push`), for at most 10 seconds and without prompting, whether it has
the raw tag. A push remote given as a URL or a path is asked directly. If the tag exists only in this clone, or the
check could not tell, the summary says so and prints how to keep it (push the tag), drop it (`git tag -d`; undo stops
working after that) or view the raw trail; if the remote has a different tag of that name, it warns instead of
offering the push. `--show` and refusals never touch the network.
```

### Still not caught
These are the limits that remain after this branch. The README's limits bullet links here.
- (A2) Commit-ownership K6 stays open: a test run whose path or argument holds the word `push` or `commit`
  (`go test ./internal/push/...`, `pytest tests/push/`, `pre-commit run`) is over-blocked, and so are non-git tools
  (`docker push`, `make push`, `hg commit`, `svn commit`). A test path where the word touches an underscore
  (`tests/test_commit.py`) passes.
- Brace expansion inside a word (`git co{m,}mit`, `git pu{s,}h`, `re{b,}ase`): commit-ownership K4.
- `$'\x…'` and other ANSI-C escapes inside a word: `git com$'\x6d'it` normalises to `comx6dit`.
- `${X}` and every other word built entirely at run time: `'com'+'mit'` in an interpreter, words built by
  `printf … | sh`, globs that drop a letter, aliases (`git ci`), and scripts or Makefile targets that commit or push
  without naming it. (A2) A command where the word itself appears, whatever builds `git` around it (`GIT`, `/tmp/g`,
  `python3 -Ic "…'gi'+'t commit …'"`), is denied.
- The comment gap (A1, A2; a known issue for a later branch). It remains only for the ordered patterns: a comment
  that ends in a backslash, followed by a line whose pattern word is split by a real continuation. Examples are
  `# x\` + newline + `git pu\` + newline + `ll` (rule 4) and `# x\` + newline + `gh pr cre\` + newline + `ate`
  (rule 1). For push and commit the gap is closed: `# x\` + newline + `g\` + newline + `it push` and
  `# x\` + newline + `git pu\` + newline + `sh` are denied.
- Commands that make commits under another name (`git merge`, `cherry-pick`, `revert`, `am`, `stash`).
- `gh api graphql` mutations that open or merge a pull request, `gh repo sync`, `gh pr reopen`, and
  `gh api -X POST`/`PATCH` (or `-f`/`-F`) calls to endpoints other than `pulls`.
- Rule 3 covers only the edit tools, not writes through Bash. `.sdlc/test-paths` is not a test path, so the
  implementer may edit it.
- sdlc-tidy's check leaves credential helpers and `SSH_ASKPASS` alone, so a graphical helper may show a dialog during
  it (at most 10 seconds).
- A printed sdlc-tidy path that needs quoting does not pass the guard's `--show` exception.
- Over-blocking that stays:
  - every command with the word `push` or `commit` that is not a plain read-only command or `--show` run (K6, above);
  - `git stash push`, `git commit-graph`, `git merge --no-commit`;
  - commit messages that mention push;
  - `gh pr list --search new` and other reads that have `gh`, then `pr`, then `new`/`create`/`merge` in that order;
  - sdlc-api-contract commit messages that mention pull (commit-ownership K7).
- Rule 2 reads the branch from the payload's `cwd`, not from a `-C` path.

## Edge cases
E1. (A1, A2) Backslashes before a newline:
    - `echo a\\` + newline + `git push` (an even run) → rule 1;
    - `echo a\` + newline + `git push` and `echo a\\\` + newline + `git push` (odd runs; the shell reads `agit`) →
      rule 1 (the second text keeps the newline: an accepted over-block);
    - (A2) `x\` + newline + `commit` → rule 5 (the second text has `commit`), as on main.
E2. Quote forms inside a word:
    - `git com$'m'it -m x`, `git com$"m"it -m x`, `git co''mmit -m x` → rule 5;
    - `git pu$'s'h` and `$'git' push` → rule 1;
    - `git reba$'s'e` and `sdlc-tid$'y' x` → rule 4.
E3. (A2) Push and commit inside paths:
    - `/usr/lib/git-core/git-push`, `cd /home/u/git/app && pytest tests/push`, `pytest --rootdir=.git tests/push` and
      `curl https://github.com/o/r/push` → rule 1 (the word alone counts);
    - `/usr/lib/git-core/git-commit -m x` and `git-commit -m x` → rule 5.
E4. Pipes: `echo push | xargs git` → rule 1; `commit | xargs git` → rule 5.
E5. (A2) A `$` or backtick changes nothing; the word decides: `$G push`, `G=git; $G push`, `` `echo git` push ``,
    `go test ./internal/push/... $X` and ``pytest tests/push/ `x` `` → rule 1; `pytest tests/commit/ -k $K` → rule 5.
E6. Over-blocking:
    - `pytest tests/push/ && git status`, `push.sh; gh pr view 1`, `git stash push -m wip` and
      `gh pr list --search new` → rule 1;
    - `git commit-graph write` → rule 5.
E7. (A2) K6 stays; these are accepted over-blocks:
    - `go test ./internal/push/...`, `pytest tests/push/`, `npm run push`, `make push` and `docker push img` → rule 1
      for every sdlc agent;
    - `hg commit -m x`, `svn commit` and `pre-commit run` → rule 5 for the governed agents, and no decision for
      sdlc-api-contract on a feature branch;
    - on main: `pytest tests/commit/`, `hg commit -m x` and `pre-commit run` → rule 2 for sdlc-implementer and
      sdlc-api-contract;
    - `pytest tests/test_commit.py` and `python3 -m unittest tests.test_commit_ownership` → no decision, on a feature
      branch and on main (the underscore joins the word).
E8. Show runs:
    - `~/.claude/bin/sdlc-tidy commit-ownership --show`, `~/.claude/bin/sdlc-tidy push-fix --show`,
      `/home/u/git/x/bin/sdlc-tidy push-fix --show`, `sdlc-tidy git-commit --show --base main` and
      `/home/u/git/x/bin/sdlc-tidy push-fix --show --allow-mixed --base origin/main` → no decision;
    - `~/.claude/bin/sdlc-tidy git-push` (not `--show`) → rule 1's reason;
    - `sdlc-tidy git-commit --show; git commit -m x` → rule 5;
    - `~/.claude/bin/sdlc-tidy git-push --show $(x)` → rule 1.
E9. Rule 2 with normalised words: on main, `git com\` + newline + `mit -m x` and `git com$'m'it -m x` → rule 2's reason
    for sdlc-implementer and for sdlc-api-contract.
E10. sdlc-api-contract on a feature branch:
    - `git com\` + newline + `mit -m x` → no decision;
    - `git pu\` + newline + `sh` → rule 1;
    - `git commit -m "Add pull-to-refresh"` → rule 4 (K7).
E11. gh forms:
    - `gh pr new --fill`, `gh -R o/r pr new`, `gh api repos/o/r/pulls`, `gh api --method GET repos/o/r/pulls`,
      `gh api -X POST repos/o/r/pulls`, `gh api repos/o/r/pulls -f title=x` and
      `gh api repos/o/r/pulls/12/merge -X PUT` → rule 1;
    - `gh api repos/o/r/issues`, `gh pr list`, `gh pr view 3`, `echo gh api repos/o/r/pulls` and
      `grep -n 'gh pr new' README.md` → no decision.
E12. Very long commands (L1-L7) → the listed results, each within 1.0 s in-process. L1, L3, L4 and L7 as a subprocess
    → the listed decisions.
E13. A bad `.sdlc/test-paths` → every sdlc-implementer Edit, Write, MultiEdit and NotebookEdit is denied with the R9
    reason. The `str(e)` per case:
    - `# c\n^checks/\n(\n` → `.sdlc/test-paths line 3 is not a valid regular expression (`…;
    - `^a/\n\xff\n` → `.sdlc/test-paths line 2 is not valid UTF-8`;
    - a directory, or a dangling symlink → `.sdlc/test-paths is not a regular file`;
    - mode 000 (skipped as root) → `.sdlc/test-paths cannot be read (Permission denied)`.

    With the same file, sdlc-test-writer's Edit and sdlc-implementer's Bash `ls` give no decision, and
    sdlc-implementer's Bash `git push` → rule 1. An empty file, or one with only `#` and blank lines, gives the
    defaults. A file `\xef\xbb\xbf^checks/\n` gives one pattern `^checks/`; `\xef\xbb\xbf^a/\n\xff\n` →
    `.sdlc/test-paths line 2 is not valid UTF-8`.
E14. Guard errors and bad input:
    - for sdlc-implementer and sdlc-reviewer, a Bash payload whose `tool_input` is the string `"x"`, or whose
      `command` is `["git", "status"]` → denied, the reason starting `guard error (AttributeError: `;
    - an sdlc-implementer Edit whose `file_path` is `5` → denied, the reason starting `guard error (TypeError: `;
    - the same payloads with `agent_type` `""` or `Explore` → no decision;
    - input `not json`, `[1, 2]`, `"x"`, or `{"agent_type": 5, …}` → no decision, exit 0, empty stdout.
E15. Default test paths and `docs/`:
    - sdlc-implementer may edit `docs/testing/test-strategy.md`, `docs/tests/test_x.py` and `docs/usage.md`;
    - `docs/specs/x.md`, `tests/test_x.py`, `sub/docs/testing/x.md` and `testing/x.md` → denied by rule 3;
    - with a custom `.sdlc/test-paths` holding `(^|/)testing/`, `docs/testing/x.md` → denied.
E16. Mixed fixups after K8:
    - `docs/testing/test-strategy.md` with `x.py` → tidies without `--allow-mixed`;
    - `docs/testing/test-strategy.md` with `tests/test_x.py` → M18 with `  tests: tests/test_x.py` and
      `  code/docs: docs/testing/test-strategy.md`.
E17. A bad `.sdlc/test-paths` in sdlc-tidy:
    - with fixups, `sdlc-tidy x` and `--show` → M31 naming the file and line, exit 1, nothing changed;
    - a directory → `.sdlc/test-paths is not a regular file; fix it first`;
    - with no fixups → N1, exit 0.
E18. Tag clashes: `refs/tags/sdlc` → CLASH_CHECK prints it (stop and show me), and sdlc-tidy refuses with M29. Then:
    - `refs/tags/sdlc/x`, `refs/tags/sdlc/x/raw` (M9) and `refs/tags/sdlc/x/raw/old` → printed, and sdlc-tidy refuses;
    - `refs/tags/sdlc/y/raw`, `refs/tags/sdlc/x/rawx` and `refs/tags/sdlcx` → nothing printed, and sdlc-tidy tidies.
E19. `ls-remote` cannot tell, or is not run → `could not check <remote>; <tag> may exist only in this clone`, exit 0,
    and the refs moved. The cases:
    - no remote configured (`get-url` fails for `origin`, which does not look like a URL);
    - a fake ssh that prints garbage;
    - a fake ssh that fails, seeing `GIT_TERMINAL_PROMPT=0` in its own session;
    - a fake ssh that hangs (given up after about 10 s, its process group killed, finished within 30 s).
E20. The remote has only `refs/tags/a/refs/tags/sdlc/x/raw` → `<tag> exists only in this clone`. The remote's output
    never appears on stdout or stderr.
E21. The remote has `refs/tags/sdlc/x/raw` at the raw commit → no blank line and no raw-tag block.
E22. Names that need quoting: branch `feature/a;b`, slug `a$b` and push remote `my fork`. Every printed command, split
    with `shlex.split`, gives exactly the intended arguments. `<status>` is
    `could not check my fork; sdlc/a$b/raw may exist only in this clone` (`my fork` does not look like a URL).
E23. (A1, A2) Tracking config variants. The push line is always
    `git push <remote> refs/heads/feature/x:refs/heads/feature/x` (no remote-tracking ref). The cases:
    - `branch.feature/x.remote=origin`, `merge=refs/heads/other` → plus
      `  note: feature/x tracks origin/other; the push above goes to origin/feature/x instead`;
    - a branch made with `git checkout -b feature/x origin/main` (`merge=refs/heads/main`) → plus
      `  note: feature/x tracks origin/main; the push above goes to origin/feature/x instead`, and no line pushes to
      `refs/heads/main`; the after-view shows the same note;
    - (A2) `merge=main` (a short name) → plus `  note: feature/x tracks origin/main; the push above goes to
      origin/feature/x instead`;
    - the first case with `branch.feature/x.pushRemote=fork` → `git push fork …`, and no tracking note;
    - `merge=refs/tags/v1`, `merge=refs/heads/`, `merge=refs/heads/feature/x`, (A2) `merge=feature/x`, or `merge`
      unset → no tracking note;
    - `remote.pushDefault=origin` with `branch.feature/x.remote=origin`, `merge=refs/heads/other` → the tracking note.
E24. Remote-tracking refs:
    - `refs/remotes/<remote>/feature/x` exists → the lease is `--force-with-lease=refs/heads/feature/x:<its full sha>`,
      and in tidy mode the raw-history note names `<remote>/feature/x`;
    - only `refs/remotes/origin/other` exists → a plain push, no raw-history note, and the tracking note.
E25. (A2) `CLAUDE_CONFIG_DIR` (sdlc-tidy runs in the repo top folder `<top>` in the tests):
    - unset or empty → `~/.claude/bin/sdlc-tidy`;
    - `/home/u/.config/claude` → `/home/u/.config/claude/bin/sdlc-tidy`, which passes the guard's `show_run`;
    - `/x/` → `/x/bin/sdlc-tidy`;
    - `/a b/cfg` → `'/a b/cfg/bin/sdlc-tidy'`;
    - `cfg` → `shlex.quote(os.path.join(<top>, "cfg", "bin", "sdlc-tidy"))` (made absolute);
    - `~/cfg` with `HOME=<home>` → `shlex.quote(os.path.join(<home>, "cfg", "bin", "sdlc-tidy"))`.

    Each shows in `run it:` and in the second see-again line.
E26. Offline modes, with the push URL served by a fake ssh that touches a marker and hangs: `--show` (preview),
    `--show` (after-view, status `not checked (--show stays offline); …`), a refusal (M10), a refusal (M23), and
    "nothing to tidy". None creates the marker or prints N2, and each finishes in under 5 s.
E27. `.sdlc/test-cmd`:
    - committed bytes `\xff true\n` → M30 `(not valid UTF-8)`;
    - mode 000, git-ignored and untracked (skipped as root) → M30 `(Permission denied)`;
    - an ignored folder, or a dangling symlink → M30 `(not a regular file)`;
    - `\xef\xbb\xbftrue\n` → the command is `true`, and the tidy succeeds;
    - `--test-cmd true` or `--no-tests` → tidies;
    - `--show` → preview, exit 0.
E28. The remote has `refs/tags/sdlc/x/raw` at another object → `<remote> has a different sdlc/x/raw (<7 hex>)`, then
    the N4 warning instead of `keep it:`, then `drop it:` and `view trail:`, exit 0. With remote `up` and the tag at
    `main`, the status line is exactly `  raw tag:       up has a different sdlc/x/raw (` + `git rev-parse main`'s first
    7 characters + `)`.
E29. (A1) A backslash that ends a comment:
    - `echo hi # x\` + newline + `git push` → rule 1;
    - `echo hi # x\` + newline + `git commit -m y` → rule 5;
    - `echo hi # x\` + newline + `git pull` → rule 4;
    - `# x\` + newline + `git pu\` + newline + `sh` → rule 1.
E30. (A1, A2) Run-time forms that still hold the word are denied by the word:
    - `g[i]t push`, `gi{t,} push`, `printf '\x67it push' | sh`, `echo push | xargs hub`,
      `echo push | xargs sh -c 'hub "$0"'`, `python3 -c "import os; os.system('gi'+'t push')"`,
      `node -e "require('child_process').execSync('gi'+'t push')"` and `eval hub push` → rule 1;
    - `g?t commit -m x` and `python3 -c "import os; os.system('gi'+'t commit -m x')"` → rule 5, with no decision for
      sdlc-api-contract.
E31. (A1, A2) Over-blocks: `pytest tests/push/*.py`, `bash scripts/test.sh tests/push`, `set -e; make push`,
    `make -e push`, `pytest -c setup.cfg tests/push`, `./scripts/push.sh`, `npm run push -- --ci`,
    `make -C build push`, `python3 -m pytest tests/push` and `pytest -k push` → rule 1. `pytest tests/commit/*` →
    rule 5. `ls tests/push/*` → no decision (a read-only use).
E32. (A1, A2) A push URL that differs from the fetch URL, and URL-like push remotes:
    - `remote.origin.url` is bare repo A (no tag) and `remote.origin.pushurl` is bare repo B (the tag at the raw
      commit) → no raw-tag block (B is asked); the reverse → `exists only in this clone`;
    - (A2) `branch.feature/x.pushRemote=<path of B>` (B holds the tag at the raw commit) → B is asked directly, so
      there is no raw-tag block. The push line is `  push (yours):  git push <q(B)> refs/heads/feature/x:refs/heads/feature/x`,
      with no lease and no note;
    - (A2) `branch.feature/x.pushRemote=example.invalid:x.git` (scp-like), with a fake-ssh `core.sshCommand` that
      prints garbage → the fake ssh was asked (its probe file exists), and the status is
      `could not check example.invalid:x.git; …`;
    - (A2) `branch.feature/x.pushRemote=nosuch` (not a remote, not URL-like) → `could not check nosuch; …`, and the
      fake ssh is never run.
E33. (A2) The second-review holes, all denied by the bare word. Rows (Python literals):
    - `"# x\\\ng\\\nit push"` → rule 1;
    - `"# x\\\ng\\\nit commit -m x"` → rule 5;
    - `"GIT commit -am x"` → rule 5; `"Git push"` → rule 1;
    - `"/tmp/g push origin HEAD:main"` → rule 1;
    - `"python3 -Ic \"import os; os.system('gi'+'t commit -am x')\""` → rule 5;
    - `"python3 -c'import os; os.system(\"gi\"+\"t push\")'"` → rule 1;
    - `"perl -we 'system(\"gi\".\"t\", \"commit\", \"-am\", \"x\")'"` → rule 5;
    - `"perl -E 'system(\"gi\".\"t\", \"push\")'"` → rule 1;
    - `"node -p \"require('child_process').execSync('gi'+'t push')\""` → rule 1;
    - `"printf 'import os; os.system(\"gi\"+\"t commit -am x\")' | python3"` → rule 5.

    On main, the rule-5 rows → rule 2 for sdlc-implementer and sdlc-api-contract. On a feature branch, the rule-5 rows
    give no decision for sdlc-api-contract.

## Test plan
| Test | Covers (R#/E#) | Type | File |
|---|---|---|---|
| `GuardFunctions.test_normalise_examples` | R1 | unit | tests/test_hooks.py |
| `GuardBash.test_line_continuations_inside_a_word_are_denied` (A2: changed) | R1, R2, E1, E2 | integration | tests/test_hooks.py |
| `GuardBash.test_dollar_quotes_inside_a_word_are_denied` | R1, R2, E2 | integration | tests/test_hooks.py |
| `GuardBash.test_push_and_commit_are_bare_words` (A2: replaces `test_push_and_commit_need_a_git_or_gh_word` and `test_run_time_signs_over_block_by_design`) | R3, E7, E31 | integration | tests/test_hooks.py |
| `GuardBash.test_push_and_commit_words_anywhere_are_denied` (A2: renamed from `test_git_or_gh_word_anywhere_or_a_dollar_counts`, changed) | R3, E3, E4, E5, E6 | integration | tests/test_hooks.py |
| `GuardBash.test_show_runs_with_push_or_commit_in_the_slug_pass` | R4, E8 | integration | tests/test_hooks.py |
| `GuardBash.test_gh_pr_new_and_api_pulls_are_denied` | R5, E11, E6 | integration | tests/test_hooks.py |
| `GuardBash.test_normalised_commits_keep_rule_order_and_reasons` | R6, R2, E9, E10 | integration | tests/test_hooks.py |
| `GuardBash.test_a_backslash_ending_a_comment_hides_nothing` | R2, E29 | integration | tests/test_hooks.py |
| `GuardBash.test_run_time_forms_with_the_word_are_denied` (A2: renamed from `test_signs_of_git_built_at_run_time_count`) | R3, E30 | integration | tests/test_hooks.py |
| `GuardBash.test_second_review_holes_are_denied` (A2: new) | R2, R3, E33 | integration | tests/test_hooks.py |
| `GuardFunctions.test_decision_functions_are_linear` | R11, E12 | unit | tests/test_hooks.py |
| `GuardBash.test_long_commands_get_the_right_decision` | R11, E12 | integration | tests/test_hooks.py |
| `GuardFunctions.test_test_patterns_raises_bad_test_paths` | R8, E13 | unit | tests/test_hooks.py |
| `GuardFunctions.test_usable_test_paths_files` | R7, R8, E13 | unit | tests/test_hooks.py |
| `GuardEdits.test_bad_test_paths_deny_every_implementer_edit` | R9, E13 | integration | tests/test_hooks.py |
| `GuardEdits.test_bad_test_paths_leave_other_agents_and_bash_alone` | R9, E13 | integration | tests/test_hooks.py |
| `GuardEdits.test_default_test_paths_skip_docs_other_than_specs` | R7, E15 | integration | tests/test_hooks.py |
| `GuardEdits.test_guard_error_denies_an_sdlc_agent_call` | R10, E14 | integration | tests/test_hooks.py |
| `GuardEdits.test_non_object_input_gives_no_decision` | R10, E14 | integration | tests/test_hooks.py |
| `Readme.test_readme_describes_commit_ownership` (A2: changed) | R12 | unit | tests/test_commit_ownership.py |
| `Readme.test_readme_lists_the_remaining_limits` | R12 | unit | tests/test_commit_ownership.py |
| `Pipeline.test_commits_section` | R13, R7 | unit | tests/test_commit_ownership.py |
| `Pipeline.test_bug_pipeline_commit_points` | R13, E18 | unit | tests/test_commit_ownership.py |
| `ClashCheck.test_documented_check_finds_every_clash` | R13, E18 | integration | tests/test_commit_ownership.py |
| `Docs.test_this_repo_has_a_test_command` | R14 | unit | tests/test_tidy.py |
| `Docs.test_pipeline_has_the_tidy_step` | R13 | unit | tests/test_tidy.py |
| `Docs.test_tidy_step_lines_fit_120_columns` | R13 | unit | tests/test_tidy.py |
| `RemoteCheck.test_local_only_tag_prints_the_block` | R15, R16, R23, E20 | integration | tests/test_tidy.py |
| `RemoteCheck.test_tag_on_the_remote_prints_no_block` | R15, R16, E21 | integration | tests/test_tidy.py |
| `RemoteCheck.test_remote_with_a_different_tag_is_named` | R15, R16, E28 | integration | tests/test_tidy.py |
| `RemoteCheck.test_unreachable_or_broken_remote_cannot_be_checked` | R15, R16, R23, E19 | integration | tests/test_tidy.py |
| `RemoteCheck.test_hanging_remote_gives_up_after_10_seconds` | R15, R23, E19 | integration | tests/test_tidy.py |
| `RemoteCheck.test_show_and_refusals_never_touch_the_network` | R15, R16, R23, E26 | integration | tests/test_tidy.py |
| `RemoteCheck.test_the_check_asks_the_push_url` (A2: changed) | R15, R18, R23, E32 | integration | tests/test_tidy.py |
| `Summary.test_summary_lines` | R16, R18 | integration | tests/test_tidy.py |
| `Tidy.test_never_pushes_or_touches_other_refs` | R15, R16, R18, E24 | integration | tests/test_tidy.py |
| `Summary.test_push_remote_follows_git_push_order` | R18, E24 | integration | tests/test_tidy.py |
| `Summary.test_push_goes_to_the_same_branch_and_pins_the_lease` (A2: changed) | R18, E23, E24 | integration | tests/test_tidy.py |
| `Summary.test_printed_commands_are_shell_quoted` | R17, E22 | integration | tests/test_tidy.py |
| `Summary.test_printed_path_follows_claude_config_dir` (A2: changed) | R19, E25 | integration | tests/test_tidy.py |
| `Prechecks.test_unusable_test_command_file_is_refused` | R20, E27 | integration | tests/test_tidy.py |
| `Plan.test_bad_test_paths_are_refused_before_any_change` | R21, E17 | integration | tests/test_tidy.py |
| `Plan.test_docs_outside_specs_is_code_docs_by_default` | R7, E16 | integration | tests/test_tidy.py |
| `Docs.test_readme_describes_the_network_check_and_push` (A2: changed) | R22 | unit | tests/test_tidy.py |

### Test details the test writer needs
The original and A1 details still hold except where "Amendment 2, test details" changes them.
- **Loading the guard in-process** (tests/test_hooks.py): `load_guard()` sets `sys.dont_write_bytecode = True` and
  uses `importlib.util.spec_from_file_location("sdlc_guard_under_test", GUARD)`, `module_from_spec` and
  `exec_module`.
- **Command lists**: use the commands and decisions from "Guard decisions (A2)" and the E rows exactly. Compare with
  `PUSH_REASON`, `COMMIT_REASON`, rule 2's text, the rule-4 prefix `<agent> may not rebase, pull, or run
  sdlc-tidy`, or `None`. Commands with commit words run in `GitRepo("feature/x")`, except the main-branch rows. The
  agents are `self.SDLC_AGENTS`, or `GOVERNED` for rule 5.
- **Fake servers**: `fake_ssh_remote(repo, body, name="origin")` (A1). For a URL-like push remote, set
  `core.sshCommand` to the fake ssh directly with `shell_script`.
- **ENV** drops `CLAUDE_CONFIG_DIR`. Unreadable-file cases skip as root.

## Implementation steps
The original steps (T1-T4, I1-I7) were done at 8211aeb and the A1 steps at f7e8373. Amendment 2's steps are BT1-BT4
and BI1-BI4 in "Amendment 2 (second review)". The test writer touches only tests/test_hooks.py, tests/test_tidy.py and
tests/test_commit_ownership.py. The implementer touches only hooks/guard.py, bin/sdlc-tidy and README.md. The spec
fixes every name, message and printed line, so the two can run in parallel.

I1 (still applies). **hooks/guard.py touches the live guard.**
- Write the complete file with **one Write call**, not a series of Edits. Every sdlc agent's next tool call, your
  own included, runs the file on disk.
- Do not create `.sdlc/test-paths` in this repo.
- If your next call is denied with `guard error (` or `may not edit any file:`, stop and report. The orchestrator
  (the main session) restores the last commit with `git checkout -- hooks/guard.py`.
- (A2) The A2 guard denies every Bash command with the word `push` or `commit` that is not a plain read-only one. So
  run the tests with `python3 -m unittest discover -s tests -v` or `python3 -m unittest tests.test_hooks -v`, whose
  text has neither word.

## Acceptance criteria
- `python3 -m unittest discover -s tests -v` (Python 3.10 and git 2.34.1 locally; Python 3.12 in CI) → all tests pass,
  with no network access.
- `python3 -c "import importlib.util as u; s=u.spec_from_file_location('g','hooks/guard.py'); m=u.module_from_spec(s); s.loader.exec_module(m); print(m.normalise('git com\\\\\nmit'))"`
  → `git commit`.
- (A2) `python3 -c "import importlib.util as u; s=u.spec_from_file_location('g','hooks/guard.py'); m=u.module_from_spec(s); s.loader.exec_module(m); print(hasattr(m, 'names_git'), hasattr(m, 'MAYBE_GIT'))"`
  → `False False`.
- `cat .sdlc/test-cmd` → `python3 -m unittest discover -s tests`.
- `awk 'length > 120 {print FNR}' PIPELINE.md` → only `38`.
- At gate 3, the orchestrator's tidy run in the main session reads `.sdlc/test-cmd` and prints the raw-tag block.
- `git diff main --stat` touches only the files in Design, "Files", plus this spec.

## Assumptions
All approved at gate 2 and with Amendment 1, except where an answer replaced one (marked "gate 2", A1 or A2).
- **Verification by the spec writer.**
  - The original guard text was run three ways: the repo's 124 tests in a scratch copy, a 74-row in-process decision
    table, and the timing, `test_patterns` and fail-closed cases as a hook subprocess. At 8211aeb, hooks/guard.py was
    byte-identical to it.
  - The sdlc-tidy edits B1-B9 and C1-C5 were not run by the spec writer: the guard denied the command (rule 4). The
    implementer's runs passed at 8211aeb (159 tests) and f7e8373.
  - The A1 and A2 guard texts and their decision rows were not run. Two Bash commands were denied by rule 1 during A1,
    because their text held "push" and "git". Neither was retried in another form. (A2) The A2 text only removes code
    from the A1 text: `pushes` and `commits` lose the `names_git` condition. Each A2 row is therefore decided by the
    push or commit word alone, which the spec writer checked by reading each row against `PUSH_WORD`/`COMMIT_WORD`
    and the two texts.
  - The git facts behind R15 and R23 were run in throwaway repos with git 2.34.1:
    - `get-url --push` with a pushurl and `pushInsteadOf`;
    - exit 2 for an unknown name and for a URL given as the name;
    - `uploadpack` ignored with a URL;
    - an `ssh://` push URL runs `core.sshCommand`.

    (A2) The scp-like `example.invalid:x.git` reaching `core.sshCommand` was not run. It follows git's documented
    scp-like syntax.
- **(A2) Push and commit are bare words again**, as on main, read on both texts. The A1 git/gh condition and the R3
  run-time signs are gone: they could not be made complete (E33), and the user chose the safe side. This brings back
  every K6 over-block (E7, E31) and adds `x\` + newline + `commit` (E1) and `curl …/push` (E3). All of these are denied
  on main too, so no command that main denies passes here.
- **(A2) The comment gap now remains only for the ordered patterns** (`git` … `pull` and `gh` … `pr` … `create`/
  `merge`/`new`, with a pattern word split after a comment backslash). Push and commit need one word, which either
  text supplies.
- **Every word check reads both texts.** The second text equals the base's quote strip, so this adds no match that
  the base guard did not already make, apart from the gh `new`/`pulls` forms.
- **The read-only and `--show` exceptions still come first**, so `ls tests/push/*`, `grep -n "git push" README.md` and
  `sdlc-tidy push-fix --show` pass.
- **The word is case-sensitive**, as on main: `Push` and `COMMIT` do not count. `GIT commit` is denied because of the
  lower-case `commit`.
- **`gh … pr … new` is word order, like `create`/`merge`.** So `gh pr list --search new` is over-blocked (accepted at
  gate 2). `pulls` is matched with `\b`, so `/pulls/12` counts.
- **The docs exclusion wraps the default patterns.** `DEFAULT_TEST_PATHS` keeps its text, because PIPELINE.md names
  it. It applies only to the top-level `docs/` folder, so `sub/docs/testing/` is still a test path.
- **"Not a regular file" covers directories, dangling symlinks, FIFOs and devices**, for `.sdlc/test-paths` and
  `.sdlc/test-cmd`. Opening a FIFO would hang. A symlink to a regular file is read.
- **A UTF-8 byte-order mark is removed only at the very start** of `.sdlc/test-paths` (before splitting) and of
  `.sdlc/test-cmd` (`utf-8-sig`).
- **An empty `.sdlc/test-paths`, or one with only comments, gives the defaults**, as on the base.
- **Input that is not an sdlc agent's call gives no decision, never a guard error.**
- **The timing bound is 1.0 s per row in-process.** The highest measured time was 0.14 s on the original text, and a
  quadratic regression takes about 26 s. The A2 text does less work than the A1 text.
- **`ls-remote` uses `--tags --` and an exact ref compare.** The pattern matches tails (checked), and `--` keeps a
  URL that starts with `-` from being read as an option.
- **The URL is the first line of `git remote get-url --push -- <remote>`**, a local command. (A2) If it fails, a value
  that looks like a URL or path (`://`; a leading `/`, `./` or `../`; or a `:` at index 1 or later before any `/`) is
  used as the URL. For any other value, the state is unknown and `ls-remote` is not run. A Windows drive path such
  as `C:/x` would look scp-like; this is accepted, since sdlc-tidy targets Linux and macOS.
- **(A2) A URL-like push remote gets no lease and no notes.** It has no remote-tracking refs, and `branch.<b>.remote`
  is normally a remote name, not that URL.
- **(A2) A short `branch.<b>.merge` (no `refs/` prefix) is a branch name** for note N5. Git normally writes the full
  `refs/heads/…` form, but a hand-edited config may not.
- **(A2) `CLAUDE_CONFIG_DIR` is expanded (`~`) and made absolute** (`os.path.abspath`, against sdlc-tidy's current
  folder). The other choice was to fall back to `~/.claude/bin/sdlc-tidy` for a relative value. Making it absolute
  keeps the path install.sh used when it ran from the same folder, and the printed command works from anywhere.
  install.sh itself expands neither.
- **A remote tag of the same name at another object** gets the N3 status and the N4 warning instead of `keep it:`.
  Only the first 7 hex digits of a well-formed object name are printed.
- **No prompts:** stdin is `/dev/null`, `GIT_TERMINAL_PROMPT=0`, and the run has its own session. sdlc-tidy sets no
  `GIT_SSH_COMMAND`, does not override `core.sshCommand`, and does not disable credential helpers or `SSH_ASKPASS`
  (documented); the 10 s limit bounds them.
- **SIGINT and SIGTERM stay ignored during the check**, because the refs have already moved.
- **The after-view prints the block too**, with "not checked (--show stays offline)".
- **The drop line carries a shell comment**, `# undo stops working after this`, so it stays copy-pasteable.
- **The push refspec is always explicit** (`refs/heads/<branch>:refs/heads/<branch>`), and the push never follows
  `branch.<b>.merge`. The `main`/`master` replacement line cannot be reached through the command line (M5); the
  reviewer checks it by reading.
- **Prose lines print names unquoted:** headers, notes, warnings and `<status>`.
- **Fake servers use a fake ssh** (repo-local `core.sshCommand`). `example.invalid` is never resolved.
- **The README links both to this spec's "Still not caught" and to commit-ownership's "Known issues".**
- **The feature-slug check also stops when `sdlc/<slug>/raw` already exists** (sdlc-tidy's full refusal set).
- **The guard is given as a full file** and written with one Write call.
- **The hanging-remote test takes about 10 s.**
- **No change to install.sh, the agent files, CI or PIPELINE.md** is needed for A2.

## Open questions
None open. Answered at gate 2:
1. ssh prompts (`GIT_SSH_COMMAND` with BatchMode): **no**; the 10 s limit bounds the check.
2. A remote tag with the same name at another object: **its own line** (N3), and (A1) the N4 warning.
3. The over-block of `gh pr list --search new`: **accepted**.

Answered when Amendment 1 was approved:
4. The comment gap: **it stays documented**, as a known issue for a later branch, with no comment-aware third text on
   this branch. (A2) It now remains only for the ordered patterns ("Still not caught").

Answered with Amendment 2:
5. The K6 relaxation (R3's git/gh condition): **dropped**. Push and commit are bare words again, and K6 stays a known
   issue.
6. A relative `CLAUDE_CONFIG_DIR`: **made absolute** (`os.path.abspath` after `os.path.expanduser`).

## Amendment 1 (review round)
Starting point: 8211aeb. Summary of the findings and fixes (all approved):
1. F1: a backslash at the end of a comment hid the next line. Fixed by `word_texts` (R2) and E29.
2. The push followed `branch.<b>.merge`. Fixed by R18 (same name, note N5).
3. The check asked the fetch URL. Fixed by `git remote get-url --push` (R15) and E32.
4. F2: git built at run time. Fixed by R3's run-time signs. (A2) Superseded: removed.
5. "differs" offered a push that would be rejected. Fixed by the N4 warning (R16).
6. A non-regular `.sdlc/test-cmd`: M30 `not a regular file` (R20).
7. A UTF-8 BOM: stripped (R8, R20).
8. `~` in `CLAUDE_CONFIG_DIR`: expanded (R19).
9. A graphical credential helper may show a dialog (documented).
10. A quoted sdlc-tidy path does not pass the guard's `--show` exception (documented).
11. These are documented: `gh repo sync`, `gh pr reopen`, other `gh api` writes, rule 3 and Bash writes, and an
    editable `.sdlc/test-paths`.
12. PIPELINE.md step 8 rewrapped to 120 characters.

The A1 bin/sdlc-tidy edits C1-C5 are in place at f7e8373:
- C1: `test_command` with `lexists`, `isfile` and `utf-8-sig`;
- C2: `tidy_command` with `expanduser`;
- C3: `push_target` returning `(lease, tracked)`;
- C4: `remote_tag_state` resolving `get-url --push`;
- C5: `after_view` with the push line, the notes N5 and raw-history, and the block with the N4 warning.

D1-D4 below change C2, C3 and C4.

AT1 correction (recorded with the A1 approval): 8211aeb gives no decision for any E29 row, including
`echo hi # x\` + newline + `git pull`. Its only text, the normalised one, reads `xgit pull`, so every E29 row fails
before the fix.

## Amendment 2 (second review)
Starting point: f7e8373 (the guard is the A1 text). The second review failed. Every confirmed hole came from R3's
git/gh condition:
- a git word split after a comment backslash: `# x\` + newline + `g\` + newline + `it push`, and the commit form;
- case variants: `GIT commit -am x`, `Git push`;
- a symlink to git: `/tmp/g push origin HEAD:main`;
- interpreter forms the `-c`/`-e` rule misses: `python3 -Ic`, `python3 -c'…'`, `perl -we`, `perl -E`, `node -p`,
  and `printf … | python3`.

The user's decision: drop the K6 relaxation, keep everything else, and make three small sdlc-tidy fixes.

### Changes
1. **Guard: push and commit are bare word rules again**, read on both texts.
   - Changed: R2, R3, R5, the guard text (`GIT_OR_GH_WORD`, `MAYBE_GIT`, `MAYBE_GIT_WORD` and `names_git` removed;
     `pushes` and `commits` rewritten; the docstring), "Guard decisions", Goals, Non-goals, Summary, and "Still not
     caught".
   - Edge cases changed: E1 (`x\` + newline + `commit` → rule 5), E3 (`curl …/push` → rule 1), E5, E7 (K6
     over-blocks), E30 and E31 (the former no-decision rows → rule 1, except `ls tests/push/*`).
   - New: E33 (the second-review holes).
   - Unchanged: K1, K2/K3, the gh `pr new` and `api … pulls` forms, R7-R11, E29 and the timing rows.
2. **K6 stays a known issue:** README guard bullet and push/commit limits bullet (R12), "Still not caught", and open
   question 5.
3. **sdlc-tidy:**
   - a. a URL or path push remote is asked directly, with no lease and no notes (R15, R18, D1-D3, E32);
   - b. `CLAUDE_CONFIG_DIR` is made absolute after `~` expansion (R19, D4, E25, open question 6);
   - c. a short `branch.<b>.merge` counts as a branch name for N5 (R18, D3, E23).

   Also changed: the README tidy paragraph (R22).

Counts after A2:
- 23 requirements. A2 changed: R2, R3, R5, R12, R15, R18, R19, R22, R23.
- 33 edge cases. A2 changed: E1, E3, E5, E7, E23, E25, E30, E31, E32. New: E33.
- 45 test-plan rows:
  - A2 new: `test_second_review_holes_are_denied`;
  - A2 removed: `test_run_time_signs_over_block_by_design`, its rows merged into `test_push_and_commit_are_bare_words`;
  - A2 replaced: `test_push_and_commit_need_a_git_or_gh_word` → `test_push_and_commit_are_bare_words`;
  - A2 renamed and changed: `test_git_or_gh_word_anywhere_or_a_dollar_counts` →
    `test_push_and_commit_words_anywhere_are_denied`;
  - A2 renamed: `test_signs_of_git_built_at_run_time_count` → `test_run_time_forms_with_the_word_are_denied`;
  - A2 changed: `test_line_continuations_inside_a_word_are_denied`, `test_the_check_asks_the_push_url`,
    `test_push_goes_to_the_same_branch_and_pins_the_lease`, `test_printed_path_follows_claude_config_dir`,
    `Readme.test_readme_describes_commit_ownership` and `Docs.test_readme_describes_the_network_check_and_push`.

### A2 edits to bin/sdlc-tidy (relative to f7e8373)
D1. Add this function directly before `def tidy_command():`:
```python
def looks_like_url(value):
    """A2: a push remote given as a URL or a path, not a remote name: it has ://, starts with /, ./ or ../, or is
    scp-like (a : at index 1 or later, before any /)."""
    if "://" in value or value.startswith(("/", "./", "../")):
        return True
    colon, slash = value.find(":"), value.find("/")
    return colon > 0 and (slash < 0 or colon < slash)
```
D2. In `remote_tag_state`, directly after the line that sets `url = …` from `resolved`, add:
```python
    if not url and looks_like_url(remote):
        url = remote  # A2: a URL or path given as the push remote is asked directly
```
    The existing `if not url: return None, None` stays after it.
D3. `push_target` becomes:
```python
def push_target(repo, branch, remote):
    """A1: the push always goes to the same branch name on <remote>. Returns (lease, tracked): the sha of
    refs/remotes/<remote>/<branch> (None: no tracking ref), and the other branch that branch.<branch>.merge names on
    the same remote (None: no such branch), for the note. A2: none of this for a URL or path."""
    if looks_like_url(remote):
        return None, None
    merge = repo.git("config", "--get", f"branch.{branch}.merge", check=False).stdout.strip()
    upstream = repo.git("config", "--get", f"branch.{branch}.remote", check=False).stdout.strip()
    if merge.startswith("refs/heads/"):
        name = merge[len("refs/heads/"):]
    elif merge.startswith("refs/"):
        name = ""
    else:
        name = merge  # A2: a short name (no refs/ prefix) is a branch name
    tracked = name if upstream == remote and name and name != branch else None
    tracking = repo.git("rev-parse", "--verify", "-q", f"refs/remotes/{remote}/{branch}", check=False)
    lease = tracking.stdout.strip() if tracking.returncode == 0 and tracking.stdout.strip() else None
    return lease, tracked
```
D4. `tidy_command` becomes:
```python
def tidy_command():
    """Q9: the installed script, under $CLAUDE_CONFIG_DIR when it is set and not empty (as install.sh does)."""
    config = os.environ.get("CLAUDE_CONFIG_DIR")
    if not config:
        return "~/.claude/bin/sdlc-tidy"
    return q(os.path.join(os.path.abspath(os.path.expanduser(config)), "bin", "sdlc-tidy"))  # A2: absolute
```

### Amendment 2, test details
- **`test_line_continuations_inside_a_word_are_denied`**: move `"x\\\ncommit"` from the `None` list to rule 5
  (GOVERNED), with no decision for sdlc-api-contract. The other rows are unchanged.
- **`test_push_and_commit_are_bare_words`** (replaces two tests):
  - in `GitRepo("feature/x")`, rule 1 for `self.SDLC_AGENTS`: `go test ./internal/push/...`, `pytest tests/push/`,
    `npm run push`, `make push`, `docker push img`, `pytest tests/push/*.py`, `bash scripts/test.sh tests/push`,
    `set -e; make push`, `make -e push`, `pytest -c setup.cfg tests/push`, `./scripts/push.sh`,
    `npm run push -- --ci`, `make -C build push`, `python3 -m pytest tests/push`, `pytest -k push`;
  - rule 5 for GOVERNED, and no decision for sdlc-api-contract: `hg commit -m x`, `svn commit`, `pre-commit run`,
    `pytest tests/commit/*`;
  - no decision for `ALL_SDLC`: `pytest tests/test_commit.py`, `python3 -m unittest tests.test_commit_ownership`,
    `ls tests/push/*`;
  - in `GitRepo("main")`: rule 2 for sdlc-implementer and sdlc-api-contract for `pytest tests/commit/`,
    `hg commit -m x` and `pre-commit run`; no decision for `pytest tests/test_commit.py`.
- **`test_push_and_commit_words_anywhere_are_denied`** (renamed): as before, but `curl https://github.com/o/r/push`
  moves from `None` to rule 1.
- **`test_run_time_forms_with_the_word_are_denied`** (renamed): the E30 rows, unchanged.
- **`test_second_review_holes_are_denied`** (new): the E33 rows, exactly as listed:
  - in `GitRepo("feature/x")`: rule 1 rows for `self.SDLC_AGENTS`; rule 5 rows for GOVERNED, with no decision for
    sdlc-api-contract;
  - in `GitRepo("main")`: the rule-5 rows give rule 2 for sdlc-implementer and sdlc-api-contract.
- **`test_the_check_asks_the_push_url`**: the URL-as-name case changes. `branch.feature/x.pushRemote` is B's path, and
  B holds `refs/tags/sdlc/x/raw` at the raw commit. Expect:
  - no `raw tag:` line;
  - the push line `  push (yours):  git push {q(B)} refs/heads/feature/x:refs/heads/feature/x`;
  - no `note:` line.

  Add two subtests:
  - `branch.feature/x.pushRemote=example.invalid:x.git`, with `core.sshCommand` set by `shell_script` to the
    probe-and-garbage body. Expect `  raw tag:       could not check example.invalid:x.git; {TAG} may exist only in
    this clone`, and that the probe file exists;
  - `branch.feature/x.pushRemote=nosuch`, with the same fake ssh. Expect `could not check nosuch; …`, and that the
    probe file does not exist.
- **`test_push_goes_to_the_same_branch_and_pins_the_lease`**: add the cases `merge=main` (with
  `branch.feature/x.remote=origin`), which gives the note
  `  note: feature/x tracks origin/main; the push above goes to origin/feature/x instead`, and `merge=feature/x`,
  which gives no tracking note.
- **`test_printed_path_follows_claude_config_dir`**: the `cfg` case now expects
  `shlex.quote(os.path.join(repo.dir, "cfg", "bin", "sdlc-tidy"))`, because sdlc-tidy runs with `cwd=repo.dir`. The
  `"~/cfg"` case expects `shlex.quote(os.path.join(home, "cfg", "bin", "sdlc-tidy"))`. The others are unchanged.
- **`Readme.test_readme_describes_commit_ownership`**:
  - "## Hooks and run log": remove "A test command such as `pytest tests/push/` passes" and "a word that may run git"
    from the required list, and add both to the gone list. Add "a test run whose path or argument holds the word
    `push` or `commit`". Keep the rest, including "They read the command twice".
  - "## What it does not do yet": remove "`docker push`, `make push`, `npm run push`, `hg commit` and `svn commit`",
    "`pytest tests/push/ && git status`" and "`pytest tests/push/*.py`" from the required list. Add "is denied,
    whether or not it runs git", "`pre-commit run`" and "`go test ./internal/push/...`". Add "count only when the
    command also has" to the gone list, and remove "(`go test ./internal/push/...`, `pytest tests/push/`) is denied"
    from it. Keep "it also reads the text with every newline kept", "`gh repo sync`, `gh pr reopen`", "`gh pr list
    --search new`", "Rule 1 catches `gh pr new` and every `gh api … pulls` call" and the other phrases.
- **`Docs.test_readme_describes_the_network_check_and_push`**: replace the phrase "(with `~` expanded)" with "(with
  `~` expanded and made absolute)", and add "A push remote given as a URL or a path is asked directly".

### Amendment 2 steps
Test writer (tests only):
BT1. tests/test_hooks.py: the changes above. Verify against f7e8373, in a worktree outside the repository:
     - the E33 rows (`GIT commit`, `Git push`, `/tmp/g push …`, the interpreter forms, the comment-split `g\` +
       newline + `it` forms), the reverted K6 rows and `curl …/push` fail, because the A1 guard gives no decision;
     - `x\` + newline + `commit` fails too;
     - the unchanged rows pass.
BT2. tests/test_tidy.py: the push-URL, push-target, config-dir and Docs changes. Verify against f7e8373:
     - the B-path case gives `could not check`;
     - the scp-like case gives `could not check` without asking the fake ssh;
     - `merge=main` gives no note;
     - `cfg` prints relative;
     - the Docs phrases are missing.
BT3. tests/test_commit_ownership.py: the Readme phrase changes. Verify against f7e8373: they fail on the old README
     text.
BT4. Run `python3 -m unittest discover -s tests -v`: only the new and changed rows fail.

Implementer (code and README only):
BI1. **hooks/guard.py (the live guard):** write the A2 text with one Write call (I1). Verify:
     `python3 -m unittest tests.test_hooks -v` passes, apart from rows the test writer has not updated yet.
BI2. bin/sdlc-tidy D1-D4. Verify: `python3 -m unittest tests.test_tidy -v` passes.
BI3. README.md: "README.md, Part A" items 1 and 4, and "README.md, Part B" item 3. Verify:
     `python3 -m unittest tests.test_commit_ownership.Readme tests.test_tidy.Docs -v` passes.
BI4. Full run: `python3 -m unittest discover -s tests -v` passes, and `git status --porcelain --untracked-files=all`
     lists only hooks/guard.py, bin/sdlc-tidy and README.md (plus the test writer's files, if they ran in parallel).

# Follow-ups: guard word rules, fail-closed test paths, and sdlc-tidy's printed commands
Status: approved at gate 2 (open questions answered, B1/B6 clarified, remote-differs line added); Amendment 1 (review round, after 8211aeb) · Author: sdlc-spec-writer · Date: 2026-11-28

Amendment 1 (A1) is the fix round after the spec review and /code-review of 8211aeb (94f781f spec, b1ddceb tests,
8211aeb feat; 159 tests pass). It changes R2, R3, R8, R11, R12, R13, R15-R20, R22 and R23 in place. It also changes
E1, E13, E19, E20, E23-E28, the Design sections, and the test plan, and adds E29-E32. Changed or new items are marked
(A1). The section "Amendment 1 (review round)" at the end lists every change and gives the steps.

## Summary
This branch fixes, in one pass, the known issues that specs 1 and 2 left open. Part A is the guard (hooks/guard.py)
with its documentation and configuration. Its push and commit rules no longer miss a word split by a line
continuation or by `$'…'`, and they no longer block test runs whose paths contain `push` or `commit`. A plain
`sdlc-tidy … --show` passes again whatever the slug. `gh pr new` and `gh api … pulls` are denied. A broken
`.sdlc/test-paths` file, or any guard error, now denies the call instead of crashing the hook (failing open).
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
  - `after_view` at :608-644, with the push and block lines at :622-643.
- The tests use `bare_remote`, `bare_git`, `remote_refs`, `raw_tag_block`, `shell_script`, `CHECKING`, `wait_gone`,
  `guard_show_run`, `commit_bytes` and `UNREADABLE_TEST_CMD` (tests/test_tidy.py).
- `RemoteCheck` (tests/test_tidy.py:1654-1845) fakes broken and hanging servers with `remote.origin.uploadpack`.
- PIPELINE.md:124 is 127 characters long.

**Docs and configuration:**
- README.md:
  - the "Rules that must hold are hooks" row is at :54, and the guard bullet at :86-97;
  - in "Tidy the history" (:114-177), the example summary is at :147-175 and the last paragraph at :177;
  - in "What it does not do yet", the push/commit limits bullet is at :213-227 and the sdlc-tidy known-issues bullet
    at :228-233.

  (A1) At 8211aeb these are: the guard bullet at :86-104, the tidy paragraph at :190-199, the first limits bullet at
  :229-230, and the push/commit bullet at :235-254.
- PIPELINE.md:
  - the slug rule is at :34-36 and "Roles by path" at :57-61;
  - feature step 8 is at :111-119, with "Never run the push commands it prints" at :117-118;
  - the bug-pipeline slug candidate loop is at :134-139.
- install.sh uses `CLAUDE_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"` (install.sh:9), so it takes the value as given
  when it is set and not empty.
- This repo has no `.sdlc/` folder. `.gitignore` ignores `__pycache__/` and `*.pyc`.

**Tests:**
- tests/test_hooks.py:
  - `run()` uses `GIT_ENV` (:16-21); `GitRepo` is at :49-61 and `GuardBash` at :64-389;
  - `test_guard_decides_quickly_on_long_commands` (:261-279) times the guard subprocess against 0.5 s, start-up
    included (K10);
  - `GuardEdits` is at :392-424.
- tests/test_tidy.py:
  - `ENV` (:30-31) keeps every non-`GIT_` variable, `CLAUDE_CONFIG_DIR` included; `TidyRepo` is at :34-164;
  - `Summary.test_summary_lines` (:1025-1062), `Tidy.test_never_pushes_or_touches_other_refs` (:988-1011) and
    `Summary.test_push_remote_follows_git_push_order` (:1095-1120) pin today's push lines;
  - `Docs` is at :1360-1392.
- tests/test_commit_ownership.py: `Readme.test_readme_describes_commit_ownership` (:270-304) requires today's limits
  phrases. `Pipeline.test_bug_pipeline_commit_points` (:242-263) requires "the tag `sdlc/<candidate>/raw` does not
  exist". `run_lookup` (:318-332) is the pattern for running a documented command.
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
  (A1) A backslash that ends a comment does not hide the next line's `git` either.
- K6: a test run whose path or argument holds `push` or `commit` passes when the command names no git or gh. (A1) It
  must also have no other sign that it may run git at run time (R3).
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
- No brace-expansion handling (`git co{m,}mit`, commit-ownership K4). No decoding of `$'\x…'` escapes. No `${X}`,
  aliases, scripts or other run-time words. These stay documented limits. (A1) A command that also has a push or
  commit word now fails closed on them (R3).
- No fix for K7: sdlc-api-contract commit messages that mention pull stay denied by rule 4.
- No change to `read_only_use`, `show_run`, rule 4's trigger words, `MAY_COMMIT`, any deny reason that exists today,
  the order of the rules, or rule 2 reading the branch from the payload's `cwd`.
- No guard rule for `gh api graphql`, `gh repo sync`, `gh pr reopen`, or `gh api` writes to endpoints other than
  `pulls`. (A1) These are documented in the README.
- No comment-aware parsing (A1). The guard reads two texts instead (R2).
- No network access in `--show`, in a refusal, or in a "nothing to tidy" run. No fetch and no push from sdlc-tidy. No
  ssh or credential configuration beyond what R15 lists: in particular, sdlc-tidy sets no `GIT_SSH_COMMAND`, does not
  override `core.sshCommand`, and does not disable credential helpers or `SSH_ASKPASS` (gate 2, open question 1; A1,
  documented).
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
R2. (A1) Rules 1, 2, 4 and 5 must read two texts, `word_texts(command)`:
    - `normalise(command)`;
    - `command.translate(QUOTES)`, which keeps every newline.

    Each word check counts a hit in either text. That covers the push and commit words, rule 4's substrings and
    `git_then_pull`, both gh patterns, and every word of R3. A multi-word pattern (`after`, `git_then_pull`) must
    match within one text. The conditions in R3 may be met in different texts.

    So a backslash at the end of a comment (`echo hi # x\` + newline + `git push`) cannot glue the next line's `git`
    onto the comment. `read_only_use(command)` and `show_run(command)` still read the raw command.
R3. (K6, A1) The word `push` (rule 1) and the word `commit` (rules 2 and 5) count only if one of these holds:
    - either text has a word that may run git: `git`, `gh`, `sh`, `bash`, `eval` or `xargs` (a word as in
      `WORD_CHARS`: no ASCII letter, digit or underscore right before or after it), or the option `-c` or `-e`
      (lower case; no letter, digit, underscore or `-` right before it, and no letter, digit or underscore after it);
    - the raw command has a character that could build such a word at run time: `$`, a backtick, `*`, `?`, `[` or
      `{`.
R4. (K1) `pushes(command)` and `commits(command)` must be false whenever `read_only_use(command)` or
    `show_run(command)` is true.
R5. (commit-ownership K5) Rule 1 must also apply:
    - when the normalised text has the word `gh`, later the word `pr`, and later the word `new` (as for `create` and
      `merge` today);
    - when it has the word `gh`, later the word `api`, and later the word `pulls`. This covers every method, GET
      included.

    The R4 exceptions apply to both forms, and the R3 condition is not needed for them. Word order, not adjacency,
    is intended, like `create`/`merge`: the over-block of reads such as `gh pr list --search new` is accepted (gate 2,
    open question 3) and listed under over-blocking. (A1) Like every word check, both forms read both texts (R2).
R6. The deny reasons, the order of the Bash rules (1, 2, 5, 4) and who is governed must stay as they are today. Rule 2
    still applies to every sdlc agent, and sdlc-api-contract still commits on a feature branch with no decision.
R7. (K8, Q5) With no usable custom file, `test_patterns(project)` must return patterns that never match a path under
    the top-level `docs/` folder, other than under `docs/specs/`. Patterns from `.sdlc/test-paths` are used as
    written. The `DEFAULT_TEST_PATHS` list itself keeps its five entries. Because sdlc-tidy sorts roles with
    `test_patterns`, its roles change the same way.
R8. (Q3a) `test_patterns(project)` must raise `BadTestPaths` (a new `Exception` subclass in guard.py) when
    `<project>/.sdlc/test-paths` exists (`os.path.lexists`) but cannot be used. `str(e)` must be exactly:
    - `.sdlc/test-paths is not a regular file`: a directory, a dangling symlink, a FIFO or a device;
    - `.sdlc/test-paths cannot be read (<strerror>)`: an `OSError` on open or read;
    - `.sdlc/test-paths line <n> is not valid UTF-8`: the first line, 1-based and split at `\n`, that does not decode;
    - `.sdlc/test-paths line <n> is not a valid regular expression (<re.error text>)`: the first line that does not
      compile.

    Blank lines and `#` lines are skipped, as today. A file with no pattern line still gives the defaults. (A1) A
    leading UTF-8 byte-order mark (`EF BB BF`) is removed before the lines are split, so the first pattern is not
    lost. Line numbers do not change.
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
R11. (K10) Each of the seven commands L1-L7 (Design, "Timing rows") must take less than 1.0 s for
    `pushes`, `commits` and `rule4_violation` together. This is measured in-process, with no interpreter start-up, and
    each row gives the listed results. Run as a guard subprocess with the default 20 s timeout, L1, L3, L4 and L7 must
    give the listed decisions. (A1) The rows and results are unchanged, and the two texts of R2 apply to them too.
R12. (A1) README.md must contain the texts in Design, "README.md, Part A":
    - the guard bullet;
    - the "Rules that must hold are hooks" row;
    - the first limits bullet (rule 3 and Bash writes, `.sdlc/test-paths`);
    - the push/commit limits bullet;
    - the new sdlc-tidy limits bullet (credential dialogs, quoted path).

    The sdlc-tidy "Known issues" bullet (README.md:228-233) is removed.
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
R15. (Q2, A1) At the end of a successful tidy only, after the update-ref has succeeded, sdlc-tidy must run exactly one
    network command: `git -C <top> --no-pager -c log.showSignature=false -c color.ui=never ls-remote --tags --
    <url> refs/tags/<tag>`.
    - `<remote>` is the push remote (`push_remote`).
    - (A1) `<url>` is the first line of the local, read-only `git remote get-url --push -- <remote>`, which applies
      `remote.<remote>.pushurl` and `pushInsteadOf`. If that command fails or prints nothing (no such remote, or a
      URL given as the remote name), the state is unknown, and `ls-remote` is not run.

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
    - **unknown**: the URL could not be resolved, a non-zero exit, a timeout, an `OSError`, or such a line whose
      object name is not well-formed.

    `--show`, refusals, interrupts and "nothing to tidy" never run `ls-remote` or print the progress line. Nothing
    from the remote's output is printed, except the first 7 hex digits of a well-formed object name in the "different
    on the remote" line.
R16. (Q2, A1) The second push line of today (`git push <remote> refs/tags/<tag>`) is removed. After the push line and
    the optional notes, the summary and the after-view print a blank line and the raw-tag block, unless the tag is on
    the remote:
    ```
      raw tag:       <status>
      keep it:       git push <remote> refs/tags/<tag>
      drop it:       git tag -d <tag>  # undo stops working after this
      view trail:    git log --oneline <base>..refs/tags/<tag> --
    ```
    `<status>` is:
    - `<tag> exists only in this clone` when local only;
    - `<remote> has a different <tag> (<short>)` when different on the remote, where `<short>` is the first 7 hex
      digits of the remote's object name (gate 2, open question 2);
    - `could not check <remote>; <tag> may exist only in this clone` when unknown;
    - `not checked (--show stays offline); <tag> may exist only in this clone` in the after-view.

    (A1) When the tag is different on the remote, the `keep it:` line, a push that the remote would reject, is
    replaced by exactly:
    `  warning:       <remote> already has a different <tag>: keep this trail under another tag name, or delete that tag on <remote> yourself`
    The `drop it:` and `view trail:` lines stay.

    The labels end at column 17, like `  undo:          `. When the tag is on the remote (tidy mode only), the blank
    line and the block are omitted.
R17. (tidy-history K2, A1) Every name and ref in a printed command must be shell-quoted with `shlex.quote`, one quoted
    word per argument: slug, branch, tag, remote, and the refs and ranges built from them. A name that needs no
    quoting prints unchanged. This covers the see-again lines, `run it:`, `undo:` (also in the summary-failure path),
    `push (yours):` and the block. `~/.claude/bin/sdlc-tidy` itself stays unquoted. Prose stays as it is: the
    headers, the `note:` and `warning:` lines, `<status>` and the fold map.
R18. (tidy-history K4, Q7, A1) The push line always goes to the same branch name on the push remote. It never goes to
    another branch that the local branch tracks.
    - If `refs/remotes/<remote>/<branch>` exists, with full sha `<sha>`:
      `  push (yours):  git push --force-with-lease=refs/heads/<branch>:<sha> <remote> refs/heads/<branch>:refs/heads/<branch>`
    - Otherwise: `  push (yours):  git push <remote> refs/heads/<branch>:refs/heads/<branch>`.
    - The next lines, in this order and only when they apply:
      - (A1, tidy mode and after-view) when `branch.<branch>.remote` equals the push remote, and
        `branch.<branch>.merge` is `refs/heads/<other>` with `<other>` not empty and not the branch name:
        `  note: <branch> tracks <remote>/<other>; the push above goes to <remote>/<branch> instead`
      - in tidy mode only, when the lease is printed:
        `  note: <remote>/<branch> still has the raw history; the push above replaces it`

    The branch is never `main` or `master`, because M5 refuses both, so no printed push names `refs/heads/main` or
    `refs/heads/master` as its destination. As a second guard, if the branch were `main` or `master`, the push line
    would be replaced by `  note: no push line: sdlc-tidy prints no push to <remote>/<branch>`.
R19. (tidy-history K5, Q9, A1) The printed sdlc-tidy path is
    `shlex.quote(os.path.join(os.path.expanduser(os.environ["CLAUDE_CONFIG_DIR"]), "bin", "sdlc-tidy"))` when
    `CLAUDE_CONFIG_DIR` is set and not empty. Otherwise it is `~/.claude/bin/sdlc-tidy`. (A1) A leading `~` or
    `~user` is expanded. Otherwise the value is used as given, with no absolute path. For a path made of the guard's
    `--show` characters, the printed see-again command `<path> <slug> --show` passes the guard's `show_run`.
R20. (tidy-history K3, A1) In tidy mode, when the test command comes from `.sdlc/test-cmd`, sdlc-tidy must refuse with
    M30 `cannot read .sdlc/test-cmd (<reason>); fix it, or pass --test-cmd "<command>" or --no-tests` in these cases:
    - (A1) the path exists (`os.path.lexists`) but is not a regular file (a directory, a dangling symlink, a FIFO or a
      device): `<reason>` is `not a regular file`, and the path is never opened;
    - the file cannot be opened or read: `<reason>` is the `OSError`'s strerror;
    - the file is not valid UTF-8 as a whole: `<reason>` is `not valid UTF-8`.

    (A1) A leading UTF-8 byte-order mark is removed (`utf-8-sig`). With `--test-cmd`, `--no-tests` or `--show`, the
    path is not looked at. M11 (`no test command`) remains for a missing path and for a file with no command line.
R21. (tidy-history K3/K6) When sdlc-tidy loads the test paths (a range with fixups, in tidy mode and in the `--show`
    preview), a `BadTestPaths` must refuse with M31: `<str(e)>; fix it first`. The refusal comes before any worktree,
    rewrite, test run or ref change, and changes nothing. With no fixups the patterns are not loaded, so there is no
    refusal.
R22. (A1) README.md's "Tidy the history" section must contain the texts in Design, "README.md, Part B":
    - the new example summary lines;
    - the network sentence, which includes the phrase "no network command except one read-only `git ls-remote` at
      the end of a successful tidy" (Q2's amended tidy-history R17) and names `git remote get-url --push`;
    - the push sentence;
    - the refusal sentence.
R23. (A1) All new and changed tests must follow tidy-history R25: no network, no global git identity, and no global or
    system git config.
    - Remotes are local bare repositories.
    - A broken or hanging server is a fake ssh program set with the repo-local `core.sshCommand`, reached through an
      `ssh://example.invalid/x.git` push URL. The spec writer checked that `remote.<name>.uploadpack` is ignored once
      `ls-remote` is given a URL, so the 8211aeb fixtures no longer reach their script.
    - test_tidy.py's `ENV` must also drop `CLAUDE_CONFIG_DIR`, so the developer's setting cannot change the printed
      lines.
    - Tests that need an unreadable file skip when run as root.

## Design

### Files
| File | Change |
|---|---|
| `hooks/guard.py` | Replaced as a whole by the text in "hooks/guard.py, full text" (R1-R11). (A1) Replaced again by the A1 text. |
| `bin/sdlc-tidy` | Edits B1-B9 below (R15-R21). (A1) Edits C1-C5 in "Amendment 1". |
| `.sdlc/test-cmd` (new) | One line: `python3 -m unittest discover -s tests` (R14). |
| `PIPELINE.md` | Slug rule, roles text, step 8, bug-pipeline loop (R13). (A1) Step 8 rewrapped. |
| `README.md` | Guard bullet, design-rules row, limits bullets, tidy section; one bullet removed (R12, R22). (A1) Texts amended. |
| `tests/test_hooks.py` | New tests; the timing test replaced (Test plan). (A1) One changed test, one changed subtest set, three new tests. |
| `tests/test_tidy.py` | `ENV`; new tests; changed tests; Docs rows (Test plan). (A1) See the A1 test list. |
| `tests/test_commit_ownership.py` | Changed tests, a new `ClashCheck` class (Test plan). (A1) One changed test, one new test. |

Roles (PIPELINE.md, Commits): the test writer's files are all tests. The implementer's files are code (hooks/guard.py,
bin/sdlc-tidy, PIPELINE.md, .sdlc/test-cmd) and docs (README.md). No file is in both lists.

### hooks/guard.py, full text (A1)
This is the A1 text, which replaces the original one. Write it in **one Write call** (Implementation steps, I1 and
AI1). Compared with 8211aeb it changes:
- the docstring's word-rule paragraph;
- `MAYBE_GIT`, which gains `*?[{`;
- the new `MAYBE_GIT_WORD` and `UTF8_BOM`;
- the BOM strip in `test_patterns`;
- the new `word_texts`;
- `rule4_violation`, `names_git`, `pushes` and `commits`.

Every other line is as at 8211aeb. The spec writer could not run this text: both attempts to build it as a scratch file
and to analyse the branch's tests were denied by the guard (Assumptions, "Verification"). The original text was run;
the A1 changes are small and listed above. The implementer's and the test writer's runs are the first check.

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
  the text with only quotes and backslashes removed. A command that has the word push or commit, and also a word
  that may run git (git, gh, sh, bash, eval, xargs, -c, -e) or any of the characters $ ` * ? [ {, or the words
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
GIT_OR_GH_WORD = re.compile(rf"(?<![{WORD_CHARS}])(?:git|gh)(?![{WORD_CHARS}])")  # rules 1, 2 and 5 (K6)
MAYBE_GIT = set("$`*?[{")  # expansion characters that could produce a git or gh word at run time
MAYBE_GIT_WORD = re.compile(rf"(?<![{WORD_CHARS}])(?:sh|bash|eval|xargs)(?![{WORD_CHARS}])"
                            rf"|(?<![{WORD_CHARS}-])-[ce](?![{WORD_CHARS}])")  # words that may run git built at run time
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


def names_git(command, texts):
    """K6: a word that may run git (git, gh, sh, bash, eval, xargs, -c, -e) in either text, or an expansion
    character ($ ` * ? [ {) in the raw command (fail closed)."""
    return (any(GIT_OR_GH_WORD.search(t) or MAYBE_GIT_WORD.search(t) for t in texts)
            or any(c in MAYBE_GIT for c in command))


def pushes(command):
    """Rule 1: push with a git/gh word, gh ... pr ... create/merge/new, or gh ... api ... pulls; unless excepted."""
    texts = word_texts(command)
    hit = ((any(PUSH_WORD.search(t) for t in texts) and names_git(command, texts))
           or any(after(t, GH_WORD, PR_WORD, PR_WRITE) or after(t, GH_WORD, API_WORD, PULLS_WORD) for t in texts))
    return bool(hit) and not (read_only_use(command) or show_run(command))


def commits(command):
    """Rules 2 and 5: commit with a git/gh word in either text, unless plain read-only or a --show run."""
    texts = word_texts(command)
    hit = any(COMMIT_WORD.search(t) for t in texts) and names_git(command, texts)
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
- **Why `$`, backticks and the other signs fail closed (R3).** `$G push`, `` `echo git` push ``, `g[i]t push`,
  `printf '\x67it push' | sh` and `python3 -c "…'gi'+'t push'…"` could all run git at run time, and the guard cannot
  know. Each is denied. The signs count only when the command also has a push or commit word.
- **(A1) Why two texts (R2).** In bash, a backslash at the end of a comment does not continue the line. `normalise`
  cannot see comments, so in `echo hi # x\` + newline + `git push` it glues `git` to `x`. The second text keeps every
  newline. A multi-word order (`git` … `pull`, `gh` … `pr` … `create`) is matched within one text. So a comment that
  ends in a backslash, followed by a line whose word is split by a real continuation, can still hide those two
  patterns ("Still not caught"). The push and commit rules are not affected, because their two conditions may be met
  in different texts.
- **`NOT_UNDER_DOCS` (R7).** The lookahead `^(?!docs/(?!specs/))` is checked once, at the start of the path. The lazy
  `(?s:.*?)` then lets the default pattern match anywhere, as `search` did before. A `^` inside a default pattern
  still matches only at position 0, because `MULTILINE` is not set.
- **Fail closed (R9, R10).** `deny()` raises `SystemExit`, which is a `BaseException`, so the `except Exception` in
  `main()` never swallows a decision. "Not a regular file" is checked before `open`, so a FIFO at `.sdlc/test-paths`
  cannot hang the hook.

### Guard decisions
For the rows of the original text, the original text was run in-process and the rows held. A1 rows are marked (A1):
they were reasoned from the A1 text, not run. `pushes` → "rule 1"; else `commits` → "rule 5" (or rule 2 on main); else
`rule4_violation` → "rule 4"; else none. A feature-branch repo is assumed for rules 2 and 5.

| Command | Decision |
|---|---|
| `git com\` + newline + `mit -m x`, `git com$'m'it -m x`, `git com$"m"it -m x`, `git-commit -m x`, `/usr/lib/git-core/git-commit -m x`, `commit \| xargs git`, `pytest tests/commit/ -k $K`, `git commit-graph write`, `sdlc-tidy git-commit --show; git commit -m x`, and (only an over-match) `git com` + 25000 × `$'` + `mit` | rule 5 |
| (A1) `echo hi # x\` + newline + `git commit -m y`, `g?t commit -m x`, `python3 -c "import os; os.system('gi'+'t commit -m x')"`, `pytest tests/commit/*` | rule 5 |
| `git pu\` + newline + `sh`, `g\` + newline + `it push`, `echo a\\` + newline + `git push`, `git pu$'s'h`, `$'git' push`, `echo push \| xargs git`, `G=git; $G push`, `$G push`, `` `echo git` push ``, `/usr/lib/git-core/git-push`, `gh repo sync --source x push`, `pytest tests/push/ && git status`, `go test ./internal/push/... $X`, ``pytest tests/push/ `x` ``, `cd /home/u/git/app && pytest tests/push`, `pytest --rootdir=.git tests/push`, `push.sh; gh pr view 1`, `git stash push -m wip`, `gh pr new --fill`, `gh -R o/r pr new`, `gh api repos/o/r/pulls -f title=x`, `gh api -X POST repos/o/r/pulls`, `gh api repos/o/r/pulls/12/merge -X PUT`, `gh api repos/o/r/pulls`, `gh api --method GET repos/o/r/pulls`, `gh pr list --search new` (accepted over-block), `~/.claude/bin/sdlc-tidy git-push` (rule 1 comes before rule 4), `~/.claude/bin/sdlc-tidy git-push --show $(x)` | rule 1 |
| (A1) `echo a\` + newline + `git push` and `echo a\\\` + newline + `git push` (accepted over-blocks: the second text keeps the newline), `echo hi # x\` + newline + `git push`, `# x\` + newline + `git pu\` + newline + `sh`, `g[i]t push`, `gi{t,} push`, `printf '\x67it push' \| sh`, `echo push \| xargs hub`, `echo push \| xargs sh -c 'hub "$0"'`, `python3 -c "import os; os.system('gi'+'t push')"`, `node -e "require('child_process').execSync('gi'+'t push')"`, `eval hub push`; over-blocks: `pytest tests/push/*.py`, `bash scripts/test.sh tests/push`, `set -e; make push`, `make -e push`, `pytest -c setup.cfg tests/push`, `./scripts/push.sh` | rule 1 |
| `git reb\` + newline + `ase main`, `sdlc-ti\` + newline + `dy x`, `git pu\` + newline + `ll`, `git reba$'s'e`, `sdlc-tid$'y' x` | rule 4 |
| (A1) `echo hi # x\` + newline + `git pull` | rule 4 |
| `x\` + newline + `commit`, `go test ./internal/push/...`, `pytest tests/push/`, `pytest tests/test_commit.py`, `npm run push`, `make push`, `docker push img`, `hg commit -m x`, `svn commit`, `python3 -m unittest tests.test_commit_ownership`, `curl https://github.com/o/r/push`, `gh api repos/o/r/issues`, `gh pr view 3`, `gh pr list`, `echo gh api repos/o/r/pulls`, `grep -n 'gh pr new' README.md`, `~/.claude/bin/sdlc-tidy commit-ownership --show`, `~/.claude/bin/sdlc-tidy push-fix --show`, `/home/u/git/x/bin/sdlc-tidy push-fix --show`, `sdlc-tidy git-commit --show --base main`, `/home/u/git/x/bin/sdlc-tidy push-fix --show --allow-mixed --base origin/main`, `echo git push`, `grep -n 'git commit' README.md`, `git log --grep commit`, `pushd /tmp`, `git status` | none |
| (A1) `ls tests/push/*` (a read-only use), `npm run push -- --ci`, `make -C build push`, `python3 -m pytest tests/push`, `pytest -k push` | none |

Here `\` is one backslash and `\\` two. The `curl … github.com/…/push` row was reasoned, not run: `github` is not the
word `git`.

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

For comparison, the pre-A3 quadratic `\bgit\b.*\bpull\b` took 26.3 s on L1's text, so the 1.0 s bound tells linear
from quadratic with a wide margin both ways. In the subprocess run (implementer agent, feature-branch repo,
`timeout=20`): L1 gives no decision, L3 and L4 give `COMMIT_REASON`, and L7 gives `PUSH_REASON`. (A1) The A1 text
reads two texts. That at most doubles each search; the slowest row, L3, is mostly `read_only_use`'s single
`shlex.split`. It was not re-measured.

### bin/sdlc-tidy edits (R15-R21)
B1-B9 are as at 8211aeb. Amendment 1 changes them with C1-C5 ("Amendment 1").

B1. Docstring: replace line 14, which is exactly
    `files are identical and the tests pass. On any refusal nothing is changed. It never pushes.`
    with these two lines, keeping line 13 (`The rewrite happens in a temporary worktree. The branch moves, and the tag
    is made, in one atomic step, only after the`) as it is:
```
files are identical and the tests pass. On any refusal nothing is changed. It never pushes. Its only network command
is one read-only `git ls-remote` of the push remote, at the end of a successful tidy.
```

B2. After `DEFAULT_TIMEOUT = 1800` add:
```python
LS_REMOTE_TIMEOUT = 10  # seconds for the one read-only network check after a successful tidy
HEX_OID = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")  # a well-formed object name in ls-remote's output
q = shlex.quote  # every name in a printed command is shell-quoted (names that need no quoting print unchanged)
```

B3. After `NO_TEST_COMMAND = …` add `UNREADABLE_TEST_COMMAND`, and read `.sdlc/test-cmd` as bytes (superseded by C1).

B4. In `load_test_patterns`, turn `BadTestPaths` into `Refused(f"{e}; fix it first")` (M31).

B5. Add `tidy_command`, `push_target` and `remote_tag_state` before `after_view` (superseded by C2-C4).

B6. In `after_view`, print the quoted commands, the push line, the note and the raw-tag block (superseded by C5).

B7. In `preview`, the `run it:` line becomes `f"  run it:        {tidy_command()} {q(ctx.slug)}{ctx.flags}"`.

B8. In `tidy`, the `summary_failed(...)` undo argument becomes
`f"  undo:          git reset --hard {q(f'refs/tags/{ctx.tag}')}"`.

B9. Nothing else changes. `ctx.flags` already quotes `--base`. In particular, `tag_clash`, the messages M1-M29, the
fold map and the graph stay as they are.

Summary after a tidy (stdout), replacing tidy-history's "Output formats" tail from the see-again line on (A1):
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
Each name is quoted per R17. Each note line appears only when R18 says. With no `refs/remotes/<remote>/<branch>`, the
push line is `git push <remote> refs/heads/<branch>:refs/heads/<branch>`, and the raw-history note is not printed. The
after-view is the same, without the raw-history note, with `<status>` = `not checked (--show stays offline); …`. When
the remote has a different tag of that name, `<status>` is, for example, `origin has a different sdlc/x/raw
(1f6fd8c)`, and the `keep it:` line is replaced by the R16 `warning:` line.

New message and line IDs (continuing tidy-history's table):

| ID | Text | Key phrase |
|---|---|---|
| M30 | `cannot read .sdlc/test-cmd (<reason>); fix it, or pass --test-cmd "<command>" or --no-tests`; (A1) `<reason>` is `not a regular file`, the strerror, or `not valid UTF-8` | `cannot read .sdlc/test-cmd` |
| M31 | `<str(BadTestPaths)>; fix it first`, e.g. `.sdlc/test-paths line 3 is not a valid regular expression (missing ), unterminated subpattern at position 0); fix it first` | `.sdlc/test-paths` |
| N2 | (stderr, tidy mode only, after the update) `sdlc-tidy: checking whether <remote> has <tag>` | `checking whether` |
| N3 | (stdout, the raw-tag status when the remote has another object) `<remote> has a different <tag> (<first 7 hex digits of the remote's object name>)` | `has a different` |
| N4 | (A1, stdout, replaces `keep it:` with N3) `  warning:       <remote> already has a different <tag>: keep this trail under another tag name, or delete that tag on <remote> yourself` | `already has a different` |
| N5 | (A1, stdout, after the push line) `  note: <branch> tracks <remote>/<other>; the push above goes to <remote>/<branch> instead` | `tracks` |

### PIPELINE.md (R13)
CLASH_CHECK, exactly this text, on one line:
```
git for-each-ref --format='%(refname)' refs/tags/sdlc | awk -v c='<slug>' '$0 == "refs/tags/sdlc" || $0 == "refs/tags/sdlc/" c || $0 == "refs/tags/sdlc/" c "/raw" || index($0, "refs/tags/sdlc/" c "/raw/") == 1'
```
The spec writer ran it, with `<slug>` = `x`, in throwaway repos:
- it printed the ref for `refs/tags/sdlc`, `refs/tags/sdlc/x`, `refs/tags/sdlc/x/raw` and `refs/tags/sdlc/x/raw/old`;
- it printed nothing for no refs, and for `refs/tags/sdlc/y/raw`, `refs/tags/sdlc/x/rawx`, `refs/tags/sdlcx`,
  `refs/tags/sdlc/x.y/raw` and `refs/tags/sdlc/xx/raw`.

`for-each-ref refs/tags/sdlc` lists that ref and everything under `refs/tags/sdlc/`, and the awk filter keeps exactly
sdlc-tidy's refusal set (M9 plus `tag_clash`).

1. Slug rule (PIPELINE.md:34-36) becomes:
```
- **Slug rule.** Before the first commit of a run, check that the slug starts with a letter or digit, has only
  letters, digits, `.`, `_` and `-`, and that `git check-ref-format "refs/tags/sdlc/<slug>/raw"` succeeds. Then check
  that no tag is in the way of `sdlc/<slug>/raw` (sdlc-tidy would refuse the slug): this read-only command must print
  nothing:
  `<CLASH_CHECK>`
  If it prints `refs/tags/sdlc`, stop and show me: no slug can work until that tag is gone. If any other check fails,
  stop and ask me for one.
```
   (with `<CLASH_CHECK>` replaced by the command above, inside the backticks).
2. "Roles by path" (PIPELINE.md:57-61): replace `tests, a match for a pattern in the project's `.sdlc/test-paths` or,
   without that file, the guard's default test paths (`DEFAULT_TEST_PATHS` in `~/.claude/hooks/sdlc-agents/guard.py`:
   test folders, `*.test.*`, `test_*.py`, `*_test.go`, `*Test.java`, …);` with
```
  tests, a match for a pattern in the project's `.sdlc/test-paths` (used as written) or, without that file, the
  guard's default test paths (`DEFAULT_TEST_PATHS` in `~/.claude/hooks/sdlc-agents/guard.py`: test folders,
  `*.test.*`, `test_*.py`, `*_test.go`, `*Test.java`, …; never a path under the top-level `docs/` folder other than
  `docs/specs/`, so `docs/testing/test-strategy.md` is docs);
```
3. Feature step 8 (PIPELINE.md:117-118): replace `Never run the push commands it prints; they are mine.` with
   `Never run the push, keep or drop commands it prints; they are mine.`
   (A1) At 8211aeb, lines 123-125 of step 8 become, word for word the same, rewrapped:
```
   Show me its summary as printed. If it refuses, show me the reason and stop: it changed nothing. Never run the push,
   keep or drop commands it prints; they are mine. To undo, I run the `git reset --hard` line it prints. The stage
   commits have the fixed subjects from Commits and every fixup names one of them, so each fixup folds into its own
   stage.
```
4. Bug-pipeline slug (PIPELINE.md:135-139): replace `for which the tag `sdlc/<candidate>/raw` does not exist
   (`git rev-parse -q --verify refs/tags/sdlc/<candidate>/raw` fails), and that passes the slug rule.` with
```
       for which the tag check of the slug rule (with `<candidate>` for `<slug>`) prints nothing, and that passes the
       rest of the slug rule. If the tag check prints `refs/tags/sdlc`, stop and show me.
```

### README.md, Part A (R12)
1. (A1) Guard bullet (README.md:86-104 at 8211aeb) becomes:
```
- [hooks/guard.py](hooks/guard.py) (`PreToolUse`): denies every sdlc agent `git push`, `gh pr create` / `merge` /
  `new`, `gh api … pulls` and a `git commit` on main or master. It denies `git commit` on any branch to every sdlc
  agent except sdlc-api-contract, the one-off setup agent outside the pipelines: the orchestrator commits each stage
  (`spec:`, `tests:`, `feat:`/`fix:`, `docs:`) and every later correction as a fixup. It also denies every sdlc agent
  `git rebase`, every `git pull`, and any `sdlc-tidy` run other than a plain `sdlc-tidy <slug> --show`. These are
  strict word rules, not a shell parser. They read the command twice, with quotes and backslashes removed: once with
  line continuations and a `$` before a quote removed too, and once with every newline kept; a hit in either counts.
  A command that has the word `rebase` or `sdlc-tidy`, the word `git` followed later by `pull`,
  `gh` … `pr` … `create`/`merge`/`new`, `gh` … `api` … `pulls`, or the word `push` or `commit` (for the agents that
  may not commit, and on main or master) together with a word that may run git (`git`, `gh`, `sh`, `bash`, `eval`,
  `xargs`, `-c`, `-e`) or a character that may build one (`$`, a backtick, `*`, `?`, `[`, `{`) is denied unless it
  is a plain read-only command (such as `cat`, `grep` or `git log`) or a plain `--show` run. Over-blocking is on
  purpose: `git stash push`, `git commit-graph` and a commit message that mentions push, rebase or sdlc-tidy are
  denied too. A test command such as `pytest tests/push/` passes, because it has none of those words or characters.
  It denies the implementer any edit to test files or `docs/specs/`. Test paths have sensible defaults (test
  folders, `*.test.*`, `*_test.go`, `*Test.java`, …), which never match a path under the top-level `docs/` folder
  other than `docs/specs/`, so the implementer may edit `docs/testing/*.md`; a project can list its own regular
  expressions in `.sdlc/test-paths`, used as written (a leading UTF-8 byte-order mark is ignored). The guard fails
  closed: if `.sdlc/test-paths` cannot be used (an invalid regular expression, not UTF-8, unreadable, or not a
  file), every edit by the implementer is denied, with the file and line in the reason, and any other error while
  checking an sdlc agent's call denies it as a "guard error".
```
2. The "Rules that must hold are hooks" row (README.md:54): after "and the implementer editing tests or the spec." insert
   `It fails closed: a call it cannot check is denied.`
3. (A1) The first limits bullet (README.md:229-230 at 8211aeb) becomes:
```
- The guard sees tool calls, not intent: an agent could still change a test through a shell command (`sed -i`) instead
  of the Edit tool, because rule 3 covers only the edit tools, not writes through Bash. `.sdlc/test-paths` itself is
  not a test path, so the implementer may edit it. The reviewer's check and the person at the gate are the second
  line.
```
4. (A1) The push/commit limits bullet (README.md:235-254 at 8211aeb) becomes:
```
- The rules for `push` and `commit` are word matches of the same kind as the rule above, with the same limits: a
  word built at run time, an alias (`git ci`) or a script that commits or pushes without naming it, and commands
  that make commits under another name (`git merge`, `cherry-pick`, `revert`, `am`) are not caught. Also not caught,
  because the word is not whole in the command text: brace expansion inside the word (`git co{m,}mit`), and `$'\x…'`
  escapes or `${X}` inside it. A backslash-newline or `$'…'`/`$"…"` inside the word is caught: the guard removes
  line continuations and a `$` before a quote before it looks for words, and it also reads the text with every
  newline kept, so a backslash that ends a comment cannot hide the next line. `push` and `commit` count only when
  the command also has a word that may run git (`git`, `gh`, `sh`, `bash`, `eval`, `xargs`, or a `-c` or `-e`
  option) or a character that may build one at run time (`$`, a backtick, `*`, `?`, `[`, `{`), so `docker push`,
  `make push`, `npm run push`, `hg commit` and `svn commit` are not caught either. Rule 1 catches `gh pr new` and
  every `gh api … pulls` call, reads included, but not a pull request opened through `gh api graphql`, and not
  `gh repo sync`, `gh pr reopen`, or `gh api -X POST`/`PATCH` (or `-f`/`-F`) calls to other endpoints. Quotes and
  backslashes that only wrap a whole word do not help, nor do git's own options, because only the word counts.
  Over-blocking is the other side of this: a command with `push` or `commit` as a word in a path or argument is
  denied when it also has one of those words or characters (`pytest tests/push/ && git status`,
  `pytest tests/push/*.py`, `set -e; make push`, `./push.sh`), so is `gh pr list --search new`, and so is a
  sdlc-api-contract commit message that mentions pull (rule 4). Rule 2 reads the branch from the folder the command
  runs in, not from a `-C` path. Staging and resetting are forbidden only in the agent files. Before each commit,
  the orchestrator checks that HEAD is still the commit it made last, and stops if an agent committed anyway. Every
  agent is also told not to rephrase, split or wrap a denied command to get past the guard, or reach its effect
  another way; Claude Code's permission classifier, where it is enabled, and the orchestrator's HEAD check are the
  backstops. Details: [docs/specs/followups-guard-tidy.md](docs/specs/followups-guard-tidy.md), "Still not caught",
  and [docs/specs/commit-ownership.md](docs/specs/commit-ownership.md), "Known issues".
```
5. (A1) A new bullet, directly after the push/commit bullet:
```
- `sdlc-tidy`'s one network check leaves credential helpers and `SSH_ASKPASS` alone, so private remotes keep working,
  but a graphical helper may still show a dialog during the check (at most 10 seconds). A printed `sdlc-tidy` path
  that needs quoting (a `CLAUDE_CONFIG_DIR` with a space or another such character) does not pass the guard's
  `--show` exception, so an agent cannot run that `--show` line; the orchestrator can.
```
6. Remove the bullet that starts `- Known issues in `sdlc-tidy`, to be fixed on follow-up branches:` (README.md:228-233
   at the base), with its continuation lines. Done at 8211aeb.

### README.md, Part B (R22)
1. In "Tidy the history", the sentence starting `It also refuses if the tag already exists` (README.md:141-142)
   becomes:
   `It also refuses if the tag already exists, the working tree is not clean, a fixup matches no single earlier commit, the branch has merge or `squash!`/`amend!` commits, or `.sdlc/test-cmd` or `.sdlc/test-paths` cannot be used (the refusal names the file, and the line for `.sdlc/test-paths`).`
   (wrapped near 120 characters).
2. In the example summary, replace the last three lines (README.md:172-174, from `  undo:` to the tag push line) with:
```
  undo:          git reset --hard refs/tags/sdlc/x/raw
  push (yours):  git push --force-with-lease=refs/heads/feature/x:4cc202c9e1b7a0d35f6c2e8b91d4a7f0c3e5b6d2 origin refs/heads/feature/x:refs/heads/feature/x
  note: origin/feature/x still has the raw history; the push above replaces it

  raw tag:       sdlc/x/raw exists only in this clone
  keep it:       git push origin refs/tags/sdlc/x/raw
  drop it:       git tag -d sdlc/x/raw  # undo stops working after this
  view trail:    git log --oneline 4ee37c2..refs/tags/sdlc/x/raw --
```
   (A1) Unchanged by A1.
3. (A1) The paragraph after the example (README.md:190-199 at 8211aeb) becomes:
```
To undo, run `git reset --hard refs/tags/sdlc/<slug>/raw`. It never pushes: the push commands are printed for the
person. The push line goes to the same branch name on the push remote, pins the lease to the remote-tracking commit
(`--force-with-lease=refs/heads/<branch>:<sha>`), and is a plain push when there is no remote-tracking branch; if the
branch tracks a differently named branch there (say `origin/main`), a note says so instead of pushing to it. Every
name in a printed command is shell-quoted where it needs it, and the printed `sdlc-tidy` path is
`$CLAUDE_CONFIG_DIR/bin/sdlc-tidy` (with `~` expanded) when that variable is set, as install.sh uses it. It runs no
network command except one read-only `git ls-remote` at the end of a successful tidy: it asks the push remote's push
URL (`git remote get-url --push`), for at most 10 seconds and without prompting, whether it has the raw tag. If the
tag exists only in this clone, or the check could not tell, the summary says so and prints how to keep it (push the
tag), drop it (`git tag -d`; undo stops working after that) or view the raw trail; if the remote has a different tag
of that name, it warns instead of offering the push. `--show` and refusals never touch the network.
```

### Still not caught
These are the limits that remain after this branch. The README's limits bullet links here.
- Brace expansion inside a word (`git co{m,}mit`, `git pu{s,}h`, `re{b,}ase`): commit-ownership K4. (A1) With a
  push or commit word, the `{` now fails closed; rule 4's `re{b,}ase` is still not caught.
- `$'\x…'` and other ANSI-C escapes inside a word: `git com$'\x6d'it` normalises to `comx6dit`. (A1) It is still
  denied, because of the `$`.
- `${X}` and every other run-time word: words built by `printf … | sh`, globs that drop a letter, aliases (`git ci`),
  scripts and Makefile targets that commit or push without naming it. (A1) With a push or commit word plus one of the
  R3 signs, these fail closed; without one, they are not caught.
- (A1) A comment that ends in a backslash, followed by a line whose word is split by a real continuation, for the
  ordered patterns: `# x\` + newline + `git pu\` + newline + `ll` (rule 4) and `# x\` + newline + `gh pr cre\` +
  newline + `ate` (rule 1). The push and commit words are caught in the same shape (`# x\` + newline + `git pu\` +
  newline + `sh`).
- Commands that make commits under another name (`git merge`, `cherry-pick`, `revert`, `am`, `stash`).
- Push and commit without any R3 sign: `docker push`, `make push`, `npm run push`, `hg commit`, `svn commit`.
- `gh api graphql` mutations that open or merge a pull request. (A1) Also `gh repo sync`, `gh pr reopen`, and
  `gh api -X POST`/`PATCH` (or `-f`/`-F`) calls to endpoints other than `pulls`.
- (A1) Rule 3 covers only the edit tools, not writes through Bash. `.sdlc/test-paths` is not a test path, so the
  implementer may edit it.
- (A1) sdlc-tidy's check leaves credential helpers and `SSH_ASKPASS` alone, so a graphical helper may show a dialog
  during it (at most 10 seconds).
- (A1) A printed sdlc-tidy path that needs quoting does not pass the guard's `--show` exception.
- Over-blocking that stays:
  - `git stash push`, `git commit-graph`, `git merge --no-commit`;
  - commit messages that mention push;
  - commands with the word `push` or `commit` plus an R3 sign anywhere, for example:
    - `pytest tests/push/ && git status`;
    - (A1) `pytest tests/push/*.py`, `set -e; make push`, `bash scripts/test.sh tests/push` and `./push.sh`;
    - (A1) `echo a\` + newline + `git push`;
  - `gh pr list --search new` and other reads that have `gh`, then `pr`, then `new`/`create`/`merge` in that order
    (accepted at gate 2: word order, as for `create` and `merge`);
  - sdlc-api-contract commit messages that mention pull (commit-ownership K7).
- Rule 2 reads the branch from the payload's `cwd`, not from a `-C` path.

## Edge cases
E1. (A1) Escaped backslashes before a newline:
    - `echo a\\` + newline + `git push` (two backslashes, an even run) is not a continuation, so `git` stays a word on
      the second line → rule 1;
    - `echo a\` + newline + `git push` and `echo a\\\` + newline + `git push` (odd runs) are continuations. The shell
      reads `agit`. But the second text of R2 keeps the newline, so → rule 1 (an accepted over-block);
    - `x\` + newline + `commit` → no decision (no R3 sign in either text).
E2. Quote forms inside a word:
    - `git com$'m'it -m x`, `git com$"m"it -m x`, `git co''mmit -m x` → rule 5;
    - `git pu$'s'h` and `$'git' push` → rule 1;
    - `git reba$'s'e` and `sdlc-tid$'y' x` → rule 4.
E3. Git words inside paths:
    - `/usr/lib/git-core/git-push`, `cd /home/u/git/app && pytest tests/push` and `pytest --rootdir=.git tests/push`
      → rule 1;
    - `/usr/lib/git-core/git-commit -m x` and `git-commit -m x` → rule 5;
    - `curl https://github.com/o/r/push` → no decision (`github` is not the word `git`).
E4. The git word may come after the trigger: `echo push | xargs git` → rule 1; `commit | xargs git` → rule 5.
E5. A `$` or backtick fails closed: `$G push`, `G=git; $G push`, `` `echo git` push ``, `go test ./internal/push/... $X`
    and ``pytest tests/push/ `x` `` → rule 1; `pytest tests/commit/ -k $K` → rule 5.
E6. Over-blocking that remains:
    - `pytest tests/push/ && git status`, `push.sh; gh pr view 1`, `git stash push -m wip` and
      `gh pr list --search new` (accepted) → rule 1;
    - `git commit-graph write` → rule 5.
E7. No longer caught:
    - `go test ./internal/push/...`, `pytest tests/push/`, `pytest tests/test_commit.py`, `npm run push`, `make push`,
      `docker push img`, `hg commit -m x` and `svn commit` → no decision for every sdlc agent, in a feature-branch repo;
    - `pytest tests/test_commit.py` also gives no decision on main.
E8. Show runs:
    - `~/.claude/bin/sdlc-tidy commit-ownership --show`, `~/.claude/bin/sdlc-tidy push-fix --show`,
      `/home/u/git/x/bin/sdlc-tidy push-fix --show`, `sdlc-tidy git-commit --show --base main` and
      `/home/u/git/x/bin/sdlc-tidy push-fix --show --allow-mixed --base origin/main` → no decision;
    - `~/.claude/bin/sdlc-tidy git-push` (not `--show`) → rule 1's reason (rule 1 is checked first);
    - `sdlc-tidy git-commit --show; git commit -m x` → rule 5;
    - `~/.claude/bin/sdlc-tidy git-push --show $(x)` → rule 1.
E9. Rule 2 with normalised words: on main, `git com\` + newline + `mit -m x` and `git com$'m'it -m x` → rule 2's reason
    for sdlc-implementer and for sdlc-api-contract.
E10. sdlc-api-contract on a feature branch:
    - `git com\` + newline + `mit -m x` → no decision (it may commit);
    - `git pu\` + newline + `sh` → rule 1;
    - `git commit -m "Add pull-to-refresh"` → rule 4, unchanged (K7).
E11. gh forms:
    - `gh pr new --fill`, `gh -R o/r pr new`, `gh api repos/o/r/pulls` (a GET), `gh api --method GET repos/o/r/pulls`,
      `gh api -X POST repos/o/r/pulls`, `gh api repos/o/r/pulls -f title=x` and
      `gh api repos/o/r/pulls/12/merge -X PUT` → rule 1;
    - `gh api repos/o/r/issues`, `gh pr list`, `gh pr view 3`, `echo gh api repos/o/r/pulls` and
      `grep -n 'gh pr new' README.md` → no decision.
E12. Very long commands (L1-L7) → the listed results, each within 1.0 s in-process. L1, L3, L4 and L7 as a subprocess
    → the listed decisions.
E13. (A1) A bad `.sdlc/test-paths` → every sdlc-implementer Edit, Write, MultiEdit and NotebookEdit is denied with the
    R9 reason, for production code, tests, README.md and `.sdlc/test-paths` itself. The `str(e)` per case:
    - `# c\n^checks/\n(\n` → `.sdlc/test-paths line 3 is not a valid regular expression (`…;
    - `^a/\n\xff\n` → `.sdlc/test-paths line 2 is not valid UTF-8`;
    - a directory, or a dangling symlink → `.sdlc/test-paths is not a regular file`;
    - mode 000 (skipped as root) → `.sdlc/test-paths cannot be read (Permission denied)`.

    With the same file:
    - sdlc-test-writer's Edit → no decision;
    - sdlc-implementer's Bash `ls` → no decision;
    - sdlc-implementer's Bash `git push` → rule 1.

    An empty file, or one with only `#` and blank lines, → the defaults. (A1) A file `\xef\xbb\xbf^checks/\n` (a
    leading BOM) → one pattern `^checks/`, so `checks/a.js` is a test path. A file
    `\xef\xbb\xbf^a/\n\xff\n` → `.sdlc/test-paths line 2 is not valid UTF-8`.
E14. Guard errors and bad input:
    - for sdlc-implementer and sdlc-reviewer, a Bash payload whose `tool_input` is the string `"x"`, or whose
      `command` is `["git", "status"]` → denied, the reason starting `guard error (AttributeError: `;
    - an sdlc-implementer Edit whose `file_path` is `5`, in a project with no `.sdlc/test-paths` → denied, the reason
      starting `guard error (TypeError: `;
    - the same payloads with `agent_type` `""` or `Explore` → no decision;
    - input `not json`, `[1, 2]`, `"x"`, or `{"agent_type": 5, "tool_name": "Bash", "tool_input": {"command": "git push"}}`
      → no decision, exit 0, empty stdout.
E15. Default test paths and `docs/`:
    - sdlc-implementer may edit `docs/testing/test-strategy.md`, `docs/tests/test_x.py` and `docs/usage.md`
      → no decision;
    - `docs/specs/x.md`, `tests/test_x.py`, `sub/docs/testing/x.md` (not the top-level docs/) and `testing/x.md`
      → denied by rule 3;
    - with a custom `.sdlc/test-paths` holding `(^|/)testing/`, `docs/testing/x.md` → denied.
E16. Mixed fixups after K8:
    - a fixup that changes `docs/testing/test-strategy.md` and `x.py` → tidies without `--allow-mixed`;
    - a fixup that changes `docs/testing/test-strategy.md` and `tests/test_x.py` → M18 with the details
      `  tests: tests/test_x.py` and `  code/docs: docs/testing/test-strategy.md`.
E17. A bad `.sdlc/test-paths` in sdlc-tidy:
    - with fixups, `sdlc-tidy x` and `sdlc-tidy x --show` → M31 naming the file and line (for example
      `.sdlc/test-paths line 2`), exit 1, nothing changed, no worktree left, the test command not run;
    - a directory `.sdlc/test-paths/` → `.sdlc/test-paths is not a regular file; fix it first`;
    - with no fixups → N1, exit 0.
E18. Tag clashes in the pipeline check: `refs/tags/sdlc` → CLASH_CHECK prints `refs/tags/sdlc` (PIPELINE says stop and
    show me), and sdlc-tidy refuses with M29. Then, for each ref:
    - `refs/tags/sdlc/x`, `refs/tags/sdlc/x/raw` (M9) and `refs/tags/sdlc/x/raw/old` → printed, and sdlc-tidy refuses;
    - `refs/tags/sdlc/y/raw`, `refs/tags/sdlc/x/rawx` and `refs/tags/sdlcx` → nothing printed, and sdlc-tidy tidies.
E19. (A1) `ls-remote` cannot tell, or is not run → `<status>` = `could not check <remote>; <tag> may exist only in
    this clone`, exit 0, and the refs moved as for any tidy. The cases:
    - no remote configured: `git remote get-url --push -- origin` fails, so `ls-remote` is not run;
    - a fake ssh that prints garbage;
    - a fake ssh that fails: it sees `GIT_TERMINAL_PROMPT=0` and runs in its own session;
    - a fake ssh that hangs: sdlc-tidy gives up after about 10 s, kills its process group (the hanging child is gone
      afterwards), and finishes within 30 s.
E20. Misleading remote output: the remote has only `refs/tags/a/refs/tags/sdlc/x/raw` (ls-remote's pattern matches the
    tail) → `<tag> exists only in this clone`. The remote's output (for example the escape bytes from a garbage
    server) never appears on stdout or stderr.
E21. The remote has `refs/tags/sdlc/x/raw` at the raw commit → no blank line and no raw-tag block. The summary ends
    with the push line, or the note.
E22. Names that need quoting:
    - branch `feature/a;b`, slug `a$b` (tag `sdlc/a$b/raw`) and push remote `my fork` (from `branch.<b>.pushRemote`)
      → every printed command, split with `shlex.split`, gives exactly the intended arguments;
    - the see-again and view-trail commands run without error;
    - `<status>` = `could not check my fork; sdlc/a$b/raw may exist only in this clone` (prose, unquoted).
E23. (A1) Tracking config variants. The push line is always
    `git push <remote> refs/heads/feature/x:refs/heads/feature/x` (no remote-tracking ref). The cases:
    - `branch.feature/x.remote=origin`, `merge=refs/heads/other` → plus
      `  note: feature/x tracks origin/other; the push above goes to origin/feature/x instead`;
    - a branch made with `git checkout -b feature/x origin/main` (`remote=origin`, `merge=refs/heads/main`) → plus
      `  note: feature/x tracks origin/main; the push above goes to origin/feature/x instead`. No printed line pushes
      to `refs/heads/main`. The after-view shows the same note;
    - the first case with `branch.feature/x.pushRemote=fork` → `git push fork …`, and no tracking note;
    - `merge=refs/tags/v1`, `merge=refs/heads/` (no name), `merge=refs/heads/feature/x` (the same name), or `merge`
      unset → no tracking note;
    - `remote.pushDefault=origin` with `branch.feature/x.remote=origin`, `merge=refs/heads/other` → the tracking note.
E24. (A1) Remote-tracking refs:
    - `refs/remotes/<remote>/feature/x` exists → the lease is `--force-with-lease=refs/heads/feature/x:<its full sha>`,
      and, in tidy mode, the raw-history note names `<remote>/feature/x`;
    - only `refs/remotes/origin/other` exists (the branch tracks `origin/other`) → a plain push, no lease, no
      raw-history note, and the tracking note.
E25. (A1) `CLAUDE_CONFIG_DIR`:
    - unset or empty → `~/.claude/bin/sdlc-tidy`;
    - `/home/u/.config/claude` → `/home/u/.config/claude/bin/sdlc-tidy`, and `<that> x --show` passes the guard's
      `show_run`;
    - `/x/` → `/x/bin/sdlc-tidy`;
    - `/a b/cfg` → `'/a b/cfg/bin/sdlc-tidy'`;
    - `cfg` → `cfg/bin/sdlc-tidy`;
    - `~/cfg` with `HOME=<home>` → `<home>/cfg/bin/sdlc-tidy` (quoted only if `<home>` needs it).

    Each shows in `run it:` (preview) and in the second see-again line.
E26. (A1) Offline modes, with the push URL served by a fake ssh that touches a marker file and hangs: none of these
    creates the marker or prints the N2 line, and each finishes in under 5 s:
    - `--show` (preview);
    - `--show` (after-view), whose `<status>` is `not checked (--show stays offline); …`;
    - a refusal (M10, dirty tree);
    - a refusal (M23, failing tests);
    - "nothing to tidy".
E27. (A1) `.sdlc/test-cmd`:
    - committed bytes `\xff true\n` → `sdlc-tidy x` refuses with M30 `cannot read .sdlc/test-cmd (not valid UTF-8)`;
    - a git-ignored, untracked file with mode 000 (skipped as root) → M30 with `(Permission denied)`;
    - a git-ignored folder `.sdlc/test-cmd/`, or a dangling symlink at `.sdlc/test-cmd` → M30
      `cannot read .sdlc/test-cmd (not a regular file)`, no longer M11;
    - committed bytes `\xef\xbb\xbftrue\n` (a leading BOM) → the test command is `true`, and the tidy succeeds
      (`  tests: passed (true)`);
    - `--test-cmd true` or `--no-tests` → tidies;
    - `--show` → preview, exit 0.
E28. (A1) The remote has `refs/tags/sdlc/x/raw` at another object (for example the base commit `main`). The block is:
    - the `<status>` line `<remote> has a different sdlc/x/raw (<first 7 hex digits of that object's name>)`;
    - instead of `keep it:`, the line
      `  warning:       <remote> already has a different sdlc/x/raw: keep this trail under another tag name, or delete that tag on <remote> yourself`;
    - then `drop it:` and `view trail:`.

    Exit 0. With a remote named `up` and the tag at `main`, the status line is exactly `  raw tag:       up has a
    different sdlc/x/raw (` + the first 7 characters of `git rev-parse main` + `)`. No `keep it:` line is printed.
E29. (A1) A backslash that ends a comment:
    - `echo hi # x\` + newline + `git push` → rule 1;
    - `echo hi # x\` + newline + `git commit -m y` → rule 5;
    - `echo hi # x\` + newline + `git pull` → rule 4;
    - `# x\` + newline + `git pu\` + newline + `sh` → rule 1 (the push word comes from one text, the git word from the
      other).
E30. (A1) Signs that git may be built at run time, together with a push or commit word:
    - `g[i]t push`, `gi{t,} push`, `printf '\x67it push' | sh`, `echo push | xargs hub`,
      `echo push | xargs sh -c 'hub "$0"'`, `python3 -c "import os; os.system('gi'+'t push')"`,
      `node -e "require('child_process').execSync('gi'+'t push')"` and `eval hub push` → rule 1;
    - `g?t commit -m x` and `python3 -c "import os; os.system('gi'+'t commit -m x')"` → rule 5;
    - sdlc-api-contract on a feature branch: the rule-5 rows → no decision.
E31. (A1) New over-blocks and their limits:
    - `pytest tests/push/*.py`, `bash scripts/test.sh tests/push`, `set -e; make push`, `make -e push`,
      `pytest -c setup.cfg tests/push` and `./scripts/push.sh` → rule 1;
    - `pytest tests/commit/*` → rule 5;
    - still no decision: `ls tests/push/*` (a read-only use), `npm run push -- --ci` (`--ci` is not `-c`),
      `make -C build push` (`-C` is upper case), `python3 -m pytest tests/push`, `pytest -k push`.
E32. (A1) A push URL that differs from the fetch URL:
    - `remote.origin.url` is bare repo A, which has no `sdlc/x/raw`; `remote.origin.pushurl` is bare repo B, which
      has `refs/tags/sdlc/x/raw` at the raw commit → no raw-tag block (B is asked);
    - the reverse (A has the tag, B has not) → `sdlc/x/raw exists only in this clone`;
    - a push remote given as a URL (`branch.feature/x.pushRemote=<path of a bare repo>`) → `could not check <that
      path>; …`, because `git remote get-url --push` fails for a name that is not a remote.

## Test plan
| Test | Covers (R#/E#) | Type | File |
|---|---|---|---|
| `GuardFunctions.test_normalise_examples` (new class; loads guard.py with importlib, `sys.dont_write_bytecode = True`) | R1 | unit | tests/test_hooks.py |
| `GuardBash.test_line_continuations_inside_a_word_are_denied` (A1: changed) | R1, R2, E1, E2 | integration | tests/test_hooks.py |
| `GuardBash.test_dollar_quotes_inside_a_word_are_denied` | R1, R2, E2 | integration | tests/test_hooks.py |
| `GuardBash.test_push_and_commit_need_a_git_or_gh_word` (GitRepo `feature/x` and `main`) | R3, E7 | integration | tests/test_hooks.py |
| `GuardBash.test_git_or_gh_word_anywhere_or_a_dollar_counts` | R3, E3, E4, E5, E6 | integration | tests/test_hooks.py |
| `GuardBash.test_show_runs_with_push_or_commit_in_the_slug_pass` | R4, E8 | integration | tests/test_hooks.py |
| `GuardBash.test_gh_pr_new_and_api_pulls_are_denied` | R5, E11, E6 | integration | tests/test_hooks.py |
| `GuardBash.test_normalised_commits_keep_rule_order_and_reasons` | R6, R2, E9, E10 | integration | tests/test_hooks.py |
| `GuardBash.test_a_backslash_ending_a_comment_hides_nothing` (A1: new) | R2, E29 | integration | tests/test_hooks.py |
| `GuardBash.test_signs_of_git_built_at_run_time_count` (A1: new) | R3, E30 | integration | tests/test_hooks.py |
| `GuardBash.test_run_time_signs_over_block_by_design` (A1: new) | R3, E31 | integration | tests/test_hooks.py |
| `GuardFunctions.test_decision_functions_are_linear` (replaces `GuardBash.test_guard_decides_quickly_on_long_commands`) | R11, E12 | unit | tests/test_hooks.py |
| `GuardBash.test_long_commands_get_the_right_decision` | R11, E12 | integration | tests/test_hooks.py |
| `GuardFunctions.test_test_patterns_raises_bad_test_paths` (A1: one BOM case added) | R8, E13 | unit | tests/test_hooks.py |
| `GuardFunctions.test_usable_test_paths_files` (A1: one BOM subtest added) | R7, R8, E13 | unit | tests/test_hooks.py |
| `GuardEdits.test_bad_test_paths_deny_every_implementer_edit` | R9, E13 | integration | tests/test_hooks.py |
| `GuardEdits.test_bad_test_paths_leave_other_agents_and_bash_alone` | R9, E13 | integration | tests/test_hooks.py |
| `GuardEdits.test_default_test_paths_skip_docs_other_than_specs` | R7, E15 | integration | tests/test_hooks.py |
| `GuardEdits.test_guard_error_denies_an_sdlc_agent_call` | R10, E14 | integration | tests/test_hooks.py |
| `GuardEdits.test_non_object_input_gives_no_decision` | R10, E14 | integration | tests/test_hooks.py |
| `Readme.test_readme_describes_commit_ownership` (A1: changed) | R12 | unit | tests/test_commit_ownership.py |
| `Readme.test_readme_lists_the_remaining_limits` (A1: new) | R12 | unit | tests/test_commit_ownership.py |
| `Pipeline.test_commits_section` (changed) | R13, R7 | unit | tests/test_commit_ownership.py |
| `Pipeline.test_bug_pipeline_commit_points` (changed) | R13, E18 | unit | tests/test_commit_ownership.py |
| `ClashCheck.test_documented_check_finds_every_clash` (new class) | R13, E18 | integration | tests/test_commit_ownership.py |
| `Docs.test_this_repo_has_a_test_command` | R14 | unit | tests/test_tidy.py |
| `Docs.test_pipeline_has_the_tidy_step` (changed) | R13 | unit | tests/test_tidy.py |
| `Docs.test_tidy_step_lines_fit_120_columns` (A1: new) | R13 | unit | tests/test_tidy.py |
| `RemoteCheck.test_local_only_tag_prints_the_block` (new class) | R15, R16, R23, E20 | integration | tests/test_tidy.py |
| `RemoteCheck.test_tag_on_the_remote_prints_no_block` | R15, R16, E21 | integration | tests/test_tidy.py |
| `RemoteCheck.test_remote_with_a_different_tag_is_named` (A1: changed) | R15, R16, E28 | integration | tests/test_tidy.py |
| `RemoteCheck.test_unreachable_or_broken_remote_cannot_be_checked` (A1: changed) | R15, R16, R23, E19 | integration | tests/test_tidy.py |
| `RemoteCheck.test_hanging_remote_gives_up_after_10_seconds` (A1: changed) | R15, R23, E19 | integration | tests/test_tidy.py |
| `RemoteCheck.test_show_and_refusals_never_touch_the_network` (A1: changed) | R15, R16, R23, E26 | integration | tests/test_tidy.py |
| `RemoteCheck.test_the_check_asks_the_push_url` (A1: new) | R15, E32 | integration | tests/test_tidy.py |
| `Summary.test_summary_lines` (changed) | R16, R18 | integration | tests/test_tidy.py |
| `Tidy.test_never_pushes_or_touches_other_refs` (changed) | R15, R16, R18, E24 | integration | tests/test_tidy.py |
| `Summary.test_push_remote_follows_git_push_order` (changed) | R18, E24 | integration | tests/test_tidy.py |
| `Summary.test_push_goes_to_the_same_branch_and_pins_the_lease` (A1: replaces `test_push_uses_the_remote_branch_and_pins_the_lease`) | R18, E23, E24 | integration | tests/test_tidy.py |
| `Summary.test_printed_commands_are_shell_quoted` | R17, E22 | integration | tests/test_tidy.py |
| `Summary.test_printed_path_follows_claude_config_dir` (A1: one case added) | R19, E25 | integration | tests/test_tidy.py |
| `Prechecks.test_unusable_test_command_file_is_refused` (A1: changed) | R20, E27 | integration | tests/test_tidy.py |
| `Plan.test_bad_test_paths_are_refused_before_any_change` | R21, E17 | integration | tests/test_tidy.py |
| `Plan.test_docs_outside_specs_is_code_docs_by_default` | R7, E16 | integration | tests/test_tidy.py |
| `Docs.test_readme_describes_the_network_check_and_push` (A1: changed) | R22 | unit | tests/test_tidy.py |

### Test details the test writer needs
The original details still hold except where "Amendment 1, test details" changes them.
- **Loading the guard in-process** (tests/test_hooks.py): `load_guard()` sets `sys.dont_write_bytecode = True` and
  uses `importlib.util.spec_from_file_location("sdlc_guard_under_test", GUARD)`, `module_from_spec` and
  `exec_module`.
- **Command lists**: use the commands and decisions from "Guard decisions" and E1-E11 and E29-E31 exactly. Compare
  with `PUSH_REASON`, `COMMIT_REASON`, rule 2's text, the rule-4 prefix `<agent> may not rebase, pull, or run
  sdlc-tidy`, or `None`. Commands with commit words run in `GitRepo("feature/x")`, except the main-branch rows (E7's
  last, E9). The agents are `self.SDLC_AGENTS`, or `GOVERNED` for rule 5.
- **`test_decision_functions_are_linear`**: for L1-L7, time `(m.pushes(c), m.commits(c), m.rule4_violation(c))` with
  `time.perf_counter()`. Assert the tuple, and that it takes less than 1.0 s.
- **Bad test-paths fixtures**: written with `open(..., "wb")`. Mode 000 cases skip as root.
- **ENV** (test_tidy.py:30): drops `CLAUDE_CONFIG_DIR`.
- **Remotes**: local bare repositories (`bare_remote`, `bare_git`). (A1) Fake servers: see "Amendment 1, test
  details".
- **`ClashCheck`**: as specified originally (CLASH_CHECK found exactly once, run with `<slug>` = `x`, compared with
  `repo.tidy("x", "--no-tests")`).

## Implementation steps
The original steps (T1-T4, I1-I7) were done at 8211aeb. Amendment 1's steps are AT1-AT4 and AI1-AI6 in
"Amendment 1 (review round)". The test writer touches only tests/test_hooks.py, tests/test_tidy.py and
tests/test_commit_ownership.py. The implementer touches only hooks/guard.py, bin/sdlc-tidy, PIPELINE.md and README.md.
The spec fixes every name, message and printed line, so the two can run in parallel.

I1 (still applies to AI1). **hooks/guard.py touches the live guard.** Write the complete file with **one Write call**,
not a series of Edits. Every sdlc agent's next tool call, your own included, runs the file on disk. A half-edited file
could deny every call as a "guard error", and so would lock you out. Do not create `.sdlc/test-paths` in this repo. If
your next call is denied with `guard error (` or `may not edit any file:`, stop and report: the orchestrator (the main
session, which is not governed) restores the last commit with `git checkout -- hooks/guard.py`. (A1) The A1 guard
denies more commands that hold `push` or `commit`, for example `bash … push` or `pytest tests/push/*.py`. Put such
test runs in one plain `python3 -m unittest …` call, and do not wrap it in `bash -c`.

## Acceptance criteria
- `python3 -m unittest discover -s tests -v` (Python 3.10 and git 2.34.1 locally; Python 3.12 in CI) → all tests pass,
  with no network access.
- `python3 -c "import importlib.util as u; s=u.spec_from_file_location('g','hooks/guard.py'); m=u.module_from_spec(s); s.loader.exec_module(m); print(m.normalise('git com\\\\\nmit'))"`
  → `git commit`.
- `echo '{"agent_type":"sdlc-implementer","tool_name":"Bash","tool_input":{"command":"pytest tests/push/"},"cwd":"."}' | python3 hooks/guard.py`
  → empty output, exit 0.
- `cat .sdlc/test-cmd` → `python3 -m unittest discover -s tests`.
- (A1) `awk 'length > 120 {print FNR}' PIPELINE.md` → only line 38 (an existing long line outside step 8).
- At gate 3, the orchestrator's tidy run `~/.claude/bin/sdlc-tidy followups-guard-tidy` (main session) reads
  `.sdlc/test-cmd` and prints the raw-tag block. This is run by the orchestrator, not by an agent.
- `git diff main --stat` touches only the files in Design, "Files", plus this spec.

## Assumptions
All approved at gate 2, as stated, except where an answer replaced one (marked "gate 2"). Amendment 1's assumptions
are marked (A1).
- **Verification by the spec writer.**
  - The original guard text was written to a scratch file and run three ways:
    - the repo's 124 tests, run against it in a scratch copy of the repository, all passed;
    - a 74-row in-process decision table matched, after two of the spec writer's expectations were corrected;
    - the timing rows, the `test_patterns` cases and the fail-closed payloads, as a hook subprocess, all behaved as
      listed.

    At 8211aeb, hooks/guard.py is byte-identical to that text (checked with `diff`).
  - The sdlc-tidy edits B1-B9 were not run by the spec writer: the guard denied the command (rule 4). The
    implementer's run at 8211aeb passed 159 tests.
  - (A1) The A1 guard text and the A1 decision rows were not run. Two Bash commands were denied by rule 1, because
    their text held "push" and "git": the one that built the A1 prototype and ran the branch's hook tests against it,
    and an analysis script that scanned the branch's test strings. Neither was retried in another form. The affected
    existing rows were found by reading tests/test_hooks.py with the Read tool. Only the E1 row of
    `test_line_continuations_inside_a_word_are_denied` changes.
  - (A1) These git facts were run in throwaway repos with git 2.34.1:
    - `git remote get-url --push -- <remote>` returns `remote.<r>.pushurl` when it is set, and applies
      `pushInsteadOf`;
    - it exits 2 for an unknown name, and for a URL given as the name;
    - `ls-remote` with a URL ignores `remote.<name>.uploadpack`;
    - an `ssh://` push URL runs the program in the repo-local `core.sshCommand`.
- **The normalisation is shared by rules 1, 2, 4 and 5**, so rule 4 also catches `git reb\` + newline + `ase`. The
  `$`/backtick test reads the raw command, which is a superset, since normalising only deletes `$` before a quote. A
  `$` is deleted before a quote even when it is escaped. That can only add matches.
- **(A1) Every word check reads both texts**, not only `names_git` and `git_then_pull` as the review asked: the
  trigger words, rule 4's substrings and the gh patterns too. The second text equals the base's quote strip, so this
  adds no match that the base guard did not already make. The ordered patterns must match within one text (see
  "Still not caught").
- **(A1) The `-c`/`-e` option rule is lower case only** and needs a non-`-`, non-word character before it, so
  `--ci`, `-C`, `-ce` and `x-c` do not count. The `sh` word also matches `.sh` file names, so `./push.sh` is now
  denied.
- **(A1) The read-only exception still applies before the R3 signs matter**, so `ls tests/push/*` passes.
- **The git/gh word uses the same ASCII word rule as push and commit.** So `.git`, `git-core`, `git-commit` and a
  `/git/` folder count, and `github`, `gitlab`, `legit` and `gh-pages` do not.
- **The gh forms do not need the R3 condition**, because they contain the word `gh` themselves.
- **`gh … pr … new` is word order, like `create`/`merge`.** So `gh pr list --search new` is over-blocked. Gate 2
  accepted this and listed it under over-blocking. `pulls` is matched with `\b`, so `/pulls/12` counts.
- **The docs exclusion wraps the default patterns.** `DEFAULT_TEST_PATHS` keeps its text, because PIPELINE.md names
  it. It applies only to the top-level `docs/` folder, as Q5 says, so `sub/docs/testing/` is still a test path.
- **"A directory" became "not a regular file"**, which also covers dangling symlinks, FIFOs and devices. Opening a
  FIFO would hang the hook. A symlink to a regular file is read. (A1) `.sdlc/test-cmd` now gets the same check (M30).
- **(A1) A UTF-8 byte-order mark is removed only at the very start** of `.sdlc/test-paths` (before splitting, so line
  numbers stay) and of `.sdlc/test-cmd` (`utf-8-sig`).
- **An empty `.sdlc/test-paths`, or one with only comments, still gives the defaults**, as today. Q3 named only
  broken files.
- **Input that is not an sdlc agent's call gives no decision, never a guard error:** JSON that is not an object, or a
  non-string `agent_type`. Claude Code always sends an object with a string. Anything else is not our input, as bad
  JSON is today.
- **The timing bound is 1.0 s per row in-process**, on inputs four times the old size (20000 options). The highest
  measured time was 0.14 s on the original text, and a quadratic regression takes about 26 s. (A1) The two texts at
  most double the cost; this was not re-measured.
- **`ls-remote` uses `--tags --` and an exact ref compare.** The pattern matches tails (checked), and `--` keeps a
  URL that starts with `-` from being read as an option.
- **(A1) The URL is the first line of `git remote get-url --push -- <remote>`.** That command is local and makes no
  network access. If it fails, the state is unknown and `ls-remote` is not run. This includes a push remote given as
  a URL instead of a remote name, which the original text could still check. The status lines keep naming the remote,
  not the URL.
- **(gate 2) A remote tag of the same name at another object gets its own status line**,
  `<remote> has a different <tag> (<short>)`. `<short>` is the first 7 hex digits of the remote's object name, taken
  from the text, since the object may not exist locally. Only a well-formed name is shown. (A1) Its `keep it:` push
  would be rejected, so the warning line N4 replaces it.
- **With no remote configured, the check still starts** and prints N2, and the line says "could not check origin".
  (A1) It now fails at `get-url`, before `ls-remote`.
- **The progress line N2 goes to stderr**, as `running tests:` does, so a pause of up to 10 s is explained.
- **No prompts:** stdin is `/dev/null`, `GIT_TERMINAL_PROMPT=0`, and the run has its own session, so ssh cannot open
  `/dev/tty`. (gate 2) sdlc-tidy sets no `GIT_SSH_COMMAND` / BatchMode and does not override `core.sshCommand`.
  (A1) Credential helpers and `SSH_ASKPASS` are not disabled, so private remotes still work, but a graphical one may
  show a dialog; this is documented. The 10 s limit bounds it.
- **SIGINT and SIGTERM stay ignored during the check**, because the refs have already moved. The check is bounded by
  10 s.
- **The after-view prints the block too**, with "not checked (--show stays offline)", because the tag push line that
  it used to print moved into the block.
- **The block is separated by a blank line, and omitted when the remote has the tag at the same object.**
- **The drop line carries a shell comment**, `# undo stops working after this`, so it stays copy-pasteable.
- **The push refspec is always explicit** (`refs/heads/<branch>:refs/heads/<branch>`), so `push.default` and
  `remote.<r>.push` cannot change where it goes.
- **(A1) The push never follows `branch.<b>.merge`.** Only the same name is pushed. Following `merge` sent the tidied
  branch to `main` for a branch made from `origin/main`. When the branch tracks another name on the push remote, note
  N5 says so, in the summary and in the after-view. The `main`/`master` replacement line in R18 cannot be reached
  through the command line (M5), so no test covers it; the reviewer checks it by reading.
- **The remote-tracking ref is `refs/remotes/<remote>/<branch>`**, the default fetch refspec, as before.
- **The note now says "the push above"**, because there is only one push line above it.
- **(A1) `CLAUDE_CONFIG_DIR` gets `~` expanded** (`os.path.expanduser`), and is otherwise used as given.
  install.sh's `${CLAUDE_CONFIG_DIR:-…}` does not expand a `~` inside the value either. The expanded path is the one
  the person can run. `~/.claude/bin/sdlc-tidy` stays unquoted, so the `~` still expands.
- **Prose lines print names unquoted:** headers, notes, warnings, `<status>` and the preview's "would refuse" note.
  They are not commands.
- **M30, M31, N3, N4 and N5 are new texts**, numbered after tidy-history's M29 and N1. (A1) M11 now applies only to a
  missing `.sdlc/test-cmd`, or one with no command line.
- **The test `ENV` drops `CLAUDE_CONFIG_DIR`**, and tests that need unreadable files skip as root.
- **(A1) Fake servers use a fake ssh** (`core.sshCommand`, repo-local) and an `ssh://example.invalid/x.git` push URL.
  `example.invalid` is never resolved, because the fake program is run instead of ssh.
- **The README links both to this spec's "Still not caught" and to commit-ownership's "Known issues"**, which stays as
  the record (Q8).
- **The feature-slug check now also stops when `sdlc/<slug>/raw` already exists**, because that is in sdlc-tidy's
  refusal set (Q6's "full set").
- **The guard is given as a full file** and written with one Write call. This is the safe way to swap a live guard.
- **`.sdlc/test-cmd` is code by role**, and is already in `feat: followups-guard-tidy`.
- **The hanging-remote test takes about 10 s.** No environment variable was added to shorten the timeout.
- **No change to install.sh, the agent files or CI** is needed.

## Open questions
None open. Answered at gate 2:
1. ssh prompts (`GIT_SSH_COMMAND="ssh -o BatchMode=yes"`): **no.** sdlc-tidy does not override `core.sshCommand`; the
   10 s limit bounds the check (R15, Non-goals).
2. A remote tag with the same name at another object: **yes, its own line**,
   `<remote> has a different <tag> (<short>)` (R15, R16, N3, E28, test `RemoteCheck.test_remote_with_a_different_tag_is_named`).
3. The over-block of `gh pr list --search new`: **accepted**, word order as for `create`/`merge`, and listed under
   over-blocking (R5, E6, "Still not caught").

Amendment 1 (none blocking):
4. The residual gap in "Still not caught" (a comment ending in a backslash, then an ordered pattern split by a real
   continuation) could be closed with a third, comment-aware text: keep the newline after a backslash on any line
   that has a `#` after a blank. It was left out because the review asked for exactly two texts. Add it later, or
   keep the gap documented?

## Amendment 1 (review round)
Starting point: 8211aeb. The spec review (F1, F2) and /code-review found the problems below, each reproduced by the
reviewers. The user approved the fixes listed here.

### Changes, by finding
1. **F1 (high): a backslash at the end of a comment hid the next line.** In `echo hi # x\` + newline + `git push`
   (also with `git commit -m y` or `git pull`), `normalise` glued `git` onto the comment, and the command passed.
   - Fix: R2 adds a second text, `command.translate(QUOTES)`, and every word check counts a hit in either text
     (`word_texts`).
   - Changed: R2, E1 (the odd-run rows become accepted over-blocks), the guard text, the decision table and the README
     guard bullet.
   - New: E29.
2. **/code-review: the push followed `branch.<b>.merge`.** A branch made with `git checkout -b feature/x origin/main`
   printed `git push --force-with-lease=refs/heads/main:<sha> origin refs/heads/feature/x:refs/heads/main`.
   - Fix: R18. The push always goes to the same branch name, note N5 names the tracked branch, and a push to `main` or
     `master` is never printed.
   - Changed: R17, R18, E23, E24, the summary format, the README tidy paragraph, and C3 and C5.
3. **/code-review: the check asked the fetch URL.** With `remote.<r>.pushurl` set, it checked the wrong server.
   - Fix: R15. The URL is resolved with `git remote get-url --push -- <remote>`; if that fails, the state is unknown.
   - Changed: R15, E19, the README tidy paragraph, and C4.
   - New: E32.
4. **F2 and a /code-review nit: git built at run time.**
   - Fix: R3. The signs that git may be built at run time are the characters `*?[{` (beside `$` and the backtick),
     the words `sh`, `bash`, `eval` and `xargs`, and the options `-c` and `-e`.
   - Changed: R3, the guard text, the decision table, the README guard bullet and limits bullet, and "Still not
     caught".
   - New: E30 and E31.
5. **The "differs" state offered a push that the remote would reject.**
   - Fix: R16. The warning line N4 replaces `keep it:`.
   - Changed: R16, E28, the summary format and C5.
6. **`.sdlc/test-cmd` that is not a regular file** gave M11, and a FIFO would have been opened.
   - Fix: R20. `lexists` plus `isfile`, and M30 `not a regular file`.
   - Changed: R20, E27 and C1. The M11 note now covers only a missing file or one with no command line.
7. **A UTF-8 BOM** made the first pattern of `.sdlc/test-paths`, or the test command, unusable.
   - Fix: R8 and R20 strip a leading BOM.
   - Changed: R8, R20, E13, E27, the guard text and C1.
8. **`CLAUDE_CONFIG_DIR` with `~`** printed a path the shell does not expand inside quotes.
   - Fix: R19 (`os.path.expanduser`).
   - Changed: R19, E25 and C2.
9. **(documentation)** A graphical credential helper or `SSH_ASKPASS` may show a dialog during the check: the README
   sdlc-tidy limits bullet (R12) and "Still not caught".
10. **(documentation)** A quoted sdlc-tidy path does not pass the guard's `--show` exception: the same bullet.
11. **(documentation)** These are not caught: `gh repo sync`, `gh pr reopen`, and `gh api -X POST`/`PATCH` (or
    `-f`/`-F`) to other endpoints. Also documented: the implementer may edit `.sdlc/test-paths`, and rule 3 does not
    cover Bash writes. All go in the README limits bullets (R12) and "Still not caught".
12. **PIPELINE.md:124 is 127 characters long:** step 8 is rewrapped to 120 characters at most (R13, PIPELINE.md item 3).

Counts after A1:
- R1-R23: 23 requirements (none added). Changed: R2, R3, R8, R11, R12, R13, R15, R16, R17, R18, R19, R20, R22, R23.
- E1-E32: 32 edge cases. Changed: E1, E13, E19, E20, E23, E24, E25, E26, E27, E28. New: E29, E30, E31, E32.
- 45 test-plan rows:
  - 6 new: `test_a_backslash_ending_a_comment_hides_nothing`, `test_signs_of_git_built_at_run_time_count`,
    `test_run_time_signs_over_block_by_design`, `test_the_check_asks_the_push_url`,
    `test_tidy_step_lines_fit_120_columns` and `test_readme_lists_the_remaining_limits`;
  - 1 replaced: `test_push_uses_the_remote_branch_and_pins_the_lease` → `test_push_goes_to_the_same_branch_and_pins_the_lease`;
  - 11 changed rows, marked (A1) in the test plan; one of them, `test_test_patterns_raises_bad_test_paths`, gains a
    BOM case.

### A1 edits to bin/sdlc-tidy (relative to 8211aeb)
C1. `test_command` (sdlc-tidy:259-272): replace from `path = os.path.join(repo.top, ".sdlc", "test-cmd")` to the end
    of the function with:
```python
    path = os.path.join(repo.top, ".sdlc", "test-cmd")
    if os.path.lexists(path):
        if not os.path.isfile(path):  # a directory, a dangling symlink, a FIFO or a device: never opened
            raise Refused(UNREADABLE_TEST_COMMAND.format(reason="not a regular file"))
        try:
            with open(path, "rb") as f:
                text = f.read().decode("utf-8-sig")  # a leading byte-order mark is not part of the command
        except OSError as e:
            raise Refused(UNREADABLE_TEST_COMMAND.format(reason=e.strerror or type(e).__name__))
        except UnicodeDecodeError:
            raise Refused(UNREADABLE_TEST_COMMAND.format(reason="not valid UTF-8"))
        for line in text.splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                return line
    raise Refused(NO_TEST_COMMAND)
```
C2. `tidy_command` (sdlc-tidy:558-561) becomes:
```python
def tidy_command():
    """Q9: the installed script, under $CLAUDE_CONFIG_DIR when it is set and not empty (as install.sh does)."""
    config = os.environ.get("CLAUDE_CONFIG_DIR")
    return q(os.path.join(os.path.expanduser(config), "bin", "sdlc-tidy")) if config else "~/.claude/bin/sdlc-tidy"
```
C3. `push_target` (sdlc-tidy:564-572) becomes:
```python
def push_target(repo, branch, remote):
    """A1: the push always goes to the same branch name on <remote>. Returns (lease, tracked): the sha of
    refs/remotes/<remote>/<branch> (None: no tracking ref), and the other branch that branch.<branch>.merge names on
    the same remote (None: no such branch), for the note."""
    merge = repo.git("config", "--get", f"branch.{branch}.merge", check=False).stdout.strip()
    upstream = repo.git("config", "--get", f"branch.{branch}.remote", check=False).stdout.strip()
    name = merge[len("refs/heads/"):] if merge.startswith("refs/heads/") else ""
    tracked = name if upstream == remote and name and name != branch else None
    tracking = repo.git("rev-parse", "--verify", "-q", f"refs/remotes/{remote}/{branch}", check=False)
    lease = tracking.stdout.strip() if tracking.returncode == 0 and tracking.stdout.strip() else None
    return lease, tracked
```
C4. `remote_tag_state` (sdlc-tidy:575-605): replace the two lines
```python
    want = repo.out("rev-parse", "--verify", "-q", f"refs/tags/{tag}")
    cmd = ["git", "-C", repo.top] + READ + ["ls-remote", "--tags", "--", remote, f"refs/tags/{tag}"]
```
    with:
```python
    want = repo.out("rev-parse", "--verify", "-q", f"refs/tags/{tag}")
    resolved = repo.git("remote", "get-url", "--push", "--", remote, check=False)  # local: no network
    url = resolved.stdout.splitlines()[0].strip() if resolved.returncode == 0 and resolved.stdout.strip() else ""
    if not url:
        return None, None
    cmd = ["git", "-C", repo.top] + READ + ["ls-remote", "--tags", "--", url, f"refs/tags/{tag}"]
```
    The rest of the function stays as it is.
C5. `after_view` (sdlc-tidy:608-644):
    - Replace the line `rb, lease = push_target(repo, branch, remote)` with `lease, tracked = push_target(repo, branch, remote)`.
    - Replace sdlc-tidy:622-643 (from `refspec = q(...)` through the `lines += ["", f"  raw tag: …", …]` statement) with
      the code below. The final `print("\n".join(lines))` stays.
```python
    refspec = q(f"refs/heads/{branch}:refs/heads/{branch}")
    push = (f"git push {q(f'--force-with-lease=refs/heads/{branch}:{lease}')} {q(remote)} {refspec}" if lease
            else f"git push {q(remote)} {refspec}")
    lines += ["",
              f"  see it again:  git log --graph --oneline --boundary {q(f'{b}..refs/heads/{branch}')} "
              f"{q(f'{b}..refs/tags/{tag}')} --",
              f"                 {tidy_command()} {q(slug)} --show{ctx.flags}",
              f"  undo:          git reset --hard {q(f'refs/tags/{tag}')}"]
    if branch in ("main", "master"):  # cannot happen (M5 refuses both); never print a push to them
        lines.append(f"  note: no push line: sdlc-tidy prints no push to {remote}/{branch}")
    else:
        lines.append(f"  push (yours):  {push}")
    if tracked:
        lines.append(f"  note: {branch} tracks {remote}/{tracked}; the push above goes to {remote}/{branch} instead")
    if note and lease:
        lines.append(f"  note: {remote}/{branch} still has the raw history; the push above replaces it")
    state, other = remote_tag_state(repo, remote, tag) if note else ("show", None)
    if state != "remote":
        status = {"local": f"{tag} exists only in this clone",
                  "differs": f"{remote} has a different {tag} ({(other or '')[:7]})",
                  None: f"could not check {remote}; {tag} may exist only in this clone",
                  "show": f"not checked (--show stays offline); {tag} may exist only in this clone"}[state]
        keep = (f"  warning:       {remote} already has a different {tag}: keep this trail under another tag name, "
                f"or delete that tag on {remote} yourself" if state == "differs"
                else f"  keep it:       git push {q(remote)} {q(f'refs/tags/{tag}')}")
        lines += ["",
                  f"  raw tag:       {status}",
                  keep,
                  f"  drop it:       git tag -d {q(tag)}  # undo stops working after this",
                  f"  view trail:    git log --oneline {q(f'{b}..refs/tags/{tag}')} --"]
```

### Amendment 1, test details
- **Fake servers** (test_tidy.py): replace every `remote.<name>.uploadpack` fixture in `RemoteCheck` with a fake ssh.
  Add the helper `fake_ssh_remote(repo, body, name="origin")`:
  - it calls `bare_remote(repo, name)` (the fetch URL stays the bare repo);
  - it sets `repo.git("config", f"remote.{name}.pushurl", "ssh://example.invalid/x.git")`;
  - it sets `repo.git("config", "core.sshCommand", shell_script(repo, "fake-ssh", body))`;
  - it returns the bare path.

  The bodies are the existing ones: garbage `printf 'zzzz\033[31mhostile\n'`; failing (the `GIT_TERMINAL_PROMPT` and
  `sid` probe, then `echo boom >&2; exit 1`); hanging `touch <marker>; sleep 60 & echo $! > <pidfile>; wait`. Each
  test that used a fake server asserts, as before, that the marker or the probe file exists, so the server was really
  asked.
- **`test_line_continuations_inside_a_word_are_denied`**: move `"echo a\\\ngit push"` and `"echo a\\\\\\\ngit push"`
  from the `None` list to the `"rule 1"` list, with the comment `# E1 (A1): the second text keeps the newline: an
  accepted over-block`. `"x\\\ncommit"` stays `None`.
- **`test_a_backslash_ending_a_comment_hides_nothing`**: the E29 rows, as Python literals:
  - `"echo hi # x\\\ngit push"` → rule 1;
  - `"echo hi # x\\\ngit commit -m y"` → rule 5 (GOVERNED), and no decision for sdlc-api-contract;
  - `"echo hi # x\\\ngit pull"` → rule 4;
  - `"# x\\\ngit pu\\\nsh"` → rule 1.

  Use `GitRepo("feature/x")`.
- **`test_signs_of_git_built_at_run_time_count`**: the E30 rows. The rule-5 rows also check that sdlc-api-contract
  gets no decision.
- **`test_run_time_signs_over_block_by_design`**: the E31 rows. The no-decision rows run for `ALL_SDLC`.
- **BOM** (test_hooks.py):
  - in `test_usable_test_paths_files`, add a subtest: `write_test_paths(project, b"\xef\xbb\xbf^checks/\n")` gives
    patterns that match `checks/a.js` and not `tests/test_x.py`;
  - in `test_test_patterns_raises_bad_test_paths`, add the case `b"\xef\xbb\xbf^a/\n\xff\n"` →
    `.sdlc/test-paths line 2 is not valid UTF-8`.
- **`test_unusable_test_command_file_is_refused`**: the subtest "not a regular file: still M11" becomes
  "not a regular file: M30". It expects `lines[0] == PREFIX + UNREADABLE_TEST_CMD.format("not a regular file")`, for
  the ignored folder and for a dangling symlink at `.sdlc/test-cmd`. Add a subtest: `commit_bytes(repo, ".sdlc/test-cmd",
  b"\xef\xbb\xbftrue\n", …)`, then `standard(repo)`, then the tidy succeeds with `  tests: passed (true)` in stdout.
- **`test_push_goes_to_the_same_branch_and_pins_the_lease`** (replaces the old test):
  - the E23 cases as listed, each asserting the single push line
    `  push (yours):  git push <remote> refs/heads/feature/x:refs/heads/feature/x`, and the tracking note's presence
    or absence;
  - the `origin/main` case also asserts that no stdout line contains `refs/heads/main`. Set it up with
    `repo.git("config", "branch.feature/x.remote", "origin")` and
    `repo.git("config", "branch.feature/x.merge", "refs/heads/main")`;
  - the E24 cases: with `refs/remotes/origin/feature/x` at HEAD, the push line
    `  push (yours):  git push --force-with-lease=refs/heads/feature/x:<HEAD sha> origin refs/heads/feature/x:refs/heads/feature/x`,
    then the tracking note (when `merge` names another branch), then the raw-history note; with only
    `refs/remotes/origin/other`, the plain push and no raw-history note;
  - the after-view (`repo.tidy("x", "--show")` after the tidy) shows the tracking note and no raw-history note.
- **`test_remote_with_a_different_tag_is_named`**: `lines[-5:]` becomes `["", f"  raw tag:       up has a different
  {TAG} ({main[:7]})", f"  warning:       up already has a different {TAG}: keep this trail under another tag name,
  or delete that tag on up yourself", f"  drop it:       git tag -d {TAG}  # undo stops working after this",
  f"  view trail:    git log --oneline {base}..refs/tags/{TAG} --"]`. Also assert that no line starts with
  `  keep it:`.
- **`test_the_check_asks_the_push_url`**: the E32 cases.
  - Bare repo A comes from `bare_remote(repo)`. Bare repo B is made with `git init -q --bare`, holds the pushed
    commits (`repo.git("push", "-q", B, "HEAD:refs/heads/feature/x")`) and gets the tag with `bare_git(B,
    "update-ref", …)`.
  - Set `remote.origin.pushurl` to B.
  - The URL-as-name case sets `branch.feature/x.pushRemote` to B's path and expects
    `  raw tag:       could not check {B}; {TAG} may exist only in this clone`.
- **`test_printed_path_follows_claude_config_dir`**: add the case `("~/cfg", os.path.join(home, "cfg", "bin",
  "sdlc-tidy"))`, with `env={"CLAUDE_CONFIG_DIR": "~/cfg", "HOME": home}` and `home = os.path.join(repo.tmp, "home")`.
  The expected path is quoted with `shlex.quote`.
- **`Readme.test_readme_describes_commit_ownership`**:
  - in "## Hooks and run log", add "They read the command twice" and "a word that may run git"; keep the existing
    phrases;
  - in "## What it does not do yet", add "it also reads the text with every newline kept",
    "`pytest tests/push/*.py`" and "`gh repo sync`, `gh pr reopen`";
  - remove from the gone list nothing; add to it "(or any `$` or backtick), so `docker push`".
- **`Readme.test_readme_lists_the_remaining_limits`** (new): "## What it does not do yet" contains:
  - "rule 3 covers only the edit tools, not writes through Bash";
  - "`.sdlc/test-paths` itself is not a test path";
  - "a graphical helper may still show a dialog during the check";
  - "does not pass the guard's `--show` exception".
- **`Docs.test_readme_describes_the_network_check_and_push`**: add "`git remote get-url --push`", "a note says so
  instead of pushing to it", "it warns instead of offering the push" and "(with `~` expanded)". The section must not
  contain "names the remote branch the branch tracks".
- **`Docs.test_tidy_step_lines_fit_120_columns`**: in PIPELINE.md, every line from the one that starts with
  `8. **Tidy the history**` (after stripping leading spaces) up to the next empty line has `len(line) <= 120`.

### Amendment 1 steps
The test writer touches only the three test files; the implementer touches only hooks/guard.py, bin/sdlc-tidy,
PIPELINE.md and README.md. They can run in parallel.

Test writer:
AT1. tests/test_hooks.py: the changed E1 row, the three new tests and the two BOM additions. Verify against 8211aeb
     (in a worktree outside the repository):
     - the E1 rows, E29 rows (except `echo hi # x\` + newline + `git pull`, which rule 4 may already deny through
       `git … pull` spanning the comment), E30 rows and the rule-1/rule-5 E31 rows fail, because 8211aeb gives no
       decision;
     - the E31 no-decision rows pass already;
     - the BOM subtest fails (no pattern matches `checks/a.js`).
AT2. tests/test_tidy.py: `fake_ssh_remote` and the changed `RemoteCheck` tests, `test_the_check_asks_the_push_url`,
     the replaced push test, the changed M30 and config-dir tests, and the two Docs rows. Verify against 8211aeb:
     - the fake-ssh tests fail where 8211aeb asks the fetch URL (local only instead of "could not check");
     - the push-URL test fails (A is asked);
     - the push test fails on `refs/heads/other` / `refs/heads/main`;
     - the warning line is missing;
     - the folder case gives M11;
     - the BOM case gives `tests failed` or "not runnable" (the command is `﻿true`);
     - the `~/cfg` case prints `~/cfg/bin/sdlc-tidy` unexpanded;
     - the Docs rows lack the phrases.
AT3. tests/test_commit_ownership.py: the changed and new Readme tests. Verify against 8211aeb: they fail on the missing
     phrases.
AT4. Run `python3 -m unittest discover -s tests -v`: only the new and changed rows fail.

Implementer:
AI1. **hooks/guard.py (the live guard):** write the full A1 text with one Write call (see I1). Verify:
     `python3 -m unittest tests.test_hooks -v` passes, apart from rows the test writer has not updated yet.
AI2. bin/sdlc-tidy C1-C5. Verify: `python3 -m unittest tests.test_tidy -v` passes (RemoteCheck takes about 10 s).
AI3. PIPELINE.md: the step-8 rewrap (PIPELINE.md item 3). Verify: `awk 'length > 120 {print FNR}' PIPELINE.md` prints
     only `38`.
AI4. README.md: "README.md, Part A" items 1, 3, 4 and 5, and "README.md, Part B" item 3. Verify:
     `python3 -m unittest tests.test_commit_ownership.Readme tests.test_tidy.Docs -v` passes.
AI5. Full run: `python3 -m unittest discover -s tests -v` passes.
AI6. `git status --porcelain --untracked-files=all` lists only the implementer's four files (plus the test writer's
     three, if they ran in parallel).

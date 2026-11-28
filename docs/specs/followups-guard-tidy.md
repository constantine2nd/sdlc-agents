# Follow-ups: guard word rules, fail-closed test paths, and sdlc-tidy's printed commands
Status: approved at gate 2 (open questions answered, B1/B6 clarified, remote-differs line added) · Author: sdlc-spec-writer · Date: 2026-11-28

## Summary
This branch fixes, in one pass, the known issues that specs 1 and 2 left open. Part A is the guard (hooks/guard.py)
with its documentation and configuration. Its push and commit rules no longer miss a word split by a line
continuation or by `$'…'`, and they no longer block test runs whose paths contain `push` or `commit`. A plain
`sdlc-tidy … --show` passes again whatever the slug. `gh pr new` and `gh api … pulls` are denied. A broken
`.sdlc/test-paths` file, or any guard error, now denies the call instead of crashing the hook (failing open).
Part B is bin/sdlc-tidy. Its printed commands are shell-quoted, push to the right remote branch with a pinned lease, and
honour `CLAUDE_CONFIG_DIR`. One read-only `git ls-remote` at the end of a successful tidy tells the person whether the
raw tag exists only in this clone. Unreadable configuration files are refused cleanly.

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

**Docs and configuration:**
- README.md:
  - the "Rules that must hold are hooks" row is at :54, and the guard bullet at :86-97;
  - in "Tidy the history" (:114-177), the example summary is at :147-175 and the last paragraph at :177;
  - in "What it does not do yet", the push/commit limits bullet is at :213-227 and the sdlc-tidy known-issues bullet
    at :228-233.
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
- K6: a test run whose path or argument holds `push` or `commit` passes when the command names no git or gh.
- K5 (commit-ownership): rule 1 denies `gh pr new` and every `gh api … pulls` call.
- K8: `docs/testing/test-strategy.md`, and any path under the top-level `docs/` folder other than `docs/specs/`, is not
  a default test path. The guard and sdlc-tidy agree on this.
- K9: the pipeline's slug checks test every ref that sdlc-tidy's tag check refuses.
- K10: the timing test measures the decision functions in-process.
- Fail closed: an unusable `.sdlc/test-paths` file denies every implementer edit and refuses in sdlc-tidy. Any other
  guard error denies the sdlc agent's call.
- sdlc-tidy:
  - every printed command is shell-quoted;
  - the push goes to the tracked remote branch, with the lease pinned to its remote-tracking commit;
  - the printed path honours `CLAUDE_CONFIG_DIR`;
  - an unreadable or non-UTF-8 `.sdlc/test-cmd` is a refusal;
  - one read-only `git ls-remote` tells the person whether the raw tag is only in this clone, or whether the remote
    has a different tag of that name, with how to keep it, drop it or view it.
- This repo gets `.sdlc/test-cmd`, so the gate-3 tidy finds its test command.

Non-goals (do not build these)
- No brace-expansion handling (`git co{m,}mit`, commit-ownership K4). No decoding of `$'\x…'` escapes. No `${X}`,
  aliases, scripts or other run-time words. These stay documented limits.
- No fix for K7: sdlc-api-contract commit messages that mention pull stay denied by rule 4.
- No change to `read_only_use`, `show_run`, rule 4's trigger words, `MAY_COMMIT`, any deny reason that exists today,
  the order of the rules, or rule 2 reading the branch from the payload's `cwd`.
- No guard rule for `gh api graphql` or other ways of opening a pull request.
- No network access in `--show`, in a refusal, or in a "nothing to tidy" run. No fetch and no push from sdlc-tidy. No
  ssh or credential configuration beyond what R15 lists: in particular, sdlc-tidy sets no `GIT_SSH_COMMAND` and does
  not override `core.sshCommand` (gate 2, open question 1).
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
R2. Rules 1, 2, 4 and 5 must look for their words in `normalise(command)`, rule 4's trigger (`rule4_violation`)
    included. `read_only_use(command)` and `show_run(command)` still read the raw command.
R3. (K6) The word `push` (rule 1) and the word `commit` (rules 2 and 5) count only if one of these holds:
    - the normalised text also has the word `git` or `gh` anywhere, before or after it (a word as in `WORD_CHARS`:
      no ASCII letter, digit or underscore right before or after it);
    - the raw command has a `$` or a backtick, which could produce such a word at run time.
R4. (K1) `pushes(command)` and `commits(command)` must be false whenever `read_only_use(command)` or
    `show_run(command)` is true.
R5. (commit-ownership K5) Rule 1 must also apply:
    - when the normalised text has the word `gh`, later the word `pr`, and later the word `new` (as for `create` and
      `merge` today);
    - when it has the word `gh`, later the word `api`, and later the word `pulls`. This covers every method, GET
      included.

    The R4 exceptions apply to both forms, and the R3 condition is not needed for them. Word order, not adjacency,
    is intended, like `create`/`merge`: the over-block of reads such as `gh pr list --search new` is accepted (gate 2,
    open question 3) and listed under over-blocking.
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

    Blank lines and `#` lines are skipped, as today. A file with no pattern line still gives the defaults.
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
    give the listed decisions.
R12. README.md must contain the texts in Design, "README.md, Part A": the guard bullet, the "Rules that must hold are
    hooks" row and the push/commit limits bullet. The sdlc-tidy "Known issues" bullet (README.md:228-233) is removed.
R13. PIPELINE.md must contain the texts in Design, "PIPELINE.md":
    - the slug rule with the tag check CLASH_CHECK, exactly once in the file and inside "### Commits";
    - the stop when the check prints `refs/tags/sdlc`;
    - the bug-pipeline candidate loop that uses the tag check;
    - the roles text that excludes `docs/` from the default test paths;
    - feature step 8 forbidding the keep and drop commands.

    Run with `<slug>` replaced, CLASH_CHECK must print a ref exactly when sdlc-tidy would refuse that slug with M9 or
    M29.
R14. The repo must have `.sdlc/test-cmd` whose only line is `python3 -m unittest discover -s tests`, ending in a
    newline.

### Part B: sdlc-tidy
R15. (Q2) At the end of a successful tidy only, after the update-ref has succeeded, sdlc-tidy must run exactly one
    network command: `git -C <top> --no-pager -c log.showSignature=false -c color.ui=never ls-remote --tags --
    <remote> refs/tags/<tag>`, where `<remote>` is the push remote (`push_remote`). The run must:
    - have stdin from `/dev/null`, stderr discarded, `GIT_TERMINAL_PROMPT=0`, and its own session
      (`start_new_session=True`, so it has no controlling terminal);
    - be limited to 10 s, after which its process group is killed;
    - never refuse, warn or change the exit code.

    Before it starts, sdlc-tidy prints `sdlc-tidy: checking whether <remote> has <tag>` on stderr. The result is
    decided by the stdout line whose ref field is exactly `refs/tags/<tag>`:
    - **on the remote**: there is such a line, and its object is the local tag's object;
    - **different on the remote**: there is such a line, and its object is a different, well-formed object name
      (40 or 64 lowercase hex digits);
    - **local only**: exit 0 and no such line;
    - **unknown**: a non-zero exit, a timeout, an `OSError`, or such a line whose object name is not well-formed.

    `--show`, refusals, interrupts and "nothing to tidy" never run `ls-remote` or print the progress line. Nothing
    from the remote's output is printed, except the first 7 hex digits of a well-formed object name in the "different
    on the remote" line.
R16. (Q2) The second push line of today (`git push <remote> refs/tags/<tag>`) is removed. After the push line and the
    optional note, the summary and the after-view print a blank line and the raw-tag block, unless the tag is on the
    remote:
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

    The labels end at column 17, like `  undo:          `. When the tag is on the remote (tidy mode only), the blank
    line and the block are omitted.
R17. (tidy-history K2) Every name and ref in a printed command must be shell-quoted with `shlex.quote`, one quoted word
    per argument: slug, branch, tag, remote, the remote branch, and the refs and ranges built from them. A name that
    needs no quoting prints unchanged. This covers the see-again lines, `run it:`, `undo:` (also in the summary-failure
    path), `push (yours):` and the block. `~/.claude/bin/sdlc-tidy` itself stays unquoted. Prose stays as it is: the
    headers, the `note:` lines, `<status>` and the fold map.
R18. (tidy-history K4, Q7) The push line is computed as follows.
    - The remote branch `<rb>` is `branch.<branch>.merge` with `refs/heads/` removed, but only when that value starts
      with `refs/heads/` and has a name after it, and the push remote equals `branch.<branch>.remote`. Otherwise
      `<rb>` is the branch name.
    - If `refs/remotes/<remote>/<rb>` exists, with full sha `<sha>`:
      `  push (yours):  git push --force-with-lease=refs/heads/<rb>:<sha> <remote> refs/heads/<branch>:refs/heads/<rb>`
      and, in tidy mode only, the next line is
      `  note: <remote>/<rb> still has the raw history; the push above replaces it`.
    - Otherwise: `  push (yours):  git push <remote> refs/heads/<branch>:refs/heads/<rb>`, with no note.
R19. (tidy-history K5, Q9) The printed sdlc-tidy path is `shlex.quote(os.path.join(os.environ["CLAUDE_CONFIG_DIR"],
    "bin", "sdlc-tidy"))` when `CLAUDE_CONFIG_DIR` is set and not empty. Otherwise it is `~/.claude/bin/sdlc-tidy`.
    The value is used as given, with no `~` expansion and no absolute path, as install.sh does. For a path made of the
    guard's `--show` characters, the printed see-again command `<path> <slug> --show` passes the guard's `show_run`.
R20. (tidy-history K3) In tidy mode, when the test command comes from `.sdlc/test-cmd`, a file that cannot be opened or
    read, or is not valid UTF-8 as a whole, must refuse with M30:
    `cannot read .sdlc/test-cmd (<reason>); fix it, or pass --test-cmd "<command>" or --no-tests`.
    `<reason>` is `not valid UTF-8` or the `OSError`'s strerror. With `--test-cmd`, `--no-tests` or `--show`, the file
    is not read. A `.sdlc/test-cmd` that is not a regular file still gives M11, as today.
R21. (tidy-history K3/K6) When sdlc-tidy loads the test paths (a range with fixups, in tidy mode and in the `--show`
    preview), a `BadTestPaths` must refuse with M31: `<str(e)>; fix it first`. The refusal comes before any worktree,
    rewrite, test run or ref change, and changes nothing. With no fixups the patterns are not loaded, so there is no
    refusal.
R22. README.md's "Tidy the history" section must contain the texts in Design, "README.md, Part B": the new example
    summary lines; the network sentence, which includes the phrase "no network command except one read-only
    `git ls-remote` at the end of a successful tidy" (Q2's amended tidy-history R17); and the refusal sentence.
R23. All new and changed tests must follow tidy-history R25: no network, no global git identity, and no global or
    system git config. Remotes are local bare repositories, and remote behaviour comes from `remote.<name>.uploadpack`
    scripts. test_tidy.py's `ENV` must also drop `CLAUDE_CONFIG_DIR`, so the developer's setting cannot change the
    printed lines. Tests that need an unreadable file skip when run as root.

## Design

### Files
| File | Change |
|---|---|
| `hooks/guard.py` | Replaced as a whole by the text in "hooks/guard.py, full text" (R1-R11). |
| `bin/sdlc-tidy` | Edits B1-B9 below (R15-R21). |
| `.sdlc/test-cmd` (new) | One line: `python3 -m unittest discover -s tests` (R14). |
| `PIPELINE.md` | Slug rule, roles text, step 8, bug-pipeline loop (R13). |
| `README.md` | Guard bullet, design-rules row, limits bullet, tidy section; one bullet removed (R12, R22). |
| `tests/test_hooks.py` | New tests; the timing test replaced (Test plan). |
| `tests/test_tidy.py` | `ENV`; new tests; three changed tests; Docs rows (Test plan). |
| `tests/test_commit_ownership.py` | Two changed tests, one changed phrase list, a new `ClashCheck` class (Test plan). |

Roles (PIPELINE.md, Commits): the test writer's files are all tests. The implementer's files are code (hooks/guard.py,
bin/sdlc-tidy, PIPELINE.md, .sdlc/test-cmd) and docs (README.md). No file is in both lists.

### hooks/guard.py, full text (R1-R11)
The spec writer ran this exact file (see Assumptions, "Verification"). Write it in **one Write call**: see
Implementation steps, I1, for why. Compared with the base it adds:
- the docstring lines on normalising and failing closed;
- `GIT_OR_GH_WORD`, `MAYBE_GIT`, `API_WORD`, `PULLS_WORD`, `DOLLAR_QUOTE`, `NOT_UNDER_DOCS`, `TEST_PATHS_FILE` and
  `BadTestPaths`;
- the new `test_patterns`, `normalise`, `after` and `names_git`;
- the new `pushes`, `commits` and `rule4_violation` (which now calls `normalise`).

It removes `gh_pr_write` (replaced by `after`). It splits `main()` into `check(data)` plus a `main()` that adds the
input checks and the guard-error wrapper. Every other line is unchanged.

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
  Rules 1, 2 and 5 are strict word rules like rule 4. The command text is normalised first: line continuations
  removed, a $ before a quote dropped, quotes and backslashes removed. A command that has the word push or commit,
  and also the word git or gh (or any $ or backtick), or the words gh ... pr ... create/merge/new, or
  gh ... api ... pulls, is denied unless it is a plain read-only command or a plain --show run.
  They parse no git options.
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
MAYBE_GIT = set("$`")  # a $ or backtick could produce a git or gh word at run time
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


def rule4_violation(command):
    """Rule 4: True if the command could rebase, pull, or run sdlc-tidy other than a plain --show run."""
    text = normalise(command)
    if not (any(word in text for word in RULE4_WORDS) or git_then_pull(text)):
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


def names_git(command, text):
    """K6: the normalised text has the word git or gh, or the raw command has a $ or backtick (fail closed)."""
    return bool(GIT_OR_GH_WORD.search(text)) or any(c in MAYBE_GIT for c in command)


def pushes(command):
    """Rule 1: push with a git/gh word, gh ... pr ... create/merge/new, or gh ... api ... pulls; unless excepted."""
    text = normalise(command)
    hit = ((PUSH_WORD.search(text) and names_git(command, text)) or after(text, GH_WORD, PR_WORD, PR_WRITE)
           or after(text, GH_WORD, API_WORD, PULLS_WORD))
    return bool(hit) and not (read_only_use(command) or show_run(command))


def commits(command):
    """Rules 2 and 5: commit with a git/gh word in the normalised text, unless plain read-only or a --show run."""
    text = normalise(command)
    hit = COMMIT_WORD.search(text) and names_git(command, text)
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
  one `translate`. Every regex is a fixed word with lookarounds, or `NOT_UNDER_DOCS` applied to short paths. `after`
  runs one `search` per word, each from the end of the last match. Nothing backtracks over the command.
- **Why `$` and backticks fail closed (R3).** `$G push`, `` `echo git` push `` and `pytest tests/push -k "$K"` could
  all run git at run time, and the guard cannot know. Each is denied.
- **`NOT_UNDER_DOCS` (R7).** The lookahead `^(?!docs/(?!specs/))` is checked once, at the start of the path. The lazy
  `(?s:.*?)` then lets the default pattern match anywhere, as `search` did before. A `^` inside a default pattern
  still matches only at position 0, because `MULTILINE` is not set.
- **Fail closed (R9, R10).** `deny()` raises `SystemExit`, which is a `BaseException`, so the `except Exception` in
  `main()` never swallows a decision. "Not a regular file" is checked before `open`, so a FIFO at `.sdlc/test-paths`
  cannot hang the hook.

### Guard decisions (verified)
In-process, with the prototype: `pushes` → "rule 1"; else `commits` → "rule 5" (or rule 2 on main); else
`rule4_violation` → "rule 4"; else none. A feature-branch repo is assumed for rules 2 and 5.

| Command | Decision |
|---|---|
| `git com\` + newline + `mit -m x`, `git com$'m'it -m x`, `git com$"m"it -m x`, `git-commit -m x`, `/usr/lib/git-core/git-commit -m x`, `commit \| xargs git`, `pytest tests/commit/ -k $K`, `git commit-graph write`, `sdlc-tidy git-commit --show; git commit -m x`, and (only an over-match) `git com` + 25000 × `$'` + `mit` | rule 5 |
| `git pu\` + newline + `sh`, `g\` + newline + `it push`, `echo a\\` + newline + `git push`, `git pu$'s'h`, `$'git' push`, `echo push \| xargs git`, `G=git; $G push`, `$G push`, `` `echo git` push ``, `/usr/lib/git-core/git-push`, `gh repo sync --source x push`, `pytest tests/push/ && git status`, `go test ./internal/push/... $X`, ``pytest tests/push/ `x` ``, `cd /home/u/git/app && pytest tests/push`, `pytest --rootdir=.git tests/push`, `push.sh; gh pr view 1`, `git stash push -m wip`, `gh pr new --fill`, `gh -R o/r pr new`, `gh api repos/o/r/pulls -f title=x`, `gh api -X POST repos/o/r/pulls`, `gh api repos/o/r/pulls/12/merge -X PUT`, `gh api repos/o/r/pulls`, `gh api --method GET repos/o/r/pulls`, `gh pr list --search new` (accepted over-block), `~/.claude/bin/sdlc-tidy git-push` (rule 1 comes before rule 4), `~/.claude/bin/sdlc-tidy git-push --show $(x)` | rule 1 |
| `git reb\` + newline + `ase main`, `sdlc-ti\` + newline + `dy x`, `git pu\` + newline + `ll`, `git reba$'s'e`, `sdlc-tid$'y' x` | rule 4 |
| `echo a\` + newline + `git push` (the shell reads `agit push`), `echo a\\\` + newline + `git push` (also `agit`), `x\` + newline + `commit`, `go test ./internal/push/...`, `pytest tests/push/`, `pytest tests/test_commit.py`, `npm run push`, `make push`, `docker push img`, `hg commit -m x`, `svn commit`, `python3 -m unittest tests.test_commit_ownership`, `curl https://github.com/o/r/push`, `gh api repos/o/r/issues`, `gh pr view 3`, `gh pr list`, `echo gh api repos/o/r/pulls`, `grep -n 'gh pr new' README.md`, `~/.claude/bin/sdlc-tidy commit-ownership --show`, `~/.claude/bin/sdlc-tidy push-fix --show`, `/home/u/git/x/bin/sdlc-tidy push-fix --show`, `sdlc-tidy git-commit --show --base main`, `/home/u/git/x/bin/sdlc-tidy push-fix --show --allow-mixed --base origin/main`, `echo git push`, `grep -n 'git commit' README.md`, `git log --grep commit`, `pushd /tmp`, `git status` | none |

Here `\` is one backslash and `\\` two. The `curl … github.com/…/push` row was reasoned, not run: `github` is not the
word `git`. All other rows were run.

### Timing rows (R11)
Python expressions. The expected result is (`pushes`, `commits`, `rule4_violation`).

| Row | Command | Expected | Measured (spec writer, Python 3.10) |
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
`timeout=20`): L1 gives no decision, L3 and L4 give `COMMIT_REASON`, and L7 gives `PUSH_REASON`.

### bin/sdlc-tidy edits (R15-R21)
The spec writer wrote these edits as a script, but could not run the changed script: the guard denied the command
(Assumptions, "Verification"). The `ls-remote` helper was run standalone, with the same code, against local bare
remotes, before the "different on the remote" state was added. Apply the edits in this order.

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

B3. After `NO_TEST_COMMAND = …` add:
```python
UNREADABLE_TEST_COMMAND = 'cannot read .sdlc/test-cmd ({reason}); fix it, or pass --test-cmd "<command>" or --no-tests'
```
and in `test_command`, replace the `with open(path, encoding="utf-8") as f: for line in f:` block with:
```python
        try:
            with open(path, "rb") as f:
                text = f.read().decode("utf-8")
        except OSError as e:
            raise Refused(UNREADABLE_TEST_COMMAND.format(reason=e.strerror or type(e).__name__))
        except UnicodeDecodeError:
            raise Refused(UNREADABLE_TEST_COMMAND.format(reason="not valid UTF-8"))
        for line in text.splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                return line
```

B4. In `load_test_patterns`, replace `return module.test_patterns(top)` with:
```python
    try:
        return module.test_patterns(top)
    except module.BadTestPaths as e:
        raise Refused(f"{e}; fix it first")
```

B5. Add these functions directly before `def after_view(`:
```python
def tidy_command():
    """Q9: the installed script, under $CLAUDE_CONFIG_DIR when it is set and not empty (as install.sh does)."""
    config = os.environ.get("CLAUDE_CONFIG_DIR")
    return q(os.path.join(config, "bin", "sdlc-tidy")) if config else "~/.claude/bin/sdlc-tidy"


def push_target(repo, branch, remote):
    """Q7: the remote branch name, and the remote-tracking sha to pin the lease to (None: no tracking ref)."""
    rb = branch
    merge = repo.git("config", "--get", f"branch.{branch}.merge", check=False).stdout.strip()
    upstream = repo.git("config", "--get", f"branch.{branch}.remote", check=False).stdout.strip()
    if upstream == remote and merge.startswith("refs/heads/") and len(merge) > len("refs/heads/"):
        rb = merge[len("refs/heads/"):]
    tracking = repo.git("rev-parse", "--verify", "-q", f"refs/remotes/{remote}/{rb}", check=False)
    return rb, (tracking.stdout.strip() if tracking.returncode == 0 and tracking.stdout.strip() else None)


def remote_tag_state(repo, remote, tag):
    """Q2: (state, other) for refs/tags/<tag> on <remote>.

    state is "remote" (same object), "differs" (another object; other is its name), "local" (no such tag) or None
    (could not tell). other is None unless state is "differs".
    """
    print(f"sdlc-tidy: checking whether {remote} has {tag}", file=sys.stderr, flush=True)
    want = repo.out("rev-parse", "--verify", "-q", f"refs/tags/{tag}")
    cmd = ["git", "-C", repo.top] + READ + ["ls-remote", "--tags", "--", remote, f"refs/tags/{tag}"]
    try:
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                env=dict(ENV, GIT_TERMINAL_PROMPT="0"), start_new_session=True)
    except OSError:
        return None, None
    try:
        out, _ = proc.communicate(timeout=LS_REMOTE_TIMEOUT)
    except subprocess.TimeoutExpired:
        kill_group(proc)
        return None, None
    except BaseException:
        kill_group(proc)
        raise
    if proc.returncode != 0:
        return None, None
    for line in out.decode("utf-8", errors="replace").splitlines():
        sha, _, ref = line.partition("\t")
        if ref == f"refs/tags/{tag}":
            if not HEX_OID.fullmatch(sha):
                return None, None
            return ("remote", None) if sha == want else ("differs", sha)
    return "local", None
```

B6. In `after_view`, directly after the line `remote = push_remote(repo, branch)`, add the line
    `rb, lease = push_target(repo, branch, remote)`.
    Then replace sdlc-tidy:557-565 with the code below. Those lines run from the `lines += ["",` statement whose next
    line starts with `f"  see it again:  git log --graph`, through the function's last line,
    `print("\n".join(lines))`, inclusive. The earlier statement at sdlc-tidy:553-554 (`lines += ["", f"  {n} commits
    → {m}", …, "  fold map (tidy ← original + fixups):"]`) and the fold-map loop at :555-556 stay unchanged.
```python
    refspec = q(f"refs/heads/{branch}:refs/heads/{rb}")
    push = (f"git push {q(f'--force-with-lease=refs/heads/{rb}:{lease}')} {q(remote)} {refspec}" if lease
            else f"git push {q(remote)} {refspec}")
    lines += ["",
              f"  see it again:  git log --graph --oneline --boundary {q(f'{b}..refs/heads/{branch}')} "
              f"{q(f'{b}..refs/tags/{tag}')} --",
              f"                 {tidy_command()} {q(slug)} --show{ctx.flags}",
              f"  undo:          git reset --hard {q(f'refs/tags/{tag}')}",
              f"  push (yours):  {push}"]
    if note and lease:
        lines.append(f"  note: {remote}/{rb} still has the raw history; the push above replaces it")
    state, other = remote_tag_state(repo, remote, tag) if note else ("show", None)
    if state != "remote":
        status = {"local": f"{tag} exists only in this clone",
                  "differs": f"{remote} has a different {tag} ({(other or '')[:7]})",
                  None: f"could not check {remote}; {tag} may exist only in this clone",
                  "show": f"not checked (--show stays offline); {tag} may exist only in this clone"}[state]
        lines += ["",
                  f"  raw tag:       {status}",
                  f"  keep it:       git push {q(remote)} {q(f'refs/tags/{tag}')}",
                  f"  drop it:       git tag -d {q(tag)}  # undo stops working after this",
                  f"  view trail:    git log --oneline {q(f'{b}..refs/tags/{tag}')} --"]
    print("\n".join(lines))
```
`note` is True only for the summary after a tidy (tidy() passes `note=True`, show() passes `note=False`). So the
check runs only after a successful update, inside tidy()'s existing `try` (R26 of tidy-history: a failure there is a
warning, never a refusal).

B7. In `preview`, the `run it:` line becomes `f"  run it:        {tidy_command()} {q(ctx.slug)}{ctx.flags}"`.

B8. In `tidy`, the `summary_failed(...)` undo argument becomes
`f"  undo:          git reset --hard {q(f'refs/tags/{ctx.tag}')}"`.

B9. Nothing else changes. `ctx.flags` already quotes `--base`. In particular, `tag_clash`, the messages M1-M29, the
fold map and the graph stay as they are.

Summary after a tidy (stdout), replacing tidy-history's "Output formats" tail from the see-again line on:
```
  see it again:  git log --graph --oneline --boundary <base>..refs/heads/<branch> <base>..refs/tags/<tag> --
                 <tidy-path> <slug> --show[ --base <ref>][ --allow-mixed]
  undo:          git reset --hard refs/tags/<tag>
  push (yours):  git push --force-with-lease=refs/heads/<rb>:<sha> <remote> refs/heads/<branch>:refs/heads/<rb>
  note: <remote>/<rb> still has the raw history; the push above replaces it

  raw tag:       <status>
  keep it:       git push <remote> refs/tags/<tag>
  drop it:       git tag -d <tag>  # undo stops working after this
  view trail:    git log --oneline <base>..refs/tags/<tag> --
```
Each name is quoted per R17. With no `refs/remotes/<remote>/<rb>`, the push line is
`git push <remote> refs/heads/<branch>:refs/heads/<rb>` and the note is not printed. The after-view is the same,
without the note, with `<status>` = `not checked (--show stays offline); …`. When the remote has a different tag of
that name, `<status>` is, for example, `origin has a different sdlc/x/raw (1f6fd8c)`. The block is still printed then:
the keep command will be rejected by the remote, which tells the person to look before pushing.

New message and line IDs (continuing tidy-history's table):

| ID | Text | Key phrase |
|---|---|---|
| M30 | `cannot read .sdlc/test-cmd (<reason>); fix it, or pass --test-cmd "<command>" or --no-tests` | `cannot read .sdlc/test-cmd` |
| M31 | `<str(BadTestPaths)>; fix it first`, e.g. `.sdlc/test-paths line 3 is not a valid regular expression (missing ), unterminated subpattern at position 0); fix it first` | `.sdlc/test-paths` |
| N2 | (stderr, tidy mode only, after the update) `sdlc-tidy: checking whether <remote> has <tag>` | `checking whether` |
| N3 | (stdout, the raw-tag status when the remote has another object) `<remote> has a different <tag> (<first 7 hex digits of the remote's object name>)` | `has a different` |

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
4. Bug-pipeline slug (PIPELINE.md:135-139): replace `for which the tag `sdlc/<candidate>/raw` does not exist
   (`git rev-parse -q --verify refs/tags/sdlc/<candidate>/raw` fails), and that passes the slug rule.` with
```
       for which the tag check of the slug rule (with `<candidate>` for `<slug>`) prints nothing, and that passes the
       rest of the slug rule. If the tag check prints `refs/tags/sdlc`, stop and show me.
```

### README.md, Part A (R12)
1. Guard bullet (README.md:86-97) becomes:
```
- [hooks/guard.py](hooks/guard.py) (`PreToolUse`): denies every sdlc agent `git push`, `gh pr create` / `merge` /
  `new`, `gh api … pulls` and a `git commit` on main or master. It denies `git commit` on any branch to every sdlc
  agent except sdlc-api-contract, the one-off setup agent outside the pipelines: the orchestrator commits each stage
  (`spec:`, `tests:`, `feat:`/`fix:`, `docs:`) and every later correction as a fixup. It also denies every sdlc agent
  `git rebase`, every `git pull`, and any `sdlc-tidy` run other than a plain `sdlc-tidy <slug> --show`. These are
  strict word rules, not a shell parser: with line continuations, a `$` before a quote, and quotes and backslashes
  removed, a command that has the word `rebase` or `sdlc-tidy`, the word `git` followed later by `pull`,
  `gh` … `pr` … `create`/`merge`/`new`, `gh` … `api` … `pulls`, or the word `push` or `commit` (for the agents that
  may not commit, and on main or master) together with the word `git` or `gh` anywhere (or any `$` or backtick) is
  denied unless it is a plain read-only command (such as `cat`, `grep` or `git log`) or a plain `--show` run.
  Over-blocking is on purpose: `git stash push`, `git commit-graph` and a commit message that mentions push, rebase
  or sdlc-tidy are denied too. A test command such as `pytest tests/push/` passes, because it has no `git` or `gh`
  word. It denies the implementer any edit to test files or `docs/specs/`. Test paths have sensible defaults (test
  folders, `*.test.*`, `*_test.go`, `*Test.java`, …), which never match a path under the top-level `docs/` folder
  other than `docs/specs/`, so the implementer may edit `docs/testing/*.md`; a project can list its own regular
  expressions in `.sdlc/test-paths`, used as written. The guard fails closed: if `.sdlc/test-paths` cannot be used
  (an invalid regular expression, not UTF-8, unreadable, or not a file), every edit by the implementer is denied,
  with the file and line in the reason, and any other error while checking an sdlc agent's call denies it as a
  "guard error".
```
2. The "Rules that must hold are hooks" row (README.md:54): after "and the implementer editing tests or the spec." insert
   `It fails closed: a call it cannot check is denied.`
3. The push/commit limits bullet (README.md:213-227) becomes:
```
- The rules for `push` and `commit` are word matches of the same kind as the rule above, with the same limits: a
  word built at run time, an alias (`git ci`) or a script that commits or pushes without naming it, and commands
  that make commits under another name (`git merge`, `cherry-pick`, `revert`, `am`) are not caught. Also not caught,
  because the word is not whole in the command text: brace expansion inside the word (`git co{m,}mit`), and `$'\x…'`
  escapes or `${X}` inside it. A backslash-newline or `$'…'`/`$"…"` inside the word is caught: the guard removes
  line continuations and a `$` before a quote before it looks for words. `push` and `commit` count only when the
  command also has the word `git` or `gh` (or any `$` or backtick), so `docker push`, `make push`,
  `npm run push`, `hg commit` and `svn commit` are not caught either. Rule 1 catches `gh pr new` and every
  `gh api … pulls` call, reads included, but not a pull request opened through `gh api graphql`. Quotes and
  backslashes that only wrap a whole word do not help, nor do git's own options, because only the word counts.
  Over-blocking is the other side of this: a command with `push` or `commit` as a word in a path or argument is
  denied when it also has a `git` or `gh` word, a `$` or a backtick (`pytest tests/push/ && git status`), so is
  `gh pr list --search new`, and so is a sdlc-api-contract commit message that mentions pull (rule 4). Rule 2 reads
  the branch from the folder the command runs in, not from a `-C` path. Staging and resetting are forbidden only in
  the agent files. Before each commit, the orchestrator checks that HEAD is still the commit it made last, and
  stops if an agent committed anyway. Every agent is also told not to rephrase, split or wrap a denied command to
  get past the guard, or reach its effect another way; Claude Code's permission classifier, where it is enabled, and
  the orchestrator's HEAD check are the backstops. Details:
  [docs/specs/followups-guard-tidy.md](docs/specs/followups-guard-tidy.md), "Still not caught", and
  [docs/specs/commit-ownership.md](docs/specs/commit-ownership.md), "Known issues".
```
4. Remove the bullet that starts `- Known issues in `sdlc-tidy`, to be fixed on follow-up branches:` (README.md:228-233)
   with its continuation lines.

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
3. The paragraph after the example (README.md:177) becomes:
```
To undo, run `git reset --hard refs/tags/sdlc/<slug>/raw`. It never pushes: the push commands are printed for the
person. The push line names the remote branch the branch tracks (from `branch.<b>.merge`, when the push remote is the
branch's upstream remote), pins the lease to the remote-tracking commit (`--force-with-lease=refs/heads/<remote
branch>:<sha>`), and is a plain push when there is no remote-tracking branch. Every name in a printed command is
shell-quoted where it needs it, and the printed `sdlc-tidy` path is `$CLAUDE_CONFIG_DIR/bin/sdlc-tidy` when that
variable is set, as install.sh uses it. It runs no network command except one read-only `git ls-remote` at the end of a
successful tidy: it asks the push remote, for at most 10 seconds and without prompting, whether it has the raw tag.
If the tag exists only in this clone, the remote has a different tag of that name, or the check could not tell, the
summary says so and prints how to keep it (push the tag), drop it (`git tag -d`; undo stops working after that) or
view the raw trail. `--show` and refusals never touch the network.
```

### Still not caught
These are the limits that remain after this branch. The README's limits bullet links here.
- Brace expansion inside a word (`git co{m,}mit`, `git pu{s,}h`, `re{b,}ase`): commit-ownership K4.
- `$'\x…'` and other ANSI-C escapes inside a word: `git com$'\x6d'it` normalises to `comx6dit`.
- `${X}` and every other run-time word: words built by `printf … | sh`, globs that drop a letter, aliases (`git ci`),
  scripts and Makefile targets that commit or push without naming it.
- Commands that make commits under another name (`git merge`, `cherry-pick`, `revert`, `am`, `stash`).
- Push and commit without the word `git` or `gh`: `docker push`, `make push`, `npm run push`, `hg commit`,
  `svn commit`, a script called `./push.sh`.
- `gh api graphql` mutations that open or merge a pull request.
- Over-blocking that stays:
  - `git stash push`, `git commit-graph`, `git merge --no-commit`;
  - commit messages that mention push;
  - commands with the word `push` or `commit` plus a `git`/`gh` word, `$` or backtick anywhere (for example
    `pytest tests/push/ && git status`);
  - `gh pr list --search new` and other reads that have `gh`, then `pr`, then `new`/`create`/`merge` in that order
    (accepted at gate 2: word order, as for `create` and `merge`);
  - sdlc-api-contract commit messages that mention pull (commit-ownership K7).
- Rule 2 reads the branch from the payload's `cwd`, not from a `-C` path.

## Edge cases
E1. Escaped backslashes before a newline:
    - `echo a\\` + newline + `git push` (two backslashes, an even run) is not a continuation, so `git` stays a word on
      the second line → rule 1;
    - `echo a\` + newline + `git push` and `echo a\\\` + newline + `git push` (odd runs) are continuations. The shell
      reads `agit`, so → no decision.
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
E13. A bad `.sdlc/test-paths` → every sdlc-implementer Edit, Write, MultiEdit and NotebookEdit is denied with the R9
    reason, for production code, tests, README.md and `.sdlc/test-paths` itself. The `str(e)` per case:
    - `# c\n^checks/\n(\n` → `.sdlc/test-paths line 3 is not a valid regular expression (`…;
    - `^a/\n\xff\n` → `.sdlc/test-paths line 2 is not valid UTF-8`;
    - a directory, or a dangling symlink → `.sdlc/test-paths is not a regular file`;
    - mode 000 (skipped as root) → `.sdlc/test-paths cannot be read (Permission denied)`.

    With the same file:
    - sdlc-test-writer's Edit → no decision;
    - sdlc-implementer's Bash `ls` → no decision;
    - sdlc-implementer's Bash `git push` → rule 1.

    An empty file, or one with only `#` and blank lines, → the defaults.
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
E19. `ls-remote` cannot tell → `<status>` = `could not check <remote>; <tag> may exist only in this clone`, exit 0,
    and the refs moved as for any tidy. The cases:
    - no remote configured: the default `origin` is not a repository;
    - an upload-pack that prints garbage;
    - an upload-pack that hangs: sdlc-tidy gives up after about 10 s, kills its process group (the hanging child is
      gone afterwards), and finishes within 30 s.
E20. Misleading remote output: the remote has only `refs/tags/a/refs/tags/sdlc/x/raw` (ls-remote's pattern matches the
    tail) → `<tag> exists only in this clone`. The remote's output (for example the escape bytes from a garbage
    upload-pack) never appears on stdout or stderr.
E21. The remote has `refs/tags/sdlc/x/raw` at the raw commit → no blank line and no raw-tag block. The summary ends
    with the push line, or the note.
E22. Names that need quoting:
    - branch `feature/a;b`, slug `a$b` (tag `sdlc/a$b/raw`) and push remote `my fork` (from `branch.<b>.pushRemote`)
      → every printed command, split with `shlex.split`, gives exactly the intended arguments;
    - the see-again and view-trail commands run without error;
    - `<status>` = `could not check my fork; sdlc/a$b/raw may exist only in this clone` (prose, unquoted).
E23. Merge config variants (the push remote is shown first):
    - `branch.feature/x.remote=origin`, `merge=refs/heads/other` → `<rb>` = `other`;
    - the same with `branch.feature/x.pushRemote=fork` → `<rb>` = `feature/x`;
    - `merge=refs/tags/v1` → `feature/x`;
    - `merge` unset → `feature/x`;
    - `remote.pushDefault=origin` with `branch.feature/x.remote=origin`, `merge=refs/heads/other` → `other`.
E24. Remote-tracking refs:
    - `refs/remotes/<remote>/<rb>` exists → the lease is `--force-with-lease=refs/heads/<rb>:<its full sha>`, and the
      note names `<remote>/<rb>`;
    - it does not exist → a plain `git push <remote> refs/heads/<branch>:refs/heads/<rb>` and no note.
E25. `CLAUDE_CONFIG_DIR`:
    - unset or empty → `~/.claude/bin/sdlc-tidy`;
    - `/home/u/.config/claude` → `/home/u/.config/claude/bin/sdlc-tidy`, and `<that> x --show` passes the guard's
      `show_run`;
    - `/x/` → `/x/bin/sdlc-tidy`;
    - `/a b/cfg` → `'/a b/cfg/bin/sdlc-tidy'`;
    - `cfg` → `cfg/bin/sdlc-tidy`.

    Each shows in `run it:` (preview) and in the second see-again line.
E26. Offline modes, with the push remote set to an upload-pack that touches a marker file and hangs: none of these
    creates the marker or prints the N2 line, and each finishes in under 5 s:
    - `--show` (preview);
    - `--show` (after-view), whose `<status>` is `not checked (--show stays offline); …`;
    - a refusal (M10, dirty tree);
    - a refusal (M23, failing tests);
    - "nothing to tidy".
E27. `.sdlc/test-cmd`:
    - committed bytes `\xff true\n` → `sdlc-tidy x` refuses with M30 `cannot read .sdlc/test-cmd (not valid UTF-8)`;
    - a git-ignored, untracked file with mode 000 (skipped as root) → M30 with `(Permission denied)`;
    - `--test-cmd true` or `--no-tests` → tidies;
    - `--show` → preview, exit 0.
E28. The remote has `refs/tags/sdlc/x/raw` at another object (for example the base commit `main`) → `<status>` =
    `<remote> has a different sdlc/x/raw (<first 7 hex digits of that object's name>)`, with the full block (keep,
    drop, view) after it, exit 0. With a remote named `up` and the tag at `main`, the line is exactly
    `  raw tag:       up has a different sdlc/x/raw (` + the first 7 characters of `git rev-parse main` + `)`.

## Test plan
| Test | Covers (R#/E#) | Type | File |
|---|---|---|---|
| `GuardFunctions.test_normalise_examples` (new class; loads guard.py with importlib, `sys.dont_write_bytecode = True`) | R1 | unit | tests/test_hooks.py |
| `GuardBash.test_line_continuations_inside_a_word_are_denied` | R1, R2, E1, E2 | integration | tests/test_hooks.py |
| `GuardBash.test_dollar_quotes_inside_a_word_are_denied` | R1, R2, E2 | integration | tests/test_hooks.py |
| `GuardBash.test_push_and_commit_need_a_git_or_gh_word` (GitRepo `feature/x` and `main`) | R3, E7 | integration | tests/test_hooks.py |
| `GuardBash.test_git_or_gh_word_anywhere_or_a_dollar_counts` | R3, E3, E4, E5, E6 | integration | tests/test_hooks.py |
| `GuardBash.test_show_runs_with_push_or_commit_in_the_slug_pass` | R4, E8 | integration | tests/test_hooks.py |
| `GuardBash.test_gh_pr_new_and_api_pulls_are_denied` | R5, E11, E6 | integration | tests/test_hooks.py |
| `GuardBash.test_normalised_commits_keep_rule_order_and_reasons` | R6, R2, E9, E10 | integration | tests/test_hooks.py |
| `GuardFunctions.test_decision_functions_are_linear` (replaces `GuardBash.test_guard_decides_quickly_on_long_commands`) | R11, E12 | unit | tests/test_hooks.py |
| `GuardBash.test_long_commands_get_the_right_decision` | R11, E12 | integration | tests/test_hooks.py |
| `GuardFunctions.test_test_patterns_raises_bad_test_paths` | R8, E13 | unit | tests/test_hooks.py |
| `GuardEdits.test_bad_test_paths_deny_every_implementer_edit` | R9, E13 | integration | tests/test_hooks.py |
| `GuardEdits.test_bad_test_paths_leave_other_agents_and_bash_alone` | R9, E13 | integration | tests/test_hooks.py |
| `GuardEdits.test_default_test_paths_skip_docs_other_than_specs` | R7, E15 | integration | tests/test_hooks.py |
| `GuardEdits.test_guard_error_denies_an_sdlc_agent_call` | R10, E14 | integration | tests/test_hooks.py |
| `GuardEdits.test_non_object_input_gives_no_decision` | R10, E14 | integration | tests/test_hooks.py |
| `Readme.test_readme_describes_commit_ownership` (changed) | R12 | unit | tests/test_commit_ownership.py |
| `Pipeline.test_commits_section` (changed) | R13, R7 | unit | tests/test_commit_ownership.py |
| `Pipeline.test_bug_pipeline_commit_points` (changed) | R13, E18 | unit | tests/test_commit_ownership.py |
| `ClashCheck.test_documented_check_finds_every_clash` (new class) | R13, E18 | integration | tests/test_commit_ownership.py |
| `Docs.test_this_repo_has_a_test_command` | R14 | unit | tests/test_tidy.py |
| `Docs.test_pipeline_has_the_tidy_step` (changed) | R13 | unit | tests/test_tidy.py |
| `RemoteCheck.test_local_only_tag_prints_the_block` (new class) | R15, R16, R23, E20 | integration | tests/test_tidy.py |
| `RemoteCheck.test_tag_on_the_remote_prints_no_block` | R15, R16, E21 | integration | tests/test_tidy.py |
| `RemoteCheck.test_remote_with_a_different_tag_is_named` | R15, R16, E28 | integration | tests/test_tidy.py |
| `RemoteCheck.test_unreachable_or_broken_remote_cannot_be_checked` | R15, R16, R23, E19 | integration | tests/test_tidy.py |
| `RemoteCheck.test_hanging_remote_gives_up_after_10_seconds` | R15, E19 | integration | tests/test_tidy.py |
| `RemoteCheck.test_show_and_refusals_never_touch_the_network` | R15, R16, E26 | integration | tests/test_tidy.py |
| `Summary.test_summary_lines` (changed) | R16, R18 | integration | tests/test_tidy.py |
| `Tidy.test_never_pushes_or_touches_other_refs` (changed) | R15, R16, R18, E24 | integration | tests/test_tidy.py |
| `Summary.test_push_remote_follows_git_push_order` (changed) | R18, E24 | integration | tests/test_tidy.py |
| `Summary.test_push_uses_the_remote_branch_and_pins_the_lease` | R18, E23, E24 | integration | tests/test_tidy.py |
| `Summary.test_printed_commands_are_shell_quoted` | R17, E22 | integration | tests/test_tidy.py |
| `Summary.test_printed_path_follows_claude_config_dir` | R19, E25 | integration | tests/test_tidy.py |
| `Prechecks.test_unusable_test_command_file_is_refused` | R20, E27 | integration | tests/test_tidy.py |
| `Plan.test_bad_test_paths_are_refused_before_any_change` | R21, E17 | integration | tests/test_tidy.py |
| `Plan.test_docs_outside_specs_is_code_docs_by_default` | R7, E16 | integration | tests/test_tidy.py |
| `Docs.test_readme_describes_the_network_check_and_push` | R22 | unit | tests/test_tidy.py |

### Test details the test writer needs
- **Loading the guard in-process** (tests/test_hooks.py): add a module-level `load_guard()`. It sets
  `sys.dont_write_bytecode = True` and uses `importlib.util.spec_from_file_location("sdlc_guard_under_test", GUARD)`,
  `module_from_spec` and `exec_module`. Against the base, `BadTestPaths` and `normalise` are missing, so those tests
  fail with `AttributeError`, which is the right reason.
- **`test_normalise_examples`**: the five R1 examples, plus `normalise("git status") == "git status"` and
  `normalise("a\\") == "a"` (a trailing backslash with no newline is removed by the quote strip).
- **Command lists**: use the commands and decisions from "Guard decisions (verified)" and E1-E11 exactly. Compare with
  `PUSH_REASON`, `COMMIT_REASON`, rule 2's text, the rule-4 prefix `<agent> may not rebase, pull, or run sdlc-tidy`, or
  `None`. Commands with commit words run in `GitRepo("feature/x")`, except the main-branch rows (E7's last, E9). The
  agents are `self.SDLC_AGENTS`, or `GOVERNED` for rule 5. `gh pr list --search new` goes in
  `test_gh_pr_new_and_api_pulls_are_denied` as an expected rule-1 over-block (E6).
- **`test_decision_functions_are_linear`**: for L1-L7, time `(m.pushes(c), m.commits(c), m.rule4_violation(c))` with
  `time.perf_counter()`. Assert the tuple, and that it takes less than 1.0 s. **`test_long_commands_get_the_right_decision`**:
  `run(GUARD, payload, {"CLAUDE_PROJECT_DIR": repo})` with the default `timeout=20` for L1, L3, L4 and L7. A
  `TimeoutExpired` fails the test. No elapsed-time assertion.
- **Bad test-paths fixtures**: write the files with `open(..., "wb")` in a `tempfile.TemporaryDirectory()` project,
  and use `CLAUDE_PROJECT_DIR` as `GuardEdits.edit` does. Use `os.symlink` for the dangling link and `os.mkdir` for the
  directory. For mode 000, use `os.chmod(path, 0)`, restore it in `finally`, and skip with
  `unittest.skipIf(os.geteuid() == 0, ...)`. NotebookEdit sends `notebook_path`. Compare the reason exactly, except
  for the regex case, which uses `startswith` on the text up to `(`.
- **Guard errors**: build the payloads by hand and run them through `run(GUARD, ...)`, or a raw string as
  `test_bad_input_gives_no_decision` does. Assert `returncode == 0`. Assert the reason starts with
  `guard error (AttributeError: ` (or `TypeError: `) and ends with
  `): <agent>'s call is denied because the guard could not check it. Stop and report.`
- **ENV** (test_tidy.py:30): add `and k != "CLAUDE_CONFIG_DIR"` to the filter. `test_printed_path_follows_claude_config_dir`
  passes it explicitly through `repo.tidy(..., env={"CLAUDE_CONFIG_DIR": value})`.
- **Remotes**: `git init -q --bare <tmp>/remote.git`, and `repo.git("remote", "add", "<name>", remote)`. Put tags
  straight in the bare repo with `git -C <bare> update-ref refs/tags/... <sha>`, after pushing the commits there:
  `repo.git("push", "-q", "<name>", "HEAD:refs/heads/feature/x")` (the main session's test process is not governed).
  For E28, push `main` too and point the bare repo's `refs/tags/sdlc/x/raw` at `main`'s sha. To fake a broken or
  hanging server, set `remote.<name>.url` to the bare repo and `remote.<name>.uploadpack` to an executable script in
  `repo.tmp`:
  - garbage: `#!/bin/sh` + `printf 'zzzz\033[31mhostile\n'`;
  - hanging: `#!/bin/sh` + `touch <marker>; sleep 60 & echo $! > <pidfile>; wait`.

  The spec writer ran this mechanism standalone. The hanging case returned "unknown" after 10.0 s, and the `sleep`
  child was killed.
- **Block assertions**: the exact lines from R16. In `test_summary_lines` (no remote configured), the tail after the
  fold map becomes:
  ```
  ""
  f"  see it again:  git log --graph --oneline --boundary {base}..refs/heads/feature/x {base}..refs/tags/{TAG} --"
  "                 ~/.claude/bin/sdlc-tidy x --show"
  f"  undo:          git reset --hard refs/tags/{TAG}"
  "  push (yours):  git push origin refs/heads/feature/x:refs/heads/feature/x"
  ""
  f"  raw tag:       could not check origin; {TAG} may exist only in this clone"
  f"  keep it:       git push origin refs/tags/{TAG}"
  f"  drop it:       git tag -d {TAG}  # undo stops working after this"
  f"  view trail:    git log --oneline {base}..refs/tags/{TAG} --"
  ```
  `assertNotIn("note:", out.stdout)` stays.
- **`test_remote_with_a_different_tag_is_named`**: with remote `up` holding `refs/tags/sdlc/x/raw` at `main`, assert
  that stdout has `f"  raw tag:       up has a different {TAG} ({repo.sha('main')[:7]})"`, followed by the keep, drop
  and view-trail lines, exit 0, and that the remote's tag is unchanged.
- **`test_never_pushes_or_touches_other_refs`**: with `-u upstream main feature/x`, expect
  `  push (yours):  git push --force-with-lease=refs/heads/feature/x:{tracking} upstream refs/heads/feature/x:refs/heads/feature/x`,
  `  note: upstream/feature/x still has the raw history; the push above replaces it`,
  `  raw tag:       {TAG} exists only in this clone` and `  keep it:       git push upstream refs/tags/{TAG}`. Drop
  the old `                 git push upstream refs/tags/{TAG}` assertion. The remote refs must still be unchanged.
- **`test_push_remote_follows_git_push_order`**: in each case, expect
  `  push (yours):  git push {remote} refs/heads/feature/x:refs/heads/feature/x` (no tracking ref) and
  `  keep it:       git push {remote} refs/tags/{TAG}`. In the note subtest (`refs/remotes/mine/feature/x` = HEAD), expect
  `  push (yours):  git push --force-with-lease=refs/heads/feature/x:{raw} mine refs/heads/feature/x:refs/heads/feature/x`
  and `  note: mine/feature/x still has the raw history; the push above replaces it`.
- **`ClashCheck`**: find CLASH_CHECK in PIPELINE.md with
  ``re.compile(r"`(git for-each-ref --format='%\(refname\)' refs/tags/sdlc \| awk [^`\n]*)`")``. It must be found
  exactly once, and equal the Design text. Run it as `run_lookup` does, with `<slug>` replaced by `x`, in a `TidyRepo`
  with `standard()` fixups and one tag per subtest (`repo.git("tag", name, "main")`). Then assert that the output is
  non-empty exactly when `repo.tidy("x", "--no-tests")` refuses (M9 or M29), and empty when it tidies. Import
  `standard` from test_tidy as `TidyRepo` and `ENV` are imported.
- **Changed phrase lists in test_commit_ownership.py**:
  - `test_readme_describes_commit_ownership`, required in "## Hooks and run log": add
    "A test command such as `pytest tests/push/` passes", "the implementer may edit `docs/testing/*.md`",
    "every edit by the implementer is denied" and "guard error". Keep the five existing ones.
  - In "## What it does not do yet": remove "`$'…'` or `$\"…\"` inside it", "Rule 1 does not catch `gh pr new`" and
    "`go test ./internal/push/...`" from the required list. Add "A backslash-newline or `$'…'`/`$\"…\"` inside the
    word is caught", "`docker push`, `make push`, `npm run push`, `hg commit` and `svn commit`",
    "Rule 1 catches `gh pr new` and every `gh api … pulls` call", "`pytest tests/push/ && git status`",
    "`gh pr list --search new`" and "[docs/specs/followups-guard-tidy.md](docs/specs/followups-guard-tidy.md)".
  - Add to the gone list: "Rule 1 does not catch `gh pr new`", "(`go test ./internal/push/...`, `pytest tests/push/`)
    is denied" and "Known issues in `sdlc-tidy`" (checked against the whole README text).
  - `test_commits_section`: add "no tag is in the way of `sdlc/<slug>/raw`", "If it prints `refs/tags/sdlc`, stop and
    show me", "`.sdlc/test-paths` (used as written)" and "never a path under the top-level `docs/` folder other than
    `docs/specs/`".
  - `test_bug_pipeline_commit_points`: replace "the tag `sdlc/<candidate>/raw` does not exist" with "for which the tag
    check of the slug rule (with `<candidate>` for `<slug>`) prints nothing", and add "If the tag check prints
    `refs/tags/sdlc`, stop and show me". Add to the not-in list
    "`git rev-parse -q --verify refs/tags/sdlc/<candidate>/raw` fails".
- **Docs rows in test_tidy.py**:
  - `test_pipeline_has_the_tidy_step` adds "Never run the push, keep or drop commands it prints" in the feature
    section.
  - `test_readme_describes_the_network_check_and_push` checks, in `section(text, "## Tidy the history")`, for:
    "no network command except one read-only `git ls-remote` at the end of a successful tidy",
    "`--show` and refusals never touch the network", "pins the lease to the remote-tracking commit",
    "`$CLAUDE_CONFIG_DIR/bin/sdlc-tidy`", "undo stops working", "the remote has a different tag of that name",
    "keep it: git push origin refs/tags/sdlc/x/raw" and "drop it: git tag -d sdlc/x/raw # undo stops working after this"
    (whitespace collapsed). The section must not contain "git push --force-with-lease origin refs/heads/feature/x".
  - `test_this_repo_has_a_test_command` reads `ROOT/.sdlc/test-cmd` and expects exactly
    `"python3 -m unittest discover -s tests\n"`.

Every other existing test stays unchanged. The spec writer ran all 124 existing tests against the guard above, with the
base sdlc-tidy, README and PIPELINE: all passed. So the guard alone breaks none of them. The changed rows above change
only because of the sdlc-tidy, README and PIPELINE edits.

## Implementation steps
The test writer touches only tests/test_hooks.py, tests/test_tidy.py and tests/test_commit_ownership.py. The
implementer touches only hooks/guard.py, bin/sdlc-tidy, .sdlc/test-cmd, PIPELINE.md and README.md. The spec fixes every
name, message and printed line, so the two can run in parallel.

Test writer:
T1. tests/test_hooks.py: add `load_guard()`, the `GuardFunctions` class, and the new `GuardBash` and `GuardEdits`
    tests. Remove `test_guard_decides_quickly_on_long_commands`. Verify, against the base in a worktree outside the
    repository, that:
    - the normalise, linear-timing and bad-test-paths unit tests fail with `AttributeError`;
    - the K2/K3/K1/K5 rows fail where the base gives no decision, or the wrong one;
    - the K6 no-decision rows fail where the base denies;
    - the bad-test-paths edits and the guard-error payloads fail, because the base crashes and gives no decision.
T2. tests/test_tidy.py: the `ENV` change, the new `RemoteCheck` class and the other new tests, the three changed
    `Summary`/`Tidy` tests and the Docs rows. Verify against the base: the push-line and block assertions fail on the
    old lines (the different-tag row too, since the base prints no raw-tag line); M30/M31 fail with a traceback (exit
    1, with no `sdlc-tidy: refused:` prefix); the offline test passes on the base already (the base never runs
    `ls-remote`), which is expected.
T3. tests/test_commit_ownership.py: the changed phrase lists and `ClashCheck`. Verify against the base: the README,
    PIPELINE and ClashCheck rows fail because the texts are missing.
T4. Run `python3 -m unittest discover -s tests -v` on the branch. Only the new and changed rows fail.

Implementer:
I1. **hooks/guard.py, which touches the live guard.** Write the complete file from "hooks/guard.py, full text" with
    **one Write call**, not a series of Edits. Every sdlc agent's next tool call, your own included, runs the file on
    disk. A half-edited file that defines `check()` but calls a name that does not exist yet would deny every call as
    a "guard error", and so would lock you out. Do not create `.sdlc/test-paths` in this repo. If your next call is
    denied with `guard error (` or `may not edit any file:`, stop and report: the orchestrator (the main session,
    which is not governed) restores the base with `git checkout -- hooks/guard.py`. Verify:
    `python3 -m unittest tests.test_hooks -v` passes the existing tests and the T1 tests that are present. Then
    `echo ok` still runs (no decision).
I2. bin/sdlc-tidy B1-B4 (the docstring, the constants, M30 and M31). Verify:
    `python3 -m unittest tests.test_tidy.Prechecks tests.test_tidy.Plan -v` passes.
I3. bin/sdlc-tidy B5-B9 (the printed commands, the push target and the remote check). Verify:
    `python3 -m unittest tests.test_tidy -v` passes, including the `RemoteCheck` class, which takes about 10 s for the
    hanging remote. You may not run `bin/sdlc-tidy` directly: the guard denies it. The tests run it for you.
I4. `.sdlc/test-cmd`: create it with the one line `python3 -m unittest discover -s tests` and a newline. Verify:
    `cat .sdlc/test-cmd` prints that line, and `Docs.test_this_repo_has_a_test_command` passes.
I5. PIPELINE.md: the four edits in "PIPELINE.md". Verify:
    `python3 -m unittest tests.test_commit_ownership.Pipeline tests.test_commit_ownership.ClashCheck tests.test_tidy.Docs -v`
    passes.
I6. README.md: the edits in "README.md, Part A" and "README.md, Part B". Verify:
    `python3 -m unittest tests.test_commit_ownership.Readme tests.test_tidy.Docs -v` passes.
I7. Full run: `python3 -m unittest discover -s tests -v` passes. `git status --porcelain --untracked-files=all` lists
    exactly the five implementer files (plus the test writer's three, if they ran in parallel).

## Acceptance criteria
- `python3 -m unittest discover -s tests -v` (Python 3.10 and git 2.34.1 locally; Python 3.12 in CI) → all tests pass,
  with no network access. That is the 124 existing tests, minus the one replaced timing test, plus the new ones.
- `python3 -c "import importlib.util as u; s=u.spec_from_file_location('g','hooks/guard.py'); m=u.module_from_spec(s); s.loader.exec_module(m); print(m.normalise('git com\\\\\nmit'))"`
  → `git commit`.
- `echo '{"agent_type":"sdlc-implementer","tool_name":"Bash","tool_input":{"command":"pytest tests/push/"},"cwd":"."}' | python3 hooks/guard.py`
  → empty output, exit 0.
- `cat .sdlc/test-cmd` → `python3 -m unittest discover -s tests`.
- At gate 3, the orchestrator's tidy run `~/.claude/bin/sdlc-tidy followups-guard-tidy` (main session) reads
  `.sdlc/test-cmd` and prints the raw-tag block. This is run by the orchestrator, not by an agent.
- `git diff main --stat` touches only the files in Design, "Files", plus this spec.

## Assumptions
All approved at gate 2, as stated, except where an answer replaced one (marked "gate 2").
- **Verification by the spec writer.**
  - The guard text in Design was written to a scratch file and run three ways:
    - the repo's 124 tests, run against it in a scratch copy of the repository, all passed;
    - a 74-row in-process decision table matched, after two of the spec writer's expectations were corrected (both
      followed the rules: an odd run of backslashes joins `a` to `git`, and rule 1 comes before rule 4);
    - the timing rows, the `test_patterns` cases and the fail-closed payloads, as a hook subprocess, all behaved as
      listed.
  - The sdlc-tidy edits were not run. The command that applied them to the scratch copy and ran the tests named the
    script, and the live guard denied it (rule 4). As instructed, it was not retried in another form. The
    `remote_tag_state` code was run standalone against local bare remotes (absent, tail match, other object, same
    object, missing remote, garbage and hanging upload-pack), in its earlier form. The "differs" branch and the
    `HEX_OID` check added at gate 2 were not run. CLASH_CHECK and `git ls-remote --tags --` were run against
    throwaway repos with git 2.34.1.
- **The normalisation is shared by rules 1, 2, 4 and 5**, so rule 4 also catches `git reb\` + newline + `ase`. The
  `$`/backtick test reads the raw command, which is a superset, since normalising only deletes `$` before a quote. A
  `$` is deleted before a quote even when it is escaped. That can only add matches.
- **The git/gh word uses the same ASCII word rule as push and commit.** So `.git`, `git-core`, `git-commit` and a
  `/git/` folder count, and `github`, `gitlab`, `legit` and `gh-pages` do not.
- **The gh forms do not need the R3 condition**, because they contain the word `gh` themselves.
- **`gh … pr … new` is word order, like `create`/`merge`.** So `gh pr list --search new` is over-blocked. Gate 2
  accepted this and listed it under over-blocking. `pulls` is matched with `\b`, so `/pulls/12` counts.
- **The docs exclusion wraps the default patterns.** `DEFAULT_TEST_PATHS` keeps its text, because PIPELINE.md names
  it. It applies only to the top-level `docs/` folder, as Q5 says, so `sub/docs/testing/` is still a test path.
- **"A directory" became "not a regular file"**, which also covers dangling symlinks, FIFOs and devices. Opening a
  FIFO would hang the hook. A symlink to a regular file is read.
- **An empty `.sdlc/test-paths`, or one with only comments, still gives the defaults**, as today. Q3 named only
  broken files.
- **Input that is not an sdlc agent's call gives no decision, never a guard error:** JSON that is not an object, or a
  non-string `agent_type`. Claude Code always sends an object with a string. Anything else is not our input, as bad
  JSON is today.
- **The timing bound is 1.0 s per row in-process**, on inputs four times the old size (20000 options). The highest
  measured time was 0.14 s, and a quadratic regression takes about 26 s. The subprocess rows check only the decision,
  with run()'s 20 s timeout.
- **`ls-remote` uses `--tags --` and an exact ref compare.** The pattern matches tails (checked), and `--` keeps a
  remote name that starts with `-` from being read as an option.
- **(gate 2) A remote tag of the same name at another object gets its own status line**,
  `<remote> has a different <tag> (<short>)`, instead of "exists only in this clone". `<short>` is the first 7 hex
  digits of the remote's object name, taken from the text: the object may not exist locally, so `git rev-parse
  --short` cannot be used. Only a well-formed name (40 or 64 lowercase hex digits) is shown; anything else on that
  line counts as "could not check", so no other remote text reaches the output. The full block still follows.
- **With no remote configured, the check still runs** against the default `origin`. git treats it as a local path and
  fails at once, so the line says "could not check origin". No network is touched.
- **The progress line N2 goes to stderr**, as `running tests:` does, so a pause of up to 10 s is explained.
- **No prompts:** stdin is `/dev/null`, `GIT_TERMINAL_PROMPT=0`, and the run has its own session, so ssh cannot open
  `/dev/tty` to ask for a passphrase or a host key. (gate 2) sdlc-tidy sets no `GIT_SSH_COMMAND` / BatchMode and does
  not override `core.sshCommand`. The 10 s limit bounds whatever ssh or a credential helper does.
- **SIGINT and SIGTERM stay ignored during the check**, because the refs have already moved. The check is bounded by
  10 s.
- **The after-view prints the block too**, with "not checked (--show stays offline)", because the tag push line that
  it used to print moved into the block.
- **The block is separated by a blank line, and omitted when the remote has the tag at the same object.**
- **The drop line carries a shell comment**, `# undo stops working after this`, so it stays copy-pasteable.
- **The push refspec is always explicit** (`refs/heads/<branch>:refs/heads/<rb>`), so `push.default` and
  `remote.<r>.push` cannot change where it goes.
- **The remote-tracking ref is `refs/remotes/<remote>/<rb>`**, the default fetch refspec, as before.
- **The note now says "the push above"**, because there is only one push line above it.
- **`CLAUDE_CONFIG_DIR` is used as given**, with no `~` expansion and no absolute path, like install.sh.
  `~/.claude/bin/sdlc-tidy` stays unquoted, so the `~` still expands.
- **Prose lines print names unquoted:** headers, notes, `<status>` and the preview's "would refuse" note. They are
  not commands.
- **M30, M31 and N3 are new texts**, numbered after tidy-history's M29 and N1. A `.sdlc/test-cmd` that is a directory
  stays M11, as today.
- **The test `ENV` drops `CLAUDE_CONFIG_DIR`**, and tests that need unreadable files skip as root.
- **The README links both to this spec's "Still not caught" and to commit-ownership's "Known issues"**, which stays as
  the record (Q8).
- **The feature-slug check now also stops when `sdlc/<slug>/raw` already exists**, because that is in sdlc-tidy's
  refusal set (Q6's "full set"). Before, the run found out only at the gate-3 tidy (M9).
- **The guard is given as a full file** and written with one Write call. This is the safe way to swap a live guard.
  The orchestrator's `git checkout -- hooks/guard.py` is the fallback.
- **`.sdlc/test-cmd` is code by role**, and goes into `feat: followups-guard-tidy`.
- **The hanging-remote test takes about 10 s.** No environment variable was added to shorten the timeout, to keep the
  interface unchanged.
- **No change to install.sh, the agent files or CI** is needed: nothing new is installed, and no agent text names
  these rules.

## Open questions
None open. Answered at gate 2:
1. ssh prompts (`GIT_SSH_COMMAND="ssh -o BatchMode=yes"`): **no.** sdlc-tidy does not override `core.sshCommand`; the
   10 s limit bounds the check (R15, Non-goals).
2. A remote tag with the same name at another object: **yes, its own line**,
   `<remote> has a different <tag> (<short>)` (R15, R16, N3, E28, test `RemoteCheck.test_remote_with_a_different_tag_is_named`).
3. The over-block of `gh pr list --search new`: **accepted**, word order as for `create`/`merge`, and listed under
   over-blocking (R5, E6, "Still not caught").

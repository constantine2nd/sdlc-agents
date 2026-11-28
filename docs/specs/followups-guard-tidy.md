# Follow-ups: guard word rules, fail-closed test paths, and sdlc-tidy's printed commands
Status: approved at gate 2; Amendment 1 (review round, after 8211aeb) approved; Amendment 2 (second review, after f7e8373) approved; Amendment 3 (third review, after e9ca282) approved · Author: sdlc-spec-writer · Date: 2026-11-28

Amendment 1 (A1) is the fix round after the first reviews of 8211aeb. Amendment 2 (A2), after f7e8373, made push and
commit bare word rules again and left commit-ownership K6 open. Amendment 3 (A3), after e9ca282, comes from the third
review: sdlc-reviewer passed with one wording finding, and /code-review found more. A3 changes these things:
- the `--show` exception accepts only the installed script;
- the comment gap is described exactly;
- CR-only line endings are read as lines;
- the `docs/` exemption covers only Markdown files;
- a plain push gets a lease hint;
- a symlink limit is documented.

Changed or new items are marked (A1), (A2) or (A3). The sections "Amendment 1", "Amendment 2" and "Amendment 3" at
the end list every change.

## Summary
This branch fixes, in one pass, most of the known issues that specs 1 and 2 left open. Part A is the guard
(hooks/guard.py) with its documentation and configuration:
- Its push and commit rules no longer miss a word split by a line continuation or by `$'…'`.
- A plain `--show` run of the installed `sdlc-tidy` passes again, whatever the slug.
- `gh pr new` and `gh api … pulls` are denied.
- A broken `.sdlc/test-paths` file, or any guard error, now denies the call instead of crashing the hook (failing
  open).
- Test runs whose paths contain `push` or `commit` stay over-blocked (commit-ownership K6).

Part B is bin/sdlc-tidy:
- Its printed commands are shell-quoted.
- The push goes to the same branch name, with a pinned lease where it can be pinned.
- The printed path honours `CLAUDE_CONFIG_DIR`.
- One read-only `git ls-remote` of the push URL, at the end of a successful tidy, tells the person whether the raw tag
  exists only in this clone.
- Unreadable configuration files are refused cleanly.

One slug for the whole branch: `followups-guard-tidy`.

## Context
Sources: docs/specs/commit-ownership.md, "Known issues" (commit-ownership.md:1276-1311), and docs/specs/tidy-history.md,
"Known issues" (tidy-history.md:1126-1143). Both specs stay unchanged (the user's Q8). The README becomes the place
that describes the current limits.

**Guard, at the base 0c4a7e8** (hooks/guard.py):
- The module docstring lists rules 1-5 (guard.py:6-18). The word constants are at guard.py:29-34. `MAY_COMMIT` is at
  :35.
- `DEFAULT_TEST_PATHS` is at :38-44. `test_patterns(project)` (:56-63) reads `.sdlc/test-paths` as UTF-8 text and
  iterates its lines. Text-mode reading splits at `\n`, `\r\n` and a lone `\r`. An invalid regex or a non-UTF-8 byte
  crashes the hook, so rule 3 fails open (tidy-history K6).
- Rule 4 (:75-94) strips quotes with `command.translate(QUOTES)`, which keeps the newline after a removed backslash
  (K2) and the `$` of `$'…'` (K3).
- `show_run` (:118-139) accepts any program word that matches `SCRIPT`, a path of any folders ending in `sdlc-tidy`.
- `pushes` (:169-172) and `commits` (:175-178) are true on the word alone, unless `read_only_use` holds. They lack the
  `show_run` exception (K1).
- `main()` (:181-217) checks the Bash rules in the order 1, 2, 5, 4, then rule 3. Nothing catches an exception.
- **This guard is live for every agent on this branch.** `~/.claude/hooks/sdlc-agents` resolves to this checkout's
  `hooks/`, so an edit to hooks/guard.py applies to the next tool call of every sdlc agent.

**sdlc-tidy, at the base** (bin/sdlc-tidy):
- `test_command` (:247-261) reads `.sdlc/test-cmd` as UTF-8 text. `load_test_patterns` (:266-272) executes
  hooks/guard.py and calls `test_patterns`. `kill_group` is at :471-476, and `push_remote` (:535-541) follows git's
  push order.
- `after_view` (:544-565) prints unquoted commands, an unpinned push to the same branch name, the tag push, and a note
  when `refs/remotes/<remote>/<branch>` exists. The printed path is the fixed `~/.claude/bin/sdlc-tidy`.
- `tidy()` (:620-669) never refuses after the update-ref; summary failures go to `summary_failed` (:672-688).

**At later commits:**
- 8211aeb: the original guard text; B1-B9.
- f7e8373: the A1 guard text; C1-C5.
- e9ca282: the A2 guard text; D1-D4.
- `RemoteCheck` (tests/test_tidy.py) fakes servers with a fake ssh (`core.sshCommand`).
- `guard_show_run` (tests/test_tidy.py) loads hooks/guard.py and calls `show_run`.

**Docs and configuration:**
- README.md has these parts:
  - the "Rules that must hold are hooks" row;
  - the guard bullet in "Hooks and run log";
  - "Tidy the history", with the example summary and the paragraph after it;
  - "What it does not do yet", with the first limits bullet, the rule-4 bullet, the push/commit bullet and the
    sdlc-tidy bullet.

  The texts to replace are quoted in Design.
- PIPELINE.md: the slug rule and "Roles by path" are in "### Commits". Feature step 8 and the bug-pipeline slug loop
  follow.
- install.sh uses `CLAUDE_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"` (install.sh:9).

**Tests:** tests/test_hooks.py (`run()`, `GIT_ENV`, `GitRepo`, `GuardFunctions`, `GuardBash`, `GuardEdits`),
tests/test_tidy.py (`ENV`, `TidyRepo`, `RemoteCheck`, `Summary`, `Docs`) and tests/test_commit_ownership.py (`Readme`,
`Pipeline`, `ClashCheck`). CI runs `python -m unittest discover -s tests -v` on Python 3.12 as a non-root user.

### Conventions to follow
- Guard: rule regexes and sets are module-level constants. Deny reasons say what is denied and end with what to do.
  Each rule is listed in the module docstring.
- sdlc-tidy: refusals are `raise Refused(message, details)`, printed as `sdlc-tidy: refused: …` on stderr. Progress
  lines go to stderr with `flush=True`.
- Tests: unittest, with scripts run as subprocesses with `sys.executable` and a timeout. Test names are sentences, with
  `# Covers: R#, E#` comments. Doc checks use the whitespace-collapsed `section()`.
- Markdown: wrap near 120 characters.

## Goals / Non-goals
Goals
- K1: an agent's plain `--show` run of the installed sdlc-tidy passes whatever words the slug holds. (A3) Only the
  installed script counts, and the `--base` value may not hold the push or commit word.
- K2/K3: a backslash-newline, `$'…'` or `$"…"` inside a trigger word no longer gets past rules 1, 2, 4 and 5. (A1) A
  backslash at the end of a comment does not glue the next line's first word onto the comment. (A3) That is all A1
  claims: a word split by a real continuation right after such a comment is still missed ("Still not caught").
- K5 (commit-ownership): rule 1 denies `gh pr new` and every `gh api … pulls` call.
- K8 (A3): Markdown files under the top-level `docs/` folder, other than `docs/specs/`, are not default test paths;
  other files there still are. The guard and sdlc-tidy agree.
- K9: the pipeline's slug checks test every ref that sdlc-tidy's tag check refuses.
- K10: the timing test measures the decision functions in-process.
- Fail closed: an unusable `.sdlc/test-paths` file denies every implementer edit and refuses in sdlc-tidy. Any other
  guard error denies the sdlc agent's call.
- sdlc-tidy:
  - every printed command is shell-quoted;
  - the push goes to the same branch name, with the lease pinned to its remote-tracking commit;
  - (A3) when no remote-tracking ref can exist, a note gives the push with a lease pinned to the raw commit;
  - the printed path honours `CLAUDE_CONFIG_DIR`;
  - an unreadable, non-regular or non-UTF-8 `.sdlc/test-cmd` is a refusal;
  - one read-only `git ls-remote` of the push URL tells the person whether the raw tag is only in this clone.
- This repo gets `.sdlc/test-cmd`.

Non-goals (do not build these)
- (A2) No fix for commit-ownership K6. The push and commit rules are bare word rules, so a test run whose path or
  argument holds `push` or `commit` stays denied.
- (A1, A3) No comment-aware parsing. A word split by a real continuation right after a comment that ends in a
  backslash stays a known issue for a later branch.
- No brace-expansion handling (K4), no `$'\x…'` decoding, and no handling of `${X}`, aliases, scripts or other
  run-time words.
- No fix for K7: sdlc-api-contract commit messages that mention pull stay denied by rule 4.
- No change to `read_only_use`, rule 4's trigger words, `MAY_COMMIT`, any deny reason, the order of the rules, or
  rule 2 reading the branch from the payload's `cwd`.
- (A3) No symlink resolution in rule 3 (documented).
- No guard rule for `gh api graphql`, `gh repo sync`, `gh pr reopen`, or `gh api` writes to other endpoints
  (documented).
- No network access in `--show`, in a refusal, or in a "nothing to tidy" run. No fetch and no push from sdlc-tidy. No
  `GIT_SSH_COMMAND`, no override of `core.sshCommand`, and credential helpers and `SSH_ASKPASS` stay untouched.
- No new sdlc-tidy flag or environment variable, and no `.sdlc/test-paths` for this repo.
- No change to install.sh, the agent files, .github/workflows/test.yml, docs/specs/commit-ownership.md or
  docs/specs/tidy-history.md.

## Requirements

### Part A: the guard, its docs and configuration
R1. hooks/guard.py must have `normalise(command)`. It makes three passes, in this order:
    1. Remove each backslash-newline whose backslash is not itself escaped. In a run of k backslashes directly before
       a newline, if k is odd, the last backslash and the newline are removed, and the other k-1 stay. If k is even,
       nothing is removed.
    2. Delete each `$` directly before `'` or `"`.
    3. Remove every `'`, `"` and `\`.

    For example: `"git com\\\nmit"` → `"git commit"`; `"echo a\\\\\ngit push"` → `"echo a\ngit push"`;
    `"echo a\\\\\\\ngit push"` → `"echo agit push"`; `"git com$'m'it"` → `"git commit"`; `'git com$"m"it'` →
    `"git commit"` (Python literals).
R2. (A1, A2, A3) Rules 1, 2, 4 and 5 must read two texts, `word_texts(command)`:
    - `normalise(command)`;
    - `command.translate(QUOTES)`, which keeps every newline.

    Each word check counts a hit in either text: the push and commit words, rule 4's substrings and
    `git_then_pull`, and both gh patterns. A multi-word pattern (`after`, `git_then_pull`) must match within one
    text. `read_only_use(command)` and `show_run(command)` still read the raw command.

    (A3) What this gives, exactly: a backslash at the end of a comment cannot glue the next line's first word onto
    the comment, so `echo hi # x\` + newline + `git push` is denied. It does not catch a trigger word that is itself
    split by a real continuation right after such a comment, at the start of a line or as an array element. Those
    stay a documented gap (E34).
R3. (A2) The word `push` (rule 1) and the word `commit` (rules 2 and 5) count on their own, in either text, as on main.
    A word is a match with no ASCII letter, digit or underscore right before or after it, and the match is
    case-sensitive. No other word or character is needed. Commit-ownership K6 is not fixed.
R4. (K1, A3) The `--show` exception.
    - `show_run(command)` holds only for one plain `--show` run whose program word, the first word, is exactly one
      of these strings:
      - `sdlc-tidy`;
      - `~/.claude/bin/sdlc-tidy`;
      - `os.path.join(os.path.expanduser("~"), ".claude", "bin", "sdlc-tidy")`;
      - when `CLAUDE_CONFIG_DIR` is set and not empty in the guard's environment,
        `os.path.join(os.path.abspath(os.path.expanduser(CLAUDE_CONFIG_DIR)), "bin", "sdlc-tidy")`.
    - The set is computed at each call (`show_scripts()`), and the comparison is an exact string comparison. Any other
      path ending in `sdlc-tidy` (`./x/sdlc-tidy`, `bin/sdlc-tidy`, `/tmp/push/sdlc-tidy`) is not a `--show` run.
    - The rest of the grammar is unchanged: the characters `A-Z a-z 0-9 . _ / ~ ^ @ -` and spaces, one slug,
      `--show` once, and optionally `--allow-mixed` once and `--base <ref>` once.
    - `pushes(command)` is false when `read_only_use(command)` is true, or when `show_run(command)` is true and the
      `--base` value, if given, has no push word. `commits(command)` works the same way with the commit word.
    - Rule 4 keeps `show_run` as its exception.
R5. (K5, A2) Rule 1 also applies when either text has the word `gh`, later `pr`, later `new` (as for `create` and
    `merge`), or the word `gh`, later `api`, later `pulls` (any method, GET included). Word order, not adjacency, is
    intended; the over-block of reads such as `gh pr list --search new` is accepted.
R6. The deny reasons, the order of the Bash rules (1, 2, 5, 4) and who is governed must stay as they are today.
R7. (K8, Q5, A3) With no usable custom file, `test_patterns(project)` must return the five default patterns, each
    wrapped so that it never matches a path that:
    - starts with `docs/`;
    - is not under `docs/specs/`;
    - and ends in `.md`.

    So `docs/testing/test-strategy.md` is not a test path, while `docs/tests/test_a.py`, `docs/a.test.js` and
    `docs/specs/x.md` are. Patterns from `.sdlc/test-paths` are used as written. sdlc-tidy's role sorting changes
    the same way.
R8. (Q3a, A1, A3) `test_patterns(project)` must raise `BadTestPaths` when `<project>/.sdlc/test-paths` exists
    (`os.path.lexists`) but cannot be used. `str(e)` must be exactly:
    - `.sdlc/test-paths is not a regular file`;
    - `.sdlc/test-paths cannot be read (<strerror>)`;
    - `.sdlc/test-paths line <n> is not valid UTF-8`;
    - `.sdlc/test-paths line <n> is not a valid regular expression (<re.error text>)`.

    A leading UTF-8 byte-order mark is removed first. (A3) Then the bytes are split with `bytes.splitlines()`, which
    splits at `\n`, `\r\n` and a lone `\r`, as the base's text-mode reading did. `<n>` is 1-based in that split.
    Blank lines and `#` lines are skipped. A file with no pattern line gives the defaults.
R9. (Q3a) For sdlc-implementer, an Edit, Write, MultiEdit or NotebookEdit call must be denied, whatever the path,
    while `test_patterns` raises `BadTestPaths`. The reason is exactly:
    `sdlc-implementer may not edit any file: <str(e)>. The guard cannot tell test files from code until it is fixed. Stop and report.`
R10. (Q3b) Once the input is a JSON object whose `agent_type` is a string starting with `sdlc-`, any `Exception` while
    checking the call must deny it. The reason is exactly:
    `guard error (<ExceptionType>: <message>): <agent>'s call is denied because the guard could not check it. Stop and report.`
    Input that is not JSON, JSON that is not an object, or an `agent_type` that is missing, not a string or not an
    sdlc agent gives no decision. The guard always exits 0.
R11. (K10) Each of L1-L7 ("Timing rows") must take less than 1.0 s for `pushes`, `commits` and `rule4_violation`
    together, measured in-process, with the listed results. As a subprocess with the default 20 s timeout, L1, L3, L4
    and L7 give the listed decisions.
R12. (A1, A2, A3) README.md must contain the texts in Design, "README.md, Part A":
    - the guard bullet;
    - the "Rules that must hold are hooks" row;
    - the first limits bullet (Bash writes, symlinks, `.sdlc/test-paths`);
    - the rule-4 bullet (the `--show` exception);
    - the push/commit bullet;
    - the sdlc-tidy bullet.
R13. (A3) PIPELINE.md must contain the texts in Design, "PIPELINE.md":
    - the slug rule with CLASH_CHECK, exactly once and inside "### Commits";
    - the stop on `refs/tags/sdlc`;
    - the bug-pipeline loop;
    - the A3 roles text (only Markdown under `docs/` is exempt);
    - feature step 8, every line of it at most 120 characters.

    Run with `<slug>` replaced, CLASH_CHECK prints a ref exactly when sdlc-tidy would refuse that slug with M9 or M29.
R14. The repo must have `.sdlc/test-cmd` whose only line is `python3 -m unittest discover -s tests`.

### Part B: sdlc-tidy
R15. (Q2, A1, A2) After a successful tidy only, sdlc-tidy runs exactly one network command:
    `git -C <top> --no-pager -c log.showSignature=false -c color.ui=never ls-remote --tags -- <url> refs/tags/<tag>`.
    - `<url>` is the first line of `git remote get-url --push -- <remote>`.
    - If that fails and `<remote>` looks like a URL or path (`looks_like_url`), `<url>` is `<remote>` itself.
    - Otherwise the state is unknown, and `ls-remote` is not run.

    The run has stdin from `/dev/null`, stderr discarded, `GIT_TERMINAL_PROMPT=0` and its own session. It is limited
    to 10 s, after which its process group is killed, and it never refuses, warns or changes the exit code. The
    progress line `sdlc-tidy: checking whether <remote> has <tag>` comes first, on stderr. The states are:
    - on the remote: the same object;
    - different on the remote: another, well-formed object name;
    - local only: exit 0 and no exact ref line;
    - unknown: no URL, a non-zero exit, a timeout, an `OSError`, or a malformed object name.

    `--show`, refusals, interrupts and "nothing to tidy" never run it.
R16. (Q2, A1) After the push line and its notes, the summary and the after-view print a blank line and the raw-tag
    block (`raw tag:`, `keep it:`, `drop it:`, `view trail:`), unless the tag is on the remote. `<status>` is one of:
    - `<tag> exists only in this clone`;
    - `<remote> has a different <tag> (<short>)`;
    - `could not check <remote>; <tag> may exist only in this clone`;
    - `not checked (--show stays offline); <tag> may exist only in this clone`.

    For "different on the remote", the `keep it:` line is replaced by
    `  warning:       <remote> already has a different <tag>: keep this trail under another tag name, or delete that tag on <remote> yourself`.
R17. (tidy-history K2) Every name and ref in a printed command is shell-quoted with `shlex.quote`, one word per
    argument. `~/.claude/bin/sdlc-tidy` stays unquoted. Prose (headers, notes, warnings, `<status>`, the fold map)
    stays unquoted, except the command inside note N6, which is quoted like any printed command.
R18. (K4, Q7, A1, A2, A3) The push line always goes to the same branch name on the push remote.
    - The push line:
      - if `refs/remotes/<remote>/<branch>` exists, with full sha `<sha>`:
        `  push (yours):  git push --force-with-lease=refs/heads/<branch>:<sha> <remote> refs/heads/<branch>:refs/heads/<branch>`
      - otherwise: `  push (yours):  git push <remote> refs/heads/<branch>:refs/heads/<branch>`
    - A URL-like push remote never gets a lease or note N5.
    - The notes, in this order, each only when it applies:
      1. N5 (summary and after-view): when `branch.<branch>.remote` equals the push remote and `branch.<branch>.merge`
         names another branch `<other>`:
         `  note: <branch> tracks <remote>/<other>; the push above goes to <remote>/<branch> instead`.
         `<other>` is `merge` without `refs/heads/`, or a short `merge` with no `refs/` prefix. A value under another
         `refs/` folder, an empty name, or the branch's own name gives no N5.
      2. In tidy mode only, when the lease is printed:
         `  note: <remote>/<branch> still has the raw history; the push above replaces it`.
      3. (A3) N6 (summary and after-view): when the push is plain and no remote-tracking ref can exist for it. That
         means the push remote looks like a URL or path, or the remote is configured (`remote.<remote>.url` is set)
         and none of its `remote.<remote>.fetch` values, without a leading `+`, is exactly
         `refs/heads/*:refs/remotes/<remote>/*`:
         `  note: <remote> may still have the raw history; if the push above is refused, use git push <q(--force-with-lease=refs/heads/<branch>:<raw>)> <q(remote)> <q(refs/heads/<branch>:refs/heads/<branch>)>`
         where `<raw>` is the full sha of `refs/tags/<tag>`.

    A remote that is not configured at all, or one with the standard fetch refspec but no tracking ref yet, gets no
    N6. The branch is never `main` or `master` (M5). As a second guard, the push line would be replaced by
    `  note: no push line: sdlc-tidy prints no push to <remote>/<branch>`.
R19. (K5, Q9, A1, A2) The printed sdlc-tidy path is
    `shlex.quote(os.path.join(os.path.abspath(os.path.expanduser(CLAUDE_CONFIG_DIR)), "bin", "sdlc-tidy"))` when
    `CLAUDE_CONFIG_DIR` is set and not empty, else `~/.claude/bin/sdlc-tidy`. (A3) Every printed path that needs no
    quoting is accepted by the guard's `show_run` when the guard runs with the same `CLAUDE_CONFIG_DIR`, `HOME` and
    current folder.
R20. (K3, A1) M30 `cannot read .sdlc/test-cmd (<reason>); fix it, or pass --test-cmd "<command>" or --no-tests`,
    where `<reason>` is `not a regular file`, the strerror, or `not valid UTF-8`. A leading BOM is removed. The file
    is not looked at with `--test-cmd`, `--no-tests` or `--show`. M11 covers a missing file, or one with no command
    line.
R21. (K3/K6) When the test paths are loaded, a `BadTestPaths` refuses with M31 `<str(e)>; fix it first`, before any
    change.
R22. (A1, A2) README.md's "Tidy the history" section must contain the texts in Design, "README.md, Part B".
R23. (A1, A2) Tests: no network, no global git identity or config. Remotes are local bare repositories. Fake servers
    are a fake ssh set as the repo-local `core.sshCommand`. test_tidy.py's `ENV` drops `CLAUDE_CONFIG_DIR`, and (A3)
    so does test_hooks.py's `GIT_ENV`. Unreadable-file cases skip as root.

## Design

### Files
| File | Change |
|---|---|
| `hooks/guard.py` | (A3) Replaced as a whole by the A3 text below. |
| `bin/sdlc-tidy` | B1-B9, C1-C5, D1-D4, and (A3) E1-E2 below. |
| `.sdlc/test-cmd` | One line (R14). In place. |
| `PIPELINE.md` | (A3) The roles bullet. |
| `README.md` | (A3) The guard bullet, the first limits bullet, the rule-4 bullet and the push/commit bullet. |
| `tests/test_hooks.py`, `tests/test_tidy.py`, `tests/test_commit_ownership.py` | (A3) See "Amendment 3, test details". |

### hooks/guard.py, full text (A3)
This is the A3 text. Write it in **one Write call** (I1). Compared with e9ca282 (the A2 text) it changes:
- the docstring;
- `SCRIPT`, which is removed;
- `NOT_UNDER_DOCS`, which becomes `NOT_DOCS_MARKDOWN`;
- the `splitlines` split in `test_patterns`;
- `show_run`, which is split into `show_scripts`, `show_parts`, `show_run` and `show_excepts`;
- `pushes` and `commits`, which use `show_excepts`.

The spec writer did not run this text.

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
  plain --show run whose --base value does not hold the word. They parse no git options.
  A --show run counts only with the installed script as its program: sdlc-tidy, ~/.claude/bin/sdlc-tidy,
  $HOME/.claude/bin/sdlc-tidy, or $CLAUDE_CONFIG_DIR/bin/sdlc-tidy.
  Fail closed: an unusable .sdlc/test-paths denies every sdlc-implementer edit, and any other error while checking
  an sdlc agent's call denies that call.

Test paths: the defaults below, or one regular expression per line in <project>/.sdlc/test-paths (# for comments).
The defaults never match a Markdown (.md) file under the top-level docs/ folder, other than docs/specs/.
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
NOT_DOCS_MARKDOWN = r"^(?!docs/(?!specs/)(?s:.*)\.md\Z)(?s:.*?)"  # the defaults skip docs/**/*.md, except docs/specs/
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
        for number, raw in enumerate(data.splitlines(), 1):  # \n, \r\n and a lone \r, as text mode did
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
    return [re.compile(NOT_DOCS_MARKDOWN + f"(?:{p})") for p in DEFAULT_TEST_PATHS]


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


def show_scripts():
    """A3: the program words a --show run may use, compared as exact strings. Read at each call, so the guard
    follows the HOME and CLAUDE_CONFIG_DIR it runs with, as sdlc-tidy's printed path does."""
    scripts = {"sdlc-tidy", "~/.claude/bin/sdlc-tidy",
               os.path.join(os.path.expanduser("~"), ".claude", "bin", "sdlc-tidy")}
    config = os.environ.get("CLAUDE_CONFIG_DIR")
    if config:
        scripts.add(os.path.join(os.path.abspath(os.path.expanduser(config)), "bin", "sdlc-tidy"))
    return scripts


def show_parts(command):
    """Exception (b): exactly one plain `sdlc-tidy <slug> --show` run of the installed script, optional --base <ref>
    and --allow-mixed. Returns (slug, base), with base "" when no --base is given, or None."""
    command = command.strip()
    if not SHOW_CHARS.fullmatch(command):
        return None
    words = command.split()
    if words[0] not in show_scripts():
        return None
    slug, base, seen, rest, i = None, "", [], words[1:], 0
    while i < len(rest):
        word = rest[i]
        if word in ("--show", "--allow-mixed") and word not in seen:
            seen.append(word)
        elif word == "--base" and word not in seen and i + 1 < len(rest) and NAME.fullmatch(rest[i + 1]):
            seen.append(word)
            base = rest[i + 1]
            i += 1
        elif slug is None and NAME.fullmatch(word):
            slug = word
        else:
            return None
        i += 1
    return (slug, base) if slug is not None and "--show" in seen else None


def show_run(command):
    """Rule 4's exception (b): a plain --show run of the installed script."""
    return show_parts(command) is not None


def show_excepts(command, word):
    """A3: the --show exception for rules 1, 2 and 5: a plain --show run whose --base value does not hold the word."""
    parts = show_parts(command)
    return parts is not None and not word.search(parts[1])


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
    return bool(hit) and not (read_only_use(command) or show_excepts(command, PUSH_WORD))


def commits(command):
    """Rules 2 and 5: the word commit in either text, unless plain read-only or an allowed --show run."""
    hit = any(COMMIT_WORD.search(t) for t in word_texts(command))
    return bool(hit) and not (read_only_use(command) or show_excepts(command, COMMIT_WORD))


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
- **Linear time.** `normalise` makes one pass; `word_texts` gives two texts; each regex is a fixed word with
  lookarounds, or a path pattern applied to short paths; `after` runs one search per word.
- **Why bare words (A2).** A git/gh condition cannot be complete: case variants, a symlinked git, and interpreter
  forms got past it. The word itself is denied, as on main.
- **(A3) Why exact `--show` programs.** Any path ending in `sdlc-tidy` could be a script the agent wrote. A2 trusted
  it for rules 1, 2 and 5, and the base already trusted it for rule 4. A3 accepts only the installed names. A file on
  the `PATH` called `sdlc-tidy`, or one written over the installed script, is still trusted (documented). The
  `--base` check stops a `--show` run from carrying a push or commit word outside the slug.
- **(A3) The comment gap, exactly.** In bash, a backslash at the end of a comment does not continue the line. The
  second text keeps the newline, so the next line's first word stays a word. But when the trigger word itself is split
  by a real continuation right after such a comment, neither text has it whole:
  - the normalised text glues its first part onto the comment;
  - the second text keeps both newlines.

  This holds for a line start (`git pu\` + newline + `ll`, `gh pr cre\` + newline + `ate`) and for an array element
  (`pu\` + newline + `sh`). Main misses these too. A comment-aware third text would close the gap; that is a later
  branch.
- **(A3) `NOT_DOCS_MARKDOWN`.** The lookahead is checked once, at the start of the path: `docs/`, then not `specs/`,
  then anything up to `.md` at the very end. Only such paths are excluded. A `^` inside a default pattern still
  matches only at position 0.
- **(A3) `splitlines`** on bytes splits at `\n`, `\r\n` and `\r` only, which is the base's line splitting.
- **Fail closed (R9, R10).** `deny()` raises `SystemExit`, which `except Exception` does not catch. "Not a regular
  file" is checked before `open`.

### Guard decisions (A3)
The rows were reasoned from the A3 text, not run. Checks: `pushes` → "rule 1"; else `commits` → "rule 5" (rule 2 on
main); else `rule4_violation` → "rule 4"; else none. A feature-branch repo is assumed, and sdlc-api-contract gets no
decision for rule-5 rows there. `HOME` is `/home/u` and `CLAUDE_CONFIG_DIR` is unset unless a row says otherwise.

| Command | Decision |
|---|---|
| `git com\` + newline + `mit -m x`, `git com$'m'it -m x`, `git com$"m"it -m x`, `git co''mmit -m x`, `git-commit -m x`, `/usr/lib/git-core/git-commit -m x`, `commit \| xargs git`, `pytest tests/commit/ -k $K`, `git commit-graph write`, `sdlc-tidy git-commit --show; git commit -m x`, `x\` + newline + `commit`, `echo hi # x\` + newline + `git commit -m y`, `g?t commit -m x`, `python3 -c "import os; os.system('gi'+'t commit -m x')"`, `pytest tests/commit/*`, `hg commit -m x`, `svn commit`, `pre-commit run`, the E33 commit rows; (A3) `./commit/sdlc-tidy x --show`, `sdlc-tidy x --show --base commit` | rule 5 |
| `git pu\` + newline + `sh`, `g\` + newline + `it push`, `echo a\\` + newline + `git push`, `echo a\` + newline + `git push`, `echo a\\\` + newline + `git push`, `git pu$'s'h`, `$'git' push`, `echo push \| xargs git`, `$G push`, `` `echo git` push ``, `/usr/lib/git-core/git-push`, `git stash push -m wip`, `echo hi # x\` + newline + `git push`, `# x\` + newline + `git pu\` + newline + `sh`, the E30 rows, `gh pr new --fill`, `gh -R o/r pr new`, the `gh api … pulls` rows, `gh pr list --search new`, `~/.claude/bin/sdlc-tidy git-push`, `~/.claude/bin/sdlc-tidy git-push --show $(x)`, the K6 over-blocks (E7, E31), `curl https://github.com/o/r/push`, the E33 push rows; (A3) `/tmp/push/sdlc-tidy x --show`, `sdlc-tidy x --show --base push`, `/home/u/git/x/bin/sdlc-tidy push-fix --show`, `/home/u/git/x/bin/sdlc-tidy push-fix --show --allow-mixed --base origin/main` | rule 1 |
| `git reb\` + newline + `ase main`, `sdlc-ti\` + newline + `dy x`, `git pu\` + newline + `ll`, `git reba$'s'e`, `sdlc-tid$'y' x`, `echo hi # x\` + newline + `git pull`; (A3) `./x/sdlc-tidy x --show`, `bin/sdlc-tidy x --show --allow-mixed --base origin/main`, `/home/u/.config/claude/bin/sdlc-tidy x --show` (no `CLAUDE_CONFIG_DIR`) | rule 4 |
| `pytest tests/test_commit.py`, `python3 -m unittest tests.test_commit_ownership`, `ls tests/push/*`, `gh api repos/o/r/issues`, `gh pr view 3`, `gh pr list`, `echo gh api repos/o/r/pulls`, `grep -n 'gh pr new' README.md`, `echo git push`, `grep -n 'git commit' README.md`, `git log --grep commit`, `pushd /tmp`, `git status`; show runs: `sdlc-tidy x --show`, `sdlc-tidy --show x`, `~/.claude/bin/sdlc-tidy x --show`, `~/.claude/bin/sdlc-tidy x --show --base main`, `~/.claude/bin/sdlc-tidy commit-ownership --show`, `~/.claude/bin/sdlc-tidy push-fix --show --allow-mixed --base origin/main`, `sdlc-tidy git-commit --show --base main`, `/home/u/.claude/bin/sdlc-tidy tidy-history --show`, `/home/u/.config/claude/bin/sdlc-tidy x --show` (with `CLAUDE_CONFIG_DIR=/home/u/.config/claude`), `/home/u/cfg/bin/sdlc-tidy x --show` (with `CLAUDE_CONFIG_DIR=~/cfg`); (A3, documented gaps, E34) the four E34 rows | none |

`sdlc-tidy x --show --base commit` gives no decision for sdlc-api-contract on a feature branch, because rule 4 still
accepts the `--show` run. On main it gives rule 2.

### Timing rows (R11)
| Row | Command | Expected (`pushes`, `commits`, `rule4_violation`) |
|---|---|---|
| L1 | `"git" + " --git-dir=v" * 20000 + " status"` | (False, False, False) |
| L2 | `"git" + " --git-dir=v" * 40 + " x"` | (False, False, False) |
| L3 | `"git" + " --git-dir=v" * 20000 + " commit"` | (False, True, False) |
| L4 | `"git com" + "\\\n" * 50000 + "mit"` | (False, True, False) |
| L5 | `"\\" * 100001 + "\n" + "git status"` | (False, False, False) |
| L6 | `"git status " + "$'" * 50000` | (False, False, False) |
| L7 | `"git " + "\\'" * 50000 + " push"` | (True, False, False) |

On the original text the slowest row took 0.14 s, against 26.3 s for the pre-A3 quadratic trigger. As a subprocess
(`timeout=20`): L1 gives no decision, L3 and L4 give `COMMIT_REASON`, and L7 gives `PUSH_REASON`.

### bin/sdlc-tidy edits
B1-B9 (original), C1-C5 (A1) and D1-D4 (A2) are in place at e9ca282. A3 adds E1-E2 ("Amendment 3"). The summary,
from the see-again line on:
```
  see it again:  git log --graph --oneline --boundary <base>..refs/heads/<branch> <base>..refs/tags/<tag> --
                 <tidy-path> <slug> --show[ --base <ref>][ --allow-mixed]
  undo:          git reset --hard refs/tags/<tag>
  push (yours):  git push [--force-with-lease=refs/heads/<branch>:<sha> ]<remote> refs/heads/<branch>:refs/heads/<branch>
  note: <branch> tracks <remote>/<other>; the push above goes to <remote>/<branch> instead
  note: <remote>/<branch> still has the raw history; the push above replaces it
  note: <remote> may still have the raw history; if the push above is refused, use git push --force-with-lease=refs/heads/<branch>:<raw> <remote> refs/heads/<branch>:refs/heads/<branch>

  raw tag:       <status>
  keep it:       git push <remote> refs/tags/<tag>        (or the N4 warning)
  drop it:       git tag -d <tag>  # undo stops working after this
  view trail:    git log --oneline <base>..refs/tags/<tag> --
```
Each note appears only when R18 says. The raw-history note needs the lease, and N6 needs no lease, so at most one of
the two is printed.

Message and line IDs:

| ID | Text | Key phrase |
|---|---|---|
| M30 | `cannot read .sdlc/test-cmd (<reason>); fix it, or pass --test-cmd "<command>" or --no-tests` | `cannot read .sdlc/test-cmd` |
| M31 | `<str(BadTestPaths)>; fix it first` | `.sdlc/test-paths` |
| N2 | `sdlc-tidy: checking whether <remote> has <tag>` (stderr) | `checking whether` |
| N3 | `<remote> has a different <tag> (<short>)` | `has a different` |
| N4 | `  warning:       <remote> already has a different <tag>: keep this trail under another tag name, or delete that tag on <remote> yourself` | `already has a different` |
| N5 | `  note: <branch> tracks <remote>/<other>; the push above goes to <remote>/<branch> instead` | `tracks` |
| N6 | (A3) `  note: <remote> may still have the raw history; if the push above is refused, use git push <q(--force-with-lease=refs/heads/<branch>:<raw>)> <q(remote)> <q(refs/heads/<branch>:refs/heads/<branch>)>` | `may still have the raw history` |

### PIPELINE.md (R13)
CLASH_CHECK, exactly this text, on one line:
```
git for-each-ref --format='%(refname)' refs/tags/sdlc | awk -v c='<slug>' '$0 == "refs/tags/sdlc" || $0 == "refs/tags/sdlc/" c || $0 == "refs/tags/sdlc/" c "/raw" || index($0, "refs/tags/sdlc/" c "/raw/") == 1'
```
The slug rule, the bug-pipeline loop and feature step 8 are in place at e9ca282. (A3) The "Roles by path" bullet
becomes:
```
- **Roles by path**, as sdlc-tidy sorts them (paths from the repository root; the first match wins): spec, under
  `docs/specs/`; tests, a match for a pattern in the project's `.sdlc/test-paths` (used as written) or, without that
  file, the guard's default test paths (`DEFAULT_TEST_PATHS` in `~/.claude/hooks/sdlc-agents/guard.py`: test folders,
  `*.test.*`, `test_*.py`, `*_test.go`, `*Test.java`, …; never a Markdown (`.md`) file under the top-level `docs/`
  folder other than `docs/specs/`, so `docs/testing/test-strategy.md` is docs); docs, a file name starting with
  `README` or `CHANGELOG` in any folder, or a path under the top-level `docs/` folder; code, everything else, other
  `*.md` files included.
```

### README.md, Part A (R12)
1. (A3) The guard bullet becomes:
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
  plain `--show` run of the installed script. Over-blocking is on purpose: `git stash push`, `git commit-graph`, a
  commit message that mentions push, rebase or sdlc-tidy, and a test run whose path or argument holds the word `push`
  or `commit` (`go test ./internal/push/...`) are denied too. It denies the implementer any edit to test files or
  `docs/specs/`. Test paths have sensible defaults (test folders, `*.test.*`, `*_test.go`, `*Test.java`, …), which
  never match a Markdown (`.md`) file under the top-level `docs/` folder other than `docs/specs/`, so the implementer
  may edit `docs/testing/*.md`; a project can list its own regular expressions in `.sdlc/test-paths`, used as
  written (a leading UTF-8 byte-order mark is ignored). The guard fails closed: if `.sdlc/test-paths` cannot be used
  (an invalid regular expression, not UTF-8, unreadable, or not a file), every edit by the implementer is denied,
  with the file and line in the reason, and any other error while checking an sdlc agent's call denies it as a
  "guard error".
```
2. The "Rules that must hold are hooks" row ends with `It fails closed: a call it cannot check is denied.`
   (in place).
3. (A3) The first limits bullet becomes:
```
- The guard sees tool calls, not intent: an agent could still change a test through a shell command (`sed -i`) instead
  of the Edit tool, because rule 3 covers only the edit tools, not writes through Bash. Rule 3 also compares paths as
  written, without resolving symlinks, so an edit through a symlink (`docs/t` pointing at `../tests`) is not seen as
  a test edit. `.sdlc/test-paths` itself is not a test path, so the implementer may edit it. The reviewer's check and
  the person at the gate are the second line.
```
4. (A3) The rule-4 bullet (it starts `- The rule that denies `rebase`, `pull` and `sdlc-tidy``) becomes:
```
- The rule that denies `rebase`, `pull` and `sdlc-tidy` is a word match, not a shell parser, so it can be got around: a
  word built at run time (`${A}base`, `printf … | sh`), a script or git alias that rebases without naming it, or a
  glob that drops a letter. The `--show` exception accepts only `sdlc-tidy`, `~/.claude/bin/sdlc-tidy`,
  `$HOME/.claude/bin/sdlc-tidy` and `$CLAUDE_CONFIG_DIR/bin/sdlc-tidy`, and trusts whatever file is there, so a file
  the agent put on the `PATH` or over the installed script as `sdlc-tidy` still runs. The reviewer and the person at
  the gate are the second line here too.
```
5. (A3) The push/commit bullet becomes:
```
- The rules for `push` and `commit` are word matches of the same kind as the rule above, with the same limits: a
  word built at run time, an alias (`git ci`) or a script that commits or pushes without naming it, and commands
  that make commits under another name (`git merge`, `cherry-pick`, `revert`, `am`) are not caught. Also not caught,
  because the word is not whole in the command text: brace expansion inside the word (`git co{m,}mit`), and `$'\x…'`
  escapes or `${X}` inside it. A backslash-newline or `$'…'`/`$"…"` inside the word is caught: the guard removes
  line continuations and a `$` before a quote before it looks for words, and it also reads the text with every
  newline kept, so a backslash that ends a comment does not glue the next line's first word onto the comment. Still
  missed: a word split by a real continuation right after such a comment, at the start of a line or as an array
  element (a `# x\` line, then `git pu\` and `ll` on the next two lines). Rule 1 catches `gh pr new` and every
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
6. The sdlc-tidy bullet (credential dialogs, quoted path) is in place, unchanged.

### README.md, Part B (R22)
The refusal sentence, the example summary and the paragraph after it are as at e9ca282 (the A2 text: "same branch
name", "(with `~` expanded and made absolute)", "A push remote given as a URL or a path is asked directly", "no
network command except one read-only `git ls-remote` at the end of a successful tidy"). A3 does not change them.

### Still not caught
- Commit-ownership K6: a command with the word `push` or `commit` that is not a plain read-only command or `--show`
  run is denied, whether or not it runs git (`go test ./internal/push/...`, `pytest tests/push/`, `pre-commit run`,
  `docker push`, `make push`). A path where the word touches an underscore (`tests/test_commit.py`) passes.
- (A3, corrected) The comment gap, a known issue for a later branch. A trigger word split by a real continuation right
  after a comment that ends in a backslash is missed. The comment may sit at the start of a line or before an array
  element, and main misses these too:
  - `echo hi #x\` + newline + `gh pr cre\` + newline + `ate --fill`;
  - `echo hi #x\` + newline + `gh api repos/o/r/pu\` + newline + `lls -f t=x`;
  - `echo hi #x\` + newline + `git pu\` + newline + `ll`;
  - `a=(` + newline + `# c\` + newline + `pu\` + newline + `sh` + newline + `)` + newline + `git "${a[@]}"`.

  What is caught: `echo hi # x\` + newline + `git push`, and the same with commit or pull. Also caught:
  `# x\` + newline + `g\` + newline + `it push`, and `# x\` + newline + `git pu\` + newline + `sh`, where the split
  word is not the comment's neighbour.
- Brace expansion inside a word (K4), `$'\x…'` escapes, `${X}`, words built entirely at run time (`'com'+'mit'`),
  aliases, and scripts or Makefile targets that commit or push without naming it.
- Commands that make commits under another name (`git merge`, `cherry-pick`, `revert`, `am`, `stash`).
- `gh api graphql`, `gh repo sync`, `gh pr reopen`, and `gh api -X POST`/`PATCH` (or `-f`/`-F`) calls to other
  endpoints.
- (A3) The `--show` exception trusts whatever file is at an accepted name: one on the `PATH` called `sdlc-tidy`, or a
  file written over the installed script.
- Rule 3 covers only the edit tools, not writes through Bash. (A3) It compares paths as written, without resolving
  symlinks (`docs/t` → `../tests`). `.sdlc/test-paths` is not a test path.
- sdlc-tidy's check leaves credential helpers and `SSH_ASKPASS` alone. A printed sdlc-tidy path that needs quoting
  does not pass the `--show` exception.
- Over-blocking: K6 (above), `git stash push`, `git commit-graph`, commit messages that mention push,
  `gh pr list --search new`, sdlc-api-contract commit messages that mention pull (K7), and (A3) a `--show` run whose
  `--base` value holds push or commit.
- Rule 2 reads the branch from the payload's `cwd`, not from a `-C` path.

## Edge cases
E1. (A1, A2) Backslashes before a newline: `echo a\\` + newline + `git push`, `echo a\` + newline + `git push` and
    `echo a\\\` + newline + `git push` → rule 1; `x\` + newline + `commit` → rule 5.
E2. Quote forms inside a word: `git com$'m'it -m x`, `git com$"m"it -m x`, `git co''mmit -m x` → rule 5;
    `git pu$'s'h`, `$'git' push` → rule 1; `git reba$'s'e`, `sdlc-tid$'y' x` → rule 4.
E3. (A2) Words in paths: `/usr/lib/git-core/git-push`, `cd /home/u/git/app && pytest tests/push`,
    `pytest --rootdir=.git tests/push`, `curl https://github.com/o/r/push` → rule 1;
    `/usr/lib/git-core/git-commit -m x`, `git-commit -m x` → rule 5.
E4. `echo push | xargs git` → rule 1; `commit | xargs git` → rule 5.
E5. (A2) `$G push`, `G=git; $G push`, `` `echo git` push ``, `go test ./internal/push/... $X`, ``pytest tests/push/ `x` ``
    → rule 1; `pytest tests/commit/ -k $K` → rule 5.
E6. `pytest tests/push/ && git status`, `push.sh; gh pr view 1`, `git stash push -m wip`, `gh pr list --search new` →
    rule 1; `git commit-graph write` → rule 5.
E7. (A2) K6 over-blocks:
    - `go test ./internal/push/...`, `pytest tests/push/`, `npm run push`, `make push`, `docker push img` → rule 1;
    - `hg commit -m x`, `svn commit`, `pre-commit run` → rule 5, and no decision for sdlc-api-contract;
    - on main: `pytest tests/commit/`, `hg commit -m x`, `pre-commit run` → rule 2;
    - `pytest tests/test_commit.py` and `python3 -m unittest tests.test_commit_ownership` → no decision.
E8. (A3) Show runs whose slug holds a word: `~/.claude/bin/sdlc-tidy commit-ownership --show`,
    `~/.claude/bin/sdlc-tidy push-fix --show`, `~/.claude/bin/sdlc-tidy push-fix --show --allow-mixed --base
    origin/main` and `sdlc-tidy git-commit --show --base main` → no decision. Then:
    - `~/.claude/bin/sdlc-tidy git-push` (not `--show`) → rule 1;
    - `sdlc-tidy git-commit --show; git commit -m x` → rule 5;
    - `~/.claude/bin/sdlc-tidy git-push --show $(x)` → rule 1;
    - `/home/u/git/x/bin/sdlc-tidy push-fix --show` and the same with `--allow-mixed --base origin/main` → rule 1
      (not the installed script).

    On main, `~/.claude/bin/sdlc-tidy commit-ownership --show` and `sdlc-tidy git-commit --show --base main` → no
    decision.
E9. On main, `git com\` + newline + `mit -m x` and `git com$'m'it -m x` → rule 2 for sdlc-implementer and
    sdlc-api-contract.
E10. sdlc-api-contract on a feature branch: `git com\` + newline + `mit -m x` → no decision; `git pu\` + newline + `sh`
    → rule 1; `git commit -m "Add pull-to-refresh"` → rule 4 (K7).
E11. gh forms: `gh pr new --fill`, `gh -R o/r pr new`, and the `gh api … pulls` rows → rule 1; `gh api
    repos/o/r/issues`, `gh pr list`, `gh pr view 3`, `echo gh api repos/o/r/pulls`, `grep -n 'gh pr new' README.md`
    → no decision.
E12. L1-L7 → the listed results, each within 1.0 s in-process; L1, L3, L4 and L7 as a subprocess → the listed
    decisions.
E13. A bad `.sdlc/test-paths` → every sdlc-implementer edit is denied with the R9 reason. The cases:
    - `# c\n^checks/\n(\n` → line 3, invalid regular expression;
    - `^a/\n\xff\n` → line 2, not UTF-8;
    - a directory or a dangling symlink → not a regular file;
    - mode 000 → cannot be read.

    Other agents and Bash calls are decided as usual. Empty or comment-only files give the defaults. With a BOM:
    `\xef\xbb\xbf^checks/\n` gives `^checks/`, and `\xef\xbb\xbf^a/\n\xff\n` → line 2, not UTF-8.
E14. Guard errors: a Bash `tool_input` of `"x"`, or a list `command` → `guard error (AttributeError: `; an Edit with
    `file_path` 5 → `guard error (TypeError: `; the same for `""`/`Explore` → no decision; `not json`, `[1, 2]`, `"x"`
    or `{"agent_type": 5, …}` → no decision, exit 0.
E15. (A3) Default test paths and `docs/`:
    - sdlc-implementer may edit `docs/testing/test-strategy.md`, `docs/testing/s.md` and `docs/usage.md`;
    - `docs/tests/test_a.py`, `docs/tests/test_x.py`, `docs/a.test.js`, `docs/specs/x.md`, `tests/test_x.py`,
      `sub/docs/testing/x.md` and `testing/x.md` → denied by rule 3;
    - with a custom `(^|/)testing/`, `docs/testing/x.md` → denied.
E16. (A3) Roles: a fixup with `docs/testing/test-strategy.md` and `x.py` tidies without `--allow-mixed`. One with
    `docs/testing/test-strategy.md` and `tests/test_x.py` → M18 (`  tests: tests/test_x.py`,
    `  code/docs: docs/testing/test-strategy.md`). One with `docs/tests/test_a.py` and `x.py` → M18
    (`  tests: docs/tests/test_a.py`, `  code/docs: x.py`).
E17. A bad `.sdlc/test-paths` in sdlc-tidy: M31 with fixups (tidy and `--show`), nothing changed; N1 without fixups.
E18. Tag clashes: `refs/tags/sdlc`, `refs/tags/sdlc/x`, `refs/tags/sdlc/x/raw` and `refs/tags/sdlc/x/raw/old` →
    CLASH_CHECK prints them and sdlc-tidy refuses; `refs/tags/sdlc/y/raw`, `refs/tags/sdlc/x/rawx` and
    `refs/tags/sdlcx` → nothing printed, and it tidies.
E19. `could not check <remote>; …`, exit 0, refs moved. The cases: no remote configured; a fake ssh that prints
    garbage; a fake ssh that fails (it sees `GIT_TERMINAL_PROMPT=0` and runs in its own session); a fake ssh that
    hangs (given up after about 10 s, its process group killed).
E20. The remote has only `refs/tags/a/refs/tags/sdlc/x/raw` → `exists only in this clone`. The remote's output never
    appears.
E21. The remote has the tag at the raw commit → no block.
E22. Branch `feature/a;b`, slug `a$b`, push remote `my fork` (not configured, so no N6) → every printed command splits
    into the intended arguments.
E23. (A2) Tracking: `merge=refs/heads/other` or `merge=main` (with `remote=origin`) → N5; a branch from `origin/main`
    → N5, and no push to `refs/heads/main`; `pushRemote=fork` → no N5; `merge=refs/tags/v1`, `refs/heads/`,
    `refs/heads/feature/x`, `feature/x` or unset → no N5; `remote.pushDefault=origin` with the same `merge` → N5.
E24. `refs/remotes/<remote>/feature/x` exists → lease and, in tidy mode, the raw-history note; only
    `refs/remotes/origin/other` → plain push, N5, and no raw-history note. (A3) `origin` here is configured with the
    standard fetch refspec (or not configured), so no N6.
E25. (A2) `CLAUDE_CONFIG_DIR`:
    - unset or empty → `~/.claude/bin/sdlc-tidy`;
    - `/home/u/.config/claude` → `/home/u/.config/claude/bin/sdlc-tidy`;
    - `/x/` → `/x/bin/sdlc-tidy`;
    - `/a b/cfg` → `'/a b/cfg/bin/sdlc-tidy'`;
    - `cfg` → `<top>/cfg/bin/sdlc-tidy`;
    - `~/cfg` with `HOME=<home>` → `<home>/cfg/bin/sdlc-tidy`.

    (A3) Each unquoted printed path passes the guard's `show_run` when the guard runs with the same
    `CLAUDE_CONFIG_DIR`, `HOME` and current folder.
E26. Offline modes (preview, after-view, M10, M23, nothing to tidy) never run the fake ssh or print N2.
E27. `.sdlc/test-cmd`: `\xff true\n` → M30 (not valid UTF-8); mode 000 → M30 (Permission denied); a folder or a
    dangling symlink → M30 (not a regular file); `\xef\xbb\xbftrue\n` → `true`, and the tidy succeeds; `--test-cmd`
    and `--no-tests` → tidies; `--show` → preview.
E28. The remote has the tag at another object → N3, then the N4 warning instead of `keep it:`, then the drop and view
    lines.
E29. A backslash that ends a comment, then an unsplit trigger: `echo hi # x\` + newline + `git push` → rule 1; `… git
    commit -m y` → rule 5; `… git pull` → rule 4; `# x\` + newline + `git pu\` + newline + `sh` → rule 1.
E30. Run-time forms that hold the word: `g[i]t push`, `gi{t,} push`, `printf '\x67it push' | sh`,
    `echo push | xargs hub`, `echo push | xargs sh -c 'hub "$0"'`, `python3 -c "…'gi'+'t push'…"`,
    `node -e "…'gi'+'t push'…"`, `eval hub push` → rule 1; `g?t commit -m x`, `python3 -c "…'gi'+'t commit -m x'…"`
    → rule 5.
E31. (A2) Over-blocks: `pytest tests/push/*.py`, `bash scripts/test.sh tests/push`, `set -e; make push`,
    `make -e push`, `pytest -c setup.cfg tests/push`, `./scripts/push.sh`, `npm run push -- --ci`,
    `make -C build push`, `python3 -m pytest tests/push`, `pytest -k push` → rule 1; `pytest tests/commit/*` → rule 5;
    `ls tests/push/*` → no decision.
E32. (A2, A3) Push URLs:
    - `remote.origin.pushurl` = bare repo B with the tag at the raw commit (fetch URL = A) → no block;
    - the reverse → `exists only in this clone`;
    - `branch.feature/x.pushRemote=<B path>` → B is asked directly, so there is no block. The push line is
      `  push (yours):  git push <q(B)> refs/heads/feature/x:refs/heads/feature/x`, with no lease and no N5, and
      (A3) it is followed by
      `  note: <B> may still have the raw history; if the push above is refused, use git push --force-with-lease=refs/heads/feature/x:<raw> <q(B)> refs/heads/feature/x:refs/heads/feature/x`;
    - `pushRemote=example.invalid:x.git` with a garbage fake ssh → `could not check example.invalid:x.git; …`, and
      the fake ssh was asked;
    - `pushRemote=nosuch` → `could not check nosuch; …`, and the fake ssh is never run.
E33. (A2) The second-review holes:
    - `"# x\\\ng\\\nit push"`, `"Git push"`, `"/tmp/g push origin HEAD:main"`,
      `"python3 -c'import os; os.system(\"gi\"+\"t push\")'"`, `"perl -E 'system(\"gi\".\"t\", \"push\")'"` and
      `"node -p \"require('child_process').execSync('gi'+'t push')\""` → rule 1;
    - `"# x\\\ng\\\nit commit -m x"`, `"GIT commit -am x"`, `"python3 -Ic \"import os; os.system('gi'+'t commit -am x')\""`,
      `"perl -we 'system(\"gi\".\"t\", \"commit\", \"-am\", \"x\")'"` and
      `"printf 'import os; os.system(\"gi\"+\"t commit -am x\")' | python3"` → rule 5;
    - on main, the rule-5 rows → rule 2.
E34. (A3, documented gaps) These give no decision, because the guard misses them, as main does. Python literals:
    - `"echo hi #x\\\ngh pr cre\\\nate --fill"`;
    - `"echo hi #x\\\ngh api repos/o/r/pu\\\nlls -f t=x"`;
    - `"echo hi #x\\\ngit pu\\\nll"`;
    - `"a=(\n# c\\\npu\\\nsh\n)\ngit \"${a[@]}\""`.

    The test asserts no decision for every sdlc agent. Its comment points to "Still not caught": if a later branch
    closes the gap, these rows move to the denied lists.
E35. (A3) Only the installed script is a `--show` run:
    - denied: `./commit/sdlc-tidy x --show` (rule 5 for the governed agents; rule 4 for sdlc-api-contract),
      `/tmp/push/sdlc-tidy x --show` (rule 1), `sdlc-tidy x --show --base push` (rule 1),
      `sdlc-tidy x --show --base commit` (rule 5 for the governed agents; on main rule 2), `./x/sdlc-tidy x --show`
      (rule 4) and `bin/sdlc-tidy x --show` (rule 4);
    - allowed (no decision): `sdlc-tidy x --show` and `~/.claude/bin/sdlc-tidy x --show`;
    - with `HOME=/home/u`: `/home/u/.claude/bin/sdlc-tidy x --show` → no decision;
    - with `HOME=/home/u` and `CLAUDE_CONFIG_DIR=/home/u/.config/claude`: `/home/u/.config/claude/bin/sdlc-tidy x
      --show` → no decision; without `CLAUDE_CONFIG_DIR` → rule 4;
    - with `HOME=/home/u` and `CLAUDE_CONFIG_DIR=~/cfg`: `/home/u/cfg/bin/sdlc-tidy x --show` → no decision.
E36. (A3) `.sdlc/test-paths` with CR-only line endings: `^checks/\r^tests/\r` gives two patterns. An sdlc-implementer
    Edit of `tests/test_a.py` and of `checks/a.js` → denied by rule 3; `src/a.py` → no decision. `^a/\r\xff\r` →
    `.sdlc/test-paths line 2 is not valid UTF-8`.
E37. (A3) Note N6:
    - remote `up` configured (`remote.up.url` = bare B) with only `remote.up.fetch=+refs/heads/*:refs/other/up/*`, and
      `branch.feature/x.pushRemote=up` → the plain push line, then
      `  note: up may still have the raw history; if the push above is refused, use git push --force-with-lease=refs/heads/feature/x:<raw> up refs/heads/feature/x:refs/heads/feature/x`;
      the after-view shows the same note;
    - the same remote with the standard fetch refspec and no tracking ref → no N6;
    - no remote configured (the default `origin`) → no N6;
    - a remote-tracking ref present → the lease, and no N6.

## Test plan
| Test | Covers (R#/E#) | Type | File |
|---|---|---|---|
| `GuardFunctions.test_normalise_examples` | R1 | unit | tests/test_hooks.py |
| `GuardBash.test_line_continuations_inside_a_word_are_denied` | R1, R2, E1, E2 | integration | tests/test_hooks.py |
| `GuardBash.test_dollar_quotes_inside_a_word_are_denied` | R1, R2, E2 | integration | tests/test_hooks.py |
| `GuardBash.test_push_and_commit_are_bare_words` | R3, E7, E31 | integration | tests/test_hooks.py |
| `GuardBash.test_push_and_commit_words_anywhere_are_denied` | R3, E3, E4, E5, E6 | integration | tests/test_hooks.py |
| `GuardBash.test_show_runs_with_push_or_commit_in_the_slug_pass` (A3: changed) | R4, E8 | integration | tests/test_hooks.py |
| `GuardBash.test_sdlc_tidy_show_passes` (A3: changed) | R4, E35 | integration | tests/test_hooks.py |
| `GuardBash.test_show_run_accepts_only_the_installed_script` (A3: new) | R4, E35 | integration | tests/test_hooks.py |
| `GuardBash.test_gh_pr_new_and_api_pulls_are_denied` | R5, E11, E6 | integration | tests/test_hooks.py |
| `GuardBash.test_normalised_commits_keep_rule_order_and_reasons` | R6, R2, E9, E10 | integration | tests/test_hooks.py |
| `GuardBash.test_a_backslash_ending_a_comment_hides_nothing` | R2, E29 | integration | tests/test_hooks.py |
| `GuardBash.test_documented_comment_gaps_give_no_decision` (A3: new) | R2, E34 | integration | tests/test_hooks.py |
| `GuardBash.test_run_time_forms_with_the_word_are_denied` | R3, E30 | integration | tests/test_hooks.py |
| `GuardBash.test_second_review_holes_are_denied` | R2, R3, E33 | integration | tests/test_hooks.py |
| `GuardFunctions.test_decision_functions_are_linear` | R11, E12 | unit | tests/test_hooks.py |
| `GuardBash.test_long_commands_get_the_right_decision` | R11, E12 | integration | tests/test_hooks.py |
| `GuardFunctions.test_test_patterns_raises_bad_test_paths` (A3: one CR case added) | R8, E13, E36 | unit | tests/test_hooks.py |
| `GuardFunctions.test_usable_test_paths_files` | R7, R8, E13 | unit | tests/test_hooks.py |
| `GuardFunctions.test_default_test_paths_skip_docs_other_than_specs` (A3: changed) | R7, E15 | unit | tests/test_hooks.py |
| `GuardEdits.test_bad_test_paths_deny_every_implementer_edit` | R9, E13 | integration | tests/test_hooks.py |
| `GuardEdits.test_bad_test_paths_leave_other_agents_and_bash_alone` | R9, E13 | integration | tests/test_hooks.py |
| `GuardEdits.test_default_test_paths_skip_docs_other_than_specs` (A3: changed) | R7, E15 | integration | tests/test_hooks.py |
| `GuardEdits.test_cr_only_line_endings_are_lines` (A3: new) | R8, E36 | integration | tests/test_hooks.py |
| `GuardEdits.test_guard_error_denies_an_sdlc_agent_call` | R10, E14 | integration | tests/test_hooks.py |
| `GuardEdits.test_non_object_input_gives_no_decision` | R10, E14 | integration | tests/test_hooks.py |
| `Readme.test_readme_describes_commit_ownership` (A3: changed) | R12 | unit | tests/test_commit_ownership.py |
| `Readme.test_readme_lists_the_remaining_limits` (A3: changed) | R12 | unit | tests/test_commit_ownership.py |
| `Pipeline.test_commits_section` (A3: changed) | R13, R7 | unit | tests/test_commit_ownership.py |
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
| `RemoteCheck.test_the_check_asks_the_push_url` (A3: changed) | R15, R18, R23, E32 | integration | tests/test_tidy.py |
| `Summary.test_summary_lines` | R16, R18 | integration | tests/test_tidy.py |
| `Tidy.test_never_pushes_or_touches_other_refs` | R15, R16, R18, E24 | integration | tests/test_tidy.py |
| `Summary.test_push_remote_follows_git_push_order` | R18, E24 | integration | tests/test_tidy.py |
| `Summary.test_push_goes_to_the_same_branch_and_pins_the_lease` | R18, E23, E24 | integration | tests/test_tidy.py |
| `Summary.test_plain_push_without_tracking_refs_notes_the_lease` (A3: new) | R17, R18, E37 | integration | tests/test_tidy.py |
| `Summary.test_printed_commands_are_shell_quoted` | R17, E22 | integration | tests/test_tidy.py |
| `Summary.test_printed_path_follows_claude_config_dir` (A3: changed) | R19, E25 | integration | tests/test_tidy.py |
| `Prechecks.test_unusable_test_command_file_is_refused` | R20, E27 | integration | tests/test_tidy.py |
| `Plan.test_bad_test_paths_are_refused_before_any_change` | R21, E17 | integration | tests/test_tidy.py |
| `Plan.test_docs_outside_specs_is_code_docs_by_default` (A3: changed) | R7, E16 | integration | tests/test_tidy.py |
| `Docs.test_readme_describes_the_network_check_and_push` | R22 | unit | tests/test_tidy.py |

### Test details the test writer needs
The original, A1 and A2 details still hold except where "Amendment 3, test details" changes them. Commands run in
`GitRepo("feature/x")` unless a row says main. Reasons are compared with `PUSH_REASON`, `COMMIT_REASON`, rule 2's text
or the rule-4 prefix. The agents are `self.SDLC_AGENTS`, or `GOVERNED` for rule 5.

## Implementation steps
Amendment 3's steps are CT1-CT4 and CI1-CI5 in "Amendment 3". The test writer touches only the three test files. The
implementer touches only hooks/guard.py, bin/sdlc-tidy, PIPELINE.md and README.md. They can run in parallel.

I1 (applies to every guard step). **hooks/guard.py is the live guard.**
- Write the complete file with **one Write call**.
- Do not create `.sdlc/test-paths`.
- If the next call is denied with `guard error (` or `may not edit any file:`, stop and report. The orchestrator
  restores the last commit with `git checkout -- hooks/guard.py`.
- Run tests with `python3 -m unittest …`, whose text has neither push nor commit.
- (A3) An agent's own `--show` run must use `~/.claude/bin/sdlc-tidy <slug> --show` (or bare `sdlc-tidy`);
  `bin/sdlc-tidy … --show` is no longer accepted.

## Acceptance criteria
- `python3 -m unittest discover -s tests -v` → all tests pass, with no network access (Python 3.10 and git 2.34.1
  locally; Python 3.12 in CI).
- `python3 -c "import importlib.util as u; s=u.spec_from_file_location('g','hooks/guard.py'); m=u.module_from_spec(s); s.loader.exec_module(m); print(m.show_run('./x/sdlc-tidy x --show'), m.show_run('~/.claude/bin/sdlc-tidy x --show'))"`
  → `False True`.
- `cat .sdlc/test-cmd` → `python3 -m unittest discover -s tests`.
- `awk 'length > 120 {print FNR}' PIPELINE.md` → only `38`.
- `git diff main --stat` touches only the files in Design, "Files", plus this spec.

## Assumptions
All approved at gate 2 and with Amendments 1 and 2, except where a later amendment replaced one. A3's assumptions are
marked (A3).
- **Verification by the spec writer.**
  - The original guard text was run: 124 tests in a scratch copy, a 74-row decision table, and the timing and
    fail-closed cases.
  - Not run by the spec writer: the A1, A2 and A3 guard texts, and the sdlc-tidy edits. During A1 and A2, Bash
    commands were denied by the guard (rules 1 and 4) and not retried. The implementer's runs at 8211aeb, f7e8373 and
    e9ca282 passed.
  - (A3) Each A3 row was decided by reading it against the A3 text. The CR split follows the documented behaviour of
    `bytes.splitlines`. N6's fetch-refspec test follows git's default refspec, `+refs/heads/*:refs/remotes/<name>/*`.
    Neither was run.
- **(A3) The `--show` program list** is `sdlc-tidy`, `~/.claude/bin/sdlc-tidy`, `$HOME/.claude/bin/sdlc-tidy`
  (expanded) and `$CLAUDE_CONFIG_DIR/bin/sdlc-tidy` (expanded and absolute), as exact strings.
  - Bare `sdlc-tidy` is kept, because PIPELINE.md and the guard's deny reason name it. It runs whatever `sdlc-tidy` is
    first on the `PATH` (documented).
  - The guard computes the `CLAUDE_CONFIG_DIR` path the way `tidy_command` does. A relative value is made absolute
    against the guard's own current folder, which can differ from sdlc-tidy's. Then the printed path is not accepted,
    and the run is denied (fail closed).
- **(A3) The `--base` value of a `--show` run may not hold the word** for rules 1, 2 and 5
  (`sdlc-tidy x --show --base push` is denied, as on main). Only the slug may hold it, which is the K1 case. The
  program word may also hold it, because it is one of the exact installed paths: a `HOME` with `push` in it still
  works.
- **(A3) The brief named five /code-review commands; four of them are known to the spec writer:**
  `./commit/sdlc-tidy x --show`, `/tmp/push/sdlc-tidy x --show`, `sdlc-tidy x --show --base push` and
  `./x/sdlc-tidy x --show`. E35 adds `sdlc-tidy x --show --base commit` and `bin/sdlc-tidy x --show` in place of the
  fifth. If the fifth was a different command, add it to E35's denied rows.
- **(A3) The comment gap** stays a known issue for a later branch. E34 pins the four counterexamples as no decision,
  so the docs are tested against what the guard really does.
- **(A3) The `docs/` exemption covers only `.md` files** (case-sensitive, at the end of the path). Other files under
  `docs/` follow the default patterns again, so `docs/tests/test_a.py` is a test path. PIPELINE.md and the README say
  so.
- **(A3) N6 is printed only when no remote-tracking ref can exist** (a URL or path, or a configured remote with a
  non-standard fetch refspec). A remote that is not configured, or a standard one that was never fetched, gets no
  N6. That keeps the common first push (a branch not yet on the remote) free of noise. N6 is shown in the summary and
  in the after-view.
- **(A3) `test_hooks.py`'s `GIT_ENV` also drops `CLAUDE_CONFIG_DIR`**, so a developer's setting cannot change
  `show_run`. Tests that need it pass it explicitly, with `HOME` as well.
- **(A3) Rule 3 does not resolve symlinks.** This is pre-existing and documented, not fixed.
- Earlier assumptions are unchanged:
  - bare word rules (A2);
  - both texts;
  - the read-only exception first;
  - case-sensitive words;
  - `gh` word order;
  - "not a regular file";
  - the BOM strip;
  - no decision for foreign input;
  - the 1.0 s bound;
  - the `ls-remote` details (`--tags --`, exact compare, `get-url --push`, `looks_like_url`, no prompts, 10 s,
    signals ignored);
  - the after-view block;
  - the drop comment;
  - the explicit refspec;
  - no push to merge;
  - the short `merge` name;
  - `CLAUDE_CONFIG_DIR` expanded and absolute;
  - prose unquoted;
  - M30, M31 and N3-N5;
  - the test `ENV`;
  - the fake ssh;
  - the README links;
  - the slug check;
  - the one-Write guard swap.

## Open questions
None open. Answered:
1. ssh BatchMode: no.
2. A different remote tag: its own line (N3) and the N4 warning.
3. The `gh pr list --search new` over-block: accepted.
4. The comment gap: stays documented, a known issue for a later branch. (A3) Its exact extent is in "Still not
   caught" and E34.
5. The K6 relaxation: dropped (A2).
6. A relative `CLAUDE_CONFIG_DIR`: made absolute (A2).
7. (A3) `--show` programs: exact installed paths only. Plain-push hint: N6 when no tracking ref can exist.

## Amendment 1 (review round)
At 8211aeb:
1. `word_texts`, for the comment backslash (R2, E29).
2. The push to the same branch name, with note N5 (R18).
3. `git remote get-url --push` (R15).
4. Run-time signs for R3; removed in A2.
5. The N4 warning (R16).
6. A non-regular `.sdlc/test-cmd` gives M30 (R20).
7. The BOM strip (R8, R20).
8. `~` expansion of `CLAUDE_CONFIG_DIR` (R19).
9-11. Documented: credential dialogs, the quoted path, the `gh` forms that are not caught, rule 3 and Bash writes,
   and `.sdlc/test-paths`.
12. PIPELINE.md step 8 wrapped to 120 characters.

The bin/sdlc-tidy edits are C1-C5. AT1 correction: 8211aeb gives no decision for any E29 row, `git pull` included,
because its only text reads `xgit pull`.

## Amendment 2 (second review)
At f7e8373:
- push and commit are bare word rules again, so K6 stays open (R3, E1, E3, E5, E7, E30, E31, E33);
- URL or path push remotes are asked directly (R15, R18, E32);
- `CLAUDE_CONFIG_DIR` is made absolute (R19, E25);
- a short `merge` name counts for N5 (R18, E23).

The bin/sdlc-tidy edits are D1-D4: `looks_like_url`, the URL fallback in `remote_tag_state`, `push_target`, and
`tidy_command`.

## Amendment 3 (third review)
Starting point: e9ca282. sdlc-reviewer passed with one wording finding; /code-review found the rest. The user approved
all of it.

### Changes
1. **(important) `show_run` trusted any program ending in `sdlc-tidy`.**
   - `./commit/sdlc-tidy x --show`, `/tmp/push/sdlc-tidy x --show` and `sdlc-tidy x --show --base push` passed rules
     1, 2 and 5 where main denies them.
   - Even on main, `./x/sdlc-tidy x --show` passed rule 4.
   - Fix: R4. The program must be one of the exact installed names (`show_scripts()`), and the `--base` value may
     not hold the push or commit word for rules 1, 2 and 5 (`show_excepts`).
   - Changed: R4, R19, R23, E8, E25, the guard text (`SCRIPT` removed; `show_scripts`, `show_parts`, `show_run` and
     `show_excepts`), the README guard and rule-4 bullets, and "Still not caught".
   - New: E35.
2. **(wording) The comment gap was overclaimed.** The README and the spec said a comment backslash "cannot hide the
   next line" and that "for push and commit the gap is closed".
   - Fix: R2 and "Still not caught" describe the gap exactly, and the README push/commit bullet says "Still missed:
     …".
   - New: E34, the documented-gap rows that give no decision.
3. **(regression, fail-open) CR-only line endings in `.sdlc/test-paths`.** `split(b"\n")` read them as one mangled
   pattern.
   - Fix: R8. `bytes.splitlines()`, after the BOM strip.
   - Changed: the guard text.
   - New: E36.
4. **(nit) K8 let the implementer edit real tests under `docs/`.**
   - Fix: R7. Only `.md` files under top-level `docs/` (other than `docs/specs/`) are exempt (`NOT_DOCS_MARKDOWN`).
   - Changed: R7, R13, E15, E16, the PIPELINE.md roles bullet and the README guard bullet.
5. **(nit) A plain push gave no hint when the remote may hold the raw history.**
   - Fix: R18. Note N6, with the lease pinned to the raw commit, when no remote-tracking ref can exist.
   - Changed: R17, R18, E24 and E32. New: E37.
   - New bin/sdlc-tidy edits: E1 and E2.
6. **(documentation)** Rule 3 does not resolve symlinks: the README first limits bullet and "Still not caught".

Counts after A3:
- 23 requirements. A3 changed: R2, R4, R7, R8, R12, R13, R17, R18, R19, R23.
- 37 edge cases. A3 changed: E8, E15, E16, E24, E25, E32. New: E34, E35, E36, E37.
- 51 test-plan rows:
  - A3 new: `test_show_run_accepts_only_the_installed_script`, `test_documented_comment_gaps_give_no_decision`,
    `test_cr_only_line_endings_are_lines` and `test_plain_push_without_tracking_refs_notes_the_lease`;
  - A3 newly listed (existing tests that change): `test_sdlc_tidy_show_passes` and
    `GuardFunctions.test_default_test_paths_skip_docs_other_than_specs`;
  - A3 changed: `test_show_runs_with_push_or_commit_in_the_slug_pass`, `test_test_patterns_raises_bad_test_paths`,
    `GuardEdits.test_default_test_paths_skip_docs_other_than_specs`, `Readme.test_readme_describes_commit_ownership`,
    `Readme.test_readme_lists_the_remaining_limits`, `Pipeline.test_commits_section`,
    `test_the_check_asks_the_push_url`, `test_printed_path_follows_claude_config_dir` and
    `Plan.test_docs_outside_specs_is_code_docs_by_default`.

### A3 edits to bin/sdlc-tidy (relative to e9ca282)
E1. Add this function directly before `def push_target(`:
```python
def standard_tracking(repo, remote):
    """A3: True if <remote> fetches refs/heads/* into refs/remotes/<remote>/* (git's default refspec)."""
    fetch = repo.git("config", "--get-all", f"remote.{remote}.fetch", check=False).stdout.split()
    return any(f.lstrip("+") == f"refs/heads/*:refs/remotes/{remote}/*" for f in fetch)
```
    `push_target` then returns three values. Replace its first line `if looks_like_url(remote): return None, None`
    with `if looks_like_url(remote): return None, None, True`. Replace its last line `return lease, tracked` with:
```python
    blind = repo.ok("config", "--get", f"remote.{remote}.url") and not standard_tracking(repo, remote)
    return lease, tracked, bool(blind) and lease is None
```
    Update the docstring: `Returns (lease, tracked, blind): …; blind is True when no remote-tracking ref can exist
    for the push (A3), so the note N6 is printed.`
E2. In `after_view`, change `lease, tracked = push_target(repo, branch, remote)` to
    `lease, tracked, blind = push_target(repo, branch, remote)`. After the `if note and lease:` raw-history note,
    insert:
```python
    if blind:
        raw = repo.out("rev-parse", "--verify", "-q", f"refs/tags/{tag}")
        lines.append(f"  note: {remote} may still have the raw history; if the push above is refused, use git push "
                     f"{q(f'--force-with-lease=refs/heads/{branch}:{raw}')} {q(remote)} {refspec}")
```
    `refspec` is the variable already defined there, `q(f"refs/heads/{branch}:refs/heads/{branch}")`.

### A3 edits to hooks/guard.py, PIPELINE.md and README.md
- hooks/guard.py: the full A3 text above.
- PIPELINE.md: the "Roles by path" bullet in Design, "PIPELINE.md".
- README.md: Part A items 1, 3, 4 and 5.

### Amendment 3, test details
- **`GIT_ENV`** (test_hooks.py): also drop `CLAUDE_CONFIG_DIR`. Rows that need `HOME` or `CLAUDE_CONFIG_DIR` pass them
  in `env=` to `run`/`bash`.
- **`test_sdlc_tidy_show_passes`**: keep the rows `sdlc-tidy x --show`, `sdlc-tidy --show x`,
  `~/.claude/bin/sdlc-tidy x --show` and `~/.claude/bin/sdlc-tidy x --show --base main`. Run
  `/home/u/.claude/bin/sdlc-tidy tidy-history --show` with `env={"HOME": "/home/u"}`. Move
  `bin/sdlc-tidy x --show --allow-mixed --base origin/main` to the rule-4 denied rows.
- **`test_show_runs_with_push_or_commit_in_the_slug_pass`**: the `/home/u/git/x/bin/sdlc-tidy push-fix --show` rows
  move to rule 1. Add `~/.claude/bin/sdlc-tidy push-fix --show --allow-mixed --base origin/main` to the
  no-decision rows. The main-branch rows are unchanged.
- **`test_show_run_accepts_only_the_installed_script`** (new): the E35 rows, with the reasons and environments
  listed.
- **`test_documented_comment_gaps_give_no_decision`** (new): the four E34 literals give no decision for `ALL_SDLC`.
  Add the comment `# A known gap (spec "Still not caught"): move these rows to the denied lists when it is closed.`
- **`test_test_patterns_raises_bad_test_paths`**: add the case `b"^a/\r\xff\r"` →
  `.sdlc/test-paths line 2 is not valid UTF-8`.
- **`test_cr_only_line_endings_are_lines`** (new, GuardEdits): write `b"^checks/\r^tests/\r"`. An Edit of
  `tests/test_a.py` and of `checks/a.js` by sdlc-implementer is denied with the rule-3 reason; `src/a.py` gets no
  decision.
- **Both `test_default_test_paths_skip_docs_other_than_specs`**:
  - not test paths: `docs/testing/test-strategy.md`, `docs/testing/s.md`, `docs/usage.md`;
  - test paths (denied): `docs/tests/test_a.py`, `docs/tests/test_x.py`, `docs/a.test.js`, `docs/src/test/A.java`,
    `docs/FooTest.java`, `docs/specs/x.md`, `tests/test_x.py`, `sub/docs/testing/x.md`, `testing/x.md`.
- **`Plan.test_docs_outside_specs_is_code_docs_by_default`**: add a subtest. A fixup with `docs/tests/test_a.py` and
  `x.py` → M18 with details `["  tests: docs/tests/test_a.py", "  code/docs: x.py"]`.
- **`test_the_check_asks_the_push_url`**: in the B-path case, after the push line, expect
  `f"  note: {B} may still have the raw history; if the push above is refused, use git push {q(f'--force-with-lease=refs/heads/feature/x:{raw}')} {q(B)} refs/heads/feature/x:refs/heads/feature/x"`,
  where `raw = repo.sha("refs/tags/" + TAG)`. B is a realpath under the test's temporary folder, so `q(B)` is
  normally B.
- **`test_plain_push_without_tracking_refs_notes_the_lease`** (new): the E37 cases. Configure the remote with
  `repo.git("remote", "add", "up", B)`, then replace its refspec: `repo.git("config", "--unset-all",
  "remote.up.fetch")`, then `repo.git("config", "remote.up.fetch", "+refs/heads/*:refs/other/up/*")`. Then set
  `branch.feature/x.pushRemote=up`. Assert the exact N6 line in the summary and in the after-view. For the
  standard-refspec case, `remote add` alone: no N6.
- **`test_printed_path_follows_claude_config_dir`**: for every case whose printed path has no quote, call
  `guard_show_run(see_again.strip())` inside `mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": value, "HOME":
  home})`, with the process's current folder set to `repo.dir` (`os.chdir` in `try`/`finally`). For the unset and
  empty cases, remove `CLAUDE_CONFIG_DIR` from the patched environment.
- **`Readme.test_readme_describes_commit_ownership`**:
  - "## Hooks and run log": add "plain `--show` run of the installed script" and "never match a Markdown (`.md`)
    file under the top-level `docs/` folder";
  - "## What it does not do yet": add "Still missed: a word split by a real continuation right after such a comment"
    and "The `--show` exception accepts only `sdlc-tidy`, `~/.claude/bin/sdlc-tidy`";
  - gone: "so a backslash that ends a comment cannot hide the next line" and "(the `--show` exception trusts the
    name)".
- **`Readme.test_readme_lists_the_remaining_limits`**: add "without resolving symlinks".
- **`Pipeline.test_commits_section`**: replace "never a path under the top-level `docs/` folder other than
  `docs/specs/`" with "never a Markdown (`.md`) file under the top-level `docs/` folder other than `docs/specs/`".

### Amendment 3 steps
Test writer (tests only):
CT1. tests/test_hooks.py: `GIT_ENV`, the changed and new tests. Verify against e9ca282 (in a worktree outside the
     repository):
     - the E35 denied rows and the `bin/sdlc-tidy`/`/home/u/git/x/bin` show rows fail, because the A2 guard passes
       them;
     - the E36 rows fail, because one mangled pattern denies nothing;
     - the `docs/tests/test_a.py` rows fail;
     - the E34 rows pass already (no decision), which is expected for a documented gap.
CT2. tests/test_tidy.py: the N6 test, the push-URL change, the config-dir change and the Plan subtest. Verify against
     e9ca282: the N6 line is missing, and `docs/tests/test_a.py` sorts as code/docs.
CT3. tests/test_commit_ownership.py: the phrase changes. Verify against e9ca282: they fail on the old texts.
CT4. Full run: only the new and changed rows fail.

Implementer (code and docs only):
CI1. **hooks/guard.py (the live guard):** the A3 text, in one Write call (I1). Your own `--show` runs must now use
     `~/.claude/bin/sdlc-tidy`. Verify: `python3 -m unittest tests.test_hooks -v`.
CI2. bin/sdlc-tidy E1-E2. Verify: `python3 -m unittest tests.test_tidy -v`.
CI3. PIPELINE.md: the roles bullet. Verify: `python3 -m unittest tests.test_commit_ownership.Pipeline -v`, and the
     `awk` line check prints only `38`.
CI4. README.md: Part A items 1, 3, 4 and 5. Verify:
     `python3 -m unittest tests.test_commit_ownership.Readme tests.test_tidy.Docs -v`.
CI5. Full run: `python3 -m unittest discover -s tests -v` passes. `git status --porcelain --untracked-files=all` lists
     only the implementer's four files (plus the test writer's three, if they ran in parallel).

## Known issues
Recorded after the fourth review (sdlc-reviewer PASS; /code-review with no important findings). None is fixed on this
branch. Each has a fix idea for a later branch.
- **K1.** A `.sdlc/test-paths` line such as `x{4294967296}`, or one with deeply nested groups, makes `re.compile` raise
  `OverflowError` or `RecursionError`, not `re.error`. The guard then denies with a generic "guard error" (no file or
  line), and sdlc-tidy shows a traceback. Fix: catch these in `test_patterns` and raise `BadTestPaths` with the line.
- **K2.** The agent files' hook commands hard-code `$HOME/.claude/hooks/sdlc-agents/guard.py`, while install.sh links
  under `$CLAUDE_CONFIG_DIR`. With `CLAUDE_CONFIG_DIR` set and nothing under `~/.claude`, every agent tool call is
  blocked (exit 2). Fix: use `${CLAUDE_CONFIG_DIR:-$HOME/.claude}` in the agent frontmatter.
- **K3.** sdlc-tidy splits `.sdlc/test-cmd` with `str.splitlines`, which also splits at `\x0b`, `\x0c`, `\x1c`-`\x1e`,
  `\x85`, U+2028 and U+2029. Fix: split the bytes, as `test_patterns` does.
- **K4.** A relative `CLAUDE_CONFIG_DIR` is made absolute against different folders by the guard and by sdlc-tidy, so
  a printed `--show` line may be denied (it fails closed). Fix: refuse a relative value, or compare it as written.
- **K5.** A push remote given as a bare relative path that `looks_like_url` does not recognise (`fork.git`,
  `repos/fork.git`) is treated as a remote name: no N6, and "could not check". Fix: when `git remote get-url --push`
  fails, treat the value as a URL or path, as git does.
- **K6.** Printed paths with `+ : , = %` are left unquoted by `shlex.quote` but rejected by `show_run`'s character set.
  So R19's "every printed path that needs no quoting is accepted" overstates; it fails closed. Fix: state the
  character set in R19, or widen `SHOW_CHARS`.
- **K7.** The comment-plus-continuation gap (E34, "Still not caught") remains. Fix: a comment-aware third text (open
  question 4).
- **K8.** Commit-ownership K6 remains: test paths and arguments with `push` or `commit` are over-blocked. The K6
  relaxation was dropped in A2 because every version leaked. Fix idea: a separately designed and reviewed allow-list
  of test-runner commands (for example `pytest`, `go test`, `npm test`), allowed only as a single plain segment.
- **K9.** Process: the implementer cannot verify its own sdlc-tidy edits. It may not run the script, and in parallel
  mode it does not read the tests. In round 1 it tried a split-string work-around, which the permission check
  blocked. Fix idea: a sanctioned check step, for example the orchestrator running the full suite after the tests
  commit and passing the failures back.
- **K10.** The hooks/guard.py docstring still says the `--show` exception accepts `$HOME/.claude/bin/sdlc-tidy` and
  `$CLAUDE_CONFIG_DIR/bin/sdlc-tidy`. Typed literally, with the `$`, these are denied, because `SHOW_CHARS` has no
  `$`; only the expanded absolute path passes. The README is correct. Fix: one docstring line; batch it with other
  tiny issues.
- **K11.** sdlc-spec-writer has no Edit tool (its tools are Read, Grep, Glob, Bash and Write), so even a one-line spec
  change rewrites the whole file (about 1,500 lines here), which is slow. Shell edits are no alternative, because the
  guard denies the trigger words that specs are full of. Fix: add Edit to the agent's tools in
  agents/sdlc-spec-writer.md; batch it with other tiny issues.

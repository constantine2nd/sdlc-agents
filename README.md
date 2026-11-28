# sdlc-agents

A spec-driven software delivery pipeline built from [Claude Code](https://docs.claude.com/en/docs/claude-code)
subagents. A request becomes numbered requirements, tests written by one agent, an implementation by another, and an
independent review against the spec. A person decides at every gate.

**People set the target, agents do the work, a person accepts the result.** No agent pushes, merges or opens a pull
request, and a hook denies the usual ways of doing it, not only a prompt (a word match that can be got around: see
[What it does not do yet](#what-it-does-not-do-yet)).

I build my own software with it. One client platform alone has 18 specs with 78 tracked requirements and edge cases
made this way.

## The feature pipeline

```mermaid
flowchart TD
    R([Request]) --> A[sdlc-analyst<br/>draft R# / E# + questions]
    A --> G1{{Gate 1<br/>answers}}
    G1 --> S[sdlc-spec-writer<br/>docs/specs/#lt;slug#gt;.md]
    S --> G2{{Gate 2<br/>spec approved}}
    G2 --> T[sdlc-test-writer<br/>tests fail for the right reason]
    G2 --> I[sdlc-implementer<br/>production code only]
    T --> RUN[run the tests]
    I --> RUN
    RUN --> RV[sdlc-reviewer<br/>every R# in code, every E# in a test]
    RUN --> CR[/code-review/]
    RV --> FIX{PASS?}
    CR --> FIX
    FIX -- "no: one fix round" --> I
    FIX -- "still no" --> STOP([stop, show the person])
    FIX -- yes --> D[sdlc-doc-writer]
    D --> G3{{Gate 3<br/>person reviews}}
    G3 -- OK --> TD[sdlc-tidy<br/>fold the fixups, keep sdlc/#lt;slug#gt;/raw]
    TD --> P([person pushes, opens the PR])
```

[PIPELINE.md](PIPELINE.md) is the orchestration, written as instructions to the main Claude Code session (it lives in
`~/.claude/CLAUDE.md`). Each agent is one file in [agents/](agents/).

## Design rules

| Rule | How it is done here |
|---|---|
| **The checker is never the producer** | The test writer works from the spec alone; the implementer cannot edit tests or the spec (a hook denies it) and reports the dispute instead; the reviewer is a separate agent that traces every R# to code and every E# to a test. |
| **Hand-offs through files, not conversation** | Every stage gets the spec path and stable IDs (R1…, E1…), nothing else. Each agent sees only what it needs, and every step can be traced and resumed. |
| **Prove the test before the code** | New tests must fail for the right reason (missing feature, not a typo), checked against the base branch in a separate git worktree. Existing tests must still pass. |
| **Deterministic checks first** | The test suite and an OpenAPI contract diff ([mms-api-check](skills/mms-api-check/)) run before any AI judgement; a breaking or stale contract is a FAIL. |
| **Default FAIL** | The reviewer's verdict is FAIL if any R# is missing, any E# is untested, or any test fails. |
| **Bounded loop** | One fix round with both review lists (spec review and /code-review) at once. A second failure stops the pipeline and goes to the person, no retries. |
| **Parallel where it is safe** | When the spec fixes the interfaces, the test writer and the implementer run in parallel without reading each other's work. Spec review and code review run in parallel on the same commit. |
| **A person decides** | Gates after the analyst, after the spec, after each debugging step and at the end. Gates 1 and 2 may go ahead on the analyst's recommendations unless a question touches money, data loss, privacy or security. |
| **Clean history, raw kept** | The agents never commit; the orchestrator does, one commit per stage with a fixed subject (`spec: <slug>`, `tests: <slug>`, `feat: <slug>` or `fix: <slug>`, `docs: <slug>`), and every later correction as a `git commit --fixup` of that role's stage commit. At the end, after the person's OK, `sdlc-tidy` folds the fixups into the commits they fix. The raw history stays as a tag, and the branch moves only if the files are identical and the tests pass. |
| **Rules that must hold are hooks** | A `PreToolUse` hook denies, with a reason the agent sees: any push or pull request, a commit on main, a commit by any agent other than the one-off setup agent, and the implementer editing tests or the spec. It fails closed: a call it cannot check is denied. Rules a hook cannot see (the test writer touching production code) are checked by the reviewer, and the pipeline stops if one is broken. |
| **Every stage leaves a record** | A stop hook appends one line per finished agent: model, start, end, tokens, verdict and summary. |
| **Model per step** | Reading and writing docs on Sonnet; spec, tests, implementation, review and debugging on Opus, each with its own reasoning effort. |
| **Least privilege by tool list** | Each agent gets only the tools its job needs: the analyst and the reviewer have no Edit or Write tool (they keep Bash, to read the code and run the tests). |

## The agents

| Agent | Job | Model / effort | Edit / Write tools |
|---|---|---|---|
| [sdlc-analyst](agents/sdlc-analyst.md) | Turns a rough request into draft requirements and the questions only the person can answer, checked against what the code already does | Sonnet / medium | none |
| [sdlc-spec-writer](agents/sdlc-spec-writer.md) | Writes the spec with numbered requirements (R#) and edge cases (E#) | Opus / high | Write |
| [sdlc-test-writer](agents/sdlc-test-writer.md) | Writes tests from the spec before the implementation exists; test files only | Opus / high | Edit, Write |
| [sdlc-implementer](agents/sdlc-implementer.md) | Implements strictly from the spec until the tests pass; reports test disputes and spec gaps | Opus / medium | Edit, Write |
| [sdlc-reviewer](agents/sdlc-reviewer.md) | Checks the change against the spec, runs the tests and the contract check, PASS / FAIL | Opus / high | none |
| [sdlc-doc-writer](agents/sdlc-doc-writer.md) | Updates README, CHANGELOG and docs to match the finished change | Sonnet / low | Edit, Write |
| [sdlc-debugger](agents/sdlc-debugger.md) | Bug pipeline in 8 steps: reproduce, locate, root cause, regression test, fix, verify, siblings, hand-over; stops after each step | Opus / high | Edit, Write |
| [sdlc-test-architect](agents/sdlc-test-architect.md) | Designs the test suite of an existing codebase (pyramid, risk map, regression policy) as one document | Opus / high | Write |
| [sdlc-api-contract](agents/sdlc-api-contract.md) | Sets up REST API breaking-change detection in a repository once (committed OpenAPI spec, CI job with oasdiff) | Opus / high | Edit, Write |

## Skills

- [mms-api-check](skills/mms-api-check/): compares the OpenAPI contract of a branch with its target branch using
  [oasdiff](https://github.com/oasdiff/oasdiff) in Docker, explains each breaking change and suggests the non-breaking
  alternative. Used by the reviewer and at the final gate.
- [git-state](skills/git-state/): a read-only overview of the repository (upstream, fork, local branches with
  ahead/behind, uncommitted work, open PRs) before a run starts.

## Hooks and run log

Every agent declares two hooks in its own frontmatter, so they run only while an sdlc agent is working, never in the
main session:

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
- [hooks/run_log.py](hooks/run_log.py) (`Stop`, run as `SubagentStop`): appends one JSON line per finished agent to
  `~/.claude/sdlc-runs/<project>.jsonl`, read from the agent's own transcript: model, start, end, duration, tokens,
  verdict and the first line of its report. It never blocks the agent from stopping.

`~/.claude/bin/sdlc-runs` (installed by install.sh) prints the log per session with totals: the time and tokens each stage of a feature cost. Real output
from the hook test:

```
session c5a0e947  (2026-11-27T11:23:05+00:00)
  agent                model                   time  out tok   in+cache  verdict  summary
  sdlc-doc-writer      claude-sonnet-5-5         2s       66       7726  PASS     Verdict: PASS
  total                                          2s       66       7726
```

The rules are tested in [tests/](tests/) (`python3 -m unittest discover -s tests`), and CI runs them on every push.

## Tidy the history

[bin/sdlc-tidy](bin/sdlc-tidy) folds the `fixup!` commits on a feature branch (made with `git commit --fixup=<hash>`)
into the commits they fix, so the branch reads as one commit per stage. It keeps the raw history as the tag
`sdlc/<slug>/raw`. The rewrite happens in a temporary worktree; the branch moves, and the tag is made, in one atomic
step, only after the folded files are checked to be identical to the raw branch and the tests pass. If any check fails,
it refuses and changes nothing. The orchestrator runs it at gate 3, after the person's OK; sdlc agents may only run
`--show`.

```
sdlc-tidy <slug> [--base REF] [--test-cmd CMD | --no-tests] [--timeout SECONDS] [--allow-mixed] [--show]
```

| Flag | Meaning |
|---|---|
| `--base REF` | Tidy from the merge base with REF (default: local `main`, else `master`). |
| `--test-cmd CMD` | The test command, run with `/bin/sh -c` in the working tree (default: `.sdlc/test-cmd`). |
| `--no-tests` | Run no tests; the summary says so. |
| `--timeout SECONDS` | How long the tests may run (default 1800). |
| `--allow-mixed` | Allow a fixup that touches more than one role (spec, tests, code/docs). |
| `--show` | Show what a tidy would do, or did (next to the tag); change nothing. |

`.sdlc/test-cmd` holds the test command on one line (`#` lines and blank lines are skipped). Commit it or git-ignore
it: an untracked file makes the working tree dirty, and the tidy refuses a dirty tree.

Exit codes: 0 after a tidy, and when there is nothing to tidy (no `fixup!` commits, or the branch is already tidied); 1 when it
refuses (`sdlc-tidy: refused: <reason>` on stderr, nothing changed); 2 for a usage error (options must be spelled in full);
130 when interrupted (nothing changed). It also refuses if the tag already exists, the working tree is not clean, a fixup
matches no single earlier commit, the branch has merge or `squash!`/`amend!` commits, or `.sdlc/test-cmd` or
`.sdlc/test-paths` cannot be used (the refusal names the file, and the line for `.sdlc/test-paths`). With `--show`, the
test flags are checked but never used, and no test runs.

After a tidy it prints:

```
sdlc-tidy: tidied feature/x; raw history kept as sdlc/x/raw

  * c5ce833 (HEAD -> feature/x) Document x
  * fd4ff01 Implement x
  * 32c9d9c Add tests for x
  * adbeec5 Add spec for x
  | * 4cc202c (tag: sdlc/x/raw) fixup! Implement x
  | : … 5 more raw commits
  | * 1f6fd8c Add spec for x
  |/
  o 4ee37c2 (main) base

  7 commits → 4
  final files identical to sdlc/x/raw ✓
  tests: passed (python3 -m unittest discover -s tests)

  fold map (tidy ← original + fixups):
    adbeec5 ← 1f6fd8c + 29046d9  Add spec for x
    32c9d9c ← 94c989c + d56f110  Add tests for x
    fd4ff01 ← 9c68989 + 4cc202c  Implement x
    c5ce833 ← 1e62a82  Document x

  see it again:  git log --graph --oneline --boundary 4ee37c2..refs/heads/feature/x 4ee37c2..refs/tags/sdlc/x/raw --
                 ~/.claude/bin/sdlc-tidy x --show
  undo:          git reset --hard refs/tags/sdlc/x/raw
  push (yours):  git push --force-with-lease=refs/heads/feature/x:4cc202c9e1b7a0d35f6c2e8b91d4a7f0c3e5b6d2 origin refs/heads/feature/x:refs/heads/feature/x
  note: origin/feature/x still has the raw history; the push above replaces it

  raw tag:       sdlc/x/raw exists only in this clone
  keep it:       git push origin refs/tags/sdlc/x/raw
  drop it:       git tag -d sdlc/x/raw  # undo stops working after this
  view trail:    git log --oneline 4ee37c2..refs/tags/sdlc/x/raw --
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

## Install

```bash
git clone https://github.com/constantine2nd/sdlc-agents.git
cd sdlc-agents
./install.sh
```

`install.sh` links the agents, skills, hooks and `bin/` scripts into `~/.claude`, so `git pull` updates them. Anything already in the way is
moved to `~/.claude/backups/` first; nothing is deleted. `./install.sh --dry-run` shows what it would do. Then add the pipeline to your `~/.claude/CLAUDE.md` with one import line:

```
@~/path/to/sdlc-agents/PIPELINE.md
```

## Use

In any repository, on a feature branch, in Claude Code:

```
run the feature pipeline for <what you want>
run the bug pipeline for <the symptom>
run the pipeline from spec to review for <...>
design the test suite
```

## What it does not do yet

- The guard sees tool calls, not intent: an agent could still change a test through a shell command (`sed -i`) instead
  of the Edit tool, because rule 3 covers only the edit tools, not writes through Bash. Rule 3 also compares paths as
  written, without resolving symlinks, so an edit through a symlink (`docs/t` pointing at `../tests`) is not seen as
  a test edit. `.sdlc/test-paths` itself is not a test path, so the implementer may edit it. The reviewer's check and
  the person at the gate are the second line.
- The rule that denies `rebase`, `pull` and `sdlc-tidy` is a word match, not a shell parser, so it can be got around: a
  word built at run time (`${A}base`, `printf … | sh`), a script or git alias that rebases without naming it, or a
  glob that drops a letter. The `--show` exception accepts only `sdlc-tidy`, `~/.claude/bin/sdlc-tidy`
  or the expanded absolute path (typed with a literal `$HOME` or `$CLAUDE_CONFIG_DIR` it is denied), and the whole
  command may contain only the characters `A-Z a-z 0-9 . _ / ~ ^ @ -` and spaces between words, so a path with
  `+ : , = %` or a space is not accepted. It trusts whatever file is there, so a file
  the agent put on the `PATH` or over the installed script as `sdlc-tidy` still runs. The reviewer and the person at
  the gate are the second line here too.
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
- `sdlc-tidy`'s one network check leaves credential helpers and `SSH_ASKPASS` alone, so private remotes keep working,
  but a graphical helper may still show a dialog during the check (at most 10 seconds). A printed `sdlc-tidy` path
  that needs quoting (a `CLAUDE_CONFIG_DIR` with a space or another such character) does not pass the guard's
  `--show` exception, so an agent cannot run that `--show` line; the orchestrator can.
- `CLAUDE_CONFIG_DIR` is not yet supported for the hooks: the agents' hook commands use
  `$HOME/.claude/hooks/sdlc-agents/…`, so the hooks are found only under `~/.claude`.
- The run log records tokens, not money; prices per model are left to the reader.
- Isolation is a git worktree, not a sandbox.
- Built for one person working interactively in Claude Code; gates are answered in the session.

## License

[MIT](LICENSE)

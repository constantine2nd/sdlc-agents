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
    R([Request]) --> A[sdlc-analyst<br/>draft R# / E#, related specs, questions]
    A --> G1{{Gate 1<br/>answers}}
    G1 --> S[sdlc-spec-writer<br/>docs/specs/#lt;slug#gt;.md]
    S --> G2{{Gate 2<br/>spec or amendment approved}}
    S -. "security or data" .-> DR[sdlc-design-reviewer<br/>attacks the design, changes nothing]
    DR --> G2
    G2 -- "in parallel: the spec fixes the interfaces,<br/>the tests need no shared stack" --> PAR
    subgraph PAR [in parallel]
        TP[sdlc-test-writer]
        IP[sdlc-implementer]
    end
    TP --> RUN[run the tests]
    IP --> RUN
    G2 -- "in series" --> T[sdlc-test-writer<br/>tests fail for the right reason]
    T --> I[sdlc-implementer<br/>never tests or the spec]
    I --> RUN
    RUN --> RV[sdlc-reviewer<br/>every R# in code, every E# in a test]
    RUN --> CR["/code-review"]
    RV --> FIX{PASS?}
    CR --> FIX
    FIX -- yes --> D[sdlc-doc-writer]
    D --> G3{{Gate 3<br/>summary, overview, retro}}
    G3 -- "OK, and there are fixups" --> TD[git-fold-fixups<br/>fold the fixups, keep sdlc/#lt;slug#gt;/raw]
    G3 -- "OK, no fixups" --> P
    TD --> P([person pushes, opens the PR])
    FIX -- findings --> FR{{Fix round<br/>person agrees where each finding goes}}
    FR -- "still failing after the fix round" --> STOP([stop, the person decides])
    FR -. "code bug" .-> I
    FR -. "spec gap: amendment" .-> S
    FR -. "scope change: delta" .-> A
```

After each stage the orchestrator commits its files (`spec:`, `tests:`, `feat:`, `docs: <slug>`), and every later
change is a fixup of its role's commit. The fix round goes back to where the problem is: the implementer for a code
bug, the spec writer for an amendment (then the tests and code again), the analyst when the scope changes (it
returns only the delta, and the person answers at a gate). A change after merge is a new request and a new run.

[PIPELINE.md](PIPELINE.md) is the orchestration, written as instructions to the main Claude Code session
(`~/.claude/CLAUDE.md` imports it). Each agent is one file in [agents/](agents/).

## Numbers from real runs

Eight feature-pipeline runs on two of my projects have an overview from `pipeline-report` (see
[Hooks and run log](#hooks-and-run-log)). Together: **64 agent runs, 194 rounds, about 15h15m of agent work, 15.3M
output tokens, 7 guard refusals and 113 messages from the person.**

Where the work goes, over the same eight runs:

| Agent | Model | Runs | Rounds | Agent work | Share of work | Share of output tokens |
|---|---|---:|---:|---:|---:|---:|
| sdlc-test-writer | Opus | 9 | 37 | 5h34m | 36% | 32% |
| sdlc-spec-writer | Opus | 9 | 67 | 5h05m | 33% | 44% |
| sdlc-implementer | Opus | 11 | 26 | 1h36m | 11% | 10% |
| sdlc-reviewer | Opus | 9 | 28 | 1h26m | 9% | 5% |
| sdlc-design-reviewer | Opus | 10 | 15 | 1h20m | 9% | 7% |
| sdlc-analyst | Sonnet | 8 | 8 | 9m | 1% | 1% |
| sdlc-doc-writer | Sonnet | 8 | 13 | 6m | 1% | 1% |

One run in full, run 7 (a backend change that touched security or data, so the design reviewer ran):

| Agent | Model | Rounds | Active | Share of work | Output tokens | Input + cache | Verdict |
|---|---|---:|---:|---:|---:|---:|---|
| sdlc-analyst | Sonnet | 1 | 1m20s | 1.9% | 20,498 | 336,116 | - |
| sdlc-spec-writer | Opus | 5 | 21m20s | 30.4% | 384,285 | 47,943,330 | - |
| sdlc-design-reviewer | Opus | 1 | 7m08s | 10.2% | 89,384 | 1,841,463 | READY |
| sdlc-test-writer | Opus | 3 | 28m45s | 40.9% | 496,781 | 33,163,990 | - |
| sdlc-implementer | Opus | 1 | 6m28s | 9.2% | 87,677 | 6,916,325 | - |
| sdlc-reviewer | Opus | 2 | 4m56s | 7.0% | 58,756 | 8,699,977 | PASS |
| sdlc-doc-writer | Sonnet | 1 | 19s | 0.5% | 4,060 | 211,941 | - |

What the numbers show:

- **The spec and the tests are the work.** The spec writer and the test writer take about 70% of the agent time and
  three quarters of the output tokens. Once they are done, the implementer needs little: 6m28s in run 7.
- **The spec writer has the most rounds** (67 of 194): every gate answer, amendment and fix-round note goes back to
  it.
- **The Sonnet stages cost almost nothing.** The analyst and the doc writer together take about 2% of the work.
- **The person stays involved:** 2 to 46 messages a run, 10 in a typical one. Run 3, the largest (a mobile app
  change), needed 59 rounds and 46 messages.

These are one person's runs on their own projects, not a benchmark. Runs from before `pipeline-report` existed are
not counted: Claude Code had already deleted their transcripts. The numbers were taken by hand from the overviews of
2026-12-10 to 2026-12-12.

<details>
<summary>The data behind these numbers: one row per run</summary>

| Run | Agent runs | Rounds | Agent work | Share of work | Output tokens | Guard refusals | Person's messages |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 6 | 22 | 2h59m | 19.6% | 2,423,601 | 4 | 9 |
| 2 | 7 | 17 | 1h13m | 8.0% | 1,315,597 | 0 | 9 |
| 3 | 14 | 59 | 4h00m | 26.3% | 4,487,307 | 0 | 46 |
| 4 | 9 | 27 | 2h13m | 14.6% | 2,612,403 | 0 | 14 |
| 5 | 7 | 24 | 1h54m | 12.5% | 1,642,881 | 1 | 7 |
| 6 | 8 | 24 | 1h19m | 8.7% | 1,353,961 | 2 | 16 |
| 7 | 7 | 14 | 1h10m | 7.7% | 1,141,441 | 0 | 10 |
| 8 | 6 | 7 | 24m09s | 2.6% | 329,960 | 0 | 2 |

</details>

## Roles

| Role | Who | Decides / does |
|---|---|---|
| **Product owner** | the person | What is built and whether it is accepted: the answers at gate 1, the spec at gate 2, the result at gate 3, and every stop. Pushes and merges. |
| **Orchestrator** (delivery manager) | the main Claude Code session | How the work flows: which agent runs next, what it is told, where a finding goes, when to stop. Commits, checks the agents' claims, keeps the record. |
| **The team** | the sdlc agents | One job each, knowing only its brief. Feedback goes up through the orchestrator, decisions come down through it; agents don't see each other's work. |

The orchestrator has four rules of its own, because no hook watches the main session:

1. **Route, verify and commit; don't produce.** During a run it changes no code, tests, specs or docs itself; the
   agent whose role it is does. It edits directly only when the person asks.
2. **Verify before committing or showing.** It checks each claim against the files (the spec edit is really there,
   the changed files are the reported ones, the tests pass), reproduces security findings, and compares a changed
   guard with the base branch's.
3. **Quote at gates.** Key claims, numbers and verdicts word for word, and what was left out.
4. **State lives in files.** Decisions, amendments, known issues and process notes go into the spec, the commits
   or the run log, so a run can be resumed without the conversation.

At gate 3 it also holds a **retro**: process notes per agent (guard denials, work-arounds, claims that turned out
false, extra rounds, costly stages from the run log). Each one the person keeps becomes a known issue in the spec,
so the pipeline's own fixes come through the pipeline.

## Design rules

| Rule | How it is done here |
|---|---|
| **The checker is never the producer** | The test writer works from the spec alone; the implementer cannot edit tests or the spec (a hook denies it) and reports the dispute instead; the reviewer is a separate agent that traces every R# to code and every E# to a test. |
| **Hand-offs through files, not conversation** | From the spec on, every stage gets the spec path and stable IDs (R1…, E1…) plus the few facts it needs (the base branch, the test strategy path), not the conversation. The one hand-off that is not a file is the first: the analyst's draft and the person's answers at gate 1 go to the spec writer as written, and the spec records them. |
| **Merged specs are a record** | During a run, a change is an amendment to the same spec. After merge, a change is a new request and a new spec, which names the older specs and IDs it changes; older specs are never edited. |
| **Prove the test before the code** | New tests must fail for the right reason (missing feature, not a typo), checked against the base branch in a separate git worktree. Existing tests must still pass. |
| **Deterministic checks first** | The test suite and an OpenAPI contract diff ([mms-api-check](skills/mms-api-check/)) run before any AI judgement; a breaking or stale contract is a FAIL. |
| **Default FAIL** | The reviewer's verdict is FAIL if any R# is missing, any E# is untested, or any test fails. |
| **Bounded loop** | One fix round with both review lists (spec review and /code-review) at once. A second failure stops the pipeline and goes to the person, no retries. |
| **Parallel where it is safe** | When the spec fixes the interfaces and no test needs a stack, database or port the implementer also uses, the test writer and the implementer run in parallel without reading each other's work; otherwise the test writer goes first and runs its own tests. Spec review and code review run in parallel on the same commit, and neither may change the working tree. |
| **Two reviews, two anchors** | sdlc-reviewer checks the code against the spec; /code-review looks for bugs with no spec in mind, so it also catches a bug the spec itself asked for. Both run before gate 3. /code-review's effort follows the risk: high for security, data, history or money, medium for other code, low for a small change, skipped when only the spec or docs change. For a spec that touches security or data, sdlc-design-reviewer attacks the design before gate 2, so a hole the spec asks for is found before tests and code exist, not in the fix round. |
| **A person decides** | Gates after the analyst, after the spec, after each debugging step and at the end. Gates 1 and 2 may go ahead on the analyst's recommendations unless a question touches money, data loss, privacy or security. |
| **Clean history, raw kept** | The agents never commit; the orchestrator does, one commit per stage with a fixed subject (`spec: <slug>`, `tests: <slug>`, `feat: <slug>` or `fix: <slug>`, `docs: <slug>`, after a prefix the project's own rule asks for, such as `M2: `), and every later correction as a `git commit --fixup` of that role's stage commit. At the end, after the person's OK, `git-fold-fixups` folds the fixups into the commits they fix. The raw history stays as a tag, and the branch moves only if the files are identical and the tests pass. |
| **Rules that must hold are hooks** | A `PreToolUse` hook denies, with a reason the agent sees: any push or pull request, a commit on main, a commit by any agent other than the one-off setup agent, and the implementer editing tests or the spec. It fails closed: a call it cannot check is denied. Rules a hook cannot see (the test writer touching production code) are checked by the reviewer, and the pipeline stops if one is broken. |
| **Every stage leaves a record** | A stop hook appends one line per finished agent: model, start, end, tokens, verdict and summary. |
| **Model per step** | Reading and writing docs on Sonnet; spec, tests, implementation, review and debugging on Opus, each with its own reasoning effort. |
| **Least privilege by tool list** | Each agent gets only the tools its job needs: the analyst and the reviewer have no Edit or Write tool (they keep Bash, to read the code and run the tests). |

## The agents

| Agent | Job | Model / effort | Edit / Write tools |
|---|---|---|---|
| [sdlc-analyst](agents/sdlc-analyst.md) | Runs first for every request, small or large: draft requirements and edge cases, the related older specs, and the questions only the person can answer, checked against what the code already does | Sonnet / medium | none |
| [sdlc-spec-writer](agents/sdlc-spec-writer.md) | Writes the spec with numbered requirements (R#) and edge cases (E#), and amends it during the run | Opus / high | Edit, Write |
| [sdlc-design-reviewer](agents/sdlc-design-reviewer.md) | Before gate 2, for a spec that touches security or data: attacks the design on paper (forged, replayed or malformed input, trust chains, privileges, secrets, failing open) and proposes spec changes, READY / NEEDS CHANGES | Opus / high | none |
| [sdlc-test-writer](agents/sdlc-test-writer.md) | Writes tests from the spec before the implementation exists; test files only | Opus / high | Edit, Write |
| [sdlc-implementer](agents/sdlc-implementer.md) | Implements strictly from the spec until the tests pass; never writes tests; reports test disputes, test gaps and spec gaps | Opus / medium | Edit, Write |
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
  `git rebase`, every `git pull`, and any `git-fold-fixups` run other than a plain `git-fold-fixups <slug> --show`. These are
  strict word rules, not a shell parser. They read the command twice, with quotes and backslashes removed: once with
  line continuations and a `$` before a quote removed too, and once with every newline kept; a hit in either counts.
  A command that has the word `push`, `commit` (for the agents that may not commit, and on main or master), `rebase`
  or `git-fold-fixups`, the word `git` followed later by `pull`, `gh` … `pr` … `create`/`merge`/`new`, or
  `gh` … `api` … `pulls` is denied unless it is a plain read-only command (such as `cat`, `grep` or `git log`) or a
  plain `--show` run of the installed script. Over-blocking is on purpose: `git stash push`, `git commit-graph`, a
  commit message that mentions push, rebase or git-fold-fixups, and a test run whose path or argument holds the word `push`
  or `commit` (`go test ./internal/push/...`) are denied too. It denies the implementer any edit to test files or
  `docs/specs/`. Test paths have sensible defaults (test folders, `*.test.*`, `*_test.go`, `*Test.java`, …), which
  never match a Markdown (`.md`) file under the top-level `docs/` folder other than `docs/specs/`, so the implementer
  may edit `docs/testing/*.md`; a project can list its own regular expressions in `.sdlc/test-paths`, used as
  written (a leading UTF-8 byte-order mark is ignored). The guard fails closed: if `.sdlc/test-paths` cannot be used
  (an invalid regular expression, not UTF-8, unreadable, or not a file), every edit by the implementer is denied,
  with the file and line in the reason, and any other error while checking an sdlc agent's call denies it as a
  "guard error".
- [hooks/run_log.py](hooks/run_log.py) (`Stop`, run as `SubagentStop`): appends one JSON line per finished agent to
  `~/.claude/sdlc-runs/<project>.jsonl`, read from the agent's own transcript: model, start, end, active and idle
  time, rounds with their start, end and active time, tokens, verdict and the first line of its report. A round runs
  from the agent's prompt to its hand-back; inside one, a stretch of more than 15 minutes with no transcript row (a
  permission prompt, the usage limit, a sleeping machine) is idle, not active. Only sdlc-reviewer (PASS / FAIL) and
  sdlc-design-reviewer (READY / NEEDS CHANGES) give a verdict. It never blocks the agent from stopping.

`~/.claude/bin/pipeline-runs` (installed by install.sh) prints the log per session with totals: the time and tokens
each stage of a feature cost. Output for a real run, run 1 in [Numbers from real runs](#numbers-from-real-runs) (summaries cut):

```
session 7be9ef3c  (2026-12-10T21:10:30+00:00)
  agent                model                 active    idle rnd  out tok   in+cache  verdict        summary
  sdlc-analyst         claude-sonnet-5-5        66s      0s   1    10571     222017  -              ## 1. Request restated
  sdlc-implementer     claude-opus-5-5        1304s      0s   5   356139   39863134  -              ## Amendment 3: U1-U6
  sdlc-test-writer     claude-opus-5-5        4781s  24576s   4   697309   71900060  -              ## Status: done (Run 4
  sdlc-reviewer        claude-opus-5-5        1341s   3153s   3   158947   47762540  PASS           ## Third review of `<s
  sdlc-doc-writer      claude-sonnet-5-5        20s      0s   1     3479     265256  -              Files changed (left u
  sdlc-spec-writer     claude-opus-5-5        3260s      0s   8  1197156  100458531  -              The process notes P-1
  total                                      10773s  27729s      2423601  260471538
```

`~/.claude/bin/pipeline-report <slug> [--repo PATH] [--base BRANCH] [--out FILE|-]` writes an overview of one run to
`~/.claude/sdlc-runs/<project>/<slug>.md`, outside the repository; the orchestrator runs it at gate 3. It finds the
run's agents in the run log (an agent whose transcript names the slug, or names no spec and ran in the same session),
and reads their transcripts, the orchestrator's transcript and git. The overview has:

- a summary line and a table per agent: model, rounds, active and idle time, tokens, guard refusals, files edited,
  verdict;
- a timeline (a Mermaid gantt chart): each agent's rounds, with your messages and usage-limit pauses as milestones;
- the stage commits and their fixups (rework), from `sdlc/<slug>/raw` after a tidy, else from HEAD;
- every guard refusal with its command, and the files each agent edited in the repository.

Claude Code deletes old transcripts (`cleanupPeriodDays`, 30 days by default), so the overview is made at gate 3.

The rules are tested in [tests/](tests/) (`python3 -m unittest discover -s tests`), and CI runs them on every push.

## Tidy the history

[bin/git-fold-fixups](bin/git-fold-fixups) folds the `fixup!` commits on a feature branch (made with `git commit --fixup=<hash>`)
into the commits they fix, so the branch reads as one commit per stage. It keeps the raw history as the tag
`sdlc/<slug>/raw`. The rewrite happens in a temporary worktree; the branch moves, and the tag is made, in one atomic
step, only after the folded files are checked to be identical to the raw branch and the tests pass. If any check fails,
it refuses and changes nothing. The orchestrator runs it at gate 3, after the person's OK; sdlc agents may only run
`--show`.

```
git-fold-fixups <slug> [--base REF] [--test-cmd CMD | --no-tests] [--timeout SECONDS] [--allow-mixed] [--show]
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
refuses (`git-fold-fixups: refused: <reason>` on stderr, nothing changed); 2 for a usage error (options must be spelled in full);
130 when interrupted (nothing changed). It also refuses if the tag already exists, the working tree is not clean, a fixup
matches no single earlier commit, the branch has merge or `squash!`/`amend!` commits, or `.sdlc/test-cmd` or
`.sdlc/test-paths` cannot be used (the refusal names the file, and the line for `.sdlc/test-paths`). With `--show`, the
test flags are checked but never used, and no test runs.

After a tidy it prints:

```
git-fold-fixups: tidied feature/x; raw history kept as sdlc/x/raw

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
                 ~/.claude/bin/git-fold-fixups x --show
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
name in a printed command is shell-quoted where it needs it, and the printed `git-fold-fixups` path is
`$CLAUDE_CONFIG_DIR/bin/git-fold-fixups` (with `~` expanded and made absolute) when that variable is set, as install.sh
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
- The rule that denies `rebase`, `pull` and `git-fold-fixups` is a word match, not a shell parser, so it can be got around: a
  word built at run time (`${A}base`, `printf … | sh`), a script or git alias that rebases without naming it, or a
  glob that drops a letter. The `--show` exception accepts only `git-fold-fixups`, `~/.claude/bin/git-fold-fixups`
  or the expanded absolute path (typed with a literal `$HOME` or `$CLAUDE_CONFIG_DIR` it is denied), and the whole
  command may contain only the characters `A-Z a-z 0-9 . _ / ~ ^ @ -` and spaces between words, so a path with
  `+ : , = %` or a space is not accepted. It trusts whatever file is there, so a file
  the agent put on the `PATH` or over the installed script as `git-fold-fixups` still runs. The reviewer and the person at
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
  read-only command or `--show` run, is denied, whether or not it runs git, for example `docker push` and
  `make push`; so is `gh pr list --search new`, and so is a sdlc-api-contract commit message that mentions pull
  (rule 4). A word right after `.`, `/` or `-` does not count, except after `git-`: `.githooks/commit-msg`,
  `history.push(`, `pre-commit run` and `pytest tests/push/` pass, and so does a script run by its path
  (`./scripts/push.sh`), as any script by another name always did. Prose that holds the word in a heredoc or a
  string literal is still denied; such a file change may be made with Edit or Write. A read-only check is denied
  too when the word is only in a label: a reviewer's `echo "== each commit's files"; git show --stat …` is refused
  as "may not commit", because `echo` and `;` make it not plain read-only (seen in a real run,
  2026-12-11). Labels in checks leave the words out, or each check runs as its own command.
  Plain read-only commands are `cat`, `grep`, `head`, `cut`, `tr`, `nl`, git `log`/`show`/`diff`/`status`/`blame`
  and the like, plus `sed -n 10,20p`, `sort` without `-o` and `uniq` with at most one file; any `$`, backtick,
  `<`, `>`, `(`, `)` or newline makes a command not read-only. Rule 2 reads
  the branch from the folder the command runs in, not from a `-C` path. Staging and resetting are forbidden only in
  the agent files. Before each commit, the orchestrator checks that HEAD is still the commit it made last, and
  stops if an agent committed anyway. Every agent is also told not to rephrase, split or wrap a denied command to
  get past the guard, or reach its effect another way; Claude Code's permission classifier, where it is enabled, and
  the orchestrator's HEAD check are the backstops. A file change denied only by a word match (`history.push` in
  a script) may be made with the Edit or Write tool instead, which the guard still checks. Details:
  [docs/specs/followups-guard-tidy.md](docs/specs/followups-guard-tidy.md), "Still not caught", and
  [docs/specs/commit-ownership.md](docs/specs/commit-ownership.md), "Known issues".
- `git-fold-fixups`'s one network check leaves credential helpers and `SSH_ASKPASS` alone, so private remotes keep working,
  but a graphical helper may still show a dialog during the check (at most 10 seconds). A printed `git-fold-fixups` path
  that needs quoting (a `CLAUDE_CONFIG_DIR` with a space or another such character) does not pass the guard's
  `--show` exception, so an agent cannot run that `--show` line; the orchestrator can.
- `CLAUDE_CONFIG_DIR` is not yet supported for the hooks: the agents' hook commands use
  `$HOME/.claude/hooks/sdlc-agents/…`, so the hooks are found only under `~/.claude`.
- The run log records tokens, not money; prices per model are left to the reader.
- Isolation is a git worktree, not a sandbox.
- Built for one person working interactively in Claude Code; gates are answered in the session.

## License

[MIT](LICENSE)

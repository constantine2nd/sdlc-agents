# sdlc-agents

A spec-driven software delivery pipeline built from [Claude Code](https://docs.claude.com/en/docs/claude-code)
subagents. A request becomes numbered requirements, tests written by one agent, an implementation by another, and an
independent review against the spec. A person decides at every gate.

**People set the target, agents do the work, a person accepts the result.** No agent pushes, merges or opens a pull
request, and that is enforced by a hook, not only asked for in a prompt.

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
    D --> G3{{Gate 3<br/>person reviews, pushes, opens the PR}}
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
| **Rules that must hold are hooks** | A `PreToolUse` hook denies, with a reason the agent sees: any push or pull request, a commit on main, and the implementer editing tests or the spec. Rules a hook cannot see (the test writer touching production code) are checked by the reviewer, and the pipeline stops if one is broken. |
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
| [sdlc-debugger](agents/sdlc-debugger.md) | Bug pipeline in 8 steps: reproduce, locate, root cause, regression test, fix, verify, siblings, commit; stops after each step | Opus / high | Edit, Write |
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

- [hooks/guard.py](hooks/guard.py) (`PreToolUse`): denies `git push`, `gh pr create` / `merge` and `git commit` on
  main or master for every sdlc agent, and denies the implementer any edit to test files or `docs/specs/`. Test paths
  have sensible defaults (test folders, `*.test.*`, `*_test.go`, `*Test.java`, …); a project can list its own regular
  expressions in `.sdlc/test-paths`.
- [hooks/run_log.py](hooks/run_log.py) (`Stop`, run as `SubagentStop`): appends one JSON line per finished agent to
  `~/.claude/sdlc-runs/<project>.jsonl`, read from the agent's own transcript: model, start, end, duration, tokens,
  verdict and the first line of its report. It never blocks the agent from stopping.

`bin/sdlc-runs` prints the log per session with totals: the time and tokens each stage of a feature cost. Real output
from the hook test:

```
session c5a0e947  (2026-11-27T11:23:05+00:00)
  agent                model                   time  out tok   in+cache  verdict  summary
  sdlc-doc-writer      claude-sonnet-5-5         2s       66       7726  PASS     Verdict: PASS
  total                                          2s       66       7726
```

The rules are tested in [tests/](tests/) (`python3 -m unittest discover -s tests`), and CI runs them on every push.

## Install

```bash
git clone https://github.com/constantine2nd/sdlc-agents.git
cd sdlc-agents
./install.sh
```

`install.sh` links the agents, skills and hooks into `~/.claude`, so `git pull` updates them. Anything already in the way is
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
  of the Edit tool. The reviewer's check and the person at the gate are the second line.
- The run log records tokens, not money; prices per model are left to the reader.
- Isolation is a git worktree, not a sandbox.
- Built for one person working interactively in Claude Code; gates are answered in the session.

## License

[MIT](LICENSE)

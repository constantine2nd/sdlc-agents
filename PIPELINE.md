# Personal instructions

## Feature pipeline (sdlc- agents)

When I ask to "run the feature pipeline for X", "run the bug pipeline for Y", or to run part of it
("from spec to review"), run the stages below in order. Use the personal `sdlc-` subagents, one at a time,
except where a step below says to run two in parallel.
A project's own CLAUDE.md overrides this section where they conflict.

### Before starting
- Run `/git-state`. Don't start on `main` or with uncommitted changes. Suggest a new branch (the project's
  `/project-start-change` skill if it has one), and wait for me to agree.
- The spec path is `docs/specs/<feature-slug>.md`, unless the project's CLAUDE.md says otherwise. Use the same
  path in every stage.
- Check for a test strategy at `docs/testing/test-strategy.md` (or the path the project's CLAUDE.md gives). If there
  is one, pass its path to sdlc-test-writer, sdlc-debugger and sdlc-reviewer (see the steps below). If there isn't,
  say so in one line and go on. Don't run sdlc-test-architect unless I ask.

### Test strategy
When I ask to "design the test suite" or "run the test architect", run **sdlc-test-architect** on a branch (not
`main`), passing the repo or the part to cover and any priorities I gave. Then show me: the strategy path, the
pyramid (target vs current per layer), the top risks, the top backlog items, and its assumptions and open questions.
Wait for my approval before using the strategy in the pipelines. Backlog items go through the pipelines as normal:
new coverage via sdlc-test-writer, known bugs via the bug pipeline.

### Feature pipeline
1. **sdlc-analyst**: pass my request word for word.
   → **GATE 1:** show me its questions (blocking ones first, with its recommendations) and the draft R#/E#.
   Wait for my answers. If it says the request is large, suggest how to split it.
2. **sdlc-spec-writer**: pass the request, my answers, and the analyst's draft requirements.
   → **GATE 2:** show me the spec path, its R#/E# counts, the open questions and the assumptions. Wait for
   my approval or changes. If I answer open questions, have the spec updated before going on.
3. **sdlc-test-writer**: pass the spec path, and the test strategy path if there is one. Tell it to put each test in
   the layer, folder and naming the strategy defines, and to cover the layers its Definition of Done asks for.
   Tell it not to build a reference implementation: it checks that its tests compile against the spec's interfaces
   and fail for the right reason, run against the base branch in a separate git worktree. Continue only if the new
   tests fail for the right reason and the existing tests still pass.
4. **sdlc-implementer**: pass the spec path. If its status is "blocked", or it reports test disputes or spec gaps,
   stop and show them to me.
   - **Steps 3 and 4 in parallel** when the spec fixes the interfaces the tests use (names, signatures, texts):
     the test-writer touches only test files, the implementer only production code, neither reads the other's
     work. When both are done, run the tests: a failure is a code bug (back to the implementer) or a test/spec
     dispute (show me). With a spec that leaves interfaces open, run them one after the other.
5. **sdlc-reviewer** and 6. **/code-review**, **in parallel**, on the same commit.
   - sdlc-reviewer: pass the spec path, the base branch, and the test strategy path if there is one. Tell it to
     check that new tests sit in the right layer and meet the strategy's Definition of Done.
   - /code-review on the branch.
   - Then one fix round: show me the confirmed /code-review findings together with the reviewer's verdict, and
     once I agree, send both lists to sdlc-implementer at once. Review again (both, in parallel). If it still
     fails, stop and show me.
   If the repo has an API contract (`.api-contract.yml` or a committed OpenAPI spec), also run **/mms-api-check**
   and include its verdict and any breaking changes at gate 3.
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

### Bug pipeline
1. **sdlc-debugger, one step at a time** (its Process has 8 steps: reproduce, locate, root cause, regression test,
   fix, verify, siblings, commit). Pass the symptom, how to trigger it, any logs, the test strategy path if there
   is one, and "step 1". Tell it to follow the strategy's regression policy: the regression test goes at the lowest
   layer that would have caught the bug.
   → **GATE after every step:** show me its step report (what it found, with evidence, files changed, what
   the next step will do). Wait for my go-ahead or my corrections. Then resume **the same agent** with SendMessage
   ("continue with step N", plus what I said), so it keeps its findings. If it can't be resumed, start a new one
   and pass the earlier step reports.
   - If I say "run to the end", "skip the stops" or "run to step N", pass that ("all steps" / "steps N-M")
     and stop only where I said.
   - If it couldn't reproduce the bug, or it reports a problem with an earlier step, stop and show me.
2. **sdlc-reviewer** and 3. **/code-review**, **in parallel**: pass the reviewer the base branch, the spec path if
   the debugger named a violated R#/E#, and the test strategy path if there is one. One fix round with both
   lists, as in the feature pipeline, then **GATE:** a summary as in gate 3, and the tidy as in feature step 8 (slug:
   the spec's slug if the debugger named a spec, else the branch name after its last `/`). If the debugger says a spec
   was wrong, offer to update it with sdlc-spec-writer.

### Throughout
- Each agent only knows what you pass it. Give it the spec path and the facts it needs, not the whole conversation.
- Models: run sdlc-analyst and sdlc-doc-writer on Sonnet (reading code, writing docs). Spec writer, test writer,
  implementer, debugger and reviewer stay on the default (Opus).
- After each stage, report in 2–4 lines: the stage, its status, and anything I need to know. Keep the full
  agent reports for the gates or when I ask.
- If an agent goes against its own rules (e.g. the implementer edited tests, or the test-writer touched code),
  stop and tell me. Don't continue as if nothing happened.
- Never skip a gate, even when everything looks fine. At gates 1 and 2: when every question has a
  recommendation and none touches money, data loss, privacy or security, you may go on with the recommendations
  and list each choice in the stage report, so I can correct it. Otherwise wait for my answers.

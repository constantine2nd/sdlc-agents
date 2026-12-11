# Process proposals

Collected on 1 December 2026 from the Known issues of four pipeline runs in `transcribe-android` (read-aloud feature,
increments 1, 2a, 2b, 2c). Each item names its sources: the spec in `transcribe-android/docs/specs/` and its K number.
Nothing here is applied yet; each item is a separate change.

Sources: `article-tts-core.md` (core), `article-tts-presets.md` (presets), `article-tts-voice-list.md` (voice-list),
`article-tts-try-trim.md` (try-trim).

## PIPELINE.md

1. **Start the session in the target repository**, or pass the repository path to everything that reads git state.
   With the session in another folder (`novinarstvo`), the guard named the wrong branch, /code-review looked in the
   wrong repository, and the reviewer's `git-fold-fixups --show` was refused. (core K11, presets K11, try-trim K8)
2. **Call /code-review with the repository path and read-only:** "do not check out, switch or stash; use `git show` /
   `git diff`", or run it in its own worktree. It once switched branches while sdlc-reviewer worked in the same tree.
   (try-trim K4, K9; voice-list K5 confirms the path part works) **Done in part** (branch `docs/parallel-rule`):
   step 5 says /code-review only reads, and HEAD, branch and status are checked after both reviews. The repository
   path part is still open.
2a. **Parallel test writer and implementer in one tree.** In attested-capture the implementer once built against
    half-written tests, and the test writer could not run `tools/verify-m2.sh` because the stack was the
    implementer's; the Secure-cookie login bug then cost a round. (attested-capture m2-enrollment-backend retro item
    3) **Done** (branch `docs/parallel-rule`): parallel only when no test needs the shared stack, the implementer
    builds only production code meanwhile, and otherwise the test writer goes first and runs its own tests. Separate
    worktrees were left out: copying files back between trees adds work and risk.
3. **Fix round:** nits go to Known issues by default; only important findings and the reviewer's FAILs are fixed.
   (core K12; later runs needed 1–2 rounds instead of 3) **Done** (branch `docs/spec-size`): the orchestrator
   proposes it in the fix round, and the person can move any finding.
3a. **Spec size and re-reads.** attested-capture's M2 spec reached 2,640 lines (Design 911, Requirements 355); its
    three amendments were already short sections at the top (15-22 lines), and every round had three agents read
    the whole spec again; the spec writer alone ran 7 times. (attested-capture m2-enrollment-backend retro item 5)
    **Done** (branch `docs/spec-size`): the spec writer's amendment format (in-place edits plus a Places table) is a
    rule, re-runs after an amendment read only those places, and the analyst calls a request large past about 25
    R# or several components. Separate amendment files were not needed: the size is in the spec itself.
4. **Analyst brief:** include the paths of reference scripts outside the repository. (presets K13)

4a. **Project commit prefix.** attested-capture's commit hook wants `M<n>: ` first; the run used
    `M2: spec: <slug>` and so on, and git-fold-fixups folded them. (attested-capture m2-enrollment-backend retro item
    2) **Done** (branch `docs/commit-prefix`): PIPELINE.md's Commits has a "Project prefix" rule, and
    `tests/test_fold_fixups.py` folds prefixed subjects.

4b. **Design review for security specs.** The forged-chain hole in attested-capture's M2 was in the approved spec
    and was found only by /code-review, two rounds in. (attested-capture m2-enrollment-backend retro item 4)
    **Done** (branch `agents/design-review`): the new read-only agent sdlc-design-reviewer runs before gate 2 when
    the spec touches security or data, and again for an amendment that changes such a requirement; its findings
    always wait for the person. Its READY / NEEDS CHANGES verdict shows as "-" in `bin/pipeline-runs`.

## Guard (`hooks/sdlc-agents/guard.py`)

5. **Word match:** do not match inside heredoc bodies and string literals, and name Write/Edit in the denial message.
   Five denials in four runs: "commit" in test file content, `waits.push`, `opts.push`, `.push(` in a grep and in a
   `node -e`. (core K1, presets K4, try-trim K5)
   A sixth on 3 December 2026 (webpidat, ticket-043-wildcard-search): `history.push` in the implementer's script for
   frontend edits; it then made the same edits with Edit. The agent files now allow that after a word-match denial
   (branch `docs/word-match-edit-exemption`).
   Four more on 11 December 2026 (attested-capture, m2-enrollment-backend retro item 1): `.githooks/commit-msg` in a
   `cat` and a `diff`, a spec anchor holding `commit` in a loop, and prose with "commit" in a heredoc.
   **Done in part** (branch `guard/commit-word`): in rules 1, 2 and 5 a word right after `.`, `/` or `-` no longer
   counts (except after `git-`), `sed -n <n>,<m>p`, `sort`, `uniq`, `cut`, `tr` and `nl` count as read-only, and the
   push and commit denials name Edit and Write. Three of the four attested-capture denials now pass. Still open:
   heredoc bodies and string literals are matched; a match there would also hide a real commit in a script, so the
   Edit/Write route stays the answer.
6. **Branch check:** read the branch from the repository the command works in, not the session's folder. (core K11)
7. **`git-fold-fixups --show` chained with `;`** is refused: allow a read-only chain, or say in the agent files to run
   it as a single command. (presets K10)

## Agent files

8. **sdlc-spec-writer:** implementation steps never assign files under the test paths to the implementer (it conflicts
   with the parallel test-writer/implementer split). (presets K12) **Done** (branch `docs/parallel-rule`), with an open
   question for an acceptance script outside the test paths.
9. **sdlc-spec-writer:** check a new rule against the existing R#/E# it touches before writing it; a rule added in a
   final round contradicted R16. (try-trim K10)
10. **sdlc-test-writer:** use `String.fromCodePoint` for invisible characters; the Write tool turns `\u` escapes into
    raw characters. (core K14)
11. **sdlc-doc-writer:** check each stated fact (keys, limits, labels) against the code, or list what was not checked.
    (voice-list K6; it worked in try-trim)

## Tools

12. **`bin/pipeline-runs`:** take the verdict only from sdlc-reviewer reports; it showed the analyst as FAIL.
    (try-trim K11) **Done** (branch `fix/run-log-rounds`): only sdlc-reviewer and sdlc-design-reviewer give a
    verdict, and a verdict in a report's first line counts. Also from attested-capture (retro item 6, first dropped):
    the test writer showed 8.2 hours because a tool result came 6.8 hours after its call, inside a round. A gap over
    15 minutes inside a round is now idle; the test writer shows 80 minutes active, and each round's times are kept
    for a timeline.

## Project (not this repository)

13. **`transcribe-android/CLAUDE.md`:** allow a pipeline branch squashed to `main` with one imperative subject, as done
    in all four runs. (core K13)

# Personal instructions

## Feature pipeline (sdlc- agents)

When I ask to "run the feature pipeline for X", "run the bug pipeline for Y", or to run part of it
("from spec to review"), run the stages below in order. Use the personal `sdlc-` subagents, one at a time,
except where a step below says to run two in parallel.
A project's own CLAUDE.md overrides this section where they conflict.

### Roles
- **I am the product owner:** I decide what is built and whether it is accepted (gates 1, 2 and 3, and every stop),
  and I push and merge.
- **You, the main session, are the orchestrator (delivery manager):** you decide how the work flows (which agent
  runs next, what it is told, where a finding goes, when to stop), you commit, you check the agents' claims and you
  keep the record. You decide a product question only where these instructions let you (gates 1 and 2, see
  Throughout).
- **The sdlc agents are the team:** each does one job and knows only its brief. Feedback goes up through you
  (agent report → you → me) and decisions come down through you (me → you → the agent's brief). Agents never see
  each other's work unless a step says so: you are the only channel.

### Orchestrator rules
1. **Route, verify and commit; don't produce.** During a run, never edit code, tests, specs or docs yourself: send
   the change to the agent whose role it is. Edit directly only when I ask for it, and say that you did.
2. **Verify before you commit or show.** Check an agent's claims against the files: that a spec edit is really in
   the file before committing it, that the files changed are the ones reported, and that the tests pass. Reproduce a
   security or data-loss finding yourself before you show it to me. When the guard changes, compare its decisions
   with the base branch's guard.
3. **Quote, don't only summarise, at gates.** Quote the key claims, numbers and verdicts word for word, and say
   what you left out. Give me the full report when I ask.
4. **State lives in files.** Decisions, amendments, known issues and process notes go into the spec, the commits
   or the run log, never only into this conversation, so a run can be resumed after the conversation is lost.
5. **Never pass on a property of a secret.** A brief, a spec, a commit or a report may say that a secret is too
   short or has characters outside a set, never what it starts with, what it equals or where it matched (a host name,
   a word). Merged specs are never edited, so such a hint stays for good. To check a match, use masked output only.

### Before starting
- Run `/git-state`. Don't start on `main` or with uncommitted changes. Suggest a new branch (the project's
  `/project-start-change` skill if it has one), and wait for me to agree.
- **Is the branch's PR merged?** Before a fix round, a tidy, or any push of a branch that was pushed before, run
  `git fetch` and `gh pr list --head <branch> --state merged`. If it lists a PR, the branch is done: never tidy or
  force-push it. Show me, and treat the change as after merge (see "Changes during and after a run"): a new branch
  from the updated base. I may merge a pushed branch at any time, also while a run is still going.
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

### Commits
The sdlc agents don't commit: the guard denies it to all of them except sdlc-api-contract, a one-off setup agent
outside the pipelines. The guard is a word match, not a shell parser, and can be got around (see the README's
"What it does not do yet"); the HEAD check below is the backstop. You commit their work, in the main session.
- **One commit per stage, with a fixed subject and no body.** Feature pipeline: `spec: <slug>` (spec writer),
  `tests: <slug>` (test writer), `feat: <slug>` (implementer), `docs: <slug>` (doc writer). Bug pipeline:
  `tests: <slug>` (the regression test), `fix: <slug>` (the fix), `docs: <slug>` (documentation files), and
  `spec: <slug>` if the spec writer updates a spec. `<slug>` is the feature slug; in the bug pipeline, see its step 1.
- **Project prefix.** If the project's CLAUDE.md or commit hook wants every subject to start a certain way (for
  example `M2: ` for the milestone), put that text, the `<project-prefix>`, before every stage subject:
  `M2: spec: <slug>`, `M2: feat: <slug>`. `--fixup` then gives `fixup! M2: spec: <slug>`, and git-fold-fixups needs
  nothing else. Fix the prefix before the first commit of the run and use it for every commit of the run; if the
  project leaves its value open (which milestone), ask me at gate 1. Without such a rule the prefix is empty.
- **Slug rule.** Before the first commit of a run, check that the slug starts with a letter or digit, has only
  letters, digits, `.`, `_` and `-`, and that `git check-ref-format "refs/tags/sdlc/<slug>/raw"` succeeds. Then check
  that no tag is in the way of `sdlc/<slug>/raw` (git-fold-fixups would refuse the slug): this read-only command must
  print nothing:
  `git for-each-ref --format='%(refname)' refs/tags/sdlc | awk -v c='<slug>' '$0 == "refs/tags/sdlc" || $0 == "refs/tags/sdlc/" c || $0 == "refs/tags/sdlc/" c "/raw" || index($0, "refs/tags/sdlc/" c "/raw/") == 1'`
  If it prints `refs/tags/sdlc`, stop and show me: no slug can work until that tag is gone. If any other check fails,
  stop and ask me for one.
- **When.** Commit a stage when the pipeline moves past it; the steps below say where. While you stop to show me
  something about an agent's work, leave that work uncommitted, and commit it once my answer lets the pipeline go on.
  A run that changed no file gets no commit, never an empty one.
- **Explicit paths only:** `git add -- <path>...` with the reported files that belong in that commit, then
  `git commit -m "<subject>"`. Never `git add -A`, `git add .` or `git commit -a`. One role per commit.
- **Check before each commit** that `git status --porcelain --untracked-files=all` lists exactly the reported files
  that are not committed yet, and that HEAD is still the commit you made last (at the start: the branch tip when the
  run began; after a tidy: the new branch tip). Otherwise (a file no report lists, a listed file with no change, a
  commit you didn't make) stop and show me. Don't commit such files, and never rewrite or drop a commit you didn't
  make.
- **Every later change is a fixup.** Once a role has its stage commit, every further change from that role (a fix
  round, a test dispute, a spec update, a change I ask for at a gate) is committed as `git commit --fixup=<hash>` of
  that stage commit, never as a plain commit. A role's first change is always its stage commit, wherever it comes, so
  a fixup always has a target. Commit each fixup right after the agent's run, before the next agent starts.
- **Find a stage commit by its exact subject** (`<prefix>` is `spec`, `tests`, `feat`, `fix` or `docs`; `<base>` is
  the base branch, `main` unless I named another; `<project-prefix>` as above, often empty):
  `git log --format='%H%x09%s' <base>..HEAD -- | awk -F '\t' -v want='<project-prefix><prefix>: <slug>' '$2 == want { print $1 }'`
  It must print exactly one hash. None or more than one: stop and show me.
- **Why never a plain commit:** a plain commit after a stage commit that touches the same file makes the later fold
  conflict, so git-fold-fixups refuses ("the rebase stopped at …") and the history can't be tidied without me.
- **Roles by path**, as git-fold-fixups sorts them (paths from the repository root; the first match wins): spec, under
  `docs/specs/`; tests, a match for a pattern in the project's `.sdlc/test-paths` (used as written) or, without that
  file, the guard's default test paths (`DEFAULT_TEST_PATHS` in `~/.claude/hooks/sdlc-agents/guard.py`: test folders,
  `*.test.*`, `test_*.py`, `*_test.go`, `*Test.java`, …; never a Markdown (`.md`) file under the top-level `docs/`
  folder other than `docs/specs/`, so `docs/testing/test-strategy.md` is docs); docs, a file name starting with
  `README` or `CHANGELOG` in any folder, or a path under the top-level `docs/` folder; code, everything else, other
  `*.md` files included.
- **One git-fold-fixups role per commit:** spec, tests, or code and docs together. In the feature pipeline, the spec
  writer's files must be spec, the test writer's tests, and the implementer's and the doc writer's code or docs. A
  file outside its agent's role broke that agent's rules: stop and show me, and commit it only as I say. A fixup that
  mixes roles then needs `--allow-mixed` for git-fold-fixups, `--show` included. In the bug pipeline, split by role (see
  there).
- **After committing fixups,** run `~/.claude/bin/git-fold-fixups <slug> --show` (with `--base <base>` if the base is
  not main or master). If it refuses, show me the reason and stop.
- **Hooks:** if a commit hook fails, show me its output and stop; never use `--no-verify`.
- **A branch from a remote base tracks the base:** `git switch -c <branch> origin/<base>` sets `origin/<base>` as its
  upstream, so a plain `git push` from it would push to the base. Use `git switch --no-track -c <branch> origin/<base>`,
  or `git branch --unset-upstream` right after, and push with explicit refs
  (`git push origin refs/heads/<branch>:refs/heads/<branch>`).
- If a project's CLAUDE.md tells the agents to commit, the guard still denies it: commit as described here.

### Feature pipeline
1. **sdlc-analyst**, always, also for a small request: pass my request word for word.
   → **GATE 1:** show me its questions (blocking ones first, with its recommendations), the related specs and the
   draft R#/E#. Wait for my answers. If it says the request is large, suggest how to split it.
2. **sdlc-spec-writer**: pass the request word for word, my answers, the analyst's draft R#/E# and the related specs.
   The spec names the older specs and IDs it changes; it never edits them.
   - **sdlc-design-reviewer**, before gate 2, when the spec touches security or data (the list that sets
     /code-review to high in step 5): pass the spec path. It reads, changes nothing and gets no commit. Otherwise say
     in the stage report that it was skipped and why; I can ask for it.
   → **GATE 2:** show me the spec path, its R#/E# counts, the open questions and the assumptions, and the design
   review's verdict and findings (blocking first, each with its scenario and proposed change). Wait for
   my approval or changes. The findings I accept go to the spec writer as edits to the draft, and the design
   reviewer runs again on the result if I ask. If I answer open questions, have the spec updated before going on. Once I approve,
   commit `spec: <feature-slug>` (see Commits).
3. **sdlc-test-writer**: pass the spec path, and the test strategy path if there is one. Tell it to put each test in
   the layer, folder and naming the strategy defines, and to cover the layers its Definition of Done asks for.
   Tell it not to build a reference implementation: it checks that its tests compile against the spec's interfaces
   and fail for the right reason, run against the base branch in a separate git worktree outside the repository,
   removed before it reports. Continue only if the new tests fail for the right reason and the existing tests still
   pass; then commit `tests: <feature-slug>` (in parallel with step 4: see there).
4. **sdlc-implementer**: pass the spec path. If its status is "blocked", or it reports test disputes, test gaps or
   spec gaps, stop and show them to me. A test gap (an R# or E# no test covers) goes to sdlc-test-writer, never to
   the implementer. When it is done, commit `feat: <feature-slug>`.
   - **Steps 3 and 4 in parallel** only when both hold: the spec fixes the interfaces the tests use (names,
     signatures, texts), and every test the test writer writes can run without something the implementer also needs (a
     running stack, a database, a fixed port, an acceptance script against the app). The test-writer touches only test
     files, the implementer only production code, neither reads the other's work. Tell the implementer to build and
     run only production code (for example compile main sources, not the test build) until both have reported, since
     the test files may be half written. When both are done, commit `tests: <feature-slug>` with the test writer's
     files, then `feat: <feature-slug>` with the implementer's. Before the first of them, `git status` must list
     exactly the files of both reports, with no file in both, every test-writer file in the tests role and no
     implementer file in the spec or tests role (see Commits); otherwise stop and show me. Then run the tests: a
     failure is a code bug (back to the implementer; its change is a fixup of `feat:`) or a test/spec dispute (show
     me).
   - **One after the other** otherwise: with a spec that leaves interfaces open, or with tests that need the shared
     stack. The test writer goes first and runs every test it wrote, the acceptance scripts included, so it sees a
     test bug (a login, a cookie, a port) before the implementer builds against it; commit `tests: <feature-slug>`,
     then run the implementer. The same choice holds for the test writer and the implementer in a fix round.
     If the test writer may not run them (they need secrets, or an acceptance script wipes data), you make one live
     run yourself, with my OK for the wipe, before the implementer starts; a test bug it finds goes back to the test
     writer as a fixup of `tests:`.
5. **sdlc-reviewer** and 6. **/code-review**, **in parallel**, on the same commit, with every change committed:
   `git status --porcelain --untracked-files=all` prints nothing (otherwise stop and show me).
   - Both read the same working tree, so neither may change it: /code-review reads with `git show` and `git diff`
     and never checks out, switches or stashes. When both are done, HEAD, the branch and `git status` must be as
     they were; otherwise stop and show me before you use either report.
   - sdlc-reviewer: pass the spec path, the base branch, and the test strategy path if there is one. Tell it to
     check that new tests sit in the right layer and meet the strategy's Definition of Done.
   - /code-review on the branch (`/code-review <level> <base>...<branch>`), at an effort that fits the risk:
     - **high** when the change touches security or data: a guard or permission rule, anything that pushes,
       deletes, rewrites history or moves money, authentication, personal data, or a migration;
     - **medium** for other code changes;
     - **low** for a small change (a few lines in one or two files) with no such risk;
     - **skipped** when the change has no code: only the spec, docs or other text files. Say so in the stage report.
     Say the level you chose and why; I can change it. It runs before gate 3, never after: its findings are part
     of the fix round, and gate 3 and the tidy assume the review is done. Running it again on the pushed pull
     request is my choice; what it finds then is a new request.
   - Then one fix round: show me the confirmed /code-review findings together with the reviewer's verdict, with
     where each one goes, and once I agree. Propose to fix the important findings and the reviewer's FAILs, and to
     record nits as known issues in the spec (through the spec writer); I can move any of them:
     - **code bugs** (the code does not do what the spec says): send them all to sdlc-implementer at once; commit
       its changes as a fixup of `feat: <feature-slug>`;
     - **spec gaps** (the spec itself is wrong or incomplete, the requirements stay): the spec writer amends the
       spec (fixup of `spec:`), show me the amendment's assumptions, then the test writer and the implementer run
       again for it (fixups of `tests:` and `feat:`). Brief them to read the spec's Summary, the new "Amendment <n>"
       section and the places its table lists, and the rest only where those refer to it, not the whole spec;
     - **scope changes** (a requirement is added or dropped): back to the analyst first (see "Changes during and
       after a run"), then as for a spec gap.
     Review again (both, in parallel). If it still fails, stop and show me: another round happens only if I say so.
     From the second review on, review only the fix round's diff, and propose nits that only change wording (log or
     INFO text, comments) as known issues in the spec, not as another round.
   If the repo has an API contract (`.api-contract.yml` or a committed OpenAPI spec), also run **/mms-api-check**
   and include its verdict and any breaking changes at gate 3.
7. **sdlc-doc-writer**: pass the spec path and the base branch. Then commit `docs: <feature-slug>`.
   → **GATE 3:** show me a summary: the commits on the branch (`git log --oneline <base>..HEAD`), R#/E# coverage,
   test results, the assumptions made along the way, and docs changed. If the branch has `fixup!` commits, add the
   preview from `~/.claude/bin/git-fold-fixups <feature-slug> --show`. Don't push or open a PR. I do that (or the
   project's `/project-integrate`).
   Add the **overview**: run `~/.claude/bin/pipeline-report <feature-slug> --repo <repository> --base <base>`, give me
   the path it prints, and quote its summary line and agents table. It writes outside the repository, so it is
   never committed.
   Add the **retro**: process notes per agent from this run (guard denials, work-arounds, claims that turned out
   false, rounds needed, slow or costly stages from the overview), each with your proposal: a known
   issue for the pipeline (a change to an agent file, PIPELINE.md, the guard or git-fold-fixups) or drop it. The ones I
   keep go into the spec's "Known issues" through the spec writer, as a fixup of `spec:`, before the tidy.
8. **Tidy the history**, only if the branch has `fixup!` commits and only after my OK at gate 3: run
   `~/.claude/bin/git-fold-fixups <feature-slug>` yourself, in the main session (sdlc agents may only run its
   `--show`; the guard denies the rest).
   It folds each fixup into its commit, keeps the raw history as the tag `sdlc/<feature-slug>/raw`, and moves the branch
   only if the files are identical and the tests pass. It reads the test command from the project's `.sdlc/test-cmd`;
   if there is none, pass the command the reviewer ran with `--test-cmd "<command>"`. Use `--no-tests` only if I ask.
   Show me its summary as printed. If it refuses, show me the reason and stop: it changed nothing. Never run the push,
   keep or drop commands it prints; they are mine. To undo, I run the `git reset --hard` line it prints. The stage
   commits have the fixed subjects from Commits and every fixup names one of them, so each fixup folds into its own
   stage.

### Bug pipeline
1. **sdlc-debugger, one step at a time** (its Process has 8 steps: reproduce, locate, root cause, regression test,
   fix, verify, siblings, hand-over). Pass the symptom, how to trigger it, any logs, the test strategy path if there
   is one, and "step 1". Tell it to follow the strategy's regression policy: the regression test goes at the lowest
   layer that would have caught the bug.
   → **GATE after every step:** show me its step report (what it found, with evidence, files changed, what
   the next step will do). Wait for my go-ahead or my corrections. Then resume **the same agent** with SendMessage
   ("continue with step N", plus what I said), so it keeps its findings. If it can't be resumed, start a new one
   and pass the earlier step reports.
   - If I say "run to the end", "skip the stops" or "run to step N", pass that ("all steps" / "steps N-M")
     and stop only where I said.
   - If it couldn't reproduce the bug, or it reports a problem with an earlier step, stop and show me.
   - **Commits** (see Commits).
     - **Slug**, fixed before the first commit of the run. Start from the spec's slug if the debugger has named a spec
       by then, else the branch name after its last `/`. Use the first of `<stem>`, `<stem>-fix`, `<stem>-fix-2`,
       `<stem>-fix-3`, … that no stage commit in `<base>..HEAD` uses (no subject
       `<project-prefix><prefix>: <candidate>`), for which the tag check of the slug rule (with `<candidate>` for `<slug>`) prints nothing, and
       that passes the rest of the slug rule. If the tag check prints `refs/tags/sdlc`, stop and show me. Use it for
       every commit of the run and for the tidy.
     - **Roles by path** (see Commits): tests files go to `tests: <slug>`, docs files to `docs: <slug>`, code files
       to `fix: <slug>`. A spec file changed by the debugger: stop and show me.
     - **When.** When you move on after a debugger run (my go-ahead at a step gate, or the end of a run I told you
       not to stop in), commit what is due and not committed yet, in this order: `tests: <slug>` once step 4 is done
       (the tests files changed so far), then `fix: <slug>` once step 6 is done (the code files from steps 4 to 6),
       then `docs: <slug>` (the docs files from steps 4 to 6, if any). A change to a file that is already in a
       commit is a fixup of that commit's role, for example a step-6 change to the regression test is a fixup of
       `tests: <slug>`. If no step-4 file is a tests file, stop and show me before committing: the regression test
       must sit in a test path (or the project adds its path to `.sdlc/test-paths`).
     - Take the file lists from the step reports, or from the step-8 hand-over after a run of several steps. The
       hand-over lists each file once, under the last step that changed it; the role still comes from the path.
2. **sdlc-reviewer** and 3. **/code-review**, **in parallel**, on a clean tree as in feature step 5, and read-only as
   there: pass the reviewer the base branch, the spec path if the debugger named a violated R#/E#, and the test
   strategy path if there is one. One fix round with both lists, as in the feature pipeline. Its changes are fixups
   split by role (see Commits): test files of `tests: <slug>`, documentation files of `docs: <slug>`, the rest of
   `fix: <slug>` (a role with no commit yet gets its stage commit instead). Then **GATE:** a summary and retro as in
   gate 3, and the tidy as in feature step 8 (slug: the one the commits use). If the debugger says a spec was wrong,
   offer to update it with sdlc-spec-writer.

### Changes during and after a run
- **During a run** (until the PR is merged), a change I ask for, or one a review needs, is an amendment to the
  same spec: the spec writer amends it, the stages it affects run again, and each change is a fixup of its role's
  stage commit. An amendment that changes a security or data requirement goes to sdlc-design-reviewer before the
  test writer and the implementer run, with the amendment's section named in the brief. It is not a new request and starts no new pipeline.
- **Back to the analyst when the scope changes**, at any stage before merge: a requirement is added or dropped, the
  change reaches code or specs the analyst has not looked at, or my answers raise new questions. Resume the same
  sdlc-analyst (SendMessage) with the change; it returns only the delta: new or changed R#/E#, related specs and
  questions. Show me the delta as a gate (as gate 1), then the spec writer amends the spec. A clarification or a
  design fix that leaves the requirements as they are goes straight to the spec writer. At each such gate, say which
  path you took, so I can overrule it.
- **After merge**, a change is a new request: a new run from sdlc-analyst (or the bug pipeline for a defect), with
  its own slug, branch and spec. Known issues and to-do lists start nothing by themselves; a run starts only when I
  ask for it.
- **Merged specs are a record and are never edited.** The new spec names the specs and IDs it changes (for example
  "changes commit-ownership K1"); find the chain by searching the specs folder.

### Throughout
- Each agent only knows what you pass it. Give it the spec path and the facts it needs, not the whole conversation.
  The analyst's report is the one hand-off that is not a file: pass its draft R#/E#, related specs and my answers
  to the spec writer as written.
- Models: run sdlc-analyst and sdlc-doc-writer on Sonnet (reading code, writing docs). Spec writer, design
  reviewer, test writer, implementer, debugger and reviewer stay on the default (Opus).
- After each stage, report in 2–4 lines: the stage, its status, and anything I need to know. Keep the full
  agent reports for the gates or when I ask.
- If an agent goes against its own rules (e.g. the implementer edited tests, the test-writer touched code, or an
  agent committed), stop and tell me. Don't continue as if nothing happened.
- Never skip a gate, even when everything looks fine. At gates 1 and 2: when every question has a
  recommendation and none touches money, data loss, privacy or security, you may go on with the recommendations
  and list each choice in the stage report, so I can correct it. Otherwise wait for my answers. A design review
  finding is about security or data, so it always waits for me.

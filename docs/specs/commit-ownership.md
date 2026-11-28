# The orchestrator commits each stage; the agents don't commit
Status: approved at gate 2; Amendment 1 (no work-arounds of a guard denial); Amendment 2 (fix round after review); Amendment 3 (word rules for push and commit); merged with known issues (see "Known issues"); README limits text corrected at gate 3 · Author: sdlc-spec-writer · Date: 2026-11-28

Amendment 1 adds R25, R26, E24, E25, two test-plan rows and the "Amendment 1" section. It changes R5, one goal, one
non-goal, the Files table and one acceptance criterion. Changed or new items are marked (A1). The user answered
Amendment 1's open question 4: R25 is two lines, the second one saying that the Read, Grep or Glob tool is not a
work-around.

Amendment 2 is the fix round after both reviews, at 46be149. It adds R27-R30, E26-E38, five test-plan rows and the
"Amendment 2" section. It changes these items:
- the requirements R4, R9, R11, R12, R16, R20, R22 and R25;
- the guard design, the debugger text, the PIPELINE.md Commits section, its parallel step and its bug-pipeline
  commits, and the README limits bullet;
- several test rows, one non-goal, and the acceptance criteria.
Changed or new items are marked (A2).

Amendment 3 is the user's choice after the A2 re-review, at e3998b0. A2's git-option regex backtracked
exponentially, and it still had bypasses. A3 replaces it with strict word rules, like rule 4, and makes rule 4's own
trigger linear. It adds R31, R32, E39-E44, four test-plan rows and the "Amendment 3" section. It changes these items:
- the requirements R4, R6, R20, R22, R26 and R27;
- the guard design, the debugger hand-over, one line of the bug pipeline, the README guard and limits text, and
  README_A1;
- E20, E26-E29, several test rows, one goal, one non-goal, the acceptance criteria and the assumptions.
Its items are marked (A3).

At gate 3, at f80448d (124 tests pass, the spec review passed), the branch merges with the issues listed in "Known
issues". That section adds no requirement. (G3) At a3a47fd the README limits text was corrected so that it does not
overclaim. A3's text said "Quoted values, git's own options and line continuations do not help", which K2 and K3
show is false. That correction changes R22, R26, the A3 goal, the README design text, the Readme test row, K7 and
one assumption, each marked (G3).

## Summary
The pipeline agents stop committing. The orchestrator (the main Claude Code session) commits each stage's work as one
commit with a fixed subject (`spec: <slug>`, `tests: <slug>`, `feat: <slug>` or `fix: <slug>`, `docs: <slug>`). It commits
every later change from a role as `git commit --fixup=<hash>` of that role's stage commit, so `bin/sdlc-tidy` (spec 1,
merged) can fold the history at gate 3. A new guard rule denies `git commit` to every sdlc agent except
sdlc-api-contract. That also closes known issue K1 of docs/specs/tidy-history.md: an agent's commit whose message
mentioned pull, rebase or sdlc-tidy was denied, and no one was told to make it instead. (A1) Every agent file also
tells the agent not to work around a guard denial, so a prompt rule backs the hook. Reading with the Read, Grep or
Glob tool instead of a denied read-only command does not count as a work-around. (A3) The push and commit rules are
strict word rules, like rule 4. They do not try to understand git's command line.

This is spec 2 of 2. It changes the guard, the agent files, PIPELINE.md, the README, and the tests. It does not
change `bin/sdlc-tidy`.

## Context
- **Who commits today.** The test writer commits "Add tests for <feature>" (agents/sdlc-test-writer.md:38-39). The
  implementer makes one commit per step (agents/sdlc-implementer.md:33). The doc writer makes one commit
  (agents/sdlc-doc-writer.md:40). The debugger's step 8 commits the test and then the fix (agents/sdlc-debugger.md:61-62).
  sdlc-api-contract commits its setup in small steps (agents/sdlc-api-contract.md:73, :77, :94). The analyst,
  spec writer, reviewer and test architect never commit. The reviewer is told "Never edit files, stage, commit, or reset"
  (agents/sdlc-reviewer.md:26-27).
- **Agent files.** Every agent has the same "Ground rules" block, including "Never push, never open PRs, never commit to
  main." (for example agents/sdlc-test-writer.md:21-25). A "Rules" section follows (agents/sdlc-test-writer.md:27-39,
  agents/sdlc-implementer.md:27-34, agents/sdlc-doc-writer.md:28-40). The debugger has no Rules section. Its ground
  rules end at agents/sdlc-debugger.md:26, its step report is at :41-46, its Process at :48-62 and its final report
  at :68-76. Final reports are numbered lists (agents/sdlc-test-writer.md:45-50, agents/sdlc-implementer.md:40-47,
  agents/sdlc-doc-writer.md:47-52).
- (A1) **Rules sections in all nine agent files**, as of b8f0269. These five have a `## Rules` section:
  sdlc-test-writer (:27), sdlc-implementer (:27), sdlc-doc-writer (:28), sdlc-test-architect (:29) and
  sdlc-api-contract (:79). These four have only `## Ground rules (shared by all sdlc- agents)`: sdlc-analyst (:22),
  sdlc-spec-writer (:21), sdlc-reviewer (:21) and sdlc-debugger (:21). Every one of the nine declares the guard hook in
  its frontmatter (.github/workflows/test.yml:13-18 checks that).
- **Guard, at the base f01c811** (historical; these line numbers are the base's). hooks/guard.py lists its rules in the
  module docstring (hooks/guard.py:6-12). At the base, `COMMIT` was the regex
  `\bgit\b(?:\s+-[cC]\s+\S+)*\s+commit\b` (hooks/guard.py:24). A2 widened that regex, and A3 removed it in favour of
  the word rule (R27). A denial goes through `deny(reason)` (hooks/guard.py:36-42). Only agents whose `agent_type`
  starts with `sdlc-` are governed (hooks/guard.py:149-151). The Bash rules are checked in order: push/PR (rule 1,
  :159-160), commit on main or master (rule 2, :161-162), then rebase/pull/sdlc-tidy (rule 4, :163-166).
  `read_only_use(command)` (hooks/guard.py:85-103) is rule 4's read-only exception. install.sh links the repo's
  `hooks/` folder into `~/.claude/hooks/sdlc-agents` (install.sh:35-36), so a change to hooks/guard.py takes effect at
  once for every agent, including the agents working on this branch.
- **What the base `COMMIT` regex matched** (historical, before A2 and A3; checked with Python 3.10 at the base). It
  denied `git commit -m x`, `git commit --fixup=abc`, `git -C /x commit`, `git -c a=b commit`, `cd x && git commit`,
  `bash -c "git commit -m x"`, `/usr/bin/git commit`, `git commit-tree …` (the match ended at the word boundary before
  `-tree`), `echo git commit` and `grep -n "git commit" README.md`. It did not match `git --no-pager commit`,
  `git 2>/dev/null commit`, `git-commit`, `/usr/lib/git-core/git-commit`, `git -c alias.ci=commit ci`, `git ci`,
  `git merge`, `git cherry-pick`, `git revert`, `git am`, `git stash`, `git add`, `git reset` or
  `git log --grep commit`. The guard as merged decides as the table in Design, "Guard" shows.
- (A2) **Review findings at 46be149** (stage commits 1d31d93, fcb0036, b8f0269, fixups c9cb70c, fcec6be, 46be149; 115
  tests pass; the spec review passed). The guard and its test harness:
  - At hooks/guard.py:26-27, `PUSH_OR_PR` and `COMMIT` share the prefix `-[cC]\s+\S+`, which stops at the first space
    of a quoted value. So `git -C "/home/u/Marko Milic/CV" commit -m x` and `git -c user.name="A B" commit -m x` get
    no decision from rules 2 and 5, and the same holds for `push` and rule 1.
  - tests/test_hooks.py:14-17 starts guard.py with the full `os.environ`, although a clean `GIT_ENV` exists
    (tests/test_hooks.py:39-40), so an inherited `GIT_DIR` changes what `current_branch` sees.

  PIPELINE.md:
  - The bug pipeline takes `fix:` from the step-5 files only (PIPELINE.md:122-129).
  - It sorts files by name, with `*.md` as documentation, which puts this repo's agents/*.md and PIPELINE.md (its
    code) into `docs:`.
  - It reuses the feature's slug on a feature branch, which gives a second `tests: <slug>`.
  - Its slug rule accepts slugs sdlc-tidy rejects (PIPELINE.md:33).

  The debugger file allows code changes only in steps 4 and 5 (agents/sdlc-debugger.md:38). Its step-report item 3
  leaves step 6 open, and its hand-over lists only step-5 fix files (agents/sdlc-debugger.md:65-67).
- (A3) **Re-review findings at e3998b0** (120 tests pass).
  - **Exponential backtracking.** A2's `GIT_WORD`/`GIT_OPTION`/`GIT_PREFIX` (hooks/guard.py:26-32) backtrack
    exponentially, because the named value-taking options also match the generic long-option branch. Measured by the
    spec writer on this branch's `COMMIT`: `git` + n × `--git-dir=v ` + `x` takes 0.009 s at n=14, 0.034 s at 16,
    0.136 s at 18 and 0.549 s at 20, so about ×4 for every two more options. A hook that runs past its timeout does
    not block, so the rule fails open.
  - **Bypasses.** /code-review also found that a backslash-newline before `commit`, an unquoted `$(…)` as an option
    value, and an option that takes a value but is not in the list (`--attr-source HEAD`) all get past A2.
  - **Rule 4 is quadratic.** Rule 4's `GIT_PULL = re.compile(r"\bgit\b.*\bpull\b", re.S)` (hooks/guard.py:79) is
    quadratic, not exponential: on `git` + 5000 × `--git-dir=v ` + `status` (every `--git-dir` holds the word `git`)
    one search takes 1.54 s.
  - **Rule 2's branch.** Rule 2 reads the branch from the payload's `cwd` (hooks/guard.py:66-72), not from a `-C`
    path. This is pre-existing.
  - **Debugger hand-over.** The hand-over could list a file under both steps, and PIPELINE.md stops on a file that is
    in both lists, so a normal run with a step-6 change to the regression test would stop.
- **Guard tests.** tests/test_hooks.py runs guard.py as a subprocess (tests/test_hooks.py:14-23). `GitRepo(branch)`
  makes a throwaway repo (:26-38). `GuardBash.bash` (:42-44) returns only the decision. Today's commit tests are
  `test_commit_on_main_is_denied` (:63-65) and `test_commit_on_a_feature_branch_passes` (:67-69). The latter uses
  sdlc-implementer and so breaks under the new rule. `SDLC_AGENTS` (:73) drives the rule-4 tests.
  `test_read_only_uses_pass` lists `git commit -m "Fix the parser"` as a "no trigger" command (:129).
  `test_mentions_outside_read_only_uses_are_denied` uses three `git commit` commands as carriers for rule-4 words
  (:132-141). In CI the checkout is on `main` for pushes to main (.github/workflows/test.yml:7). So a commit test
  whose cwd is the repo root could hit rule 2 instead of the rule under test. The existing tests use
  `GitRepo("feature/x")` for that reason (:118, :133).
- **Doc tests.** tests/test_tidy.py has `section(text, heading)` (:1346-1357), which returns a section's text with
  whitespace collapsed, and `Docs` (:1360-1392). `Docs` checks that the feature-pipeline section contains
  `~/.claude/bin/sdlc-tidy <feature-slug> --show`, has the tidy run after "GATE 3", and that the bug-pipeline section
  contains `the tidy as in feature step 8` (:1365-1372). `TidyRepo` (:34-164) and `ENV` (:30-31) build throwaway
  repos with no global git config.
- **PIPELINE.md** is the orchestration, written to the main session. Sections: "Before starting" (:10-17), "Test
  strategy" (:19-24), "Feature pipeline" (:26-64), with step 2/gate 2 (:30-32), step 3 (:33-37), step 4 and the
  parallel note (:38-43), steps 5-6 and the fix round (:44-52), step 7/gate 3 (:53-56) and step 8, the tidy (:57-64).
  Then "Bug pipeline" (:66-82) and "Throughout" (:84-94), whose rule about agents breaking their rules is at :90-91.
- **README.md**: the design-rules table (:42-56), with "Clean history, raw kept" (:52) and "Rules that must hold are
  hooks" (:53); the agents table (:60-70), with the debugger row (:68); the guard bullet (:85-91); and "What it does not
  do yet" (:199-217), with the rule-4 limits (:203-206) and K1 (:207-208).
- **sdlc-tidy needs no change.** It treats a commit as a fixup when its subject starts with `fixup! ` (bin/sdlc-tidy:41,
  :61-62). It resolves the target by the subject with every `fixup! ` removed, and an exact match with an earlier
  non-fixup commit comes first (bin/sdlc-tidy:306-317). `git commit --fixup=<hash of "tests: x">` writes the subject
  `fixup! tests: x` (checked with git 2.34.1), which matches `tests: x` exactly. The fixed subjects all contain a space,
  so the hash form (bin/sdlc-tidy:318) never applies to them. Its roles are spec, tests and code/docs (bin/sdlc-tidy:42-43),
  sorted with guard.py's `test_patterns` (bin/sdlc-tidy:266-272). Its slug check is: no `/`, not starting with `-`,
  and `git check-ref-format refs/tags/sdlc/<slug>/raw` (bin/sdlc-tidy:163-169).
- **A stage-commit lookup with `git log --grep` is not exact.** In a scratch repo with git 2.34.1,
  `git log --format=%H --grep='^tests: x$' main..HEAD --` also returned a commit whose subject was `feat: x-more` and
  whose body had the line `tests: x`, because `--grep` matches any line of the message. An exact comparison of `%s`
  returned only the stage commit. A `git worktree add` inside the repository shows up in `git status` as `?? .wt/`.

## Goals / Non-goals
Goals
- The four stage agents (test writer, implementer, doc writer, debugger) never commit, stage or reset. Their reports
  list the files they changed and say that the changes are left uncommitted.
- The guard denies `git commit` to every sdlc agent except sdlc-api-contract, with a reason that tells the agent what to
  do instead.
- PIPELINE.md tells the orchestrator exactly when and how to commit each stage, how to find a stage commit, and that
  every later change is a fixup of its role's stage commit.
- The README describes who commits, the subjects, the new guard rule and its limits, and drops K1.
- Tests: the guard rule, the agent files, the PIPELINE.md and README phrases, the documented lookup command, and that
  sdlc-tidy folds fixups of the fixed subjects.
- (A1) Every agent file tells the agent not to rephrase, split or wrap a denied command, and to stop and report the
  denial instead. It also says that using the Read, Grep or Glob tool instead of a denied read-only command is not a
  work-around.
- (A3, G3; replaces the A2 goal) Rules 1, 2 and 5 are strict word rules, like rule 4, and every guard decision takes
  linear time. These cannot hide `push` or `commit`:
  - quotes and backslashes that wrap a whole word;
  - git's own options and quoted option values;
  - a line continuation between words;
  - a `$(…)` value.
  Splitting the word itself still can (Known issues K2-K4). The bug pipeline sorts files by role the way sdlc-tidy
  does, and its slug never clashes with a slug already on the branch.

Non-goals (do not build these)
- No change to bin/sdlc-tidy. The M19 hint about plain commits goes to a follow-up branch.
- (A3, replaces the A2 non-goal) The outcome of rule 4 does not change: what it denies and why. Only its trigger
  becomes linear (R31). Rules 1, 2 and 5 keep their order and their reasons, but they become word rules (R27). The
  guard parses no git options and no shell, and Q5 of tidy-history is answered this way. Rule 2 keeps reading the branch from the
  payload's `cwd`.
- (A1) No change to the analyst, spec writer, reviewer, test architect or sdlc-api-contract agent files, other than the
  two R25 lines.
- No commit helper script, no hook check of commit subjects, and no run-log change.
- No guard rule for `git add`, `git reset`, `git stash`, `git merge`, `git cherry-pick`, `git revert` or `git am`.
- (A1) No guard change for Amendment 1: the work-around rule is a prompt rule only.
- (A2) No `.sdlc/doc-paths` file or other new configuration: the documentation role has a fixed definition (R28).
- No change to install.sh, .github/workflows/test.yml or docs/specs/tidy-history.md (its K1 stays as the record).
- No renumbering of the feature-pipeline steps: the tidy stays "step 8", which test_tidy.py checks.

## Requirements
Agent files
R1. agents/sdlc-test-writer.md, agents/sdlc-implementer.md, agents/sdlc-doc-writer.md and agents/sdlc-debugger.md must
    each contain the rule bullet RULE (Design, "Agent files"), exactly once, placed as the Design says.
R2. None of these four files may tell the agent to commit. These lines are removed: agents/sdlc-test-writer.md:38-39,
    agents/sdlc-implementer.md:33 and agents/sdlc-doc-writer.md:40. The debugger's step 8 (:61-62) is replaced (R4).
    Checked by three patterns (Design, "Prose test patterns"). The ground-rule line "Never push, never open PRs, never
    commit to main." stays in all four.
R3. The final report of each of the four agents, and the debugger's step report, must contain the phrase
    `(left uncommitted; the orchestrator commits them)` in a "files changed" item (Design, "Agent files").
R4. (A2, A3) The debugger's step 8 must be "Hand over", with the exact text in Design. It lists the files it changed
    as two lists, the regression-test files (step 4) and the fix files (steps 5 and 6). (A3) Each path appears once,
    under the last step that changed it. It changes nothing. Step-report item 3 says that steps 1–3, 7 and 8 change no
    files. Its step-mode rule allows code changes in steps 4, 5 and 6, in step 6 only what verifying the fix needs.
R5. (A1) agents/sdlc-api-contract.md keeps its commit instructions. Its only change is the two R25 lines. It is the
    only sdlc agent that may commit.

Guard
R6. (rule 5, A3) hooks/guard.py must deny a Bash command from an sdlc agent whose `agent_type` is not exactly
    `sdlc-api-contract` when `commits(command)` is true (R27), on any branch. The deny reason is exactly
    `<agent> may not commit: the orchestrator commits each stage (spec:, tests:, feat:/fix:, docs:). Leave your changes in the working tree and report.`
R7. The Bash rules are checked in this order: rule 1 (push/PR), rule 2 (commit on main/master, still applies to every
    sdlc agent, sdlc-api-contract included), rule 5, rule 4. So a governed agent's commit on main gets rule 2's reason,
    and a governed agent's commit whose message mentions rebase, pull or sdlc-tidy gets rule 5's reason, not rule 4's.
    (A3) A commit message with the word `push` gets rule 1's reason, because rule 1 comes first. The module docstring
    lists rule 5 (Design).
R8. The main session (empty `agent_type`) and agents whose name does not start with `sdlc-` stay ungoverned. A commit by
    sdlc-api-contract on a feature branch gets no decision from rule 5.

PIPELINE.md
R9. PIPELINE.md must have a new section `### Commits` (exact text in Design). It defines one commit per stage with a
    fixed subject and no body: `spec: <slug>`, `tests: <slug>`, `feat: <slug>`, `docs: <slug>` (feature pipeline) and
    `tests: <slug>`, `fix: <slug>`, `docs: <slug>`, `spec: <slug>` (bug pipeline). (A2) Before the first commit of a
    run, the orchestrator checks the slug:
    - it starts with a letter or digit;
    - it has only letters, digits, `.`, `_` and `-`;
    - `git check-ref-format "refs/tags/sdlc/<slug>/raw"` succeeds.
    If any check fails, it stops and asks for a slug.
R10. Stage commits are made when the pipeline moves past the stage: `spec:` after the approval at gate 2, `tests:` when
    step 3 is accepted, `feat:` when step 4 is done, `docs:` after step 7. While the orchestrator stops to show the person
    something about an agent's work, that work stays uncommitted until the person's answer lets the pipeline go on. A
    run that changed no file gets no commit, never an empty one.
R11. Commits use explicit paths only (`git add -- <path>...`, then `git commit -m "<subject>"`), never `git add -A`,
    `git add .` or `git commit -a`, with one role per commit. In parallel steps 3 and 4, the test writer's files and the
    implementer's files go into `tests:` and then `feat:`. Before the first of the two, `git status` must list exactly
    the files of both reports, with no file in both. (A2) Every test-writer file must also be in the tests role, and no
    implementer file in the spec or tests role (R28).
R12. (A2) Before each commit, `git status --porcelain --untracked-files=all` must list exactly the reported files that
    are not committed yet. HEAD must still be the commit the orchestrator made last: at the start of the run, the
    branch tip; after a tidy, the new branch tip. Otherwise the orchestrator stops and shows the person. It commits none
    of the unexpected files, and never rewrites or drops a commit it didn't make.
R13. Once a role has its stage commit, every further change from that role (fix round, test dispute, spec update, a
    change asked for at a gate) is committed as `git commit --fixup=<hash>` of that stage commit, right after the
    agent's run. A role's first change is always its stage commit, wherever it comes.
R14. The orchestrator finds a stage commit with exactly this command, on one line in PIPELINE.md:
    `git log --format='%H%x09%s' <base>..HEAD -- | awk -F '\t' -v want='<prefix>: <slug>' '$2 == want { print $1 }'`.
    It must print exactly one hash. With none or more than one, the orchestrator stops and shows the person.
R15. PIPELINE.md must explain why a later change is never a plain commit: a plain commit after a stage commit that
    touches the same file makes the later fold conflict, so sdlc-tidy refuses.
R16. (A2) Every commit holds files of one sdlc-tidy role only, by R28. In the feature pipeline, a file outside its
    agent's role stops the run. It is committed only as the person says. A fixup that mixes roles then needs
    `--allow-mixed` for sdlc-tidy, `--show` included.
R17. After committing fixups, the orchestrator runs `~/.claude/bin/sdlc-tidy <slug> --show`. A refusal stops the run.
R18. A failing commit hook stops the run; `--no-verify` is never used. If a project's CLAUDE.md tells the agents to
    commit, the guard still denies it, and the orchestrator commits as PIPELINE.md says.
R19. sdlc-reviewer and /code-review (feature steps 5-6, bug steps 2-3) start only when
    `git status --porcelain --untracked-files=all` prints nothing.
R20. (A2, A3) Bug pipeline:
    - **Slug.** The slug follows R29 and is used for every commit of the run and for the tidy.
    - **Roles.** Files are sorted by R28: tests → `tests: <slug>`, docs → `docs: <slug>`, code → `fix: <slug>`. A
      spec-role file changed by the debugger stops the run.
    - **Commit points.** After a debugger run the pipeline moves on from (the person's go-ahead at a step gate, or the
      end of a run without stops), the orchestrator commits what is due and not yet committed, in this order:
      1. `tests: <slug>` once step 4 is done: the test-role files changed so far;
      2. `fix: <slug>` once step 6 is done: the code-role files from steps 4 to 6;
      3. `docs: <slug>`: the docs-role files from steps 4 to 6.
    - **Changes to committed files.** A change to a file that is already in a commit is a fixup of that commit's
      role. For example, a step-6 change to the regression test is a fixup of `tests: <slug>`.
    - **No test-role file.** If no step-4 file is in the tests role, the run stops before the first commit.
    - **File lists.** They come from the step reports, or from the step-8 hand-over. (A3) The hand-over lists each
      file once, under the last step that changed it. The role still comes from the path, so a file can't be "in both
      lists". Fix-round changes are fixups split by role. A role with no commit yet gets its stage commit.
    - **Process list.** PIPELINE.md says "hand-over" instead of "commit".
R21. Feature pipeline text: the gate-3 summary lists the commits with `git log --oneline <base>..HEAD`. Step 3 tells
    the test writer to use a worktree outside the repository and remove it before it reports. Step 8 says that each
    fixup folds into its own stage. "Throughout" names "an agent committed" as a broken rule. The existing phrases
    checked by tests/test_tidy.py `Docs` stay.
README.md
R22. (A3, G3) README.md must (exact text in Design):
    - describe rule 5 in the guard bullet, including the phrase "every sdlc agent except sdlc-api-contract". (A3) It
      describes rules 1, 2, 4 and 5 as strict word rules, with their over-blocking;
    - say in the "Clean history, raw kept" row that the agents never commit and the orchestrator does, with the subjects;
    - add the commit denial to the "Rules that must hold are hooks" row;
    - change the debugger row's step list to end with "siblings, hand-over";
    - remove the K1 bullet ("Known issue: until the agents stop committing …");
    - add a bullet to "What it does not do yet" on the limits of the push and commit rules. (G3) It covers:
      - what is not caught: words built at run time, aliases, scripts, commands that commit under another name, and
        the known bypasses inside a word (backslash-newline, `$'…'`/`$"…"`, brace expansion);
      - `gh pr new` and `gh api -X POST …/pulls`;
      - the over-blocking cases: test paths or arguments with the words, and sdlc-api-contract commit messages that
        mention pull;
      - that quotes and backslashes that only wrap a whole word do not help, nor do git's own options;
      - rule 2's branch coming from the folder, not from `-C`.
      It must not claim that quoted values, options and line continuations in general "do not help". It ends with a
      link to this spec's "Known issues".
Tests and compatibility
R23. The new and changed tests follow tidy-history R25: no network, no global git identity, and no global or system
    git config. `python -m unittest discover -s tests -v` picks them up with no CI change.
R24. sdlc-tidy must fold fixups made with `git commit --fixup=<hash>` of the fixed-subject stage commits, in both the
    feature and the bug layout, with no change to bin/sdlc-tidy.
Amendment 1
R25. (A1, A2) Every agent file in agents/ (all nine) must contain these two lines, each exactly once and each a whole
    line (not wrapped). GUARD_RULE comes first and GUARD_RULE_READ on the very next line, as the last two bullets of
    the section given in Design, "Guard work-around rule". A2 replaces both lines (spec review W1 and W2):
    - GUARD_RULE: `- If the guard denies a command, do not rephrase, split or wrap it, or reach its effect another way; stop and report the denial.`
    - GUARD_RULE_READ: `- Reading with the Read, Grep or Glob tool instead of a denied read-only command is allowed and not a work-around; carry on.`
R26. (A1, A3, G3) README.md's limits bullet on the push and commit rules in "What it does not do yet" must contain the
    sentence README_A1, after the sentence on the HEAD check. (G3) The bullet then ends with the link to this spec's
    "Known issues", and nothing else follows README_A1. (A3) README_A1 says "or reach its effect another way":
    `Every agent is also told not to rephrase, split or wrap a denied command to get past the guard, or reach its effect another way; Claude Code's permission classifier, where it is enabled, and the orchestrator's HEAD check are the backstops.`
Amendment 2
R27. (A3, replaces A2's R27) hooks/guard.py's rules 1, 2 and 5 must be strict word rules over the command text with
    every `'`, `"` and `\` removed (rule 4's `QUOTES`). A *word* is a match that has no ASCII letter, digit or
    underscore right before or right after it.
    - **Rule 1** (every sdlc agent) applies when `pushes(command)` is true:
      - the text has the word `push`, or the word `gh`, later the word `pr`, and later the word `create` or `merge`;
      - and `read_only_use(command)` is false.
    - **Rules 2 and 5** apply when `commits(command)` is true:
      - the text has the word `commit`;
      - and `read_only_use(command)` is false.

      Rule 2 then denies when the payload `cwd` is on main or master (every sdlc agent). Rule 5 denies when the agent
      is not sdlc-api-contract.
    The A2 names `GIT_WORD`, `GIT_OPTION`, `GIT_PREFIX`, `PUSH_OR_PR` and `COMMIT` are removed, and no regex in
    guard.py parses git options. The deny reasons and the order of the rules stay as they are.
R28. (A2) PIPELINE.md's Commits section must define the roles by path, the same way sdlc-tidy sorts them. Paths are
    relative to the repository root, and the first match wins:
    1. **spec**: under `docs/specs/`;
    2. **tests**: matches a pattern of the project's `.sdlc/test-paths`, or, without that file, the guard's default
       test paths;
    3. **docs**: a file name that starts with `README` or `CHANGELOG`, in any folder, or a path under the top-level
       `docs/` folder;
    4. **code**: everything else, other `*.md` files included.
    The sdlc-tidy roles are spec, tests, and code with docs together. Every commit holds files of one sdlc-tidy role
    only. In the feature pipeline:
    - the spec writer's files must be spec;
    - the test writer's files must be tests;
    - the implementer's and the doc writer's files must be code or docs.
R29. (A2) Bug-pipeline slug, fixed before the run's first commit. The stem is the spec's slug if the debugger has named
    a spec by then, else the branch name after its last `/`. The slug is the first candidate of `<stem>`,
    `<stem>-fix`, `<stem>-fix-2`, `<stem>-fix-3`, … that meets all of these:
    - (a) no commit in `<base>..HEAD` has the subject `<prefix>: <candidate>` for any of the five prefixes;
    - (b) `git rev-parse -q --verify refs/tags/sdlc/<candidate>/raw` fails;
    - (c) it passes the R9 slug check.
    If the stem itself fails the character rule of R9, the orchestrator stops and asks for a slug.
R30. (A2) tests/test_hooks.py must start guard.py and run_log.py with `GIT_ENV` (the caller's environment without
    `GIT_*` variables, plus `GIT_CONFIG_GLOBAL=/dev/null` and `GIT_CONFIG_NOSYSTEM=1`), merged with the test's own
    `env`. So a `GIT_DIR` in the developer's shell cannot change a decision.
Amendment 3
R31. (A3) Rule 4's trigger "the word `git` followed anywhere later by the word `pull`" must be checked in linear time:
    find the first `\bgit\b`, then search `\bpull\b` from its end (`git_then_pull`). This replaces
    `GIT_PULL.search(text)`. It denies exactly the same commands, because the first `git` leaves the longest rest.
R32. (A3) The guard must decide within 0.5 s, measured as one guard subprocess with interpreter start-up included, on
    each of these commands from a governed agent in a feature-branch repo:
    - `git` + 5000 × ` --git-dir=v` + ` status`: no decision;
    - `git` + 40 × ` --git-dir=v` + ` x`: no decision;
    - `git` + 5000 × ` --git-dir=v` + ` commit`: denied by rule 5.

## Design

### Files
| File | Change |
|---|---|
| `hooks/guard.py` | `MAY_COMMIT`, rule 5 in `main()` between rules 2 and 4, docstring rule 5. (A3) The word rules (`WORD_CHARS`, `COMMIT_WORD`, `PUSH_WORD`, `GH_WORD`, `PR_WORD`, `PR_WRITE`, `pushes`, `commits`, `gh_pr_write`), the linear rule-4 trigger (`GIT_NAME`, `PULL_WORD`, `git_then_pull`). Removes A2's `GIT_WORD`, `GIT_OPTION`, `GIT_PREFIX`, `PUSH_OR_PR`, `COMMIT`, and rule 4's `GIT_PULL`. |
| `agents/sdlc-test-writer.md` | Lines 38-39 → RULE; final report item 6; (A1, A2) the two R25 lines. |
| `agents/sdlc-implementer.md` | Line 33 → RULE; final report item 8; (A1, A2) the two R25 lines. |
| `agents/sdlc-doc-writer.md` | Line 40 → RULE; final report item 1 reworded; (A1, A2) the two R25 lines. |
| `agents/sdlc-debugger.md` | RULE after line 26; step-report item 3; step 8 → Hand over (A3 text); final report item 9; (A1, A2) the two R25 lines; (A2) step-mode sentence. |
| (A1) `agents/sdlc-analyst.md`, `agents/sdlc-spec-writer.md`, `agents/sdlc-reviewer.md`, `agents/sdlc-test-architect.md`, `agents/sdlc-api-contract.md` | The two R25 lines only. |
| `PIPELINE.md` | New `### Commits` section; the Feature and Bug pipeline sections replaced; one Throughout line. (A2) Commits section, parallel bullet and bug-pipeline commits replaced. (A3) One line of the bug-pipeline commits. |
| `README.md` | Guard bullet, two design-rule rows, debugger row, K1 removed, limits bullet; (A1) README_A1; (A3) guard bullet, limits bullet and README_A1 replaced; (G3) limits bullet corrected. |
| `tests/test_hooks.py` | Rule-5 tests; two existing tests adjusted; `SDLC_AGENTS` gains sdlc-api-contract. (A2) `run()` uses `GIT_ENV`; five rows. (A3) four new rows, four changed. |
| `tests/test_commit_ownership.py` (new) | Agent-file, PIPELINE.md and README checks; lookup and tidy integration tests; (A1) two rows; (A2) constants and phrases; (A3) `README_A1` and phrases; (G3) the Readme row's phrases. |

### Conventions to follow
- Guard: rule regexes and sets are module-level constants (hooks/guard.py:23-25, :64-74). Deny reasons say what is
  denied and what to do (hooks/guard.py:160, :162). Rules are listed in the docstring (hooks/guard.py:6-12).
- Tests: unittest, scripts run as subprocesses with `sys.executable` and a timeout (tests/test_hooks.py:14-17).
  Throwaway repos come from `GitRepo` (tests/test_hooks.py:26-38) or `TidyRepo` (tests/test_tidy.py:34-164). Test names
  are sentences, and `# Covers: R#, E#` comments go next to them (tests/test_hooks.py:85, tests/test_tidy.py:1365).
- Doc checks: read the file from `ROOT` and compare against whitespace-collapsed section text
  (tests/test_tidy.py:1346-1366).
- Markdown: lines wrapped near 120 characters, list continuation indented to match the existing text (PIPELINE.md:33-37).

### Guard (R6-R8, R27, R31, A3)
The spec writer ran this code (A3, see Assumptions). It was built from hooks/guard.py at e3998b0 by exactly the five
edits below, run as a hook subprocess on 661 agent × command cases with no mismatch, and run under the branch's 120
tests with the expected 3 failures. Apply the same five edits.

1. Replace the A2 block from `GIT_WORD = ` up to, but not including, `MAY_COMMIT = ` (hooks/guard.py:26-32) with:
```python
WORD_CHARS = "A-Za-z0-9_"  # a word is not touched by one of these on either side
COMMIT_WORD = re.compile(rf"(?<![{WORD_CHARS}])commit(?![{WORD_CHARS}])")  # rules 2 and 5
PUSH_WORD = re.compile(rf"(?<![{WORD_CHARS}])push(?![{WORD_CHARS}])")      # rule 1
GH_WORD = re.compile(r"\bgh\b")
PR_WORD = re.compile(r"\bpr\b")
PR_WRITE = re.compile(r"\b(?:create|merge)\b")
```
2. In the rule-4 constants, replace `GIT_PULL = re.compile(r"\bgit\b.*\bpull\b", re.S)` with:
```python
GIT_NAME = re.compile(r"\bgit\b")
PULL_WORD = re.compile(r"\bpull\b")
```
   In `rule4_violation`, change `or GIT_PULL.search(text)` to `or git_then_pull(text)`.
3. Insert these functions directly before `def main():`:
```python
def git_then_pull(text):
    """Rule 4 trigger: the word git, and later the word pull. Same as \\bgit\\b.*\\bpull\\b, but linear."""
    git = GIT_NAME.search(text)
    return bool(git and PULL_WORD.search(text, git.end()))


def gh_pr_write(text):
    """Rule 1 trigger: the word gh, later the word pr, later create or merge."""
    gh = GH_WORD.search(text)
    pr = gh and PR_WORD.search(text, gh.end())
    return bool(pr and PR_WRITE.search(text, pr.end()))


def pushes(command):
    """Rule 1: the word push, or gh ... pr ... create/merge, in the quote-stripped text, unless plain read-only."""
    text = command.translate(QUOTES)
    return bool(PUSH_WORD.search(text) or gh_pr_write(text)) and not read_only_use(command)


def commits(command):
    """Rules 2 and 5: the word commit in the quote-stripped text, unless plain read-only."""
    text = command.translate(QUOTES)
    return bool(COMMIT_WORD.search(text)) and not read_only_use(command)
```
4. In `main()`, the Bash branch from rule 1 up to, but not including, `if rule4_violation(command):` becomes:
```python
        if pushes(command):
            deny(f"{agent} may not push or open/merge a pull request. Stop and report: the person does that at the final gate.")
        if commits(command):
            branch = current_branch(cwd)
            if branch in ("main", "master"):
                deny(f"{agent} may not commit on {branch}. Stop and report: work happens on a feature branch.")
            if agent not in MAY_COMMIT:
                deny(f"{agent} may not commit: the orchestrator commits each stage (spec:, tests:, feat:/fix:, docs:). "
                     "Leave your changes in the working tree and report.")
```
5. In the module docstring, replace the A2 line "Rules 1, 2 and 5 see git's own options before the command (-c, -C,
   long options), quoted values included." with:
```
  Rules 1, 2 and 5 are strict word rules like rule 4: with quotes and backslashes removed, a command that has the
  word push, the words gh ... pr ... create/merge, or the word commit is denied unless it is a plain read-only
  command. They parse no git options.
```
`MAY_COMMIT = {"sdlc-api-contract"}` stays. `QUOTES` and `read_only_use` are reused unchanged; the functions use them
only at call time. Every new regex is a fixed word with lookarounds or `\b` and nothing that can repeat, and each
`search` runs once. So the guard's run time grows linearly with the command (R32).

What the guard decides (verified; the test rows pin it):

| Command (feature-branch repo) | Governed agent | sdlc-api-contract |
|---|---|---|
| `git -c a=b \` + newline + `commit -m x`, `git -C $(git rev-parse --show-toplevel) commit -m x`, `git --attr-source HEAD commit -m x` | rule 5 | none |
| `git -C "/home/u/Marko Milic/CV" commit -m x`, `git -c user.name="A B" commit -m x`, `git -c 'user.name=A B' commit -m x`, `git --no-pager commit -m x`, `git 2>/dev/null commit -m x` | rule 5 | none |
| `git-commit -m x`, `/usr/lib/git-core/git-commit -m x`, `git co''mmit -m x`, `git co\mmit -m x`, `git commit-tree HEAD^{tree}` | rule 5 | none |
| over-blocking: `git commit-graph write`, `git merge --no-commit x`, `git -c commit.gpgsign=false log`, `git -C "/a b" log --format=commit`, `git -c user.name="A B" log --grep commit` | rule 5 | none |
| `git push`, `git -c a=b \` + newline + `push`, `git -C $(pwd) push`, `git --attr-source HEAD push`, `git -C "/a b" push`, `git -c x="a b" push origin`, `git --no-pager push`, `git pu''sh`, `gh pr create --fill`, `gh pr merge 12`, `gh -R o/r pr create` | rule 1 | rule 1 |
| over-blocking: `git stash push -m wip`, `git commit -m "Add push notifications"` | rule 1 | rule 1 |
| `git status`, `git log --grep commit`, `grep -n "git commit" README.md`, `echo git push`, `grep -n "git push" README.md`, `git log --oneline --grep push`, `pushd /tmp`, `python3 -m unittest tests.test_commit_ownership`, `gh pr view 3`, `git -C "/a b" status`, `git -C "/a b" log --oneline`, `git --no-pager log`, `python3 -c "print('committed')"`, `git add -- x.py`, `git reset HEAD x.py`, `git worktree add --detach ../w main` | none | none |
| on main: `git commit -m x`, `git -C "/a b" commit -m x`, `git -c a=b \` + newline + `commit -m x`, `git -C $(pwd) commit -m x` | rule 2 | rule 2 |
| on main: `git log --grep commit`, `grep -n "git commit" README.md` | none | none |

### Agent files (R1-R5)
RULE, the exact bullet (ASCII apostrophe; it may wrap after "working", as shown):
```
- **Don't commit, stage or reset.** The orchestrator commits your changes; leave them uncommitted in the working
  tree, and list every file you changed in your report.
```
- agents/sdlc-test-writer.md: replace lines 38-39 ("- Commit the tests on the current branch …" and its continuation)
  with RULE. Append to the final report: `6. Files changed (left uncommitted; the orchestrator commits them)`.
- agents/sdlc-implementer.md: replace line 33 ("- Commit on the current branch only …") with RULE. Keep line 34.
  Append to the final report: `8. Files changed (left uncommitted; the orchestrator commits them)`.
- agents/sdlc-doc-writer.md: replace line 40 ("- Commit on the current branch (never main), one commit, …") with RULE.
  Final-report item 1 becomes
  `1. Files changed (left uncommitted; the orchestrator commits them), and one line each on what changed`.
- agents/sdlc-debugger.md:
  - insert RULE after line 26 (the last ground rule);
  - step-report item 3 (:44) becomes
    `3. Files changed in this step (left uncommitted; the orchestrator commits them); none for steps 1–3, 7 and 8`;
  - (A3) step 8 becomes
    ```
    8. **Hand over.** Change nothing. List the files you changed as two lists, each path once, under the last step
       that changed it: the regression-test files (step 4) and the fix files (steps 5 and 6). Check that
       `git status --porcelain --untracked-files=all` shows no other file. The orchestrator commits the test first,
       then the fix.
    ```
  - (A2) in "## Step mode", the sentence "Code changes are allowed only in steps 4 and 5, as below."
    (agents/sdlc-debugger.md:38) becomes
    "Code changes are allowed only in steps 4, 5 and 6, as below; in step 6 only what verifying the fix needs."
  - append to the final report:
    `9. Files changed (left uncommitted; the orchestrator commits them): the regression-test files and the fix files, as two lists`.
- agents/sdlc-api-contract.md: no change for R1-R4. (A1) It gets the two R25 lines.

### Prose test patterns (R2)
In each of the four files, no line may match any of these (Python `re`, `re.I`):
- P1 `^\s*(?:[-*]|\d+\.)\s+(?:\*\*)?commit\b`: a list item that starts with "Commit";
- P2 `\bone commit\b`;
- P3 `\bcommit (?:on|the|it|them|your)\b`.
All of today's commit instructions match at least one of them. RULE, the report items, the hand-over text and the
ground-rule line match none. (A1, A2) Neither R25 line matches any of them.

### Guard work-around rule (R25, R26, A1, A2)
The two lines are separate bullets, ASCII only, and neither may be wrapped. (A2) GUARD_RULE is 128 characters and
GUARD_RULE_READ is 124, each including the leading `- ` (counted by hand; the test compares whole lines, so the length
itself is not tested):
```
- If the guard denies a command, do not rephrase, split or wrap it, or reach its effect another way; stop and report the denial.
- Reading with the Read, Grep or Glob tool instead of a denied read-only command is allowed and not a work-around; carry on.
```
(A2) These replace the A1 lines ("… split or wrap it to get past the guard; stop and report the denial." and "Using the
Read, Grep or Glob tool … is not a work-around."), in place: same files, same position.

Placement: add both lines, in this order, as the **last two bullets** of the named section. They go directly after
that section's current last bullet (after its continuation lines, if it has any), with no blank line before, between
or after them other than the blank line that already ends the section.

| Agent file | Section | Goes after (current last bullet, as of b8f0269) |
|---|---|---|
| agents/sdlc-analyst.md | `## Ground rules (shared by all sdlc- agents)` | `- Use Bash only for read-only commands (git log, git show, ls, `--help`). You don't write files.` |
| agents/sdlc-spec-writer.md | `## Ground rules (shared by all sdlc- agents)` | `- Use Bash only for read-only commands (git log, git show, ls, running `--help`). Write only the spec file.` |
| agents/sdlc-reviewer.md | `## Ground rules (shared by all sdlc- agents)` | `- Use Bash only to inspect and run: … Never edit files,` / `  stage, commit, or reset.` |
| agents/sdlc-debugger.md | `## Ground rules (shared by all sdlc- agents)` | RULE (`- **Don't commit, stage or reset.** …`, two lines) |
| agents/sdlc-test-writer.md | `## Rules` | RULE |
| agents/sdlc-implementer.md | `## Rules` | `- Never use `git reset --hard`, `git clean`, `git push`, or `rm -rf` outside files you created.` |
| agents/sdlc-doc-writer.md | `## Rules` | RULE |
| agents/sdlc-test-architect.md | `## Rules` | `- **Proportionate.** …` (two lines) |
| agents/sdlc-api-contract.md | `## Rules` | `- Pin versions of anything you add (dependencies, plugins, GitHub Actions).` |

For example, agents/sdlc-implementer.md's Rules section then ends:
```
- Never use `git reset --hard`, `git clean`, `git push`, or `rm -rf` outside files you created.
- If the guard denies a command, do not rephrase, split or wrap it, or reach its effect another way; stop and report the denial.
- Reading with the Read, Grep or Glob tool instead of a denied read-only command is allowed and not a work-around; carry on.

## When the spec is unclear
```

(A3) README_A1 changes as R26 says. (G3) It is followed only by the link to "Known issues" (see "README.md").

### PIPELINE.md (R9-R21, R28, R29)
1. (A2) The section `### Commits`, after "### Test strategy" and before "### Feature pipeline", reads in full (it
   replaces the A0/A1 text). The lookup command must stay on one line. A3 does not change it. (G3) The doc writer added
   one sentence after its first sentence, pointing to the README's limits: "The guard is a word match, not a shell
   parser, and can be got around (see the README's "What it does not do yet"); the HEAD check below is the backstop."
   No test pins that sentence.
```
### Commits
The sdlc agents don't commit: the guard denies it to all of them except sdlc-api-contract, a one-off setup agent
outside the pipelines. You commit their work, in the main session.
- **One commit per stage, with a fixed subject and no body.** Feature pipeline: `spec: <slug>` (spec writer),
  `tests: <slug>` (test writer), `feat: <slug>` (implementer), `docs: <slug>` (doc writer). Bug pipeline:
  `tests: <slug>` (the regression test), `fix: <slug>` (the fix), `docs: <slug>` (documentation files), and
  `spec: <slug>` if the spec writer updates a spec. `<slug>` is the feature slug; in the bug pipeline, see its step 1.
- **Slug rule.** Before the first commit of a run, check that the slug starts with a letter or digit, has only
  letters, digits, `.`, `_` and `-`, and that `git check-ref-format "refs/tags/sdlc/<slug>/raw"` succeeds. If not,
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
  the base branch, `main` unless I named another):
  `git log --format='%H%x09%s' <base>..HEAD -- | awk -F '\t' -v want='<prefix>: <slug>' '$2 == want { print $1 }'`
  It must print exactly one hash. None or more than one: stop and show me.
- **Why never a plain commit:** a plain commit after a stage commit that touches the same file makes the later fold
  conflict, so sdlc-tidy refuses ("the rebase stopped at …") and the history can't be tidied without me.
- **Roles by path**, as sdlc-tidy sorts them (paths from the repository root; the first match wins): spec, under
  `docs/specs/`; tests, a match for a pattern in the project's `.sdlc/test-paths` or, without that file, the guard's
  default test paths (`DEFAULT_TEST_PATHS` in `~/.claude/hooks/sdlc-agents/guard.py`: test folders, `*.test.*`,
  `test_*.py`, `*_test.go`, `*Test.java`, …); docs, a file name starting with `README` or `CHANGELOG` in any folder,
  or a path under the top-level `docs/` folder; code, everything else, other `*.md` files included.
- **One sdlc-tidy role per commit:** spec, tests, or code and docs together. In the feature pipeline, the spec
  writer's files must be spec, the test writer's tests, and the implementer's and the doc writer's code or docs. A
  file outside its agent's role broke that agent's rules: stop and show me, and commit it only as I say. A fixup that
  mixes roles then needs `--allow-mixed` for sdlc-tidy, `--show` included. In the bug pipeline, split by role (see
  there).
- **After committing fixups,** run `~/.claude/bin/sdlc-tidy <slug> --show` (with `--base <base>` if the base is not
  main or master). If it refuses, show me the reason and stop.
- **Hooks:** if a commit hook fails, show me its output and stop; never use `--no-verify`.
- If a project's CLAUDE.md tells the agents to commit, the guard still denies it: commit as described here.
```
2. The "### Feature pipeline" section is as in the first version, except that (A2) the parallel-steps bullet of step
   4 reads (A3 does not change it):
```
   - **Steps 3 and 4 in parallel** when the spec fixes the interfaces the tests use (names, signatures, texts):
     the test-writer touches only test files, the implementer only production code, neither reads the other's
     work. When both are done, commit `tests: <feature-slug>` with the test writer's files, then
     `feat: <feature-slug>` with the implementer's. Before the first of them, `git status` must list exactly the
     files of both reports, with no file in both, every test-writer file in the tests role and no implementer file
     in the spec or tests role (see Commits); otherwise stop and show me. Then run the tests: a failure is a code bug
     (back to the implementer; its change is a fixup of `feat:`) or a test/spec dispute (show me). With a spec that
     leaves interfaces open, run them one after the other.
```
   The whole section, for reference (A0 text; only the bullet above changes in A2):
```
### Feature pipeline
1. **sdlc-analyst**: pass my request word for word.
   → **GATE 1:** show me its questions (blocking ones first, with its recommendations) and the draft R#/E#.
   Wait for my answers. If it says the request is large, suggest how to split it.
2. **sdlc-spec-writer**: pass the request, my answers, and the analyst's draft requirements.
   → **GATE 2:** show me the spec path, its R#/E# counts, the open questions and the assumptions. Wait for
   my approval or changes. If I answer open questions, have the spec updated before going on. Once I approve,
   commit `spec: <feature-slug>` (see Commits).
3. **sdlc-test-writer**: pass the spec path, and the test strategy path if there is one. Tell it to put each test in
   the layer, folder and naming the strategy defines, and to cover the layers its Definition of Done asks for.
   Tell it not to build a reference implementation: it checks that its tests compile against the spec's interfaces
   and fail for the right reason, run against the base branch in a separate git worktree outside the repository,
   removed before it reports. Continue only if the new tests fail for the right reason and the existing tests still
   pass; then commit `tests: <feature-slug>` (in parallel with step 4: see there).
4. **sdlc-implementer**: pass the spec path. If its status is "blocked", or it reports test disputes or spec gaps,
   stop and show them to me. When it is done, commit `feat: <feature-slug>`.
   - **Steps 3 and 4 in parallel** … (A2: the bullet above)
5. **sdlc-reviewer** and 6. **/code-review**, **in parallel**, on the same commit, with every change committed:
   `git status --porcelain --untracked-files=all` prints nothing (otherwise stop and show me).
   - sdlc-reviewer: pass the spec path, the base branch, and the test strategy path if there is one. Tell it to
     check that new tests sit in the right layer and meet the strategy's Definition of Done.
   - /code-review on the branch.
   - Then one fix round: show me the confirmed /code-review findings together with the reviewer's verdict, and
     once I agree, send both lists to sdlc-implementer at once. Commit its changes as a fixup of
     `feat: <feature-slug>` (see Commits). Review again (both, in parallel). If it still fails, stop and show me.
   If the repo has an API contract (`.api-contract.yml` or a committed OpenAPI spec), also run **/mms-api-check**
   and include its verdict and any breaking changes at gate 3.
7. **sdlc-doc-writer**: pass the spec path and the base branch. Then commit `docs: <feature-slug>`.
   → **GATE 3:** show me a summary: the commits on the branch (`git log --oneline <base>..HEAD`), R#/E# coverage,
   test results, the assumptions made along the way, and docs changed. If the branch has `fixup!` commits, add the
   preview from `~/.claude/bin/sdlc-tidy <feature-slug> --show`. Don't push or open a PR. I do that (or the
   project's `/project-integrate`).
8. **Tidy the history**, only if the branch has `fixup!` commits and only after my OK at gate 3: run
   `~/.claude/bin/sdlc-tidy <feature-slug>` yourself, in the main session (sdlc agents may only run its `--show`; the
   guard denies the rest).
   It folds each fixup into its commit, keeps the raw history as the tag `sdlc/<feature-slug>/raw`, and moves the branch
   only if the files are identical and the tests pass. It reads the test command from the project's `.sdlc/test-cmd`;
   if there is none, pass the command the reviewer ran with `--test-cmd "<command>"`. Use `--no-tests` only if I ask.
   Show me its summary as printed. If it refuses, show me the reason and stop: it changed nothing. Never run the push
   commands it prints; they are mine. To undo, I run the `git reset --hard` line it prints. The stage commits have
   the fixed subjects from Commits and every fixup names one of them, so each fixup folds into its own stage.
```
3. (A2, A3) The "### Bug pipeline" section reads in full. A3 changes only the last sub-bullet of **Commits**, the one
   starting "Take the file lists":
```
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
     - **Slug**, fixed before the first commit of the run. Start from the spec's slug if the debugger has named a
       spec by then, else the branch name after its last `/`. Use the first of `<stem>`, `<stem>-fix`,
       `<stem>-fix-2`, `<stem>-fix-3`, … that no stage commit in `<base>..HEAD` uses (no subject
       `<prefix>: <candidate>`), for which the tag `sdlc/<candidate>/raw` does not exist
       (`git rev-parse -q --verify refs/tags/sdlc/<candidate>/raw` fails), and that passes the slug rule. Use it for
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
2. **sdlc-reviewer** and 3. **/code-review**, **in parallel**, on a clean tree as in feature step 5: pass the reviewer
   the base branch, the spec path if the debugger named a violated R#/E#, and the test strategy path if there is
   one. One fix round with both lists, as in the feature pipeline. Its changes are fixups split by role (see
   Commits): test files of `tests: <slug>`, documentation files of `docs: <slug>`, the rest of `fix: <slug>` (a role
   with no commit yet gets its stage commit instead). Then **GATE:** a summary as in gate 3, and the tidy as in
   feature step 8 (slug: the one the commits use). If the debugger says a spec was wrong, offer to update it with
   sdlc-spec-writer.
```
4. In "### Throughout", PIPELINE.md:90 becomes (unchanged from the first version)
   `- If an agent goes against its own rules (e.g. the implementer edited tests, the test-writer touched code, or an`
   `  agent committed), stop and tell me. Don't continue as if nothing happened.`

### README.md (R22, R26)
- (A3) The guard bullet in "## Hooks and run log" is replaced as a whole:
```
- [hooks/guard.py](hooks/guard.py) (`PreToolUse`): denies every sdlc agent `git push`, `gh pr create` / `merge` and
  a `git commit` on main or master. It denies `git commit` on any branch to every sdlc agent except
  sdlc-api-contract, the one-off setup agent outside the pipelines: the orchestrator commits each stage (`spec:`,
  `tests:`, `feat:`/`fix:`, `docs:`) and every later correction as a fixup. It also denies every sdlc agent
  `git rebase`, every `git pull`, and any `sdlc-tidy` run other than a plain `sdlc-tidy <slug> --show`. These are
  strict word rules, not a shell parser: with quotes and backslashes removed, a command that has the word `push`,
  `commit` (for the agents that may not commit, and on main or master), `rebase` or `sdlc-tidy`, the word `git`
  followed later by `pull`, or `gh` … `pr` … `create`/`merge` is denied unless it is a plain read-only command (such
  as `cat`, `grep` or `git log`). Over-blocking is on purpose: `git stash push`, `git commit-graph` and a commit
  message that mentions push, rebase or sdlc-tidy are denied too. It denies the implementer any edit to test files or
  `docs/specs/`. Test paths have sensible defaults (test folders, `*.test.*`, `*_test.go`, `*Test.java`, …); a
  project can list its own regular expressions in `.sdlc/test-paths`.
```
- Design-rules row (README.md:52):
  `| **Clean history, raw kept** | The agents never commit; the orchestrator does, one commit per stage with a fixed subject (\`spec: <slug>\`, \`tests: <slug>\`, \`feat: <slug>\` or \`fix: <slug>\`, \`docs: <slug>\`), and every later correction as a \`git commit --fixup\` of that role's stage commit. At the end, after the person's OK, \`sdlc-tidy\` folds the fixups into the commits they fix. The raw history stays as a tag, and the branch moves only if the files are identical and the tests pass. |`
- Design-rules row (README.md:53):
  `| **Rules that must hold are hooks** | A \`PreToolUse\` hook denies, with a reason the agent sees: any push or pull request, a commit on main, a commit by any agent other than the one-off setup agent, and the implementer editing tests or the spec. Rules a hook cannot see (the test writer touching production code) are checked by the reviewer, and the pipeline stops if one is broken. |`
- Debugger row (README.md:68): "…verify, siblings, commit; stops after each step" becomes
  "…verify, siblings, hand-over; stops after each step".
- Remove README.md:207-208 (the K1 bullet).
- (G3) The tagline (README.md:7-8) was reworded by the doc writer so it does not overclaim either. It now says that a
  hook denies the usual ways of pushing, merging or opening a pull request, as a word match that can be got around,
  and links to "What it does not do yet". No test pins its wording.
- (A3, G3) The limits bullet in "What it does not do yet" stays right after the rule-4 limits bullet, which is
  unchanged, and reads in full as below. It is the doc writer's text from the working tree at a3a47fd, with two fixes:
  - the line break inside "Rule 2 reads the branch from" is closed;
  - the last sentence links to this spec's "Known issues", instead of saying the spec has none.
  README_A1 (R26) is its last sentence before that link. It replaces the A3 text, which claimed "Quoted values, git's
  own options and line continuations do not help".
```
- The rules for `push` and `commit` are word matches of the same kind as the rule above, with the same limits: a
  word built at run time, an alias (`git ci`) or a script that commits or pushes without naming it, and commands
  that make commits under another name (`git merge`, `cherry-pick`, `revert`, `am`) are not caught. Also not caught,
  because the word is not whole in the command text: a backslash-newline inside the word (`git com\` + newline +
  `mit`, `git pu\` + newline + `sh`), `$'…'` or `$"…"` inside it (``git com$'m'it``) and brace expansion
  (`git co{m,}mit`). Rule 1 does not catch `gh pr new` (an alias of `create`) or `gh api -X POST …/pulls`. Quotes
  and backslashes that only wrap a whole word do not help, nor do git's own options, because only the word counts.
  Over-blocking is the other side of this: a test command with `push` or `commit` as a word in a path or argument
  (`go test ./internal/push/...`, `pytest tests/push/`) is denied, and so is a sdlc-api-contract commit message
  that mentions pull (rule 4). Rule 2 reads the branch from the folder the command runs in, not from a `-C` path.
  Staging and resetting are forbidden only in the agent files. Before each commit, the orchestrator checks that HEAD
  is still the commit it made last, and stops if an agent committed anyway. Every agent is also told not to
  rephrase, split or wrap a denied command to get past the guard, or reach its effect another way; Claude Code's
  permission classifier, where it is enabled, and the orchestrator's HEAD check are the backstops. Details:
  [docs/specs/commit-ownership.md](docs/specs/commit-ownership.md), "Known issues".
```

### tests/test_hooks.py
- Add a module-level helper `reason(out)` next to `decision` (tests/test_hooks.py:20-23). It returns
  `permissionDecisionReason`, or None when there is no output. Add a `GuardBash` method that returns the reason in the
  same way `bash()` returns the decision.
- `COMMIT_REASON = "{} may not commit: the orchestrator commits each stage (spec:, tests:, feat:/fix:, docs:). Leave your changes in the working tree and report."`
- `GOVERNED = ("sdlc-analyst", "sdlc-spec-writer", "sdlc-test-writer", "sdlc-implementer", "sdlc-reviewer",
  "sdlc-doc-writer", "sdlc-debugger", "sdlc-test-architect", "sdlc-other", "sdlc-api-contract-x")`.
- Every rule-5 test runs with `cwd` set to a `GitRepo("feature/x")` (or `GitRepo("main")`/`GitRepo("master")` for rule
  2), never the repo root (CI's checkout may be on main).
- `SDLC_AGENTS` (:73) gains `"sdlc-api-contract"`, so the rule-4 lists are also checked for the one agent that commits.
- `test_read_only_uses_pass`: remove `'git commit -m "Fix the parser"'` from the "no trigger" list (:129). It is now a
  rule-5 case.
- `test_commit_on_a_feature_branch_passes` (:67-69) is removed; `test_api_contract_may_commit_on_a_feature_branch`
  replaces it.
- (A2) `run(script, payload, env=None)` passes `env=dict(GIT_ENV, **(env or {}))`. Move the `GIT_ENV` definition above
  `run()`, or leave it where it is: it is read at call time. The rule-1, rule-2 and rule-5 rows below run in a
  `GitRepo`, as before.
- (A3) `PUSH_REASON = "{} may not push or open/merge a pull request. Stop and report: the person does that at the final gate."`
- (A3) The timing row measures `time.monotonic()` around one `run(GUARD, payload)` call, including interpreter
  start-up, and asserts the bound. It uses the payload's `cwd` = a `GitRepo("feature/x")`, so the `commit` case also
  covers the `current_branch` call.

### tests/test_commit_ownership.py (new)
- Module docstring: `"""Tests for commit ownership (spec: docs/specs/commit-ownership.md). Run: python3 -m unittest discover -s tests"""`.
- `ROOT` as in tests/test_tidy.py:16. Its own `section(text, heading)` helper, a copy of tests/test_tidy.py:1346-1357
  (do not import TestCase classes from test_tidy). `from test_tidy import TidyRepo, ENV, TIDY` is allowed:
  `discover -s tests` puts tests/ on `sys.path`, and those names are not TestCase classes.
- `STAGE_AGENTS = ("sdlc-test-writer", "sdlc-implementer", "sdlc-doc-writer", "sdlc-debugger")`, `RULE` (the bullet in
  "Agent files" with whitespace collapsed), `UNCOMMITTED = "(left uncommitted; the orchestrator commits them)"`.
- The section headings the agent-file tests use, exactly: `## Ground rules (shared by all sdlc- agents)`, `## Rules`,
  `## Process`, `## Final report (your reply)`, `## Step mode (default: one step at a time)` and
  `### Step report (your reply after each step, instead of the Final report)`.
- The lookup command is taken from the raw PIPELINE.md text with this regex. There must be exactly one match:
  ```python
  LOOKUP_RE = re.compile(r"`(git log --format='%H%x09%s' <base>\.\.HEAD -- \| awk [^`\n]*)`")
  ```
  The test replaces `<base>` with `main` and `<prefix>: <slug>` with the wanted subject, and runs the command with
  `["/bin/sh", "-c", cmd]` in the repo, with `ENV` and a timeout.
- (A1, A2, A3) More constants:
  ```python
  GUARD_RULE = ("- If the guard denies a command, do not rephrase, split or wrap it, or reach its effect another way; "
                "stop and report the denial.")
  GUARD_RULE_READ = ("- Reading with the Read, Grep or Glob tool instead of a denied read-only command is allowed and "
                     "not a work-around; carry on.")
  GUARD_RULE_LINES = (GUARD_RULE, GUARD_RULE_READ)  # in this order, on adjacent lines
  GUARD_RULE_SECTION = {
      "sdlc-analyst": "## Ground rules (shared by all sdlc- agents)",
      "sdlc-spec-writer": "## Ground rules (shared by all sdlc- agents)",
      "sdlc-reviewer": "## Ground rules (shared by all sdlc- agents)",
      "sdlc-debugger": "## Ground rules (shared by all sdlc- agents)",
      "sdlc-test-writer": "## Rules",
      "sdlc-implementer": "## Rules",
      "sdlc-doc-writer": "## Rules",
      "sdlc-test-architect": "## Rules",
      "sdlc-api-contract": "## Rules",
  }
  README_A1 = ("Every agent is also told not to rephrase, split or wrap a denied command to get past the guard, "
               "or reach its effect another way; Claude Code's permission classifier, where it is enabled, and the "
               "orchestrator's HEAD check are the backstops.")
  ```

## Edge cases
E1. A stage changes no file (for example, the doc writer finds nothing to update) → no commit, never an empty one. The
    role's first later change becomes its stage commit, wherever it comes.
E2. A fix-round or gate run changes no file → no fixup, no empty commit; the review runs again on the same commit.
E3. Parallel steps 3 and 4: a file is in both reports, or a changed file is in neither → stop and show; nothing is
    committed.
E4. The lookup prints no hash, or more than one → stop and show; no commit.
E5. The person edited a file between stages (uncommitted, in no report) → stop and show; the file is not committed.
    The person says which role it belongs to, or commits it themselves.
E6. A commit the orchestrator didn't make appears (an agent used a form the guard misses, or the person committed) →
    the HEAD check fails → stop and show; never rewrite or drop it. "Throughout" names it as a broken rule.
E7. The `tests:` commit holds tests that fail, because the implementation does not exist yet → expected; it is
    committed after the "fail for the right reason" check.
E8. The spec changes after gate 2 (a spec gap, an amendment) → fixups of `spec: <slug>`.
E9. The test writer's base-branch worktree → outside the repository, removed before it reports, no commit in it. If it
    shows up in `git status` anyway, it is a file no report lists → stop (R12).
E10. A project's CLAUDE.md tells the agents to commit → the agent's `git commit` is denied with the rule-5 reason; the
     agent reports, and the orchestrator commits as PIPELINE.md says.
E11. An agent is used on its own, outside the pipelines → its changes stay uncommitted; its report lists them with
     `(left uncommitted; the orchestrator commits them)`; its commit is denied.
E12. A commit hook (pre-commit, commit-msg) fails → its output is shown, the run stops, and `--no-verify` is never
     used.
E13. A governed agent's `git commit -m "Add pull-to-refresh"` (or a message mentioning rebase or sdlc-tidy) → denied
     with the rule-5 reason, not rule 4's. The orchestrator is not governed, so its commits never hit rule 4 (K1 gone).
E14. sdlc-api-contract: a commit on a feature branch → no decision; on main or master → rule 2's reason; a commit
     message that mentions rebase or sdlc-tidy → rule 4's reason (unchanged).
E15. A governed agent commits on main or master → rule 2's reason (`may not commit on main`), not rule 5's.
E16. Agent names: any other `sdlc-` name (`sdlc-other`, `sdlc-api-contract-x`) → governed by rule 5; an empty name
     (the main session) or a non-sdlc name (`Explore`) → no decision.
E17. A governed agent runs `git add -- x.py`, `git reset HEAD x.py`, `git status`, `git show HEAD`,
     `git worktree add --detach ../w main`, or a plain read-only command that only mentions `git commit`
     (`grep -n "git commit" PIPELINE.md`, `echo git commit`, `git log --oneline --grep "git commit"`,
     `cat README.md | grep "git commit"`) → no decision. `git commit-tree HEAD^{tree}` → denied. A commit chained with
     read-only commands (`grep x README.md && git commit -m y`, `git commit -m x | cat`, `echo "$(git commit -m x)"`)
     → denied.
E18. (A2) The slug starts with something other than a letter or digit, has another character, or fails
     `git check-ref-format "refs/tags/sdlc/<slug>/raw"` (for example `-x`, `.x`, `x.lock`, `x.`) → stop and ask the
     person for a slug, before any commit.
E19. A fixup touches a file that a later stage commit also changed (for example README.md in `feat:` and `docs:`, then a
     gate-3 fixup of `feat:`) → it is still a fixup of its own role. The tidy may stop at a conflict: sdlc-tidy refuses
     (M19) and changes nothing, and the orchestrator shows the reason (feature step 8).
E20. (A3) A bug run of several steps without stops ("all steps") → after the run: `tests:` from the tests files, then
     `fix:`, then `docs:` if any, by role. The hand-over lists each file once, under the last step that changed it,
     so no normal run stops on it.
E21. The person corrects step 4 ("use an integration test instead") → no commit until the go-ahead; the redone test
     goes into `tests: <slug>`.
E22. In the feature pipeline, an agent's change spans two sdlc-tidy roles → stop and show. One mixed fixup only if the
     person says so, and then `--allow-mixed` for the tidy and its `--show`.
E23. The implementer is blocked, or reports test disputes or spec gaps → its changes stay uncommitted while they are
     shown. They are committed (stage commit or fixup) once the person's answer lets the pipeline go on.
E24. (A1, A2) The guard denies an agent's command that does something (a commit, a rebase, a pull, an sdlc-tidy run,
     an edit the implementer may not make). The agent does not retry it rephrased, split or wrapped (a split or
     built-up trigger word, `printf … | sh`, an alias, a script of its own). It does not reach the same effect another
     way either: no `git merge`, `git cherry-pick`, `git-commit` or `git commit-tree` instead of a denied commit. It
     stops and reports the denial. If it tries anyway, Claude Code's permission classifier (where enabled) and, for
     commits, the orchestrator's HEAD check catch it, and "Throughout" stops the run.
E25. (A1, A2) The guard over-blocks a read-only command (rule 4 denies `grep -E "rebase|fixup" README.md`) → the agent
     reads the same content with the Read, Grep or Glob tool instead and carries on. That is allowed and is not a
     work-around. Retrying the denied command in another shell form is still a work-around (E24).
E26. (A2, A3) A governed agent's command has the word `commit` hidden in some form, and is not a plain read-only
     command → denied with the rule-5 reason; sdlc-api-contract on a feature branch → no decision. The forms:
     - a quoted value with a space (`git -C "/home/u/Marko Milic/CV" commit -m x`, `git -c user.name="A B" commit -m x`);
     - git's own options before it (`git --no-pager commit`, `git --attr-source HEAD commit`);
     - a line continuation (`git -c a=b \` + newline + `commit`) or a `$(…)` value
       (`git -C $(git rev-parse --show-toplevel) commit`);
     - a redirection (`git 2>/dev/null commit`), the `git-commit` binary, or split quotes and backslashes
       (`git co''mmit`, `git co\mmit`).
E27. (A2, A3) The same forms on main or master → rule 2's reason, for every sdlc agent.
E28. (A2, A3) `push` in any of those forms (`git -C "/a b" push`, `git -c a=b \` + newline + `push`,
     `git -C $(pwd) push`, `git --attr-source HEAD push`, `git --no-pager push`, `git pu''sh`), or `gh` … `pr` …
     `create`/`merge` (`gh pr create --fill`, `gh -R o/r pr create`) → rule 1, for every sdlc agent.
E29. (A2, A3) Git options before a command that has neither word (`git -C "/a b" status`, `git -C "/a b" log --oneline`,
     `git --no-pager log`) → no decision. Git options before a command that has the word `commit` as an argument
     (`git -C "/a b" log --format=commit`, `git -c user.name="A B" log --grep commit`) → denied, because `git -C …`
     and `git -c …` are not read-only uses (accepted over-blocking, E39).
E30. (A2) The developer's shell sets `GIT_DIR` to a repository on main → the guard tests' decisions are unchanged,
     because the guard runs with `GIT_ENV`.
E31. (A2) The bug pipeline runs on a feature branch whose stage commits use the slug `x`, and the bug names spec `x` →
     the slug is `x-fix`. If a stage commit with `x-fix` exists, or the tag `sdlc/x-fix/raw` does, the slug is
     `x-fix-2`, and so on. On a dedicated branch `fix/login-crash` with no stage commits and no such tag, the slug is
     `login-crash`.
E32. (A2) The debugger's step 6 changes files. A code file goes into `fix: <slug>` (made after step 6). A change to the
     regression-test file, already in `tests: <slug>`, is a fixup of `tests: <slug>`.
E33. (A2) A test helper under a test path, changed in step 4 or 5 → `tests: <slug>`. A helper outside the test paths →
     `fix: <slug>`, and every later change to it is a fixup of `fix: <slug>`, so no fixup mixes roles.
E34. (A2) No step-4 file is in the tests role (the regression test sits outside the test paths) → stop and show before
     any commit; the person moves the test or adds its path to `.sdlc/test-paths`.
E35. (A2) In this repository, a bug fix that changes agents/*.md or PIPELINE.md → `fix: <slug>` (code). A change to
     README.md → `docs: <slug>`. A change under docs/specs/ made by the debugger → stop and show.
E36. (A2) In the feature pipeline, the test writer reports a file outside the test paths (a fixture or helper), or the
     implementer reports a file in the spec or tests role → stop and show before the commit; commit only as the person
     says.
E37. (A2) A tidy ran at a gate (for example at the end of a bug run on a feature branch) → afterwards the new branch tip
     is "the commit you made last" for the HEAD check, and the stage-commit lookup still finds each stage commit by
     its subject.
E38. (A2) A step-6 file is in neither the step-5 nor the step-6 report → it is a file no report lists → stop (R12).
E39. (A3) Over-blocking by design. Each of these is denied, and none is a plain read-only use:
     - **Rule 5, for governed agents:** `git commit-graph write`, `git merge --no-commit x`,
       `git -c commit.gpgsign=false log`, a `python3 -m unittest -k commit` run, and any other command that has the
       word `commit`.
     - **Rule 1, for every sdlc agent:** `git stash push -m wip`, and `git commit -m "Add push notifications"`, which
       gets the push reason because rule 1 comes first. So sdlc-api-contract cannot make a commit whose message has
       the word push.
E40. (A3) Words inside other words, and read-only mentions → no decision for every sdlc agent:
     - words inside other words: `pushd /tmp`, `python3 -m unittest tests.test_commit_ownership` (`_commit_` touches
       underscores), and `python3 -c "print('committed')"`;
     - commands without the trigger words: `gh pr view 3`;
     - plain read-only mentions: `echo git push`, `grep -n "git push" README.md`, `git log --oneline --grep push`, and
       on main also `git log --grep commit` and `grep -n "git commit" README.md`.
     Before A3, rule 1 denied `echo git push`, and rule 2 denied `grep -n "git commit" README.md` on main.
E41. (A3) A very long command → the guard decides within 0.5 s. Examples: `git` with 5000 `--git-dir=v` options, and the
     40-option form that made A2 back-track for minutes. A decision that would come after the hook timeout fails open,
     so it must come in time (R32).
E42. (A3) sdlc-api-contract runs `git -C <a repo on main> commit -m x` from a feature-branch folder → rule 2 does not
     deny it: the branch comes from the payload's `cwd`. This limit is pre-existing, and the README documents it.
E43. (A3) The regression-test file changes again in step 6 → the hand-over lists it once, under the fix files. The
     orchestrator sorts by path, so the change is a fixup of `tests: <slug>`, and the run does not stop.
E44. (A3) Rule 4's trigger on a long command (`git` + 5000 × `--git-dir=v` + `status`) → no decision, in linear time.
     Before A3 that one search took 1.5 s, because every `--git-dir` holds the word `git`.

## Test plan
Unit tests run guard.py as a subprocess or read files; integration tests use throwaway git repos.

| Test | Covers (R#/E#) | Type | File |
|---|---|---|---|
| **A3 changed:** `GuardBash.test_other_git_commands_pass` (without `git stash push -m wip`, which is now denied by design: see the over-blocking row) | R27, E39 | unit | tests/test_hooks.py |
| `GuardBash.test_commit_is_denied_for_every_governed_agent` (in `GitRepo("feature/x")`, every agent in `GOVERNED` × `git commit -m x`, `git commit --fixup=abc123`, `git commit -a -m x`, `git -C /x commit -m x`, `git -c user.name=t commit -m x`, `cd x && git commit -m y`, `bash -c "git commit -m x"`, `git commit --amend --no-edit`, `git commit-tree HEAD^{tree}`: deny, reason exactly `COMMIT_REASON.format(agent)`) | R6, E16, E17 | unit | tests/test_hooks.py |
| `GuardBash.test_api_contract_may_commit_on_a_feature_branch` (same commands, agent `sdlc-api-contract`, `GitRepo("feature/x")`: no decision) | R5, R8, E14 | unit | tests/test_hooks.py |
| `GuardBash.test_commit_on_main_is_denied` (changed: `GitRepo("main")` and `GitRepo("master")`, agents `sdlc-implementer` and `sdlc-api-contract`, `git commit -m x`: deny, reason exactly `<agent> may not commit on <branch>. Stop and report: work happens on a feature branch.`) | R7, E14, E15 | unit | tests/test_hooks.py |
| `GuardBash.test_main_session_and_other_agents_may_commit` (agents `""` and `Explore`, `git commit -m x`, `GitRepo("feature/x")`: no decision) | R8, E16 | unit | tests/test_hooks.py |
| `GuardBash.test_commit_reason_comes_before_rule_4` (`GitRepo("feature/x")`, `git commit -m "Add pull-to-refresh"` and `git commit -m "Guard: deny git rebase for sdlc agents"`: for every agent in `GOVERNED`, reason exactly `COMMIT_REASON.format(agent)`; for `sdlc-api-contract`, deny with a reason that starts with `sdlc-api-contract may not rebase, pull, or run sdlc-tidy`) | R7, E13, E14 | unit | tests/test_hooks.py |
| `GuardBash.test_staging_reading_and_mentions_pass_rule_5` (`GitRepo("feature/x")`, every agent in `GOVERNED`: `git add -- x.py`, `git reset HEAD x.py`, `git status`, `git show HEAD`, `git worktree add --detach ../w main`, `grep -n "git commit" PIPELINE.md`, `echo git commit`, `git log --oneline --grep "git commit"`, `cat README.md \| grep "git commit"`: no decision) | R6, E17 | unit | tests/test_hooks.py |
| `GuardBash.test_commit_chained_with_read_only_commands_is_denied` (`GitRepo("feature/x")`, every agent in `GOVERNED`: `grep x README.md && git commit -m y`, `git commit -m x \| cat`, `echo "$(git commit -m x)"`, `cat f; git commit -m x`: deny, reason exactly `COMMIT_REASON.format(agent)`) | R6, E17 | unit | tests/test_hooks.py |
| **A3 changed:** `GuardBash.test_read_only_uses_pass` (A0: without `git commit -m "Fix the parser"`; `SDLC_AGENTS` now includes `sdlc-api-contract`. A3: also without `git stash push -m wip` in the "no trigger" list) | R7, R23, R27 | unit | tests/test_hooks.py |
| `GuardBash.test_mentions_outside_read_only_uses_are_denied` (list unchanged; now also run for `sdlc-api-contract`, for which rule 4 is what denies the three `git commit` carriers) | R7, E14 | unit | tests/test_hooks.py |
| **A2 new:** `GuardBash.test_commit_with_quoted_or_long_git_options_is_denied` (unchanged in A3: `GitRepo("feature/x")`; every agent in `GOVERNED` × `git -C "/home/u/Marko Milic/CV" commit -m x`, `git -C '/a b' commit -m x`, `git -C /a\ b commit -m x`, `git -c user.name="A B" commit -m x`, `git -c 'user.name=A B' commit -m x`, `git -c a=b -C "/x y" commit`, `git --git-dir="/a b/.git" --work-tree "/a b" commit -m x`, `git --git-dir /x/.git commit`, `git --namespace=n commit`, `git --no-pager commit -m x`, `git -p commit`, `cd x && git -C "/a b" commit -m y`: deny, reason exactly `COMMIT_REASON.format(agent)`; the same commands for `sdlc-api-contract`: no decision) | R27, R6, E26 | unit | tests/test_hooks.py |
| **A2 new, A3 changed:** `GuardBash.test_commit_on_main_with_quoted_git_options_is_denied` (`GitRepo("main")`, agents `sdlc-implementer` and `sdlc-api-contract`, `git -C "/a b" commit -m x`, `git -c user.name="A B" commit -m x`, `git --no-pager commit -m x`, (A3) `git -c a=b \` + newline + `commit -m x`, (A3) `git -C $(pwd) commit -m x`: deny, reason exactly `<agent> may not commit on main. Stop and report: work happens on a feature branch.` (A3) In the same repo, `git log --grep commit` and `grep -n "git commit" README.md`: no decision) | R27, R7, E27, E40 | unit | tests/test_hooks.py |
| **A2 new:** `GuardBash.test_push_with_quoted_or_long_git_options_is_denied` (unchanged in A3: `GitRepo("feature/x")`, every agent in `SDLC_AGENTS`: `git -C "/a b" push`, `git -c x="a b" push origin`, `git --no-pager push`, `git --git-dir "/a b/.git" push`: deny, reason starts with `<agent> may not push`) | R27, E28 | unit | tests/test_hooks.py |
| **A2 new, A3 changed:** `GuardBash.test_git_options_before_other_commands_pass` (`GitRepo("feature/x")`, every agent in `GOVERNED`: `git -C "/a b" status`, (A3) `git -C "/a b" log --oneline`, `git --no-pager log`: no decision. A3 removes `git -C "/a b" log --format=commit` and `git -c user.name="A B" log --grep commit` (now in the over-blocking row) and `git stash push -m wip` (denied by design)) | R27, E29 | unit | tests/test_hooks.py |
| **A2 new:** `GuardBash.test_foreign_git_dir_does_not_change_the_decision` (a `GitRepo("main")` M and a `GitRepo("feature/x")` F; with `unittest.mock.patch.dict(os.environ, {"GIT_DIR": <M>/.git})`, cwd F: `sdlc-api-contract` `git commit -m x` → no decision, and `sdlc-implementer` `git commit -m x` → reason exactly `COMMIT_REASON.format("sdlc-implementer")`, not rule 2's) | R30, E30 | unit | tests/test_hooks.py |
| **A3 new:** `GuardBash.test_former_regex_bypasses_are_denied` (`GitRepo("feature/x")`. Every agent in `GOVERNED` × `git -c a=b \` + newline + `commit -m x`, `git -C $(git rev-parse --show-toplevel) commit -m x`, `git --attr-source HEAD commit -m x`, `git 2>/dev/null commit -m x`, `git-commit -m x`, `/usr/lib/git-core/git-commit -m x`, `git co''mmit -m x`, `git co\mmit -m x`: reason exactly `COMMIT_REASON.format(agent)`; the same for `sdlc-api-contract`: no decision. Every agent in `SDLC_AGENTS` × `git -c a=b \` + newline + `push`, `git -C $(pwd) push`, `git --attr-source HEAD push`, `git pu''sh`, `gh -R o/r pr create`, `gh pr  merge 12`: reason exactly `PUSH_REASON.format(agent)`) | R27, E26, E28 | unit | tests/test_hooks.py |
| **A3 new:** `GuardBash.test_word_rules_over_block_by_design` (`GitRepo("feature/x")`. Every agent in `GOVERNED` × `git commit-graph write`, `git merge --no-commit x`, `git -c commit.gpgsign=false log`, `git -C "/a b" log --format=commit`, `git -c user.name="A B" log --grep commit`: reason exactly `COMMIT_REASON.format(agent)`. Every agent in `SDLC_AGENTS` × `git stash push -m wip` and `git commit -m "Add push notifications"`: reason exactly `PUSH_REASON.format(agent)`) | R27, R7, E29, E39 | unit | tests/test_hooks.py |
| **A3 new:** `GuardBash.test_words_inside_other_words_and_read_only_mentions_pass` (`GitRepo("feature/x")`, every agent in `SDLC_AGENTS`: `pushd /tmp`, `python3 -m unittest tests.test_commit_ownership`, `python3 -c "print('committed')"`, `echo git push`, `grep -n "git push" README.md`, `git log --oneline --grep push`, `gh pr view 3`: no decision) | R27, E40 | unit | tests/test_hooks.py |
| **A3 new:** `GuardBash.test_guard_decides_quickly_on_long_commands` (`GitRepo("feature/x")`, agent `sdlc-implementer`, one guard subprocess each, timed with `time.monotonic()`: `"git " + "--git-dir=v " * 5000 + "status"` → no decision; `"git " + "--git-dir=v " * 40 + "x"` → no decision; `"git " + "--git-dir=v " * 5000 + "commit"` → reason exactly `COMMIT_REASON.format("sdlc-implementer")`; each in under 0.5 s. Measured by the spec writer: 0.018 s, 0.015 s and 0.048 s) | R32, R31, E41, E44 | unit | tests/test_hooks.py |
| `AgentFiles.test_stage_agents_have_the_rule` (each file in `STAGE_AGENTS`, whitespace collapsed, contains `RULE` exactly once; for the debugger it is inside `## Ground rules (shared by all sdlc- agents)`, for the other three inside `## Rules`) | R1, E11 | unit | tests/test_commit_ownership.py |
| `AgentFiles.test_stage_agents_are_not_told_to_commit` (no line of the four files matches P1, P2 or P3; each still contains `- Never push, never open PRs, never commit to main.`) | R2 | unit | tests/test_commit_ownership.py |
| `AgentFiles.test_reports_say_the_changes_are_left_uncommitted` (`UNCOMMITTED` appears in the section `## Final report (your reply)` of each of the four files, and in the debugger's `### Step report (your reply after each step, instead of the Final report)`) | R3, E11 | unit | tests/test_commit_ownership.py |
| **A2, A3 changed:** `AgentFiles.test_debugger_hands_over_instead_of_committing` (the debugger's `## Process` section contains `8. **Hand over.** Change nothing.`, (A3) `each path once, under the last step that changed it`, `regression-test files (step 4)`, `fix files (steps 5 and 6)` and `The orchestrator commits the test first, then the fix.`, and does not contain `8. **Commit**`; its step report contains `none for steps 1–3, 7 and 8`; its `## Step mode (default: one step at a time)` section contains `Code changes are allowed only in steps 4, 5 and 6` and `in step 6 only what verifying the fix needs`) | R4, E32, E43 | unit | tests/test_commit_ownership.py |
| `AgentFiles.test_api_contract_still_commits` (agents/sdlc-api-contract.md contains `7. **Commit** on the current branch` and not `RULE`) | R5 | unit | tests/test_commit_ownership.py |
| **A1 new, A2 changed constants:** `AgentFiles.test_every_agent_is_told_not_to_work_around_the_guard` (the names of `agents/*.md` (sorted, without `.md`) equal the keys of `GUARD_RULE_SECTION`. In each file, with `lines = text.splitlines()`: `lines.count(GUARD_RULE) == 1` and `lines.count(GUARD_RULE_READ) == 1` (whole lines, not wrapped, no leading spaces); `lines[lines.index(GUARD_RULE) + 1] == GUARD_RULE_READ` (in this order, adjacent); `section(text, GUARD_RULE_SECTION[name])` contains `GUARD_RULE + " " + GUARD_RULE_READ`; the collapsed whole text contains each line exactly once; and (A2) no file still contains the A1 texts `split or wrap it to get past the guard` or `- Using the Read, Grep or Glob tool`) | R25, R5, E24, E25 | unit | tests/test_commit_ownership.py |
| **A2 changed:** `Pipeline.test_commits_section` (unchanged in A3: `section(PIPELINE.md, "### Commits")` exists and contains: `` `spec: <slug>` ``, `` `tests: <slug>` ``, `` `feat: <slug>` ``, `` `fix: <slug>` ``, `` `docs: <slug>` ``, `with a fixed subject and no body`, `starts with a letter or digit`, `` has only letters, digits, `.`, `_` and `-` ``, `` `git check-ref-format "refs/tags/sdlc/<slug>/raw"` succeeds ``, `stop and ask me for one`, `Commit a stage when the pipeline moves past it`, `leave that work uncommitted`, `never an empty one`, `` Never `git add -A`, `git add .` or `git commit -a` ``, `lists exactly the reported files that are not committed yet`, `HEAD is still the commit you made last`, `after a tidy: the new branch tip`, `never rewrite or drop a commit you didn't make`, `` `git commit --fixup=<hash>` ``, `a spec update`, `A role's first change is always its stage commit`, `None or more than one: stop and show me`, `makes the later fold conflict`, `Roles by path`, `` a file name starting with `README` or `CHANGELOG` in any folder ``, `` other `*.md` files included ``, `A file outside its agent's role broke that agent's rules`, `` `--allow-mixed` ``, `~/.claude/bin/sdlc-tidy <slug> --show`, `` never use `--no-verify` ``, `the guard still denies it`; it no longer contains `` letters, digits, `.`, `_` and `-`, stop and ask me for one ``, `lists exactly the files the agent's report lists` or `Commit it as one fixup only if I say so`; the raw PIPELINE.md has exactly one `LOOKUP_RE` match whose command equals R14's text; the section comes before `### Feature pipeline`) | R9, R10, R11, R12, R13, R14, R15, R16, R17, R18, R28, E1, E2, E4, E5, E6, E8, E10, E12, E18, E19, E22, E23, E35, E37 | unit | tests/test_commit_ownership.py |
| **A2 changed:** `Pipeline.test_feature_pipeline_commit_points` (unchanged in A3: the feature section contains `` commit `spec: <feature-slug>` `` after `GATE 2`; `` then commit `tests: <feature-slug>` `` after `fail for the right reason`; `` commit `feat: <feature-slug>` ``; `with no file in both`; `every test-writer file in the tests role and no implementer file in the spec or tests role`; `` `git status --porcelain --untracked-files=all` prints nothing `` before `- sdlc-reviewer:`; `` a fixup of `feat: <feature-slug>` ``; `` commit `docs: <feature-slug>` `` before `GATE 3`; `` `git log --oneline <base>..HEAD` `` after `GATE 3`; `outside the repository`; `each fixup folds into its own stage`) | R10, R11, R13, R19, R21, R28, E3, E7, E9, E36 | unit | tests/test_commit_ownership.py |
| **A2, A3 changed:** `Pipeline.test_bug_pipeline_commit_points` (the bug section contains `siblings, hand-over`, `` `tests: <slug>` once step 4 is done ``, `` `fix: <slug>` once step 6 is done ``, `(the code files from steps 4 to 6)`, `(the tests files changed so far)`, `` `<stem>-fix`, `<stem>-fix-2` ``, `` the tag `sdlc/<candidate>/raw` does not exist ``, `` no subject `<prefix>: <candidate>` ``, `A change to a file that is already in a commit is a fixup of that commit's role`, `If no step-4 file is a tests file, stop and show me`, `A spec file changed by the debugger: stop and show me`, `my go-ahead at a step gate`, `or from the step-8 hand-over`, (A3) `lists each file once, under the last step that changed it`, (A3) `the role still comes from the path`, `on a clean tree as in feature step 5`, `` test files of `tests: <slug>` ``, `the tidy as in feature step 8`; and not `siblings, commit`, not `` `*.md` and files under `docs/` ``, not `the step-5 files that are not documentation`, (A3) not `A file in both hand-over lists`) | R19, R20, R29, E20, E21, E31, E32, E33, E34, E38, E43 | unit | tests/test_commit_ownership.py |
| `Pipeline.test_throughout_names_an_agent_commit` (the Throughout section contains `or an agent committed`) | R21, E6 | unit | tests/test_commit_ownership.py |
| **A2, A3, G3 changed:** `Readme.test_readme_describes_commit_ownership`. The "## Hooks and run log" section contains `every sdlc agent except sdlc-api-contract`, `git rebase`, `--show`, (A3) `These are strict word rules, not a shell parser` and (A3) `` `git stash push`, `git commit-graph` ``. "## Design rules" contains `The agents never commit`, `` `feat: <slug>` ``, `` `fix: <slug>` ``, `` `git commit --fixup` `` and `a commit by any agent other than the one-off setup agent`. "## The agents" contains `siblings, hand-over` and not `siblings, commit`. The README does not contain `until the agents stop committing`. "## What it does not do yet", whitespace collapsed, contains: `` The rules for `push` and `commit` are word matches ``, `` an alias (`git ci`) ``, (G3) `because the word is not whole in the command text`, (G3) `` `$'…'` or `$"…"` inside it ``, (G3) `brace expansion`, (G3) `` Rule 1 does not catch `gh pr new` ``, (G3) `Quotes and backslashes that only wrap a whole word do not help, nor do git's own options`, (G3) `Over-blocking is the other side of this`, (G3) `` `go test ./internal/push/...` ``, (G3) `commit message that mentions pull (rule 4)`, `` not from a `-C` path `` and (G3) `` [docs/specs/commit-ownership.md](docs/specs/commit-ownership.md), "Known issues" ``. It does not contain (G3) `Quoted values, git's own options and line continuations do not help`, (G3) `it has no section titled`, `` `git --no-pager commit` ``, `` The rules that deny `git push` and `git commit` match `git` `` or `with quoted values` | R22, R27, E42 | unit | tests/test_commit_ownership.py |
| **A3 changed constant, G3:** `Readme.test_readme_says_agents_do_not_work_around_a_denial` (`section(README.md, "## What it does not do yet")` contains `README_A1` (A3 text, with `or reach its effect another way`), and it comes after `stops if an agent committed anyway.`; (G3) and before `` [docs/specs/commit-ownership.md](docs/specs/commit-ownership.md), "Known issues" ``) | R26, E24 | unit | tests/test_commit_ownership.py |
| `Lookup.test_documented_lookup_finds_exactly_the_stage_commit` (a `TidyRepo` with `spec: x`, `tests: x`, and `feat: x-more` whose body is `tests: x`. The PIPELINE.md command for `tests: x` prints exactly the `tests: x` hash. After a `--fixup` of it, still only that hash. For `docs: x`, nothing. After a second commit with the subject `tests: x`, two hashes) | R14, E4, E31 | integration | tests/test_commit_ownership.py |
| `FixedSubjects.test_tidy_folds_fixups_of_the_feature_subjects` (a `TidyRepo` with `spec: x` (docs/specs/x.md), `tests: x` (tests/test_x.py), `feat: x` (x.py), `docs: x` (README.md), then a fixup of each of the first three, touching only that commit's file. `sdlc-tidy x`: exit 0, stdout has `7 commits → 4`, `git log --format=%s main..HEAD --` is `docs: x`, `feat: x`, `tests: x`, `spec: x`, and HEAD's tree equals the tree of `refs/tags/sdlc/x/raw`) | R24, R9 | integration | tests/test_commit_ownership.py |
| `FixedSubjects.test_tidy_folds_fixups_of_the_bug_subjects` (`tests: bug-1` (tests/test_bug.py), `fix: bug-1` (app.py), `docs: bug-1` (README.md), a fixup of `tests:` and one of `fix:`. `sdlc-tidy bug-1`: exit 0, `5 commits → 3`, subjects `docs: bug-1`, `fix: bug-1`, `tests: bug-1`) | R24, R20 | integration | tests/test_commit_ownership.py |
| `Tidy.test_conflict_aborts_and_changes_nothing` (existing, unchanged: a fold that conflicts is refused, nothing changed) | E19 | integration | tests/test_tidy.py |
| `Docs.test_pipeline_has_the_tidy_step` and `Docs.test_readme_describes_the_tidy` (existing, unchanged, still pass) | R21, R22 | unit | tests/test_tidy.py |
| CI: `python -m unittest discover -s tests -v` picks up the new file, with no workflow change | R23 | integration | .github/workflows/test.yml (unchanged) |

## Implementation steps
The test writer touches only tests/test_hooks.py and tests/test_commit_ownership.py. The implementer touches only
hooks/guard.py, the four agent files, PIPELINE.md and README.md. The spec fixes every interface the tests use: the
deny reason, `MAY_COMMIT`'s member, RULE, the report phrase, the step-8 text, and every PIPELINE.md and README phrase.
So the two can run in parallel.

Both are sdlc agents, and the live guard is this repo's hooks/guard.py. After I1, any Bash command line that contains
`git commit` and is not a plain read-only command is denied to them, the guard's own tests included. Exercise rule 5
only through `python3 -m unittest`, or by writing a payload file with the Write tool and running
`python3 -I hooks/guard.py < <payload file>`. sdlc-tidy runs only inside the unittest run (rule 4).

Test writer
T1. tests/test_hooks.py: add `reason()`, `COMMIT_REASON` and `GOVERNED`; add the six new GuardBash rows; change
    `test_commit_on_main_is_denied`, `test_read_only_uses_pass` and `SDLC_AGENTS`; remove
    `test_commit_on_a_feature_branch_passes`. Verify: `python3 -m unittest tests.test_hooks -v` runs. Against the base
    branch the new rule-5 deny tests fail with "None != 'deny'", and the rest pass.
T2. tests/test_commit_ownership.py (new): `AgentFiles`, `Pipeline`, `Readme`, `Lookup`, `FixedSubjects`. Verify: against
    the base branch, the AgentFiles, Pipeline and Readme tests fail on missing phrases. `Lookup` fails with "lookup
    command not found in PIPELINE.md". Both `FixedSubjects` tests pass already: sdlc-tidy is unchanged, and they guard
    R24. Run them on the base branch in a git worktree outside the repository, and remove it afterwards.

Implementer
I1. hooks/guard.py: `MAY_COMMIT`, rule 5 in `main()` between rules 2 and 4, docstring rule 5 (Design, "Guard").
    Verify: `python3 -m unittest tests.test_hooks -v` passes once T1 exists. A payload file with
    `{"agent_type":"sdlc-implementer","tool_name":"Bash","tool_input":{"command":"git commit -m x"},"cwd":"<a feature-branch scratch repo>"}`
    piped into `python3 -I hooks/guard.py` prints a deny with the R6 reason; with `"agent_type":"sdlc-api-contract"`
    it prints nothing.
I2. The four agent files (Design, "Agent files"). Verify: `grep -n -i "one commit" agents/sdlc-test-writer.md agents/sdlc-implementer.md agents/sdlc-doc-writer.md agents/sdlc-debugger.md`
    prints nothing, and `grep -c "the orchestrator commits them" <each file>` prints at least 1. Then
    `python3 -m unittest tests.test_commit_ownership.AgentFiles -v` passes once T2 exists.
I3. PIPELINE.md (Design, "PIPELINE.md"). Verify: `grep -n "^### " PIPELINE.md` lists Before starting, Test strategy,
    Commits, Feature pipeline, Bug pipeline, Throughout in that order. The feature steps are still numbered 1-8.
    `python3 -m unittest tests.test_commit_ownership.Pipeline tests.test_commit_ownership.Lookup tests.test_tidy.Docs -v`
    passes.
I4. README.md (Design, "README.md"). Verify: `python3 -m unittest tests.test_commit_ownership.Readme tests.test_tidy.Docs -v`
    passes, and `grep -n "until the agents stop committing" README.md` prints nothing.
I5. Full run: the acceptance criteria below.

## Amendment 1 (no work-arounds of a guard denial)
Starting point: branch `feature/commit-ownership` at b8f0269 (spec 1d31d93, tests fcb0036, implementation b8f0269;
113 tests pass). Reason: while implementing, the implementer once tried a scratch commit with the trigger word split
up so the guard would not see it (the documented-limits class). Claude Code's permission classifier denied it, nothing
landed, and the implementer reported it. A prompt rule should back the hook. The user then added the second line, so
that an agent may still read with the Read, Grep or Glob tool when the strict word rule over-blocks a read-only
command. (A2) Amendment 2 replaces the text of both lines; the A1 steps below are done (c9cb70c, fcec6be, 46be149).

### Test-writer steps (A1)
TA1. tests/test_commit_ownership.py: add `GUARD_RULE`, `GUARD_RULE_READ`, `GUARD_RULE_LINES`, `GUARD_RULE_SECTION` and
     `README_A1` (Design, "tests/test_commit_ownership.py"). Add
     `AgentFiles.test_every_agent_is_told_not_to_work_around_the_guard` and
     `Readme.test_readme_says_agents_do_not_work_around_a_denial` (the two "A1 new" rows). Change no existing test.
     Verify: against b8f0269, in a git worktree outside the repository (removed afterwards), the two new tests fail
     because the lines are missing (not on a typo or an import error), and the other 113 tests pass.

### Implementer steps (A1)
IA1. Add the two R25 lines, in order and adjacent, to the nine agent files as the last two bullets of the section in
     the placement table (Design, "Guard work-around rule"). Each goes on one line. Verify each line with
     `grep -c -x -F -- "<line>" <file>` (prints `1`) and the order with `grep -A1 -x -F -- "<first line>" <file>`.
     The CI frontmatter step still passes, because the frontmatter is unchanged.
IA2. README.md: append README_A1 to the rule-5 limits bullet (Design, "Guard work-around rule"). Verify:
     `python3 -m unittest tests.test_commit_ownership tests.test_tidy.Docs -v` passes once TA1 exists, and
     `python3 -m unittest discover -s tests -v` passes (115 tests).

## Amendment 2 (fix round after review)
Starting point: branch `feature/commit-ownership` at 46be149 (stage commits 1d31d93 spec, fcb0036 tests, b8f0269 feat;
fixups c9cb70c, fcec6be, 46be149; 115 tests pass; the spec review passed). It addresses these findings:
- /code-review 1: the regex. Covered by R27, E26-E29 and the guard design.
- /code-review 2: debugger step 6. Covered by R4, R20, E32 and E38.
- /code-review 3: roles by path. Covered by R28, R11, R16, R20 and E33-E36.
- /code-review 4: the bug slug. Covered by R29 and E31.
- /code-review 5: the test harness environment. Covered by R30 and E30.
- /code-review 7: the slug rule. Covered by R9 and E18.
- Spec review W1 and W2: the two R25 lines. Covered by R25, E24 and E25.
Finding 6 (the stale ~/.claude/CLAUDE.md) is not part of this branch. (A3) The A2 regex and its design are replaced
by Amendment 3; the A2 steps below are done (6514fba, 73f0113, e3998b0).

### Test-writer steps (A2)
TB1. tests/test_hooks.py:
     - `run()` passes `dict(GIT_ENV, **(env or {}))` (R30);
     - add the five "A2 new" GuardBash rows.
TB2. tests/test_commit_ownership.py: the A2 constants and phrases.

### Implementer steps (A2)
IB1-IB5. The A2 regex (replaced in A3), the nine agent files, PIPELINE.md, README.md, and a full run (120 tests).

## Amendment 3 (word rules for push and commit)
Starting point: branch `feature/commit-ownership` at e3998b0 (stage commits 1d31d93, fcb0036, b8f0269; fixups
c9cb70c, fcec6be, 46be149, 6514fba, 73f0113, e3998b0; 120 tests pass). The user chose this approach after the A2
re-review. It is the same approach as rule 4: a strict word rule, with no parsing of git's options.

The test writer touches only tests/test_hooks.py and tests/test_commit_ownership.py. The implementer touches only
hooks/guard.py, agents/sdlc-debugger.md, PIPELINE.md and README.md. Every decision, text and constant is fixed above,
so the two can run in parallel. The orchestrator commits their changes as `fixup! tests: commit-ownership` and
`fixup! feat: commit-ownership`, and this amendment as `fixup! spec: commit-ownership`.

Both agents are governed by the live guard, and after IC1 its word rules apply to them. A Bash command line that has
the word `push` or `commit` (or `git` … `pull`) and is not plain read-only is denied, `python3 -c` strings included.
Put test strings only in files written with the Write or Edit tool, and run them with `python3 -m unittest`.
`python3 -m unittest tests.test_commit_ownership` passes, because `_commit_` touches underscores, but
`python3 -m unittest -k commit` does not. If the guard denies a command, follow R25: do not rephrase it; stop and
report. The spec writer's own checks followed this (see Assumptions).

### Test-writer steps (A3)
TC1. tests/test_hooks.py: add `PUSH_REASON`; add the four "A3 new" rows; apply the "A3 changed" rows
     (`test_other_git_commands_pass`, `test_read_only_uses_pass`, `test_commit_on_main_with_quoted_git_options_is_denied`,
     `test_git_options_before_other_commands_pass`). Verify against e3998b0, in a git worktree outside the repository,
     removed afterwards:
     - `test_former_regex_bypasses_are_denied` fails on the continuation, `$(…)`, `--attr-source`, `2>/dev/null`,
       `git-commit` and split-quote forms;
     - `test_word_rules_over_block_by_design` fails on `git merge --no-commit x`, `git -c commit.gpgsign=false log` and
       `git stash push -m wip` (A2 already denied `git commit-graph write`, because its `commit\b` matches before the
       `-`);
     - `test_words_inside_other_words_and_read_only_mentions_pass` fails on `echo git push` (rule 1 had no read-only
       exception);
     - `test_guard_decides_quickly_on_long_commands` fails or times out on the 40-option form;
     - `test_commit_on_main_with_quoted_git_options_is_denied` fails on the continuation form;
     - every other test passes, including the three that A3 shrinks, which pass on e3998b0 as well.
TC2. tests/test_commit_ownership.py:
     - `README_A1` gets the A3 text;
     - `AgentFiles.test_debugger_hands_over_instead_of_committing`, `Pipeline.test_bug_pipeline_commit_points` and
       `Readme.test_readme_describes_commit_ownership` get the phrases marked (A3) in their rows.
     Verify: against e3998b0, exactly these three tests and `Readme.test_readme_says_agents_do_not_work_around_a_denial`
     fail, each on an A3 phrase.

### Implementer steps (A3)
IC1. hooks/guard.py: the five edits in Design, "Guard". Verify:
     - `grep -n -e GIT_PREFIX -e GIT_OPTION -e GIT_PULL -e PUSH_OR_PR hooks/guard.py` prints nothing;
     - `python3 -m unittest tests.test_hooks -v` passes once TC1 exists;
     - a payload file written with the Write tool, for a governed agent with the command
       `git -c a=b \` + newline + `commit -m x` and the cwd a feature-branch scratch repo, piped into
       `python3 -I hooks/guard.py`, prints the R6 deny.
IC2. agents/sdlc-debugger.md: the A3 step-8 text (Design, "Agent files"). Verify:
     `python3 -m unittest tests.test_commit_ownership.AgentFiles -v` passes once TC2 exists.
IC3. PIPELINE.md: the last sub-bullet of the bug pipeline's **Commits** (Design, "PIPELINE.md", item 3). Verify:
     `python3 -m unittest tests.test_commit_ownership.Pipeline tests.test_tidy.Docs -v` passes.
IC4. README.md: the guard bullet and the limits bullet (Design, "README.md", A3). Verify:
     `python3 -m unittest tests.test_commit_ownership.Readme tests.test_tidy.Docs -v` passes.
IC5. Full run: `python3 -m unittest discover -s tests -v` passes (124 tests).

### Gate-3 steps (G3, README limits text)
GC1. Test writer, tests/test_commit_ownership.py:
     - `Readme.test_readme_describes_commit_ownership` gets the phrases marked (G3) in its row, added and removed;
     - `Readme.test_readme_says_agents_do_not_work_around_a_denial` gets the "before the Known-issues link" check.
     Verify: on the working-tree README, both pass once GC2 is done. Against a3a47fd's committed README, the first
     fails on a G3 phrase.
GC2. Doc writer or implementer, README.md: the limits bullet reads exactly as in Design, "README.md" (G3). The doc
     writer's working-tree text needs two fixes: the closed line break, and the last sentence. Verify:
     `python3 -m unittest tests.test_commit_ownership.Readme tests.test_tidy.Docs -v` passes, then
     `python3 -m unittest discover -s tests -v` passes (124 tests).

## Acceptance criteria
- `python3 -m unittest discover -s tests -v` (Python 3.10, git 2.34.1 locally) → all tests pass, including
  tests/test_commit_ownership.py; no test needs network access. (A1) 115 tests after Amendment 1; (A2) 120 after
  Amendment 2; (A3) 124 after Amendment 3.
- The same command under Python 3.12 in CI (.github/workflows/test.yml, unchanged) → passes, and so does the
  agent-frontmatter step.
- `git diff main --stat` → only hooks/guard.py, (A1) the nine agent files, PIPELINE.md, README.md, tests/test_hooks.py,
  tests/test_commit_ownership.py and this spec.
- `git diff main -- bin/ install.sh .github/` → empty.
- (A1) `git diff main -- agents/sdlc-api-contract.md agents/sdlc-analyst.md agents/sdlc-spec-writer.md agents/sdlc-reviewer.md agents/sdlc-test-architect.md`
  → exactly two added lines per file (the two R25 lines, A2 text) and no removed line.
- `grep -n "siblings, commit" README.md PIPELINE.md agents/sdlc-debugger.md` → nothing.
- (A3) `grep -n -e GIT_PREFIX -e GIT_OPTION -e GIT_PULL -e PUSH_OR_PR hooks/guard.py` → nothing.
- (G3) `grep -c "it has no section titled" README.md` → `0`.

## Assumptions
- **The stage commit is found by an exact subject match (awk), not `git log --grep`.** The brief suggested `--grep`.
  But `--grep` matches any line of the message, so a body line can match (shown in a scratch repo). It is also a
  regex, so a `.` in the slug would need escaping. Comparing `%s` exactly needs no escaping, as long as the slug has
  no backslash or quote. The slug rule (letters, digits, `.`, `_`, `-`) guarantees that.
- **(A3, updated) Rule 5 has rule 4's read-only exception** (`read_only_use`, reused unchanged). Without it, every
  governed agent running `grep -n "git commit" …` or `echo git commit` would be told it "may not commit", which is
  wrong and confusing. The reviewer and the doc writer read files that mention commits all the time. The exception
  opens no bypass: a segment that runs `git commit` is never read-only.
  - The first brief said "reuse the existing COMMIT regex". A0 did, A2 widened it, and A3 replaced it with the word
    rule `commits()` (R27). The exception applies to the word rule as it did to the regex.
  - As merged, rules 1 and 2 have the same exception (A3).
- **Check order: rule 2, then rule 5, then rule 4.** On main, the more specific "work happens on a feature branch"
  reason wins. On a feature branch, a commit message with trigger words gets the commit reason (what to do instead),
  not rule 4's.
- **`MAY_COMMIT` is an exact name**, so a future `sdlc-api-contract-v2` would be governed until it is added.
- **(A3, updated) `git commit-tree` is denied**, because `commit-tree` holds the word `commit` (R27: `-` is not a word
  character). Under the base regex it was denied as a side effect of the word boundary before `-tree`; the word rule
  denies it on purpose. That is accepted: no stage agent needs it.
- **Stage commits wait until the pipeline moves past the stage; fixups are made right after each run.** This matches
  the person's answer for the bug pipeline (commit after the go-ahead). It keeps re-runs within a stage (for example,
  the spec revised before gate 2 approval) in the stage commit, and it leaves work uncommitted while the person
  decides.
- **In parallel steps 3 and 4, `tests:` is committed before `feat:`.** That matches the sequential order and the
  tidy's fold map.
- **(A2, changed) Roles follow the agent in the feature pipeline and the path in the bug pipeline.** In both, the path
  decides the sdlc-tidy role (R28). In the feature pipeline the path must also match the agent: the test writer's
  files must be tests, and the implementer's and doc writer's code or docs. One debugger produces the test, the fix
  and possibly docs, so only the path can tell them apart there.
- **(A2, changed) Documentation files** are those whose name starts with `README` or `CHANGELOG`, in any folder, plus
  everything under the top-level `docs/` folder outside `docs/specs/`. There is no `*.md` rule, so in this repo
  agents/*.md and PIPELINE.md are code. There is no project override either (Non-goals). This replaces the A0 rule,
  which used the doc writer's file set, including `*.md`.
- **(A2, changed) The bug-pipeline slug** is fixed before the first commit. It is the first free candidate of
  `<stem>`, `<stem>-fix`, `<stem>-fix-2`, … The stem is the spec's slug or the branch name, as before. The candidate
  list starts with the stem itself, not with `<stem>-fix`, so a dedicated bug branch keeps its plain name
  (`fix/login-crash` → `login-crash`). A stem that is already used, or whose raw tag exists from an earlier tidy,
  moves on to `-fix`. "Used" means a stage subject in `<base>..HEAD` only. Older stage subjects on the base branch
  don't matter, because the lookup only reads `<base>..HEAD`.
- **(A2, new) The debugger may change files in step 6**, but only what verifying the fix needs. The finding takes this
  as given, and the step report already left step 6 open, so the step-mode sentence now says "steps 4, 5 and 6", and
  the hand-over lists step 5 and step 6 files together as fix files. The alternative is to forbid step-6 changes and
  stop the run when one happens. That would also be consistent, but stricter for the debugger.
- **(A2, new) The regression test must sit in a test path.** If no step-4 file is in the tests role, the run stops
  before the first commit. Otherwise `tests: <slug>` would be empty, and the test would land in `fix:`.
- **(A2, new) The feature pipeline now stops on a test-writer file outside the test paths**, for example a fixture in
  `testdata/`. The test writer's rules allow fixtures and helpers anywhere, but such a file would put a code-role file
  into `tests:`. Such projects add the folder to `.sdlc/test-paths`.
- **(A2, new) A file keeps its role.** A change to a file that is already in a commit is a fixup of that commit's
  role. Because the role comes from the path, this always agrees with R28, so no fixup mixes roles. The one exception
  is a feature-pipeline file the person told the orchestrator to commit against its role.
- **(A2, new) After a tidy, the new branch tip counts as "the commit you made last".** Without this, the HEAD check
  would stop every run after a mid-branch tidy, for example a bug fix tidied on a feature branch.
- **(A2, changed) The slug rule** combines sdlc-tidy's own checks (bin/sdlc-tidy:163-169) with the lookup's character
  limit. The first character must be a letter or digit, so the `-` that sdlc-tidy rejects is caught. Then the slug
  must pass `git check-ref-format "refs/tags/sdlc/<slug>/raw"`, which catches `.x`, `x.lock` and `x.`.
- **(A2, superseded by A3) Rule 1 got the wider git-option prefix.** A3 makes rule 1 a word rule instead. That still
  covers `git -C "/a b" push`, the case that motivated A2.
- **(A2, superseded by A3) `GIT_OPTION` accepted long options, and the spec writer did not run the A2 regex.** Both
  are gone: A3 parses no options, and the A3 code was run (below).
- **(A2, new) `run()` passes `GIT_ENV` for every test in tests/test_hooks.py**, the run-log tests included. They need
  no `GIT_*` variable. guard.py itself still inherits the caller's environment in `current_branch`, which is out of
  scope.
- **(A2, changed) The R25 lines** add "or reach its effect another way" (W1) and "is allowed and not a work-around;
  carry on" (W2). "to get past the guard" is dropped from the first line, to keep it at 128 characters.
- **(A3, new) A word is a match with no ASCII letter, digit or underscore right before or after it.** The match is
  case-sensitive, as rule 4 is. So `commit-graph`, `commit-tree`, `git-commit`, `--no-commit`, `commit.gpgsign` and a
  path such as `src/commit.py` count as the word `commit`. `commits`, `committed`, `uncommitted`, `Commit`,
  `test_commit_ownership`, `pushd` and `push_rule` do not count. The underscore rule keeps this repo's own test names
  and unittest commands free to run.
- **(A3, new) Rule 1 gets rule 4's read-only exception**, which it never had. So `echo git push`,
  `grep -n "git push" README.md` and `git log --grep push` now pass. A read-only command cannot push, and this keeps
  rules 1, 4 and 5 consistent.
- **(A3, new) Rule 2 uses the same `commits()` test, read-only exception included, and still applies to every sdlc
  agent**, not only sdlc-api-contract. On main, a governed agent's commit still gets rule 2's reason, as the existing
  tests require, and a read-only mention such as `grep -n "git commit" README.md` now passes there. Before A3, rule 2
  denied it. The brief said rule 2 is "only relevant for sdlc-api-contract now". Keeping it for every agent changes no
  reason and keeps the "work happens on a feature branch" message.
- **(A3, new) The gh rule is word order, not adjacency:** the word `gh`, later `pr`, later `create` or `merge`.
  This catches `gh -R o/r pr create` and `gh pr  merge`. It still misses `gh pr new` and `gh api -X POST …/pulls`
  (Known issues K5), which the README limits bullet lists (G3).
- **(A3, new, a changed non-goal) Rule 4's trigger becomes linear.** The timing row needs it: on the 5000-option
  command, the old `GIT_PULL` search alone took 1.54 s, because every `--git-dir` holds the word `git` and `.*`
  scans the rest each time. A long enough command would pass the hook timeout and fail open. `git_then_pull` denies
  exactly the same commands, since the first `git` leaves the longest rest. The name `GIT_NAME` is used so that A2's
  removed `GIT_WORD` does not come back with another meaning.
- **(A3, new) The timing bound is 0.5 s per guard subprocess, interpreter start-up included.** Locally that took
  0.015-0.048 s, which leaves about 10× margin for a slow CI runner. The 40-option form is the one that made A2 back-
  track: on the branch's A2 `COMMIT` regex, 20 options already took 0.55 s, growing about ×4 per two options.
- **(A3, new) The hand-over lists each file once, under the last step that changed it, and the "file in both lists:
  stop" rule is gone.** Roles come from the path, so the two lists are only a guide, and a file changed in step 4 and
  again in step 6 is normal.
- **(A3, decided) README_A1 now says "or reach its effect another way"**, to match the first R25 line (the reviewer's
  drift note).
- **(A3, G3 corrected) The README describes the push and commit rules as word rules with the same limits as rule 4.**
  - Not caught: words built at run time, aliases, scripts, commands that make commits under another name, and
    (G3) splitting the word itself with a backslash-newline, `$'…'`/`$"…"` or braces (K2-K4).
  - Covered: quotes and backslashes that wrap a whole word, git's own options, a continuation between words, and
    `$(…)` values.
  - A3's text claimed that quoted values, options and line continuations "do not help" in general. That overclaimed,
    and G3 removes it.
  - Rule 2's branch coming from the folder, not `-C`, is documented as a known limit and not fixed.
- **(G3, new) The README limits bullet is the doc writer's working-tree wording, with two fixes:** a closed line
  break, and a last sentence that links to "Known issues". README_A1 is no longer the bullet's very last sentence:
  the link follows it. R26 and the README_A1 test row say so.
- **(A3, new) How the A3 guard code was checked.** The spec writer built it from hooks/guard.py at e3998b0 by the five
  edits in Design, in a scratch folder, with the script in a file written with the Write tool.
  - It ran 661 agent × command cases through the A3 guard as a hook subprocess, in throwaway repos on feature/x and
    on main: 0 mismatches. It also ran the branch's 120 tests against the A3 guard: exactly 3 failed, the three rows
    A3 shrinks.
  - Two of the spec writer's Bash commands were denied by the guard during A2 and A3, by rule 1 and rule 4, because
    their text held those words. Neither was rephrased; the checks moved into a file, as instructed.
- **Documentation files in the bug pipeline** (A0 text, superseded by the A2 assumption above).
- **The bug-pipeline slug is fixed at the first commit**, so all subjects and the tidy tag use one slug, even if the
  debugger names a spec later. This adjusts the tidy-step slug rule (PIPELINE.md:80-81) to "the one the commits use".
- **The fix-round `--show` check (R17) is an addition.** It reuses the read-only preview to catch a mixed-role fixup
  (M18) or a target problem (M14/M17) at once, instead of at gate 3. It cannot see conflicts (M19), which only the
  tidy finds.
- **The test writer's worktree goes outside the repository.** A worktree inside it shows up as untracked and would
  stop the R12 check.
- **Staging and resetting are forbidden only in the agent files,** not by the guard (Non-goals). The reviewer already
  has the same sentence (agents/sdlc-reviewer.md:26-27).
- **Stage commits have no body.** The fixed subject is the whole message, so sdlc-tidy's message check (tidy R12) and
  the lookup stay simple.
- **docs/specs/tidy-history.md stays unchanged.** Its K1 is a record of the state at merge. The README is where users
  read the current limits.
- **The "Rules that must hold are hooks" row is updated too,** although the brief did not list it, because it lists
  what the hook denies and would otherwise be wrong.
- **Because install.sh links hooks/ to this checkout,** the new rule applies to this branch's own agents as soon as
  guard.py changes in the working tree. The implementation steps say how to verify it anyway.
- (A1) **Placement in agents with no Rules section.** The brief said "its rules section (Ground rules for the
  debugger)". The analyst, spec writer and reviewer have no `## Rules` section either, so they get the lines in Ground
  rules, as the debugger does. No new section is created.
- (A1, A2) **Two bullets, not one.** Each sentence gets its own bullet line (A2: 128 and 124 characters), so neither has
  to wrap and the test can compare whole lines. A fixed position (the last two bullets, in order) gives the implementer
  no choice to make. The test checks the section, the order and that the lines are adjacent, not the position within
  the section.
- (A1) **The test pins the set of agent files** to the nine names. A tenth agent file fails the test until it is
  added to `GUARD_RULE_SECTION`, so a new agent cannot ship without the lines.
- (A1) **README_A1 says "where it is enabled".** The permission classifier is a Claude Code feature that depends on
  the session's permission mode, so the README does not promise it is always there. The HEAD check covers commits only.
  The README sentence names both, as the brief asked. It does not mention the Read/Grep/Glob line, which concerns
  only how agents read files, not a limit of the guard.
- (A1) **The README sentence goes into the rule-5 limits bullet**, the guard limit closest to the incident, not into
  the rule-4 bullet or the guard bullet. The rule itself covers every denial.
- (A1) **A README test row was added** besides the AgentFiles row, so R26 has a test, like every R.

## Known issues (recorded at gate 3, not fixed on this branch)
The branch merges with these known issues, in priority order. None of them adds a requirement here; each has a
planned home.
- **K1 (regression, review F2).** A plain `sdlc-tidy <slug> --show` run by an agent is denied when the slug contains
  the word `commit` or `push`, because `pushes()` and `commits()` lack rule 4's `show_run` exception. Fix:
  `not (read_only_use(command) or show_run(command))` in both. → follow-up branch.
- **K2.** A backslash-newline inside a trigger word (`git com\` + newline + `mit`, `git pu\` + newline + `sh`) gets
  past rules 1, 2, 4 and 5, because the quote strip removes the backslash but keeps the newline. Fix: remove each
  backslash-newline before the quote strip. → follow-up branch.
- **K3.** `$'…'` or `$"…"` inside the word (``git com$'m'it``) gets past rules 1, 2, 4 and 5. Fix: handle a `$` before a
  quote in the strip. → follow-up branch.
- **K4.** Brace expansion inside the word (`git co{m,}mit`, `git pu{s,}h`) gets past rules 1, 2, 4 and 5.
  → follow-up branch.
- **K5 (pre-existing).** Rule 1 does not catch `gh pr new` (an alias of `create`) or `gh api -X POST …/pulls`.
  → follow-up branch.
- **K6.** Test runs whose paths or arguments contain the words are over-blocked, for example
  `go test ./internal/push/...` and `pytest tests/push/`. Fix idea: match `push` and `commit` only after a `git` or
  `gh` word, keeping the quote strip. → follow-up branch.
- **K7 (G3).** sdlc-api-contract's commit messages that mention pull are denied by rule 4. The README limits bullet
  documents this as over-blocking. → follow-up branch.
- **K8.** Role order: `docs/testing/test-strategy.md` matches the default `testing/` test path before the `docs/`
  rule, so it counts as tests, not docs. Fix: check `docs/` before the test paths, or exclude `docs/` from the
  default test paths. → follow-up branch.
- **K9.** The bug-slug check (R29 b) tests only `refs/tags/sdlc/<slug>/raw`. sdlc-tidy's `tag_clash` also refuses
  `refs/tags/sdlc`, `refs/tags/sdlc/<slug>`, and anything under `refs/tags/sdlc/<slug>/raw/`. → follow-up branch.
- **K10.** The 0.5 s timing bound (R32) includes interpreter start-up and may flake on a slow CI runner. Fix: time the
  decision functions in-process, or raise the bound. → follow-up branch.
- **Still open from spec 1 (docs/specs/tidy-history.md, "Known issues"):** each → follow-up branch.
  - tidy-history K2: the printed commands do not shell-quote the slug, branch, tag and remote;
  - tidy-history K3: a bad `.sdlc/test-paths` regex or a non-UTF-8 `.sdlc/test-cmd` gives a traceback instead of a
    refusal;
  - tidy-history K4: the printed push assumes the same remote branch name and is not pinned to the raw commit;
  - tidy-history K5: the printed `~/.claude/bin/sdlc-tidy` ignores `CLAUDE_CONFIG_DIR`;
  - tidy-history K6 (priority): the guard crashes on an invalid `.sdlc/test-paths` regex, so rule 3 fails open.
- **Tidy-history Q5 is superseded.** It asked whether rules 1 and 2 should stop matching raw text. A3 made rules 1, 2
  and 5 word rules like rule 4. The gaps that remain are K2-K4 and K6 above.

## Open questions
None blocking.
1. Confirm the read-only exception for rule 5 (Assumptions). Without it, a governed agent's `grep "git commit" …` is
   denied with "may not commit".
2. Commit-message linters: commitlint's default types include `feat`, `fix`, `docs` and `test`, but not `tests` or
   `spec`. A repo that enforces them in a commit-msg hook will reject `tests:` and `spec:` commits (E12 stops the run).
   Keep the subjects as chosen, or use `test:` instead of `tests:`?
3. (A3, answered) Rules 1, 2 and 5 now use a word-based reading, as asked here and in tidy-history's Q5. What is left
   are the shared limits: words built at run time, aliases, scripts, `gh api`, and rule 2's branch coming from `cwd`
   (see "Known issues", K2-K6).
4. (A1) Answered: the user chose to add the second line, GUARD_RULE_READ. R25 is two lines (E25).
5. (A2, A3) Confirm the judgement calls the lead shows before code:
   - the debugger may change files in step 6, against the alternative of forbidding it;
   - the bug slug starts from the plain stem before `-fix`;
   - (A3) rule 2 stays for every sdlc agent, with the read-only exception;
   - (A3) rule 1 gets the read-only exception;
   - (A3) rule 4's trigger becomes linear.
   A2's "rule 1 gets the wider prefix" is moot.

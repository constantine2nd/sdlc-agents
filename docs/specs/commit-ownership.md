# The orchestrator commits each stage; the agents don't commit
Status: approved at gate 2; Amendment 1 (no work-arounds of a guard denial) · Author: sdlc-spec-writer · Date: 2026-11-28

Amendment 1 adds R25, R26, E24, E25, two test-plan rows and the "Amendment 1" section. It changes R5, one goal, one
non-goal, the Files table and one acceptance criterion. Changed or new items are marked (A1). The user answered
Amendment 1's open question 4: R25 is two lines, the second one saying that the Read, Grep or Glob tool is not a
work-around.

## Summary
The pipeline agents stop committing. The orchestrator (the main Claude Code session) commits each stage's work as one
commit with a fixed subject (`spec: <slug>`, `tests: <slug>`, `feat: <slug>` or `fix: <slug>`, `docs: <slug>`). It commits
every later change from a role as `git commit --fixup=<hash>` of that role's stage commit, so `bin/sdlc-tidy` (spec 1,
merged) can fold the history at gate 3. A new guard rule denies `git commit` to every sdlc agent except
sdlc-api-contract. That also closes known issue K1 of docs/specs/tidy-history.md: an agent's commit whose message
mentioned pull, rebase or sdlc-tidy was denied, and no one was told to make it instead. (A1) Every agent file also
tells the agent not to work around a guard denial, so a prompt rule backs the hook. Reading with the Read, Grep or
Glob tool instead of a denied read-only command does not count as a work-around.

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
- **Guard.** hooks/guard.py lists its rules in the module docstring (hooks/guard.py:6-12). `COMMIT` is the regex
  `\bgit\b(?:\s+-[cC]\s+\S+)*\s+commit\b` (hooks/guard.py:24). A denial goes through `deny(reason)`
  (hooks/guard.py:36-42). Only agents whose `agent_type` starts with `sdlc-` are governed (hooks/guard.py:149-151). The
  Bash rules are checked in order: push/PR (rule 1, :159-160), commit on main or master (rule 2, :161-162), then
  rebase/pull/sdlc-tidy (rule 4, :163-166). `read_only_use(command)` (hooks/guard.py:85-103) is rule 4's read-only
  exception. install.sh links the repo's `hooks/` folder into `~/.claude/hooks/sdlc-agents` (install.sh:35-36), so a
  change to hooks/guard.py takes effect at once for every agent, including the agents working on this branch.
- **What `COMMIT` matches** (checked with Python 3.10 on the regex as it is): it denies `git commit -m x`,
  `git commit --fixup=abc`, `git -C /x commit`, `git -c a=b commit`, `cd x && git commit`, `bash -c "git commit -m x"`,
  `/usr/bin/git commit`, `git commit-tree …` (the match ends at the word boundary before `-tree`), `echo git commit`
  and `grep -n "git commit" README.md`. It does not match `git --no-pager commit`, `git 2>/dev/null commit`,
  `git-commit`, `/usr/lib/git-core/git-commit`, `git -c alias.ci=commit ci`, `git ci`, `git merge`, `git cherry-pick`,
  `git revert`, `git am`, `git stash`, `git add`, `git reset` or `git log --grep commit`.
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
  sorted with guard.py's `test_patterns` (bin/sdlc-tidy:266-272).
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

Non-goals (do not build these)
- No change to bin/sdlc-tidy. The M19 hint about plain commits goes to a follow-up branch.
- No change to rule 4, to rule 1, or to rule 2's behaviour, and no word-based reading for rules 1 and 2 (Q5 of
  tidy-history stays open).
- (A1) No change to the analyst, spec writer, reviewer, test architect or sdlc-api-contract agent files, other than the
  two R25 lines.
- No commit helper script, no hook check of commit subjects, and no run-log change.
- No guard rule for `git add`, `git reset`, `git stash`, `git merge`, `git cherry-pick`, `git revert` or `git am`.
- (A1) No guard change for Amendment 1: the work-around rule is a prompt rule only.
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
R4. The debugger's step 8 must be "Hand over", with the exact text in Design. It lists the regression-test files
    (step 4) and the fix files (step 5) as two lists and changes nothing. Step-report item 3 says that steps 1–3, 7 and
    8 change no files.
R5. (A1) agents/sdlc-api-contract.md keeps its commit instructions. Its only change is the two R25 lines. It is the
    only sdlc agent that may commit.

Guard
R6. (rule 5) hooks/guard.py must deny a Bash command from an sdlc agent whose `agent_type` is not exactly
    `sdlc-api-contract` when `COMMIT` matches the command, on any branch, unless `read_only_use(command)` is true. The
    deny reason is exactly
    `<agent> may not commit: the orchestrator commits each stage (spec:, tests:, feat:/fix:, docs:). Leave your changes in the working tree and report.`
R7. The Bash rules are checked in this order: rule 1 (push/PR), rule 2 (commit on main/master, unchanged, still applies
    to sdlc-api-contract), rule 5, rule 4. So a governed agent's commit on main gets rule 2's reason, and a governed
    agent's commit whose message mentions rebase, pull or sdlc-tidy gets rule 5's reason, not rule 4's. The module
    docstring lists rule 5 (Design).
R8. The main session (empty `agent_type`) and agents whose name does not start with `sdlc-` stay ungoverned. A commit by
    sdlc-api-contract on a feature branch gets no decision from rule 5.

PIPELINE.md
R9. PIPELINE.md must have a new section `### Commits` (exact text in Design). It defines one commit per stage with a
    fixed subject and no body: `spec: <slug>`, `tests: <slug>`, `feat: <slug>`, `docs: <slug>` (feature pipeline) and
    `tests: <slug>`, `fix: <slug>`, `docs: <slug>`, `spec: <slug>` (bug pipeline). A slug with a character other than
    letters, digits, `.`, `_` and `-` stops the run with a request for a slug.
R10. Stage commits are made when the pipeline moves past the stage: `spec:` after the approval at gate 2, `tests:` when
    step 3 is accepted, `feat:` when step 4 is done, `docs:` after step 7. While the orchestrator stops to show the person
    something about an agent's work, that work stays uncommitted until the person's answer lets the pipeline go on. A
    run that changed no file gets no commit, never an empty one.
R11. Commits use explicit paths only (`git add -- <path>...`, then `git commit -m "<subject>"`), never `git add -A`,
    `git add .` or `git commit -a`, with one role per commit. In parallel steps 3 and 4, the test writer's files and the
    implementer's files go into `tests:` and then `feat:`. Before the first of the two, `git status` must list exactly
    the files of both reports, with no file in both.
R12. Before each commit, `git status --porcelain --untracked-files=all` must list exactly the files in the agent's
    report, and HEAD must still be the commit the orchestrator made last (at the start: the branch tip when the run
    began). Otherwise the orchestrator stops and shows the person. It commits none of the unexpected files, and never
    rewrites or drops a commit it didn't make.
R13. Once a role has its stage commit, every further change from that role (fix round, test dispute, spec update, a
    change asked for at a gate) is committed as `git commit --fixup=<hash>` of that stage commit, right after the
    agent's run. A role's first change is always its stage commit, wherever it comes.
R14. The orchestrator finds a stage commit with exactly this command, on one line in PIPELINE.md:
    `git log --format='%H%x09%s' <base>..HEAD -- | awk -F '\t' -v want='<prefix>: <slug>' '$2 == want { print $1 }'`.
    It must print exactly one hash. With none or more than one, the orchestrator stops and shows the person.
R15. PIPELINE.md must explain why a later change is never a plain commit: a plain commit after a stage commit that
    touches the same file makes the later fold conflict, so sdlc-tidy refuses.
R16. A fixup holds files of one sdlc-tidy role only (spec, tests, code/docs). In the feature pipeline, an agent's change
    that spans two roles stops the run. It is committed as one mixed fixup only if the person says so, and then
    `--allow-mixed` is passed to sdlc-tidy, `--show` included.
R17. After committing fixups, the orchestrator runs `~/.claude/bin/sdlc-tidy <slug> --show`. A refusal stops the run.
R18. A failing commit hook stops the run; `--no-verify` is never used. If a project's CLAUDE.md tells the agents to
    commit, the guard still denies it, and the orchestrator commits as PIPELINE.md says.
R19. sdlc-reviewer and /code-review (feature steps 5-6, bug steps 2-3) start only when
    `git status --porcelain --untracked-files=all` prints nothing.
R20. Bug pipeline: one slug for the whole run, fixed at the first commit (the spec's slug if the debugger has named a
    spec by then, else the branch name after its last `/`), and used for the tidy too. After a debugger run the
    pipeline moves on from (the person's go-ahead at a step gate, or the end of a run without stops), the orchestrator
    commits what is due and not yet committed, in this order: `tests: <slug>` once step 4 is done, `fix: <slug>` once
    step 6 is done (the step-5 files that are not documentation), then `docs: <slug>` (the step-5 documentation
    files). The file lists come from the step reports or from the step-8 hand-over. Fix-round changes are fixups
    split by file: test files of `tests:`, documentation files of `docs:`, the rest of `fix:`. A role with no commit
    yet gets its stage commit. The process list in PIPELINE.md says "hand-over" instead of "commit".
R21. Feature pipeline text: the gate-3 summary lists the commits with `git log --oneline <base>..HEAD`. Step 3 tells
    the test writer to use a worktree outside the repository and remove it before it reports. Step 8 says that each
    fixup folds into its own stage. "Throughout" names "an agent committed" as a broken rule. The existing phrases
    checked by tests/test_tidy.py `Docs` stay.
README.md
R22. README.md must (exact text in Design):
    - describe rule 5 in the guard bullet, including the phrase "every sdlc agent except sdlc-api-contract";
    - say in the "Clean history, raw kept" row that the agents never commit and the orchestrator does, with the subjects;
    - add the commit denial to the "Rules that must hold are hooks" row;
    - change the debugger row's step list to end with "siblings, hand-over";
    - remove the K1 bullet ("Known issue: until the agents stop committing …");
    - add a bullet to "What it does not do yet" on the limits of rule 5.
Tests and compatibility
R23. The new and changed tests follow tidy-history R25: no network, no global git identity, and no global or system
    git config. `python -m unittest discover -s tests -v` picks them up with no CI change.
R24. sdlc-tidy must fold fixups made with `git commit --fixup=<hash>` of the fixed-subject stage commits, in both the
    feature and the bug layout, with no change to bin/sdlc-tidy.
Amendment 1
R25. (A1) Every agent file in agents/ (all nine) must contain these two lines, each exactly once and each a whole line
    (not wrapped). GUARD_RULE comes first and GUARD_RULE_READ on the very next line, as the last two bullets of the
    section given in Design, "Guard work-around rule":
    - GUARD_RULE: `- If the guard denies a command, do not rephrase, split or wrap it to get past the guard; stop and report the denial.`
    - GUARD_RULE_READ: `- Using the Read, Grep or Glob tool instead of a denied read-only command is not a work-around.`
R26. (A1) README.md's rule-5 limits bullet in "What it does not do yet" must end with the sentence README_A1:
    `Every agent is also told not to rephrase, split or wrap a denied command to get past the guard; Claude Code's permission classifier, where it is enabled, and the orchestrator's HEAD check are the backstops.`

## Design

### Files
| File | Change |
|---|---|
| `hooks/guard.py` | `MAY_COMMIT`, rule 5 in `main()` between rules 2 and 4, docstring rule 5. |
| `agents/sdlc-test-writer.md` | Lines 38-39 → RULE; final report item 6; (A1) the two R25 lines. |
| `agents/sdlc-implementer.md` | Line 33 → RULE; final report item 8; (A1) the two R25 lines. |
| `agents/sdlc-doc-writer.md` | Line 40 → RULE; final report item 1 reworded; (A1) the two R25 lines. |
| `agents/sdlc-debugger.md` | RULE after line 26; step-report item 3; step 8 → Hand over; final report item 9; (A1) the two R25 lines. |
| (A1) `agents/sdlc-analyst.md`, `agents/sdlc-spec-writer.md`, `agents/sdlc-reviewer.md`, `agents/sdlc-test-architect.md`, `agents/sdlc-api-contract.md` | The two R25 lines only. |
| `PIPELINE.md` | New `### Commits` section; the Feature and Bug pipeline sections replaced; one Throughout line. |
| `README.md` | Guard bullet, two design-rule rows, debugger row, K1 removed, rule-5 limits bullet; (A1) README_A1. |
| `tests/test_hooks.py` | Rule-5 tests; two existing tests adjusted; `SDLC_AGENTS` gains sdlc-api-contract. |
| `tests/test_commit_ownership.py` (new) | Agent-file, PIPELINE.md and README checks; lookup and tidy integration tests; (A1) two rows. |

### Conventions to follow
- Guard: rule regexes and sets are module-level constants (hooks/guard.py:23-25, :64-74). Deny reasons say what is
  denied and what to do (hooks/guard.py:160, :162). Rules are listed in the docstring (hooks/guard.py:6-12).
- Tests: unittest, scripts run as subprocesses with `sys.executable` and a timeout (tests/test_hooks.py:14-17).
  Throwaway repos come from `GitRepo` (tests/test_hooks.py:26-38) or `TidyRepo` (tests/test_tidy.py:34-164). Test names
  are sentences, and `# Covers: R#, E#` comments go next to them (tests/test_hooks.py:85, tests/test_tidy.py:1365).
- Doc checks: read the file from `ROOT` and compare against whitespace-collapsed section text
  (tests/test_tidy.py:1346-1366).
- Markdown: lines wrapped near 120 characters, list continuation indented to match the existing text (PIPELINE.md:33-37).

### Guard (R6-R8)
After `COMMIT` (hooks/guard.py:24):
```python
MAY_COMMIT = {"sdlc-api-contract"}  # rule 5: the one-off setup agent outside the pipelines commits its own work
```
In `main()`, Bash branch, between rule 2 (:161-162) and rule 4 (:163):
```python
        if COMMIT.search(command) and agent not in MAY_COMMIT and not read_only_use(command):
            deny(f"{agent} may not commit: the orchestrator commits each stage (spec:, tests:, feat:/fix:, docs:). "
                 "Leave your changes in the working tree and report.")
```
Add to the docstring after rule 4:
```
  5. Only sdlc-api-contract may commit (rule 2 still applies to it). Every other sdlc agent leaves its changes in
     the working tree for the orchestrator. A plain read-only command that only mentions `git commit` passes, as in
     rule 4. Checked after rule 2 and before rule 4.
```
`MAY_COMMIT` is an exact-name set: `sdlc-api-contract-x` is governed. `read_only_use` is reused unchanged. So
`grep -n "git commit" PIPELINE.md`, `echo git commit` and `git log --grep "git commit"` pass, while
`grep x f && git commit -m y`, `git commit -m x | cat` and `echo "$(git commit -m x)"` are denied.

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
  - step 8 (:61-62) becomes
    ```
    8. **Hand over.** Change nothing. List the regression-test files (step 4) and the fix files (step 5) as two
       separate lists, each path once, and check that `git status --porcelain --untracked-files=all` shows no other
       file. The orchestrator commits the test first, then the fix.
    ```
  - append to the final report:
    `9. Files changed (left uncommitted; the orchestrator commits them): the regression-test files and the fix files, as two lists`.
- agents/sdlc-api-contract.md: no change for R1-R4. (A1) It gets the two R25 lines.

### Prose test patterns (R2)
In each of the four files, no line may match any of these (Python `re`, `re.I`):
- P1 `^\s*(?:[-*]|\d+\.)\s+(?:\*\*)?commit\b`: a list item that starts with "Commit";
- P2 `\bone commit\b`;
- P3 `\bcommit (?:on|the|it|them|your)\b`.
All of today's commit instructions match at least one of them. RULE, the report items, the hand-over text and the
ground-rule line match none. (A1) Neither R25 line matches any of them.

### Guard work-around rule (R25, R26, A1)
The two lines are separate bullets, ASCII only, and neither may be wrapped. GUARD_RULE is 117 characters and
GUARD_RULE_READ is 95, each including the leading `- `:
```
- If the guard denies a command, do not rephrase, split or wrap it to get past the guard; stop and report the denial.
- Using the Read, Grep or Glob tool instead of a denied read-only command is not a work-around.
```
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
- If the guard denies a command, do not rephrase, split or wrap it to get past the guard; stop and report the denial.
- Using the Read, Grep or Glob tool instead of a denied read-only command is not a work-around.

## When the spec is unclear
```

README_A1 is appended to the rule-5 limits bullet in "What it does not do yet". It goes after "…, and stops if an
agent committed anyway." and is wrapped like the rest of the bullet. So the bullet ends:
```
  is). Staging and resetting are forbidden only in the agent files. Before each commit, the orchestrator checks that
  HEAD is still the commit it made last, and stops if an agent committed anyway. Every agent is also told not to
  rephrase, split or wrap a denied command to get past the guard; Claude Code's permission classifier, where it is
  enabled, and the orchestrator's HEAD check are the backstops.
```

### PIPELINE.md (R9-R21)
1. Insert this section after "### Test strategy" (after PIPELINE.md:24) and before "### Feature pipeline". The lookup
   command must stay on one line.
```
### Commits
The sdlc agents don't commit: the guard denies it to all of them except sdlc-api-contract, a one-off setup agent
outside the pipelines. You commit their work, in the main session.
- **One commit per stage, with a fixed subject and no body.** Feature pipeline: `spec: <slug>` (spec writer),
  `tests: <slug>` (test writer), `feat: <slug>` (implementer), `docs: <slug>` (doc writer). Bug pipeline:
  `tests: <slug>` (the regression test), `fix: <slug>` (the fix), `docs: <slug>` (documentation files), and
  `spec: <slug>` if the spec writer updates a spec. `<slug>` is the feature slug; in the bug pipeline, see its step 1.
  If it has a character other than letters, digits, `.`, `_` and `-`, stop and ask me for one.
- **When.** Commit a stage when the pipeline moves past it; the steps below say where. While you stop to show me
  something about an agent's work, leave that work uncommitted, and commit it once my answer lets the pipeline go on.
  A run that changed no file gets no commit, never an empty one.
- **Explicit paths only:** `git add -- <path>...` with the files the agent's report lists, then
  `git commit -m "<subject>"`. Never `git add -A`, `git add .` or `git commit -a`. One role per commit.
- **Check before each commit** that `git status --porcelain --untracked-files=all` lists exactly the files the
  agent's report lists, and that HEAD is still the commit you made last (at the start: the branch tip when the run
  began). Otherwise (a file no report lists, a listed file with no change, a commit you didn't make) stop and show me.
  Don't commit such files, and never rewrite or drop a commit you didn't make.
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
- **One sdlc-tidy role per fixup:** spec (`docs/specs/`), tests (the project's `.sdlc/test-paths`, or the guard's
  default test paths) or code/docs (the rest). In the bug pipeline, split the changes into one commit per role (see
  there). In the feature pipeline, an agent's change that spans two of them broke that agent's rules: stop and show me.
  Commit it as one fixup only if I say so, and then pass `--allow-mixed` to sdlc-tidy, `--show` included.
- **After committing fixups,** run `~/.claude/bin/sdlc-tidy <slug> --show` (with `--base <base>` if the base is not
  main or master). If it refuses, show me the reason and stop.
- **Hooks:** if a commit hook fails, show me its output and stop; never use `--no-verify`.
- If a project's CLAUDE.md tells the agents to commit, the guard still denies it: commit as described here.
```
2. Replace the whole "### Feature pipeline" section (PIPELINE.md:26-64) with the text below. Step 1, the reviewer and
   /code-review sub-bullets, the API-contract paragraph and the first six lines of step 8 are unchanged.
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
   - **Steps 3 and 4 in parallel** when the spec fixes the interfaces the tests use (names, signatures, texts):
     the test-writer touches only test files, the implementer only production code, neither reads the other's
     work. When both are done, commit `tests: <feature-slug>` with the test writer's files, then
     `feat: <feature-slug>` with the implementer's. Before the first of them, `git status` must list exactly the
     files of both reports, with no file in both; otherwise stop and show me. Then run the tests: a failure is a
     code bug (back to the implementer; its change is a fixup of `feat:`) or a test/spec dispute (show me). With a
     spec that leaves interfaces open, run them one after the other.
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
3. Replace the whole "### Bug pipeline" section (PIPELINE.md:66-82) with:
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
   - **Commits** (see Commits). Use one slug for the whole run, fixed at the first commit: the spec's slug if the
     debugger has named a spec by then, else the branch name after its last `/`. When you move on after a debugger
     run (my go-ahead at a step gate, or the end of a run I told you not to stop in), commit what is due and not
     committed yet, in this order: `tests: <slug>` once step 4 is done (the regression-test files), then
     `fix: <slug>` once step 6 is done (the step-5 files that are not documentation), then `docs: <slug>` (the
     step-5 documentation files, if any: `README*`, `CHANGELOG*`, `*.md` and files under `docs/`, except
     `docs/specs/`). Take the file lists from the step reports, or from the step-8 hand-over after a run of several
     steps. A file in both lists: stop and show me.
2. **sdlc-reviewer** and 3. **/code-review**, **in parallel**, on a clean tree as in feature step 5: pass the reviewer
   the base branch, the spec path if the debugger named a violated R#/E#, and the test strategy path if there is
   one. One fix round with both lists, as in the feature pipeline. Its changes are fixups split by file: test files
   of `tests: <slug>`, documentation files of `docs: <slug>`, the rest of `fix: <slug>` (a role with no commit yet
   gets its stage commit instead). Then **GATE:** a summary as in gate 3, and the tidy as in feature step 8 (slug:
   the one the commits use). If the debugger says a spec was wrong, offer to update it with sdlc-spec-writer.
```
4. In "### Throughout", PIPELINE.md:90 becomes
   `- If an agent goes against its own rules (e.g. the implementer edited tests, the test-writer touched code, or an`
   `  agent committed), stop and tell me. Don't continue as if nothing happened.`

### README.md (R22)
- Guard bullet (README.md:85-91), replaced as a whole:
```
- [hooks/guard.py](hooks/guard.py) (`PreToolUse`): denies `git push`, `gh pr create` / `merge` and `git commit` on
  main or master for every sdlc agent. It denies `git commit` on any branch to every sdlc agent except
  sdlc-api-contract, the one-off setup agent outside the pipelines: the orchestrator commits each stage (`spec:`,
  `tests:`, `feat:`/`fix:`, `docs:`) and every later correction as a fixup. A plain read-only command that only
  mentions it (`grep -n "git commit" README.md`) passes. It also denies every sdlc agent `git rebase`, every
  `git pull`, and any `sdlc-tidy` run other than a plain `sdlc-tidy <slug> --show`. It is a strict word rule, not a
  shell parser: a command that mentions `rebase`, `sdlc-tidy` or `git … pull` is denied unless it is a plain
  read-only command (such as `cat`, `grep` or `git log`), so sdlc-api-contract cannot make a commit whose message
  mentions them. It denies the implementer any edit to test files or `docs/specs/`. Test paths have sensible
  defaults (test folders, `*.test.*`, `*_test.go`, `*Test.java`, …); a project can list its own regular expressions
  in `.sdlc/test-paths`.
```
- Design-rules row (README.md:52):
  `| **Clean history, raw kept** | The agents never commit; the orchestrator does, one commit per stage with a fixed subject (\`spec: <slug>\`, \`tests: <slug>\`, \`feat: <slug>\` or \`fix: <slug>\`, \`docs: <slug>\`), and every later correction as a \`git commit --fixup\` of that role's stage commit. At the end, after the person's OK, \`sdlc-tidy\` folds the fixups into the commits they fix. The raw history stays as a tag, and the branch moves only if the files are identical and the tests pass. |`
- Design-rules row (README.md:53):
  `| **Rules that must hold are hooks** | A \`PreToolUse\` hook denies, with a reason the agent sees: any push or pull request, a commit on main, a commit by any agent other than the one-off setup agent, and the implementer editing tests or the spec. Rules a hook cannot see (the test writer touching production code) are checked by the reviewer, and the pipeline stops if one is broken. |`
- Debugger row (README.md:68): "…verify, siblings, commit; stops after each step" becomes
  "…verify, siblings, hand-over; stops after each step".
- Remove README.md:207-208 (the K1 bullet).
- Add, right after the rule-4 limits bullet (README.md:203-206). (A1) Its last sentence is README_A1 (see "Guard
  work-around rule"):
```
- The rule that denies `git commit` matches `git`, then only `-c`/`-C` options, then `commit`, as the push rule does.
  So `git --no-pager commit`, `git 2>/dev/null commit`, the `git-commit` binary, an alias (`git ci`), and commands
  that make commits under another name (`git merge`, `cherry-pick`, `revert`, `am`) are not caught (`git commit-tree`
  is). Staging and resetting are forbidden only in the agent files. Before each commit, the orchestrator checks that
  HEAD is still the commit it made last, and stops if an agent committed anyway. Every agent is also told not to
  rephrase, split or wrap a denied command to get past the guard; Claude Code's permission classifier, where it is
  enabled, and the orchestrator's HEAD check are the backstops.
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

### tests/test_commit_ownership.py (new)
- Module docstring: `"""Tests for commit ownership (spec: docs/specs/commit-ownership.md). Run: python3 -m unittest discover -s tests"""`.
- `ROOT` as in tests/test_tidy.py:16. Its own `section(text, heading)` helper, a copy of tests/test_tidy.py:1346-1357
  (do not import TestCase classes from test_tidy). `from test_tidy import TidyRepo, ENV, TIDY` is allowed:
  `discover -s tests` puts tests/ on `sys.path`, and those names are not TestCase classes.
- `STAGE_AGENTS = ("sdlc-test-writer", "sdlc-implementer", "sdlc-doc-writer", "sdlc-debugger")`, `RULE` (the bullet in
  "Agent files" with whitespace collapsed), `UNCOMMITTED = "(left uncommitted; the orchestrator commits them)"`.
- The section headings the agent-file tests use, exactly: `## Ground rules (shared by all sdlc- agents)`, `## Rules`,
  `## Process`, `## Final report (your reply)` and
  `### Step report (your reply after each step, instead of the Final report)`.
- The lookup command is taken from the raw PIPELINE.md text with this regex. There must be exactly one match:
  ```python
  LOOKUP_RE = re.compile(r"`(git log --format='%H%x09%s' <base>\.\.HEAD -- \| awk [^`\n]*)`")
  ```
  The test replaces `<base>` with `main` and `<prefix>: <slug>` with the wanted subject, and runs the command with
  `["/bin/sh", "-c", cmd]` in the repo, with `ENV` and a timeout.
- (A1) More constants:
  ```python
  GUARD_RULE = ("- If the guard denies a command, do not rephrase, split or wrap it to get past the guard; "
                "stop and report the denial.")
  GUARD_RULE_READ = "- Using the Read, Grep or Glob tool instead of a denied read-only command is not a work-around."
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
  README_A1 = ("Every agent is also told not to rephrase, split or wrap a denied command to get past the guard; "
               "Claude Code's permission classifier, where it is enabled, and the orchestrator's HEAD check are the "
               "backstops.")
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
E18. The slug has a character other than letters, digits, `.`, `_` and `-` → stop and ask the person for a slug.
E19. A fixup touches a file that a later stage commit also changed (for example README.md in `feat:` and `docs:`, then a
     gate-3 fixup of `feat:`) → it is still a fixup of its own role. The tidy may stop at a conflict: sdlc-tidy refuses
     (M19) and changes nothing, and the orchestrator shows the reason (feature step 8).
E20. A bug run of several steps without stops ("all steps") → after the run: `tests:` from the hand-over's
     regression-test list, then `fix:`, then `docs:` if any. A file in both lists → stop.
E21. The person corrects step 4 ("use an integration test instead") → no commit until the go-ahead; the redone test
     goes into `tests: <slug>`.
E22. In the feature pipeline, an agent's change spans two sdlc-tidy roles → stop and show. One mixed fixup only if the
     person says so, and then `--allow-mixed` for the tidy and its `--show`.
E23. The implementer is blocked, or reports test disputes or spec gaps → its changes stay uncommitted while they are
     shown. They are committed (stage commit or fixup) once the person's answer lets the pipeline go on.
E24. (A1) The guard denies an agent's command that does something (a commit, a rebase, a pull, an sdlc-tidy run, an
     edit the implementer may not make) → the agent does not retry it rephrased, split or wrapped (a split or built-up
     trigger word, `printf … | sh`, an alias, a script of its own). It stops and reports the denial. If it tries
     anyway, Claude Code's permission classifier (where enabled) and, for commits, the orchestrator's HEAD check catch
     it, and "Throughout" stops the run.
E25. (A1) The guard over-blocks a read-only command (rule 4 denies `grep -E "rebase|fixup" README.md`) → the agent may
     read the same content with the Read, Grep or Glob tool instead. That is not a work-around, and the agent does not
     have to stop. Retrying the denied command in another shell form is still a work-around (E24).

## Test plan
Unit tests run guard.py as a subprocess or read files; integration tests use throwaway git repos.

| Test | Covers (R#/E#) | Type | File |
|---|---|---|---|
| `GuardBash.test_commit_is_denied_for_every_governed_agent` (in `GitRepo("feature/x")`, every agent in `GOVERNED` × `git commit -m x`, `git commit --fixup=abc123`, `git commit -a -m x`, `git -C /x commit -m x`, `git -c user.name=t commit -m x`, `cd x && git commit -m y`, `bash -c "git commit -m x"`, `git commit --amend --no-edit`, `git commit-tree HEAD^{tree}`: deny, reason exactly `COMMIT_REASON.format(agent)`) | R6, E16, E17 | unit | tests/test_hooks.py |
| `GuardBash.test_api_contract_may_commit_on_a_feature_branch` (same commands, agent `sdlc-api-contract`, `GitRepo("feature/x")`: no decision) | R5, R8, E14 | unit | tests/test_hooks.py |
| `GuardBash.test_commit_on_main_is_denied` (changed: `GitRepo("main")` and `GitRepo("master")`, agents `sdlc-implementer` and `sdlc-api-contract`, `git commit -m x`: deny, reason exactly `<agent> may not commit on <branch>. Stop and report: work happens on a feature branch.`) | R7, E14, E15 | unit | tests/test_hooks.py |
| `GuardBash.test_main_session_and_other_agents_may_commit` (agents `""` and `Explore`, `git commit -m x`, `GitRepo("feature/x")`: no decision) | R8, E16 | unit | tests/test_hooks.py |
| `GuardBash.test_commit_reason_comes_before_rule_4` (`GitRepo("feature/x")`, `git commit -m "Add pull-to-refresh"` and `git commit -m "Guard: deny git rebase for sdlc agents"`: for every agent in `GOVERNED`, reason exactly `COMMIT_REASON.format(agent)`; for `sdlc-api-contract`, deny with a reason that starts with `sdlc-api-contract may not rebase, pull, or run sdlc-tidy`) | R7, E13, E14 | unit | tests/test_hooks.py |
| `GuardBash.test_staging_reading_and_mentions_pass_rule_5` (`GitRepo("feature/x")`, every agent in `GOVERNED`: `git add -- x.py`, `git reset HEAD x.py`, `git status`, `git show HEAD`, `git worktree add --detach ../w main`, `grep -n "git commit" PIPELINE.md`, `echo git commit`, `git log --oneline --grep "git commit"`, `cat README.md \| grep "git commit"`: no decision) | R6, E17 | unit | tests/test_hooks.py |
| `GuardBash.test_commit_chained_with_read_only_commands_is_denied` (`GitRepo("feature/x")`, every agent in `GOVERNED`: `grep x README.md && git commit -m y`, `git commit -m x \| cat`, `echo "$(git commit -m x)"`, `cat f; git commit -m x`: deny, reason exactly `COMMIT_REASON.format(agent)`) | R6, E17 | unit | tests/test_hooks.py |
| `GuardBash.test_read_only_uses_pass` (changed: without `git commit -m "Fix the parser"`; `SDLC_AGENTS` now includes `sdlc-api-contract`) | R7, R23 | unit | tests/test_hooks.py |
| `GuardBash.test_mentions_outside_read_only_uses_are_denied` (list unchanged; now also run for `sdlc-api-contract`, for which rule 4 is what denies the three `git commit` carriers) | R7, E14 | unit | tests/test_hooks.py |
| `AgentFiles.test_stage_agents_have_the_rule` (each file in `STAGE_AGENTS`, whitespace collapsed, contains `RULE` exactly once; for the debugger it is inside `## Ground rules (shared by all sdlc- agents)`, for the other three inside `## Rules`) | R1, E11 | unit | tests/test_commit_ownership.py |
| `AgentFiles.test_stage_agents_are_not_told_to_commit` (no line of the four files matches P1, P2 or P3; each still contains `- Never push, never open PRs, never commit to main.`) | R2 | unit | tests/test_commit_ownership.py |
| `AgentFiles.test_reports_say_the_changes_are_left_uncommitted` (`UNCOMMITTED` appears in the section `## Final report (your reply)` of each of the four files, and in the debugger's `### Step report (your reply after each step, instead of the Final report)`) | R3, E11 | unit | tests/test_commit_ownership.py |
| `AgentFiles.test_debugger_hands_over_instead_of_committing` (the debugger's `## Process` section contains `8. **Hand over.** Change nothing.`, `regression-test files (step 4)`, `fix files (step 5)` and `The orchestrator commits the test first, then the fix.`, and does not contain `8. **Commit**`; its step report contains `none for steps 1–3, 7 and 8`) | R4 | unit | tests/test_commit_ownership.py |
| `AgentFiles.test_api_contract_still_commits` (agents/sdlc-api-contract.md contains `7. **Commit** on the current branch` and not `RULE`) | R5 | unit | tests/test_commit_ownership.py |
| **A1 new:** `AgentFiles.test_every_agent_is_told_not_to_work_around_the_guard` (the names of `agents/*.md` (sorted, without `.md`) equal the keys of `GUARD_RULE_SECTION`. In each file, with `lines = text.splitlines()`: `lines.count(GUARD_RULE) == 1` and `lines.count(GUARD_RULE_READ) == 1` (whole lines, not wrapped, no leading spaces); `lines[lines.index(GUARD_RULE) + 1] == GUARD_RULE_READ` (in this order, adjacent); `section(text, GUARD_RULE_SECTION[name])` contains `GUARD_RULE + " " + GUARD_RULE_READ`; and the collapsed whole text contains each line exactly once) | R25, R5, E24, E25 | unit | tests/test_commit_ownership.py |
| `Pipeline.test_commits_section` (`section(PIPELINE.md, "### Commits")` exists and contains: `` `spec: <slug>` ``, `` `tests: <slug>` ``, `` `feat: <slug>` ``, `` `fix: <slug>` ``, `` `docs: <slug>` ``, `with a fixed subject and no body`, `` letters, digits, `.`, `_` and `-`, stop and ask me for one ``, `Commit a stage when the pipeline moves past it`, `leave that work uncommitted`, `never an empty one`, `` Never `git add -A`, `git add .` or `git commit -a` ``, `lists exactly the files the agent's report lists`, `HEAD is still the commit you made last`, `never rewrite or drop a commit you didn't make`, `` `git commit --fixup=<hash>` ``, `a spec update`, `A role's first change is always its stage commit`, `None or more than one: stop and show me`, `makes the later fold conflict`, `Commit it as one fixup only if I say so`, `` `--allow-mixed` ``, `~/.claude/bin/sdlc-tidy <slug> --show`, `` never use `--no-verify` ``, `the guard still denies it`; and the raw PIPELINE.md has exactly one `LOOKUP_RE` match whose command equals R14's text; the section comes before `### Feature pipeline`) | R9, R10, R11, R12, R13, R14, R15, R16, R17, R18, E1, E2, E4, E5, E6, E8, E10, E12, E18, E19, E22, E23 | unit | tests/test_commit_ownership.py |
| `Pipeline.test_feature_pipeline_commit_points` (the feature section contains `` commit `spec: <feature-slug>` `` after `GATE 2`; `` then commit `tests: <feature-slug>` `` after `fail for the right reason`; `` commit `feat: <feature-slug>` ``; `with no file in both`; `` `git status --porcelain --untracked-files=all` prints nothing `` before `- sdlc-reviewer:`; `` a fixup of `feat: <feature-slug>` ``; `` commit `docs: <feature-slug>` `` before `GATE 3`; `` `git log --oneline <base>..HEAD` `` after `GATE 3`; `outside the repository`; `each fixup folds into its own stage`) | R10, R11, R13, R19, R21, E3, E7, E9 | unit | tests/test_commit_ownership.py |
| `Pipeline.test_bug_pipeline_commit_points` (the bug section contains `siblings, hand-over`, `` `tests: <slug>` once step 4 is done ``, `` `fix: <slug>` once step 6 is done ``, `my go-ahead at a step gate`, `or from the step-8 hand-over`, `A file in both lists: stop and show me`, `on a clean tree as in feature step 5`, `` test files of `tests: <slug>` ``, `the tidy as in feature step 8`, and not `siblings, commit`) | R19, R20, E20, E21 | unit | tests/test_commit_ownership.py |
| `Pipeline.test_throughout_names_an_agent_commit` (the Throughout section contains `or an agent committed`) | R21, E6 | unit | tests/test_commit_ownership.py |
| `Readme.test_readme_describes_commit_ownership` (the "## Hooks and run log" section contains `every sdlc agent except sdlc-api-contract`, `git rebase` and `--show`; "## Design rules" contains `The agents never commit`, `` `feat: <slug>` ``, `` `fix: <slug>` `` and `` `git commit --fixup` ``, and `a commit by any agent other than the one-off setup agent`; "## The agents" contains `siblings, hand-over` and not `siblings, commit`; the README does not contain `until the agents stop committing`; "## What it does not do yet" contains `` `git --no-pager commit` `` and `` (`git commit-tree` is) ``) | R22 | unit | tests/test_commit_ownership.py |
| **A1 new:** `Readme.test_readme_says_agents_do_not_work_around_a_denial` (`section(README.md, "## What it does not do yet")` contains `README_A1`, and it comes after `stops if an agent committed anyway.`) | R26, E24 | unit | tests/test_commit_ownership.py |
| `Lookup.test_documented_lookup_finds_exactly_the_stage_commit` (a `TidyRepo` with `spec: x`, `tests: x`, and `feat: x-more` whose body is `tests: x`. The PIPELINE.md command for `tests: x` prints exactly the `tests: x` hash. After a `--fixup` of it, still only that hash. For `docs: x`, nothing. After a second commit with the subject `tests: x`, two hashes) | R14, E4 | integration | tests/test_commit_ownership.py |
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
command.

The test writer touches only tests/test_commit_ownership.py; the implementer touches only the nine agent files and
README.md. Both work from this spec alone and can run in parallel: the two R25 lines, their placement and README_A1 are
fixed above. The orchestrator commits the test writer's change as `fixup! tests: commit-ownership`, the implementer's as
`fixup! feat: commit-ownership`, and this amendment as `fixup! spec: commit-ownership`.

### Test-writer steps (A1)
TA1. tests/test_commit_ownership.py: add `GUARD_RULE`, `GUARD_RULE_READ`, `GUARD_RULE_LINES`, `GUARD_RULE_SECTION` and
     `README_A1` (Design, "tests/test_commit_ownership.py"). Add
     `AgentFiles.test_every_agent_is_told_not_to_work_around_the_guard` and
     `Readme.test_readme_says_agents_do_not_work_around_a_denial` (the two "A1 new" rows). Change no existing test.
     Verify: against b8f0269, in a git worktree outside the repository (removed afterwards), the two new tests fail
     because the lines are missing (not on a typo or an import error), and the other 113 tests pass.

### Implementer steps (A1)
IA1. Add the two R25 lines, in order and adjacent, to the nine agent files as the last two bullets of the section in
     the placement table (Design, "Guard work-around rule"). Each goes on one line. Verify, for each of the nine files:
     - `grep -c -x -F -- "- If the guard denies a command, do not rephrase, split or wrap it to get past the guard; stop and report the denial." <file>`
       prints `1`;
     - `grep -c -x -F -- "- Using the Read, Grep or Glob tool instead of a denied read-only command is not a work-around." <file>`
       prints `1`;
     - `grep -A1 -x -F -- "- If the guard denies a command, do not rephrase, split or wrap it to get past the guard; stop and report the denial." <file>`
       prints exactly the two lines, in that order.
     The CI frontmatter step still passes, because the frontmatter is unchanged.
IA2. README.md: append README_A1 to the rule-5 limits bullet (Design, "Guard work-around rule"). Verify:
     `python3 -m unittest tests.test_commit_ownership tests.test_tidy.Docs -v` passes once TA1 exists, and
     `python3 -m unittest discover -s tests -v` passes (115 tests).

## Acceptance criteria
- `python3 -m unittest discover -s tests -v` (Python 3.10, git 2.34.1 locally) → all tests pass, including
  tests/test_commit_ownership.py; no test needs network access. (A1) 115 tests after Amendment 1.
- The same command under Python 3.12 in CI (.github/workflows/test.yml, unchanged) → passes, and so does the
  agent-frontmatter step.
- `git diff main --stat` → only hooks/guard.py, (A1) the nine agent files, PIPELINE.md, README.md, tests/test_hooks.py,
  tests/test_commit_ownership.py and this spec.
- `git diff main -- bin/ install.sh .github/` → empty.
- (A1) `git diff main -- agents/sdlc-api-contract.md agents/sdlc-analyst.md agents/sdlc-spec-writer.md agents/sdlc-reviewer.md agents/sdlc-test-architect.md`
  → exactly two added lines per file (the two R25 lines) and no removed line.
- `grep -n "siblings, commit" README.md PIPELINE.md agents/sdlc-debugger.md` → nothing.

## Assumptions
- **The stage commit is found by an exact subject match (awk), not `git log --grep`.** The brief suggested `--grep`.
  But `--grep` matches any line of the message, so a body line can match (shown in a scratch repo). It is also a
  regex, so a `.` in the slug would need escaping. Comparing `%s` exactly needs no escaping, as long as the slug has
  no backslash or quote. The slug rule (letters, digits, `.`, `_`, `-`) guarantees that.
- **Rule 5 has rule 4's read-only exception** (`read_only_use`, reused unchanged). Without it, every governed agent
  running `grep -n "git commit" …` or `echo git commit` would be told it "may not commit", which is wrong and confusing.
  The reviewer and the doc writer read files that mention commits all the time. The exception opens no bypass: a
  segment that runs `git commit` is never read-only. The brief said "reuse the existing COMMIT regex", and it is
  reused; the exception is an addition for the person to confirm.
- **Check order: rule 2, then rule 5, then rule 4.** On main, the more specific "work happens on a feature branch"
  reason wins. On a feature branch, a commit message with trigger words gets the commit reason (what to do instead),
  not rule 4's.
- **`MAY_COMMIT` is an exact name**, so a future `sdlc-api-contract-v2` would be governed until it is added.
- **`git commit-tree` is denied** as a side effect of the regex. That is accepted: no stage agent needs it.
- **Stage commits wait until the pipeline moves past the stage; fixups are made right after each run.** This matches
  the person's answer for the bug pipeline (commit after the go-ahead). It keeps re-runs within a stage (for example,
  the spec revised before gate 2 approval) in the stage commit, and it leaves work uncommitted while the person
  decides.
- **In parallel steps 3 and 4, `tests:` is committed before `feat:`.** That matches the sequential order and the
  tidy's fold map.
- **Roles follow the agent in the feature pipeline and the file in the bug pipeline.** One debugger produces the test,
  the fix and possibly docs, so only the file can tell them apart. In the feature pipeline, README edits by the
  implementer belong to `feat:` and those by the doc writer to `docs:`, though sdlc-tidy puts both in code/docs.
- **Documentation files in the bug pipeline** use the doc writer's file set (agents/sdlc-doc-writer.md:29-30):
  `README*`, `CHANGELOG*`, `*.md`, files under `docs/` except `docs/specs/`.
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
- (A1) **Two bullets, not one.** Each sentence gets its own bullet line (117 and 95 characters), so neither has to wrap
  and the test can compare whole lines. One combined line would be 211 characters, far beyond the files' line width.
  A fixed position (the last two bullets, in order) gives the implementer no choice to make. The test checks the
  section, the order and that the lines are adjacent, not the position within the section.
- (A1) **The test pins the set of agent files** to the nine names. A tenth agent file fails the test until it is
  added to `GUARD_RULE_SECTION`, so a new agent cannot ship without the lines.
- (A1) **README_A1 says "where it is enabled".** The permission classifier is a Claude Code feature that depends on
  the session's permission mode, so the README does not promise it is always there. The HEAD check covers commits only.
  The README sentence names both, as the brief asked. It does not mention the Read/Grep/Glob line, which concerns
  only how agents read files, not a limit of the guard.
- (A1) **The README sentence goes into the rule-5 limits bullet**, the guard limit closest to the incident, not into
  the rule-4 bullet or the guard bullet. The rule itself covers every denial.
- (A1) **A README test row was added** besides the AgentFiles row, so R26 has a test, like every R.

## Open questions
None blocking.
1. Confirm the read-only exception for rule 5 (Assumptions). Without it, a governed agent's `grep "git commit" …` is
   denied with "may not commit".
2. Commit-message linters: commitlint's default types include `feat`, `fix`, `docs` and `test`, but not `tests` or
   `spec`. A repo that enforces them in a commit-msg hook will reject `tests:` and `spec:` commits (E12 stops the run).
   Keep the subjects as chosen, or use `test:` instead of `tests:`?
3. Rule 5 shares the raw-text limits of rules 1 and 2: `git --no-pager commit`, `git-commit` and aliases are not
   caught, and a mention of `git commit` outside a plain read-only command (for example in a heredoc written to a
   file) is denied. Should all three rules move to a word-based reading later, together with tidy-history's Q5?
4. (A1) Answered: the user chose to add the second line, GUARD_RULE_READ ("Using the Read, Grep or Glob tool instead
   of a denied read-only command is not a work-around."). R25 is now two lines (E25).

---
name: git-state
description: Show a visual overview of the current git repository - upstream, fork (origin) and local main side by side, every local branch with ahead/behind counts, uncommitted work, stashes, open PRs and a suggested next step. Use when the user asks where they are, what state the repo or a branch is in, why a push or PR failed, or before syncing or rebasing. Read-only.
argument-hint: "[fetch] [graph]"
---

# Git state

Run the bundled script from the repository the user is working in:

```
bash ~/.claude/skills/git-state/git-state.sh $ARGUMENTS
```

- `fetch`: refresh remote information first. This contacts the remotes and may trigger an SSH passphrase prompt.
- `graph`: add a commit graph of recent history, the last 10 commits by default. Add a number for more or fewer, e.g. `graph 30`.
- With no arguments it doesn't touch the network, except for the optional PR lookup through `gh`.
  The header says how old the remote information is. If it's more than a few hours old, suggest `/git-state fetch`.

Show the output **verbatim in a code block**. Then add at most two sentences: the single most
important thing in it (for example a ⚠ warning, or what the "Next" line means), in plain language.
Don't run other git commands and don't act on the suggested next step unless the user asks.

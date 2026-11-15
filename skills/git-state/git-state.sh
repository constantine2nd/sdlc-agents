#!/usr/bin/env bash
# git-state: read-only overview of a repository's state.
# Shows upstream / origin / local main side by side, each local branch with ahead/behind counts,
# uncommitted work, stashes, worktrees, open PRs and one suggested next step.
# Usage: git-state.sh [fetch] [graph]
#   fetch  update remote info first (git fetch --all --prune); otherwise nothing touches the network
#          except the optional PR lookup through gh
#   graph  append a commit graph of recent history across all branches
# Never changes the repository (apart from remote-tracking refs when "fetch" is given).

FETCH=0; GRAPH=0
for a in "$@"; do case "$a" in fetch) FETCH=1 ;; graph) GRAPH=1 ;; esac; done

git rev-parse --is-inside-work-tree >/dev/null 2>&1 || { echo "Not inside a git repository."; exit 0; }
TOP=$(git rev-parse --show-toplevel)
GITDIR=$(git rev-parse --git-dir)
COMMON=$(git rev-parse --git-common-dir)
REPO=$(basename "$TOP")

has_remote() { git remote get-url "$1" >/dev/null 2>&1; }
slug()       { git remote get-url "$1" 2>/dev/null | sed -E 's#\.git$##; s#.*[:/]([^/:]+/[^/]+)$#\1#'; }
ref_ok()     { git rev-parse -q --verify "$1^{commit}" >/dev/null 2>&1; }
short()      { git rev-parse --short "$1" 2>/dev/null || echo "-------"; }
count()      { git rev-list --count "$1" 2>/dev/null || echo 0; }   # e.g. count A..B
rel() {      # describe $1 relative to $2
  ref_ok "$1" && ref_ok "$2" || { echo "unknown (not fetched?)"; return; }
  read -r a b < <(git rev-list --left-right --count "$1...$2")
  if   [ "$a" = 0 ] && [ "$b" = 0 ]; then echo "in sync"
  elif [ "$b" = 0 ]; then echo "$a ahead"
  elif [ "$a" = 0 ]; then echo "$b behind"
  else echo "$a ahead, $b behind"; fi
}

if [ "$FETCH" = 1 ]; then
  git fetch --all --prune --quiet 2>&1 | sed 's/^/fetch: /'
fi

# ---- clone type and base -------------------------------------------------------------------
if [ "$(git config --get workflow.maintainer)" = "true" ]; then TYPE="maintainer clone"; BR=origin
elif has_remote upstream; then TYPE="contributor fork"; BR=upstream
elif has_remote origin;   then TYPE="plain repo";       BR=origin
else TYPE="local only (no remotes)"; BR=""; fi
OWNER=$(slug origin | cut -d/ -f1)

DEF=""
if [ -n "$BR" ]; then DEF=$(git symbolic-ref -q --short "refs/remotes/$BR/HEAD" 2>/dev/null | sed 's#^[^/]*/##'); fi
if [ -z "$DEF" ]; then
  for c in main master; do
    if ref_ok "refs/heads/$c" || { [ -n "$BR" ] && ref_ok "$BR/$c"; }; then DEF=$c; break; fi
  done
fi
DEF=${DEF:-main}
BASE=""; [ -n "$BR" ] && BASE="$BR/$DEF"

AGE="never fetched"
if [ -f "$COMMON/FETCH_HEAD" ]; then
  m=$(( ($(date +%s) - $(stat -c %Y "$COMMON/FETCH_HEAD" 2>/dev/null || stat -f %m "$COMMON/FETCH_HEAD")) / 60 ))
  if   [ $m -lt 60 ];   then AGE="${m}m ago"
  elif [ $m -lt 2880 ]; then AGE="$((m / 60))h ago"
  else AGE="$((m / 1440))d ago"; fi
fi

echo "$REPO · $TYPE · owner: ${OWNER:-n/a} · remote info from last fetch: $AGE"
echo

# ---- the three places ------------------------------------------------------------------------
row() { printf ' %-9s %-42s %s\n' "$1" "$2" "$3"; }
UP_SLUG=$(slug upstream); OR_SLUG=$(slug origin)
if has_remote upstream && [ "$UP_SLUG" != "$OR_SLUG" ]; then
  pu=$(git config --get remote.upstream.pushurl); [ "$pu" = "DISABLED" ] && pu="push: DISABLED" || pu="push: ENABLED"
  row upstream "$UP_SLUG" "$DEF $(short "upstream/$DEF")   $pu"
  echo "              │ origin/$DEF vs upstream/$DEF: $(rel "origin/$DEF" "upstream/$DEF")"
fi
if has_remote origin; then
  row origin "$OR_SLUG" "$DEF $(short "origin/$DEF")"
  echo "              │ local $DEF vs origin/$DEF: $(rel "refs/heads/$DEF" "origin/$DEF")"
fi
row local "$TOP" "$DEF $(short "refs/heads/$DEF")"
echo

# ---- local branches --------------------------------------------------------------------------
CUR=$(git branch --show-current)
echo " branches (compared with ${BASE:-nothing}):"
while read -r b; do
  mark=" "; [ "$b" = "$CUR" ] && mark="*"
  if [ "$b" = "$DEF" ]; then
    info="default branch"; [ -n "$BASE" ] && info="$info · vs $BASE: $(rel "refs/heads/$b" "$BASE")"
  else
    info=""
    if [ -n "$BASE" ] && ref_ok "$BASE"; then
      info="$(count "$BASE..refs/heads/$b") commits · $(count "refs/heads/$b..$BASE") behind $BASE"
    fi
    if ref_ok "origin/$b"; then info="$info · pushed ($(rel "refs/heads/$b" "origin/$b") vs origin)"
    else info="$info · not pushed"; fi
  fi
  up=$(git rev-parse --abbrev-ref "$b@{upstream}" 2>/dev/null)
  if [ -n "$up" ] && [ "$b" != "$DEF" ] && [ "$up" != "origin/$b" ]; then info="$info · ⚠ tracks $up"; fi
  printf '  %s %-34s %s  %s\n' "$mark" "$b" "$(short "refs/heads/$b")" "${info# · }"
done < <(git for-each-ref --format='%(refname:short)' refs/heads)
[ -z "$CUR" ] && echo "  * (detached HEAD at $(short HEAD))"
echo

# ---- working state ---------------------------------------------------------------------------
P=$(git status --porcelain 2>/dev/null)
staged=$(printf '%s\n' "$P" | grep -c '^[MADRC]')
unstaged=$(printf '%s\n' "$P" | grep -c '^.[MD]')
untracked=$(printf '%s\n' "$P" | grep -c '^??')
DIRTY=0; [ -n "$P" ] && DIRTY=1
ws="clean"; [ $DIRTY = 1 ] && ws="$staged staged, $unstaged modified, $untracked untracked"
stashes=$(git stash list 2>/dev/null | wc -l | tr -d ' ')
wts=$(( $(git worktree list 2>/dev/null | wc -l) - 1 ))
OP=""
[ -d "$GITDIR/rebase-merge" ] || [ -d "$GITDIR/rebase-apply" ] && OP="rebase"
[ -f "$GITDIR/MERGE_HEAD" ] && OP="merge"
[ -f "$GITDIR/CHERRY_PICK_HEAD" ] && OP="cherry-pick"
[ -f "$GITDIR/REVERT_HEAD" ] && OP="revert"
line=" working tree: $ws · stash: $stashes · extra worktrees: $wts"
[ -n "$OP" ] && line="$line · ⚠ $OP in progress"
echo "$line"

# ---- open PRs --------------------------------------------------------------------------------
PRS_SLUG=$(slug "${BR:-origin}")
if [ -n "$BR" ] && command -v gh >/dev/null 2>&1; then
  prs=$(timeout 10 gh pr list --repo "$PRS_SLUG" --state open --json number,title,headRefName,headRepositoryOwner \
        -q ".[] | select(.headRepositoryOwner.login==\"$OWNER\") | \"   #\\(.number) \\(.headRefName) — \\(.title)\"" 2>/dev/null)
  if [ $? -ne 0 ]; then echo " open PRs: unavailable (gh offline or not logged in)"
  elif [ -z "$prs" ]; then echo " open PRs from $OWNER on $PRS_SLUG: none"
  else echo " open PRs from $OWNER on $PRS_SLUG:"; echo "$prs"; fi
fi
echo

# ---- suggested next step ---------------------------------------------------------------------
SK=0; [ -d "$TOP/.claude/skills/project-sync" ] && SK=1
hint() { [ $SK = 1 ] && echo "  →  $1"; }
behind_base=0; ahead_base=0
if [ -n "$BASE" ] && ref_ok "$BASE" && [ -n "$CUR" ]; then
  behind_base=$(count "refs/heads/$CUR..$BASE"); ahead_base=$(count "$BASE..refs/heads/$CUR")
fi
def_behind=0; [ -n "$BASE" ] && ref_ok "$BASE" && ref_ok "refs/heads/$DEF" && def_behind=$(count "refs/heads/$DEF..$BASE")
fork_behind=0; [ "$TYPE" = "contributor fork" ] && ref_ok "origin/$DEF" && ref_ok "$BASE" && fork_behind=$(count "origin/$DEF..$BASE")

if   [ -n "$OP" ]; then next="a $OP is in progress: finish it (git $OP --continue) or cancel it (git $OP --abort)"
elif [ -z "$CUR" ]; then next="HEAD is detached: create a branch here (git switch -c <name>) or go back (git switch $DEF)"
elif [ "$CUR" = "$DEF" ] && [ $DIRTY = 1 ]; then next="uncommitted changes on $DEF: move them to a feature branch before committing$(hint /project-start-change)"
elif [ "$CUR" = "$DEF" ] && [ "$ahead_base" -gt 0 ]; then next="$DEF has $ahead_base commit(s) not in $BASE: move them to a feature branch; $DEF should only follow $BASE"
elif [ $DIRTY = 1 ]; then next="commit (or stash) your changes"
elif [ "$TYPE" = "contributor fork" ] && { [ "$fork_behind" -gt 0 ] || [ "$def_behind" -gt 0 ]; }; then
  next="sync $DEF with upstream$( [ "$CUR" != "$DEF" ] && [ "$behind_base" -gt 0 ] && echo ", then rebase $CUR")$(hint /project-sync)"
elif [ "$def_behind" -gt 0 ] && [ "$CUR" = "$DEF" ]; then next="update $DEF: git pull --ff-only$(hint /project-sync)"
elif [ "$CUR" != "$DEF" ] && [ "$behind_base" -gt 0 ]; then next="rebase $CUR onto $BASE$(hint /project-sync)"
elif [ "$CUR" != "$DEF" ] && [ "$ahead_base" -eq 0 ]; then next="$CUR has no commits yet: start working"
elif [ "$CUR" != "$DEF" ] && { ! ref_ok "origin/$CUR" || [ "$(count "origin/$CUR..refs/heads/$CUR")" -gt 0 ]; }; then
  next="push $CUR and open a PR$(hint /project-open-pr)"
elif [ "$CUR" != "$DEF" ]; then next="pushed, waiting for review; after the merge clean up$(hint /project-finish)"
else next="all in sync: start a change$(hint /project-start-change)"; fi
echo " Next: $next"

# ---- optional graph --------------------------------------------------------------------------
if [ "$GRAPH" = 1 ]; then
  echo; echo " recent history (all branches):"
  git log --graph --oneline --decorate --all --color=never -n 25 | sed 's/^/   /'
fi
exit 0

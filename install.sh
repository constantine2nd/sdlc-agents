#!/usr/bin/env bash
# Link the sdlc agents, skills, hooks and bin scripts into ~/.claude, so `git pull` in this repo updates them.
# An existing file or folder in the way is moved to ~/.claude/backups/sdlc-agents-<timestamp>/ first;
# nothing is deleted, and nothing is left where Claude Code would load it twice.
# Usage: ./install.sh [--dry-run]
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLAUDE_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
DRY=0; [ "${1:-}" = "--dry-run" ] && DRY=1
STAMP="$(date +%Y%m%d-%H%M%S)"
BACKUP="$CLAUDE_DIR/backups/sdlc-agents-$STAMP"

run() { if [ "$DRY" = 1 ]; then echo "  would: $*"; else "$@"; fi; }

link() {  # link <source in repo> <target in ~/.claude>
  local src="$1" dst="$2"
  if [ -L "$dst" ] && [ "$(readlink -f "$dst")" = "$(readlink -f "$src")" ]; then
    echo "  ok       ${dst#"$CLAUDE_DIR"/}"; return
  fi
  if [ -e "$dst" ] || [ -L "$dst" ]; then
    local rel="${dst#"$CLAUDE_DIR"/}"
    echo "  backup   $rel -> ${BACKUP#"$CLAUDE_DIR"/}/$rel"
    run mkdir -p "$(dirname "$BACKUP/$rel")"
    run mv "$dst" "$BACKUP/$rel"
  fi
  echo "  link     ${dst#"$CLAUDE_DIR"/}"
  run ln -s "$src" "$dst"
}

echo "Installing into $CLAUDE_DIR"
run mkdir -p "$CLAUDE_DIR/agents" "$CLAUDE_DIR/skills"
for f in "$REPO"/agents/*.md; do link "$f" "$CLAUDE_DIR/agents/$(basename "$f")"; done
for d in "$REPO"/skills/*/; do d="${d%/}"; link "$d" "$CLAUDE_DIR/skills/$(basename "$d")"; done
run mkdir -p "$CLAUDE_DIR/hooks"
link "$REPO/hooks" "$CLAUDE_DIR/hooks/sdlc-agents"
run mkdir -p "$CLAUDE_DIR/bin"
for f in "$REPO"/bin/*; do link "$f" "$CLAUDE_DIR/bin/$(basename "$f")"; done

IMPORT="@$REPO/PIPELINE.md"
if grep -qsF "$IMPORT" "$CLAUDE_DIR/CLAUDE.md"; then
  echo "Pipeline: already imported in CLAUDE.md"
else
  echo
  echo "Pipeline: add this line to $CLAUDE_DIR/CLAUDE.md to load the orchestration:"
  echo "  $IMPORT"
fi

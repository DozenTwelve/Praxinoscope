#!/usr/bin/env bash
# Install the praxinoscope skill for Claude Code (~/.claude/skills) and Codex and other agents (~/.agents/skills).
#   ./install/install.sh [--copy] [--uninstall]
# Default: a symlink to this checkout, so a git pull updates it; --copy copies instead.
# Adapted from EL4CTEO/blender-skills install/install.sh (MIT).
set -euo pipefail
SRC="$(cd "$(dirname "$0")/.." && pwd)/skill/praxinoscope"
MODE=link UNINSTALL=0
for a in "$@"; do
  case "$a" in
    --copy) MODE=copy ;;
    --uninstall) UNINSTALL=1 ;;
    -h|--help) sed -n '2,4p' "$0"; exit 0 ;;
    *) echo "unknown argument $a" >&2; exit 1 ;;
  esac
done
for dir in "$HOME/.claude/skills" "$HOME/.agents/skills"; do
  dst="$dir/praxinoscope"
  # a link is only a link; a real folder is removed only when it is this skill
  if [ -e "$dst" ] && [ ! -L "$dst" ] && ! grep -qx 'name: praxinoscope' "$dst/SKILL.md" 2>/dev/null; then
    echo "skipped $dst: it exists and is not a praxinoscope skill" >&2; continue
  fi
  rm -rf "$dst"
  if [ $UNINSTALL -eq 1 ]; then echo "removed $dst"; continue; fi
  mkdir -p "$dir"
  if [ $MODE = link ]; then ln -s "$SRC" "$dst"; else cp -R "$SRC" "$dst"; fi
  echo "installed $dst ($MODE)"
done

#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL_SRC="$SCRIPT_DIR/skills/exo-brain"
SKILL_NAME="exo-brain"
TARGET_BASE="${EXO_BRAIN_INSTALL_DIR:-$HOME/.agents/skills}"
TARGET_DIR="$TARGET_BASE/$SKILL_NAME"

if [[ ! -f "$SKILL_SRC/SKILL.md" ]]; then
  echo "Error: $SKILL_SRC/SKILL.md not found." >&2
  exit 1
fi

mkdir -p "$TARGET_BASE"
rm -rf "$TARGET_DIR"
cp -R "$SKILL_SRC" "$TARGET_DIR"
chmod +x "$TARGET_DIR/scripts/init_vault.py" "$TARGET_DIR/scripts/lint_vault.py"

echo "Installed $SKILL_NAME -> $TARGET_DIR"

# Link into ~/.claude/skills when using the default install location (disable via EXO_BRAIN_LINK_CLAUDE=0)
CLAUDE_SKILLS_DIR="$HOME/.claude/skills"
if [[ -z "${EXO_BRAIN_INSTALL_DIR:-}" && "${EXO_BRAIN_LINK_CLAUDE:-1}" == "1" && -d "$CLAUDE_SKILLS_DIR" && ! -e "$CLAUDE_SKILLS_DIR/$SKILL_NAME" ]]; then
  ln -s "$TARGET_DIR" "$CLAUDE_SKILLS_DIR/$SKILL_NAME"
  echo "Linked $SKILL_NAME -> $CLAUDE_SKILLS_DIR/$SKILL_NAME"
fi

if command -v python3 >/dev/null 2>&1; then
  PY_VER="$(python3 --version)"
  echo "Verified runtime: $PY_VER"
else
  echo "Warning: python3 not found in PATH. Helper scripts require Python 3.9+." >&2
fi

echo ""
echo "Next steps:"
echo "  1. Scaffold vaults: python3 \"$TARGET_DIR/scripts/init_vault.py\" --mode dual --work-dir ~/work-kb --personal-dir ~/personal-notes"
echo "  2. Audit a vault:   python3 \"$TARGET_DIR/scripts/lint_vault.py\" --vault ~/personal-notes"

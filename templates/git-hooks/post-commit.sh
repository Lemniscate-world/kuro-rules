#!/bin/sh
# Kuro post-commit — R131/R137: auto-sync README/docs after every commit.
# Source de verite: kuro-rules/templates/git-hooks/post-commit.sh — NE PAS EDITER
# (re-deploye par scripts/install_hooks.py --upgrade).
#
# Behavior: runs docs_autosync.py on the repository, stages only the managed
# docs files (README.md, docs/README.md, CHANGELOG.md), then amends the fresh
# commit so the documentation lands in the SAME commit. Never runs on merge
# commits, rebases, cherry-picks or already-pushed rewrite loops.
if [ "$KURO_DOCS_AMENDING" = "1" ]; then exit 0; fi

ROOT="$(git rev-parse --show-toplevel 2>/dev/null)" || exit 0
cd "$ROOT" || exit 0

# Skip merge commits and in-progress history operations.
if git rev-parse -q --verify HEAD^2 >/dev/null 2>&1; then exit 0; fi
GIT_DIR="$(git rev-parse --git-dir 2>/dev/null)"
for f in MERGE_HEAD REBASE_HEAD CHERRY_PICK_HEAD; do
  if [ -e "$GIT_DIR/$f" ]; then exit 0; fi
done
if [ -d "$GIT_DIR/rebase-merge" ] || [ -d "$GIT_DIR/rebase-apply" ]; then exit 0; fi

KURO_ROOT="${KURO_RULES_DIR:-$HOME/Documents/kuro-rules}"
SCRIPT="$KURO_ROOT/scripts/docs_autosync.py"
[ -f "$SCRIPT" ] || exit 0

PY=""
for c in python python3 py; do
  if command -v "$c" >/dev/null 2>&1; then PY="$c"; break; fi
done
[ -n "$PY" ] || exit 0

# Update managed docs blocks and stage only those files.
KURO_DOCS_AUTOSYNC=1 "$PY" "$SCRIPT" --repo "$ROOT" --apply --staged >/dev/null 2>&1 || exit 0

# Nothing staged -> docs already up to date; leave commit untouched.
if git diff --cached --quiet >/dev/null 2>&1; then exit 0; fi

# Amend the fresh commit with the synced docs (guard stops recursion).
KURO_DOCS_AMENDING=1 git commit --amend --no-edit --no-verify >/dev/null 2>&1 || true
exit 0

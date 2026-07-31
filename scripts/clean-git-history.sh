#!/usr/bin/env bash
# Strip blobs > 5 MB from git history while preserving current HEAD versions.
# Also prunes old LFS objects that are no longer referenced.
# Requires: uv tool install git-filter-repo, git-lfs
set -euo pipefail

THRESHOLD_MB="${1:-5}"
BACKUP_DIR=$(mktemp -d)

# Save remote URL before filter-repo removes it (its default behaviour)
REMOTE_URL=$(git remote get-url origin 2>/dev/null || true)

echo "Backing up current large files (> ${THRESHOLD_MB} MB)..."
LARGE_FILES=$(git ls-tree -r -l HEAD \
  | awk -v mb="$THRESHOLD_MB" '$4 > mb*1024*1024 {print $NF}')
echo "$LARGE_FILES" | while read -r f; do
      mkdir -p "$BACKUP_DIR/$(dirname "$f")"
      cp "$f" "$BACKUP_DIR/$f"
    done

echo "Rewriting history — stripping blobs > ${THRESHOLD_MB} MB..."
git filter-repo --strip-blobs-bigger-than "${THRESHOLD_MB}M" --force

echo "Restoring current versions..."
echo "$LARGE_FILES" | while read -r f; do
      cp "$BACKUP_DIR/$f" "$f"
      git add "$f"
    done
git commit -m "Restore current large files after history cleanup"
rm -rf "$BACKUP_DIR"

# Restore remote origin
if [ -n "$REMOTE_URL" ]; then
  git remote add origin "$REMOTE_URL"
  echo "Remote origin restored: $REMOTE_URL"
  # Restore branch tracking
  git branch --set-upstream-to=origin/main main 2>/dev/null || true
fi

# Prune old LFS objects no longer referenced by HEAD
if command -v git-lfs &>/dev/null; then
  echo "Pruning old LFS objects..."
  git lfs prune
fi

echo "Done."

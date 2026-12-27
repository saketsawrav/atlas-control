#!/usr/bin/env bash
# Merges a release of the original plugin into this fork: tools/follow-upstream.sh v0.43.0
# Makes a commit and prints the fork's new version. Stops without a commit if something needs a person.
set -euo pipefail
cd "$(dirname "$0")/.."
tag="$1"
[[ "$tag" =~ ^v([0-9]{1,4})\.([0-9]{1,4})\.([0-9]{1,2})$ ]] || { echo "unexpected tag: $tag" >&2; exit 1; }
# Ours is higher than theirs, and lower than their next one: v0.43.0 -> 0.43.100, v0.43.1 -> 0.43.200
version="${BASH_REMATCH[1]}.${BASH_REMATCH[2]}.$(( (10#${BASH_REMATCH[3]} + 1) * 100 ))"

git merge --no-commit --no-ff "$tag" >&2 || true
[[ -f "$(git rev-parse --git-path MERGE_HEAD)" ]] || { echo "nothing was merged" >&2; exit 1; }
# Both sides change these every time. Theirs is right, and our part is written again.
git checkout "$tag" -- package.json package-lock.json CHANGELOG.md
# GitHub does not let a workflow change workflows
git checkout HEAD -- .github/workflows
conflicts=$(git diff --name-only --diff-filter=U)
if [[ -n "$conflicts" ]]; then
  echo "These files were changed here and in $tag:" >&2
  echo "$conflicts" >&2
  git merge --abort
  exit 1
fi
python3 tools/fork_version.py "${tag#v}" "$version"
git add -A -- package.json package-lock.json CHANGELOG.md
git commit -q -m "chore: merge upstream $tag"
echo "$version"

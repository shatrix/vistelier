#!/bin/sh
# Refresh the bundled artcraft skill from a local copy of the artcraft kit.
#   sh scripts/sync-artcraft.sh KIT_DIR
# Replaces skills/artcraft/ with KIT_DIR/skills/artcraft/ (links resolved, no caches) and
# rewrites vendor/artcraft.json with the kit's git tag (or short commit) and full commit.
# Nothing is written inside KIT_DIR.
set -eu

ROOT=$(cd "$(dirname "$0")/.." && pwd)
die() { echo "error: $1" >&2; exit 1; }

[ $# -eq 1 ] || { echo "error: usage: sh scripts/sync-artcraft.sh KIT_DIR" >&2; exit 2; }
kit=$1
[ -f "$kit/skills/artcraft/SKILL.md" ] || die "$kit/skills/artcraft/SKILL.md not found"
command -v git >/dev/null 2>&1 || die "git is needed to read the kit's version"
ref=$(git -C "$kit" describe --tags --always) || die "$kit is not a git checkout"
commit=$(git -C "$kit" rev-parse HEAD) || die "$kit is not a git checkout"
dirty=$(git -C "$kit" status --porcelain -- skills/artcraft) || die "$kit is not a git checkout"
[ -z "$dirty" ] || die "$kit/skills/artcraft has uncommitted changes, so the recorded commit would not match; commit or stash them first"

dest="$ROOT/skills/artcraft"
src_real=$(cd "$kit/skills/artcraft" && pwd -P)
if [ -d "$dest" ]; then
  dest_real=$(cd "$dest" && pwd -P)
  [ "$src_real" != "$dest_real" ] || die "KIT_DIR is this repo's own bundled copy; give the path of the artcraft kit"
fi

# copy first into a staging folder, swap in only when the copy worked
mkdir -p "$ROOT/skills" "$ROOT/vendor"
stage=$(mktemp -d "$ROOT/skills/.sync.XXXXXX") || exit 1
trap 'rm -rf "$stage"' EXIT
trap 'exit 1' INT TERM
cp -RL "$kit/skills/artcraft" "$stage/artcraft"
find "$stage/artcraft" -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true
rm -rf "$dest"
mv "$stage/artcraft" "$dest"

printf '{\n  "commit": "%s",\n  "licence": "Apache-2.0",\n  "ref": "%s",\n  "source": "https://github.com/shatrix/artcraft-agent-kit"\n}\n' \
  "$commit" "$ref" > "$ROOT/vendor/artcraft.json"
echo "bundled skills/artcraft from $kit ($ref, $commit)"

#!/bin/sh
# Run every Vistelier check, in order, and stop at the first failure.
#   sh scripts/check.sh      (works from any directory)
set -eu

ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"

step() { printf '\n== %s\n' "$1"; }
fail() { echo "FAIL: $1" >&2; exit 1; }

step "1/6 unit tests"
python3 -m unittest discover -s tests -t .

step "2/6 shell syntax (install.sh, scripts/*.sh)"
for f in install.sh scripts/*.sh; do sh -n "$f"; done

step "3/6 compile every skill .py"
find skills -name '*.py' -type f | sort | while IFS= read -r f; do
  python3 -m py_compile "$f"
done
# py_compile leaves caches behind; remove them so the skill folder stays free of build files.
find skills -name '__pycache__' -type d -prune -exec rm -rf {} +

step "4/6 no symlinks under skills/"
links=$(find skills -type l)
[ -z "$links" ] || { printf '%s\n' "$links"; fail "symlinks found under skills/"; }

step "5/6 no forbidden words under skills/vistelier/ (the bundled artcraft copy is verbatim)"
hits=$(grep -rniE 'figma|text-to-image|image generation' skills/vistelier/ | grep -vF 'not Figma' || true)
[ -z "$hits" ] || { printf '%s\n' "$hits"; fail "forbidden words found under skills/"; }

step "6/6 bundled artcraft skill present"
[ -f skills/artcraft/SKILL.md ] || fail "skills/artcraft/SKILL.md is missing"
[ -f vendor/artcraft.json ] || fail "vendor/artcraft.json is missing"

printf '\nAll checks passed.\n'

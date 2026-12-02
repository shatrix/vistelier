#!/bin/sh
# Check which ArtCraft CLIs are installed (with versions) and which optional QA helpers exist.
# Usage: sh check-env.sh [--quiet]     exit 0 when all nineteen CLIs are present, 1 otherwise.
set -u
QUIET=${1:-}
APPS="anicraft cadcraft craft-anything deckcraft designcraft effectcraft figcraft filmcraft gridcraft
lightcraft mailcraft materialcraft pdfcraft photocraft solidcraft soundcraft texturecraft vectorcraft wordcraft"

missing=0
found=0
[ "$QUIET" = "--quiet" ] || printf '%-20s %s\n' "CLI" "version"
for app in $APPS; do
  cli="$app-cli"
  if command -v "$cli" >/dev/null 2>&1; then
    # GridCraft prints its version with `version`, the others with --version
    v=$("$cli" --version 2>/dev/null | head -n 1)
    [ -n "$v" ] || v=$("$cli" version 2>/dev/null | head -n 1)
    found=$((found + 1))
    [ "$QUIET" = "--quiet" ] || printf '%-20s %s\n' "$cli" "${v:-installed (version unknown)}"
  else
    missing=$((missing + 1))
    printf '%-20s %s\n' "$cli" "MISSING"
  fi
done

if [ "$QUIET" != "--quiet" ]; then
  echo
  echo "Optional helpers (QA and glue only):"
  for h in python3 magick ffmpeg ffprobe fc-list; do
    if command -v "$h" >/dev/null 2>&1; then printf '  %-10s yes\n' "$h"; else printf '  %-10s no\n' "$h"; fi
  done
  if command -v python3 >/dev/null 2>&1; then
    for m in PIL numpy; do
      # run from / so a PIL.py or numpy.py in the current folder is never imported (and run);
      # not -I, which would also hide packages installed with pip --user
      if (cd / && python3 -c "import $m") >/dev/null 2>&1; then printf '  %-10s yes\n' "py:$m"; else printf '  %-10s no\n' "py:$m"; fi
    done
  fi
  if command -v nvidia-smi >/dev/null 2>&1 || [ -e /dev/dri/renderD128 ]; then
    echo "  GPU device: yes"
  else
    echo "  GPU device: none found (use CPU paths, e.g. texturecraft-cli render --cpu)"
  fi
  echo
fi

echo "ArtCraft CLIs: $found installed, $missing missing."
if [ "$missing" -gt 0 ]; then
  dir=$(dirname "$0")
  echo "Install or update them with: sh $dir/install.sh   (Ubuntu/Debian, uses sudo; ask the user first)"
  exit 1
fi
exit 0

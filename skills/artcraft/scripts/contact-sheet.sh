#!/bin/sh
# Join images into one review sheet (QA only). Needs ImageMagick (`magick`).
# Usage: sh contact-sheet.sh OUT.png [--cols N] [--width PX] IMG...
#   --cols N    images per row (default 4)
#   --width PX  scale every image to this width first (default 480)
set -u
[ $# -ge 2 ] || { echo "usage: sh contact-sheet.sh OUT.png [--cols N] [--width PX] IMG..." >&2; exit 2; }
command -v magick >/dev/null 2>&1 || { echo "ImageMagick (magick) is not installed" >&2; exit 1; }
out=$1; shift
cols=4; width=480
while [ $# -gt 0 ]; do
  case "$1" in
    --cols) cols=$2; shift 2 ;;
    --width) width=$2; shift 2 ;;
    *) break ;;
  esac
done
[ $# -ge 1 ] || { echo "no images given" >&2; exit 2; }
tmp=$(mktemp -d)
i=0; row=0; rows=""
set -- "$@"
while [ $# -gt 0 ]; do
  files=""
  c=0
  while [ $# -gt 0 ] && [ $c -lt "$cols" ]; do
    magick "$1" -resize "${width}x" -bordercolor '#888888' -border 3 "$tmp/i$i.png"
    files="$files $tmp/i$i.png"
    i=$((i + 1)); c=$((c + 1)); shift
  done
  # shellcheck disable=SC2086
  magick $files -background '#888888' -gravity north +append "$tmp/r$row.png"
  rows="$rows $tmp/r$row.png"
  row=$((row + 1))
done
# shellcheck disable=SC2086
magick $rows -background '#888888' -gravity west -append "$out"
rm -rf "$tmp"
echo "wrote $out ($i images, $row rows)"

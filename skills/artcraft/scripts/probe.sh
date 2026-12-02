#!/bin/sh
# Show what the installed version of one ArtCraft CLI offers: version, help, and its command list
# (optionally filtered), plus `describe` for one exact command where the CLI has it.
#
# Usage: sh probe.sh APP [FILTER]          e.g.  sh probe.sh designcraft paragraph
#        sh probe.sh APP --describe ID      e.g.  sh probe.sh deckcraft --describe insert.textBox
# APP is the app name with or without "-cli" (designcraft or designcraft-cli).
set -u
[ $# -ge 1 ] || { echo "usage: sh probe.sh APP [FILTER | --describe ID]" >&2; exit 2; }
app=${1%-cli}
cli="$app-cli"
command -v "$cli" >/dev/null 2>&1 || { echo "$cli is not installed (see check-env.sh)" >&2; exit 1; }

if [ "${2:-}" = "--describe" ]; then
  [ $# -ge 3 ] || { echo "usage: sh probe.sh APP --describe ID" >&2; exit 2; }
  "$cli" describe "$3" 2>/dev/null && exit 0
  # no describe subcommand: show the command's line(s) from the full list
  "$cli" commands 2>/dev/null | grep -F -- "$3"
  exit 0
fi

filter=${2:-}
echo "== $("$cli" --version 2>/dev/null | head -n 1)"
if [ -z "$filter" ]; then
  echo "== $cli --help"
  "$cli" --help 2>&1 | head -n 120
fi
echo "== $cli commands${filter:+ (filter: $filter)}"
tmp=$(mktemp)
# write to a file first: some CLIs panic when a pipe closes early
case "$app" in
  craft-anything) "$cli" commands --format text >"$tmp" 2>/dev/null || "$cli" commands >"$tmp" 2>/dev/null ;;
  pdfcraft) "$cli" tools >"$tmp" 2>/dev/null ;;
  *) "$cli" commands >"$tmp" 2>/dev/null ;;
esac
if [ -n "$filter" ] && head -c 1 "$tmp" | grep -q '[[{]' && command -v python3 >/dev/null 2>&1; then
  # a JSON command list: print each matching entry with its parameters
  python3 -I - "$tmp" "$filter" <<'PY'   # -I: never import modules from the current folder
import json, sys
data = json.load(open(sys.argv[1]))
items = data if isinstance(data, list) else data.get("commands") or data.get("tools") or []
f = sys.argv[2].lower()
for x in items:
    if not isinstance(x, dict):
        continue
    key = x.get("id") or x.get("name") or x.get("command") or x.get("tool") or ""
    if f in str(key).lower() or f in str(x.get("label", "")).lower():
        params = x.get("params") or x.get("input_schema") or x.get("inputSchema") or x.get("parameters") or ""
        print(f"{key} | {x.get('label') or x.get('summary') or x.get('title') or x.get('description', '')[:160]}")
        if params:
            print("    " + (params if isinstance(params, str) else json.dumps(params))[:600])
PY
elif [ -n "$filter" ]; then
  grep -i -- "$filter" "$tmp" | head -n 200
else
  n=$(wc -l <"$tmp")
  head -n 80 "$tmp"
  [ "$n" -gt 80 ] && echo "… ($n lines in all; pass a FILTER to search them)"
fi
rm -f "$tmp"

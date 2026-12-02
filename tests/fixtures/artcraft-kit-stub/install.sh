#!/bin/sh
# Test stub for the artcraft kit installer: records its arguments, one per line.
set -eu
target=""
for a in "$@"; do
  case "$a" in --also) skip=1; continue ;; esac
  if [ "${skip:-0}" = 1 ]; then skip=0; continue; fi
  case "$a" in --global) target=$HOME ;; -*) ;; *) [ -n "$target" ] || target=$a ;; esac
done
mkdir -p "$target"
: > "$target/.artcraft-stub-ran"
for a in "$@"; do printf '%s\n' "$a" >> "$target/.artcraft-stub-ran"; done

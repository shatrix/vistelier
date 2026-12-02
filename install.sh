#!/bin/sh
# Install the Vistelier skill into a project or your user account, or remove it again.
#
#   sh install.sh PROJECT_DIR [--no-claude] [--also FILE]... [--artcraft-kit DIR] [--no-artcraft]
#       copies skills/vistelier to PROJECT_DIR/.agents/skills/vistelier and, unless --no-claude,
#       to PROJECT_DIR/.claude/skills/vistelier; adds a marked block to PROJECT_DIR/AGENTS.md
#       (created if missing), to CLAUDE.md if it exists, and to each --also FILE (path inside
#       the project). Then makes sure the artcraft skill is installed too.
#   sh install.sh --global [--no-claude] [--artcraft-kit DIR] [--no-artcraft]
#       copies the skill to ~/.agents/skills/vistelier (and ~/.claude/skills/vistelier).
#   sh install.sh --uninstall PROJECT_DIR [--also FILE]...
#       removes the Vistelier copies and blocks, and the bundled artcraft copies when they are
#       unchanged (a differing copy is kept); brand/ and vistelier/ are never touched.
#
# artcraft: the skill is bundled in skills/artcraft and copied the same way (nothing is
# downloaded). An existing copy that differs from the bundled one is kept. --no-artcraft skips
# it; --artcraft-kit DIR runs DIR/install.sh instead, with the same target and flags (use it
# for a newer local kit). Uninstall removes the artcraft copies only when they match the bundle.
# Running again updates the copies and blocks in place (nothing is duplicated).
# A block with a start marker but no end marker is never touched: the installer stops and names
# the file. A file that lacks a final newline gains exactly one after install and uninstall.
set -eu

KIT=$(cd "$(dirname "$0")" && pwd)
SKILL="$KIT/skills/vistelier"
SNIPPET="$KIT/templates/project-snippet.md"
START="<!-- vistelier-kit:start"
END="<!-- vistelier-kit:end -->"
ARTCRAFT="$KIT/skills/artcraft"

help_text() { awk 'NR == 1 { next } /^#/ { sub(/^# ?/, ""); print; next } { exit }' "$0"; }
usage() { help_text >&2; exit 2; }
die() { echo "error: $1" >&2; exit 1; }

[ -f "$SKILL/SKILL.md" ] || die "$SKILL/SKILL.md not found"
[ -f "$SNIPPET" ] || die "$SNIPPET not found"

mode=project; gflag=no; uflag=no; target=""; claude=yes; also=""; akit=""; artcraft=yes
while [ $# -gt 0 ]; do
  case "$1" in
    --global) mode=global; gflag=yes; shift ;;
    --uninstall) mode=uninstall; uflag=yes; shift ;;
    --no-claude) claude=no; shift ;;
    --no-artcraft) artcraft=no; shift ;;
    --artcraft-kit) [ $# -ge 2 ] || usage; akit=$2; shift 2 ;;
    --also) [ $# -ge 2 ] || usage; also="$also
$2"; shift 2 ;;
    -h|--help) help_text; exit 0 ;;
    -*) echo "unknown option: $1" >&2; usage ;;
    *) [ -z "$target" ] || usage; target=$1; shift ;;
  esac
done

if [ "$gflag" = yes ] && [ "$uflag" = yes ]; then echo "error: --global and --uninstall cannot be combined" >&2; usage; fi
if [ "$gflag" = yes ] && [ -n "$target" ]; then echo "error: --global takes no PROJECT_DIR" >&2; usage; fi
if [ "$uflag" = yes ] && [ -z "$target" ]; then echo "error: --uninstall needs a PROJECT_DIR" >&2; usage; fi
if [ "$uflag" = no ] && [ "$artcraft" = yes ] && [ -z "$akit" ] && [ ! -f "$ARTCRAFT/SKILL.md" ]; then
  die "$ARTCRAFT/SKILL.md not found; restore it with scripts/sync-artcraft.sh, or use --artcraft-kit DIR or --no-artcraft"
fi

copy_skill() {   # copy_skill DEST [SRC]: a clean, real copy (links resolved, no caches)
  dest=$1
  src=${2:-$SKILL}
  rm -rf "$dest"
  mkdir -p "$(dirname "$dest")"
  cp -RL "$src" "$dest"
  find "$dest" -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true
  chmod +x "$dest"/scripts/*.sh 2>/dev/null || true
  echo "  skill  -> $dest"
}

same_as_bundle() { # same_as_bundle DIR: DIR matches the bundle (build caches never count)
  [ -d "$1" ] && [ -f "$ARTCRAFT/SKILL.md" ] || return 1
  find "$1" -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true
  diff -r "$ARTCRAFT" "$1" >/dev/null 2>&1
}

copy_artcraft() { # copy_artcraft DEST: the bundled artcraft skill, unless a different copy is there
  if { [ -e "$1" ] || [ -L "$1" ]; } && ! same_as_bundle "$1"; then
    echo "  artcraft: kept $1 (it differs from the bundled copy)"
    return 0
  fi
  copy_skill "$1" "$ARTCRAFT"
}

check_blocks() { # check_blocks FILES...: stop when a start marker has no end marker after it
  for cb_file in "$@"; do
    [ -f "$cb_file" ] || continue
    awk -v s="$START" -v e="$END" '
      index($0, s) == 1 { if (open) bad = 1; open = 1; next }
      index($0, e) == 1 { open = 0; next }
      END { exit (open || bad) ? 1 : 0 }
    ' "$cb_file" || die "$cb_file has a Vistelier block start marker without its end marker; fix it by hand (nothing was changed)"
  done
}

check_all_blocks() { # check_all_blocks PROJECT: every file this run could rewrite
  cab_list="$1/AGENTS.md
$1/CLAUDE.md"
  while IFS= read -r f; do if [ -n "$f" ]; then cab_list="$cab_list
$1/$f"; fi; done <<EOF_ALSO
$also
EOF_ALSO
  while IFS= read -r f; do check_blocks "$f"; done <<EOF_LIST
$cab_list
EOF_LIST
}

strip_block() {  # strip_block FILE: remove the block and the blank line the install added before it
  sb_file=$1
  [ -f "$sb_file" ] || return 0
  grep -q "^$START" "$sb_file" || return 0
  sb_tmp=$(mktemp "$sb_file.XXXXXX") || exit 1
  awk -v s="$START" -v e="$END" '
    index($0, s) == 1 { skip = 1; held = 0; next }
    skip && index($0, e) == 1 { skip = 0; next }
    skip { next }
    { if (held) print ""; held = 0; if ($0 == "") held = 1; else print }
    END { if (held) print "" }
  ' "$sb_file" > "$sb_tmp" && cat "$sb_tmp" > "$sb_file" || { rm -f "$sb_tmp"; exit 1; }
  rm -f "$sb_tmp"
  # a file that held nothing but the block is removed again
  if ! grep -q '[^[:space:]]' "$sb_file"; then rm -f "$sb_file"; fi
  return 0
}

add_block() {    # add_block FILE: replace the block in place, or append it (creating the file)
  ab_file=$1
  mkdir -p "$(dirname "$ab_file")"
  ab_snip=$(sed "s#{{SKILL_DIR}}#.agents/skills/vistelier#g" "$SNIPPET")
  if [ -f "$ab_file" ] && grep -q "^$START" "$ab_file"; then
    ab_tmp=$(mktemp "$ab_file.XXXXXX") || exit 1
    VST_SNIP="$ab_snip" awk -v s="$START" -v e="$END" '
      index($0, s) == 1 && !done { print ENVIRON["VST_SNIP"]; skip = 1; done = 1; next }
      skip && index($0, e) == 1 { skip = 0; next }
      skip { next }
      { print }
    ' "$ab_file" > "$ab_tmp" && cat "$ab_tmp" > "$ab_file" || { rm -f "$ab_tmp"; exit 1; }
    rm -f "$ab_tmp"
  else
    [ -f "$ab_file" ] || : > "$ab_file"
    if [ -s "$ab_file" ] && [ -n "$(tail -c 1 "$ab_file")" ]; then echo >> "$ab_file"; fi
    if [ -s "$ab_file" ]; then echo >> "$ab_file"; fi
    printf '%s\n' "$ab_snip" >> "$ab_file"
  fi
  echo "  block  -> $ab_file"
}

check_also() {   # every --also path stays inside the project
  while IFS= read -r f; do
    [ -n "$f" ] || continue
    case "/$f/" in
      //*|*/../*) die "--also $f must be a path inside the project, without .." ;;
    esac
  done <<EOF_ALSO
$also
EOF_ALSO
}

run_artcraft() { # run_artcraft [ARGS...]: the artcraft installer, with the same mode and flags
  if [ "$artcraft" = no ]; then echo "artcraft: skipped (--no-artcraft)"; return 0; fi
  if [ -n "$akit" ]; then
    [ -f "$akit/install.sh" ] || die "$akit/install.sh not found"
    echo "artcraft: running $akit/install.sh"
    sh "$akit/install.sh" "$@"
    return 0
  fi
  echo "artcraft: installing the bundled skill"
  if [ "$mode" = global ]; then base=$HOME; else base=$proj; fi
  copy_artcraft "$base/.agents/skills/artcraft"
  if [ "$claude" = yes ]; then copy_artcraft "$base/.claude/skills/artcraft"; fi
}

case "$mode" in
  global)
    echo "Installing the vistelier skill for your user account:"
    copy_skill "$HOME/.agents/skills/vistelier"
    if [ "$claude" = yes ]; then copy_skill "$HOME/.claude/skills/vistelier"; fi
    echo "Agents that don't load user-level skills still need a pointer in the project's instructions:"
    echo "  sh $0 PROJECT_DIR"
    set -- --global
    if [ "$claude" = no ]; then set -- "$@" --no-claude; fi
    run_artcraft "$@"
    ;;
  project)
    [ -n "$target" ] || usage
    [ -d "$target" ] || die "$target is not a folder"
    proj=$(cd "$target" && pwd)
    check_also
    check_all_blocks "$proj"
    echo "Installing the vistelier skill into $proj:"
    copy_skill "$proj/.agents/skills/vistelier"
    if [ "$claude" = yes ]; then copy_skill "$proj/.claude/skills/vistelier"; fi
    add_block "$proj/AGENTS.md"
    # CLAUDE.md: only when it exists and doesn't already import AGENTS.md (that would show the block twice)
    if [ -f "$proj/CLAUDE.md" ] && ! grep -q '^@AGENTS\.md[[:space:]]*$' "$proj/CLAUDE.md"; then add_block "$proj/CLAUDE.md"
    elif [ -f "$proj/CLAUDE.md" ]; then strip_block "$proj/CLAUDE.md"; echo "  CLAUDE.md imports AGENTS.md: no separate block needed"; fi
    while IFS= read -r f; do if [ -n "$f" ]; then add_block "$proj/$f"; fi; done <<EOF_ALSO
$also
EOF_ALSO
    set -- "$proj"
    if [ "$claude" = no ]; then set -- "$@" --no-claude; fi
    while IFS= read -r f; do if [ -n "$f" ]; then set -- "$@" --also "$f"; fi; done <<EOF_ALSO
$also
EOF_ALSO
    run_artcraft "$@"
    echo "Done. Agents now read .agents/skills/vistelier/SKILL.md for brand, design and media tasks."
    ;;
  uninstall)
    [ -n "$target" ] || usage
    [ -d "$target" ] || die "$target is not a folder"
    proj=$(cd "$target" && pwd)
    check_also
    check_all_blocks "$proj"
    echo "Removing the vistelier skill from $proj:"
    for d in "$proj/.agents/skills/vistelier" "$proj/.claude/skills/vistelier"; do
      if [ -d "$d" ]; then rm -rf "$d"; echo "  removed $d"; fi
    done
    for f in "$proj/AGENTS.md" "$proj/CLAUDE.md"; do
      if [ -f "$f" ] && grep -q "^$START" "$f"; then strip_block "$f"; echo "  block removed from $f"; fi
    done
    while IFS= read -r f; do
      if [ -n "$f" ] && [ -f "$proj/$f" ] && grep -q "^$START" "$proj/$f"; then
        strip_block "$proj/$f"; echo "  block removed from $proj/$f"
      fi
    done <<EOF_ALSO
$also
EOF_ALSO
    for d in "$proj/.agents/skills/artcraft" "$proj/.claude/skills/artcraft"; do
      [ -e "$d" ] || [ -L "$d" ] || continue
      if same_as_bundle "$d"; then rm -rf "$d"; echo "  removed $d"
      else echo "  kept $d (it differs from the bundled artcraft skill); remove it by hand: rm -rf '$d'"; fi
    done
    echo "brand/ and vistelier/ were left untouched."
    ;;
esac

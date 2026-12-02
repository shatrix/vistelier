#!/bin/sh
# Install or update every ArtCraft app from its latest GitHub release, from the terminal.
# No GUI or launcher needed: it downloads each app's .deb from its GitHub
# repository, checks the asset's SHA-256 digest from the releases API, then
# installs everything with one apt command (asks for the sudo password once).
# Apps that are not installed yet are installed too; existing ones are upgraded.
# An app that is already at the latest version is left alone: no download.
# One app failing does not stop the others; the failures are listed at the end.
# Downloads go to a private folder, ${XDG_CACHE_HOME:-~/.cache}/artcraft-updates (mode 700):
# never a shared /tmp path, because the files there are installed with sudo.
# Every checksum is verified again right before apt runs.
#
# Needs curl, python3, sha256sum and sudo, all standard on Ubuntu.
#
# Usage: sh install.sh [--check] [--force]
#   --check   report installed vs latest and what would change; download nothing
#   --force   reinstall apps that are already at the latest version
# Set GITHUB_TOKEN to raise the GitHub API rate limit (60/hour anonymous, 5000/hour
# with a token) and to avoid the HTTP 403 the anonymous limit returns.
set -u

DL=${XDG_CACHE_HOME:-$HOME/.cache}/artcraft-updates

# One app per line: Debian package | GitHub repository | CLI program.
# Most apps live under storytold; MailCraft and SolidCraft are community apps.
APPS='anicraft|storytold/anicraft|anicraft-cli
cadcraft|storytold/cadcraft|cadcraft-cli
craft-anything|storytold/craft-anything|craft-anything-cli
deckcraft|storytold/deckcraft|deckcraft-cli
designcraft|storytold/designcraft|designcraft-cli
effectcraft|storytold/effectcraft|effectcraft-cli
figcraft|storytold/figcraft|figcraft-cli
filmcraft|storytold/filmcraft|filmcraft-cli
gridcraft|storytold/gridcraft|gridcraft-cli
lightcraft|storytold/lightcraft|lightcraft-cli
mailcraft|UCS-Care-Group/mailcraft|mailcraft-cli
materialcraft|storytold/materialcraft|materialcraft-cli
pdfcraft|storytold/pdfcraft|pdfcraft-cli
photocraft|storytold/photocraft|photocraft-cli
solidcraft|tangency-labs/solidcraft|solidcraft-cli
soundcraft|storytold/soundcraft|soundcraft-cli
texturecraft|storytold/texturecraft|texturecraft-cli
vectorcraft|storytold/vectorcraft|vectorcraft-cli
wordcraft|storytold/wordcraft|wordcraft-cli'

usage() {
    cat <<'USAGE'
Usage: sh install.sh [--check] [--force]

  --check    compare installed versions with the latest releases and report;
             downloads and installs nothing
  --force    download and reinstall apps that are already up to date

Environment:
  GITHUB_TOKEN   GitHub token, to raise the API rate limit (recommended)
USAGE
}

CHECK=0
FORCE=0
while [ $# -gt 0 ]; do
    case $1 in
        --check) CHECK=1 ;;
        --force) FORCE=1 ;;
        -h|--help) usage; exit 0 ;;
        *)
            printf 'Unknown option: %s\n\n' "$1" >&2
            usage >&2
            exit 2
            ;;
    esac
    shift
done

# Match the release's .deb architecture to this machine.
DEB_ARCH=x86_64
if command -v dpkg >/dev/null 2>&1; then
    case "$(dpkg --print-architecture)" in
        amd64) DEB_ARCH=x86_64 ;;
        arm64) DEB_ARCH=aarch64 ;;
        *)
            echo "Unsupported Debian architecture: $(dpkg --print-architecture)" >&2
            exit 1
            ;;
    esac
fi

# 0.2.1-1 and v0.2.1 are the same version to us: drop the tag's v and the
# Debian revision after the last hyphen.
norm() {
    printf '%s' "$1" | sed 's/^[vV]//; s/-[^-]*$//'
}

# The releases API answers 403 when the anonymous rate limit is used up.
# Read the limit headers so that case can be explained instead of printed as
# a bare curl error.
LAST_CODE=000
LAST_HEADERS=

api_get() {
    _url=$1
    _out=$2
    LAST_HEADERS=$DL/.headers
    if [ -n "${GITHUB_TOKEN:-}" ]; then
        # The token goes in through stdin (-H @-), never on the command line, where
        # other users could read it in the process list.
        LAST_CODE=$(printf 'Authorization: Bearer %s\n' "$GITHUB_TOKEN" |
            curl -sS --retry 2 --retry-delay 2 --retry-connrefused \
            -H @- \
            -H 'Accept: application/vnd.github+json' \
            -H 'X-GitHub-Api-Version: 2022-11-28' \
            -D "$LAST_HEADERS" -o "$_out" -w '%{http_code}' "$_url" 2>/dev/null) || LAST_CODE=000
    else
        LAST_CODE=$(curl -sS --retry 2 --retry-delay 2 --retry-connrefused \
            -H 'Accept: application/vnd.github+json' \
            -H 'X-GitHub-Api-Version: 2022-11-28' \
            -D "$LAST_HEADERS" -o "$_out" -w '%{http_code}' "$_url" 2>/dev/null) || LAST_CODE=000
    fi
    [ -n "$LAST_CODE" ] || LAST_CODE=000
    [ "$LAST_CODE" = 200 ]
}

header_value() {
    [ -f "$LAST_HEADERS" ] || return 1
    awk -v want="$1:" 'index(tolower($0), tolower(want)) == 1 { gsub("\r", ""); sub(/^[^:]*:[ \t]*/, ""); print; exit }' "$LAST_HEADERS"
}

rate_limit_note() {
    _remaining=$(header_value x-ratelimit-remaining || true)
    [ "$_remaining" = 0 ] || return 1
    _reset=$(header_value x-ratelimit-reset || true)
    printf 'GitHub API rate limit reached'
    if [ -n "$_reset" ]; then
        _when=$(date -d "@$_reset" '+%H:%M:%S' 2>/dev/null || printf '%s' "$_reset")
        printf ' (resets at %s)' "$_when"
    fi
    printf '\n'
    printf 'Anonymous requests are limited to 60 an hour; this run needs one per app.\n'
    printf 'Set GITHUB_TOKEN to any GitHub token (no scopes or permissions needed) to raise that to 5000.\n'
    return 0
}

# A download is only repeated when the file is missing or its digest is wrong,
# so a run interrupted halfway can be resumed.
digest_ok() {
    [ -f "$1" ] || return 1
    [ -n "${2:-}" ] || return 1
    echo "$2  $1" | sha256sum -c - >/dev/null 2>&1
}

# The download folder must be private: the .debs in it are installed with sudo.
# Refuse a symlink or a folder owned by someone else instead of trusting it.
if [ -L "$DL" ]; then
    echo "Refusing to use $DL: it is a symlink. Remove it and run again." >&2
    exit 1
fi
(umask 077 && mkdir -p "$DL") || { echo "Cannot create $DL" >&2; exit 1; }
if [ ! -O "$DL" ]; then
    echo "Refusing to use $DL: it is not owned by you. Remove it and run again." >&2
    exit 1
fi
chmod 700 "$DL" || exit 1
: > "$DL/paths.txt"
: > "$DL/checksums.txt"
: > "$DL/summary.txt"
: > "$DL/failed.txt"

updates=0
fresh=0
current=0
failed=0
rate_limited=0
unreached=''

for entry in $APPS; do
    app=${entry%%|*}
    rest=${entry#*|}
    repo=${rest%%|*}
    cli=${rest#*|}

    if [ "$rate_limited" -eq 1 ]; then
        unreached="$unreached $app"
        continue
    fi

    printf '== %s: latest release\n' "$app"

    if ! api_get "https://api.github.com/repos/$repo/releases/latest" "$DL/$app.json"; then
        if [ "$LAST_CODE" = 403 ] || [ "$LAST_CODE" = 429 ]; then
            if rate_limit_note; then
                echo "   stopping here: no API quota left for the remaining apps"
                rate_limited=1
                unreached="$unreached $app"
                continue
            fi
        fi
        case $LAST_CODE in
            404) printf '   no published release for %s\n' "$repo" ;;
            000) printf '   could not reach api.github.com\n' ;;
            *)   printf '   GitHub API answered HTTP %s\n' "$LAST_CODE" ;;
        esac
        printf '%s GitHub API HTTP %s\n' "$app" "$LAST_CODE" >> "$DL/failed.txt"
        failed=$((failed + 1))
        continue
    fi

    # -I (isolated): a json.py in the current folder must never run here, just before sudo.
    if ! meta=$(python3 -I - "$app" "$DEB_ARCH" "$DL/$app.json" 2>"$DL/$app.err" <<'PY'
import json, sys

app, arch, path = sys.argv[1], sys.argv[2], sys.argv[3]
release = json.load(open(path))
version = release["tag_name"].lstrip("v")
assets = {a["name"]: a for a in release["assets"]}

# Some releases carry both a versioned and an unversioned asset name.
names = [f"{app}-{version}-linux-{arch}.deb", f"{app}-linux-{arch}.deb"]
name = next((n for n in names if n in assets), None)
if name is None:
    matches = [
        n for n in assets
        if n.startswith(f"{app}-") and n.endswith(f"-linux-{arch}.deb")
    ]
    if len(matches) != 1:
        raise SystemExit(f"{app}: no unambiguous linux/{arch} .deb among release assets")
    name = matches[0]

asset = assets[name]
digest = (asset.get("digest") or "").removeprefix("sha256:")
if not digest:
    raise SystemExit(f"{name}: release has no sha256 digest")
print(version)
print(asset["browser_download_url"])
print(digest)
print(name)
PY
    ); then
        if [ -s "$DL/$app.err" ]; then
            sed 's/^/   /' "$DL/$app.err"
        else
            printf '   could not read the release metadata for %s\n' "$app"
        fi
        printf '%s release metadata\n' "$app" >> "$DL/failed.txt"
        failed=$((failed + 1))
        continue
    fi

    version=$(printf '%s\n' "$meta" | sed -n 1p)
    url=$(printf '%s\n' "$meta" | sed -n 2p)
    sha=$(printf '%s\n' "$meta" | sed -n 3p)
    debname=$(printf '%s\n' "$meta" | sed -n 4p)
    file=$DL/$debname

    installed=
    if command -v dpkg-query >/dev/null 2>&1; then
        installed=$(dpkg-query -W -f='${Version}' "$app" 2>/dev/null || true)
    fi

    if [ -n "$installed" ] && [ "$(norm "$installed")" = "$(norm "$version")" ] && [ "$FORCE" -eq 0 ]; then
        printf '   %s installed, latest (%s)\n' "$installed" "$version"
        printf '%s %s (up to date)\n' "$app" "$version" >> "$DL/summary.txt"
        current=$((current + 1))
        continue
    fi

    if [ -z "$installed" ]; then
        action=install
    else
        action="update from $installed"
    fi

    if [ "$CHECK" -eq 1 ]; then
        printf '   %s available (%s)\n' "$version" "$action"
        printf '%s %s (%s, not downloaded: --check)\n' "$app" "$version" "$action" >> "$DL/summary.txt"
        updates=$((updates + 1))
        continue
    fi

    if digest_ok "$file" "$sha"; then
        printf '   %s already downloaded\n' "$version"
    else
        rm -f "$file"
        if curl -fsSL --retry 3 --retry-delay 2 --retry-connrefused -o "$file" "$url" 2>"$DL/$app.dlerr"; then
            printf '   %s downloaded\n' "$version"
        else
            printf '   download failed for %s\n' "$debname"
            [ -s "$DL/$app.dlerr" ] && sed 's/^/   /' "$DL/$app.dlerr"
            rm -f "$file"
            printf '%s download failed\n' "$app" >> "$DL/failed.txt"
            failed=$((failed + 1))
            continue
        fi
    fi

    if ! digest_ok "$file" "$sha"; then
        printf '   checksum mismatch, discarding %s\n' "$debname"
        rm -f "$file"
        printf '%s checksum mismatch\n' "$app" >> "$DL/failed.txt"
        failed=$((failed + 1))
        continue
    fi

    printf '%s\n' "$file" >> "$DL/paths.txt"
    printf '%s  %s\n' "$sha" "$file" >> "$DL/checksums.txt"
    printf '%s %s (%s)\n' "$app" "$version" "$action" >> "$DL/summary.txt"
    updates=$((updates + 1))
    fresh=$((fresh + 1))
done

echo
if [ "$CHECK" -eq 1 ]; then
    echo "Report only, nothing downloaded or installed:"
else
    echo "Ready to install (new apps and updates):"
fi
cat "$DL/summary.txt"

[ -n "$unreached" ] && printf 'Not checked (no API quota left):%s\n' "$unreached"

if [ "$CHECK" -eq 1 ]; then
    echo
    printf 'Up to date: %s   updates available: %s   not installed: %s   failed: %s\n' \
        "$current" "$updates" \
        "$(grep -c '(install' "$DL/summary.txt" 2>/dev/null || true)" "$failed"
    [ "$failed" -eq 0 ] && [ "$rate_limited" -eq 0 ] && exit 0
    echo "Some apps could not be checked; see above." >&2
    exit 1
fi

if [ ! -s "$DL/paths.txt" ]; then
    echo
    if [ "$rate_limited" -eq 1 ]; then
        echo "Nothing to install; the remaining apps were not checked because the GitHub API quota ran out." >&2
        exit 1
    fi
    if [ "$failed" -eq 0 ]; then
        echo "Every app is already at its latest version. Use --force to reinstall."
        exit 0
    fi
    echo "Nothing downloaded; see the failures below." >&2
else
    echo
    echo "Installing:"
    cat "$DL/paths.txt"

    # Check every package again right before installing it as root.
    if ! sha256sum --quiet -c "$DL/checksums.txt"; then
        echo "A downloaded package changed after it was checked; nothing installed." >&2
        echo "Delete $DL and run again." >&2
        exit 1
    fi

    # One path per line; read them into the argument list so a space in $HOME is safe.
    set --
    while IFS= read -r deb; do
        [ -n "$deb" ] && set -- "$@" "$deb"
    done < "$DL/paths.txt"
    if ! sudo apt-get install -y --no-install-recommends "$@"; then
        echo "apt reported a problem; the versions below show what is actually installed." >&2
    fi
fi

echo
echo "Installed versions:"
missing=0
for entry in $APPS; do
    app=${entry%%|*}
    rest=${entry#*|}
    cli=${rest#*|}
    if out=$("$cli" --version 2>/dev/null | head -1) && [ -n "$out" ]; then
        printf '%-20s %s\n' "$cli" "$out"
    else
        printf '%-20s MISSING\n' "$cli"
        missing=$((missing + 1))
    fi
done

if [ -s "$DL/failed.txt" ]; then
    echo
    echo "Apps that could not be updated:"
    sed 's/^/  /' "$DL/failed.txt"
fi

if [ "$failed" -ne 0 ] || [ "$missing" -ne 0 ] || [ "$rate_limited" -eq 1 ]; then
    echo
    echo "Some apps failed, are missing, or were not checked; see the notes above." >&2
    exit 1
fi

echo
echo "Downloads kept in $DL (safe to delete)"

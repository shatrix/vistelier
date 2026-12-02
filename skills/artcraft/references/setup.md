# Setup: installing, updating and checking the ArtCraft apps

## Check what is installed

```sh
sh scripts/check-env.sh
```

It lists all nineteen CLIs with their versions (or "missing"), the optional QA helpers and a
short summary. Exit status 0 when every CLI is present, 1 otherwise.

## Install or update (Ubuntu/Debian, x86_64 or aarch64)

```sh
sh scripts/install.sh --check   # installed vs latest, downloads nothing
sh scripts/install.sh           # installs missing apps and upgrades the rest (sudo once)
sh scripts/install.sh --force   # reinstall even when up to date
```

It downloads each app's `.deb` from its GitHub release, verifies the SHA-256 digest from the
releases API and installs everything with one `apt` command. Set `GITHUB_TOKEN` to avoid the
anonymous API rate limit (60 requests/hour). **Agents: ask the user before running it** (it uses
sudo and installs system packages).

Other systems: each app publishes release packages on GitHub (see the source links at the end of
`artcraft-cli-guide.md`); PdfCraft also has a CLI-only tarball.

## System requirements

- The CLIs are self-contained: glibc 2.35+ on x86_64 or aarch64 (Ubuntu 22.04+, Debian 12+,
  Fedora 36+). No display server, audio server, Python or system fonts are required.
- A GPU is optional: TextureCraft's plain viewport render needs a GPU or a software Vulkan adapter
  (its path tracer runs on the CPU with `--cpu`); MaterialCraft renders on the CPU; SolidCraft falls
  back to a CPU rasterizer for snapshots. SolidCraft's photoreal `render` needs the desktop app.
- On servers, install without desktop extras: `sudo apt install --no-install-recommends ./APP.deb`.

## Optional helpers (QA and glue only, not production)

| Helper | Used for |
|---|---|
| `python3` with Pillow and numpy | build scripts, image checks, audio measurement (`scripts/artcraft_helpers.py`) |
| ImageMagick (`magick`) | contact sheets, size checks |
| `ffmpeg` / `ffprobe` | decoding video and audio for checks, spectrograms |
| `fc-list` (fontconfig) | exact font family and style names |

Fonts: the apps use installed system fonts (FigCraft also has `--no-system-fonts` for identical
layout everywhere). Install the open-licence fonts a design needs before building, and check the
renders for substitutions. The examples in this skill use Noto Sans: `fonts-noto-core` on
Debian/Ubuntu has Regular and Bold, `fonts-noto-extra` adds the Black weight the headline examples use.

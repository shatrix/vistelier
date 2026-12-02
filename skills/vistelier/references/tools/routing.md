# Tool routing

Vistelier makes brand work by driving other tools. The routing
table in [routing.json](routing.json) names every tool it knows and, for each capability, the
tools to try in order. Run this at the start of a project and again if tools are installed:

```sh
# from the client's project folder
python3 <skill dir>/scripts/vst.py env
```

It writes `records/environment.json` and prints the same result:

```json
{"ok": true, "tools": {"figcraft": {"command": "figcraft-cli", "found": true,
  "version": "<version>"}}, "capabilities": {"ui": "figcraft", "sound": null},
 "missing_capabilities": []}
```

- A tool is `found` when its command is on `PATH`. Its version is the first line its version
  command prints on stdout, or on stderr if stdout is empty. A command that exits with a
  non-zero code, prints nothing, or does not answer within 5 seconds is still `found`, with
  `version: null`.
- A capability maps to the first found tool in its order, or `null`. `missing_capabilities` lists
  the `null` ones.
- `env` never fails because a tool is missing. A missing capability means: tell the client which
  tool is needed and offer the nearest alternative from the table, or skip that deliverable.
- `install_offers` lists, for each missing capability (sorted), the first tool of its route and
  the commands that install it: `{"capability": "video", "tool": "filmcraft", "install": [...]}`.
  It is empty when nothing is missing. Neither Vistelier nor the agent ever runs these commands
  or `sudo`: give them to the client to run in their own terminal, then run `env` again.
- `install_commands` is the same commands, each once, in the order the sorted offers need them.
  Give these to the client as one block, to run from the project root.
- Each tool in `routing.json` has an `install` field: a list of command strings for Ubuntu
  (tested on Ubuntu 26.04.1 LTS). The ArtCraft apps all use
  `sh .agents/skills/artcraft/scripts/install.sh` (project install; `--global` uses
  `~/.agents/skills/artcraft/scripts/install.sh`), which installs missing apps and upgrades the
  rest, and asks for sudo once; `--check` only reports what it would do. Blender, ffmpeg,
  Inkscape and rsvg-convert come from `apt`; the browser is Playwright through `pipx`
  (`sudo apt install pipx`, `pipx install playwright`, `playwright install chromium`; Playwright
  1.64.1 on this machine; the apt and pipx commands are proposed, not run here).

## Capabilities and order

An installed tool is not a studio service. The routing table only chooses how to make
something; `references/services.json` decides what Vistelier offers the client now, next or
later. Never show a capability as a promise of a finished deliverable.

| Capability | Tools, in order | Used for |
|---|---|---|
| `vector` | vectorcraft, inkscape, rsvg | logos, icons, SVG art, SVG to PNG |
| `ui` | figcraft, browser | UI mockups, social images, banners |
| `print` | designcraft | flyers, brochures, posters |
| `deck` | deckcraft | slide decks |
| `photo` | photocraft | retouch, compositing |
| `raw` | lightcraft | RAW development, batch export |
| `motion` | effectcraft, blender | animated logo, motion graphics |
| `animation2d` | anicraft | frame animation |
| `video` | filmcraft, ffmpeg | edits, titles, encodes |
| `model3d` | solidcraft, blender | 3D parts and models |
| `material` | materialcraft | procedural materials |
| `render3d` | texturecraft, blender | textured 3D renders |
| `sound` | soundcraft | sound logo, audio |
| `web` | browser | pages and prototypes |
| `capture` | browser | screenshots and PDFs of pages |
| `pdf` | pdfcraft | reading and checking PDFs |

The ArtCraft apps are driven as the `artcraft` skill describes; this skill does not repeat how.
For the other tools, short verified notes: [blender.md](blender.md), [browser.md](browser.md),
[ffmpeg.md](ffmpeg.md). Inkscape and rsvg-convert are called with their own standard options and
have no note.

## Changing the table

Edit `routing.json`: add a tool under `tools` (`command`, `version_args`, `install`, `kind` of
`artcraft` or `external`), then list its id in the capabilities that can use it. Check that its version command
prints something on this machine before adding it.

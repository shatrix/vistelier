<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/readme-header-dark.svg">
  <img src="docs/brand/readme-header-light.svg" alt="Vistelier" width="640">
</picture>

# Vistelier

[![Check](https://github.com/shatrix/vistelier/actions/workflows/check.yml/badge.svg)](https://github.com/shatrix/vistelier/actions/workflows/check.yml)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

Vistelier (vis-TEL-yay) comes from "visual atelier", an artist's workshop.

It is a design studio inside your AI coding agent. It makes your app's logo, icons, colours,
brand guidelines and launch images as real files in your project, asking you only a few simple
questions. It is for beginners who only write code, and for experts who want one file fast.

**0.4.0 · Ubuntu Linux for now** (tested on Ubuntu 26.04.1 LTS, x86_64). Other systems come
later.

**What works today:**

- **The quick path: three decisions.** You tell it about your project (one page, which you
  confirm), pick one of three logo directions, then approve a finished brand kit. The agent
  does everything between, and the kit now includes the brand guidelines. Nothing is locked
  before you say yes.
- **The slow path: five decisions.** For clients who want more say: you react to nine style
  tiles (which feel right, which feel wrong), confirm the brief, compare directions against
  their neighbours, pick the logo, then approve the whole system. It ends in a brand guidelines
  page (`brand/kit/guidelines/index.html`) you can print to PDF.
- **The launch kit.** Favicon (with `.ico`), app icons, link preview, README headers and
  social banners, exported from your approved logo as real files in `brand/deliveries/launch/`.
- **After the kit, it keeps going.** It recommends the next piece, one at a time: apply the
  approved brand to your project's files (colours, fonts, favicon), branded screenshots for a
  store page or website, social launch posts, a one-page landing site, a one-page PDF and a
  short silent logo loop. The first piece is shown before the rest; applying to your project
  uses a plan, diff, a clear yes, a backup and undo. Mobile apps and physical products get apply,
  social posts, landing page, PDF and motion, but the mobile app-store screenshot sizes come later.
- It sets up the studio in your project, checks which creative apps you have (and tells you
  how to install the rest), and checks every file it makes. The first message is a plain
  introduction: what it can make now, what is not ready yet, and what it will never do.
- Fonts are free (SIL OFL) and come from the `google/fonts` repository, but they are
  downloaded only after you say yes.

Sound, 3D, product screens, trailers, ad campaigns, larger print jobs and mobile app-store
screenshot sizes arrive later.

## Start

1. Get this repository (download it or clone it).
2. From the repository folder, install into your project:
   `sh install.sh /path/to/your/project`
3. Optional: install the creative apps now, in your own terminal, from your project folder.
   They ask for your password. Skip any you don't need; the studio tells you later what is
   missing. (Proposed for Ubuntu 26.04.1 LTS; not run while writing this, because they install
   system packages.)

       sh .agents/skills/artcraft/scripts/install.sh              # the ArtCraft apps
       sudo apt install blender ffmpeg inkscape librsvg2-bin pipx  # helper tools
       pipx install playwright && playwright install chromium     # the browser

   `sh .agents/skills/artcraft/scripts/install.sh --check` only shows what it would install.
   If `playwright` is not found after `pipx install`, open a new terminal or run
   `pipx ensurepath`.
4. Ask your agent. This is how you ask:
   - "Use the Vistelier skill to make a logo and app icon for my app."
   - "Use Vistelier to give my app a professional brand: a logo, colours and fonts."
   - "Use the Vistelier skill to make a favicon, launch images and brand guidelines."
   - "Use Vistelier to apply the brand to my app, then make screenshots and social posts."

   Sound, 3D, product screens, trailers, ad campaigns, larger print jobs and mobile app-store
   screenshot sizes are later releases; the studio will say so if you ask now.

## What you need

- `python3` 3.10 or newer.
- The creative apps are optional. The studio checks what is on your computer and gives you the
  exact commands for any that are missing. You run them yourself, in your own terminal; the
  agent never installs software or uses `sudo`.

## Local first: yours, free, offline

- Free and open source (Apache-2.0).
- It runs on your own computer with local apps, and works offline once installed (installing
  apps needs the network).
- No generative AI images, video, voice or music, ever. Real design tools make real, editable
  files.
- You own everything. Every source file (SVG, FigCraft, layouts, 3D, audio) lives in your
  project's `brand/` folder, editable and versioned with your code.
- Nothing is uploaded.
- Only free-to-use outside assets (CC0 or public domain), recorded with their licence.

For experts: UI designs are made in FigCraft (free, open, offline). FigCraft can open Figma
`.fig` files, best effort.

Design: [docs/design.md](docs/design.md). Licence: [Apache-2.0](LICENSE).

## Install

Tested with install.sh from this repo, on dash 0.5.12 and Python 3.14.4.

    sh install.sh /path/to/your/project      # into one project
    sh install.sh --global                   # into your user account (~/.agents/skills)
    sh install.sh --uninstall /path/to/your/project

- A project install copies the skill to `.agents/skills/vistelier` (and `.claude/skills/vistelier`
  unless `--no-claude`) and adds a marked block to `AGENTS.md`, and to `CLAUDE.md` if it exists.
- It also installs the ArtCraft skill the studio uses to drive the apps. That skill comes from
  the [ArtCraft agent kit](https://github.com/shatrix/artcraft-agent-kit) and is bundled in
  `skills/artcraft` (kit `v0.1.0` plus the app installer rename, commit 589abaf, recorded in
  `vendor/artcraft.json`), so nothing is downloaded: both skills are copied side by side.
- An artcraft copy that differs from the bundle (an older or edited one) is kept on reinstall;
  remove it to get the bundled version.
- For a newer local kit use `--artcraft-kit DIR` (runs `DIR/install.sh` instead), or skip it
  with `--no-artcraft`.
- To refresh the bundled copy from a local kit (tested with git 2.53.0):
  `sh scripts/sync-artcraft.sh ~/path/to/kit`. It refuses a kit with uncommitted changes in
  `skills/artcraft`, then replaces `skills/artcraft` and rewrites `vendor/artcraft.json`.
- Uninstall removes the Vistelier copies and blocks, and the artcraft copies when they are
  identical to the bundled ones (a modified copy is kept and named). Your `brand/` (or `vistelier/`)
  folder is never touched. Running install again updates in place.

## First use

Tell your agent: "Use Vistelier to make a brand for this project" (or "start the studio"). Or run
it yourself from the project:

    python3 .agents/skills/vistelier/scripts/vst.py start        # add --open to open the board

`start` creates the workspace (`brand/`), scans the
project, checks which tools are installed, moves to the `discovery` step and builds a welcome
board at `brand/board/index.html`. If a `brand/` folder that Vistelier did not make already
exists, `start` stops; run `vst.py start --folder vistelier` instead. It prints one JSON object
with an `intro` to show first, a `services` list (now/next/not-yet), and a `next` action.

## What is in 0.4.0

- The quick path and the slow path, from the first questions to an approved, locked brand kit.
- Brand guidelines, design tokens, launch files and a handover with a rebuild script.
- The after-kit packages: apply the brand, branded screenshots, social posts, a landing page,
  a one-page A4 PDF and a short silent logo loop.
- A plan, diff, backup and undo for applying the brand to product files.
- Local, offline, open-licence assets only; no generative AI media.

See [CHANGELOG.md](CHANGELOG.md) for the release history.

## The quick path from the command line

Your agent runs these for you; they are here so you can see what happens. Tested with
Vistelier 0.4.0 and Python 3.14.4 (`tests/test_phase1_e2e.py` and
`tests/test_quick_path_e2e.py` run the sequences):

    python3 .agents/skills/vistelier/scripts/vst.py start              # workspace, scan, intro, welcome board
    python3 .agents/skills/vistelier/scripts/vst.py brand identity --name "Example Project"
    python3 .agents/skills/vistelier/scripts/vst.py palette --mood calm --write
    python3 .agents/skills/vistelier/scripts/vst.py round new directions-r01 --gate directions \
        --question "Which feels right?" --option A=work/directions-r01/a.svg --label "A=Quiet"
    python3 .agents/skills/vistelier/scripts/vst.py round finish directions-r01
    python3 .agents/skills/vistelier/scripts/vst.py review directions-r01
    python3 .agents/skills/vistelier/scripts/vst.py critique directions-r01 --verdict ready --note "Clear at 16 px."
    python3 .agents/skills/vistelier/scripts/vst.py step system --question "Do you approve this kit?" --round system-r01
    python3 .agents/skills/vistelier/scripts/vst.py kit draft          # brand sheet, launch draft, guidelines draft
    python3 .agents/skills/vistelier/scripts/vst.py kit approve --said "Yes, I approve this kit."
    python3 .agents/skills/vistelier/scripts/vst.py handover          # HANDOVER.md, folder READMEs, rebuild script
    python3 .agents/skills/vistelier/scripts/vst.py package list       # what can be made next
    python3 .agents/skills/vistelier/scripts/vst.py package start apply-brand --round apply-r01
    python3 .agents/skills/vistelier/scripts/vst.py apply plan --round apply-r01 --file index.html=work/apply-r01/apply/index.html
    python3 .agents/skills/vistelier/scripts/vst.py apply run --round apply-r01 --said "Yes, apply these files."
    python3 .agents/skills/vistelier/scripts/vst.py package start store-screenshots --round store-r01 --screenshot work/store-r01/screen.png --caption "Headline"
    python3 .agents/skills/vistelier/scripts/vst.py package finish store-screenshots
    python3 .agents/skills/vistelier/scripts/vst.py package approve store-screenshots --said "Yes."
    python3 .agents/skills/vistelier/scripts/vst.py package start landing-page --round landing-r01 --copy work/landing-r01/copy.json --screenshot work/landing-r01/screen.png
    python3 .agents/skills/vistelier/scripts/vst.py package finish landing-page
    python3 .agents/skills/vistelier/scripts/vst.py package approve landing-page --said "Yes."
    python3 .agents/skills/vistelier/scripts/vst.py package start one-page-pdf --round print-r01 --copy work/print-r01/copy.json
    python3 .agents/skills/vistelier/scripts/vst.py package finish one-page-pdf
    python3 .agents/skills/vistelier/scripts/vst.py package approve one-page-pdf --said "Yes."
    python3 .agents/skills/vistelier/scripts/vst.py package start motion-video --round motion-r01
    python3 .agents/skills/vistelier/scripts/vst.py package finish motion-video
    python3 .agents/skills/vistelier/scripts/vst.py package approve motion-video --said "Yes."
    python3 .agents/skills/vistelier/scripts/vst.py status

The guide the agent follows is `skills/vistelier/references/method/quick-path.md`.
The landing page, PDF and motion commands were tested with Playwright 1.64.1, ffmpeg 8.0.1,
pdfcraft-cli 0.21.1 and rsvg-convert 2.61.3 on Python 3.14.4.

## The slow path from the command line

The guide is `skills/vistelier/references/method/journey.md`; `tests/test_full_path_e2e.py` runs
the whole sequence. Tested with Vistelier 0.4.0 and Python 3.14.4:

    python3 .agents/skills/vistelier/scripts/vst.py step taste --mode full --round taste-r01
    python3 .agents/skills/vistelier/scripts/vst.py tiles taste-r01             # nine style tiles
    python3 .agents/skills/vistelier/scripts/vst.py taste taste-r01 --right A,B --wrong I
    python3 .agents/skills/vistelier/scripts/vst.py neighbours directions-r01 --mark work/directions-r01/a.svg
    python3 .agents/skills/vistelier/scripts/vst.py guidelines --draft --round system-r01
    python3 .agents/skills/vistelier/scripts/vst.py guidelines                  # after the logo, colours and type are locked

## Installing missing apps

`vst.py start` and `vst.py env` list missing tools in `install_offers` and `install_commands`.
The agent gives you these commands and never runs them: you run them in your own terminal. To
install the ArtCraft apps (asks for your password once; `--check` only reports; these two
commands were not run while writing this, since they reach the network; the installer is from
artcraft kit commit 589abaf):

    sh .agents/skills/artcraft/scripts/install.sh --check
    sh .agents/skills/artcraft/scripts/install.sh

## Decisions in brief

- No generative AI media, ever: no image, video, voice or music generation, and no switch for it.
- FigCraft is the UI design tool.
- Outside assets only if CC0 or public domain, with the source recorded. Fonts: open licences
  only.
- Artwork the client brings may be traced and refined; Vistelier never writes prompts for
  generators.
- Everything lives in one folder in your project. Vistelier never commits, and never edits
  product code by hand: applying the brand to your project is a separate step that shows you the
  exact diff first, needs your clear yes, keeps a backup and can be undone.
- Words are written by the agent; voice-over is your own recording.
- Agent-neutral: plain Markdown, POSIX shell and Python stdlib.

## Checks

    sh scripts/check.sh

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Run `sh scripts/check.sh` before a pull request.
Report security issues privately as described in [SECURITY.md](SECURITY.md).

## Licence

Apache-2.0. See [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

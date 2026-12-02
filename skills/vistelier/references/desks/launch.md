# Launch desk: the files the client gets

Launch essentials are the small, necessary images that every brand needs on day one. Every file
is composed from the approved logo variants and brand colours; no live text is set. Tested with
Vistelier 0.4.0, rsvg-convert and Python 3.14.4.

## Before you run it

1. The logo variants exist and are registered in `brand.json` (see [identity.md](identity.md)).
2. Colours are in `brand.json` (see [colour.md](../library/colour.md)).
3. The client said yes to the kit, and the logo is locked:
   `vst.py lock logo --note "client approved the kit: <their words>"`. Before that yes, show a
   draft instead (see "Draft before approval" below).
4. `rsvg-convert` is installed. If not, give the client the install command to run in their own
   terminal; you never install anything.

## Run it

```
vst.py export launch
```

It prints one JSON object with `files`, `problems` and `notes`. It refuses if the logo is not
locked, or if it changed since the lock (ask the client, then unlock and lock again). A variant
with live text, images, scripts, style elements, links outside the file, or a DOCTYPE is
refused with the file named; nothing is written. Editor metadata and hidden layers
(`display:none`, `visibility:hidden`) are dropped, and simple `style` attributes are folded into
plain attributes. Running it again gives the same bytes.

Output goes to `deliveries/launch/`, replaced in one step.

## The files

| File | Size | Use |
|---|---|---|
| `favicon.ico` | 16, 32, 48 px | classic browser tab icon |
| `favicon.svg` | scalable | modern browser tab icon |
| `apple-touch-icon.png` | 180 x 180 | iOS home-screen icon |
| `icon-192.png` | 192 x 192 | web app manifest icon |
| `icon-512.png` | 512 x 512 | web app manifest icon, large |
| `icon-maskable-512.png` | 512 x 512 | manifest maskable icon; mark stays in the central 60% |
| `app-icon-1024.png` | 1024 x 1024 | app store and master app icon |
| `android-foreground-432.png` | 432 x 432 | Android adaptive icon, foreground; central 60% |
| `android-background-432.png` | 432 x 432 | Android adaptive icon, background |
| `avatar-400.png` | 400 x 400 | social profile picture |
| `link-preview.png` | 1200 x 630 | link preview (og:image and twitter:image) |
| `readme-header-light.svg` | 1280 x 320, scalable | README header on light backgrounds |
| `readme-header-light.png` | 1280 x 320 | README header on light backgrounds, raster |
| `readme-header-dark.svg` | 1280 x 320, scalable | README header on dark backgrounds |
| `readme-header-dark.png` | 1280 x 320 | README header on dark backgrounds, raster |
| `banner-x.png` | 1500 x 500 | banner for X |
| `banner-linkedin.png` | 1584 x 396 | banner for LinkedIn |
| `README.md` | n/a | a table of every file and its use |
| `src/*.svg` | scalable | composed sources of the PNGs |

The dark README header uses `dark-background` and `lockup-inverse`. The layouts stack
`lockup-ar` under the Latin lockup only when the brand's identity says the name has an Arabic
spelling: `identity.spelling` or `identity.name` in `brand.json` contains Arabic letters.
Otherwise `lockup-ar` stays in `kit/logo/` and is not copied into the delivery, the layouts
use `lockup` alone, and the `notes` say so. Without `lockup-ar-inverse`, the dark header shows only the Latin lockup and
the `notes` say so too. The `icon` variant, when present, fills the app icon
squares; otherwise the mark is placed on the surface colour.

## What the client gets

Tell them in plain words: "Here is everything you need to put your brand on a website, an app
store listing and social accounts. The README in the folder says which file goes where." Show
`link-preview.png` and `app-icon-1024.png` first; those are the pieces people judge by.

## Check afterwards

`export launch` already checks every file it writes: each PNG's size, the ICO's three sizes, and
that no SVG has live text. Any trouble is listed under `problems`; fix it before showing the kit.

To look again by hand, run from the project root and give the paths as they look from there,
starting with the workspace folder (`brand/`, or `vistelier/`). `qa` looks for each path under
`--project` (default: the current folder) first, then under the folder you are standing in, and
never reads outside the project. Do not pass `brand/deliveries/launch/*`, since that also matches
the `src/` folder.

```
vst.py qa brand/deliveries/launch/*.png brand/deliveries/launch/favicon.ico
vst.py qa --no-text brand/deliveries/launch/*.svg
vst.py qa --width 1200 --height 630 brand/deliveries/launch/link-preview.png
vst.py lint
```

Tested with Vistelier 0.4.0 (`vst.py version`), Python 3.14.4, rsvg-convert 2.61.3, from the
root of a scratch project after a real export of the fixture kit. Each `qa` result lists
problems per file (a `.ico` is checked for its 16, 32 and 48 px sizes); an empty list means
that file passed. `vst.py lint` finds the workspace from the root by itself.

## Draft before approval

`vst.py export launch --draft` builds the same files with the same checks into
`work/<round>/launch/` (the current round, or `--round ID`). It needs no lock and never touches
`deliveries/`, so the client can see the launch files on the board before saying yes. List them
in the round's `round.json` as images such as `launch/link-preview.png`. The result says
`"draft": true`. Only `vst.py export launch` without `--draft`, after the locks, writes
`deliveries/launch/`.

What a script **cannot** check, so look yourself on the sheet or at the files:

- Whether the maskable and adaptive icons keep the mark inside the central 60% when a phone
  crops them into a circle or squircle.
- Whether the banners feel balanced: social sites cover parts of the banner with the avatar.
- Whether Arabic shaping and joining in the lockups look right.
- Whether the mark reads at 16 px in the favicon.

The export's `notes` list these too. Say in the handover what you could and could not check. Never claim a visual check you did
not make.

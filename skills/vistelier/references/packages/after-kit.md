# Packages after the kit

After the brand kit is approved, the studio keeps going: it offers the next useful piece of
work, one at a time. Which packages a project gets depends on its type
(`references/services.json`, `project_types`):

| Project type | Packages |
|---|---|
| game, software service, desktop app, online shop, open-source project, media, agency, personal site | apply the brand, branded screenshots, social posts, landing page, one-page PDF, motion video |
| mobile app, physical product, not sure yet | apply the brand, social posts, landing page, one-page PDF, motion video |

Mobile apps do not get branded screenshots yet: app stores want portrait sizes, which come in
a later release. A physical product has no screens to capture; its social posts use a real
photo the client supplies.

1. **Apply the brand to your project:** a planned, diffed, approved copy of prepared files into
   the project. This is the only package that changes product files.
2. **Branded screenshots:** one or more real screenshots in branded frames, for a store page,
   a website or a launch.
3. **Social launch posts:** square, portrait and link-card images from the same source.
4. **Landing page:** one responsive page that says what the project is and gives people one
   clear next step.
5. **One-page PDF:** one A4 page for an office printer, a leave-behind or a shared PDF.
6. **Motion video:** a short, silent logo loop in a square and a wide size.

The client makes one decision at a time. `kit approve`, `handover` and `status` return the
recommendation in `tell_client` and a `next` of `{"action": "ask", "if_yes": ..., "if_no":
...}`. Say the line, ask the one question, run `if_yes` or `if_no` (`vst.py package skip ID
--said "<their words>"`; the skip is recorded in the decisions and the journal). If the client
wants no more packages at all ("stop here", "that's enough"), run `if_stop`:
`vst.py package stop --said "<their words>"` records every open package as declined at once,
then hand over. Do not leave them open: the next `status` would offer them again.
Show the first piece, get the answer, then build the rest. Each `package approve` and
`package skip` refreshes `board/index.html`; the board shows the delivered packages and the
next one. Never list the whole catalogue, and never offer sound, 3D, product screens, trailers,
ad campaigns or larger print jobs in this release.

For social posts, `next` also carries `if_yes_without_image`. Use it when the client has no
photo or screenshot yet: replace the headline placeholder with a short line from the brief.

## What the client supplies

- **Apply:** the client approves the exact list of files. The agent prepares the source files in
  the workspace first; it does not edit the project by hand.
- **Screenshots and social posts:** real images of the product. A web app or browser game can
  be captured with `vst.py capture` (a local file or a loopback URL such as
  `http://localhost:5173`); other projects supply PNG files. A physical product supplies a
  real photo (PNG) of the product: ask for "a photo", never "a screenshot". The images must be
  the actual product, not a mock-up. `--screenshot FILE` takes either. Social posts can also
  be made with no image at all (see below); branded screenshots cannot.
  A capture loads only local files and loopback addresses: any other request (a remote font,
  image, script or redirect) is blocked, so nothing leaves the computer.
  **Use a normal run, not a demo or test session.** No demo-data banner, sample-data label,
  "Exit demo" control, debug toolbar, dev-server badge or test-data notice may appear in a
  delivered image. If the app has a demo mode, capture a normal session or crop the app chrome
  before using the image. A clean screenshot is part of the package check.
- **Copy for the landing page and the one-page PDF:** a small JSON file with the client's own
  headline, one-line description, one to three points and a call to action. Use the brief and
  the approved voice; no invented claims, customers, numbers or awards. The agent writes the
  file from the brief and shows the page before approval.
- **Captions:** short lines from the approved brief and voice. Unknown facts stay placeholders.

```json
{
  "headline": "The one thing to say first",
  "subhead": "One plain sentence that explains the product.",
  "points": ["A real benefit", "A real feature", "A clear next step"],
  "cta": "Try the example",
  "cta_url": "https://example.com",
  "footer": "Example Project",
  "features_title": "What you get",
  "closing_title": "Ready to take a look?",
  "site_url": "https://example.com"
}
```

Before starting either package, write `work/<round>/copy.json` from the brief. `headline` is
required (up to 120 characters), `points` must be one to three strings, and unknown fields are
refused. `cta_url` may be `#`, a path starting with `/`, an `http://` or `https://` link, or a
`mailto:` link. `#` is a placeholder: the package warns, and the page or PDF is not finished
until it points at a real route or public address. If it is missing, the button points to `#`
and the package warns. For the PDF, use a full `https://` or `mailto:` address so the printed
page carries something a reader can act on. Keep the `features_title` and `closing_title` in
the brand's voice; they fall back to plain English only when missing. `site_url` makes the
link-preview image absolute; set it to the public site after hosting.

## Apply the brand to your project

This package is deliberately conservative.

1. The agent prepares the changed files in `work/<round>/apply/`: for example the stylesheet
   or theme file with the brand colours and fonts, the favicon, the page title.
2. `vst.py apply plan --round <round> --file TARGET=SOURCE ...` writes a plan and a unified diff.
   It touches no project file.
3. The plan is shown to the client. They approve the exact files. Say its `summary` ("2 changed
   files and 3 new files"); `changed` and `new` list them.
4. `vst.py apply run --round <round> --said "<their words>"` is the one approval. It refuses
   before the kit is approved and refuses a bare "ok", "go" or "continue". It backs up the
   targets, copies the approved files, records the change and never commits.
5. `vst.py apply undo --round <round>` restores the backups. A round applies once: to change
   the result, undo it or plan the change in a new round, so the first backup is kept.
6. If a prepared file is deliberately left out of the plan, say so in the handover open items
   (for example `records/placeholders.md`) instead of letting the client assume it was applied.

Allowed: text files that carry the brand (HTML, CSS, theme and style files, TypeScript or
JavaScript constants, Dart or Swift or Kotlin theme files), fonts and favicons. A binary
source must be `.png`, `.ico`, `.icns`, `.woff`, `.woff2`, `.ttf` or `.otf`.
For a desktop app, the app and tray icons are source files even when they live under
`build/icons/`, `build/icon.*` or `src-tauri/icons/`; include them in the plan when the app
uses them. Those exact icon locations are allowed. Everything else under `build/` stays
protected as build output.
Not allowed: business logic, game rules, dependencies, lockfiles, secrets and keys, `.git`,
generated build output.

Engine files saved by an editor in its own format (a scene, a prefab, a binary asset) are not
supported: say so plainly, and do not edit them by hand.

## Branded screenshots

Start with one hero image at **1920×1080**. After approval, build **1280×720**.

- The screenshot keeps its own shape, framed evenly on the dark background, beside a brand
  panel as tall as the screenshot: inverse logo, caption. No bars around the screenshot. The
  panel widens (up to a quarter of the image) so a stacked lockup's small line still reads;
  past that, `package finish` warns.
- Keep the frame quiet; the product is the subject.
- Use the brand text family for the caption; no invented claims.
- No demo, test or developer UI in the captured screen.
- Output `deliveries/screenshots/` with `store-wide.png`, `store-small.png` and a README.
  When more than one screenshot is supplied, the second is used for the small image.
- Keep the HTML and input images in the round folder, not in `kit/`.

Where they go: a game's store page (Steam, itch.io), a website hero, a launch page or a
directory listing.

Check: exact PNG size, non-empty image, caption inside the frame, brand colours, no fake or
demo UI.

## Social posts

Start with one **1080×1080** square post. After approval, build **1080×1350** portrait and
**1200×630** link card.

- Same source image and brand system. Extra supplied images fill the later sizes. The social
  frame crops to fill the post; a screenshot frame shows the whole image.
- One short headline; optional one-line caption.
- **No photo or screenshot yet?** Start with only a headline:
  `vst.py package start social-posts --round R --caption "Short line from the brief"`. The posts
  show the inverse logo, a short accent line and the headline on the dark background. Say so to
  the client: "I'll make them from your logo and colours; we can add a photo later."
- No invented numbers, customers or awards.
- Output `deliveries/social/` with the three PNGs and a README.

## Landing page

Start with one desktop page. After approval, build and check the phone version.

- `vst.py package start landing-page --round R --copy work/R/copy.json [--screenshot FILE]`
- `vst.py package finish landing-page` builds `deliveries/landing/` and a desktop preview.
- `vst.py package approve landing-page --said "<their words>"` adds the phone preview and
  finishes the README.

The delivery is self-contained: `index.html`, `styles.css`, `assets/` with the approved logo,
the listed brand fonts and an optional real screenshot, and a README. There is no build step
and no server. Open `index.html` to review it. The page has a header, a hero, the client's
points, a call to action and a footer. Use real copy only; no invented claims or fake UI.

Check: 1280×800 and 390×844 previews, no horizontal scroll, body copy and CTA visible, brand
colours and fonts, keyboard focus styles, local assets only, README. The CTA must point at a
real route or link; `#` is a placeholder and the package warns. The page is not deployed;
hosting is the client's choice.

## One-page PDF

Start with one A4 page and show the PDF. After approval, finish the README.

- `vst.py package start one-page-pdf --round R --copy work/R/copy.json [--screenshot FILE]`
- `vst.py package finish one-page-pdf` builds `deliveries/print/one-page.pdf` and a preview.
- `vst.py package approve one-page-pdf --said "<their words>"` completes the package.

The result is one A4 page with the approved logo, the client's headline, one-line description,
points and call to action. It is an **office-print PDF**: no bleed and no CMYK conversion. Say
that plainly; a commercial printer needs its own current requirements and a proof. The PDF is
one page; the preview is in `work/R/preview/`. Output `deliveries/print/`.

Check: exactly one A4 page, copy fits, no cut-off text, local logo and fonts, README. The PDF
prints a full `https://` or `mailto:` address under the CTA; an anchor or `#` is a warning
because it cannot be followed on paper.

## Motion video

Start with one **1080×1080** silent logo loop. After approval, build the **1920×1080** version.

- `vst.py package start motion-video --round R`
- `vst.py package finish motion-video` builds the square MP4 and poster.
- `vst.py package approve motion-video --said "<their words>"` adds the wide MP4 and poster.

The loop is four seconds at 24 fps, H.264, with no audio. It uses the approved logo, colours
and type; there is no generative video. The MP4 and a poster PNG are in `deliveries/motion/`.
Three key frames (first, middle, last) stay as SVG in `work/R/motion/frames/`; the others are
deleted after encoding and rebuilt on the next run. Check: exact size, H.264, four seconds,
silent, README.

## Sizes

| Name | Size | Use |
|---|---|---|
| `store-wide` | 1920×1080 | hero screenshot |
| `store-small` | 1280×720 | smaller screenshot |
| `social-square` | 1080×1080 | social post |
| `social-portrait` | 1080×1350 | social post |
| `social-link` | 1200×630 | link card / landscape post |
| `landing-desktop` | 1280×800 | desktop landing-page preview |
| `landing-phone` | 390×844 | phone landing-page preview |
| `one-page-a4` | 794×1123 | A4 PDF preview at about 96 dpi |
| `motion-square` | 1080×1080 | square logo loop |
| `motion-wide` | 1920×1080 | wide logo loop |

Store specifications change. Check the store's current page before uploading; the sizes live in
`references/packages/sizes.json`. Tested with Playwright 1.64.1, rsvg-convert 2.61.3, ffmpeg
8.0.1 and pdfcraft-cli 0.21.1.

## Checks

- PNG signature and exact dimensions.
- No empty or transparent-only output.
- Brand colours and fonts.
- Caption not cut off.
- No fake claims, customers, numbers or awards.
- No demo, test or developer UI in any delivered image.
- No unlicensed image.
- Apply: plan hash, source/target hashes, backup, undo, no commit.
- Landing: desktop and phone previews, responsive layout, local assets, real CTA target.
- One-page PDF: exactly one A4 page, copy fits, local assets, printable CTA address.
- Motion: exact size, four-second H.264, silent, poster.

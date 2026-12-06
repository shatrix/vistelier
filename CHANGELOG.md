# Changelog

## Unreleased

Field-test fixes, most of them aimed at smaller models, which slip wherever the CLI leaves a
gap for them to fill:

- `capture` and `qa` accept `work/...` and `brand/work/...` alike, so a model no longer makes
  a nested `brand/brand/` folder.
- `package stop --said "<their words>"` records "stop here" as one decision: every open
  package is declined and the handover is next. Every package offer carries it as `if_stop`.
- Branded store screenshots are framed at the screenshot's own shape, with no dark bands. A
  stacked lockup is given enough room; `kit check` warns when a lockup's lines would fall
  below 10 px in its slot. The dot of an i and other accents no longer count as a line of
  their own, which had made a one-word lockup look like it needed twice the room.
- The logo loop keeps only the first, poster and last frames after encoding, not every frame;
  the field run's work folder went from 27 MB to 172 KB.
- The apply plan reports changed and new files apart ("5 changed, 6 new").
- `directions plan` fixes each direction's name, colour and fonts before anything is drawn,
  so the font question and the board use the same names. `directions fonts` fetches every
  planned family after one yes, and `directions sample` renders each direction's sample and
  returns the exact `round new` command.
- Every `next` gives an exact `vst.py` command for each answer (`if_yes`, `if_no`, `if_stop`,
  `if_ready`, `if_fix`); a test holds every command to that contract. `status --brief`
  returns only the step, the resume line and the next action.
- `round finish` renders `look.png`: every option of the round on one screen, on the brand
  background, on dark and in one colour, so the review looks at one image.
- `vst.py audit` reports workspace slips: a nested workspace, loose files and stray folders in
  `work/`, very large folders, hand-made direction samples, names that changed between plan,
  board and decision, missing critiques and packages neither made nor declined. `handover`
  lists the same findings in its warnings.
- The next action of each making step names the guide sections it needs in `read`; the skill
  says to read the quick path once and only what `read` names after that.
- `vst.py mark start` writes a code-drawn starting shape (monogram, grid, emblem or abstract)
  with its construction grid. The review refuses a mark that is still the unchanged starter.
- The first message introduces a small brand studio instead of "I design how your project
  looks", and the agent is told never to call the work a redesign.

Documentation corrections:

- The agent guides list all six after-kit packages and the current not-yet list, instead of the
  earlier three-package wording and the stale landing-page line.
- The design note now describes the bundled artcraft kit instead of a fetched pinned release.
- The not-yet list names mobile app-store screenshot sizes beside the other later work.

## 0.4.0 — 2026-12-02

The first public release. Plainer start, the after-kit packages and the field-test fixes.

- The first message is shorter and in plain words ("a logo, with the colours and fonts that go
  with it" instead of "design values"), says how it works in three numbered steps and ends with
  one question: what the project is and who it is for, with the guess from the files.
- On the slower path the first message lists six steps and says the studio stops after each
  one, instead of promising three.
- The three opening questions are asked one at a time. The strategy desk, quick path and
  journey say the same.
- The project type "Software service (SaaS)" is now "Web app or online service".
- After the three steps, the first message sells what comes next in plain words: add the new
  look to the project's files, branded screenshots for a store page or website, launch posts
  for social media, a one-page launch site, a one-page PDF and a short silent logo loop.
  "Not yet" now reads sound, 3D, product screens, trailers, ad campaigns and larger print jobs.
- Physical products are asked for a real photo, not a screenshot; their delivery READMEs and
  alt text say "photo". The package offer says what the client needs to supply.
- Social posts without any image: `package start social-posts --caption "..."` with no
  `--screenshot` makes the posts from the inverse logo, an accent line and the headline. The
  offer includes `if_yes_without_image`. Branded screenshots still need a real screenshot.
- Captures and renders load only local files and loopback addresses. Every other request goes
  to a local port that refuses connections, so a remote font, image or redirect is blocked.
- The review levels are "no review", "short review" and "scored review on request"; the
  scored review is the short review plus `--scores`. The concept document now states the apply
  exception to "never touches product code".

Review fixes:

- The first question is said once. `start`: `tell_client` is the intro, which ends with it.
  `status` during discovery: `tell_client` asks it. In both, `next` is only
  `{"action": "wait", "then_ask": [...]}` with the other two questions.
- On resume, `status` asks the first question with the same guess as the intro ("From your
  files I guess it is a game; just tell me if that is wrong").
- The intro says "No AI image, video, voice or music generators" and "After your brand kit is
  ready", since packages need the approved kit.
- The package offer is one recommendation and one question; it no longer names the other
  packages. The intro still lists them once.
- `package skip ID --said TEXT` records the skip in `decisions.json` and the journal.
- `package list --type T` filters the offer, and its photo or screenshot wording, by the same
  type as the list.
- `work/<round>/package.json` no longer carries an empty `type`.
- Branded screenshots are delivered to `deliveries/screenshots/` with a "Branded screenshots"
  README.
- `SKILL.md` lists the after-kit packages and marks product design, web and marketing as later
  releases; examples use neutral file names.
- Tests: 612.

### Landing page, one-page PDF and motion video

- New `landing-page` package: one responsive page from the approved brand kit and a `copy.json`,
  with a desktop first piece and a phone check after approval. Output `deliveries/landing/` with
  the cleaned logo, local fonts, favicon, link preview, optional screenshot and README. The copy
  can set the feature heading, closing heading and site URL.
- New `one-page-pdf` package: one A4 page with the same copy, rendered as an office-print PDF in
  `deliveries/print/`. It is one page and is not a print-shop proof.
- New `motion-video` package: a four-second, silent H.264 logo loop in 1080×1080 and 1920×1080,
  with poster PNGs, in `deliveries/motion/`. The logo goes through the existing launch cleaner,
  and its internal ids are prefixed so they cannot clash with the frame.
- `package start` accepts `--copy FILE` for the landing page and one-page PDF. The file is a
  small JSON object with headline, subhead, points, CTA, CTA URL and footer.
- The “not yet” line is now sound, 3D, product screens, trailers, ad campaigns and larger print jobs.
- The package offer and guides now include the six packages; the old game-only history remains
  in the 0.3.0 notes. A recommendation warns before the client says yes when the last
  environment check says one of that package's tools is missing.

Field-test fixes:

- A detected browser is no longer reported missing. The package check reads both the
  capability map (`capture`, `web`) and each tool's `found` flag, so `store-screenshots`,
  `social-posts`, `landing-page` and `one-page-pdf` do not ask for Playwright when it is there.
- `cta_url: "#"` now warns in the landing page and PDF. The PDF prints a full `https://` or
  `mailto:` address under the CTA, or warns that the printed action has no address.
- Desktop app icons are source files even under `build/`: the apply step now allows approved
  `build/icons/`, `build/icon.*` and `src-tauri/icons/` files, while the rest of `build/` stays
  protected. `.icns` is accepted as a binary icon source.
- `package approve` and `package skip` refresh the packages board; `handover` writes a
  handover board and replaces the stale “Motion… landing pages are later releases” line with
  the real not-yet list.
- The guides require a normal screenshot session: no demo banner, sample-data label, debug
  toolbar or test-data notice in a delivered image.
- Screenshot alt text names the product instead of saying “the project”.

## 0.3.0 — 2026-11-30

Phase 2: the package catalogue after the kit. It started with games; the review fixes
below open it to every project type.

Review fixes (same release):

- The packages are open beyond games. Apply the brand and social posts are offered to every
  project type; branded screenshots (formerly store screenshots) to all except mobile apps
  (portrait app-store sizes come later), physical products and unknown projects. The guide is
  now `references/packages/after-kit.md`, and the wording says "project" instead of "game"
  outside games.

- After the kit, `kit approve`, `handover`, `status` and `decide` return one package
  recommendation as `next` (`ask`, with `if_yes` and `if_no`) instead of "Anything missing?";
  a package in progress comes first. New `vst.py package skip ID` drops a package from the
  offer.
- `apply run` is the one approval: it refuses before the kit is approved, refuses a bare
  "ok", "go" or "continue", and refuses a plan that is not the latest shown. `package approve
  apply-brand` now runs the same step.
- A round applies once: `apply plan` and `apply run` refuse an applied round until it is
  undone, so the first backup is never overwritten. `apply undo` marks the round undone.
- Apply targets: a `brand` folder inside the product is allowed; `.npmrc`, `.netrc`, `.ssh/`,
  private keys and certificates are protected.

- After the kit, a game client gets three real packages: apply-brand, store screenshots and
  social posts. The first piece is shown before the rest.
- Apply-brand: `vst.py apply plan` writes a plan and unified diff without touching the game;
  `vst.py apply run --said ...` requires explicit words, backs up the targets, copies only the
  approved files, records `product_changes` and never commits. `vst.py apply undo` restores.
- Store screenshots: real game images in a 16:9 frame beside a full-height brand panel; first
  `1920×1080`, then `1280×720`; output `deliveries/store-screenshots/` with a README.
- Social posts: first `1080×1080`, then `1080×1350` and `1200×630`; output `deliveries/social/`.
- `vst.py capture` renders a local page or loopback URL with Playwright and writes inside the
  workspace; `vst.py package` lists, starts, finishes, approves and checks packages.
- `kit approve` refuses a clean project without the directions and logo gates; an existing
  brand gets a warning instead. Package decisions record the round and the files shown.
- `package.json` status stays in sync with `studio.json`; the project scan skips `.agents`,
  `.claude`, `.codex` and `.opencode`.
- The skill stops on “no finalize”, “stop”, “wait” or any withdrawn consent. The installed
  project instructions now name the game packages and the no-hand-edit/no-commit rule.
- The offer appears in `start`, `status`, the welcome board and `HANDOVER.md`. (In the first
  version only games had packages; the review fixes above changed that.)
- Tests: 588.
- Not in this release: motion, sound, video, 3D, landing pages, ads and print.

## 0.2.2 — 2026-11-30

Phase 1.2: trust fixes from the English/Arabic pilot.

- `kit approve` strips an existing “client approved the kit:” prefix, so lock notes and
  decisions no longer repeat it.
- The handover summary has no double punctuation, and no longer claims the game files were not
  changed. It says that no product change is recorded and that any difference was made outside
  Vistelier.
- `studio.json` has a `product_changes` list; the handover lists recorded apply changes. It is
  empty until the Phase 2 apply package writes it.
- The rules and quick path say explicitly: do not edit the game's UI, HUD, menus, title screen,
  fonts, favicon or README by hand before the apply package exists.
- A generic approval such as “start”, “go” or “ok” produces a warning to confirm the kit gate.
- Tests: 551.

## 0.2.1 — 2026-11-29

Phase 1.1: fixes from the first real game pilot.

- `vst.py handover` writes `brand/HANDOVER.md`, the kit folder READMEs, and a POSIX
  `brand/build/rebuild.sh` that reruns tokens, launch, guidelines, `qa`, `lint`, `check` and
  `kit check`. `kit approve` calls it automatically.
- `critique` refreshes `review.md` after writing the verdict, so a valid critique no longer
  leaves a stale “critique missing” warning. Notes are separated from warnings.
- The guidelines body uses the brand’s text family when one is defined, and the page loads only
  the font files listed in `brand.json`, not candidate fonts left from the directions.
- `kit check` wording distinguishes expected pre-approval warnings from real problems.
- Commands used in the docs are written as `brand logo add` / `brand logo rules`.
- Tests: 549.

## 0.2.0 — 2026-11-29

Phase 1c: trust and speed.

- Services manifest (`references/services.json`): one source of truth for what the studio can
  make **now**, **next** and **later**, with the game-only first package catalogue. It drives
  the intro, welcome board and `status`.
- `start` now returns a plain-language `intro`, `services`, `tell_client` and a state-aware
  `next`. The skill description, README and project snippet stop promising later disciplines.
- New helpers remove hand-written JSON and brittle critique files:
  - `vst.py brand identity|logo add|logo rules|type-scale|voice|check`
  - `vst.py round new|finish|show`
  - `vst.py review ROUND` and `vst.py critique ROUND --verdict ... --note ...`
  - `vst.py kit draft|check|approve --said ...`
- Critique is tiered: taste tiles and internal pages need none; directions, logo, system and
  package first pieces get a short review; the full rubric is optional. `rounds_missing_critique`
  only reports rounds that need one, and the client board uses plain wording.
- The quick path includes brand guidelines, a type scale, voice, clear space and the smallest
  size. `kit check` refuses an incomplete kit; `kit approve` requires the client's words and
  runs tokens, locks, launch, guidelines and decisions in one explicit step.
- `tokens` now emits type sizes in CSS, DTCG, Tailwind and Python.
- Kit and design-tool sections are separated: "What Vistelier can make now" comes from the
  services manifest; installed apps are "Creative apps found", not a promise.
- Tests: services, intro, journey, brand helpers, round helpers, review/critique, kit, type
  tokens and a Phase 1 end-to-end path. 546 tests at the time of writing.
- Not in this release: store screenshots, social posts, apply-to-product, motion, sound, video,
  3D and landing pages. The game package catalogue is the first Phase 2 slice.

Phase 1b: the slow path.

- Pilot 2: Nightbeam, a made-up offline night puzzle game (a tiny Godot sample project outside
  this repo), branded on the slow path with the maintainer as client. All five gates passed:
  taste (tiles B and F right; D, H and I wrong), brief, directions (Bounce, from three), logo
  (Tile, from three versions), system (kit approved, then locked). Space Mono and IBM Plex Sans
  were downloaded after the client's yes and added to VectorCraft's own font library; the
  wordmark was outlined with vectorcraft-cli 0.24.1. Every round was critiqued before it was
  shown; `qa`, `check` and the contrast pairs were clean; 25 launch files and the guidelines
  were built. The pilot found the gaps listed in the next bullet.
- Pilot 2 fixes: `taste` avoids only traits seen in two or more wrong tiles (one wrong tile goes
  to `maybe_avoid`); `neighbours` also reads shared sketches in `records/references/sketches/`;
  a board option with only an `svg` shows the mark; commands run inside `brand/` find their
  project (only from inside a workspace the user owns); `palette --neutral HEX` tints the
  neutral roles with a second colour; `lint` skips colours inside `<mask>`; the contact sheet
  notes that a tiled mark needs a `mark-mono` knockout and the brand sheet shows it as the
  silhouette; `-mono` variants are shown on light only in the guidelines; `sheet --brand` and
  `guidelines` warn when the mark's outer shape matches a background; the launch export asks
  to check Arabic letters only for a brand with Arabic; the guides ask for the directions'
  fonts first and list every font style for VectorCraft.

- Style tiles: `vst.py tiles ROUND [--count N]` writes 6 to 9 contrasting tiles to
  `work/ROUND/taste.html`, and a starting `round.json` for the board when the round has none
  (never over one you wrote).
- Taste: `vst.py taste ROUND --right A,B --wrong I [--note]` writes `records/taste.json`: a lean
  for each pair of opposites and an `avoid` list from the tiles marked wrong. The brief and the
  directions start from it.
- Neighbours: `vst.py neighbours ROUND --mark PATH` builds `work/ROUND/neighbours.html`, the
  marks next to the client's reference files or generic convention sketches, and the board
  links it.
- Guidelines: `vst.py guidelines --draft --round ID` shows the brand guidelines page before
  approval; `vst.py guidelines` builds the final page and its logo files in `kit/guidelines/`
  once the logo, colours and typography are locked and unchanged.
- The guidelines page is styled in the brand's own colours. `vst.py lint` skips the deliberately
  off-brand misuse examples, but only on the generated guidelines page and only when its
  `vst:misuse` markers pair up.
- Lint: `vst.py lint` now reports a file in `kit/` or `deliveries/` that is a copy of a client
  reference in `records/references/`.
- Guides: tiles, taste, neighbours and guidelines in `journey.md`, and the board notes.
- End-to-end test: `tests/test_full_path_e2e.py` runs the whole slow path on the game fixture
  (tiles, taste, brief, directions with neighbours, logo, system, draft and final guidelines,
  launch export when `rsvg-convert` is installed, status, check and lint).

Phase 1a: the quick path.

- Pilot: Vistelier branded itself on the quick path (Open Studio direction: an open door; Outfit
  and Figtree; fresh green, door yellow, deep green). Only the final SVGs are kept, in
  `docs/brand/` (mark, lockups, the Arabic-tagline lockup, README headers), and the README
  shows the header. Checked: three critique rounds for the directions, one for the kit; `qa`,
  `lint` and `check` clean; Arabic joining checked by eye; the VectorCraft font import
  (`text.findFontFiles` then `text.addFontFiles` in one run) worked with vectorcraft-cli 0.24.1.

- Quick path guide (`references/method/quick-path.md`): three client decisions (about you, pick
  a direction, approve the kit), with the make, sheet, check, critique, fix loop on every round.
- Mode: `quick` (default for a new workspace) and `full`, switchable at any step with
  `vst.py step STEP --mode`.
- Palette: `vst.py palette --mood MOOD` or `--from "#RRGGBB"`, contrast guaranteed, `--write`
  saves it (refused when colours are locked).
- Fonts: catalogue of 40 open-licence families including 12 Arabic; `vst.py fonts find`, and
  `fonts fetch --yes` downloads only after the client agrees, with hash checks and nothing left
  behind on failure.
- Contact sheet (`vst.py sheet ROUND`): marks at real sizes, on dark and as silhouettes;
  right-to-left Arabic labels; critique warnings on the board and in `status`
  (`rounds_missing_critique`).
- Rasters and ICO checks in `qa`; launch export (`vst.py export launch`): favicon with `.ico`,
  app icons, link preview, README headers and banners, with an allowlist SVG sanitiser and a
  check that the logo is locked and unchanged.
- Desk and method guides: strategy, identity, launch, logo methods, colour, fonts, critique.
- Draft launch files: `vst.py export launch --draft [--round ID]` builds the launch files with
  the same checks into `work/<round>/launch/` to show on the board before the client's yes; it
  needs no lock and never touches `deliveries/`. The quick path now locks nothing until the
  client says yes, then runs `tokens --approved`, the locks and the real export.
- Brand sheet: `vst.py sheet ROUND --brand` writes `work/ROUND/brand-sheet.html` (logo variants,
  colours with hex and role, type specimens, clear space and smallest size); the board links it.
  The contact sheet also shows a line of each brand font.
- Font sizes: `fonts find` lists each family's download size in `bytes`, and `fonts fetch`
  without `--yes` names the files, the size and the source to ask the client about. The guides
  ask for fonts before any lockup and add them to VectorCraft's own font library
  (`text.findFontFiles`, `text.addFontFiles`), never to system font folders.
- Export notes list what no script checks (safe zones, Arabic joining, small sizes); hidden
  editor layers are dropped from logo variants; ids on a variant's root are prefixed; `qa`
  checks `.ico` files; the board warns when a critique says `Verdict: fix`.
- End-to-end bilingual smoke test (`tests/test_quick_path_e2e.py`, fixture
  `tests/fixtures/projects/bilingual`).
- Fix: a logo variant in `brand.json` needs only `svg`; `png` and `pdf` are optional, as the
  quick-path guide says.
- Install offers: each tool in `routing.json` has an `install` list (Ubuntu); `vst.py env` and
  `vst.py start` return `install_offers` for missing capabilities; the welcome board and the agent
  give these commands to the client to run in their own terminal; the agent never installs
  anything and never runs `sudo`.
- Trigger phrases: the skill description and the project snippet cover how a beginner asks
  ("use the Vistelier skill", app icon, favicon, store screenshots, landing page, and more).
- Expert path: "Short requests and experts" in the journey skips discovery and taste for a
  client who already has a brand or wants one deliverable.
- README rewritten for beginners and experts: Ubuntu status, three-step start, local-first
  promise.
- Bundled artcraft skill refreshed from kit commit 589abaf (app installer renamed to
  `scripts/install.sh`).

## 0.1.0 — 2026-11-28

Phase 0: the machinery.

- Skill `skills/vistelier` with `vst.py` (workspace, brand file, tokens, locks, state, scan,
  env, board, qa, lint, start), `SKILL.md` and the method references.
- `install.sh`: project, `--global` and `--uninstall`, marked instruction blocks; installs the
  bundled artcraft skill (no download, no git).
- `scripts/check.sh`: unit tests, shell syntax, compile, no symlinks, forbidden-word check.
- Bundled artcraft skill: `skills/artcraft`, a verbatim copy of the artcraft kit `v0.1.0`
  (commit `32db04232cefa1f15f217d653a8b8f62197f8a96`, Apache-2.0), recorded in
  `vendor/artcraft.json`. `scripts/sync-artcraft.sh KIT_DIR` refreshes it from a local kit.
  `--artcraft-kit DIR` still overrides it with a newer local kit.
- Exit test (sample project from `tests/fixtures/projects/saas`, path with a space and a ü):
  the artcraft kit came from a local copy via `--artcraft-kit`, offline (the default install
  now copies the bundled skill instead; see the bundling entry above).
  `vst.py start` returned `ok: true`, step `discovery`; `.agents/skills/artcraft/SKILL.md`
  exists; the board shows the project name, "Software service (SaaS)", the capabilities and
  the next steps.
- Board checked in light and dark mode (built-in browser, prefers-color-scheme emulation) and at 375 px width: project name, "Software service (SaaS)", 16 capabilities with tools, the nine next steps and "Nothing decided yet." all readable; no horizontal scroll.
- Tool versions detected by `vst.py env` on the test machine:
  - anicraft-cli 0.2.1
  - Blender 5.0.1
  - Playwright (browser) 1.64.1
  - deckcraft-cli 0.18.1
  - designcraft-cli 0.20.1
  - effectcraft-cli 0.24.1
  - ffmpeg 8.0.1-3ubuntu2+esm5
  - figcraft-cli 0.18.1
  - filmcraft-cli 0.20.1
  - lightcraft-cli 0.21.1
  - materialcraft-cli 0.4.1
  - pdfcraft-cli 0.21.1
  - photocraft-cli 0.23.1
  - rsvg-convert 2.61.3
  - solidcraft-cli 0.44.1
  - soundcraft-cli 0.20.1
  - TextureCraft 0.6.1
  - vectorcraft-cli 0.24.1
  - Inkscape: not found

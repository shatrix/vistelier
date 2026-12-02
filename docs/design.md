# Vistelier: concept and design proposal

> **Public release note (0.4.0):** this document describes the whole design direction, including
> future desks. The current release covers the brand kit, launch assets and the after-kit packages
> listed in the README, including a short silent logo loop. The wider motion/video desk, sound, 3D,
> product screens, trailers, ads, larger print jobs and mobile app-store screenshot sizes are not
> available yet.

**Status:** v1.0, **approved 2026-11-27**. Decisions and the assumptions the build follows are in
[§13](#13-decisions-assumptions-and-open-points). How it is built and used, in short:
[§14](#14-how-it-is-built-and-used-in-short). Assumptions marked *my call* stand until the
maintainer changes them.

> **Vistelier** (from *visual atelier*): a local-first creative studio that AI agents run for you.
> Point it at a project that has just started, and it handles the whole visual and media side,
> from brand strategy to logo, product design, marketing, motion, video, 3D and sound. It works in
> real creative apps on your own machine, and it asks you only for the decisions that are yours.

---

## 1. Vision, mission, who it is for

**Vision.** Any agent that can read files and run commands can act as a complete, multidisciplinary
design and media agency for the project it is working in.

**Mission.** Turn a project idea, a product repository or a short business brief into a brand and
creative ecosystem that is coherent, production-ready and editable. The client needs no knowledge
of design, branding, marketing, UX, motion, video or sound.

**The client** (the person the studio serves) knows what they are building but has no design
vocabulary. They can't say "a humanist sans with a warm accent"; they *can* say "this one feels
right, that one feels cheap". So the studio:

- talks in plain language and explains each important choice in a sentence;
- asks for **reactions to things it shows**, never for design specifications;
- gives an honest recommendation every time it shows options;
- has a sensible default for everything, so "you decide" is always a valid answer;
- stops only at the decisions that are genuinely the client's (§4).

**What it saves:** the cost of an agency (typically thousands to tens of thousands for identity,
web, motion and video together), the weeks of back-and-forth, and the client's time learning
tools.

## 2. What makes it different

Prior art (checked 2026-11-27) is real but narrow. Several open-source agent skills design a logo
and brand kit: [fatihaydost/brand-identity-skill](https://github.com/fatihaydost/brand-identity-skill)
(the most mature: measured identity sets, contrast and colour-blindness audits, an AI-default
check), [shadowtor/BrandDesign](https://github.com/shadowtor/BrandDesign) (brief → greyscale
sketches → independent review → kit),
[AI-ML-Community/Brand-Identity](https://github.com/AI-ML-Community/Brand-Identity),
[sciboyrocks/design-language-skill](https://github.com/sciboyrocks/design-language-skill). The
largest design skill, [ui-ux-pro-max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill),
covers UI design systems, not identity. Hosted AI brand tools (Lovart, Design.com and similar) make
flat images in the cloud.

| | Logo/brand skills above | Hosted AI brand tools | **Vistelier** |
|---|---|---|---|
| Scope | Logo, colours, type, guidelines, some social | Logo + images | **Strategy → identity → product UI → web → marketing → motion → video → 3D → sound** |
| How it renders | Hand-written SVG + rasteriser | Image generation | **Real creative apps** (ArtCraft suite, Blender…), via CLI/MCP; code-built geometry |
| Editable sources | SVG | Rarely | **Native project file for every delivery** (`.vectorcraft`, `.figcraft`, `.ecproj`, `.scraft`, `.blend`…) |
| Knows the product | Brief only | Prompt only | **Reads the repository** (README, code, screenshots, docs) |
| Shared brand system | Within one kit | No | **One authoritative brand file every desk builds from**, frozen once approved |
| Moves and sounds | No | No | **Motion identity and sonic identity as systems** |
| Remembers | Per run | Account | **Records in the project**: decisions, status, open items, so any agent can resume |

The gap none of them fill: **a studio that keeps going after the logo**, producing media in many
formats from one brand system, with real tools and real editable files.

## 3. Name

**Decided (2026-11-27): Vistelier.** The reasoning, kept for the record:

- Not found anywhere on the web (2026-11-27). The GitHub org, npm and PyPI names are free, and
  RDAP shows no registration for `vistelier.com`, `.dev`, `.ai`, `.studio` or `.app`. This is a
  pre-check, **not trademark clearance**: run a TMview/EUIPO and USPTO search before going public.
- It says what it is (a visual atelier) without describing a feature, and it is ownable.
- One weakness: pronunciation is open (*vis-TEL-yay*, after atelier, is the natural reading). Fix
  it once in the README.

The alternatives are weaker. **identity-craft** reads as an official ArtCraft app, which conflicts
with the kit's "unofficial" stance, and the GitHub name is taken. **brand-anything** echoes the
ArtCraft app "Craft Anything" and sounds like a utility, not a studio. **design-for-me** is
descriptive and can't be trademarked.

Technical names: skill folder `vistelier`, invoked as "use Vistelier" or `/vistelier`.

## 4. The client journey

The whole experience is one conversation in the client's agent, plus a **studio board**: a local
web page showing the current options and the one decision being asked (§7.6).

```
 0  Hello        Agent reads the repo, checks the tools, says what it found and what it proposes.
 1  Discovery    ≤ 7 plain questions (what it is, for whom, the feeling, what to avoid).
                 Most answers are pre-filled from the repo, so the client corrects instead of writing.
 2  Taste        6–9 contrasting style tiles; "which feel right, which feel wrong?"  ◆ gate
 3  Brief        One page: positioning, audience, personality, tone, success.         ◆ gate
 4  Directions   2–3 creative directions (moodboard, palette, type, sample).          ◆ gate
 5  Logo         Round(s) of 3–6 marks on one sheet, at real sizes → refine → final.  ◆ gate
 6  Brand system Colours, type, logo rules, voice → brand sheet; then FROZEN.         ◆ gate
 7  Packages     Client picks what to produce next (launch kit, website, social,
                 video…). Each package shows its first piece for approval, then builds the rest.
 8  Handover     Everything in folders with READMEs; what's unverified or placeholder is listed.
```

**Projects that already have a logo or a sketch** (D8): at step 5 the studio offers three
paths: **keep** it as it is (traced and cleaned, then imported into `brand.json`), **refine** it
(rounds of improvements that keep its idea), or **redesign** (the normal concept rounds, with
the old mark as a reference). It gives its honest recommendation, and the client picks. The
same applies when the client brings a concept of their own mid-way.

**Gates and rounds** (*my call*): a gate is one decision, such as "this is our logo". A gate can
take several **rounds**: the client sees every round and reacts ("C, but less heavy"), and
the next round answers that reaction. Rounds are expected and don't count as extra gates. The
critic and the scripted checks run before every round, so the client never spends a round on a
defect the studio could have caught. When feedback contradicts the brief ("make it playful" for a
brief that says serious), the studio says so and offers to update the brief first: a rejected
round is often a correction to the brief, not a matter of taste.

◆ = an approval gate: the studio stops and waits. Everything between gates runs without
questions. **Five gates for the whole identity**, then one per package. The client can also say
"you decide" at any gate. The studio then records its own pick and its reason, and the client
can overturn it later.

The **taste step (2)** is the key device for a client with no vocabulary: reacting to contrasting
examples (calm vs loud, geometric vs organic, warm vs cool, classic vs technical) gives more
reliable direction than asking them to describe a style. It also feeds the anti-generic rules
(§9).

## 5. The studio team (desks)

A "desk" is a discipline playbook the orchestrator loads only when the work needs it: what the
desk produces, how a professional does it, its quality checks, and its pitfalls. On agents
with subagents, a desk can run as its own agent. Otherwise the main agent works through it.

| Desk | Role in an agency | Produces | Phase |
|---|---|---|---|
| **Studio lead** (orchestrator) | Account director + producer | Intake, plan, gates, schedule, cost estimate, records | 0 |
| **Strategy** | Brand strategist | Discovery, positioning, audiences, personality, voice, messaging, name and domain pre-check | 1 |
| **Creative direction** | Creative director | Taste calibration, 2–3 directions, moodboards and style tiles, the brief's visual translation | 1 |
| **Identity** | Identity designer | Logo system (mark, wordmark, lockups, small symbol, mono), colour roles, type, brand sheet, guidelines, icons | 1 |
| **Product design** | UI/UX designer | Design tokens, components, key screens, app icons, store screenshots | 2 |
| **Web** | Web designer | Landing page/site design and build, OG images, favicons | 2 |
| **Marketing** | Marketing designer | Social kit, ads, launch kit, decks, templates (letterhead, email signature), one-pagers, print | 2 |
| **Motion** | Motion designer | Motion identity (principles, behaviours, timing tokens), animated logo, loops, explainers | 3 |
| **Film** | Video editor | Storyboards, promo, hero and social videos, cutdowns per aspect ratio | 3 |
| **3D** | 3D artist | Models, product shots, 3D mockups, scenes | 3 |
| **Sound** | Sound designer | Sonic logo, music beds, UI sounds, mastering | 3 |
| **Quality** | Art director + QA | Technical checks, brand consistency, independent critique (§8) | 0, every phase |
| Campaigns, localisation, print and packaging, merch and mascots, brand audits | Agency services | | 4 |

## 6. Packages by project type

The studio recognises the project type from the repo and the discovery answers, then offers
packages that fit it. A package is a named list of deliverables with a time and cost estimate.

| Project type | What matters most | Core package (beyond the identity) |
|---|---|---|
| SaaS / developer tool | Clarity, trust, docs | Landing page, OG images, product screenshots, docs theme, launch posts, demo video |
| Mobile app | Icon, store presence | App icon set, store screenshots and preview video, onboarding screens, splash |
| Desktop app | Icon at all OS sizes | Icon sets (macOS/Windows/Linux), installer art, website, screenshots |
| Open-source project | README and community | README header (light/dark), social preview, docs site, contributor badges, stickers |
| Game | Mood, key art, sound | Key art, logo animation, trailer, store capsules, sound identity |
| E-commerce | Product imagery, conversion | Product shots (3D or photo treatment), ads, social, email templates, packaging |
| Physical product | Product and packaging | 3D renders, packaging, print, product video |
| Personal brand | Voice and face | Monogram, social kit, site, speaker deck, intro sting |
| Agency / services | Credibility | Site, deck, case-study templates, stationery |
| Media / content | Repeatable formats | Show identity, thumbnails system, intro/outro, sonic logo |

Every package starts with the **launch essentials**: favicon set, app icon, social avatars and
banners, link preview image, README header. They are cheap and they are what a new project
needs on day one.

## 7. Architecture

### 7.1 Packaging: how "many skills under one skill" works

Constraint found: in Claude Code, and in the open [Agent Skills](https://agentskills.io/)
layout, skills are discovered **one level deep**. A `SKILL.md` nested inside another skill is
silently ignored ([anthropics/claude-code#88400](https://claudeissues.com/issue/88400-skill-auto-discovery-is-exactly-one-level-deep-but-the-docs-say-all-skill-md-fil)).
The specification also advises keeping file references one level deep from `SKILL.md`. So a
literal "skill of skills" isn't possible. The ways to get the same effect:

| Approach | How | Trade-off |
|---|---|---|
| **A. One skill, desks as references** (recommended) | `vistelier/SKILL.md` is the studio lead; each desk is `references/desks/<desk>.md`, loaded when needed | One trigger, no cross-skill confusion, smallest context cost, portable to every agent. Desks can't be invoked directly by name, so `/vistelier logo` is handled by the lead |
| B. A family of sibling skills | `vistelier` + `vistelier-identity` + `vistelier-motion`… installed side by side | Each desk is triggerable on its own; but a dozen descriptions compete in every session's skill list, and they may fire without the shared brand system |
| C. A Claude Code plugin | Skills + subagents + slash commands in one plugin | Best experience in Claude Code (desk subagents, commands), but vendor-specific. Can be *added on top of A* later |

**Proposal: A now, C as an optional wrapper later.** Vistelier depends on the existing
**artcraft** skill for *how to drive the apps*. Vistelier is *what to make and why*. They install
side by side.

### 7.2 Where it lives (repository)

**Decided (2026-11-27): its own public, open-source repository named `vistelier`** (this
folder), not inside `artcraft-agent-kit`. Proposed licence: Apache-2.0, the same as the artcraft
kit. Why a separate repo:

- The artcraft kit's own rule 1 is "keep it generic: no brands, no project-specific rules". Vistelier
  is opinionated by design (methodology, taste, anti-generic rules).
- Vistelier must also route to Blender, browsers and other tools. It is tool-agnostic. ArtCraft is
  its main toolset, not its only one.
- Its installer installs or updates the artcraft skill too, so the client runs one command. It
  installs a **bundled copy** of a pinned `artcraft-agent-kit` commit (`vendor/artcraft.json`),
  so nothing is downloaded during install and the tested version is recorded. A newer local kit
  can be used with `--artcraft-kit DIR`, and `scripts/sync-artcraft.sh` refreshes the bundle.

Repository layout:

```
vistelier/                       (this repo)
  README.md  AGENTS.md  CHANGELOG.md  LICENSE  install.sh
  docs/                        design.md and the project's own brand files
  skills/vistelier/            THE SKILL, self-contained
    SKILL.md                   studio lead: journey, gates, rules, desk index (< 250 lines)
    references/
      desks/                   strategy, identity, launch (future desks add one file each)
      packages/                after-kit catalogue, sizes and apply rules
      method/                  quick path, full journey, board and records
      tools/                   capability → tool routing; adapter notes (blender, browser, ffmpeg)
      library/                 design reference library (§9): logo methods, colour, fonts
      quality/                 critique rubric
      schema/                  brand.json schema notes
    scripts/                   vst.py and its Python modules (stdlib only)
    assets/                    board stylesheet and workspace templates
  skills/artcraft/             the bundled artcraft skill
  tests/                       unit, integration and end-to-end tests with fixture projects
  scripts/                     check.sh and sync-artcraft.sh
  vendor/artcraft.json         the pinned artcraft kit version
```

### 7.3 What Vistelier creates in the client's project

**Decided (2026-11-27): one folder** at the project root, laid out around the client journey.
The folder is `brand/` by default (*my call*: a word the client understands). If the project
already has a `brand/` that Vistelier didn't make, it asks and uses `vistelier/` instead.
Inside, `kit/` holds the approved brand, so the product's code can use it without the workshop
clutter.

```
brand/                 everything Vistelier makes, in one folder
  README.md            what is here and which file to use for what (for people)
  brand.json           the single source of truth (§7.4)
  kit/                 THE APPROVED BRAND: what the product and the team use
    logo/ icons/ colors/ type/ guidelines/
    tokens/            tokens.css, tailwind preset, tokens.json (DTCG), brand.py for build scripts
  deliveries/          ready-to-use files, one folder per package, each with a README
  sources/             the native editable file behind every delivery
  work/                review material, one folder per round (work/logo-r02/: options, renders, critique)
  board/               the studio board page
  build/               build scripts; build.py rebuilds every approved asset from brand.json
  records/             the studio's memory (§7.7)
  retired/             superseded versions, never deleted
  .gitignore           keeps work/ renders and large media out of git by default
```

Large media (video, 3D, audio masters) is gitignored by default, or kept in Git LFS when the client
wants it versioned. Vistelier never commits on its own: the client (or their agent, when asked)
decides what goes into git.

### 7.4 The brand system: one file every desk obeys

`brand/brand.json` is the contract between desks. It holds:

- **identity:** name and spelling rules, tagline, one-paragraph story;
- **colour roles** (not just a palette): primary, accent, surface and text, with "small areas only"
  rules and checked contrast pairs;
- **typography:** families, weights, sizes scale, font files and their licence;
- **logo:** variant files, clear space, minimum sizes, do's and don'ts, and the **frozen geometry
  checksum**;
- **voice:** tone, words to use and avoid, claim rules;
- **imagery:** photo/illustration/3D style, and what is never shown;
- **motion tokens:** principles, easing, durations, behaviours;
- **sound tokens:** sonic logo, instrument palette, loudness targets.

A generator writes `tokens.css`, a Tailwind preset, DTCG `tokens.json` and `brand.py` from it.
Every build script imports `brand.py`, so a colour changes in one place. **Approved parts are
locked**: their checksums are recorded, and every build stops if a locked part changes without a
new approval. When the client approves a change (a refined logo, a new accent colour),
`build/build.py` regenerates every asset that depends on it, and the old versions move to
`retired/`.

### 7.5 Tool layer: capabilities, not apps

Desks ask for a **capability**. The tool layer picks what is installed:

| Capability | First choice | Alternatives |
|---|---|---|
| Vector / logo | VectorCraft (geometry from code → native file) | Inkscape CLI, plain SVG + rsvg |
| UI, social, brand sheets | FigCraft (the only UI design tool; no Figma) | HTML + Playwright screenshots for web pages |
| Print layout | DesignCraft | WordCraft, HTML → PDF |
| Decks | DeckCraft | — |
| Photo / compositing | PhotoCraft, LightCraft | ImageMagick (QA and glue only) |
| Motion | EffectCraft, AniCraft | Blender (Grease Pencil, geometry nodes), Lottie |
| Video edit | FilmCraft | ffmpeg |
| 3D | SolidCraft → MaterialCraft → TextureCraft | **Blender** (modelling, Cycles renders, scenes) |
| Sound | SoundCraft | — |
| Web build and checks | HTML/CSS + Playwright | the project's own stack |
| Product screenshots and screen recordings | Playwright against the running app; ffmpeg for recordings | the client's own captures |

**No generative AI media (decided 2026-11-27): never, in any configuration.** Vistelier has no
image, video, voice or music generation, local or cloud, and no switch to turn it on. Everything
visual and audible is made in the creative apps, from code-built geometry, real renders, real
screenshots and the client's own material (§7.8).

Today on this machine: all 19 ArtCraft CLIs, Blender 5.0.1, ffmpeg, ImageMagick, Playwright,
Python with Pillow/numpy, 1,814 font families.

### 7.6 The studio board

A static page (`brand/board/index.html`) that the studio regenerates at every gate. It shows:

- the decision being asked, in one sentence;
- the options side by side at real sizes and in real contexts (the logo on a phone, a favicon in
  a browser tab, the colour on a button);
- the studio's recommendation and why, in two lines;
- the history: what was decided before.

The client answers in the chat ("B, but warmer"). A later version can let them click a choice
and leave comments, which writes `brand/records/decisions.json`. Where the agent can open a browser
pane, it opens the board itself.

### 7.7 Records: any agent can resume

An agent's memory ends with its session, so the studio's memory lives in `brand/records/`:

| File | For | Holds |
|---|---|---|
| `studio.json` | the studio lead (machine-readable) | the journey's state: current step, passed gates, the open question, packages ordered and done, locked parts |
| `decisions.json` | both | every decision: what was shown, what the client said, what was chosen, why, what was rejected and why |
| `journal.md` | people | the same story in plain words, newest first, with absolute dates |
| `brief.md` | both | the approved brief and its revisions |
| `placeholders.md` | people | every `[placeholder]` and unverified fact still to supply |
| `assets-licences.md` | both | every outside asset and font: source, licence, date |
| `references/` | both | material the client shared, each with a note on what it is and what to take from it |

On start, the studio lead reads `studio.json` first and picks up exactly where the last session
stopped, with a different agent too. It writes the records at every gate, before it reports.

### 7.8 Imagery without generative AI

Ads, social posts, websites and decks need pictures. With generation ruled out, the studio
draws on these sources, in this order of preference:

1. **The product itself:** screenshots and screen recordings of the real app (Playwright against
   the running app), framed in device mock-ups drawn by the studio. For software this is the most
   honest and convincing imagery there is.
2. **An illustration system:** vector illustrations drawn from code in the brand's own
   construction language (the same grid, stroke and corner rules as the logo), so they match the
   identity by design.
3. **3D renders:** products, objects and scenes modelled and rendered in Blender or
   SolidCraft → TextureCraft, labelled *concept* when they show something that doesn't exist.
4. **Typography and graphic systems:** layouts that carry the message with type, colour, shape
   and pattern alone. Many strong identities need nothing more.
5. **The client's own photos:** treated in PhotoCraft/LightCraft to a consistent brand look.
6. **CC0 and public-domain assets** (*decided, D7*): textures, HDRI skies and models for 3D
   (Poly Haven, ambientCG), and photos only from sources that publish them as CC0 or public
   domain. The rules:
   - **CC0 only.** Unsplash and Pexels are *not* CC0: they have their own licences with
     conditions, so they are out.
   - **No copyright doesn't mean no rights.** A CC0 photo can still show a person (likeness
     rights), a brand or logo (trademark), or artwork or private buildings. The studio uses only
     photos without identifiable people, visible brands or artworks.
   - **Recorded.** Each asset is saved with its source URL, licence and download date in
     `brand/records/assets-licences.md`.
   - **Asked first.** Every download is named and asked for before it happens (§10).

Words are a different matter: taglines, posts, ad copy and guideline text are written by the
agent itself, as any copywriter would. That's the agent's own work, not a media generator.
Music and sound are composed note by note in SoundCraft.
Voice-over comes from the client's own recording. Without one, videos tell the story with
on-screen type and music.

**Client artwork (decided, D8):** anything the client brings can be the starting point of a
delivery, whatever its origin: a hand sketch, an existing logo, a concept made in an outside AI
tool. The studio traces it to clean vectors (VectorCraft), measures it, cleans its geometry and
refines it. Vistelier itself still never
generates images and never writes prompts for outside generation tools.

## 8. Quality system

Four layers, every deliverable:

1. **Technical checks** (scripted): file exists and is non-trivial, sizes and formats, fonts
   outlined, no off-brand colours, WCAG contrast (≥ 4.5:1 text, ≥ 3:1 graphics),
   colour-blindness simulation, favicon at 16/32/48 px, video duration, frame rate and codec,
   loudness (−16 LUFS, ≤ −1 dBTP), PDF fonts and metadata.
2. **Visual check:** render it and look at it, as contact sheets at real sizes, on light and dark
   backgrounds, in one colour.
3. **Independent critique:** a fresh reviewer (a subagent where available) that didn't make the
   work scores it against the brief and a rubric (fits the brief, distinctive, legible small,
   consistent with the brand system, free of clichés). It gives a verdict and the one thing to
   fix first. The maker fixes; the client sees the result, not the first draft.
4. **Brand consistency lint:** scans `deliveries/` for colours, fonts and logo files that don't match
   `brand.json`, and stale versions after a brand change.

What it reports: what was checked, how, and what could *not* be checked ("loudness measured, not
listened to").

## 9. Anti-generic system

A system requirement, not a style preference. The goal isn't one house aesthetic; it's that every
brand looks like *its* project.

**Banned defaults unless the brief gives a reason** (written down in the decision log): the
purple-blue tech gradient; Inter / Poppins / Montserrat as the automatic choice; cream +
terracotta + a serif display face (the current "AI default" look); glassmorphism; the literal
object as logo (a cart for shopping, a cloud for cloud); hidden-letter-in-a-circle marks; generic
SaaS dashboard heroes; stock-looking 3D blobs.

**Tests applied to every concept:**

- **Swap test:** put a competitor's name on it. If it still fits, it's too generic.
- **Squint and small test:** at 16 px and blurred, is it still recognisable?
- **Read-fresh test:** what does a stranger see first? A fresh reviewer (§8) names the object
  the shape most resembles. If it's an unintended one (a common icon, a symbol of something
  else), the concept is reworked.
- **Neighbour test:** set it among the category's real logos (gathered by the strategy desk).
  Does it stand apart?
- **Story test:** can the client say in one sentence why this shape is theirs?

**Variety is built in:** the directions step must span real differences (construction method,
type genre, colour temperature, density), not three variations of one idea.

**Design reference library** (`references/library/`): searchable notes on logo construction
methods, type pairings with licences, identity patterns, layout and landing compositions, ad
formats, motion behaviours, photo and 3D composition, sonic logo patterns. It stores **principles
and links, not copied images**. Client-supplied references are saved in the project with notes on
what was taken from each. It grows from field experience (*my call on how*): a project's
lessons stay in that project's decision logs. The maintainer moves them into the public library
by hand, **rewritten as general principles with no client details**, through a normal pull
request. Nothing is written back automatically, and installed copies are never edited, since
updates replace them.

## 10. Guardrails

- **Honesty in content:** no invented customers, statistics, prices, certifications or testimonials.
  Unknown facts are `[placeholders]`, listed in each folder's README.
- **IP:** never imitate a real brand. Fonts only with a licence that allows the use (OFL by
  default), recorded in `brand.json`. Reference images are for study. Name and trademark checks
  are a pre-check, not legal advice.
- **Concept vs real:** renders of products, offices or people that don't exist are labelled
  *concept*.
- **Cost and time:** everything runs locally with free tools, so the real cost is time and
  compute. Long renders get a quick preview and a time estimate before the final. Any download
  (fonts, open assets, tools) is named and asked for first.
- **The product's code is not touched by hand.** Vistelier writes only inside its own folder. The
  one exception is the apply package (`vst.py apply run`): after the kit is approved, the client
  sees the exact diff and says yes; the targets are backed up, the change can be undone, and
  nothing is committed. Anything else in the product's code is a normal coding task, done only
  when the client asks.
- **The client decides:** the studio recommends, explains, and never silently picks at a gate.
  It gives honest critique, not flattery.

## 11. Roadmap

Your four phases are kept, with one **Phase 0** added in front and clear exit criteria for each.

| Phase | Goal | Contents | Done when |
|---|---|---|---|
| **0 — Studio foundation** | The machinery every desk needs | Skill skeleton and studio lead; workspace scaffold; `brand.json` schema + token generator + lock check; studio board generator; tool detection and routing; record templates; QA scripts; installer (Vistelier + artcraft); tests for the scripts and a set of small fixture projects (one per project type) to try the studio on | In an empty repo, "use Vistelier" scaffolds the workspace, reads the repo, and opens a board |
| **1 — Identity core** | A complete, approved brand | Discovery, taste calibration, brief and strategy, directions, logo rounds, colour and type, brand sheet and guidelines, **launch essentials** (favicons, app icon, social, link preview, README header), critique + anti-generic | Two contrasting pilots completed end to end: the five identity gates passed, with no round spent on a defect the checks should have caught, and the two brands clearly different from each other |
| **2 — Product and marketing** | The brand usable everywhere | Design tokens and components (FigCraft), key screens, landing page built and checked in a browser, store screenshots, social and ad kits, decks, templates | A pilot's landing page and launch kit shipped from `brand.json` alone |
| **3 — Multimedia** | Brand that moves and sounds | Motion identity, animated logo, loops, storyboard → promo/hero video, Blender and ArtCraft 3D, sonic logo and music beds | One 15 s video with sound in 3 aspect ratios from one script |
| **4 — Agency services** | Ongoing support | Campaigns, audits and rebrands, localisation, print and packaging, merch and mascots, automated consistency maintenance, asset libraries | Brand change propagates to every asset with one rebuild |

**Pilots (proposed):** (1) **Vistelier brands itself**: the first real client, and the result
becomes the project's own README and demo. (2) A contrasting type, such as a game or a consumer
app, to prove the studio doesn't produce one look. (3) A third type again, such as an
e-commerce shop or a physical product, chosen to exercise the 3D and photo routes.

**Who plays the client** (*my call*): in the pilots, the maintainer is the real client and judges
the results. The fixture projects run in **"you decide" mode** from a file of scripted answers:
the studio makes every pick itself and records why. That makes them repeatable smoke tests of
the machinery (does every step run, does every check fire), not judgements of taste. A simulated
client agent with personas is a possible later addition, not Phase 0 work.

## 12. Risks and how the design answers them

| Risk | Answer |
|---|---|
| Scope is enormous | Phase 0 first, then vertical slices; every phase ends with a working pilot |
| Agents' visual judgement is limited | Render and look, an independent critic, scripted checks, and the client's gates |
| ArtCraft apps change quickly | Command details stay in the artcraft skill (probe, `--help`); Vistelier holds methods, not command ids |
| Context budget | Short `SKILL.md`; desks, packages and library loaded only when needed |
| One look for every brand | Taste calibration, banned defaults, swap/neighbour tests, directions that must differ |
| Long renders and big files | Quick previews with time estimates; media gitignored or in LFS |
| Linux-only ArtCraft | Tool layer falls back to Blender, browser and ffmpeg, which run anywhere |
| Legal exposure (fonts, trademarks, claims) | Licence-checked fonts, pre-check only, placeholders for unverified claims |

## 13. Decisions, assumptions and open points

### Decided (2026-11-27)

| # | Decision |
|---|---|
| D1 | Its own repository, named `vistelier` |
| D2 | Public and open source |
| D3 | No generative AI media, ever: no image, video, voice or music generation, and no switch to enable it (§7.5, §7.8) |
| D4 | The name is Vistelier |
| D5 | Everything Vistelier makes lives in one folder in the client's project (§7.3) |
| D6 | **FigCraft is the UI design tool**, in place of Figma. No Figma adapter |
| D7 | **Openly licensed assets are allowed only where the licence leaves no copyright conditions**: CC0 or public domain, with the source recorded (§7.8) |
| D8 | **Any artwork the client brings may become a delivery**: sketches, existing logos and the client's own AI-made concepts can be traced and refined. Vistelier never generates and never writes generation prompts (§4, §7.8) |
| D9 | **Nothing from any earlier client project.** Every rule, guide, layout, script, example and test in Vistelier is generic and written new. No earlier project is used as a source, a reference or a benchmark |

### Assumptions (my calls; correct any of them)

| # | Assumption | Why |
|---|---|---|
| A1 | Licence **Apache-2.0** | Same as the artcraft kit; patent grant; friendly to companies |
| A2 | **Agent-neutral**, like the artcraft kit: plain Markdown + POSIX shell + Python stdlib. Claude Code is the main test agent; Codex, Gemini CLI, opencode and Cursor read it through `AGENTS.md` | Public kit; the artcraft kit already works this way |
| A3 | **Linux first** (Ubuntu/Debian x86_64), because the ArtCraft apps are tested there. Blender, browser and ffmpeg routes work elsewhere, but macOS/Windows are not supported at first | Honest support claims |
| A4 | The installer uses a **bundled artcraft kit copy**, pinned in `vendor/artcraft.json`; a newer local kit can override it (§7.2) | Nothing is downloaded; the tested version is recorded |
| A5 | The client folder is `brand/`, with `vistelier/` as the fallback when `brand/` is taken (§7.3) | A word the client understands |
| A6 | **Words are written by the agent itself** (taglines, copy, guideline text). D3 covers media generators, not the agent's own writing | Copywriting is part of any studio's job |
| A7 | **No synthetic voices**: voice-over is the client's own recording; otherwise on-screen type and music | Text-to-speech is generative AI, so D3 rules it out |
| A8 | **Fonts: open licences only** (SIL OFL by default), downloaded with the client's OK, kept in `kit/type/` with the licence file | Public kit; the client must be able to use them anywhere |
| A10 | The studio may **propose a name** when the project has none, as an optional strategy step with a pre-check (not legal clearance) | New projects often have only a working name |
| A11 | Without subagents, the critique is a **separate self-review pass** with the rubric, and the report says it was not independent | Many agents have no subagents |
| A12 | The **taste tiles and the reference library are original work** made for this repo (built with ArtCraft), never copied images | Copyright, and D3 |
| A13 | Vistelier **never edits product code by hand and never commits**. The one way into the product is `vst.py apply run`: after the kit is approved, the client sees the exact diff and says yes; it backs up and can undo (§10) | The client's repo stays theirs |
| A14 | The **website deliverable is a standalone static site** inside the folder; moving it into the product's own web stack is a separate, requested task | Works for every stack |
| A15 | Pilot order: Vistelier brands itself first, then two more contrasting project types (§11) | The first pilot gives the README its demo |
| A16 | A gate can take several rounds; rounds don't count as gates; feedback that contradicts the brief reopens the brief first (§4) | Identity decisions rarely land in one round |
| A17 | Pilots: the maintainer is the client and the judge. Fixtures: scripted answers in "you decide" mode, as smoke tests (§11) | Repeatable tests without building a simulated client in Phase 0 |
| A18 | Lessons reach the public library only by hand, rewritten without client details (§9) | Client privacy; installed copies are replaced on update |

### Gaps found and how they are closed

| Gap | Closed by |
|---|---|
| Where do photos come from without generative AI? | §7.8: the product itself, illustration, 3D, type-led design, the client's photos, CC0 assets (D7) |
| How is the kit itself tested? | Unit tests for the scripts (tokens, lock check, lint, board), fixture projects per type, pilots with a rubric (§11, Phase 0) |
| How does the artcraft kit get installed? | Bundled copy installed; a newer local kit can override it (A4) |
| What if a step needs a download (font, asset, tool)? | Named and asked for first, every time (§10) |
| Who owns the outputs? | The client, fully. Fonts keep their own licences; the kit is Apache-2.0 |
| What if the agent has no browser pane to show the board? | It opens the page with the system browser (`xdg-open`) and also posts the key images in the chat |

### Still open

Nothing from the concept stage.

## 14. How it is built and used, in short

**There is no app and no server. The client's agent is the studio.** Vistelier is a folder of
instructions and helper scripts that the agent reads and follows, the same way the artcraft kit
works. It has three layers:

| Layer | What it is | Does what |
|---|---|---|
| **Method** (Markdown) | `SKILL.md` + desks, packages, library | Tells the agent what to make, in what order, how a professional judges it, and when to stop and ask |
| **Machinery** (Python scripts, shipped) | scaffold, token generator, lock check, board generator, QA checks, consistency lint | The parts that must be exact and the same every time: never left to the agent's improvisation |
| **Making** (written per project by the agent) | Build scripts in `brand/build/` that drive ArtCraft, Blender, Playwright, ffmpeg | The actual design work: geometry from code, app command files, renders, exports |

**One logo round, as an example of how the layers meet:** the identity desk tells the agent to
make six distinct concepts from the approved direction. The agent writes `build_logo_r01.py`,
which draws each concept as exact SVG geometry and has VectorCraft make the native files and
exports. The QA scripts render them at 16, 32 and 48 px, in one colour and on dark. The critic
scores them and the agent fixes the weakest. The board generator puts the survivors on the board
with the studio's pick. Then the agent stops and asks the client.

**Using it:**

```bash
git clone https://github.com/<owner>/vistelier.git
sh vistelier/install.sh ~/projects/my-app    # adds the Vistelier and artcraft skills; checks the apps
```

Then, in the agent, inside the project: *"Use Vistelier to brand this project."* From there it
is a conversation:

```
Studio:  I read your repo: a CLI tool for photographers, early stage, no logo yet.
         All 19 ArtCraft apps and Blender are installed. Seven quick questions first,
         most of them already guessed from your README; correct what's wrong.
  …
Studio:  The board is open: nine style samples. Which feel right for this, which feel wrong?
You:     3 and 7 feel right. 5 is too cold.
  …
Studio:  Six logo concepts are on the board, shown in a browser tab and on a phone.
         My pick is C: it reads at 16 px and nobody else in your category looks like it.
You:     C, but less heavy.
  …
Studio:  The brand is approved and locked. What next? Launch kit (favicons, social, link
         preview, README header) takes about 20 minutes. A landing page or a 15 s video
         can follow.
```

At the end the client has one `brand/` folder: the approved kit for the product and the team,
ready-made deliveries with READMEs, editable source files for everything, and the records, so
any agent can continue next week.

## Sources

- Agent Skills specification: <https://agentskills.io/specification.md>
- Skill discovery is one level deep: <https://claudeissues.com/issue/88400-skill-auto-discovery-is-exactly-one-level-deep-but-the-docs-say-all-skill-md-fil>
- Prior art: <https://github.com/fatihaydost/brand-identity-skill>,
  <https://github.com/shadowtor/BrandDesign>, <https://github.com/AI-ML-Community/Brand-Identity>,
  <https://github.com/sciboyrocks/design-language-skill>,
  <https://github.com/nextlevelbuilder/ui-ux-pro-max-skill>
- ArtCraft agent kit: <https://github.com/shatrix/artcraft-agent-kit> (a local checkout is used
  for maintenance; the bundled copy is recorded in `vendor/artcraft.json`)

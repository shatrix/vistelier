# Fonts: choosing, pairing and fetching

Every family listed here is licensed under the SIL Open Font License 1.1 (OFL), so a client
can use it in print, on screen and in logos without paying. All files come from one pinned
commit of the `google/fonts` repository (see `commit` in `fonts.json`), and each download is
checked against a recorded size and sha256 before it is kept. The licence text is saved next
to the fonts.

Use the catalogue as a starting list, not a limit. A client may already own a typeface or want
a different open one; record what they choose and its licence in the brand file.

## Choosing by brand personality

Pick the genre first, then the family inside it.

- **sans**: neutral and modern. Calm and trustworthy: Source Sans 3, Public Sans, IBM Plex
  Sans. Friendly: Figtree, Outfit, DM Sans. Confident and polished: Plus Jakarta Sans, Manrope.
  Technical or quirky: Space Grotesk.
- **serif**: tradition, craft, reading. Long text: Source Serif 4, Crimson Pro, Newsreader.
  Warm: Lora, Fraunces. Formal: Libre Baskerville, EB Garamond. Fashion and luxury at large
  sizes: Playfair Display, Cormorant Garamond.
- **display**: headlines only, large sizes, short lines. Never set body text in them.
- **script**: one accent at a time (a signature, a note). Never a full paragraph.
- **mono**: code, data and labels.
- **kufi, naskh, ruqaa**: Arabic styles. Kufi is geometric and suits logos and headlines.
  Naskh is the book hand and suits long reading. Ruqaa is compact handwriting for short,
  expressive lines.

Inter, Poppins and Montserrat are the over-used defaults of the web; if a client already
uses one, keep it, but do not suggest it first. Inter is not in this catalogue.

## Pairing rules

1. Two families are enough: one for display, one for text. A mono is a third role, only when
   the brand needs code or data.
2. Contrast the pair on one thing (serif against sans, or wide against narrow), and match on
   everything else, such as mood and weight range.
3. Do not pair two display faces, or two near-identical sans faces; the difference then looks
   like a mistake.
4. Use the `pairs` list in the catalogue as a safe start. It is a suggestion, not a rule.
5. Set a clear size step between roles (headline at least 1.5 times the body size) and keep
   to the weights the family offers.

## Bilingual pairing (Arabic and Latin)

An Arabic family and a Latin family set side by side must look like one voice.

- **Match the weight.** Compare the Regular and Bold of both at the same size. If the Latin
  Bold looks heavier than the Arabic Bold, move one of them a step (for example 600 for the
  Latin).
- **Match the x-height against the Arabic proportions.** Arabic letters have a large visual
  body and long vertical strokes; Latin lowercase is small by comparison. At the same point
  size the Latin often looks too small. Set the Latin 5 to 10 percent larger, or pick a Latin
  face with a tall x-height, and check by eye on a real line of both.
- **Match the structure.** Geometric Latin goes with Kufi or geometric Arabic sans; a
  book serif goes with Naskh; a humanist sans goes with an open Arabic sans.
- **Optical size.** For small sizes use a family that has an optical-size axis or a sturdier
  cut (Source Serif 4, Newsreader, DM Sans, Readex Pro); thin hairlines and tight Arabic joins
  fill in at small sizes. Use display cuts only large.
- **Line height.** Arabic needs more room for its marks above and below the line; give mixed
  text a line height of about 1.6 and do not squeeze it to suit the Latin.
- **Many Arabic families already contain Latin letters.** Use that Latin only for short
  inline words (a brand name in a sentence). For a Latin headline, still pair a proper Latin
  family.
- Always set right-to-left text with the right direction and language attributes.

## How to fetch

Ask for fonts in Decision 2 of the quick path, before you make any lockup.

1. Find candidates:
   `python3 <skill dir>/scripts/vst.py fonts find --script arabic` (also `--genre serif`, and
   so on). Each result lists the slug, scripts, genre, character, uses, pairs and `bytes`, the
   download size of the font files and the licence together.
2. Ask the client before downloading anything. Say which families, how big the download is,
   that the files come from the `google/fonts` repository, and that they are free under the
   OFL. `fonts fetch SLUG` without `--yes` refuses and prints exactly that, for example
   "Ask the client first: Cairo, 2 files (Cairo[slnt,wght].ttf, OFL.txt), 0.6 MB from
   github.com/google/fonts, free under the OFL-1.1; then pass --yes".
3. After a yes:
   `python3 <skill dir>/scripts/vst.py fonts fetch SLUG --role display --yes` (roles:
   `display`, `text`, `mono`). The fonts and `OFL.txt` are saved in `kit/type/SLUG/`, the family
   is recorded in `brand.json`, and a line is added to `records/assets-licences.md`.
   Without `--role` the files are only downloaded; run it again with `--role` once the client
   has chosen a direction (nothing downloads twice).
4. Make the files available to VectorCraft through its own font library, never your system's
   font folders, and tell the client so in plain words; the commands are in "Fonts in
   VectorCraft" in [identity.md](../desks/identity.md). Check the `warnings` of every
   `--outline-text` conversion: a missing or substituted font means stop and fix.
5. If typography is locked, unlock it first (`vst.py unlock typography`). A failed or
   tampered download leaves nothing behind.

Tested with Vistelier 0.4.0 and Python 3.14.4: `fonts find` and the refusal without `--yes`
(no download was made).

Variable font files (names like `Name[wght].ttf`) hold the whole weight range in one file.
Static families list one file per weight; only Regular and Bold are in the catalogue for
those, so say so if a client needs a Light or a Medium.

## The catalogue

Pinned commit: see `fonts.json`. Scripts: `latin` always includes basic Latin; `arabic` means
Arabic and basic Latin.

| Family | Slug | Scripts | Genre | Character |
| --- | --- | --- | --- | --- |
| Abril Fatface | `abril-fatface` | latin | display | Fat, dramatic Didone for big statements. |
| Almarai | `almarai` | arabic, latin | sans | Clean and rounded-edged, easy for web text. |
| Amiri | `amiri` | arabic, latin | naskh | Classical Naskh in the traditional book style. |
| Archivo Black | `archivo-black` | latin | display | Heavy grotesque with strong impact. |
| Aref Ruqaa | `aref-ruqaa` | arabic, latin | ruqaa | Handwritten Ruqaa, compact and expressive. |
| Baloo Bhaijaan 2 | `baloo-bhaijaan-2` | arabic, latin | display | Round, bubbly and friendly. |
| Bebas Neue | `bebas-neue` | latin | display | Tall, all-capital and loud; one weight only. |
| Cairo | `cairo` | arabic, latin | sans | Contemporary, clean and geometric Arabic with sharp joins. |
| Caveat | `caveat` | latin | script | Quick, informal handwriting. |
| Changa | `changa` | arabic, latin | sans | Compact and sporty, with a strong voice. |
| Cormorant Garamond | `cormorant-garamond` | latin | serif | Delicate, high-fashion Garamond for large sizes. |
| Crimson Pro | `crimson-pro` | latin | serif | Compact old-style serif, quiet and scholarly. |
| Dancing Script | `dancing-script` | latin | script | Lively connected script with a bouncy rhythm. |
| DM Sans | `dm-sans` | latin | sans | Low-contrast geometric shapes with a clean, modern feel. |
| DM Serif Display | `dm-serif-display` | latin | display | Sharp, high-contrast serif for headlines. |
| EB Garamond | `eb-garamond` | latin | serif | Classic, bookish and refined. |
| Figtree | `figtree` | latin | sans | Friendly, simple and approachable; easy at small sizes. |
| Fraunces | `fraunces` | latin | serif | Soft, wonky old-style with plenty of warmth. |
| IBM Plex Sans | `ibm-plex-sans` | latin | sans | Engineered and neutral with a hint of character. |
| IBM Plex Sans Arabic | `ibm-plex-sans-arabic` | arabic, latin | sans | Neutral, engineered Arabic that matches IBM Plex Sans. |
| JetBrains Mono | `jetbrains-mono` | latin | mono | Tall, clear coding face with a modern feel. |
| Lalezar | `lalezar` | arabic, latin | display | Chunky, playful display Arabic in one weight. |
| Libre Baskerville | `libre-baskerville` | latin | serif | Sturdy, traditional and formal. |
| Lora | `lora` | latin | serif | Warm, balanced book serif with brushed curves. |
| Manrope | `manrope` | latin | sans | Crisp, slightly technical and modern. |
| Newsreader | `newsreader` | latin | serif | Newspaper-style text serif with sharp detail. |
| Noto Naskh Arabic | `noto-naskh-arabic` | arabic, latin | naskh | Plain, dependable Naskh for long reading. |
| Outfit | `outfit` | latin | sans | Round geometric letters with an upbeat, youthful tone. |
| Playfair Display | `playfair-display` | latin | serif | High contrast and elegant; best large. |
| Plus Jakarta Sans | `plus-jakarta-sans` | latin | sans | Polished and confident with a slightly editorial edge. |
| Public Sans | `public-sans` | latin | sans | Plain, sturdy and trustworthy; made for public information. |
| Readex Pro | `readex-pro` | arabic, latin | sans | Open, very legible Arabic with adjustable width. |
| Reem Kufi | `reem-kufi` | arabic, latin | kufi | Geometric Kufi with a clean, modern look. |
| Source Sans 3 | `source-sans-3` | latin | sans | Calm, open and very readable; a quiet workhorse. |
| Source Serif 4 | `source-serif-4` | latin | serif | Clear, practical text serif that adapts to size. |
| Space Grotesk | `space-grotesk` | latin | sans | Quirky, techy letterforms with a distinct personality. |
| Space Mono | `space-mono` | latin | mono | Geometric typewriter-like mono with retro charm. |
| Syne | `syne` | latin | display | Artsy and unusual; wide bold weights stand out. |
| Tajawal | `tajawal` | arabic, latin | sans | Simple, light and modern; good for interfaces. |
| Work Sans | `work-sans` | latin | sans | Slightly wide and grounded, friendly without being soft. |

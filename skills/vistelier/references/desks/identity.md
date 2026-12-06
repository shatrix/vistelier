# Identity desk: three real directions, then one finished logo

Use after the brief ([strategy.md](strategy.md)). The client picks one direction out of three,
so the three must be different enough that choosing means something. Talk about looks in
everyday words: "this one is sturdy and quiet, this one is light and friendly".

## What a direction is

Each direction has five parts, all made, none only described:

1. **A mark**: the symbol, built with one method from [logo-methods.md](../library/logo-methods.md).
2. **A lockup**: the mark and the name. A smaller second line must read at 320 px (`kit check`).
3. **A main colour**; `vst.py palette` builds the rest (see [colour.md](../library/colour.md)).
4. **A font pairing** from `vst.py fonts find` (see [fonts.md](../library/fonts.md)). Write the
   names, colours and fonts with `vst.py directions plan` before drawing; its result is the one
   font question. On a yes, add the fonts to VectorCraft (below); on a no, stand-in fonts.
5. **A small applied sample**: `vst.py directions sample` puts the logo on a card, a browser
   tab, phone icons and the colours. Never build the sample page by hand.

## Make them differ

Change at least three of these four between any two directions:

- **Construction method**: for example wordmark with a modified letter, geometric symbol,
  abstract mark.
- **Type genre**: sans, serif, display, a kufi or naskh style for Arabic.
- **Colour temperature**: one warm, one cool, one neutral-with-a-single-accent.
- **Density**: airy and minimal, medium, rich with detail.

If you could describe two directions with the same sentence, rework one. Give each a short
plain name ("Sturdy", "Open", "Spark") in the plan and one line on why it fits the brief.

## Neighbours and conventions

Before showing a round of marks, run `vst.py neighbours <round> --mark work/<round>/a.svg` and
check that each mark stands apart. `--mark` needs the file's path from the project root or
from the workspace, as above; a bare `a.svg` is refused. With no client files, first draw 3 to 6 convention sketches
in `records/references/sketches/`, kept once for every round: simple and generic, no real
brand's name, letterform or colours, one line each in `records/references/sketches/notes.md`.
The steps are in
[journey.md](../method/journey.md).

## Banned defaults

Unless the brief gives a reason, written in the decision log, do not use:

- the purple-blue tech gradient
- Inter, Poppins or Montserrat as the automatic choice
- cream and terracotta with a serif display face (the current "AI default" look)
- glassmorphism
- the literal object as logo (a cart for shopping, a cloud for cloud)
- a hidden letter in a circle
- generic SaaS dashboard heroes
- stock-looking 3D blobs

## The five tests

Apply every one to every direction before showing it. The full wording is in
[critique.md](../quality/critique.md).

- **Swap test**: put a competitor's name on it. If it still fits, it is too generic.
- **Squint and small test**: at 16 px and blurred, is it still recognisable?
- **Read-fresh test**: what does a stranger see first? If it is an unintended object, rework.
- **Neighbour test**: set it among the neighbours page (the client's files or your convention
  sketches). Does it stand apart?
- **Story test**: can the client say in one sentence why this shape is theirs?

## Building in VectorCraft

Draw marks and lockups as plain vector shapes, one file per variant, saved under `kit/logo/`.

1. Build the shapes. Use solid fills; avoid effects the export cannot keep.
2. **Fonts, before any lockup** (best before the directions). Ask first: the families, their
   download size (`bytes` in `vst.py fonts find`), that they come from the `google/fonts`
   repository and that they are free under the OFL. After a yes, `vst.py fonts fetch SLUG --yes`
   (with `--role display` or `--role text` once the direction is chosen). Then make the files
   available to VectorCraft (below) and set the name in the chosen font.
3. **Outline all text** before the file is used for delivery:
   `vectorcraft-cli convert IN.svg OUT.svg --outline-text`
   (tested with vectorcraft-cli 0.24.1 from the artcraft kit; it prints one JSON line and
   writes outlined paths). Read its `warnings`: an entry such as "fonts that aren't available
   were written in the fallback font" means the lockup is drawn in the wrong font. Stop, make
   the font available, and convert again. Then check that no `<text>` is left.
4. Keep the outlined file as the one the brand uses; keep the editable source beside it.

### Fonts in VectorCraft

VectorCraft draws only fonts it can find. Add the fetched files to **VectorCraft's own font
library** (a folder VectorCraft keeps next to its preferences; the app and `vectorcraft-cli`
both read it) with its `text.findFontFiles` and `text.addFontFiles` commands. Never copy fonts
into `~/.fonts`, `~/.local/share/fonts` or a system folder. Tell the client in plain words: "I
am adding the fonts to VectorCraft's own font library so it can draw your name; nothing goes
into your system's font folders."

The search runs in the background, so the commands file asks for its state until done, then
adds the files (one `run`, from the project root; names from `brand.json` or `kit/type/SLUG/`).
Name **every style** in the search (a family alone finds only Regular, and the add refuses the
Bold), and list each file in the add:

```
F="$PWD/brand/kit/type/example-sans"
python3 -c '
import json, sys
folder = sys.argv[1]
def cmd(command, **params):
    print(json.dumps({"command": command, "params": params}))
fam = "Example Sans"
cmd("text.findFontFiles", folder=folder, fonts=[{"family": fam, "style": "Regular"},
                                                 {"family": fam, "style": "Bold"}])
for _ in range(200):
    cmd("text.findFontFiles")
cmd("text.addFontFiles", files=[folder + "/ExampleSans-" + s + ".ttf" for s in ("Regular", "Bold")])
' "$F" > brand/work/vectorcraft-fonts.jsonl
vectorcraft-cli run --commands brand/work/vectorcraft-fonts.jsonl | tail -n 2
vectorcraft-cli run --cmd text.fontList --params '{"family": "Example Sans"}'
```

The search's last line must say `"state":"done"` and list one entry per style, each with its
files; the add's result lists them under `copied` or `kept` (already there). `text.fontList`
then lists the family's styles; "is not available" means the add did not work. Tested in both
pilots with vectorcraft-cli 0.24.1 and dash 0.5.12; python3 (3.14.4) writes the lines with
`json.dumps`, so a path with a quote or a backslash still gives valid lines.

Run `vst.py sheet <round>` and look at the contact sheet: sizes from 16 px to large, on light
and dark, and in one colour. A mark on its own tile is a solid shape in one colour: give it a
knockout variant, `mark-mono`. `sheet --brand` and the guidelines warn when the mark's outer
shape is exactly the `background` or `dark-background` colour (its edge disappears there).
Run the checks in [journey.md](../method/journey.md) before the client sees anything.

## Variants the export needs

Register each in `brand.json` under `logo.variants` with its `svg` path inside the workspace.
Use `vst.py brand logo add NAME --svg PATH` (repeat for each); it checks the path and writes the
file safely.

| Name | Required | What it is |
|---|---|---|
| `mark` | yes | the symbol alone, on the light background |
| `lockup` | yes | mark and name together, for light backgrounds |
| `lockup-inverse` | yes | the same for dark backgrounds |
| `icon` | optional | a version of the mark drawn for tiny, padded squares (app icon) |
| `lockup-ar` | optional | the Arabic or bilingual lockup, light backgrounds |
| `lockup-ar-inverse` | optional | the Arabic or bilingual lockup, dark backgrounds |
| `tagline` | optional | the outlined tagline; accepted in `brand.json` but not yet used in any layout |
| `mark-mono` | optional | the mark in one colour, as a knockout; any name ending in `-mono` is a one-colour variant, shown on the light background only |

`vst.py export launch` refuses if a required variant is missing, and its logo filter rejects
anything with live text, images, scripts or style elements. Plain shapes and gradients are
fine. See [launch.md](launch.md).

## Bilingual lockups (Arabic and Latin)

- Make two forms: **stacked** (one script above the other, centred) and **side by side**
  (separated by a thin rule or a gap). The client decides which goes in `lockup-ar`.
- The launch export stacks `lockup-ar` under `lockup` only when the identity has an Arabic
  spelling: set `identity.spelling` (or `identity.name`) in `brand.json` to the Arabic name the
  client confirmed. A `lockup-ar` for a Latin-only name stays in `kit/logo/`; the export does not copy it and the
  layouts use `lockup` alone.
- Match **weight** and **optical size**: Arabic letters need to look as heavy and as tall as
  the Latin ones, which often means setting the Arabic about 10 to 15 per cent larger.
  Compare the Arabic body height to the Latin x-height, not to the capitals.
- Align on a shared baseline for side by side; keep the same clear space for both scripts.
- Use an Arabic family from the catalogue (`vst.py fonts find --script arabic`).
- **The client confirms any Arabic text.** You may suggest a transliteration, but never use
  one they have not confirmed.
- Look at the render by eye: letter joining and dots are not checked by any script.

## Clear space and smallest size

Before the kit is shown, fill in `brand.json`:

- `logo.clear_space`: a rule the client can follow, such as "the height of the first letter on
  every side".
- `logo.min_size_px`: the smallest width in pixels at which the lockup still reads. Choose it
  from the contact sheet, not from a guess.

Use `vst.py brand logo rules --clear-space "..." --min-size 16`, and set the type scale and
voice with `vst.py brand type-scale` and `vst.py brand voice`. `vst.py brand check` names what
is still empty.

## Showing the three

One board round with the three directions side by side, one sentence each, your pick and why.
Ask one question: which one feels most like them? Record the answer and continue with
refinement only for the chosen direction. Example (tested with Vistelier 0.4.0, Python 3.14):

```
vst.py decide --gate directions --chosen Sturdy --shown Sturdy,Open,Spark \
  --why "fits the plain, trusted tone in the brief" --said "I like Sturdy, a bit warmer" \
  --rejected-json '[{"option": "Open", "why": "too light"}, {"option": "Spark", "why": "too playful"}]'
```

## Locking the logo

Nothing is locked at the logo gate, and nothing is locked before the client says yes to the
whole kit. Until then, show the launch files as a draft (`vst.py export launch --draft`) and the
brand sheet (`vst.py sheet ROUND --brand`); a "no" needs no unlock. When the client approves,
`vst.py kit approve --said "<their words>"` runs the approval checks, locks, launch export and
guidelines in the right order; the full order is in [quick-path.md](../method/quick-path.md), Decision 3.

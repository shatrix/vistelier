# Pipelines: the build-script pattern and cross-app workflows

## The build-script pattern (use it for anything you may need to rebuild)

Deliverables change: wording, colours, sizes, a new format. Build them from a script so a change is
an edit plus a rerun, never manual rework.

1. **Generate the input** in code: SVG geometry, a JSON/JSONL list of app commands, text content,
   MIDI notes. Keep design decisions (colours, sizes, copy, timings) as named constants at the top.
2. **Write the steps to a file** next to the native output (`X.steps.json`, `X.script.json`,
   `X.cmds.txt`) and run the CLI on it. Keeping the step file makes the build inspectable.
3. **Fail loudly**: check the exit code, parse the JSON result lines for errors, and check the
   output exists. Stop on overset text, missing fonts, missing media.
4. **Save the native file and the deliveries**: the `.figcraft`/`.designcraft`/`.ecproj`/… plus
   the PNG/PDF/MP4/… exports.
5. **Render previews** for review (PNG pages, frames, contact sheets) into a QA folder.
6. **Keep it deterministic**: fixed random seeds, no timestamps in names. PNG and SVG outputs are
   then byte-identical between runs; PDFs and native files embed timestamps (don't treat those as
   changes).
7. **Cache slow steps**: skip a 3D model rebuild when its script is unchanged; render quick previews
   before finals.

`scripts/artcraft_helpers.py` has small helpers for this: run a CLI with error detection, write
step files, build SVG documents, outline text, join previews into a sheet, and measure audio.

```python
import sys; sys.path.insert(0, "path/to/skills/artcraft/scripts")
from artcraft_helpers import run_cli, write_json, svg_doc

steps = [{"command": "frame.create", "params": {"x": 0, "y": 0, "width": 1200, "height": 627,
          "name": "og-image", "props": {"fill": "#333333", "clip": True}}}]
write_json("build/og.script.json", steps)
run_cli(["figcraft-cli", "run", "build/og.script.json", "--out", "src/og.figcraft"])
run_cli(["figcraft-cli", "export", "src/og.figcraft", "-o", "out", "--format", "png"])
```

## Organising a project (suggested, adapt to the host project)

```
src/        native editable files (.vectorcraft, .figcraft, .designcraft, .deckcraft, .ecproj, .scraft, .sc, .tcraft…)
out/        delivery files (PNG, SVG, PDF, PPTX, DOCX, MP4, WAV…)
qa/         previews, contact sheets, review options (often not committed)
scripts/    the build scripts; one entry script that rebuilds everything
```

Version files instead of overwriting approved work (`name-v01`, `v02`…). When the user narrows a
choice, remove the rejected options from review sheets.

## Workflow: logo or mark → every use

1. Geometry as exact SVG from code (a fixed unit box), colours as constants.
2. `vectorcraft-cli convert mark.svg mark.vectorcraft` (native), then
   `convert … --outline-text` to SVG, `--scale N` to PNG, and PDF.
3. Lockups (symbol + wordmark) composed in SVG with transforms; outline the text.
4. Check 48/32/16 px renders, one-colour and dark/light versions.
5. Place the PDF/SVG in layouts: `file.place` (DesignCraft), `file.import` (FigCraft),
   `insert.picture` with a PNG (DeckCraft), picture insert (WordCraft).

## Workflow: print piece (flyer, brochure, poster)

1. Illustrations and photos prepared first (FigCraft/VectorCraft/PhotoCraft), exported at the final
   size (2× for print-quality raster).
2. DesignCraft script: document, swatches, paragraph styles, frames, placed images, text; fail on
   overset.
3. Export a screen PDF (tagged, title, language) and a print PDF (`bleed: true, marks: {crop:
   true}`); PNG pages for review.
4. PdfCraft: `info`, `text`, `check`, title/language fixes; `designcraft-cli validate-pdf` for
   print standards once colours are CMYK.

## Workflow: slide deck

1. Background art at 1920 × 1080 in FigCraft (title, section, content variants).
2. DeckCraft command file: theme colours and fonts, `design.background {picture}`, text boxes,
   shapes, pictures; footers.
3. `convert` to PPTX and PDF, `render --all` to PNGs; look at every slide.

## Workflow: social and web graphics

FigCraft, one top-level frame per format (1080 × 1350 feed, 1080 × 1080, 1200 × 627 link preview,
1584 × 396 banner…), `export --format png [--scale 2]`. Keep text inside the platform's safe areas;
check at phone size.

## Workflow: motion graphics with sound (explainer, animated logo)

1. Static art (backgrounds) as PNG from FigCraft; every moving part as an SVG the size of the comp;
   text outlined by VectorCraft.
2. EffectCraft steps: paste SVGs, expressions for motion (shared timing constants), effects, mattes.
3. Music and sound design in SoundCraft, timed to the same constants (one story beat per bar);
   master to −16 LUFS.
4. Import the WAV into the comp (`mediaBrowser.import {paths, addToComp: true, time: 0}`) and render
   `--format h264 --audio on`; other aspect ratios from the same script with a layout table.
5. Review: frames at key moments as a sheet, the encoded MP4 decoded for timing checks, posters and
   thumbnails as stills.

## Workflow: 3D product shot or scene

1. SolidCraft script: bodies with distinct colours (one material each), rotate −90° about X,
   export OBJ; save `.sc`.
2. TextureCraft batch: materials per texture set (by index), decals for logos and prints, a camera,
   environment light (built-in or your HDR sky); save `.tcraft`.
3. Quick preview render (small, 16–48 samples), tune the sun direction and camera, then the final
   (`--samples 256 --bounces 8 --cpu`) in the background.
4. Watch mesh size (big curved primitives make huge `.tcraft` files) and the camera's minimum
   distance (keep the scene compact).

## Workflow: documents and PDFs

1. WordCraft script: styles, header/footer, content, save DOCX and PDF together.
2. PdfCraft: combine, metadata, `check`; render pages for a look.
3. Spreadsheets in GridCraft; export a PDF or CSV and place or attach it.

## Workflow: audio deliverables

SoundCraft session → bounce → master (−16 LUFS, ≤ −1 dBTP) → WAV; MP3 via FilmCraft
(`file.import` → `file.newSequenceFromClip {items: [1]}` → `file.exportMedia {format: "mp3"}`).

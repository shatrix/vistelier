# FigCraft (`figcraft-cli`): UI design, social images, banners, screen layouts

**Status:** field-tested (0.18.1) for social images, banners, mockups, brand sheets, illustrations
and video background art. Native file: `.figcraft`. Opens Penpot, Figma `.fig` (best effort),
Sketch, SVG and images. Exports PNG, JPG, WEBP, SVG, PDF.

## Entry points

```sh
figcraft-cli run script.json --out design.figcraft      # one JSON result line per step
figcraft-cli export design.figcraft -o OUTDIR [--format png|jpg|svg|pdf] [--scale N]
figcraft-cli render design.figcraft out.png             # the whole page with its background
figcraft-cli info design.figcraft
figcraft-cli commands
figcraft-cli --no-system-fonts …                        # identical text layout on every machine
```

A script is a JSON list of `{"command": ID, "params": {...}}`.

## Working recipe

```json
[
 {"command": "frame.create", "params": {"x": 0, "y": 0, "width": 1080, "height": 1350,
   "name": "post-1", "props": {"fill": "#333333", "clip": true}}},
 {"command": "shape.rectangle", "params": {"x": 80, "y": 80, "width": 64, "height": 6, "parent": 2,
   "name": "accent", "props": {"fill": "#0066CC"}}},
 {"command": "text.create", "params": {"text": "Headline", "x": 80, "y": 120, "parent": 2,
   "width": 900, "props": {"fontFamily": "Noto Sans", "fontStyle": "Black", "fontSize": 80,
   "fill": "#FFFFFF", "lineHeight": "104%"}}},
 {"command": "image.place", "params": {"path": "/abs/photo.png", "x": 0, "y": 600,
   "width": 1080, "height": 750, "parent": 2, "mode": "fill"}}
]
```

Tested as written (with a real image path). Then `figcraft-cli export design.figcraft -o out/ --format png` writes **one PNG per top-level
frame, named after the frame**. Use `--scale 2` for retina or print-ish output, `--format pdf` for a
PDF per frame (combine them with PdfCraft).

Other useful commands: `node.create {type: "ellipse"|"vector", path, …}` for ellipses and SVG-path
vectors (`props: {strokes: [colour], strokeWeight, dashes: [a, b], fill: "none"}`),
`effect.add {type: "dropShadow"|"layerBlur", effect: {…}}`, `file.import {path}` for an SVG.

## Gotchas

- **A script can't reference ids returned by earlier steps**, but ids are sequential in a fresh
  document (the first frame is 2). Create all top-level frames first, then pass their ids as
  `parent`.
- Commands without `ids` act on the selection, and every create selects its result. So
  `file.import {path}` → `node.reparent {parent}` → `node.set {x, y, name}` places an imported SVG.
- **Don't resize an imported SVG frame**: it crops instead of scaling. Generate the SVG at its final
  pixel size.
- `effect.add` needs the full effect object: `{type, color, offset: [x, y], radius, spread}`; soft
  glow = an ellipse + `{type: "layerBlur", effect: {type: "layerBlur", radius}}`.
- Set `props: {clip: true}` on top-level frames so oversize decoration is cropped at the frame edge.
- **`lineHeight` must be a percentage string** (`"105%"`); a bare number is read as pixels and the
  lines pile on top of each other.
- `fontStyle` is matched ignoring case and spaces (`SemiBold` = `Semibold` = `Semi Bold`), but **a
  style the family doesn't have falls back to Regular silently** (exit 0, no warning). Take style
  names from `fc-list : family style` and check the weight in a render.
- Export writes into the folder you give; export to a temporary folder and move the files when you
  need exact names.

## Verify

- Look at every exported PNG at 100 %. Check text wrapping (FigCraft wraps to `width`), spacing,
  that nothing is cropped by `clip`, and spelling.
- For many frames, build a contact sheet (`scripts/contact-sheet.sh`).

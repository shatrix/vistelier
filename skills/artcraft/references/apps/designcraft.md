# DesignCraft (`designcraft-cli`): print layout and publishing

**Status:** field-tested (0.20.1) for an A4 one-pager, an 8-page brochure (screen and print PDF with
bleed and crop marks) and a large-format roll-up banner. Native file: `.designcraft`. Exports PDF
(tagged, PDF/X), PNG.

## Entry points

```sh
designcraft-cli script FILE|- [--in FILE] --save X.designcraft --export X.png [--keep-going]
designcraft-cli run --in X.designcraft [--cmd ID=JSON]... --scale 1.5 --all-pages DIR   # page PNGs
designcraft-cli commands [FILTER]  ·  designcraft-cli describe COMMAND
designcraft-cli validate-pdf FILE.pdf [--standard x4|x1a]
designcraft-cli mcp [--automation-read-root DIR]... [--automation-write-root DIR]...
```

A script has **one `command.id {json}` per line**. `"$N.id"` and `"$N.story"` refer to the result of
step N (0-based), so a frame can be addressed right after it is created.

## Working recipe (A4, points)

```
file.new {"preset": "A4", "units": "points", "margins": 0, "facingPages": false, "primaryTextFrame": false}
swatch.create {"name": "Primary", "color": "#333333"}
style.paragraph.create {"name": "H1", "chars": {"fontFamily": "Noto Sans", "fontStyle": "Black", "size": 34, "fill": "Primary", "leading": {"kind": "points", "value": 36}}}
frame.create {"rect": [0, 0, 595.28, 180], "shape": "rectangle", "content": "graphic"}
object.fill {"swatch": "Primary"}
object.stroke {"swatch": "[None]"}
frame.create {"rect": [48, 220, 547, 300], "content": "text", "text": "Headline\nBody text"}
text.select {"story": "$6.story", "anchor": 0, "focus": 8}
style.paragraph.apply {"name": "H1", "clearOverrides": true}
file.exportPdf {"path": "out/flyer.pdf", "title": "Flyer", "author": "Studio", "tagged": true}
document.inspect {}
```

Tested as written: it saves the native file, a tagged PDF and a PNG. `$6.story` is the story of
step 6 (the text frame; steps count from 0). Text without a paragraph style falls back to the
default serif, so create and apply a body style too.

- Text: `"\n"` is a new paragraph, `"\u2028"` a line break inside one.
- **`text.select` offsets are UTF-8 byte offsets**, not characters. Compute them from
  `s.encode("utf-8")` when the text has non-ASCII characters (·, –, é…).
- Images: create a graphic frame, then `file.place {path, frame}` → `object.fit {mode:
  "fillProportionally"}` → `transform.set {content: true, bounds}` to crop. A vector logo:
  `file.place {path: "logo.pdf", x, y, width}`.
- Hanging bullets: paragraph `leftIndent: 10, firstLineIndent: -10` and text written as `"–\tItem"`.
- Custom sizes: `file.new {units: "points", width, height}` (a 850 × 2000 mm roll-up works).

## Multi-page and print

- `file.new {pages: 8, facingPages: false, bleed: 8.504}` gives one spread per page; pass
  `spread: <page index>` to `frame.create`, `line.create` and `file.place`.
- Print PDF: `file.exportPdf {path, bleed: true, marks: {crop: true}}`.
- `standard: "x4"` with RGB colours only warns ("RGB needs an ICC profile"): export without a
  standard until the job has CMYK values, then check with `validate-pdf`.
- Page PNGs: `designcraft-cli run --in X.designcraft --scale 1.5 --all-pages DIR` writes
  `page-001.png` …

## Gotchas

- **Overset text is dropped silently from the export.** Run `document.inspect` last and fail the
  build if any `stories[].overset` is true; fix by enlarging the frame or shortening the copy.
- New rectangles get a 1 pt black stroke by default: set `object.stroke {swatch: "[None]"}`.
- Colours are swatches: `swatch.create {name, color}`, then refer to them by name.
- Relative paths resolve against the working directory.
- The PDF and the `.designcraft` differ between runs (timestamps); the PNG is byte-identical.
- Tracked (letter-spaced) text extracts from the PDF as spaced letters (`E X A M P L E`); harmless.

## Verify

- Look at every page PNG; check overset (above), margins, image crops, spelling.
- `pdfcraft-cli info out.pdf` (page count, size, title, tagged), `pdfcraft-cli text out.pdf`,
  `designcraft-cli validate-pdf out.pdf` for print standards.

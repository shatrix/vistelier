# VectorCraft (`vectorcraft-cli`): vector artwork, logos, icons, diagrams

**Status:** field-tested (0.24.1) for logo systems, icons and outlined SVG/PNG/PDF deliveries.
Native file: `.vectorcraft`. Opens SVG, PDF, AI/EPS (best effort) and more. Exports SVG, PDF, PNG,
EPS/AI.

## Entry points

```sh
vectorcraft-cli convert IN OUT [--scale N] [--ppi N] [--outline-text] [--artboard I]
vectorcraft-cli run [--in FILE] [--cmd ID [--params JSON] | --commands FILE|-]... [--export FILE]...
vectorcraft-cli info FILE            # objects, fonts and how they resolved
vectorcraft-cli commands             # big list: always filter it
vectorcraft-cli mcp --headless [--automation-read-root DIR --automation-write-root DIR]
```

## Working recipe: precise artwork from code

The most reliable way to make exact artwork (logos, icons, diagrams, geometric marks) is to **write
the geometry as SVG from a script** (exact coordinates, arcs, polygons), then let VectorCraft make
the native file and the deliveries:

```sh
vectorcraft-cli convert mark.svg mark.vectorcraft                         # native, editable source
vectorcraft-cli convert mark.vectorcraft mark.svg --outline-text          # delivery SVG, no fonts needed
vectorcraft-cli convert mark.vectorcraft mark.png --scale 2               # raster at 2×
vectorcraft-cli convert mark.vectorcraft mark.pdf
```

A whole set of lockups and colourways rebuilds in seconds this way. Draw in a fixed unit box (for
example 100 × 100) and scale with a `transform` when composing lockups.

## Clean-up for final art (`run`)

Merge each colour into one shape and outline text before delivery:

1. `document.inspect {"kind": "Type"}` to get the text object ids.
2. `select.color {stroke}` → `object.path.outlineStroke` → `select.color {fill}` →
   `object.pathfinder.unite`. `select.color` also catches text of that colour, so toggle the text
   ids out first (`select.toggle`), then `select.set` them and `type.createOutlines`.
3. `--export` takes `.vectorcraft`, `.svg`, `.pdf` and `.png` in the same run.

`object.pathfinder.minusFront` exists for boolean knock-outs.

## Gotchas

- **Font names must match fontconfig exactly.** `font-family="Noto Sans"` + `font-weight="900"`
  resolves to Noto Sans Black. Some families resolve to an unexpected optical size (e.g. `EB Garamond` picks the
  08 cut, with a warning; `EB Garamond 12` is the one you want). `vectorcraft-cli info FILE`
  shows how each font resolved.
- SVG `font-weight`, `<tspan>` weight changes, `letter-spacing` and `text-anchor` are honoured on
  import.
- **Real cut-outs, not paint.** A gap or knock-out must be geometry (clip the polygon, or
  pathfinder), never a shape painted in the background colour, or one-colour and dark versions
  break. Without a geometry library, clip polygons against curves yourself (Sutherland–Hodgman with
  the curve sampled).
- Crescents and swooshes: build them from two circular arcs through shared tips. Offsetting a centre
  line vertically gives hooked tips and wavy edges.
- `mcp` without flags tries a running app on 127.0.0.1:7979 first; pass `--headless` for a
  predictable server.
- The command list is huge (14 000+ lines): `vectorcraft-cli commands | grep -i pathfinder`.

## Verify

- Render PNGs at the real use sizes (for icons also 48, 32 and 16 px) and look at them, on light and
  dark backgrounds and in one colour.
- `vectorcraft-cli info out.svg` (fonts, object counts); an outlined SVG must contain no `<text>`.
- Check spelling in the rendered PNG, not in the source.

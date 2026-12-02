# CADCraft (`cadcraft-cli`): measured 2D drawings, DXF/DWG, plotting

**Status:** smoke-tested (0.20.1): a line in a new metric drawing exported to SVG, a sample drawing
written as DXF and converted to PNG, all as written. Not yet used for a full deliverable. Files:
DXF, DWG, DWT; exports SVG, PNG, PDF. For 3D parts use SolidCraft.

## Entry points

```sh
cadcraft-cli run [FILE…] [--metric | --sample] [--cmd 'ID {json}']… [--script-file F.scr] [--save OUT] [--export OUT.svg|png|pdf]
cadcraft-cli convert in.dxf out.pdf|out.png|out.svg|out.dwg
cadcraft-cli info drawing.dxf
cadcraft-cli sample bracket|floorplan out.dxf
cadcraft-cli commands                      # JSON list with params
```

## Working recipe (tested as written)

```sh
cadcraft-cli run --metric --cmd 'line {"points":[[0,0],[100,50]]}' --export line.svg
cadcraft-cli sample bracket b.dxf && cadcraft-cli convert b.dxf b.png
```

- **The `--cmd` form is `ID {json}` with a space**, not `ID={json}` as in most other CLIs.
- Command ids are the AutoCAD-style names (with aliases): `line {points, closed}`,
  `circle {center, radius}`, `text {at, text, height, justify}`, `dimlinear`, `pline`, `xline`…
  `cadcraft-cli commands` lists 450+ with their parameters.
- An image `--export` shows model space: the current view if the steps changed it, otherwise the
  drawing extents (PNG 2400 × 1600 by default).
- Drawings start imperial unless `--metric`.

## Verify

`info` (units, entity counts, layers) and a PNG or PDF export you look at.

# EffectCraft (`effectcraft-cli`): motion graphics, animated logos, explainers, compositing

**Status:** field-tested (0.24.1) for an animated logo in eight delivery formats (MP4 1080p/4K,
light, square, vertical, transparent WebM and ProRes, GIF, Lottie), a seamless website loop and a
15-second explainer with a soundtrack in three aspect ratios. Native file: `.ecproj` (JSON text).
After Effects-style model: compositions, layers, properties, expressions.

## Entry points

```sh
effectcraft-cli run --commands steps.json --save-as X.ecproj        # new project from steps
effectcraft-cli --project X.ecproj run --commands more.json --save  # edit an existing one
effectcraft-cli render --project X.ecproj --comp C --out f.mp4 --format h264 --audio on
effectcraft-cli render-frame --project X.ecproj --comp C --time 1.5 --scale 0.5 --out f.png
effectcraft-cli props COMP LAYER --flat --project X.ecproj         # property paths of a layer
effectcraft-cli commands --filter TEXT
effectcraft-cli script file.jsx X.ecproj                           # AE-style JavaScript
```

Steps are a JSON array of `{"command": ID, "params": {...}}` (or JSON Lines).

## Working recipe (tested as written)

```json
[
 {"command": "file.newProject"},
 {"command": "comp.new", "params": {"name": "main", "width": 1280, "height": 720, "frameRate": 30, "duration": 3, "background": "#333333"}},
 {"command": "edit.pasteSvg", "params": {"name": "dot", "svg": "<svg xmlns='http://www.w3.org/2000/svg' width='1280' height='720'><circle cx='640' cy='360' r='40' fill='#0066CC'/></svg>"}},
 {"command": "edit.pasteSvg", "params": {"name": "line", "svg": "<svg xmlns='http://www.w3.org/2000/svg' width='1280' height='720'><path d='M100 600 Q640 100 1180 600' fill='none' stroke='#FFFFFF' stroke-width='6' stroke-linecap='round'/></svg>"}},
 {"command": "layer.addShapeItem", "params": {"layer": "line", "kind": "trim"}},
 {"command": "prop.setExpression", "params": {"layer": "line", "path": "contents/trim/end", "expression": "ease(time, 0.2, 2.0, 0, 100)"}},
 {"command": "prop.setExpression", "params": {"layer": "dot", "path": "transform/position", "expression": "[640 + linear(time, 0, 3, -400, 400), 360, 0]"}},
 {"command": "prop.setExpression", "params": {"layer": "dot", "path": "transform/opacity", "expression": "easeOut(time, 0, 0.5, 0, 100)"}}
]
```

## How layers and coordinates work

- **`edit.pasteSvg {svg, name}` keeps the SVG's coordinates as comp coordinates**, and the layer's
  anchor and position sit at the comp centre. So:
  - make every SVG the size of the comp and draw at final positions; pieces of a logo pasted from
    full-size SVGs line up exactly;
  - `transform/position = [cx + dx, cy + dy, 0]` moves a layer by (dx, dy);
  - `transform/scale` pivots about the comp centre, so draw anything that scales, spins or follows
    a path **centred on the comp centre**, then set an absolute position `[x, y, 0]`.
- Property paths: `transform/position` (3D: `[x, y, 0]`), `transform/opacity`, `transform/scale`
  (`[s, s, 100]`), `transform/anchor`, `contents/trim/start|end` (after `layer.addShapeItem {kind:
  "trim"}`), dashes `contents/group/contents/stroke/dashes/offset`, effects `effects/#1/blurriness`
  (Gaussian Blur) and `effects/#1/radius` (Fast Box Blur). Look them up with `props … --flat`.
- SVG `stroke-dasharray` imports as dashes. Text: convert SVG `<text>` to outlines first
  (`vectorcraft-cli convert in.svg out.svg --outline-text`); it is more predictable than text layers.
- Effects: `effect.apply {effect: "Gaussian Blur", layers: [name]}`, then `prop.set {layer, path:
  "effects/#1/blurriness", value}`.
- Mattes: one matte layer can drive several layers: `layer.setTrackMatte {layer, matte, kind:
  alpha|alphaInverted}`.
- Footage, images, audio: `mediaBrowser.import {paths, addToComp: true, time: 0}`.
- A solid or dim layer: `layer.newShape {kind: "rect", name, size: [w, h], fill, position: [cx, cy]}`.

## Expressions (After Effects style)

- `ease`, `easeIn`, `easeOut`, `linear` exist; **`easeInOut` does not**, and a failing expression
  fails silently: the property just keeps its static value. Check a frame after adding expressions.
- Expressions can hold `var` statements and arrays. To move an object along a curve, sample the
  curve at **equal arc length** into `var P = [[x, y], …]` and interpolate; then it stays in step
  with a trim path on the same curve (trim percentages are by length).
- When something else (a sound cue, another layer) must know the exact timing, write the easing
  yourself (`1 - Math.pow(1 - linear(time, t0, t1, 0, 1), 3)`) instead of relying on `easeOut`'s
  undocumented curve.
- Give every layer a **unique name**: expressions and commands address layers by name.
- A whole-scene fade is simplest as a shared factor in each layer's opacity expression.

## Rendering and delivery formats

```sh
render … --format h264 --audio on                          # MP4 + AAC
render … --format webm --channels rgba                     # VP9 with alpha (not in Safari)
render … --format prores --prores 4444 --channels rgba     # editing master with alpha
render … --format gif --resolution half --fps 15           # small GIF
```

- **Lottie:** bake expressions first (`prop.convertExpressionToKeyframes {layer, path}`), avoid blur
  effects (web players don't support them), then `file.exportLottie {comp, path, textAsShapes:
  true}`. Verify by `file.importLottie` into a new project and rendering frames.
- **Seamless loops:** make every animated value periodic in the comp length (drift exactly one grid
  cell, dash offset a whole number of dash periods) and keep one-off events inside the loop. Check
  lossless `render-frame` PNGs: the last→first difference should equal a normal frame step.
- **Thumbnail:** make the first frame meaningful (title and logo visible at t = 0); feeds use it.
- Speed: ~450 frames of 1080 × 1350 with a few blurs render in about 10 s; a preview frame takes
  ~0.1 s, so iterate on frames, not full renders.

## Verify

- `render-frame` at every key moment, join them into a sheet (`scripts/contact-sheet.sh`), look.
- `ffprobe` the MP4 (size, fps, duration, audio stream), or `ffmpeg -i f.mp4 -vf fps=2 frames/%03d.png`
  for a full contact sheet of the real encode.
- Check sound sync on the decoded audio (see `verification.md`).

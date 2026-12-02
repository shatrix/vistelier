# SolidCraft (`solidcraft-cli`): parametric 3D CAD, product models, scene geometry

**Status:** field-tested (0.44.1) for stylised product models, buildings and full 3D scenes
(exported to OBJ and rendered in TextureCraft), including extruded 3D logos and text. Native file:
`.sc`. Imports STEP. Exports STEP, STL, OBJ, 3MF, GLB and PNG snapshots. Units are millimetres and
degrees; **Z is up**.

## Entry points

```sh
solidcraft-cli run script.json --save design.sc [--out part.step] [--out part.stl] [--quality standard|fine|finest]
solidcraft-cli eval design.sc                       # measurements (volume, bounding box) as JSON
solidcraft-cli snapshot design.sc --out shot.png --view iso [--width W --height H]
solidcraft-cli script design.sc --out script.json   # turn a design back into a script
solidcraft-cli commands  ·  solidcraft-cli exec ID '{json}'
solidcraft-cli mcp [--headless] [--allow-path DIR]  # see also: mcp setup --client claude-code|opencode|cursor
```

A script is `{"commands": [{"command": ID, "params": {...}}]}`.

## Working recipe (tested as written): model → OBJ for rendering

```json
{"commands": [
 {"command": "solid.box", "params": {"length": 200, "width": 120, "height": 60, "corner": [-100, -60, 0], "body_name": "Base"}},
 {"command": "solid.cylinder", "params": {"radius": 30, "height": 80, "base": [0, 0, 60], "axis": "Z", "body_name": "Post"}},
 {"command": "solid.move", "params": {"bodies": ["Base", "Post"], "axis": [1, 0, 0], "angle": "-90 deg", "origin": [0, 0, 0]}},
 {"command": "appearance.assign", "params": {"bodies": ["Base"], "color": "#808080"}},
 {"command": "appearance.assign", "params": {"bodies": ["Post"], "color": "#a04040"}},
 {"command": "file.export_obj", "params": {"path": "part.obj", "quality": "standard"}}
]}
```

```sh
solidcraft-cli run part.json --save part.sc
```

- **Rotate −90° about X before exporting OBJ for TextureCraft** (SolidCraft is Z-up, TextureCraft
  Y-up): a model point (x, y, z) becomes (x, z, −y).
- **Give every body its own colour**: each becomes its own OBJ material, which TextureCraft turns
  into its own texture set at full resolution. GLB is Y-up but merges everything into one material.
- `--save` writes the native `.sc`; keep it with the OBJ.

## Modelling notes

- Primitives: `solid.box {length, width, height, corner, body_name}`, `solid.cylinder {radius,
  height, base, axis}`, `solid.sphere {radius, center}`. `operation: "join"|"cut"|"intersect"` plus
  `targets: [body]` combines with an existing body instead of making a new one.
- Fillet: `solid.fillet {body, edges: [[x, y, z], …], radius}` (edges are picked by a point on them).
- Sketch + extrude: `sketch.create {plane: {origin, x_dir, y_dir}}` → `sketch.line {points,
  closed: true}` … → `sketch.finish` → `solid.extrude {distance, profiles: "all", operation: "new",
  body_name}`. `operation` is `new|join|cut|intersect` (not "new_body"). `sketch.line` refuses
  zero-length edges: dedupe points after rounding.
- Text: `sketch.text {text, at, height: cap height, font: "Noto Sans Black"}` extrudes **one body per
  letter** (`Name`, `Name (2)`, …): join them with `solid.combine {target, tools, operation: "join"}`.
- Wires and meshes (fences, grilles): one sketch of many lines + `solid.extrude {thin: true,
  thickness, direction: "symmetric"}`.
- `appearance.assign` with `pbr` needs all three of `metallic`, `roughness`, `dielectric_ior`.
- **Speed:** many sketch lines are slow (a 36 m fence of thin wires took ~6 minutes). Many boolean
  joins of spheres are also slow and make big meshes. Cache: rerun only when the script changed.
- **Mesh size:** OBJ export tessellates curved faces finely even at `standard` quality; a 400 m
  ground disc became 0.8 M triangles. Use boxes for large flat areas.

## Rendering

- `snapshot` gives a CAD-viewport image (grey studio, outlined edges): good for checking geometry,
  not for marketing images.
- `render` (photoreal) needs the desktop app's image host; headless it refuses with "no image host
  is installed". For photoreal images use TextureCraft's CPU path tracer instead.

## The MCP server

`solidcraft-cli mcp` has a `skill_reference {"skill": "solidcraft-modeling"}` tool with worked
examples and known traps of the installed version: read it first when modelling through MCP. Its
`measure` and `body_topology` tools verify volumes, bounding boxes and hole positions.

## Verify

`solidcraft-cli eval design.sc` (volume and bounding box match your numbers: a cut that leaves the
volume unchanged missed), `snapshot --view iso`, and for exports `texturecraft-cli info part.obj`
(materials, triangle count).

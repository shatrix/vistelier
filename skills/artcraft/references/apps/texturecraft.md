# TextureCraft (`texturecraft-cli`): texture 3D meshes, decals, photoreal path-traced renders

**Status:** field-tested (0.6.1) for product shots and architectural scenes (materials, logo and
print decals, HDR sky lighting, cameras, CPU path tracing at 1920 × 1200). Native file: `.tcraft`
(a zip that embeds the mesh, images and HDRs). Exports texture maps and PNG renders.

## Entry points

```sh
texturecraft-cli batch job.json            # {"steps": [{id, params}], "save": X.tcraft} or {"open": X, "steps", "save"}
texturecraft-cli run X.tcraft COMMAND '{json}' [-o OUT.tcraft]
texturecraft-cli info mesh.obj|X.tcraft    # texture sets (= OBJ materials), triangles, UV report
texturecraft-cli render X.tcraft out.png --camera NAME --size 1920x1200 --samples 256 --bounces 8 --cpu
texturecraft-cli export X.tcraft DIR [--preset NAME] [--format png] [--size PX]
texturecraft-cli new mesh.obj out.tcraft [--resolution PX] [--sample]
texturecraft-cli commands [--filter TEXT]
```

## Working recipe (tested as written; mesh from the SolidCraft recipe)

```json
{"steps": [
 {"id": "file.new", "params": {"mesh": "part.obj", "resolution": 1024}},
 {"id": "textureSet.select", "params": {"ts": 0}},
 {"id": "material.apply", "params": {"material": "aluminium_brushed"}},
 {"id": "layer.fill.projection", "params": {"projection": "triplanar", "scale": 25}},
 {"id": "textureSet.select", "params": {"ts": 1}},
 {"id": "layer.add.fill", "params": {"name": "Finish", "color": "#c03030", "roughness": 0.4, "metallic": 0.1}},
 {"id": "camera.set", "params": {"target": [0, 70, 0], "distance": 600, "fov": 35, "yaw": 30, "pitch": 20}},
 {"id": "camera.add", "params": {"name": "shot"}},
 {"id": "display.set", "params": {"environment": "Studio Soft", "toneMapping": "aces"}}
], "save": "part.tcraft"}
```

```sh
texturecraft-cli batch job.json
texturecraft-cli render part.tcraft preview.png --size 480x300 --camera shot --samples 16 --cpu   # 0.2 s
```

## Notes

- **`textureSet.select {ts}` wants the index**, not the name; read the names in order from
  `texturecraft-cli info mesh.obj`.
- Materials: `material.apply {material}` with ids from `material.list` (93 built-ins: metals,
  woods, concrete, glass, plastics, fabrics…). In a millimetre world set `layer.fill.projection
  {projection: "triplanar", scale: 25}` or wood grain comes out metres wide. A plain look:
  `layer.add.fill {name, color, roughness, metallic}` (it covers the material below it).
- Decals: `layer.add.decal {image, channel: "mask"|"baseColor", position, normal, up, size: [w, h]}`
  puts a logo or print on a face (world coordinates, Y-up); style a mask decal with
  `layer.fill.set {channel, color|value}` (the new layer is selected). Import images first:
  `resource.import {path}`.
- **Lighting is the environment only**: built-ins (Studio Soft/Contrast, Overcast, Sunset,
  Warehouse, Night) or your own equirectangular HDR via `resource.import` +
  `display.set {environment: "resource:<file>", rotation, exposure, opacity: 1, blur: 0}`. An HDR
  with a small, very bright sun disc gives real sun shadows. Enclosing the scene (studio walls)
  blocks the light.
- **Pick the sun direction cheaply:** re-save with `texturecraft-cli run X.tcraft display.set
  '{"environment": …, "rotation": R}' -o tmp.tcraft` and render 640 × 400 at 16 samples (~5 s) for
  several R. Avoid angles that put the sun's glow behind the subject (white sky, back-lit subject).
- **The camera has a minimum distance tied to the mesh size**: a huge ground plane pushes the
  camera back (a 5 km disc pushed it to ~350 m). Keep ground under ~400 m and, if the camera moved
  (`camera.list`), narrow the fov to keep the framing. Close a horizon with geometry (a band of
  overlapping spheres reads as distant woodland past ~85 m), not with an endless ground.
- The library `asphalt` at a large triplanar scale renders as blocks: use a plain colour.
- **File size is the mesh, not the textures**: lowering texture resolution barely changes the
  `.tcraft`; reduce triangles instead (see SolidCraft notes).
- Render speed: the scene setup (batch) can take minutes for big scenes; the render itself is often
  quick (a 1920 × 1200 frame at 256 samples in under 3 minutes on a desktop CPU). Supersampling
  (render 2×, downscale with Lanczos) costs 4× the pixels; ask before using it on big frames.
- The plain viewport render (no `--samples`) needs a GPU or a software Vulkan adapter; the path
  tracer with `--cpu` doesn't.

## Verify

Render a quick preview first, look at it, then the final. Check exposure (no blown-out sky), that
decals are the right way round and readable, the horizon, and scale cues (people, trees, signs).

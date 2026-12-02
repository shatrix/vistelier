# MaterialCraft (`materialcraft-cli`): procedural PBR materials

**Status:** smoke-tested (0.4.1): a new PBR package, a sphere preview render and a full texture-map
export ran as written. Not yet used for a full deliverable. Native file: `.sbs` (Substance-style
graph package). Exports PNG/JPG/TGA/TIF/BMP/WEBP/EXR/HDR maps.

## Entry points

```sh
materialcraft-cli new pbr m.sbs [--size PX] [--name NAME]          # templates: empty, pbr, atomics
materialcraft-cli render m.sbs preview.png --size 512x512 --scene sphere|rounded_cube|cube|cylinder|plane|torus|material_ball [--hq]
materialcraft-cli export m.sbs OUTDIR --format png [--depth 8|16|32] [--size PX]
materialcraft-cli cook m.sbs [--set INPUT=VALUE]…                  # per-node timings and errors
materialcraft-cli run m.sbs COMMAND '{json}' -o m.sbs  ·  materialcraft-cli batch job.json
materialcraft-cli nodes [--filter TEXT]  ·  materialcraft-cli commands [--filter TEXT]
materialcraft-cli info m.sbs
```

## Working recipe (tested as written)

```sh
materialcraft-cli new pbr m.sbs --size 512
materialcraft-cli render m.sbs m.png --size 256x256 --scene sphere
materialcraft-cli export m.sbs maps --format png      # basecolor, normal, roughness, metallic, height, AO
```

- `--set` gives a graph input a value before cooking (`--set roughness=0.4 --set tint="#aa7744"`).
- No GPU needed.
- To use the material on a model: export the maps and use them in TextureCraft, or load a MaterialCraft
  material there (`material.load` takes `.mcmat` materials and `.mcraft` packages; check
  `texturecraft-cli commands --filter material`).

## Verify

`cook` (no errors), look at the preview render, check exported map names and resolutions.

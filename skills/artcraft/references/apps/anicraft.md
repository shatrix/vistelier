# AniCraft (`anicraft-cli`): 2D vector and frame animation

**Status:** smoke-tested (0.2.1): new document, drawing a rectangle, frame render and GIF ran as
written. Not yet used for a full deliverable. Native file: `.anicraft`. Exports PNG frames, PNG
sequences and GIF. For motion graphics with compositing, effects or audio, prefer EffectCraft.

## Entry points

```sh
anicraft-cli new --out a.anicraft --width 640 --height 360 --fps 24
anicraft-cli exec a.anicraft COMMAND '{json}' --save a.anicraft
anicraft-cli run a.anicraft script.json --save a.anicraft
anicraft-cli render a.anicraft --out f.png --frame 1 [--scale S]
anicraft-cli render-seq a.anicraft --out-dir frames [--from A --to B]
anicraft-cli gif a.anicraft --out a.gif [--overwrite yes]
anicraft-cli info a.anicraft  ·  anicraft-cli commands
```

## Working recipe (tested as written)

```sh
anicraft-cli new --out a.anicraft --width 640 --height 360 --fps 24
anicraft-cli exec a.anicraft draw.rect '{"x":10,"y":10,"w":100,"h":60}' --save a.anicraft
anicraft-cli render a.anicraft --out a.png --frame 1
anicraft-cli gif a.anicraft --out a.gif
```

Animation is Flash-style: layers (`layer.new`), keyframes (`timeline.insert_keyframe {layer,
frame}`), tweens (`timeline.create_motion_tween`, `timeline.create_shape_tween`, `timeline.set_easing`)
and per-property motion keys (`motion.set_key {property: x|y|scale_x|rotation|alpha|…}`).

## Gotchas

- **Frames on the command line are 1-based; command and MCP parameters are 0-based.**
- Headless runs load no plug-ins unless `--plugins DIR`, which keeps them repeatable.
- `anicraft-cli commands | head` panics on the closed pipe; save to a file and filter that instead.

## Verify

`render-seq` a few frames or the GIF, and look at them; `info` for frame count and size.

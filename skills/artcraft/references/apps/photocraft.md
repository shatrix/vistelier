# PhotoCraft (`photocraft-cli`): raster editing, layers, retouching, PSD

**Status:** smoke-tested (0.23.1): a new document, a fill, a Gaussian blur, saving `.pcraft` and
converting to PNG ran as written. Not yet used for a full deliverable. Native file: `.pcraft`;
reads and writes PSD/PSB; converts PNG, JPG, TIF, WEBP, EXR and more.

## Entry points

```sh
photocraft-cli run FILE|--new '{json}' --cmd ID [--params JSON] [--cmd ID [--params JSON]]... --out OUT [--in-place]
photocraft-cli convert in.pcraft out.png
photocraft-cli info FILE                    # size, mode, depth, layer tree (JSON)
photocraft-cli batch DIR …                  # an action list on every image in a folder
photocraft-cli serve                        # one session, JSON lines on stdio
photocraft-cli commands
photocraft-cli mcp --help                   # needs read/write roots, or it has no file access
```

## Working recipe (tested as written)

```sh
photocraft-cli run --new '{"width":400,"height":300}' \
  --cmd edit.fill --params '{"color":"#3366aa"}' \
  --cmd filter.blur.gaussianBlur --params '{"radius":4}' \
  --out p.pcraft
photocraft-cli convert p.pcraft p.png
```

- Each `--params` belongs to the `--cmd` before it.
- An `--out` equal to the input file is refused unless `--in-place`.
- Command ids are namespaced like the menus: `filter.blur.gaussianBlur`, `layer.new.layer`,
  `layer.newAdjustmentLayer.curves`, `layer.newFillLayer.solidColor`… The CLI suggests the right id
  when you are close (`did you mean …?`).

## Verify

`photocraft-cli info` (layers, size, mode), convert to PNG and look at it at 100 %.

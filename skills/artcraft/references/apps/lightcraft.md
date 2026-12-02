# LightCraft (`lightcraft-cli`): RAW development, photo library, batch export, HDR/panorama

**Status:** smoke-tested (0.21.1): `render` with a develop setting and a size ran as written. Not yet
used for a full deliverable. Works on files directly (`render`) or on a library folder.

## Entry points

```sh
lightcraft-cli render IN -o OUT [--set CONTROL=VALUE]... [--settings FILE] [--preset ID] [--size N] [--quality Q] [--opt KEY=VALUE]
lightcraft-cli run [--library DIR | --import PATH | --demo] COMMAND key=value … [COMMAND …]
lightcraft-cli merge hdr|panorama|hdr-panorama|hdr-batch FILES… [--preview OUT.png]
lightcraft-cli controls [--json]      # every develop control id with its range
lightcraft-cli commands [--json]
lightcraft-cli snapshot [--demo|--library DIR] -o shot.png     # the full UI, headless
lightcraft-cli mcp [--library DIR] [--compact]
```

## Working recipe

```sh
lightcraft-cli render photo.jpg -o out.jpg --set light.exposure=0.5 --size 1600
# from the help text (not run here): develop and export through the library commands
lightcraft-cli run --import ~/Photos/a.jpg develop.set control=light.exposure value=0.7 \
    develop.auto app.export path=/tmp/a.jpg longEdge=1600
```

- Output format follows the extension: jpg, png, tif, webp, avif, jxl, psd, dng.
- `run` prints one JSON line per command (`ok`, `result` or `error`); a word without `=` starts the
  next command. `--keep-going` continues after a failure.
- `merge` writes `<first>-HDR.dng` / `-Pano.dng` **next to the first input file**; use `--preview`
  for a look without writing there.

## Verify

Look at the exported image; check size and colour space (`--opt colorSpace=…`) match the brief.

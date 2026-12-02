# FilmCraft (`filmcraft-cli`): video editing, sequencing, encoding, audio export

**Status:** field-tested (0.20.1) for audio export (WAV → MP3) and media probing; the editing
commands are smoke-tested only. Native file: `.fcproj`. Exports H.264, HEVC, ProRes, DNxHR, APV,
MJPEG, MXF, PNG/TIFF/BMP sequences, GIF, WAV, AIFF, AAC, MP3.

Use FilmCraft to **cut and assemble footage** (and to encode or transcode). For animated graphics,
titles and compositing use EffectCraft; for music and sound design use SoundCraft.

## Entry points

```sh
filmcraft-cli run script.jsonl                     # one {"id","params"} per line; exports wait for their file
filmcraft-cli --project p.fcproj --save run script.jsonl
filmcraft-cli exec ID key=value …                  # one command
filmcraft-cli import a.mp4 b.wav                   # into the project
filmcraft-cli export out.mp4 [--preset NAME | --format h264] [--range entire|inOut|workArea] [--no-audio]
filmcraft-cli export --list-presets [query]
filmcraft-cli render --seconds 3.5 --out frame.png  # one Program frame
filmcraft-cli probe media.mp4                      # media info JSON
filmcraft-cli inspect [project|sequence]
filmcraft-cli commands [filter]  ·  filmcraft-cli describe ID
```

Values in `key=value` are JSON when they parse. Times: 254016000000 ticks per second; most commands
also take `seconds=`, `frame=` or `timecode=`.

## Working recipe: import, sequence, export (tested as written)

```jsonl
{"id":"file.newProject","params":{"name":"x"}}
{"id":"file.import","params":{"paths":["/abs/in.wav"]}}
{"id":"file.newSequenceFromClip","params":{"items":[1]}}
{"id":"file.exportMedia","params":{"path":"/abs/out.mp3","format":"mp3"}}
```

- The import is project item **1** in a new project; `file.newSequenceFromClip` needs explicit
  `items`.
- `file.exportMedia` waits for its file before the next line unless its params say `"wait": false`.
- Cutting: `timeline.razor seconds=3.5`, bins: `file.newBin name=Selects`; find more with
  `filmcraft-cli commands timeline`.

## Gotchas

- Missing or unreadable media renders as placeholder frames: the export lists it in
  `offlineMedia`, warns and **exits 1**, unless `--allow-offline`. Treat that as a failure.
- Exit codes: 0 success, 1 a command failed or offline media, 2 usage error.
- Use absolute paths in scripts.

## Verify

`filmcraft-cli probe out.mp4` (streams, codec, duration), `ffprobe` if available, frames with
`filmcraft-cli render --seconds S --out f.png` or ffmpeg, and listen/measure the audio
(`verification.md`).

# Verification: prove the output is right before handing it over

A successful exit code is not a check. For every deliverable: **it exists, it has the right
technical properties, the content is right, and it looks (or sounds) right.** Look at images with
your own image-reading ability; if you can't, ask a human. Report what you could not check.

## Images (PNG, JPG, SVG)

- Size and format: `python3 -c "from PIL import Image; im=Image.open('x.png'); print(im.size, im.mode)"`
  or `magick identify x.png`.
- Look at it at 100 % and at the real use size (an avatar at 48 px, a logo at 32 and 16 px).
- Text: read it in the render, not the source (spelling, wrapping, cut-off lines).
- SVG deliveries: no `<text>` left when fonts must not be required (`grep -c "<text" out.svg`).
- Many images: a contact sheet (`sh scripts/contact-sheet.sh sheet.png a.png b.png …`).

## Documents and PDFs

```sh
pdfcraft-cli info out.pdf            # pages, page size, title, language, tagged, PDF/A/UA level
pdfcraft-cli text out.pdf            # content and spelling
pdfcraft-cli render out.pdf --page 1 --dpi 96 --out qa/p1.png
pdfcraft-cli check out.pdf
wordcraft-cli inspect doc.docx       # styles and structure of a DOCX
designcraft-cli validate-pdf print.pdf --standard x4    # print standards
```

DesignCraft: fail the build if `document.inspect` reports any story with `overset: true`.

## Slides

`deckcraft-cli render deck.deckcraft --all --scale 1 qa/slides` and look at every slide (overflow,
alignment, contrast); `deckcraft-cli info deck.pptx` for counts.

## Spreadsheets

`gridcraft-cli cat file.xlsx --formulas` and `--csv`, `gridcraft-cli check file.xlsx` (exit 0).

## Video

```sh
ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,duration -of compact out.mp4
filmcraft-cli probe out.mp4
ffmpeg -v error -i out.mp4 -vf "fps=2,scale=360:-1" qa/frames/%03d.png     # then a contact sheet
```

Check the first frame (thumbnails and autoplay previews use it), every scene change, the last
frame, and that text stays inside safe areas.

## Audio (measure; you probably can't listen)

- Format and loudness: `soundcraft-cli info out.wav`; the SoundCraft bounce prints `lufs`,
  `peak_db`, `true_peak_db`. Web/social target: about −16 LUFS integrated, true peak ≤ −1 dBTP.
- Spectral balance and cue timing: `python3 scripts/artcraft_helpers.py audio out.wav` prints the
  share of energy per band per second and the detected note onsets. Warning signs: more than ~60 %
  of the energy below 300 Hz with almost nothing above 1 kHz (a hum on small speakers); one track
  holding ~90 % of the energy (it buries the rest).
- Sync with picture: compare the onset times with the intended event times; use a frequency band
  that contains the cue notes (a 440 Hz note is invisible to a 2–8 kHz detector).
- Spectrograms (`ffmpeg -i out.wav -lavfi showspectrumpic=s=1200x400:fscale=log spec.png`) can show
  steady lines that aren't in the audio; confirm any suspicious tone with an FFT peak list.
- Always say in the report that the audio was measured, not listened to, and ask the user to
  listen (once on a phone speaker too).

## 3D

`solidcraft-cli eval design.sc` (volume and bounding box as expected), `snapshot --view iso`,
`texturecraft-cli info mesh.obj` (materials, triangle count, UVs), a preview render you look at.

## Determinism check (before committing)

Rebuild everything and compare: PNG/SVG should be byte-identical; PDFs, DOCX and native files
usually differ only by embedded timestamps. Don't commit timestamp-only changes.

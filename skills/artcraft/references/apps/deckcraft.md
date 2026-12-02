# DeckCraft (`deckcraft-cli`): presentations and slide decks

**Status:** field-tested (0.18.1) for a branded slide template and a 17-slide pitch deck (native,
PPTX, PDF, PNG per slide). Native file: `.deckcraft`. Opens and saves PPTX.

## Entry points

```sh
deckcraft-cli run --cmd-file cmds.txt --save deck.deckcraft      # one id={json} per line
deckcraft-cli run --in deck.pptx --cmd 'slide.new={"layout":"blank"}' --save deck.pptx
deckcraft-cli convert deck.deckcraft deck.pptx                   # or .pdf
deckcraft-cli render deck.deckcraft --all --scale 1 OUTDIR       # PNG per slide
deckcraft-cli info deck.pptx
deckcraft-cli commands  ·  deckcraft-cli describe ID  ·  deckcraft-cli help run
deckcraft-cli mcp --help
```

**Use `--cmd-file`** (one `id={json}` per line, or a bare `id`) instead of many `--cmd` arguments: it
avoids shell quoting and length limits. `run` stops at the first failing command and saves nothing.

## Working recipe

```
slide.layout={"layout":"blank"}
design.colors={"colors":{"dk1":"#333333","lt1":"#FFFFFF","dk2":"#555555","lt2":"#F5F5F5","accent1":"#0066CC","accent2":"#777777","accent3":"#FFAA00","accent4":"#AAAAAA","accent5":"#333333","accent6":"#0066CC","hlink":"#0066CC","folHlink":"#777777"}}
design.fonts={"major":"Noto Sans Black","minor":"Noto Sans"}
file.properties={"title":"Deck title","author":"Author"}
design.background={"color":"#FFFFFF"}
insert.textBox={"rect":[60,40,760,50],"text":"Slide title"}
format.font={"family":"Noto Sans Black"}
format.size={"size":30}
format.color={"color":"#333333"}
shape.insert={"preset":"rect","rect":[62,98,48,4]}
shape.fill={"color":"#0066CC"}
shape.line={"none":true}
insert.picture={"path":"/abs/chart.png","rect":[500,140,400,300]}
slide.new={"layout":"blank"}
```

Tested as written (with a real picture path): two slides, PNG renders.

- Units: **points on a 960 × 540 slide**; `rect` is `[x, y, width, height]`.
- `insert.textBox` (and `shape.insert`) selects the new object; the following `format.*` and
  `shape.*` commands act on it. Also `format.bold {on}`, `format.align {align}`,
  `format.paragraph {spaceAfter}`, `format.lineSpacing {lines}`, `format.bullets {on, char, color}`.
- Slide backgrounds: `design.background {color}` or `{picture: <base64 PNG>}` for the current slide.
  Make full-bleed background art at 1920 × 1080 in FigCraft and embed it.
- Footers and numbers: `design.headerFooter {slideNumber: true, footer: true, footerText, all: true}`,
  then per slide `slide.go {index}` + `design.headerFooter {…: false, all: false}` to hide them.

## Gotchas

- Text does not shrink to fit: size boxes generously and check every slide render for overflow.
- Pictures are placed at the given rect: pre-crop images to the box's aspect ratio.
- Long base64 backgrounds make the command file large; that's fine with `--cmd-file`.

## Verify

```sh
deckcraft-cli render deck.deckcraft --all --scale 1 qa/slides     # look at every slide
deckcraft-cli convert deck.deckcraft deck.pdf && pdfcraft-cli info deck.pdf
deckcraft-cli info deck.pptx                                       # slide count, layouts, theme
```

Check text overflow, alignment, contrast, spelling, and that the PPTX opens in a conventional viewer
if it will be edited elsewhere.

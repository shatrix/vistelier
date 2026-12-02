# WordCraft (`wordcraft-cli`): Word documents, letters, reports, templates

**Status:** field-tested (0.18.1) for a letterhead/document template (DOCX + PDF + preview).
Native and main file: `.docx`. Converts docx, doc (read), pdf, odt, rtf, html, md, tex, txt, json,
png, xml.

## Entry points

```sh
wordcraft-cli run --script job.json            # {"file"?, "template"?, "commands": [...], "save": [...]}
wordcraft-cli run --file in.docx --cmd 'id={json}' --save out.docx
wordcraft-cli convert in.docx out.pdf [--update-fields] [--strict]
wordcraft-cli render in.docx page.png --page 1 --scale 2 [--strict]
wordcraft-cli info|text|inspect in.docx
wordcraft-cli commands [--json]
```

## Working recipe

```json
{
 "commands": [
  {"command": "styles.modify", "params": {"style": "Normal", "chr": {"font": "Noto Sans", "size": 10.5, "color": "222222"}}},
  {"command": "styles.modify", "params": {"style": "Heading1", "chr": {"font": "Noto Sans", "size": 18, "bold": true, "color": "333333"}}},
  {"command": "insert.editHeader", "params": {"page": 0}},
  {"command": "text.insert", "params": {"text": "Company name · Address"}},
  {"command": "insert.closeHeader"},
  {"command": "format.resetChar"},
  {"command": "text.insert", "params": {"text": "Title\nFirst paragraph\nSecond paragraph", "paragraphs": true}},
  {"command": "caret.docStart"},
  {"command": "styles.apply", "params": {"style": "Heading1"}}
 ],
 "save": ["out/letter.docx", "out/letter.pdf"]
}
```

- `save` takes several outputs; the format follows the extension (DOCX and PDF in one run).
- **Relative paths in a `--script` file resolve against the script's folder.**
- `text.insert {text, paragraphs: true}` makes one paragraph per line. Then move the caret
  (`caret.docStart`, `caret.paraDown`, `select.paragraph`) and `styles.apply {style}` to style a
  paragraph. Tested as written: DOCX + PDF, "Title" in Heading1.

## Gotchas

- Styles are addressed by **style id** (`Heading1`), not the display name (`Heading 1`).
- Colours are `RRGGBB` without `#`.
- In `styles.modify`, the paragraph key `after` was ignored; use `para.spacing` for spacing.
- `insert.editHeader {page: 0}` … `insert.closeHeader` (it closes footers too).
- **Header/footer formatting leaks into the body**: after closing the header or footer, call
  `format.resetChar` and set the body font again.
- Paper size follows the system region (A4 or Letter). Set `WORDCRAFT_REGION=en-GB` (or
  `en-US`) for the same output on every machine.
- `--strict` (pdf/png) writes nothing and exits 3 if a character can't be drawn or a picture is
  missing: use it for final exports.
- Passwords: prefer `--password-file` or `WORDCRAFT_PASSWORD` over `--password` on the command line.

## Verify

```sh
wordcraft-cli inspect out.docx      # structure, styles
wordcraft-cli text out.docx         # spelling and content
wordcraft-cli render out.docx qa/p1.png --page 1 --strict
pdfcraft-cli info out.pdf && pdfcraft-cli check out.pdf
```

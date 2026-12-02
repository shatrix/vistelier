# PdfCraft (`pdfcraft-cli`): read, organise, finish and check PDFs

**Status:** field-tested (0.21.1) for combining per-page PDFs, setting title/language/author
metadata, text extraction, page renders and checks. Works on existing PDFs; it is the QA and
finishing tool for every app that exports PDF.

## Entry points

```sh
pdfcraft-cli info file.pdf                       # summary JSON (pages, size, metadata, PDF/A, PDF/UA)
pdfcraft-cli text file.pdf [--page N]            # extracted text, pages separated by form feeds
pdfcraft-cli render file.pdf --page N --dpi 96 --out page.png
pdfcraft-cli combine a.pdf b.pdf --out combined.pdf
pdfcraft-cli extract in.pdf --pages 1,3,5-8 --out out.pdf
pdfcraft-cli split in.pdf --every 1 --out-dir DIR
pdfcraft-cli edit in.pdf --out out.pdf [--rotate 1,3:90] [--delete 2] [--move 5:1] [--title T] [--author A]
pdfcraft-cli check files-or-dirs… [--json report.json]
pdfcraft-cli audit file.pdf                      # finds fake redactions (fails when found)
pdfcraft-cli batch DIR --steps convert,ocr,optimize --out-dir OUT
pdfcraft-cli tools                               # automation tools with their JSON Schemas
pdfcraft-cli run --script steps.json [--root DIR] [--report]
pdfcraft-cli mcp [--compact] [--automation-read-root DIR --automation-write-root DIR]
```

## Working recipe: metadata and accessibility basics

Accessibility checkers flag a PDF without a title or a language. Fix both with a tool script
(`{"tool", "args"}` steps; documents are numbered from 1 in the order opened):

```json
[
 {"tool": "doc_open", "args": {"path": "brochure.pdf"}},
 {"tool": "accessibility_fix", "args": {"doc": 1, "rule": "title", "value": "Product brochure"}},
 {"tool": "accessibility_fix", "args": {"doc": 1, "rule": "primary-language", "value": "en"}},
 {"tool": "doc_set_info", "args": {"doc": 1, "key": "Author", "value": "Studio name"}},
 {"tool": "doc_save", "args": {"doc": 1}}
]
```

```sh
pdfcraft-cli run --script meta.json --root /abs/folder/with/the/pdf
```

`--root DIR` both confines the script and is the base for relative paths.

## Gotchas

- `pdfcraft-cli tools` lists ~hundreds of tools with schemas: grep it for what you need
  (`accessibility_`, `doc_`, `page_`, `form_`, `annot_`, `ocr`).
- The MCP server exposes many tools; `--compact` gives a small core set plus `tool_search` and
  `tool_call`.
- OCR needs the models the package installs in `/usr/share/pdfcraft/models` (or `PDFCRAFT_MODELS`).
- Rendering is a good proxy for "does it look right", but check important PDFs in a second viewer.

## Verify (use it to verify other apps' PDFs too)

```sh
pdfcraft-cli info out.pdf          # page count, page size, title, language, tagged
pdfcraft-cli text out.pdf          # expected text present, spelling
pdfcraft-cli render out.pdf --page 1 --dpi 96 --out qa/p1.png
pdfcraft-cli check out.pdf
```

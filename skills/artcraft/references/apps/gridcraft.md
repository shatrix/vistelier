# GridCraft (`gridcraft-cli`): spreadsheets, formulas, charts, data conversion

**Status:** smoke-tested (0.19.1): values, formulas, CSV readback, PDF export and the round-trip
check below ran as written. Not yet used for a full deliverable. Main file: `.xlsx`. Converts
xlsx/csv/tsv/json/html/pdf by extension.

## Entry points

```sh
gridcraft-cli run [--in FILE | --sample NAME] [--cmd 'id={json}']... [--script FILE.jsonl] --out FILE [--print RANGE] [--quiet]
gridcraft-cli cat FILE [--range A1:D20] [--sheet S] [--formulas] [--csv]
gridcraft-cli eval '=SUM(1,2,3)' [--in FILE --sheet S --cell A1]
gridcraft-cli convert in.xlsx out.csv|out.pdf|out.html [--sheet NAME]
gridcraft-cli info FILE [--json]          # sheets, used ranges, tables, charts, names
gridcraft-cli check FILE-or-DIR           # recalculation + XLSX round-trip check (exit 1 on any difference)
gridcraft-cli commands [--search X]  ·  gridcraft-cli functions [--search X]
```

Script lines are `id={json}` or `{"command": "id", "params": {…}}`; `#` and `//` lines are skipped.

## Working recipe (tested as written)

```sh
gridcraft-cli run \
  --cmd 'range.setValues={"range":"A1","values":[["Item","Qty","Price"],["A",2,3.5],["B",4,1.25]]}' \
  --cmd 'cell.set={"cell":"D1","input":"Total"}' \
  --cmd 'cell.set={"cell":"D2","input":"=B2*C2"}' \
  --cmd 'cell.set={"cell":"D3","input":"=B3*C3"}' \
  --out g.xlsx --quiet
gridcraft-cli cat g.xlsx --range A1:D3 --csv      # Item,Qty,Price,Total / A,2,3.5,7 / B,4,1.25,5
gridcraft-cli convert g.xlsx g.pdf
gridcraft-cli check g.xlsx
```

## Gotchas

- **Wrong parameter names can be ignored silently**: `cell.set` takes `cell` and `input` (a value
  or a `=formula`), not `ref`/`value`. Read `commands --search` before writing a script.
- `range.setValues {parse: true}` (default) reads strings with en-US rules ("2.500" becomes a
  number). Use `parse: false` to keep locale-formatted text as it is.
- Charts: `chart.*` commands (`chart.set {type, title, legend, …}`); check the PDF/HTML export.

## Verify

`cat --formulas` (formulas present), `cat --csv` (values), `check` (exit 0), and render the PDF
page with PdfCraft if it will be printed.

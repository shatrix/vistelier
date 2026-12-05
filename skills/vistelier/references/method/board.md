# The studio board

The board is how the client sees the work and answers. It is one page, `board/index.html` in the
workspace, built with `vst.py board`. The client is usually not a designer, so the page stays
calm and plain: neutral greys, large type, the work as the only colour. It follows the system's
light or dark setting. It needs no internet and no scripts.

## When to build it

- At the start, with no round: the **welcome board** shows the project name, the type guess, the
  existing art, what can be made on this computer and what cannot, and the steps ahead.
- Whenever you ask the client to choose or react: write a round (below), start it with
  `vst.py step <step> --question "..." --round <id>`, then run `vst.py board`. With no `--round`
  it uses the current round; `--round ID` picks another. `--open` also opens the page in the
  browser (`"opened": false` when `xdg-open` is missing; then tell the client the path).
- After a decision, run `vst.py decide`, then rebuild so "Decided so far" is current.

Tell the client in the chat what the question is; the page is a view, not the conversation. Read
the `warnings` in the result (such as an image that is not there) and fix them before you point
the client to the page.

## `work/<round id>/round.json`

Write it with `vst.py round new` when you can; it checks the shape for you. Edit it for a
recommendation or note the flags do not cover. `vst.py round finish` builds the sheet, checks and
board. `vst.py kit draft` creates a starting system round when one does not exist.

```json
{
  "id": "logo-r01",
  "gate": "logo",
  "question": "Which mark feels closest to Example Project?",
  "context": "Three marks, same name. All work at small sizes.",
  "options": [
    {"id": "A", "label": "Open ring", "images": ["a-light.png", "a-dark.png"], "note": "Quiet and calm."},
    {"id": "B", "label": "Solid knot", "images": ["b.png"], "note": "Bolder, reads well small."}
  ],
  "recommendation": {"option": "B", "why": "It stays clear at favicon size."}
}
```

- `images` are file names relative to the round folder (`work/<id>/`), and may be in a
  subfolder, such as `launch/link-preview.png` from `vst.py export launch --draft`. They are
  linked as `../work/<id>/<file>`; a missing file, or one outside the round folder, gives a
  warning and the board is still written.
- `svg` (optional, per option) is the option's logo mark, a file name in the round folder. Run
  `vst.py sheet <round id>` to build `work/<id>/sheet.html`: the mark at 16, 32, 48, 64, 256 and
  512 px on the brand background, on `#111111` and as a one-colour silhouette, with a dashed
  safe zone over the 256 px copy, and a line of each brand font. The board links the sheet when
  it exists, and links `work/<id>/brand-sheet.html` from `vst.py sheet <round id> --brand` too. A missing SVG, or one
  outside the round folder, gives a warning and is left out.
- A round needs `critique.md` in its folder for the gates that ask for one
  (`directions`, `logo`, `system`, `packages`). Its first line is exactly `Verdict: ready` or
  `Verdict: fix`. Write it with `vst.py critique ROUND --verdict ... --note "..."`, which also
  checks the machine facts. Without it the board says "I'm still checking this round" and adds
  an agent warning; `vst.py status` lists the round in `rounds_missing_critique`. With `Verdict:
  fix` the board says the same and the warning names the fix. Taste tiles and internal pages do
  not need a critique.
- The board also links `work/<id>/taste.html` (from `vst.py tiles`), `neighbours.html` (from
  `vst.py neighbours`) and `guidelines/index.html` (from `vst.py guidelines --draft --round <id>`)
  when they exist in the round folder.
- Arabic text in the question, labels and notes is shown right to left (`dir="rtl" lang="ar"`);
  other text is left to right.
- `recommendation.option` is an option `id`; that card is highlighted. Omit `recommendation` when
  you have none.
- All text is escaped, so write plain words; no HTML.
- A broken file stops the build with the file and line, and is never overwritten.

## Packages after the kit

After the kit, `status` and `HANDOVER.md` return an `offer` of up to three packages, and
`status.next` turns it into one recommendation and one question. The welcome board shows them
under “After the kit”. Start one with `vst.py package start`, show the first piece, and ask
one question. `package approve` builds the rest; `package skip` drops a package from the
offer, and `package stop` drops every open one. Apply-brand is special: its first piece is a diff; `apply run` changes the project only
after a clear yes and a backup.

## Showing a decision

Give the client two to four options at most, each with a short note on what makes it different, and
say which one you would pick and why. Keep notes to one sentence. Show real work, not descriptions
of it. After the client answers, record it with `vst.py decide` and rebuild.

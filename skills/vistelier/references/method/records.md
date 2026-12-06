# Records: how the studio remembers

An agent's memory ends with its session, so the studio keeps its memory in `records/` inside the
workspace (`brand/records/`, or `vistelier/records/`). Any agent can pick up where the last one
stopped. On start, read `studio.json` first. Write the records at every gate, before you report
to the client.

Use `vst.py` to write `studio.json` and `decisions.json`, and to add entries to `journal.md`;
never edit the JSON files by hand. `journal.md` is the one record file where hand-added notes
are allowed. If one of the JSON files is broken, the tool names the file and line and leaves it
untouched.
Ask the client before repairing it.

| File | Read by | Holds | Written |
|---|---|---|---|
| `studio.json` | the studio lead (machine-readable) | the journey's state: `step`, passed `gates` (each with a date and what was chosen), the current `round`, the `open_question`, `locks`, `packages` (the state of each package: id, status, round, first piece, approval, files), and `product_changes` (each recorded apply run) | `vst.py step` (with `--round ID` when a round starts) when the journey moves; `vst.py decide` when a gate passes; `vst.py kit approve` for the system and launch-essentials decisions; `vst.py lock` and `unlock` for locks; `vst.py package` and `vst.py apply` for package state and `product_changes` |
| `decisions.json` | agents and people | a list of decisions, oldest first. Each one holds `date`, `gate`, `round`, `shown`, `said`, `chosen`, `why`, `rejected` (each with the reason) | `vst.py decide`, at every gate and every other decision worth keeping |
| `journal.md` | people | the same story in plain words, newest entry first, each headed `## <date> · <gate>: <chosen>`, with absolute dates | `vst.py decide` adds the entry under the title line; add session notes by hand below it |
| `project.json` | the studio lead | what the project scan found: name, description, languages, type guess and scores, existing logos and icons | `vst.py scan`, and `vst.py start` |
| `environment.json` | the studio lead | which tools were detected and how work is routed to them | `vst.py env`, and `vst.py start` |
| `brief.md` | agents and people | the approved brief and its revisions | when the brief gate passes, and on every revision |
| `placeholders.md` | people | every `[placeholder]` and unverified fact still to supply | whenever one is introduced or settled |
| `assets-licences.md` | agents and people | every outside asset and font: source, licence, date (CC0 or public domain only) | when an asset is downloaded, after the client approved the download |
| `references/` | agents and people | material the client shared, each file with a note on what it is and what to take from it; `references/sketches/` holds your own convention sketches for the neighbour test, with `notes.md` | when the client shares something; sketches before the first neighbour test |

Package decisions record the package round and the files shown. The status in
`work/<round>/package.json` mirrors `studio.json`; do not edit either by hand.

## Reading the state

- `vst.py status` prints the step, round, open question, passed gates and a resume line such as
  `step logo, round logo-r02, waiting for: Which mark?`. Say that line to the client when a
  session resumes. `vst.py status --brief` prints only that line, the step and `next`; it is a
  fraction of the size, so use it whenever you only need to know what to do next.
- Steps, in order: `hello`, `discovery`, `taste`, `brief`, `directions`, `logo`, `system`,
  `packages`, `handover`. Gates: `taste`, `brief`, `directions`, `logo`, `system`.

## Writing at a gate

1. `vst.py decide --gate logo --chosen B --why "reads best at 16 px" --said "B, but warmer"
   --shown A,B,C --rejected-json '[{"option": "A", "why": "too busy"}]'`
2. `vst.py step system --question "Which type pairing?"` to move on and record what you wait for.
3. Then report to the client.

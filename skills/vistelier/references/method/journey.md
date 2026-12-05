# The journey, step by step

The default is the quick path, three decisions with the work done between them: follow
[quick-path.md](quick-path.md). This page is the slower journey, used when the client asks for
it (`vst.py step <step> --mode full`) and as the reference for the records.

Nine steps, five gates. Move between steps with `vst.py step <step>`; gates are decided with
`vst.py decide`. Paths below are inside the workspace (`brand/`, or `vistelier/`).

| Step | Goal | Reads | Makes | Records |
|---|---|---|---|---|
| `hello` | Know the project and the tools | the project, `records/project.json`, `records/environment.json` | the welcome board | `studio.json`; both files above |
| `discovery` | Learn what it is, who it is for, the feeling, what to avoid | the scan; anything in `sources/` or `records/references/` | at most 7 questions, pre-filled | `journal.md` notes; `placeholders.md` for unknown facts |
| `taste` ◆ | Find the client's taste by reaction | the discovery answers | 6 to 9 contrasting style tiles in a round (`vst.py tiles`) | `vst.py taste` writes `records/taste.json`; `decide --gate taste` |
| `brief` ◆ | One page everyone agrees on | discovery and taste | `records/brief.md`: positioning, audience, personality, tone, success | `decide --gate brief`; `brief.md` |
| `directions` ◆ | Two or three truly different routes | the brief | moodboard, palette, type and one sample per direction | `decide --gate directions` |
| `logo` ◆ | A mark that is theirs | the chosen direction | rounds of 3 to 6 marks on one sheet, at real sizes, then refine, then final | `decide --gate logo` (no lock yet) |
| `system` ◆ | One system for everything after | the final logo, the direction | colours, type, logo rules, voice, a brand sheet; `brand.json` filled; `vst.py tokens --approved` | fill `logo.clear_space` and `logo.min_size_px`, then `decide --gate system`; lock `logo` and the other parts |
| `packages` | Make what the client needs next (apply the brand, branded screenshots, social posts, landing page, one-page PDF, motion video) | the locked system | one package at a time; the first piece is approved, then the rest | `decide --gate packages` and the package commands |
| `handover` | Leave nothing unclear | everything | folders with READMEs (including `kit/guidelines/`); a list of placeholders and what could not be checked | `journal.md`; `placeholders.md` |

## Step notes

- **hello.** `vst.py start` does this step and moves to `discovery`. Tell the client what you
  found and what you propose, in a few lines. If `start` lists `missing_capabilities`,
  give the install to the client at once: you never install anything and never run `sudo`.
  Say in plain words what each missing tool is for, then give the commands from
  `install_commands` as one copyable block for their own terminal (from the project root;
  `--check` on the ArtCraft installer only reports). They type their password there, never in
  chat. After `pipx install playwright`, a new terminal or `pipx ensurepath` may be needed before
  `playwright install chromium`. When they say it is done, run `vst.py env` again.
- **discovery.** Start with the three questions: the first ends the `start` intro (on
  resume, `status.tell_client` asks it), the other two are in `next.then_ask`; one at a time.
  `next` never repeats the first question. Ask only what the project does not already answer. Offer your guess and let the
  client correct it. Never ask more than 7 questions. Write what you learn to the journal.
- **taste.** The tiles must contrast: calm and loud, geometric and organic, warm and cool,
  classic and technical. Ask which feel right and which feel wrong. Reactions are more reliable
  than descriptions. Make the tiles, show them, record the answer:
  ```
  vst.py step taste --round taste-r01 --question "Which feel right, which feel wrong?"
  vst.py tiles taste-r01
  vst.py board --round taste-r01
  vst.py taste taste-r01 --right A,C --wrong F --note "calm, not loud"
  vst.py decide --gate taste --chosen "A, C" --why "calm and plain" --said "<their words>"
  ```
  `tiles` writes `work/taste-r01/taste.html` (add `--count 6` to `9` to change how many) and a
  starting `round.json` for the board (never over one you wrote); the board links the page. The board warns until the round has a `critique.md` (look at
  the tiles page, then write `Verdict: ready`).
  `taste` writes `records/taste.json`. Its `lean` has one number per pair of opposites: for a
  pair named `a_b`, below 0 leans to `a`, above 0 leans to `b` (so `calm_loud: -3` means calm).
  Its `avoid` lists the shapes, genres and densities found in two or more tiles marked wrong
  and in no tile marked right. Its `maybe_avoid` lists the ones found in only one wrong tile
  (and no right tile): one tile is weak evidence, so treat them as a hint, not a rule.
- **brief.** Read `records/taste.json` when you write the brief: the lean sets the colour
  temperature, how the mark is built and how dense the work is; `avoid` goes into "What to avoid".
  Do not put `maybe_avoid` there on its own; ask the client about it, or wait for a second sign.
  Write it in plain words. If the client's later feedback contradicts it, see
  "Feedback that contradicts the brief" below.
- **directions.** The routes must differ in real ways: how the mark is built, the type
  style, the colour temperature, the density. Not three versions of one idea. Start from
  `records/taste.json` (the lean) and keep its `avoid` list as the anti-generic list.
  Before you draw them, ask the client once for the candidate fonts of all the directions:
  name them and give their total size from `vst.py fonts find`. On a yes, fetch them and add
  them to VectorCraft (see [identity.md](../desks/identity.md)), so the samples show the real
  type. On a no, the round's `context` must say the type is shown in stand-in fonts.
- **logo.** Each round answers the last reaction ("C, but less heavy"). Before showing a
  round, run the checks (below) and the swap and squint tests, and the neighbour check
  (see "Neighbours" below).
- **system.** Write the colour pairs that will be used together into `contrast_pairs` in
  `brand.json`, each with a `min` (4.5 for body text, 3 for large text and graphics; see
  [brand-json.md](../schema/brand-json.md)). Fill `logo.clear_space`, `logo.min_size_px`, the
  type scale and the voice. Before the lock, run `vst.py kit check` and then build the draft
  with `vst.py kit draft`; it writes the brand sheet, launch draft and guidelines draft. The
  final build is the explicit `vst.py kit approve --said "<the client's words>"`, which runs
  `tokens --approved`, the locks, `export launch` and `guidelines` in the right order. After
  approval the system is frozen.
  `vst.py lint` is a different check: it finds colours in `deliveries/` and
  `kit/` that are not brand colours.
- **handover.** If the client says "no finalize", "stop" or "wait", stop and ask; do not write
  the handover. Otherwise list `kit/guidelines/` with the other folders. To make a PDF, open
  `kit/guidelines/index.html` with the browser capability (see
  [browser.md](../tools/browser.md)) and print it to A4; the page has print styles.
- **packages.** Offer the catalogue for the project type: apply the brand, branded
  screenshots, social posts, landing page, one-page PDF and motion video (see
  [after-kit.md](../packages/after-kit.md)). Follow `status.next`: it carries one recommendation,
  its first piece and one question, with `if_yes`, `if_no` (`package skip`) and `if_stop`
  (`package stop`, for "stop here"). Start with
  `vst.py package start`, build the first piece with `package finish`, then ask. On a yes,
  `package approve` builds the rest. Apply is special: `apply plan` makes a diff, and
  `apply run --said` is the one approval and the only step that changes product files; it needs
  the approved kit and a clear yes, backs up and records, and `apply undo` restores. Never edit
  product files by hand. Sound, 3D, product screens, trailers, ad campaigns, larger print jobs
  and mobile app-store screenshot sizes are not available yet.

## The gate protocol

1. **Check first.** Check round files in `work/<id>/` with `vst.py qa FILE...`, and run the swap
   and squint tests. Run `vst.py lint` on anything already in `deliveries/` or `kit/`, since it
   reads only those folders. Fix what is reported. The client should never spend a round on a
   defect you could have caught.
2. **Show.** Write a round (see [board.md](board.md)): two to four options at most, one
   sentence of note each, your recommendation and why. Start it with
   `vst.py step <step> --question "..." --round <id>`. Run `vst.py board`. Tell the client
   the question in the chat.
3. **Ask.** One question. Then stop and wait.
4. **Decide.** When the client answers, run `vst.py decide` with `--shown`, `--said` (their
   words), `--chosen`, `--why` and `--rejected-json`. This records the decision at the gate.
5. **Lock where it applies.** Run `vst.py lock <part> --note "..."` for the approved part:
   nothing at the logo gate (the system step still fills `logo.clear_space` and
   `logo.min_size_px`); at the system gate lock `logo` and the other parts (`colors`,
   `typography`, `voice`, and so on). Run `vst.py check` later to see whether a locked part has changed.
6. **Move on.** Run `vst.py step <next>` with the next question, then report. Changing the step clears the round (pass `--round` to start a new one), and `decide` clears the open question it answers. If a round's folder is missing (`work/` is not versioned), the board falls back to the welcome board with a warning. Records come
   before the report, so that another agent can resume.

## Neighbours

A mark that looks like its neighbours does not stand apart. In directions and logo rounds:

1. If the client has files of competitors or similar products, copy them to
   `records/references/` (SVG or PNG; they are for comparison only, never for copying).
2. If there are none, draw 3 to 6 convention sketches as simple, generic SVG. Never use a real
   brand's name, letterform or colours. Keep them once for the whole project in
   `records/references/sketches/`, with one line each in `records/references/sketches/notes.md`
   saying what the convention is; every later round uses them too, with no copying. A sketch
   that belongs to one round only goes in `work/<round>/conventions/`; if a name is in both
   folders, the round's copy is the one shown.
3. Run `vst.py neighbours <round> --mark work/<round>/a.svg` (repeat `--mark` for each mark).
   It builds `work/<round>/neighbours.html`, which the board links. Look at it, and ask "does
   it stand apart?" in the critique.

`vst.py lint` reports a file in `kit/` or `deliveries/` that is identical to a reference
(your own sketches in `records/references/sketches/` do not count).

Tested with Vistelier 0.4.0 and Python 3.14.4: the taste sequence above, `neighbours`, and
`guidelines` (draft and final). The board with a neighbours or guidelines link needs a
`round.json` you write (see [board.md](board.md)).

## Rounds inside a gate

A gate can take several rounds. Each round gets its own id (`logo-r01`, `logo-r02`) and its own
folder under `work/`. The client reacts, and the next round answers that reaction. Rounds are
expected; they are not extra gates. Only the last `decide` passes the gate. Record a round's
reaction in the journal with a short note when it taught you something.

## Feedback that contradicts the brief

If the client asks for something the brief rules out ("make it playful" when the brief says
serious), say so plainly. Offer to update the brief first. A rejected round is often a
correction to the brief, not a matter of taste. When the brief changes, add the revision to
`records/brief.md` and record a `decide` entry. If a locked part is affected, tell the client
which one, and only then run `vst.py unlock`.

## Projects with existing art

When `vst.py start` reports an existing logo or sketch, offer three paths at the `logo` step:

- **Keep.** Trace it to clean vectors, tidy the geometry, and put it into `brand.json`.
- **Refine.** Rounds of improvements that keep the idea of the old mark.
- **Redesign.** The normal rounds, with the old mark as a reference.

Say which one you recommend and why. The client picks. The same applies if the client brings
their own concept part-way through. Copy what they bring into `sources/` and add a note in
`records/references/` on what to take from it.

## Short requests and experts

When the client already has a brand (logo, colours, fonts) or asks for one deliverable ("just
make app icons from my logo"), skip discovery and taste:

1. Fill `brand.json` from what they have (colours, fonts, the logo file in `sources/`).
2. Run `vst.py tokens --approved`, and lock the parts the client confirmed
   (`vst.py lock colors --note "client's own colours"`, likewise `logo`, `typography`).
   Fix what the check reports before moving on.
3. Record it: `vst.py decide --gate system --chosen "client brand" --why "client brought it" --said "<their words>"`.
4. Move straight to the step that makes it: `vst.py step packages` (any step can be entered in
   any order; `vst.py step logo` if they want the mark traced or refined).
5. Make the piece, and still run `vst.py qa` and `vst.py lint` before showing it.

Ask only for what is missing. One approved first piece, then the rest.

## "You decide" mode

The client may say "you decide" at any gate, or hand you a file of answers. Then:

1. Make the pick yourself, using the brief and the tests above.
2. Tell the client in one or two sentences what you picked and why.
3. Record it, with your reasons in `--why`:
   `vst.py decide --gate logo --chosen B --why "reads best at 16 px" --said "you decide" --shown A,B,C`
4. Say that they can overturn it later. If they do, record that as a new decision.

You still check the work and still lock approved parts.

# The quick path: three decisions, one finished kit

This is the default. The client makes three decisions, and you do everything between them. The
studio ends with a brand kit, brand guidelines, the launch files and a handover. The journey in
[journey.md](journey.md) is the slower route with a stop at every gate; the quick path uses the
same records, so a client can switch at any time.

Commands tested with Vistelier 0.4.0, Python 3.14.4, Playwright 1.64.1, rsvg-convert 2.61.3,
ffmpeg 8.0.1, pdfcraft-cli 0.21.1 and vectorcraft-cli 0.24.1 in a scratch project whose path
has a space, from the project root.
`tests/test_phase1_e2e.py` runs the same order: `fonts fetch --yes` and VectorCraft's
`text.addFontFiles` need a download or the app and were not run there; the refusal without
`--yes`, the font search and `text.fontList` were.

`vst.py start` makes the workspace in quick mode. Run `vst.py status` to see `mode`, `services`
and `next`. Nothing is locked before the client says yes to the kit.

## The loop for every round of work

Everything the client sees goes through this loop first.

1. **Make** the options in `work/<round>/` (a mark is an SVG with outlined shapes). Write a valid
   round with one command:
   ```
   vst.py round new logo-r01 --gate logo --question "Which mark feels right?" \
     --option A=work/logo-r01/a.svg --label "A=Quiet" \
     --option B=work/logo-r01/b.svg --label "B=Bold" \
     --recommendation B --why "It reads at 16 px."
   ```
   `round new` never overwrites a `round.json`. Keep hand-drawn marks the default.
2. **Build and check.** `vst.py round finish ROUND` writes the contact sheet, `look.png` (every
   option on one screen), the neighbour page, the checks, a `review.md` template and the board.
3. **Review.** `vst.py review ROUND` prints the machine facts and three plain questions. Look at
   `look.png` once (never capture pages yourself), answer them, then write the critique:
   ```
   vst.py critique ROUND --verdict ready|fix --note "what you checked, or the one fix"
   ```
   `critique` writes the first line the board reads into `work/<round>/critique.md`; it
   refuses `ready` while machine problems remain. Taste tiles and internal pages need none.
4. **Show.** `vst.py board` and tell the client the question in the chat. A round without a
   required critique shows "I'm still checking"; never show a `Verdict: fix` round as final.
5. **Fix** what the critique names, run `round finish` and `review` again, then show it.

## Decision 1: About you

Goal: a one-page brief, written from the project and three short answers. Read the parts of
[strategy.md](../desks/strategy.md) that `next.read` names.

1. `vst.py start` (add `--open` for the board). Show `intro` once, as it is; it ends with the
   first question (what it is and who it is for), and `next` is `wait`.
2. After the answer, ask each line of `next.then_ask` **one at a time** (how it should feel,
   what it must not look like). Put your guess from the scan in each, and wait for each
   answer.
3. Write `records/brief.md`, then `vst.py step brief --question "Is this right?"`, show the
   page in a few lines and ask only "Is this right?"
4. When the client agrees, record both gates, with their own words in `--said`:
   ```
   vst.py decide --gate taste --chosen "quick path" --why "the client chose the short route" \
     --said "quick path: <their words about the feel they want>"
   vst.py decide --gate brief --chosen "brief v1" --why "client confirmed the one-page brief" \
     --said "quick path: <their words>"
   ```

Say: "I wrote one page about what you do and who it is for. If it reads right, I will make
three different directions. Is this right?"

## Decision 2: Pick a direction

Goal: three truly different directions, each already checked. Read only the parts of
[identity.md](../desks/identity.md) and [logo-methods.md](../library/logo-methods.md) that
`next.read` names. `vst.py palette` gives colours and `vst.py fonts find` fonts; open
[colour.md](../library/colour.md) or [fonts.md](../library/fonts.md) only if a question remains.

1. **Plan first, so the names never change.** Choose each direction's name, main colour and
   fonts (`vst.py fonts find --script latin --genre sans`), then write them once:
   ```
   vst.py directions plan directions-r01 --name A=Sturdy --name B=Open --name C=Spark \
     --color A=#7A2E1D --display A=archivo-black --text A=public-sans --note "A=Calm and plain" ...
   ```
   Its `tell_client` is the one font question: every direction by name, the families, the size,
   the source and the OFL. Ask it, then run `if_yes` (`--yes`) or `if_no`. Keep these names.
2. **Add the fonts to VectorCraft's own font library** (see "Fonts in VectorCraft" in
   [identity.md](../desks/identity.md)) and say so: "nothing goes into your system's font
   folders." Outline the names with `vectorcraft-cli convert IN.svg OUT.svg --outline-text`; a
   `warnings` entry about a missing or substituted font means stop and fix it.
3. **Draw three different marks** (construction method, type genre, colour temperature,
   density) as `work/directions-r01/a.svg`, `b.svg`, `c.svg`, with an optional `a-lockup.svg`.
   `vst.py directions sample directions-r01` makes each one's applied sample and returns the
   exact `vst.py round new` command: pick `--recommendation`, run it, then `round finish`,
   `review`, `critique`, `board`. Start the step with `vst.py step directions --question "Which
   one feels most like you?" --round directions-r01`.
4. Say what you would pick and why, in one or two sentences, and one line on each of the others.
   "you decide" is a fine answer: pick, say why, and record it as theirs to overturn.
5. When they choose, record the directions gate and the logo gate with the same choice:
   ```
   vst.py decide --gate directions --chosen Sturdy --shown Sturdy,Open,Spark \
     --why "fits the plain, trusted tone in the brief" --said "quick path: I like Sturdy" \
     --rejected-json '[{"option": "Open", "why": "too light"}]'
   vst.py decide --gate logo --chosen Sturdy --shown Sturdy \
     --why "the chosen direction's mark, checked at 16 px" --said "quick path: I like Sturdy"
   ```

Say: "Here are three different looks. I would pick Sturdy: it is calm and still reads clearly
when tiny. You decide, and I can adjust the one you pick."

## Decision 3: Approve your kit

Goal: the full kit, built and checked, shown once. Nothing is locked until the client says yes.

1. **Colours.** `vst.py palette --mood calm --write` (or `--from "#RRGGBB"`; `--neutral HEX`
   tints the neutrals). `palette --write` refuses if `colors` is locked. Set `identity.name`
   with `vst.py brand identity --name "..."`.
2. **Font roles.** `vst.py fonts fetch SLUG --role display --yes` (and `--role text`). The
   files are already there from Decision 2; nothing downloads again.
3. **Logo variants and rules.** Finish the variants in the palette's colours. Register each
   with `vst.py brand logo add mark --svg kit/logo/mark.svg` (repeat for `lockup`,
   `lockup-inverse`, and any optional `icon`, `lockup-ar`, `mark-mono`). Make PNG/PDF copies
   only if you want them:
   ```
   rsvg-convert -o kit/logo/<name>.png kit/logo/<name>.svg
   rsvg-convert -f pdf -o kit/logo/<name>.pdf kit/logo/<name>.svg
   ```
   Then set `vst.py brand logo rules --clear-space "Half the mark's height" --min-size 16`.
   This fills `logo.clear_space` and `logo.min_size_px` in `brand.json`.
4. **Type and voice.** `vst.py brand type-scale 14,16,20,28,40` and
   `vst.py brand voice --tone calm,plain --use "short sentences" --avoid hype`. Both can be
   adjusted later; `vst.py brand check` reports what is still empty.
5. **Draft tokens.** `vst.py tokens` writes `kit/tokens/` (colours, fonts, type sizes, motion).
6. **Draft the kit.** Start the kit round, then build everything for the client to see:
   ```
   vst.py step system --question "Do you approve this kit?" --round system-r01
   vst.py kit draft
   vst.py kit check
   ```
   `kit draft` writes `work/system-r01/brand-sheet.html`, `work/system-r01/launch/` and
   `work/system-r01/guidelines/`, creates a default `round.json` if the round has none, and
   builds the board. It runs `vst.py sheet system-r01 --brand`, `vst.py export launch --draft`
   and `vst.py guidelines --draft` for you. It needs no lock and never touches `deliveries/`.
   Read its `warnings` and `problems`; fix them. `kit check` names anything missing. The launch
   files and what no script can check are listed in [launch.md](../desks/launch.md).
7. **The kit round.** `vst.py sheet system-r01 --brand` is already run by `kit draft`; run the
   loop if you changed the files: `vst.py round finish system-r01`, `vst.py qa` on the launch
   files, `vst.py lint`, `vst.py review system-r01`, `vst.py critique system-r01`, then
   `vst.py board`. Say what you checked and what you could not, and what you recommend:
   "I recommend approving; you decide."
8. **When the client says yes**, one command does the approved build:
   ```
   vst.py kit approve --said "<their words>"
   ```
   It runs `tokens --approved`, locks `identity`, `colors`, `logo`, `typography` and `voice`,
   exports `deliveries/launch/`, builds `kit/guidelines/`, checks the locks and records the
   system and launch-essentials decisions. In other words it runs `vst.py decide --gate system`
   and `vst.py decide --gate packages --chosen launch-essentials` for you. If their answer was
   only “start”, “go” or “ok”, ask them to confirm the kit itself; the command warns about such
   a short approval. If it refuses, fix what it names and show the kit again. The underlying
   commands are
   `vst.py tokens --approved`, `vst.py lock colors`, `vst.py lock logo`,
   `vst.py lock typography`, `vst.py lock voice`, `vst.py lock identity`,
   `vst.py export launch` and `vst.py guidelines`; do not run them separately unless `kit
   approve` is not available.
9. **When the client says no**, change what they asked for and run steps 1 to 7 again. Nothing
   is locked yet, so there is nothing to unlock.
10. **Handover and what next.** If the client says “no finalize”, “stop”, “wait” or withdraws
    consent, stop and ask; do not run handover or write final files. Otherwise run
    `vst.py step handover --question "Anything missing before we finish?"`.
    `kit approve` already writes `brand/HANDOVER.md`, the kit READMEs and
    `brand/build/rebuild.sh`; run `vst.py handover` if you need to refresh them. Read the
    summary to the client, say where `deliveries/launch/` and `kit/guidelines/` are, and list
    placeholders and what could not be checked. Fix each `audit:` warning first (`vst.py audit`).

    After the kit, `kit approve`, `handover` and `status` return one recommendation in
    `tell_client` and a `next` of `{"action": "ask", "if_yes": ..., "if_no": ...}`. Say the
    `tell_client` line, ask the one question, then run `if_yes`, `if_no` or ("stop here") `if_stop`.
    Never list the whole catalogue. The first offer is **apply the brand**:

    ```
    vst.py package start apply-brand --round apply-r01
    # prepare the changed files in work/apply-r01/apply/ (never edit the project yet)
    vst.py apply plan --round apply-r01 --file index.html=work/apply-r01/apply/index.html
    # show the diff and ask; only after a clear yes, quote their words:
    vst.py apply run --round apply-r01 --said "<their words>"
    ```

    `apply plan` touches no project file. `apply run` is the one approval: it refuses before the
    kit is approved, refuses a bare "ok", "go" or "continue", and refuses a round that is
    already applied (undo it, or plan the change in a new round, so the first backup is kept).
    It backs up, copies only the approved files, records the change and never commits.
    `apply undo` restores. Do not edit the product's UI, menus, title screen, fonts or
    favicon by hand.

    Then branded screenshots, social posts, a landing page, an A4 PDF or a logo loop (which
    types get which package is in [after-kit.md](../packages/after-kit.md)). For a web app or
    browser game, capture it first:

    ```
    vst.py capture http://localhost:5173 --out work/store-r01/screen.png --width 1600 --height 900
    vst.py package start store-screenshots --round store-r01 --screenshot work/store-r01/screen.png --caption "..."
    vst.py package finish store-screenshots
    vst.py package approve store-screenshots --said "<their words>"
    vst.py package start social-posts --round social-r01 --screenshot work/social-r01/screen.png --caption "..."
    vst.py package finish social-posts
    vst.py package approve social-posts --said "<their words>"
    # before a landing page or PDF, write work/R/copy.json from the brief; see after-kit
    vst.py package start landing-page --round landing-r01 --copy work/landing-r01/copy.json
    vst.py package start one-page-pdf --round print-r01 --copy work/print-r01/copy.json
    vst.py package start motion-video --round motion-r01
    ```

    Use real screenshots or photos from a normal session, never mock-ups or demo/test builds: no
    demo banner, sample-data label or debug UI. Point `cta_url` at a real route or link (`#` warns);
    the PDF needs a full `https://` or `mailto:` address. The same rhythm applies to the landing
    page, PDF and motion loop. Sound, 3D, product screens, trailers, ad campaigns, larger print jobs
    and mobile app-store screenshot sizes are not available yet; say so plainly.

Say: "Here is your kit: logo, colours, type, guidelines and the launch files. I checked every
file. If you are happy, say yes and I will lock it so everything later matches. Or tell me what
to change."

If they ask for a change after the lock, say which part is locked, and only then
`vst.py unlock <part>`; make the change and run steps 5 to 8 again.

## Switching to the slower journey

If the client wants more say, or says "slow down", switch and carry on from the step you are in:

```
vst.py step <step> --mode full
```

The slower journey stops at every gate with more rounds (`vst.py step <step> --mode quick` goes
back). Nothing already recorded is lost. Say: "Of course. I will stop at each step and ask."

## Missing tools

The client does the installing; you never install software and never run `sudo`, not even to
test it. When `vst.py start` or `vst.py env` lists `missing_capabilities`, say in plain words what
each missing tool is for, then give the commands from `install_commands` as one copyable block
for their own terminal (from the project root). They type any password there, never in chat.
When they say it is done, run `vst.py env` and report what changed. `vst.py export launch` needs
`rsvg-convert`; it returns an error with the install command when it is missing, and writes
nothing. Turning a mark into a PNG to look at also needs it. Until then carry on with what works.

## What to say, always

- Plain words, one recommendation, and the question last: "I would pick B. You decide."
- Say what you checked and what you could not (for example, Arabic letter joining is judged
  by eye on the render).
- Never use Arabic text the client has not confirmed. Never download without a yes.
- Never offer a service marked next or later as if it exists. Say it is not ready yet.

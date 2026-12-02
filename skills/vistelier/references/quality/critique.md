# Critique: a fresh pair of eyes on every client-facing round

Run this before the client sees a round. Its job is to find the one thing that most needs fixing,
honestly. Praise is not the goal.

## How much review

- **No review: taste tiles and internal pages.** The scripted checks are enough; do not spend
  a model pass on them.
- **Short review: directions, logo, system and package first pieces.** Run
  `vst.py review ROUND`, answer its three questions, write one short critique. This is the
  default.
- **Scored review: only when the client asks for a deeper look.** Do the short review, then
  score the rubric below and add `--scores` to `vst.py critique`.

## When and who

After `vst.py round finish ROUND` and before `vst.py board`. `round finish` writes the contact
sheet, neighbour page, checks and `review.md`; `vst.py review ROUND` prints the machine facts and
the questions.

- **With subagents available**: start a fresh subagent. Give it only the brief, the sheet or
  rendered PNGs, this guide and the neighbours page. Do not give it your reasoning or your
  favourite.
- **Without subagents**: do a second pass yourself. Re-read the brief first, look at the sheet as
  if you had not made it, and say in the file that the critique was not independent.

## The rubric (scored review only)

Score each from 1 (poor) to 5 (strong), with one line of evidence:

1. **Fits the brief**: personality, audience and tone match what was agreed.
2. **Distinctive**: it looks like this project and no other.
3. **Legible small**: clear at 16 px, and in one colour.
4. **Consistent**: marks, type and colour feel like one family across directions or variants.
5. **Free of cliches**: none of the banned defaults in [identity.md](../desks/identity.md).
6. **Stands apart from the neighbours**: next to the neighbour page, it is not mistaken for
   another logo.

## The five tests

- **Swap test**: put a competitor's name on it. If it still fits, it is too generic.
- **Squint and small test**: at 16 px and blurred, is it still recognisable?
- **Read-fresh test**: what does a stranger see first? Name the object the shape most
  resembles. If it is an unintended one, rework the concept.
- **Neighbour test**: set it among the neighbours page. Does it stand apart?
- **Story test**: can the client say in one sentence why this shape is theirs?

## The file

Write it with:

```
vst.py critique ROUND --verdict ready|fix --note "what you checked, or the one fix" \
  [--scores "fits 4, distinctive 3, ..."] [--checked "Arabic joins by eye; ..."]
```

The command writes `work/<round>/critique.md`; its first line is exactly one of these:

```
Verdict: ready
```

or

```
Verdict: fix
```

`ready` is refused while machine problems remain. Use `--force` only after
fixing or when the machine warning is genuinely wrong, and say why in the note.

Use `Verdict: ready` only when every relevant score is at least 3 and no test fails. After
`fix`, correct the named thing, run `round finish` and `review` again. Never show the client a
round whose verdict is `fix`.

## Arabic

No script checks shaping. Look at the Arabic text on the sheet: letters join, dots sit in the
right places, nothing is cut off, and weight matches the Latin. Write down what you checked by
eye in `--checked`.

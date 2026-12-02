# Strategy desk: from three answers to a one-page brief

The brief is the page every later choice is checked against. Keep it short, honest and in words
the client would use themselves. The client may know nothing about design, so you ask about
their project and their people, never about "brand architecture" or "positioning statements".

## Before you ask anything

Run `vst.py scan` (or read `records/project.json`) and read the project's README, name,
description and any existing logo or colours. Write down your best guess for each answer below.
The client then corrects a guess, which is much easier than writing from nothing.

## The three questions

Ask them **one at a time**, in this order. Wait for the answer before the next one. Put your
guess in each, so the client only has to say "yes" or fix one word. `vst.py start` gives the
first question at the end of its `intro` and the other two in `next.then_ask`.

1. **What is it, and who is it for?** ("From your files, Example Project looks like a tool that
   helps small teams plan their week. Is that right, and who uses it?")
2. **How should it feel? Three words are enough.** If they are stuck, offer pairs to pick from:
   calm or loud, serious or friendly, plain or decorated.
3. **Is there anything it must not look like?** One example they dislike is enough. If they
   have none, say that is fine and move on.

Keep each question to one line. Never ask about "positioning", "brand values" or "audience
personas": ask about their project and their people in their own words.

If the project has a competitor set or neighbours in its category, ask for two or three names
and ask whether the client already has their logo files. If so, save those in
`records/references/` (SVG or PNG; for comparison only, never to copy). Never gather or fetch
real logos yourself. Keep the names and your notes about them in
`records/references/neighbours.md` (`.md` and `.txt` files there are ignored by
`vst.py neighbours`). Without client files, you draw plain convention sketches of what the
category's marks look like at the directions step (see "Neighbours" in
[journey.md](../method/journey.md)); the neighbour test in
[critique.md](../quality/critique.md) compares against those.

## Writing the brief

Write `records/brief.md`. One page, these headings, nothing else:

- **Positioning**: one or two sentences. What it is, for whom, and the one thing it does better
  or differently. Test it: if you swap in a competitor's name and it still reads true, it is too
  vague; sharpen it.
- **Audience**: who they are in two or three plain sentences, and what they need to feel.
- **Personality**: three to five words, each with a short meaning ("plain: no jargon, short
  sentences"). Choose words that exclude something.
- **Tone**: how it talks. Two or three rules for voice, with one example sentence.
- **What to avoid**: the client's dislikes, the cliches of the category, and the banned
  defaults in [identity.md](identity.md) unless the brief gives a reason for one.

If `records/taste.json` exists, start from it: its `lean` sets Personality and Tone, and its
`avoid` list goes into "What to avoid". Its `maybe_avoid` list came from a single wrong tile:
ask the client about each one before you add it.

Add a last line for success in the client's own words ("a stranger can tell what it is in five
seconds"). That line is what the critique checks against.

## Honesty

Never invent customers, numbers, prices, awards or testimonials. A fact you do not have is a
`[placeholder]` in square brackets, for example `[founding year]`, and it is added to
`records/placeholders.md`. Say in the chat which placeholders remain. Do not fill them with
plausible guesses.

A name pre-check is a courtesy, not legal advice: look for obvious clashes in the category and
say plainly that the client should have the name properly cleared before they rely on it.

## Quick path notes

In the quick path the brief is written from the answers and the scan, and recorded with
`vst.py decide --gate taste` and `--gate brief`, using `--said "quick path"` plus the client's
own words. Show the client the finished page, in a few lines, and ask only "Is this right?"
If they correct something, edit the page, add the revision date at the bottom and carry on.
See [journey.md](../method/journey.md) for the records and the slower route.

## Plain talk

- Say "who it is for", not "target audience".
- Say "how it should feel", not "brand personality archetype".
- Say "what we will not do", not "negative space".
- If you must use a design word, explain it in the same sentence.

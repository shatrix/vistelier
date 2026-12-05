# Logo construction methods

Six ways to build a mark. Pick by what the project is, not by taste alone. For each method the
notes say when it fits, how to build it as vector shapes (in VectorCraft, see
[identity.md](../desks/identity.md)), the traps, and how it usually fails the small test:
look at it at 16 px and blurred.

Always build from simple shapes with a fill, and keep the construction notes in the round
folder so a later round can adjust a measurement instead of redrawing.

For methods 1, 4, 5 and 6, `vst.py mark start ROUND A --method monogram` (or `grid`, `emblem`,
`abstract`) writes a starting shape drawn by code as `work/ROUND/a.svg`, with its 8 by 8 grid
in `a-construction.svg`: the canvas, the grid unit and gaps that read at 16 px. It is a
scaffold, not a mark. Change it into the direction's own idea; the review refuses a round while
a mark is still the unchanged starter. Lettermarks and wordmarks start from outlined type.

## 1. Monogram

One to three letters locked into one shape, often inside a container (a square, a shield).

- **Use when** the name is long, or the mark must sit in a small square (an app icon, an avatar).
- **Build** Choose the letters, set them in a sturdy typeface, outline them, then join,
  overlap or cut them so they share strokes. Keep one idea: shared stem, shared counter or a
  single cut.
- **Pitfalls** Two letters merely placed side by side are not a monogram. A letter in a circle
  is a banned default (see the banned defaults in identity.md). Awkward letter pairs read as
  another word.
- **Small test** Thin joins and interior gaps fill in; keep every gap at least 1/10 of the
  letter height.

## 2. Lettermark

The first letter, or the initials, drawn once and with character, standing alone.

- **Use when** the name is short and the first letter has a distinctive shape.
- **Build** Start from a typeface whose letter already has a feature (a sharp terminal, a
  round bowl). Outline, then change one thing on purpose: a cut, an extension, a rounded corner
  repeated everywhere.
- **Pitfalls** An unmodified letter in a font is only typing. Do not use a font that is
  over-familiar.
- **Small test** Holds up well; fails when the one feature depends on a hairline stroke.

## 3. Wordmark with one modified letter

The full name set in type, with one letter altered to carry the idea.

- **Use when** the name is the strongest asset and people will meet it in text.
- **Build** Pick a typeface that suits the personality, set the name, outline it, then change
  one letter: remove a bar, join two letters, replace a counter with a shape. Fix spacing by eye
  after outlining.
- **Pitfalls** Changing more than one letter becomes noise. A modification that makes the word
  harder to read has failed. Check every letter pair for gaps that are too wide or too tight.
- **Small test** Long names shrink badly; make a stacked or shortened version for small sizes.

## 4. Geometric symbol on a grid

A mark built from circles, squares and straight cuts on a visible construction grid.

- **Use when** the project wants to feel precise, technical or calm.
- **Build** Draw a grid (for example 8 by 8 units). Use a few shapes, snap every edge to the
  grid, then add or subtract one shape. Keep stroke widths equal to one grid unit.
- **Pitfalls** Too many shapes give a generic abstract badge. Perfect geometry looks stiff;
  adjust optically (circles are drawn a little larger than squares to look equal).
- **Small test** Good, since solid geometry survives scaling. Fails if the idea needs three or
  more thin lines to read.

## 5. Emblem

Name and symbol locked into one badge, seal or crest.

- **Use when** heritage, craft, a place or a community is the story.
- **Build** Choose the container shape, set the name along or inside it, add one symbol. Make
  a simplified version without the small text for sizes below 64 px.
- **Pitfalls** Detail piles up. Ring text becomes unreadable fast. Avoid ornaments copied from
  existing crests.
- **Small test** Weakest of the six: always supply a mark-only fallback.

## 6. Abstract mark from the project's story

A shape taken from one true fact about the project (a place, a process, a founding moment,
the way the product works), simplified until it is no longer a picture.

- **Use when** nothing else is distinctive and the story has a clear image.
- **Build** Write the story in one sentence. List three concrete things in it. Draw the
  simplest shape for each, combine two, and reduce until three or four shapes remain.
- **Pitfalls** Drawing the literal object (a cart for shopping) is a banned default. If the
  client cannot say in one sentence why the shape is theirs, it has failed the story test.
- **Small test** Depends on reduction. If the idea needs interior detail, remove the detail.

## Choosing and mixing

For three directions, use three different methods, for example a wordmark with one modified
letter, a geometric symbol and an abstract mark. A lockup pairs a mark with a wordmark; build
the mark to work alone first.

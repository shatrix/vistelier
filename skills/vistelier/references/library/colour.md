# Colour: moods, roles and contrast

Use `vst.py palette` to build a palette that passes contrast by construction. Tested with
Vistelier 0.4.0 and Python 3.14.

```
vst.py palette --mood calm
vst.py palette --from "#2E6A8A"
vst.py palette --mood calm --write      # saves into brand.json (refused if colors is locked)
```

Give exactly one of `--mood` or `--from`. Without `--write` nothing is saved.

## The eight moods

Each preset is a hue, a strength of colour and a second hue for the accent.

| Mood | Feel | Primary looks like |
|---|---|---|
| `calm` | quiet, clear, trustworthy | soft steel blue, with an indigo accent |
| `bold` | strong, urgent, confident | deep red, with a teal-green accent |
| `warm` | friendly, human, inviting | burnt orange, with a red accent |
| `fresh` | clean, healthy, light | green, with a blue-teal accent |
| `serious` | professional, careful, formal | slate blue, with a purple accent |
| `playful` | lively, fun, creative | magenta, with an amber accent |
| `natural` | earthy, grounded, organic | moss green, with a teal accent |
| `luxurious` | refined, rich, restrained | muted violet, with an olive accent |

Pick one that fits the direction, then judge the result by eye. Two directions should differ in
colour temperature (see [identity.md](../desks/identity.md)).

## Starting from a colour the client has

`--from HEX` keeps the **hue and chroma** (the colour and its strength) of the given colour but
sets **lightness** so that contrast passes. The exact primary may therefore shift. Pure yellow
`#FFFF00`, for example, becomes a dark olive as the primary, because bright yellow cannot carry
text. Tell the client this in plain words and show them the result: "Your yellow is still the
feeling of the brand, but a darker version is used for buttons and text so it is readable."
Very grey colours get a neutral blue hue.

## A second colour for the neutrals

By default the neutral roles (`background`, `surface`, `text`, `muted` and their `dark-`
versions) carry a faint tint of the primary's hue, so a coral primary gives warm greys. When
the brand has a second colour for its greys, such as a navy, give it with `--neutral`:

```
vst.py palette --from "#FF6F61" --neutral "#1B2A4A"
```

The neutral roles then take their hue and tint from the navy; the primary, accent, success
and error stay as they were. Contrast is guaranteed by the same rules. Without `--neutral`
the result is exactly as before. Tested with Vistelier 0.4.0 and Python 3.14.4.

## Roles

| Role | Use |
|---|---|
| `background` | page background |
| `surface` | cards, panels, raised areas |
| `text` | body text |
| `muted` | secondary text and captions |
| `primary` | main brand colour: headlines, buttons, the logo |
| `on-primary` | text and icons placed on the primary colour |
| `accent` | links and highlights |
| `success` | success messages |
| `error` | error messages |

## Light and dark

The result has a `light` set and a `dark` set. With `--write`, the light roles are stored as
`background`, `text`, and so on, and the dark roles as `dark-background`, `dark-text`, and so
on. The dark set uses a dark background with lighter text and a lighter primary; it is not an
inversion. `export launch` uses `dark-background` for the dark README header.

## Contrast minimums

Written into `contrast_pairs` and checked by `vst.py tokens --approved`:

| Foreground | Background | Minimum |
|---|---|---|
| text | background | 4.5 |
| text | surface | 4.5 |
| muted | background | 4.5 |
| muted | surface | 4.5 |
| on-primary | primary | 4.5 |
| primary | background | 3.0 |
| accent | background | 3.0 |
| success | background | 3.0 |
| error | background | 3.0 |

4.5 is for reading text; 3.0 is for large text and graphics such as icons and buttons.

## Using colour well

- One dominant colour, one accent, plenty of neutral. Do not use every role at equal weight.
- Avoid partial opacity in logos. A half-transparent colour turns muddy on a dark background and
  fades on white. Pick a solid, lighter colour and keep it as a brand role instead.
- Colour alone must not carry meaning (error and success also need words or icons).
- Do not use the purple-blue gradient default.
- Once the client approves, lock `colors`; changes then go through `vst.py unlock colors`.

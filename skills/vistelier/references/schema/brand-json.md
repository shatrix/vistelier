# brand.json

The brand file lives in the workspace (`brand/brand.json`). It is plain JSON, written with
sorted keys and two-space indents. Every section is always present; unfinished sections are
empty, not missing.

## Stages

- **draft**: types and hex formats only. An empty skeleton is a valid draft.
- **approved**: the draft checks, plus (run by `vst.py tokens --approved`)
  - `identity.name` is not empty;
  - `colors` has the roles `primary`, `accent`, `surface` and `text`;
  - `typography.families` has at least one family, and every family has a non-empty `licence`;
  - every pair in `contrast_pairs` names defined roles and meets its `min`.

## Fields

| Key | Shape |
|---|---|
| `schema` | The number `1`. |
| `identity` | `name`, `spelling`, `tagline`, `story`: all text. `spelling` is how the name is written in running text. |
| `colors` | `{role: {"hex", "name", "use"}}`. `hex` is `#RGB` or `#RRGGBB`, any case; token files store `#RRGGBB` in upper case. Roles are free names; four are required when approving. |
| `contrast_pairs` | `[{"fg": role, "bg": role, "min": number}]`. The WCAG 2.x ratio of `fg` on `bg` must be at least `min` (4.5 for body text, 3 for large text). |
| `typography` | `{"families": [{"family", "role", "weights", "licence", "files"}], "scale": [int]}`. `role` is `display`, `text` or `mono`; `weights` are whole numbers; `files` are paths inside the workspace; `scale` is the type sizes in px, small to large. |
| `logo` | `{"variants": {name: {"svg", "png"?, "pdf"?}}, "clear_space": text, "min_size_px": int}`. Variant paths are inside the workspace. `svg` is required; `png` and `pdf` are optional, but any path given must exist before `lock logo`. |
| `voice` | `{"tone": [text], "use": [text], "avoid": [text]}`. |
| `imagery` | `{"style": text, "never": [text]}`. |
| `motion` | `{"easing": {name: text}, "durations": {name: seconds}}`. |
| `sound` | `{"loudness_lufs": number, "true_peak_dbtp": number}`. |

Numbers may be whole or fractional; `true` and `false` are not numbers.

## Contrast

Relative luminance uses the WCAG 2.x formula on sRGB channels. The ratio is
`(L1 + 0.05) / (L2 + 0.05)` with `L1` the lighter colour, so it does not depend on which colour
is foreground. Black on white is 21:1.

## Example

```json
{
  "colors": {
    "accent": {"hex": "#0B5FFF", "name": "Signal Blue", "use": "Links and key actions"},
    "primary": {"hex": "#12263A", "name": "Deep Navy", "use": "Headlines and the logo"},
    "surface": {"hex": "#FFFFFF", "name": "Paper", "use": "Page background"},
    "text": {"hex": "#1A1A1A", "name": "Ink", "use": "Body text"}
  },
  "contrast_pairs": [
    {"bg": "surface", "fg": "text", "min": 7.0},
    {"bg": "surface", "fg": "accent", "min": 4.5}
  ],
  "identity": {
    "name": "Example Project",
    "spelling": "Example Project",
    "story": "A small studio that makes calm, readable things.",
    "tagline": "Clear by default"
  },
  "imagery": {"never": ["stock handshakes"], "style": "Natural light, plain backgrounds"},
  "logo": {
    "clear_space": "Height of the first letter on every side",
    "min_size_px": 24,
    "variants": {
      "primary": {"png": "kit/logo/primary.png", "svg": "kit/logo/primary.svg"}
    }
  },
  "motion": {
    "durations": {"fast": 0.15, "slow": 0.4},
    "easing": {"standard": "cubic-bezier(0.2, 0, 0, 1)"}
  },
  "schema": 1,
  "sound": {"loudness_lufs": -16.0, "true_peak_dbtp": -1.0},
  "typography": {
    "families": [
      {"family": "Example Sans", "files": ["kit/type/ExampleSans-Regular.woff2"],
       "licence": "SIL OFL 1.1", "role": "text", "weights": [400, 700]}
    ],
    "scale": [12, 14, 16, 20, 28, 40]
  },
  "voice": {"avoid": ["jargon"], "tone": ["plain", "warm"], "use": ["short sentences"]}
}
```

"""Palette builder: OKLCH colour maths with contrast guaranteed by moving lightness."""
import math
from pathlib import Path

from .brandfile import load_brand
from .cli_util import UserError
from .color import contrast_ratio, normalize_hex, parse_hex
from .state import load_state, write_record

ROLES = ("background", "surface", "text", "muted", "primary", "on-primary",
         "accent", "success", "error")

# mood -> (base hue in degrees, base chroma, accent hue offset in degrees)
MOOD_TABLE = {
    "calm": (235.0, 0.08, 40.0),
    "bold": (25.0, 0.20, 150.0),
    "warm": (55.0, 0.14, -30.0),
    "fresh": (160.0, 0.13, 60.0),
    "serious": (260.0, 0.07, 30.0),
    "playful": (330.0, 0.18, 90.0),
    "natural": (135.0, 0.09, 45.0),
    "luxurious": (300.0, 0.08, 180.0),
}
MOODS = tuple(MOOD_TABLE)

USES = {
    "background": "Page background",
    "surface": "Cards, panels and other raised areas",
    "text": "Body text",
    "muted": "Secondary text and captions",
    "primary": "Main brand colour: headlines, buttons and the logo",
    "on-primary": "Text and icons placed on the primary colour",
    "accent": "Links and highlights",
    "success": "Success messages",
    "error": "Error messages",
}

# (fg, bg, minimum ratio); the guarantee, in this order.
PAIRS = (("text", "background", 4.5), ("text", "surface", 4.5),
         ("muted", "background", 4.5), ("muted", "surface", 4.5),
         ("on-primary", "primary", 4.5), ("primary", "background", 3.0),
         ("accent", "background", 3.0), ("success", "background", 3.0),
         ("error", "background", 3.0))

_STEP = 0.004


# --- sRGB <-> OKLab (Bjorn Ottosson's published matrices) ---

def _to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _from_linear(c: float) -> float:
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def _oklab_to_linear(L: float, a: float, b: float) -> tuple[float, float, float]:
    l_ = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m_ = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s_ = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return (4.0767416621 * l_ - 3.3077115913 * m_ + 0.2309699292 * s_,
            -1.2684380046 * l_ + 2.6097574011 * m_ - 0.3413193965 * s_,
            -0.0041960863 * l_ - 0.7034186147 * m_ + 1.7076147010 * s_)


def _hex_to_oklch(s: str) -> tuple[float, float, float]:
    r, g, b = (_to_linear(v / 255) for v in parse_hex(s))
    l_ = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m_ = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s_ = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    L = 0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_
    a = 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_
    bb = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_
    return L, math.hypot(a, bb), math.degrees(math.atan2(bb, a)) % 360


def _in_gamut(L: float, C: float, h: float) -> bool:
    a, b = C * math.cos(math.radians(h)), C * math.sin(math.radians(h))
    return all(-1e-6 <= v <= 1 + 1e-6 for v in _oklab_to_linear(L, a, b))


def to_hex(L: float, C: float, h: float) -> str:
    """OKLCH to "#RRGGBB"; out-of-gamut colours lose chroma until they fit."""
    L = min(1.0, max(0.0, L))
    if not _in_gamut(L, C, h):
        lo, hi = 0.0, C
        for _ in range(30):
            mid = (lo + hi) / 2
            if _in_gamut(L, mid, h):
                lo = mid
            else:
                hi = mid
        C = lo
    a, b = C * math.cos(math.radians(h)), C * math.sin(math.radians(h))
    rgb = (min(1.0, max(0.0, _from_linear(max(0.0, v)))) for v in _oklab_to_linear(L, a, b))
    r, g, bl = (round(v * 255) for v in rgb)
    return f"#{r:02X}{g:02X}{bl:02X}"


def _fit(L: float, C: float, h: float, against: list[tuple[str, float]], direction: int) -> str:
    """Move L (direction -1 darker, +1 lighter) until every (background, minimum) holds."""
    while True:
        hx = to_hex(L, C, h)
        if all(contrast_ratio(hx, bg) >= need for bg, need in against):
            return hx
        if not 0.0 < L < 1.0:
            return "#000000" if direction < 0 else "#FFFFFF"
        L += direction * _STEP


def _on_color(L: float, C: float, h: float, bg: str) -> str:
    """Text colour for a coloured fill: near-white or near-black, whichever can reach 4.5."""
    white = contrast_ratio("#FFFFFF", bg) >= contrast_ratio("#000000", bg)
    return _fit(0.99 if white else 0.2, C, h, [(bg, 4.5)], 1 if white else -1)


def _set(dark: bool, hue: float, chroma: float, offset: float, base_l: float,
         n_hue: float, n_chroma: float) -> dict:
    """One set of roles; the neutral roles (background, surface, text, muted) take n_hue and
    n_chroma, which are the primary's own unless a neutral colour was given."""
    sign = 1 if dark else -1  # text moves lighter on dark backgrounds
    neutral = min(n_chroma, 0.02)
    bg = to_hex(0.18 if dark else 0.985, neutral / 2, n_hue)
    surface = to_hex(0.23 if dark else 0.955, neutral / 2, n_hue)
    both = [(bg, 4.5), (surface, 4.5)]
    text = _fit(0.94 if dark else 0.22, neutral, n_hue, both, sign)
    muted = _fit(0.72 if dark else 0.45, neutral, n_hue, both, sign)
    primary_l = min(0.8, max(0.65, base_l)) if dark else min(0.6, max(0.35, base_l))
    on_bg = [(bg, 3.0)]
    primary = _fit(primary_l, chroma, hue, on_bg, sign)
    pl, pc, ph = _hex_to_oklch(primary)
    return {
        "background": bg, "surface": surface, "text": text, "muted": muted,
        "primary": primary, "on-primary": _on_color(pl, min(pc, 0.03), ph, primary),
        "accent": _fit(0.75 if dark else 0.5, max(chroma, 0.1), (hue + offset) % 360, on_bg, sign),
        "success": _fit(0.75 if dark else 0.5, 0.14, 145.0, on_bg, sign),
        "error": _fit(0.72 if dark else 0.5, 0.17, 25.0, on_bg, sign),
    }


def make_palette(mood: str | None = None, from_hex: str | None = None,
                 neutral_hex: str | None = None) -> dict:
    """The light and dark sets and the contrast pairs. neutral_hex, when given, sets the hue
    and tint of the neutral roles instead of the primary (a navy for the greys, say)."""
    if (mood is None) == (from_hex is None):
        raise UserError("give exactly one of a mood or a starting colour")
    if mood is not None:
        if mood not in MOOD_TABLE:
            raise UserError(f"unknown mood {mood!r}; choose one of: " + ", ".join(MOODS))
        hue, chroma, offset = MOOD_TABLE[mood]
        base_l = 0.5
    else:
        try:
            base_l, c, hue = _hex_to_oklch(normalize_hex(from_hex))
        except ValueError:
            raise UserError(f"{from_hex!r} is not a hex colour like #1A2B3C") from None
        if c < 0.01:
            hue = 250.0  # a grey has no hue; pick a neutral blue-ish one
        chroma, offset = min(0.25, max(c, 0.06)), 150.0
    n_hue, n_chroma = hue, chroma
    if neutral_hex is not None:
        try:
            _, n_chroma, n_hue = _hex_to_oklch(normalize_hex(neutral_hex))
        except ValueError:
            raise UserError(f"--neutral {neutral_hex!r} is not a hex colour like #1A2B3C") from None
    light = _set(False, hue, chroma, offset, base_l, n_hue, n_chroma)
    dark = _set(True, hue, chroma, offset, base_l, n_hue, n_chroma)
    return {"light": light, "dark": dark,
            "contrast_pairs": [{"fg": f, "bg": b, "min": m} for f, b, m in PAIRS]}


def write_palette(ws: Path, result: dict) -> list[str]:
    """Write the light set, the dark set (as dark-<role>) and the pairs into brand.json."""
    ws = Path(ws)
    if "colors" in load_state(ws).get("locks", {}):
        raise UserError("colors is locked; run: vst.py unlock colors, then write the palette")
    path = ws / "brand.json"
    brand = load_brand(path)
    colors = brand.get("colors", {})
    if not isinstance(colors, dict):
        raise UserError(f"{path}: colors must be an object")
    for role in ROLES:
        colors[role] = {"hex": result["light"][role], "name": role, "use": USES[role]}
        colors[f"dark-{role}"] = {"hex": result["dark"][role], "name": f"dark-{role}",
                                  "use": USES[role] + " (dark mode)"}
    brand["colors"] = colors
    brand["contrast_pairs"] = result["contrast_pairs"]
    write_record(path, brand)
    return ["brand.json"]

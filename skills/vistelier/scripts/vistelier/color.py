"""Hex colour parsing and WCAG 2.x contrast maths."""
import re

_HEX = re.compile(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})")


def parse_hex(s: str) -> tuple[int, int, int]:
    """Parse "#RGB" or "#RRGGBB" (any case) into (r, g, b); ValueError otherwise."""
    if not isinstance(s, str) or not _HEX.fullmatch(s):
        raise ValueError(f"not a hex colour like #1A2B3C: {s!r}")
    digits = s[1:]
    if len(digits) == 3:
        digits = "".join(c * 2 for c in digits)
    return int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16)


def normalize_hex(s: str) -> str:
    r, g, b = parse_hex(s)
    return f"#{r:02X}{g:02X}{b:02X}"


def _channel(v: int) -> float:
    c = v / 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def _luminance(s: str) -> float:
    r, g, b = parse_hex(s)
    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def contrast_ratio(a: str, b: str) -> float:
    """WCAG contrast ratio (L1 + 0.05) / (L2 + 0.05), lighter colour first; symmetric."""
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)

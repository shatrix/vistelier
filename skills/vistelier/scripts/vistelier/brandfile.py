"""Load and validate brand.json (schema documented in references/schema/brand-json.md)."""
import math
from decimal import ROUND_DOWN, Decimal
from pathlib import Path
from typing import Any, Literal

from .cli_util import UserError, read_json
from .color import contrast_ratio, parse_hex

REQUIRED_ROLES = ("primary", "accent", "surface", "text")
FONT_ROLES = ("display", "text", "mono")
TOP_LEVEL = ("schema", "identity", "colors", "contrast_pairs", "typography",
             "logo", "voice", "imagery", "motion", "sound")


def load_brand(path: Path) -> dict:
    data = read_json(path)
    if not isinstance(data, dict):
        raise UserError(f"{path}: brand.json must be a JSON object")
    return data


def _is_str(v: Any) -> bool:
    return isinstance(v, str)


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v: Any) -> bool:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return False
    try:
        return math.isfinite(float(v))  # NaN, Infinity and ints too big for a float are not numbers
    except OverflowError:
        return False


def _is_str_list(v: Any) -> bool:
    return isinstance(v, list) and all(_is_str(x) for x in v)


def _section(data: dict, key: str, errors: list[str]) -> dict | None:
    value = data.get(key)
    if not isinstance(value, dict):
        errors.append(f"{key} must be an object" if key in data else f"{key} is missing")
        return None
    return value


def _check_fields(obj: dict, where: str, checks: dict, errors: list[str]) -> None:
    for key, (test, kind) in checks.items():
        if key not in obj:
            errors.append(f"{where}.{key} is missing")
        elif not test(obj[key]):
            errors.append(f"{where}.{key} must be {kind}")


def _check_types(data: dict, errors: list[str]) -> None:
    for key in TOP_LEVEL:
        if key not in data:
            errors.append(f"{key} is missing")
    if "schema" in data and not (_is_int(data["schema"]) and data["schema"] == 1):
        errors.append("schema must be 1")

    if (s := _section(data, "identity", errors)) is not None:
        _check_fields(s, "identity", {k: (_is_str, "text")
                                      for k in ("name", "spelling", "tagline", "story")}, errors)

    if (s := _section(data, "colors", errors)) is not None:
        for role, spec in s.items():
            if not isinstance(spec, dict):
                errors.append(f"colors.{role} must be an object")
                continue
            _check_fields(spec, f"colors.{role}",
                          {"name": (_is_str, "text"), "use": (_is_str, "text")}, errors)
            hex_value = spec.get("hex")
            try:
                parse_hex(hex_value)
            except ValueError:
                errors.append(f"colors.{role}.hex must be a hex colour like #1A2B3C, "
                              f"not {hex_value!r}")

    pairs = data.get("contrast_pairs")
    if "contrast_pairs" in data and not isinstance(pairs, list):
        errors.append("contrast_pairs must be a list")
    elif isinstance(pairs, list):
        for i, pair in enumerate(pairs):
            where = f"contrast_pairs[{i}]"
            if not isinstance(pair, dict):
                errors.append(f"{where} must be an object")
                continue
            _check_fields(pair, where, {"fg": (_is_str, "a colour role"),
                                        "bg": (_is_str, "a colour role"),
                                        "min": (_is_num, "a number")}, errors)

    if (s := _section(data, "typography", errors)) is not None:
        fams = s.get("families")
        if not isinstance(fams, list):
            errors.append("typography.families must be a list")
        else:
            for i, fam in enumerate(fams):
                where = f"typography.families[{i}]"
                if not isinstance(fam, dict):
                    errors.append(f"{where} must be an object")
                    continue
                _check_fields(fam, where, {
                    "family": (_is_str, "text"), "licence": (_is_str, "text"),
                    "role": (lambda v: v in FONT_ROLES, "one of display, text, mono"),
                    "weights": (lambda v: isinstance(v, list) and all(map(_is_int, v)),
                                "a list of whole numbers"),
                    "files": (_is_str_list, "a list of paths")}, errors)
        if not (isinstance(s.get("scale"), list) and all(map(_is_int, s["scale"]))):
            errors.append("typography.scale must be a list of whole numbers")

    if (s := _section(data, "logo", errors)) is not None:
        _check_fields(s, "logo", {"clear_space": (_is_str, "text"),
                                  "min_size_px": (_is_int, "a whole number")}, errors)
        variants = s.get("variants")
        if not isinstance(variants, dict):
            errors.append("logo.variants must be an object")
        else:
            for name, spec in variants.items():
                where = f"logo.variants.{name}"
                if not isinstance(spec, dict):
                    errors.append(f"{where} must be an object")
                else:
                    _check_fields(spec, where, {"svg": (_is_str, "a path")}, errors)
                    for k in ("png", "pdf"):  # optional: the quick path may register svg only
                        if k in spec and not _is_str(spec[k]):
                            errors.append(f"{where}.{k} must be a path")

    if (s := _section(data, "voice", errors)) is not None:
        _check_fields(s, "voice", {k: (_is_str_list, "a list of text")
                                   for k in ("tone", "use", "avoid")}, errors)

    if (s := _section(data, "imagery", errors)) is not None:
        _check_fields(s, "imagery", {"style": (_is_str, "text"),
                                     "never": (_is_str_list, "a list of text")}, errors)

    if (s := _section(data, "motion", errors)) is not None:
        _check_fields(s, "motion", {
            "easing": (lambda v: isinstance(v, dict) and all(map(_is_str, v.values())),
                       "an object of text"),
            "durations": (lambda v: isinstance(v, dict) and all(
                _is_num(x) and x >= 0 for x in v.values()),
                          "an object of seconds, each 0 or more")}, errors)

    if (s := _section(data, "sound", errors)) is not None:
        _check_fields(s, "sound", {"loudness_lufs": (_is_num, "a number"),
                                   "true_peak_dbtp": (_is_num, "a number")}, errors)


def _valid_hex(spec: Any) -> bool:
    try:
        parse_hex(spec["hex"])
        return True
    except (ValueError, KeyError, TypeError):
        return False


def _check_approved(data: dict, errors: list[str]) -> None:
    identity = data.get("identity")
    if isinstance(identity, dict) and _is_str(identity.get("name")) \
            and not identity["name"].strip():
        errors.append("identity.name must not be empty")

    colors = data.get("colors") if isinstance(data.get("colors"), dict) else {}
    for role in REQUIRED_ROLES:
        if role not in colors:
            errors.append(f"colors.{role} is required to approve the brand")

    typo = data.get("typography")
    fams = typo.get("families") if isinstance(typo, dict) else None
    fams = [f for f in fams if isinstance(f, dict)] if isinstance(fams, list) else []
    if not fams:
        errors.append("typography needs at least one family to approve the brand")
    for i, fam in enumerate(fams):
        if _is_str(fam.get("licence")) and not fam["licence"].strip():
            errors.append(f"typography.families[{i}].licence must not be empty")

    pairs = data.get("contrast_pairs")
    for i, pair in enumerate(pairs if isinstance(pairs, list) else []):
        if not (isinstance(pair, dict) and _is_str(pair.get("fg")) and _is_str(pair.get("bg"))
                and _is_num(pair.get("min"))):
            continue
        fg, bg = pair["fg"], pair["bg"]
        missing = [r for r in (fg, bg) if r not in colors]
        for role in missing:
            errors.append(f"contrast_pairs[{i}] names the colour role {role!r}, "
                          "which is not defined in colors")
        if missing or not (_valid_hex(colors[fg]) and _valid_hex(colors[bg])):
            continue
        ratio = contrast_ratio(colors[fg]["hex"], colors[bg]["hex"])
        if ratio < pair["min"]:
            errors.append(_contrast_message(fg, bg, ratio, pair["min"]))


def _contrast_message(fg: str, bg: str, ratio: float, minimum: float) -> str:
    # Truncate, never round: 4.496 must not read "4.50 below 4.5".
    shown = Decimal(ratio).quantize(Decimal("0.001"), rounding=ROUND_DOWN)
    return f"contrast of {fg} on {bg} is {shown}:1, below the required {minimum}:1"


def validate_brand(data: dict, stage: Literal["draft", "approved"]) -> list[str]:
    """Return error sentences; an empty list means the brand is valid at this stage."""
    if stage not in ("draft", "approved"):
        raise ValueError(f"unknown stage {stage!r}")
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["brand.json must be a JSON object"]
    _check_types(data, errors)
    if stage == "approved":
        _check_approved(data, errors)
    return errors

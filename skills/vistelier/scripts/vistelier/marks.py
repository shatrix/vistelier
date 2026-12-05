"""Starting shapes for a mark, drawn by code on a construction grid.

A starting shape is a scaffold, not a logo: the right canvas, a grid unit, gaps that survive
16 px and solid fills. The model changes it into the direction's own idea. The review refuses
a mark that is still byte for byte the starter, so a scaffold never reaches the client.
"""
import hashlib
import json
import re
import shlex
from pathlib import Path

from . import board, journey
from .cli_util import UserError, read_json
from .color import normalize_hex
from .state import _write_atomic

SIZE = 96
UNIT = 12  # an 8 by 8 grid; one unit is 1/8 of the height, above the 1/10 smallest gap
STARTERS = "starters.json"
_ID = re.compile(r"^[A-F]$")

# Method: (logo-methods.md heading, path data on the 96 grid, fill rule, what to change)
METHODS = {
    "grid": ("4. Geometric symbol on a grid",
             "M84 48A36 36 0 1 1 12 48A36 36 0 1 1 84 48Z M48 12H84V48H48Z", "evenodd",
             "a circle with one square laid over a quarter; keep one addition or subtraction, "
             "snap every edge to the grid"),
    "monogram": ("1. Monogram",
                 "M30 12H66A18 18 0 0 1 84 30V66A18 18 0 0 1 66 84H30A18 18 0 0 1 12 66V30"
                 "A18 18 0 0 1 30 12Z M42 24H54V72H42Z", "evenodd",
                 "a container with one shared stem cut out; build the outlined letters on "
                 "either side of the stem"),
    "emblem": ("5. Emblem",
               "M84 48A36 36 0 1 1 12 48A36 36 0 1 1 84 48Z M72 48A24 24 0 1 0 24 48"
               "A24 24 0 1 0 72 48Z M60 48A12 12 0 1 1 36 48A12 12 0 1 1 60 48Z", "evenodd",
               "a ring one unit wide around one symbol; replace the disc with the symbol and "
               "keep a mark-only version for small sizes"),
    "abstract": ("6. Abstract mark from the project's story",
                 "M48 30A18 18 0 1 1 12 30A18 18 0 1 1 48 30Z M60 12H84V84H60Z "
                 "M12 84A18 18 0 0 1 48 84Z", "nonzero",
                 "three simple shapes, each standing for one concrete thing in the story; "
                 "combine two and reduce to three or four shapes"),
}
TYPE_METHODS = {"lettermark": "2. Lettermark",
                "wordmark": "3. Wordmark with one modified letter"}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _mark_svg(method: str, color: str) -> str:
    _, d, rule, _ = METHODS[method]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SIZE} {SIZE}" '
            f'width="{SIZE}" height="{SIZE}">\n'
            f'  <path d="{d}" fill="{color}" fill-rule="{rule}"/>\n</svg>\n')


def _construction_svg(method: str, color: str) -> str:
    _, d, rule, change = METHODS[method]
    lines = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-6 -6 {SIZE + 12} {SIZE + 12}" '
             f'width="{(SIZE + 12) * 4}" height="{(SIZE + 12) * 4}">',
             f"  <!-- {method}: {change}. Grid unit {UNIT} of {SIZE}; keep every gap and "
             f"stroke at least {UNIT} wide; keep the shape inside the dashed square. -->",
             f'  <rect x="-6" y="-6" width="{SIZE + 12}" height="{SIZE + 12}" fill="#FFFFFF"/>',
             f'  <path d="{d}" fill="{color}" fill-opacity="0.85" fill-rule="{rule}"/>',
             '  <g fill="none" stroke="#9AA3AD" stroke-width="0.4">']
    for i in range(0, SIZE + 1, UNIT):
        lines.append(f'    <path d="M{i} 0V{SIZE}M0 {i}H{SIZE}"/>')
    lines += ["  </g>",
              f'  <rect x="{UNIT}" y="{UNIT}" width="{SIZE - 2 * UNIT}" '
              f'height="{SIZE - 2 * UNIT}" fill="none" stroke="#D04A2F" stroke-width="0.6" '
              'stroke-dasharray="2 2"/>',
              "</svg>", ""]
    return "\n".join(lines)


def _color(ws: Path, round_id: str, opt_id: str, given: str | None) -> str:
    if given:
        try:
            return normalize_hex(given)
        except ValueError:
            raise UserError(f"{given!r} is not a colour like #1A2B3C") from None
    from . import directions
    plan = directions.load_plan(ws, round_id)
    for opt in (plan or {}).get("options", []):
        if opt.get("id") == opt_id:
            return opt["color"]
    try:
        brand = read_json(ws / "brand.json")
        primary = brand.get("colors", {}).get("primary") if isinstance(brand, dict) else None
        return normalize_hex(primary) if isinstance(primary, str) else "#222222"
    except (UserError, ValueError, AttributeError):
        return "#222222"


def load_starters(ws: Path, round_id: str) -> dict:
    path = Path(ws) / "work" / round_id / STARTERS
    if not path.is_file():
        return {}
    try:
        data = read_json(path)
    except UserError:
        return {}
    return data if isinstance(data, dict) else {}


def unchanged(ws: Path, round_id: str) -> dict[str, str]:
    """{option id: file} for marks that are still exactly their starting shape."""
    folder = Path(ws) / "work" / round_id
    out = {}
    for opt_id, entry in sorted(load_starters(ws, round_id).items()):
        if not isinstance(entry, dict) or not isinstance(entry.get("file"), str):
            continue
        path = folder / entry["file"]
        if path.is_file() and not path.is_symlink() and _sha(path) == entry.get("sha256"):
            out[opt_id] = entry["file"]
    return out


def start(ws: Path, round_id: str, opt_id: str, method: str, color: str | None = None) -> dict:
    ws = Path(ws)
    if not _ID.match(opt_id or ""):
        raise UserError("the option is one capital letter from A to F, such as A")
    if method in TYPE_METHODS:
        raise UserError(f"a {method} starts from the font, not a shape: set the letters, "
                        "outline them in VectorCraft (identity.md, Building in VectorCraft), "
                        f"then follow logo-methods.md, {TYPE_METHODS[method]}")
    if method not in METHODS:
        raise UserError("--method must be one of: " + ", ".join(sorted(METHODS)))
    name = f"{opt_id.lower()}.svg"
    mark = board.round_output(ws, round_id, name)
    if mark.exists():
        raise UserError(f"work/{round_id}/{name} already exists; a starting shape never "
                        "replaces a drawn mark")
    sketch = board.round_output(ws, round_id, f"{opt_id.lower()}-construction.svg")
    record = board.round_output(ws, round_id, STARTERS)
    fill = _color(ws, round_id, opt_id, color)
    mark.parent.mkdir(parents=True, exist_ok=True)
    _write_atomic(mark, _mark_svg(method, fill))
    _write_atomic(sketch, _construction_svg(method, fill))
    starters = load_starters(ws, round_id)
    warnings = [f"{other} also starts from {method}; give each direction its own method"
                for other, entry in sorted(starters.items())
                if other != opt_id and isinstance(entry, dict) and entry.get("method") == method]
    starters[opt_id] = {"file": name, "method": method, "sha256": _sha(mark)}
    _write_atomic(record, json.dumps(starters, indent=2, sort_keys=True) + "\n")

    heading, _, _, change = METHODS[method]
    rid = shlex.quote(round_id)
    if (ws / "work" / round_id / "directions.json").is_file():
        then = f"vst.py directions sample {rid}"
    else:
        then = (f'vst.py round new {rid} --gate logo --question "<the question>" '
                f"--option {opt_id}={name}")
    return {"svg": f"work/{round_id}/{name}",
            "construction": f"work/{round_id}/{sketch.name}",
            "method": method, "unit": UNIT, "color": fill, "warnings": warnings,
            "notes": [f"This is a starting shape, not a mark: {change}.",
                      f"The grid unit is {UNIT} of {SIZE}; keep every gap and stroke at least "
                      f"{UNIT} wide so it reads at 16 px.",
                      "The review refuses the round while the file is still the starter."],
            "next": {"action": "make",
                     "prompt": f"Change work/{round_id}/{name} into this direction's own idea, "
                               "then run the command.",
                     "then": then,
                     "read": [journey.read(journey.LOGO_METHODS, heading)]}}

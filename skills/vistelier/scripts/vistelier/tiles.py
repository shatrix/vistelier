"""Taste tiles: contrasting style tiles the client reacts to, and the taste record.

Axis convention, used by the catalogue scores and by the record's lean alike: for an axis named
`a_b`, -1 means a and +1 means b (calm_loud: -1 calm, +1 loud; geometric_organic: -1 geometric,
+1 organic; warm_cool: -1 warm, +1 cool; classic_technical: -1 classic, +1 technical). A positive
lean leans to b, a negative one to a.
"""
import re
from pathlib import Path

from .board import _e, round_folder, round_output
from .cli_util import UserError, read_json
from .fonts import GENRES
from .state import _dump, _write_atomic, write_record

CATALOGUE = Path(__file__).resolve().parent.parent.parent / "references" / "library" / "taste-tiles.json"
AXES = ("calm_loud", "geometric_organic", "warm_cool", "classic_technical")
MOTIFS = ("circles", "grid", "blobs", "stripes", "shards", "arches")
DENSITIES = ("sparse", "medium", "dense")
FIELDS = {"id", "name", "axes", "colors", "genre", "motif", "density"}
MIN_COUNT, MAX_COUNT = 6, 9
LETTERS = "ABCDEFGHI"
QUESTION = "Which of these feel right, and which feel wrong?"
W, H = 240, 160
TASTE = Path("records") / "taste.json"
_ID = re.compile(r"t\d\d\Z")
_HEX = re.compile(r"#[0-9A-Fa-f]{6}\Z")
FAMILIES = {"serif": "serif", "naskh": "serif", "sans": "sans-serif", "display": "sans-serif",
            "kufi": "sans-serif", "mono": "monospace", "script": "cursive", "ruqaa": "cursive"}
SHAPES = {"sparse": 3, "medium": 6, "dense": 12}

CSS = """\
* { box-sizing: border-box; }
body { margin: 1.5rem; font: 16px/1.5 system-ui, sans-serif; color: #1d1d1f; background: #f2f2f0; }
h1 { font-size: 1.4rem; margin: 0 0 0.25rem; }
.lead { margin: 0 0 1.5rem; color: #555; }
.tiles { display: grid; grid-template-columns: repeat(auto-fill, minmax(15rem, 1fr)); gap: 1.25rem; }
figure { margin: 0; background: #fff; border: 1px solid #ccc; border-radius: 8px; overflow: hidden; }
svg { display: block; width: 100%; height: auto; }
figcaption { padding: 0.6rem 0.8rem 0.8rem; }
.letter { display: inline-block; min-width: 1.6rem; font-weight: 700; }
.name { color: #555; }
.sample { margin: 0.3rem 0 0; font-size: 1.6rem; line-height: 1.2; }
"""


def _bad(path: Path, message: str) -> UserError:
    return UserError(f"{path}: {message}")


def load_tiles(path: Path | None = None) -> list[dict]:
    """The tile catalogue, checked, in id order."""
    path = Path(path) if path is not None else CATALOGUE
    data = read_json(path)
    note = data.get("axes") if isinstance(data, dict) else None
    if not isinstance(note, dict) or note != {
            a: "-1 means {}, +1 means {}".format(*a.split("_")) for a in AXES}:
        raise _bad(path, "axes must state the convention, such as "
                         '"calm_loud": "-1 means calm, +1 means loud"')
    tiles = data.get("tiles")
    if not isinstance(tiles, list) or not tiles:
        raise _bad(path, "tiles must be a non-empty list")
    seen: set[str] = set()
    for i, t in enumerate(tiles):
        where = f"tiles[{i}]"
        if not isinstance(t, dict) or set(t) != FIELDS:
            raise _bad(path, f"{where} must have exactly: " + ", ".join(sorted(FIELDS)))
        if not isinstance(t["id"], str) or not _ID.match(t["id"]) or t["id"] in seen:
            raise _bad(path, f"{where}.id must be a new id like t01")
        seen.add(t["id"])
        if not isinstance(t["name"], str) or not t["name"].strip():
            raise _bad(path, f"{where}.name must be text")
        axes = t["axes"]
        if not isinstance(axes, dict) or set(axes) != set(AXES) or any(
                isinstance(v, bool) or v not in (-1, 0, 1) for v in axes.values()):
            raise _bad(path, f"{where}.axes must score each of {', '.join(AXES)} as -1, 0 or 1")
        colors = t["colors"]
        if not isinstance(colors, list) or not 3 <= len(colors) <= 5 or not all(
                isinstance(c, str) and _HEX.match(c) for c in colors):
            raise _bad(path, f"{where}.colors must be 3 to 5 colours like #1A2B3C")
        for key, allowed in (("genre", GENRES), ("motif", MOTIFS), ("density", DENSITIES)):
            if t[key] not in allowed:
                raise _bad(path, f"{where}.{key} must be one of: " + ", ".join(allowed))
    return sorted(tiles, key=lambda t: t["id"])


def _ends(tile: dict) -> set[tuple[str, int]]:
    return {(a, v) for a, v in tile["axes"].items() if v}


def _traits(tile: dict) -> set[tuple[str, str]]:
    return {(k, tile[k]) for k in ("motif", "genre", "density")}


def choose(tiles: list[dict], count: int) -> list[dict]:
    """count tiles: first greedily the ones that add most uncovered axis ends, then the ones
    that add most new motifs, genres and densities (ties by id); returned in id order."""
    pool = sorted(tiles, key=lambda t: t["id"])
    picked: list[dict] = []
    covered: set[tuple[str, int]] = set()
    while len(picked) < count:
        best, gain = None, 0
        for t in pool:
            if t in picked:
                continue
            g = len(_ends(t) - covered)
            if g > gain:
                best, gain = t, g
        if best is None:
            break
        picked.append(best)
        covered |= _ends(best)
    seen = set().union(*(_traits(t) for t in picked)) if picked else set()
    while len(picked) < count:
        rest = [t for t in pool if t not in picked]
        if not rest:
            break
        best = max(rest, key=lambda t: (len(_traits(t) - seen), -pool.index(t)))
        picked.append(best)
        seen |= _traits(best)
    return sorted(picked, key=lambda t: t["id"])


def _covers(tiles: list[dict]) -> bool:
    ends = set().union(*(_ends(t) for t in tiles)) if tiles else set()
    return all((a, v) in ends for a in AXES for v in (-1, 1))


def _shapes(tile: dict) -> str:
    """The tile's motif drawn in its colours: the first colour is the ground."""
    ink = tile["colors"][1:]
    n = SHAPES[tile["density"]]
    out = []
    motif = tile["motif"]
    cols = {3: 3, 6: 3, 12: 4}[n]
    cw, ch = W // cols, H // -(-n // cols)
    for k in range(n):
        c = ink[k % len(ink)]
        # a loose grid: one shape per cell, nudged off centre so it does not look ruled
        x = (k % cols) * cw + cw // 2 + (k * 37) % 21 - 10
        y = (k // cols) * ch + ch // 2 + (k * 53) % 17 - 8
        s = min(cw, ch) * 3 // 5 + (k * 7) % 9
        if motif == "circles":
            out.append(f'<circle cx="{x}" cy="{y}" r="{s // 2}" fill="{c}"/>')
        elif motif == "blobs":
            r = s // 2 + 4
            out.append(f'<path d="M{x - r} {y} Q{x - r} {y - r - 6} {x} {y - r} '
                       f'Q{x + r + 8} {y - r} {x + r} {y + 2} Q{x + r - 2} {y + r + 4} {x - 2} {y + r} '
                       f'Q{x - r - 6} {y + r} {x - r} {y}Z" fill="{c}"/>')
        elif motif == "shards":
            out.append(f'<polygon points="{x} {y - s},{x + s} {y + s // 2},{x - s // 2} {y + s // 3}" '
                       f'fill="{c}"/>')
    if motif == "grid":
        cols = {"sparse": 4, "medium": 6, "dense": 10}[tile["density"]]
        cell = W // cols
        for r in range(H // cell):
            for col in range(cols):
                if (r * cols + col) % 3 == 1:
                    continue
                c = ink[(r + col) % len(ink)]
                out.append(f'<rect x="{col * cell + 3}" y="{r * cell + 3}" width="{cell - 6}" '
                           f'height="{cell - 6}" fill="{c}"/>')
    elif motif == "stripes":
        step = (W + H) // n
        for k in range(n):
            x0 = k * step - H
            out.append(f'<polygon points="{x0} {H},{x0 + step // 2} {H},{x0 + step // 2 + H} 0,'
                       f'{x0 + H} 0" fill="{ink[k % len(ink)]}"/>')
    elif motif == "arches":
        cols = {"sparse": 3, "medium": 5, "dense": 8}[tile["density"]]
        w = W // cols
        for k in range(cols):
            x0, r = k * w + 4, (w - 8) // 2
            top = 40 + (k * 23) % 50
            out.append(f'<path d="M{x0} {H} V{top + r} A{r} {r} 0 0 1 {x0 + 2 * r} {top + r} '
                       f'V{H}Z" fill="{ink[k % len(ink)]}"/>')
    return "".join(out)


def _tile_html(letter: str, tile: dict) -> str:
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" '
           f'height="{H}" role="img" aria-label="{_e(tile["name"])}">'
           f'<rect width="{W}" height="{H}" fill="{tile["colors"][0]}"/>{_shapes(tile)}</svg>')
    family = FAMILIES[tile["genre"]]
    return (f'<figure id="tile-{letter}">{svg}<figcaption><span class="letter">{letter}</span>'
            f'<span class="name">{_e(tile["name"])}</span>'
            f'<p class="sample" style="font-family: {family}">Headline</p></figcaption></figure>\n')


def build_tiles(ws: Path, round_id: str, count: int = 9) -> tuple[Path, list[str]]:
    """Write work/<round>/taste.html and tiles.json (letter -> tile id)."""
    ws = Path(ws)
    if isinstance(count, bool) or not isinstance(count, int) or not MIN_COUNT <= count <= MAX_COUNT:
        raise UserError(f"the tile count must be {MIN_COUNT} to {MAX_COUNT}, not {count}")
    page_out = round_output(ws, round_id, "taste.html")
    map_out = round_output(ws, round_id, "tiles.json")
    chosen = choose(load_tiles(), count)
    warnings = [] if _covers(chosen) else [
        "the chosen tiles do not show both ends of every axis; check taste-tiles.json"]
    mapping = {letter: t["id"] for letter, t in zip(LETTERS, chosen)}
    cards = "".join(_tile_html(letter, t) for letter, t in zip(LETTERS, chosen))
    page = ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'<title>Taste tiles · {_e(round_id)}</title>\n<style>\n{CSS}</style>\n</head>\n'
            f'<body>\n<main>\n<h1>{_e(QUESTION)}</h1>\n'
            '<p class="lead">Say the letters. There are no wrong answers: a quick gut reaction '
            'is what we need.</p>\n'
            f'<div class="tiles">\n{cards}</div>\n</main>\n</body>\n</html>\n')
    round_out = round_output(ws, round_id, "round.json")
    round_folder(ws, round_id).mkdir(parents=True, exist_ok=True)
    _write_atomic(page_out, page)
    _write_atomic(map_out, _dump(mapping))
    if not round_out.exists():
        # a starting round for the board; one the agent already wrote is never touched
        _write_atomic(round_out, _dump({
            "id": round_id, "gate": "taste", "question": QUESTION,
            "context": "Open the tiles page, then say the letters.",
            "options": [{"id": letter, "label": t["name"], "images": []}
                        for letter, t in zip(LETTERS, chosen)]}))
    return page_out, warnings


def _round_tiles(ws: Path, round_id: str) -> dict[str, dict]:
    """letter -> tile for the round, from its tiles.json."""
    path = round_output(ws, round_id, "tiles.json")
    if not path.is_file():
        raise UserError(f"work/{round_id}/tiles.json not found; run: vst.py tiles {round_id}")
    mapping = read_json(path)
    by_id = {t["id"]: t for t in load_tiles()}
    if not isinstance(mapping, dict) or not mapping or not all(
            isinstance(k, str) and len(k) == 1 and k in LETTERS
            and isinstance(v, str) and v in by_id for k, v in mapping.items()) \
            or len(set(mapping.values())) != len(mapping):
        raise UserError(f"work/{round_id}/tiles.json must map letters to tile ids; "
                        f"run: vst.py tiles {round_id}")
    return {letter: by_id[tid] for letter, tid in mapping.items()}


def record_taste(ws: Path, round_id: str, right: list[str], wrong: list[str],
                 note: str | None) -> dict:
    """Map the client's letters to tiles and write records/taste.json (one record)."""
    ws = Path(ws)
    on_round = _round_tiles(ws, round_id)
    right, wrong = [x.upper() for x in right], [x.upper() for x in wrong]
    if not right and not wrong:
        raise UserError("give at least one letter with --right or --wrong")
    for flag, letters in (("--right", right), ("--wrong", wrong)):
        for letter in letters:
            if letter not in on_round:
                raise UserError(f"{letter!r} is not a tile on {round_id}; the letters are: "
                                + ", ".join(sorted(on_round)))
        if len(set(letters)) != len(letters):
            raise UserError(f"{flag} names a letter twice")
    both = sorted(set(right) & set(wrong))
    if both:
        raise UserError(f"{', '.join(both)} cannot be both right and wrong")
    right_t = [on_round[x] for x in sorted(right)]
    wrong_t = [on_round[x] for x in sorted(wrong)]
    lean = {a: sum(t["axes"][a] for t in right_t) - sum(t["axes"][a] for t in wrong_t)
            for a in AXES}

    liked = {value for t in right_t for _, value in _traits(t)}
    seen: dict[str, int] = {}  # trait -> how many wrong tiles have it
    for t in wrong_t:
        for value in {value for _, value in _traits(t)}:
            seen[value] = seen.get(value, 0) + 1
    # one wrong tile is weak evidence: its traits are only "maybe" avoided
    record = {"round": round_id, "right": [t["id"] for t in right_t],
              "wrong": [t["id"] for t in wrong_t], "lean": lean,
              "avoid": sorted(v for v, n in seen.items() if n >= 2 and v not in liked),
              "maybe_avoid": sorted(v for v, n in seen.items() if n == 1 and v not in liked),
              "note": note or None}
    out = ws / TASTE
    if out.parent.is_symlink():
        raise UserError(f"{TASTE.parent.as_posix()} is a link, not written")
    if out.is_symlink():
        raise UserError(f"{TASTE.as_posix()} is a link, not written")
    out.parent.mkdir(parents=True, exist_ok=True)
    write_record(out, record)
    return record

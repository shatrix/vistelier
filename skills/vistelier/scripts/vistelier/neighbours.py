"""Neighbour test: a proposed mark shown among the marks it will sit next to."""
import json
import os
import re
from pathlib import Path
from urllib.parse import quote

from . import qa
from .board import _e, round_folder, round_output
from .cli_util import UserError
from .state import _write_atomic

EXTENSIONS = (".svg", ".png")
NOTES = (".md", ".txt")
REFERENCES = Path("records") / "references"
SHARED = REFERENCES / "sketches"  # convention sketches kept once for the whole project
CELLS = 12
COLUMNS = 3
MARK_CELL = 4  # the most central cell of the 3 x 4 grid
MAX_NEIGHBOURS = CELLS - 1
# Cells for the neighbours, nearest the mark first, so a few neighbours surround it.
FILL = sorted((c for c in range(CELLS) if c != MARK_CELL),
              key=lambda c: ((c // COLUMNS - MARK_CELL // COLUMNS) ** 2
                             + (c % COLUMNS - MARK_CELL % COLUMNS) ** 2, c))
SIZES = (64, 32)
LIGHT, DARK = "#FFFFFF", "#111111"
_HEX = re.compile(r"#[0-9A-Fa-f]{6}\Z")

CSS = """\
* { box-sizing: border-box; }
body { margin: 1.5rem; font: 16px/1.5 system-ui, sans-serif; color: #1d1d1f; background: #f2f2f0; }
h1 { font-size: 1.4rem; margin: 0 0 0.25rem; }
h2 { font-size: 1.1rem; margin: 2rem 0 0.5rem; }
.lead { margin: 0 0 1rem; color: #555; }
.grids { display: flex; flex-wrap: wrap; gap: 1.5rem; }
.grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 0.75rem; padding: 1rem;
  border: 1px solid #ccc; border-radius: 8px; }
.cell { display: flex; flex-direction: column; align-items: center; justify-content: center;
  gap: 0.25rem; min-width: 5rem; min-height: 5rem; font-size: 0.75rem; }
.cell img { display: block; }
.mark { outline: 2px solid #888; outline-offset: 4px; }
.caption { margin: 0 0 0.25rem; font-size: 0.85rem; color: #555; }
"""


def _role_hex(ws: Path, role: str, default: str) -> str:
    try:
        hex_ = json.loads((ws / "brand.json").read_text(encoding="utf-8"))["colors"][role]["hex"]
    except (OSError, ValueError, KeyError, TypeError):
        return default
    return hex_ if isinstance(hex_, str) and _HEX.match(hex_) else default


def _rel(target: Path, folder: Path) -> str:
    return quote(os.path.relpath(target, folder).replace(os.sep, "/"))


def _neighbours(ws: Path, round_id: str, warnings: list[str]) -> list[tuple[str, str, Path]]:
    """(name, source, path) for the client files and the convention sketches, by name.

    Sketches come from the round's conventions/ folder and from the shared
    records/references/sketches/; a name in both is the round's copy, shown once.
    """
    found = []
    sketch_names: set[str] = set()
    for source, folder in (("client", ws / REFERENCES),
                           ("sketches", ws / "work" / round_id / "conventions"),
                           ("sketches", ws / SHARED)):
        if folder.is_symlink() or not folder.is_dir():
            continue
        for path in sorted(folder.iterdir()):
            rel = path.relative_to(ws).as_posix()
            if path.name.startswith(".") or path.is_dir() and not path.is_symlink():
                continue
            if path.is_symlink():
                warnings.append(f"{rel}: is a link, left out")
            elif path.name.lower().endswith(NOTES):
                continue
            elif not path.name.lower().endswith(EXTENSIONS):
                warnings.append(f"{rel}: is not an SVG or PNG, left out")
            elif source == "sketches" and path.name in sketch_names:
                continue  # the round's own copy wins
            else:
                found.append((path.name, source, path))
                if source == "sketches":
                    sketch_names.add(path.name)
    return sorted(found, key=lambda n: (n[0], n[1]))


def _check_mark(ws: Path, round_id: str, raw: str) -> Path:
    given = Path(raw)
    path = qa.locate(ws.parent, raw)  # project-relative or absolute, as qa does
    if not os.path.lexists(path) and not given.is_absolute():
        path = ws / given  # workspace-relative
    allowed = [(ws / "work" / round_id).resolve(), (ws / "kit" / "logo").resolve()]
    real = path.resolve()
    if not any(real.is_relative_to(a) for a in allowed):
        raise UserError(f"{raw}: a mark must be a file in work/{round_id}/ or kit/logo/; "
                        f"give the path inside the workspace, such as work/{round_id}/a.svg")
    if not real.is_file():
        raise UserError(f"{raw}: mark file not found")
    if not real.name.lower().endswith(EXTENSIONS):
        raise UserError(f"{raw}: a mark must be an SVG or PNG")
    return real


def _grid(mark: tuple[str, str], others: list[tuple[str, str, str]], size: int, bg: str,
          light: bool) -> str:
    cells = []
    placed = dict(zip(FILL, others))
    for i in range(CELLS):
        if i == MARK_CELL:
            name, href = mark
            cells.append(f'<div class="cell mark" data-cell="{i}"><img src="{href}" alt="{_e(name)}" '
                         f'width="{size}" height="{size}"><span>{_e(name)}</span></div>')
            continue
        item = placed.get(i)
        if item is None:
            cells.append(f'<div class="cell empty" data-cell="{i}"></div>')
            continue
        name, label, href = item
        text = f"{name} (sketch)" if label == "sketch" else name
        cells.append(f'<div class="cell" data-cell="{i}"><img src="{href}" alt="{_e(name)}" '
                     f'width="{size}" height="{size}"><span>{_e(text)}</span></div>')
    return (f'<div><p class="caption">{size} px on {"light" if light else "dark"}</p>'
            f'<div class="grid" style="background: {bg}; color: {"#1d1d1f" if light else "#f2f2f0"}">'
            + "".join(cells) + "</div></div>\n")


def find_neighbours(ws: Path, round_id: str, warnings: list[str] | None = None):
    """Public list of (name, source, path) for the round; used by the round helper."""
    return _neighbours(Path(ws), round_id, warnings if warnings is not None else [])


def build_neighbours(ws: Path, round_id: str, marks: list[str]) -> tuple[Path, dict, list[str]]:
    """Write work/<round>/neighbours.html: each mark among the neighbours at 64 and 32 px.

    "sources" lists the sources (client, sketches) that have a neighbour among those shown.
    """
    ws = Path(ws)
    out = round_output(ws, round_id, "neighbours.html")
    if not marks:
        raise UserError("give the mark with --mark FILE")
    checked = [_check_mark(ws, round_id, m) for m in marks]
    warnings: list[str] = []
    found = _neighbours(ws, round_id, warnings)
    if not found:
        raise UserError("no neighbours to compare with; draw convention sketches in "
                        f"records/references/sketches/ (or work/{round_id}/conventions/) or add "
                        "the client's files to records/references/")
    folder = round_folder(ws, round_id)
    used = found[:MAX_NEIGHBOURS]
    if len(found) > len(used):
        warnings.append(f"{len(found) - len(used)} neighbours left out; the page shows the first "
                        f"{len(used)} by name")
    others = [(name, "sketch" if source == "sketches" else "client", _rel(path, folder))
              for name, source, path in used]
    light = _role_hex(ws, "background", LIGHT)
    dark = _role_hex(ws, "dark-background", DARK)
    sections = []
    for real in checked:
        mark = (real.name, _rel(real, folder.resolve()))
        grids = "".join(_grid(mark, others, size, bg, is_light)
                        for bg, is_light in ((light, True), (dark, False)) for size in SIZES)
        sections.append(f"<section>\n<h2>{_e(real.name)}</h2>\n<div class=\"grids\">\n{grids}</div>\n"
                        "</section>\n")
    page = ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'<title>Neighbour test · {_e(round_id)}</title>\n<style>\n{CSS}</style>\n</head>\n'
            '<body>\n<main>\n<h1>Does the mark hold its own among its neighbours?</h1>\n'
            '<p class="lead">The marked cell is the new mark; the others are the marks it will '
            'sit next to. Look for one that is easy to mistake for another.</p>\n'
            + "".join(sections) + '</main>\n</body>\n</html>\n')
    folder.mkdir(parents=True, exist_ok=True)
    _write_atomic(out, page)
    sources = sorted({"client" if o[1] == "client" else "sketches" for o in others})
    return out, {"neighbours": len(used), "sources": sources}, warnings

"""Sheets: the contact sheet (every option's mark at real sizes, on light, dark and as a
silhouette) and the one-page brand sheet (logo variants, colours, type, logo rules)."""
import json
import re
from pathlib import Path
from urllib.parse import quote

from . import launch
from .board import _e, load_round, round_file, round_output
from .brandfile import load_brand
from .cli_util import UserError
from .color import normalize_hex
from .state import _write_atomic
from .text import dir_attrs

SIZES = (16, 32, 48, 64, 256, 512)
FONT_FORMATS = {".woff2": "woff2", ".woff": "woff", ".ttf": "truetype", ".otf": "opentype"}
DARK = "#111111"
DEFAULT_BG = "#FFFFFF"
SAFE_NAME = re.compile(r"[A-Za-z0-9 _.-]{1,64}\Z")

CSS = """\
* { box-sizing: border-box; }
body { margin: 1.5rem; font: 16px/1.5 system-ui, sans-serif; color: #1d1d1f; background: #f2f2f0; }
h1 { font-size: 1.4rem; margin: 0 0 1rem; }
h2 { font-size: 1.1rem; margin: 2rem 0 0.5rem; }
h3 { font-size: 0.85rem; margin: 1rem 0 0.4rem; color: #555; font-weight: 600; }
.row { display: flex; flex-wrap: wrap; align-items: flex-end; gap: 1rem; padding: 1rem;
       border-radius: 8px; border: 1px solid #ccc; }
figure { margin: 0; text-align: center; font-size: 0.75rem; }
figcaption { margin-top: 0.25rem; color: #888; }
.dark figcaption { color: #bbb; }
.silhouette img { filter: brightness(0); }
.safe { position: relative; width: 256px; height: 256px; }
.safe img { display: block; }
.safe-circle { position: absolute; left: 10%; top: 10%; width: 80%; height: 80%;
               border: 1px dashed #e0245e; border-radius: 50%; pointer-events: none; }
.warn { color: #9a3b00; }
.specimen { font-size: 2rem; margin: 0.25rem 0 1rem; }
.swatches { display: flex; flex-wrap: wrap; gap: 1rem; }
.swatch { width: 9rem; font-size: 0.8rem; }
.chip { height: 4rem; border-radius: 6px; border: 1px solid #ccc; }
.logos { display: flex; flex-wrap: wrap; gap: 1rem; }
.logos figure { padding: 1rem; border: 1px solid #ccc; border-radius: 8px; background: #fff; }
.logos img { display: block; max-width: 20rem; height: 6rem; }
"""
DEFAULT_NAME = "Example Project"
TILE_NOTE = ("A mark on its own tile shows as a solid shape here; give it a one-colour knockout "
             "variant (such as mark-mono) for one-colour uses.")


def _brand(ws: Path) -> dict:
    try:
        brand = json.loads((ws / "brand.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return brand if isinstance(brand, dict) else {}


def _section(brand: dict, key: str) -> dict:
    value = brand.get(key)
    return value if isinstance(value, dict) else {}


def _background(ws: Path) -> str:
    try:
        hex_ = _brand(ws)["colors"]["background"]["hex"]
    except (KeyError, TypeError):
        return DEFAULT_BG
    ok = isinstance(hex_, str) and len(hex_) == 7 and hex_[0] == "#" \
        and all(c in "0123456789abcdefABCDEF" for c in hex_[1:])
    return hex_ if ok else DEFAULT_BG


def _families(ws: Path) -> list:
    families = _section(_brand(ws), "typography").get("families")
    return families if isinstance(families, list) else []


def _family_names(ws: Path) -> dict[str, str]:
    """workspace-relative font path -> family name from brand.json (when it lists the file)."""
    families = _families(ws)
    names: dict[str, str] = {}
    if not isinstance(families, list):
        return names
    for fam in families:
        if isinstance(fam, dict) and isinstance(fam.get("family"), str) \
                and isinstance(fam.get("files"), list):
            for f in fam["files"]:
                if isinstance(f, str):
                    names[f] = fam["family"]
    return names


def font_faces(ws: Path, warnings: list[str], prefix: str = "../../",
               listed_only: bool = False) -> str:
    """@font-face rules for kit/type/*/*; prefix leads from the page to the workspace.

    listed_only=True loads only the files named in brand.json, so the guidelines do not embed
    candidate fonts left over from the directions.
    """
    type_dir = ws / "kit" / "type"
    if not type_dir.is_dir():
        return ""
    names = _family_names(ws)
    listed = set()
    if listed_only:
        for fam in _families(ws):
            if isinstance(fam, dict) and isinstance(fam.get("files"), list):
                listed.update(f for f in fam["files"] if isinstance(f, str))
    faces = []
    for path in sorted(type_dir.glob("*/*")):
        fmt = FONT_FORMATS.get(path.suffix.lower())
        if fmt is None or not path.is_file():
            continue
        rel = path.relative_to(ws).as_posix()
        if listed_only and rel not in listed:
            continue
        family = names.get(rel, "")
        if not SAFE_NAME.match(family):
            family = path.parent.name
        if not SAFE_NAME.match(family):
            warnings.append(f"{rel}: folder name is not safe for a font name, font left out")
            continue
        url = prefix + quote(rel)
        faces.append(f'@font-face {{ font-family: "{family}"; '
                     f'src: url("{url}") format("{fmt}"); }}\n')
    return "".join(faces)


def _specimens(ws: Path, warnings: list[str]) -> str:
    """One line per typography role, set in its family: the brand's name, never invented text."""
    name = _section(_brand(ws), "identity").get("name")
    sample = name.strip() if isinstance(name, str) and name.strip() else DEFAULT_NAME
    lines = []
    for i, fam in enumerate(_families(ws), 1):
        if not isinstance(fam, dict):
            continue
        family, role = fam.get("family"), fam.get("role")
        files = fam.get("files")
        if not SAFE_NAME.match(family if isinstance(family, str) else ""):
            first = files[0] if isinstance(files, list) and files and isinstance(files[0], str) else ""
            family = Path(first).parent.name if first else ""
        if not SAFE_NAME.match(family):
            warnings.append(f"typography family {i}: its name is not safe for a font name, "
                            "specimen left out")
            continue
        label = f"{role if isinstance(role, str) and role else 'role not set'} · {family}"
        lines.append(f'<h3>{_e(label)}</h3><p class="specimen" '
                     f'style="font-family: {_e(chr(34) + family + chr(34))}"{dir_attrs(sample)}>'
                     f'{_e(sample)}</p>')
    return "<h2>Type</h2>" + "".join(lines) if lines else ""


def _page(title: str, fonts: str, body: str) -> str:
    return ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'<title>{_e(title)}</title>\n<style>\n{fonts}'
            f'{CSS}</style>\n</head>\n<body>\n{body}\n</body>\n</html>\n')


def _row(src: str, bg: str, cls: str, label: str) -> str:
    figs = []
    for n in SIZES:
        img = f'<img src="{_e(src)}" width="{n}" height="{n}" alt="{_e(label)}">'
        if n == 256:
            img = (f'<div class="safe">{img}<div class="safe-circle"></div></div>')
        figs.append(f'<figure>{img}<figcaption>{n} px</figcaption></figure>')
    return f'<div class="row {cls}" style="background: {_e(bg)}">{"".join(figs)}</div>'


def build_sheet(ws: Path, round_id: str) -> tuple[Path, list[str]]:
    ws = Path(ws)
    out = round_output(ws, round_id, "sheet.html")
    data = load_round(ws, round_id)
    warnings: list[str] = []
    bg = _background(ws)
    parts = []
    for opt in data["options"]:
        label = opt.get("label") or opt["id"]
        rel = opt.get("svg")
        head = (f'<h2{dir_attrs(label)}>{_e(opt["id"])} · {_e(label)}</h2>')
        if not rel:
            continue
        target, reason = round_file(ws, round_id, rel)
        if target is None:
            problem = (f"{rel}: file is outside the round folder, left out" if reason == "outside"
                       else f"{rel}: file not found in work/{round_id}/")
            warnings.append(problem)
            parts.append(head + f'<p class="warn">{_e(problem)}</p>')
            continue
        src = quote(Path(rel).as_posix())
        parts.append(head
                     + '<h3>On the brand background</h3>' + _row(src, bg, "light", label)
                     + f'<h3>On {DARK}</h3>' + _row(src, DARK, "dark", label)
                     + '<h3>One-colour silhouette</h3>'
                     + f'<p class="note">{_e(TILE_NOTE)}</p>' + _row(src, bg, "silhouette", label))
    question = data.get("question") or "Contact sheet"
    fonts = font_faces(ws, warnings)
    body = (f'<h1{dir_attrs(question)}>{_e(question)}</h1>\n{"".join(parts)}'
            f'{_specimens(ws, warnings)}')
    _write_atomic(out, _page(f"Contact sheet · {round_id}", fonts, body))
    return out, warnings


def _logo_figures(ws: Path, logo: dict, warnings: list[str]) -> str:
    variants = logo.get("variants")
    figs = []
    mono = ""
    root = ws.resolve()
    for name, spec in sorted(variants.items()) if isinstance(variants, dict) else []:
        rel = spec.get("svg") if isinstance(spec, dict) else None
        if not isinstance(rel, str) or not rel:
            warnings.append(f"logo variant {name} has no svg file, left out")
            continue
        target = (ws / rel).resolve()
        if Path(rel).is_absolute() or not target.is_relative_to(root):
            warnings.append(f"logo variant {name} ({rel}): is outside the workspace, left out")
            continue
        if not target.is_file():
            warnings.append(f"logo variant {name} ({rel}): file not found")
            continue
        src = "../../" + quote(Path(rel).as_posix())
        if name.endswith("-mono") and not mono:
            mono = ('<h2>One-colour silhouette</h2>'
                    + _row(src, _background(ws), "silhouette", name))
        dark = "inverse" in name
        style = f' style="background: {DARK}"' if dark else ""
        figs.append(f'<figure{style}><img src="{_e(src)}" alt="{_e(name)}">'
                    f'<figcaption>{_e(name)}</figcaption></figure>')
    if not figs:
        return ""
    return '<h2>Logo</h2><div class="logos">' + "".join(figs) + "</div>" + mono


def _swatches(brand: dict, warnings: list[str]) -> str:
    cells = []
    for role, spec in sorted(_section(brand, "colors").items()):
        spec = spec if isinstance(spec, dict) else {}
        try:
            hex_ = normalize_hex(spec.get("hex"))
        except ValueError:
            warnings.append(f"colors.{role}: not a hex colour, left out")
            continue
        extra = "".join(f"<br>{_e(spec[k])}" for k in ("name", "use")
                        if isinstance(spec.get(k), str) and spec[k])
        cells.append(f'<div class="swatch"><div class="chip" style="background: {hex_}"></div>'
                     f'<strong>{_e(role)}</strong> {hex_}{extra}</div>')
    if not cells:
        return ""
    return '<h2>Colours</h2><div class="swatches">' + "".join(cells) + "</div>"


def _rules(logo: dict) -> str:
    items = []
    clear = logo.get("clear_space")
    if isinstance(clear, str) and clear:
        items.append(f"<li><strong>Clear space:</strong> {_e(clear)}</li>")
    size = logo.get("min_size_px")
    if isinstance(size, (int, float)) and not isinstance(size, bool) and size == size \
            and abs(size) != float("inf") and size > 0:
        items.append(f"<li><strong>Smallest size:</strong> {_e(f'{size:g}')} px</li>")
    return "<h2>Using the logo</h2><ul>" + "".join(items) + "</ul>" if items else ""


def build_brand_sheet(ws: Path, round_id: str) -> tuple[Path, list[str]]:
    """work/<round>/brand-sheet.html: the brand on one page, from brand.json."""
    ws = Path(ws)
    out = round_output(ws, round_id, "brand-sheet.html")
    brand = load_brand(ws / "brand.json")  # an unreadable brand.json is an error, not an empty sheet
    warnings: list[str] = []
    logo = _section(brand, "logo")
    variants = logo.get("variants")
    if isinstance(variants, dict) and "mark" in variants:
        try:
            warnings += launch.edge_warnings(brand, launch.load_variant(ws, "mark", variants["mark"]))
        except UserError:
            pass  # a mark that cannot be read is reported with the logo figures
    name = _section(brand, "identity").get("name")
    title = name.strip() if isinstance(name, str) and name.strip() else DEFAULT_NAME
    body = (f'<h1{dir_attrs(title)}>{_e(title)}</h1><p>Brand sheet</p>'
            f'{_logo_figures(ws, logo, warnings)}{_rules(logo)}{_swatches(brand, warnings)}'
            f'{_specimens(ws, warnings)}')
    fonts = font_faces(ws, warnings)
    out.parent.mkdir(parents=True, exist_ok=True)
    _write_atomic(out, _page(f"Brand sheet · {title}", fonts, body))
    return out, warnings


LOOK_SIZE = (1600, 900)


def build_look(ws: Path, round_id: str) -> Path:
    """work/<round>/look.html: every option side by side on one 1600 x 900 screen (the brand
    background at 96, 32 and 16 px, on dark, as a silhouette), for one look at a review."""
    ws = Path(ws)
    out = round_output(ws, round_id, "look.html")
    data = load_round(ws, round_id)
    bg = _background(ws)
    columns = []
    for opt in data["options"]:
        rel = opt.get("svg")
        target, _ = round_file(ws, round_id, rel) if rel else (None, "")
        label = opt.get("label") or opt["id"]
        if target is None:
            cells = '<p class="warn">mark file missing</p>'
        else:
            src = _e(quote(Path(rel).as_posix()))
            sizes = "".join(f'<img src="{src}" width="{n}" height="{n}" alt="">' for n in (96, 32, 16))
            cells = "".join(
                f'<div class="cell{extra}" style="background:{colour}">'
                f'<span class="tag">{tag}</span>{sizes}</div>'
                for tag, colour, extra in (("brand background", _e(bg), ""),
                                           ("on dark", DARK, " dark"),
                                           ("one colour", _e(bg), " sil")))
            images = opt.get("images") if isinstance(opt.get("images"), list) else []
            sample = next((i for i in images if isinstance(i, str)
                           and round_file(ws, round_id, i)[0] is not None), None)
            if sample:
                cells += f'<img class="sample" src="{_e(quote(sample))}" alt="">'
        columns.append(f'<section><h2{dir_attrs(label)}>{_e(opt["id"])} · {_e(label)}</h2>'
                       f'{cells}</section>')
    width, height = LOOK_SIZE
    css = (f"* {{ box-sizing: border-box; }} html, body {{ margin: 0; width: {width}px; "
           f"height: {height}px; overflow: hidden; }} body {{ padding: 28px; display: grid; "
           f"grid-template-columns: repeat({max(1, len(columns))}, 1fr); gap: 18px; "
           "background: #f2f2f0; font: 15px/1.3 system-ui, sans-serif; color: #1d1d1f; } "
           "h2 { font-size: 20px; margin: 0 0 10px; } "
           ".cell { position: relative; display: flex; align-items: flex-end; gap: 18px; "
           "padding: 18px; border-radius: 10px; border: 1px solid #ccc; margin-bottom: 10px; "
           "height: 140px; } .tag { position: absolute; right: 12px; top: 8px; font-size: 12px; "
           "color: #888; } .dark .tag { color: #aaa; } .sil img { filter: brightness(0); } "
           ".sample { display: block; width: 100%; height: 300px; object-fit: contain; "
           "object-position: left top; } .warn { color: #9a3b00; }")
    _write_atomic(out, '<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
                       f'<title>Look · {_e(round_id)}</title><style>{css}</style></head>'
                       f'<body>{"".join(columns)}</body></html>\n')
    return out

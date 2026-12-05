"""Compose store and social images from real screenshots and the approved brand."""
import json
from pathlib import Path
from urllib.parse import quote

from . import board, launch, qa, render, sheet
from .brandfile import load_brand
from .cli_util import UserError
from .text import dir_attrs

SIZES_FILE = Path(__file__).resolve().parent.parent.parent / "references" / "packages" / "sizes.json"
STORE = ("store-wide", "store-small")
SOCIAL = ("social-square", "social-portrait", "social-link")
DEFAULT_FONT = "system-ui, sans-serif"


def _sizes() -> dict:
    data = json.loads(SIZES_FILE.read_text(encoding="utf-8"))
    return data["sizes"]


def _font(brand: dict) -> str:
    typo = brand.get("typography") if isinstance(brand.get("typography"), dict) else {}
    families = typo.get("families") if isinstance(typo.get("families"), list) else []
    for role in ("text", "display", "mono"):
        for fam in families:
            if isinstance(fam, dict) and fam.get("role") == role:
                family = fam.get("family")
                if isinstance(family, str) and sheet.SAFE_NAME.match(family):
                    return f'"{family}", {DEFAULT_FONT}'
    return DEFAULT_FONT


def _escape(value) -> str:
    return board.escape("" if value is None else str(value))


def _colors(brand: dict) -> dict:
    return {role: launch.role_hex(brand, role, fallback) for role, fallback in (
        ("background", "#FFFFFF"), ("surface", "#FFFFFF"), ("text", "#1D1D1F"),
        ("muted", "#66666B"), ("primary", "#E0245E"), ("accent", "#0B5FFF"),
        ("dark-background", "#101116"), ("dark-surface", "#1B1D22"),
        ("dark-text", "#E7EAF9"), ("dark-muted", "#A1A4B1"),
        ("dark-primary", "#2FD8C4"))}


def _input_at(inputs: list, index: int) -> dict:
    usable = [i for i in inputs if isinstance(i, dict) and isinstance(i.get("file"), str)]
    if not usable:
        return {}
    first = usable[0]
    chosen = dict(usable[index] if index < len(usable) else first)
    if not chosen.get("caption") and isinstance(first.get("caption"), str):
        chosen["caption"] = first["caption"]
    return chosen


def _image_alt(ws: Path) -> str:
    from . import packages  # packages imports this module's callers; keep the import local
    return packages.image_word(ws).capitalize()


def _logo_ratio(ws: Path, logo: Path) -> float | None:
    try:
        variant = launch.load_variant(ws, logo.stem, {"svg": logo.relative_to(ws).as_posix()})
        _, _, w, h = (float(n) for n in variant.viewbox.split())
        return w / h
    except (UserError, ValueError):
        return None


def store_layout(width: int, height: int, shot: tuple[int, int], logo_need: int | None) -> dict:
    """Boxes for a store image: the screenshot at its own shape (never letterboxed) beside a
    brand panel as tall as the screenshot. The panel is wide enough for the lockup's smallest
    line when that fits in a quarter of the width."""
    pad = round(min(width, height) * 0.07)
    cap = round(width * 0.24)
    inner_min = min(cap, max(round(width * 0.16), logo_need or 0))
    aspect = shot[0] / shot[1]
    shot_h = height - 2 * pad
    shot_w = shot_h * aspect
    if width - shot_w - 3 * pad < inner_min:
        shot_w = width - 3 * pad - inner_min
        shot_h = shot_w / aspect
    shot_w, shot_h = round(shot_w), round(shot_h)
    top = (height - shot_h) // 2
    return {"pad": pad, "shot": (pad, top, shot_w, shot_h),
            "panel": (2 * pad + shot_w, top, width - shot_w - 3 * pad, shot_h)}


def _store_page(ws: Path, round_id: str, package_id: str, size: str, width: int, height: int,
                brand: dict, source_data: dict, warnings: list[str]) -> str:
    """The real screenshot at its own shape, framed on the dark background, beside a panel
    with the lockup and the caption. No bars: the frame around the screenshot is even."""
    from . import legibility
    colors = _colors(brand)
    faces = sheet.font_faces(ws, warnings, prefix="../../../", listed_only=True)
    font = _font(brand)
    logo = ws / "kit" / "logo" / "lockup-inverse.svg"
    if not logo.is_file():
        logo = ws / "kit" / "logo" / "lockup.svg"
    if not logo.is_file():
        logo = ws / "kit" / "logo" / "mark.svg"
    logo_rel = logo.relative_to(ws).as_posix() if logo.is_file() else ""
    logo_src = "../../../" + quote(logo_rel, safe="/") if logo_rel else ""
    source = source_data.get("file") if isinstance(source_data.get("file"), str) else ""
    caption = source_data.get("caption") if isinstance(source_data.get("caption"), str) else ""
    shot_size = (16, 9)
    if source:
        try:
            shot_size = qa.png_size(ws / "work" / round_id / source, root=ws)
        except UserError:
            pass
    need = None
    if logo_rel and logo.stem.startswith("lockup"):
        try:
            need = legibility.min_width(ws, logo_rel)
        except UserError:
            need = None
    box = store_layout(width, height, shot_size, need)
    sx, sy, sw, sh = box["shot"]
    px, py, pw, ph = box["panel"]
    ratio = _logo_ratio(ws, logo) if logo_rel else None
    logo_w = pw
    if ratio:
        logo_w = min(pw, round(ph * 0.3 * ratio))  # a tall lockup keeps room for the caption
    if need and logo_w < need:
        warnings.append(f"{size}: " + legibility.warning_text(logo_rel, need, logo_w,
                                                              "this image"))
    image_src = quote(Path("../" + source).as_posix(), safe="/") if source else ""
    image = (f'<img class="shot" src="{_escape(image_src)}" alt="{_image_alt(ws)}">'
             if image_src else "")
    logo_html = f'<img class="logo" src="{_escape(logo_src)}" alt="Brand logo">' if logo_src else ""
    caption_html = (f'<p class="caption"{dir_attrs(caption)}>{_escape(caption)}</p>'
                    if caption else "")
    radius = max(8, width // 160)
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width={width}, initial-scale=1">
<title>{_escape(package_id)} · {_escape(size)}</title>
<style>
{faces}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; width: {width}px; height: {height}px; overflow: hidden; }}
body {{ position: relative; font: 16px/1.35 {font}; color: {colors["dark-text"]};
        background: {colors["dark-background"]}; }}
.shot {{ position: absolute; left: {sx}px; top: {sy}px; width: {sw}px; height: {sh}px;
         display: block; border-radius: {radius}px;
         box-shadow: 0 {radius * 2}px {radius * 6}px rgb(0 0 0 / 0.35),
                     0 0 0 1px {colors["dark-primary"]}33; }}
.panel {{ position: absolute; left: {px}px; top: {py}px; width: {pw}px; height: {ph}px;
          display: flex; flex-direction: column; justify-content: space-between; }}
.logo {{ display: block; width: {logo_w}px; height: auto; }}
.caption {{ margin: 0; font-size: {max(18, min(width // 42, pw // 7))}px; line-height: 1.15;
            font-weight: 600; overflow-wrap: anywhere; }}
</style></head>
<body>
{image}
<aside class="panel">{logo_html}<div>{caption_html}</div></aside>
</body></html>
'''


def _brand_page(ws: Path, package_id: str, size: str, width: int, height: int,
                brand: dict, source_data: dict, warnings: list[str]) -> str:
    """A post from the brand alone: the inverse logo and one headline on the dark background.
    For a client with no photo or screenshot yet."""
    colors = _colors(brand)
    faces = sheet.font_faces(ws, warnings, prefix="../../../", listed_only=True)
    font = _font(brand)
    logo = None
    for name in ("lockup-inverse", "mark", "lockup"):
        if (ws / "kit" / "logo" / f"{name}.svg").is_file():
            logo = ws / "kit" / "logo" / f"{name}.svg"
            break
    inverse = logo is not None and logo.stem == "lockup-inverse"
    background = colors["dark-background"] if inverse else colors["background"]
    text = colors["dark-text"] if inverse else colors["text"]
    accent = colors["dark-primary"] if inverse else colors["primary"]
    logo_html = ""
    if logo is not None:
        src = "../../../" + quote(logo.relative_to(ws).as_posix(), safe="/")
        logo_html = f'<img class="logo" src="{_escape(src)}" alt="Brand logo">'
    headline = source_data.get("caption") if isinstance(source_data.get("caption"), str) else ""
    short = min(width, height)
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width={width}, initial-scale=1">
<title>{_escape(package_id)} · {_escape(size)}</title>
<style>
{faces}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; width: {width}px; height: {height}px; overflow: hidden; }}
body {{ font: 16px/1.2 {font}; color: {text}; background: {background}; }}
.frame {{ width: 100%; height: 100%; padding: {short // 10}px; display: flex;
          flex-direction: column; align-items: center; justify-content: center;
          gap: {short // 14}px; text-align: center; }}
.logo {{ display: block; max-width: 70%; max-height: {short // 4}px; }}
.rule {{ width: {short // 9}px; height: {max(4, short // 160)}px; background: {accent};
         border-radius: 99px; }}
.headline {{ margin: 0; max-width: 86%; font-size: {short // 13}px; font-weight: 700;
             line-height: 1.15; overflow-wrap: anywhere; }}
</style></head>
<body><main class="frame">
{logo_html}
<div class="rule"></div>
<p class="headline"{dir_attrs(headline)}>{_escape(headline)}</p>
</main></body></html>
'''


def _page(ws: Path, round_id: str, package_id: str, size: str, width: int, height: int,
          brand: dict, source_data: dict, warnings: list[str]) -> str:
    if package_id == "store-screenshots":
        return _store_page(ws, round_id, package_id, size, width, height, brand, source_data,
                           warnings)
    if not source_data.get("file"):
        return _brand_page(ws, package_id, size, width, height, brand, source_data, warnings)
    colors = _colors(brand)
    faces = sheet.font_faces(ws, warnings, prefix="../../../", listed_only=True)
    font = _font(brand)
    logo = ws / "kit" / "logo" / "lockup.svg"
    if not logo.is_file():
        logo = ws / "kit" / "logo" / "mark.svg"
    logo_src = "../../../" + quote(logo.relative_to(ws).as_posix(), safe="/") \
        if logo.is_file() else ""
    # 42 px high suits a one-line lockup; a stacked one is sized so its small line reads
    logo_css = "max-height: 42px; max-width: 38%;"
    if logo.is_file() and logo.stem == "lockup":
        from . import legibility
        rel = logo.relative_to(ws).as_posix()
        try:
            need = legibility.min_width(ws, rel)
        except UserError:
            need = None
        ratio = _logo_ratio(ws, logo)
        if need and ratio and 42 * ratio < need:
            shown = min(need, round(width * 0.38))
            logo_css = f"width: {shown}px; height: auto;"
            if shown < need:
                warnings.append(f"{size}: " + legibility.warning_text(rel, need, shown,
                                                                      "this image"))
    source = source_data.get("file") if isinstance(source_data.get("file"), str) else ""
    caption = source_data.get("caption") if isinstance(source_data.get("caption"), str) else ""
    image_src = quote(Path("../" + source).as_posix(), safe="/") if source else ""
    image = (f'<img class="shot" src="{_escape(image_src)}" '
             f'alt="{_image_alt(ws)}">'
             if image_src else "")
    logo_html = f'<img class="logo" src="{_escape(logo_src)}" alt="Brand logo">' if logo_src else ""
    caption_html = (f'<p class="caption"{dir_attrs(caption)}>{_escape(caption)}</p>'
                    if caption else "")
    foot_html = f'<div class="foot">{caption_html}</div>' if caption_html else ""
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width={width}, initial-scale=1">
<title>{_escape(package_id)} · {_escape(size)}</title>
<style>
{faces}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; width: {width}px; height: {height}px; overflow: hidden; }}
body {{ font: 16px/1.35 {font}; color: {colors["text"]}; background: {colors["background"]}; }}
.frame {{ width: 100%; height: 100%; padding: {max(28, width // 28)}px; display: flex;
          flex-direction: column; gap: {max(18, height // 30)}px; }}
.top {{ display: flex; align-items: center; min-height: 46px; }}
.logo {{ display: block; {logo_css} }}
.shot-wrap {{ flex: 1; min-height: 0; display: flex; align-items: center; justify-content: center;
              background: {colors["surface"]}; border: 1px solid {colors["primary"]}33;
              border-radius: {max(10, width // 100)}px; overflow: hidden; }}
.shot {{ display: block; width: 100%; height: 100%; object-fit: cover; }}
.caption {{ margin: 0; font-size: {max(18, width // 42)}px; line-height: 1.2; font-weight: 600; }}
.foot {{ display: flex; align-items: baseline; }}
</style></head>
<body><main class="frame">
<div class="top">{logo_html}</div>
<div class="shot-wrap">{image}</div>
{foot_html}
</main></body></html>
'''


def _stage(ws: Path, round_id: str, package_id: str, sizes: list[str], stage: Path,
           brand: dict, data: dict, out_name: str) -> tuple[list[str], list[str]]:
    from . import packages
    noun = packages.product_noun(ws)
    warnings: list[str] = []
    size_data = _sizes()
    inputs = data.get("inputs") if isinstance(data.get("inputs"), list) else []
    files = []
    rows = []
    for index, name in enumerate(sizes):
        if name not in size_data:
            raise UserError(f"unknown size {name!r} in sizes.json")
        width, height = size_data[name]["width"], size_data[name]["height"]
        source_data = _input_at(inputs, index)
        if not source_data and isinstance(data.get("headline"), str):
            source_data = {"caption": data["headline"]}
        html = ws / "work" / round_id / "compose" / f"{name}.html"
        html.parent.mkdir(parents=True, exist_ok=True)
        html.write_text(_page(ws, round_id, package_id, name, width, height, brand,
                              source_data, warnings), encoding="utf-8")
        png = stage / f"{name}.png"
        render.html_to_png(html, png, width, height)
        problems = qa.check_png(png, width, height, root=ws)
        if problems:
            raise UserError(f"{name}.png: " + "; ".join(problems))
        files.append(f"deliveries/{out_name}/{name}.png")
        source = source_data.get("file") if isinstance(source_data.get("file"), str) else ""
        rows.append(f"| `{name}.png` | {width} x {height} | {size_data[name]['use']} | "
                    + (f"`{source}` |" if source else "logo and colours |"))
    made = (f"Made from real {packages.image_word(ws)}s of the {noun} and the approved "
            "brand kit." if any(_input_at(inputs, 0)) else
            "Made from the approved logo, colours and fonts, with no photo or screenshot.")
    lines = ["# " + packages.entry(package_id)["label"], "", made, "",
             "| File | Size | Use | Source |", "| --- | --- | --- | --- |"] + rows + [
                 "", "Sources: `work/" + round_id + "/compose/`"
                 + (" and `work/" + round_id + "/inputs/`." if any(_input_at(inputs, 0))
                    else ".")]
    (stage / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    files.append(f"deliveries/{out_name}/README.md")
    return sorted(files), warnings


def build(ws: Path, round_id: str, package_id: str, first_only: bool = True) -> dict:
    from . import packages

    ws = Path(ws)
    data = packages.package_data(ws, round_id)
    if data.get("id") != package_id:
        raise UserError(f"work/{round_id}/package.json is for {data.get('id')!r}, not {package_id!r}")
    if package_id not in ("store-screenshots", "social-posts"):
        raise UserError(f"{package_id} is not a store or social package")
    sizes = list(STORE if package_id == "store-screenshots" else SOCIAL)
    if first_only:
        sizes = [data.get("first_piece") or sizes[0]]
    brand = load_brand(ws / "brand.json")
    parent = ws / "deliveries"
    parent.mkdir(exist_ok=True)
    out_name = "social" if package_id == "social-posts" else "screenshots"

    def make(stage: Path):
        return _stage(ws, round_id, package_id, sizes, stage, brand, data, out_name)

    files, warnings = launch.swap_folder(parent, out_name, make, f"deliveries/{out_name}")
    return {"files": files, "warnings": warnings, "sizes": sizes,
            "first_piece": data.get("first_piece")}

"""Brand guidelines: one printable HTML document built from brand.json and the logo variants.

Sections, in order: cover, logo, misuse, colour, type, voice, applied. The logo variants are
copied through the launch sanitiser into logo/; the misuse panels are drawn from the sanitised
mark. Final: kit/guidelines/ from the locked logo, colours and type. Draft: work/<round>/guidelines/.
"""
import copy
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import quote

from . import fonts, launch
from .board import escape as _e, round_folder
from .brandfile import load_brand, validate_brand
from .cli_util import UserError
from .color import contrast_ratio, normalize_hex, parse_hex
from .sheet import SAFE_NAME, font_faces
from .state import _write_atomic
from .text import dir_attrs, has_arabic

PARTS = ("logo", "colors", "typography")
DEFAULT_NAME = "Example Project"
ARABIC_SAMPLE = "أبجد هوز حطي كلمن"
_VARIANT_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
SHAPES = frozenset(("path", "rect", "circle", "ellipse", "line", "polyline", "polygon"))
CROSS = "#D0021B"
# never a brand colour: the recoloured panel takes the first of these far from every brand colour
OFF_PALETTE = ("#FF00FF", "#00E676", "#FF6D00", "#00B8D4", "#FFEA00", "#AA00FF")
# what the mark draws; shapes inside these only shape or paint other shapes
NOT_DRAWN = frozenset(("defs", "mask", "clipPath", "linearGradient", "radialGradient", "pattern"))
READS = ("identity", "colors", "contrast_pairs", "typography", "logo", "voice")

CSS_TEMPLATE = """\
* { box-sizing: border-box; }
body { margin: 0 auto; max-width: 60rem; padding: 2rem 1.5rem; font: 16px/1.5 @BODY@;
       color: @TEXT@; background: @BG@; }
h1 { font-size: 2.4rem; margin: 0 0 0.5rem; }
h2 { font-size: 1.4rem; margin: 0 0 1rem; padding-bottom: 0.3rem; border-bottom: 1px solid @MUTED@; }
h3 { font-size: 0.95rem; margin: 1.5rem 0 0.5rem; color: @MUTED@; }
section { margin: 0 0 3rem; }
.guide { font-size: 0.85rem; color: @MUTED@; border-left: 3px solid @MUTED@; padding-left: 0.75rem; }
.tagline { font-size: 1.2rem; color: @MUTED@; }
.cover-logo { display: block; max-width: 100%; height: 8rem; margin: 2rem 0; }
.grid { display: flex; flex-wrap: wrap; gap: 1rem; }
figure { margin: 0; font-size: 0.8rem; color: @MUTED@; }
figcaption { margin-top: 0.35rem; }
.on { display: inline-flex; align-items: center; justify-content: center; width: 14rem;
      height: 7rem; padding: 1rem; border: 1px solid @MUTED@; border-radius: 6px; }
.on img { max-width: 100%; max-height: 100%; }
.clear-box { display: inline-block; padding: 2rem; border: 2px dashed @PRIMARY@; }
.clear-box img { display: block; height: 4rem; }
.misuse svg { display: block; width: 10rem; height: 10rem; border: 1px solid @MUTED@; border-radius: 6px; }
table { border-collapse: collapse; width: 100%; font-size: 0.9rem; }
th, td { text-align: left; padding: 0.35rem 0.5rem; border-bottom: 1px solid @MUTED@; }
.chip { display: inline-block; width: 2.5rem; height: 1.5rem; border: 1px solid @MUTED@; border-radius: 4px; }
.sample { display: inline-block; padding: 0.1rem 0.6rem; border-radius: 4px; font-weight: 600; }
.fail { color: @TEXT@; font-weight: 700; text-decoration: underline; }
.scale-row { display: flex; align-items: baseline; gap: 1rem; }
.size { flex: 0 0 7rem; font-size: 0.8rem; color: @MUTED@; }
.scale-row p { margin: 0.2rem 0; line-height: 1.2; }
.applied img { display: block; max-width: 18rem; max-height: 10rem; border: 1px solid @MUTED@; }
@page { size: A4; margin: 14mm; }
@media print {
  body { max-width: none; padding: 0; }
  section { break-before: page; margin: 0; }
  section#cover { break-before: auto; }
  figure, tr, .scale-row { break-inside: avoid; }
  .noprint { display: none; }
}
"""
# the page's own colours: brand roles, with a neutral fallback (and a warning) for a missing one
CSS_ROLES = (("@BG@", "background", "#FFFFFF"), ("@TEXT@", "text", "#1D1D1F"),
             ("@MUTED@", "muted", "#555555"), ("@PRIMARY@", "primary", "#E0245E"))


def _body_family(brand: dict) -> str:
    """The brand's text family for the guide body, when its name is safe."""
    typo = _section(brand, "typography")
    families = typo.get("families") if isinstance(typo.get("families"), list) else []
    for role in ("text", "display", "mono"):
        for fam in families:
            if not isinstance(fam, dict) or fam.get("role") != role:
                continue
            family = fam.get("family")
            if isinstance(family, str) and SAFE_NAME.match(family):
                return family
            files = fam.get("files")
            first = files[0] if isinstance(files, list) and files and isinstance(files[0], str) else ""
            folder = Path(first).parent.name if first else ""
            if SAFE_NAME.match(folder):
                return folder
    return ""


def _css(brand: dict, warnings: list[str]) -> str:
    css = CSS_TEMPLATE
    for token, role, fallback in CSS_ROLES:
        hexed = launch.role_hex(brand, role, "")
        if not hexed:
            warnings.append(f"colors.{role} is missing, so the page uses the neutral {fallback}")
            hexed = fallback
        css = css.replace(token, hexed.lower())
    family = _body_family(brand)
    body = f'"{family}", system-ui, sans-serif' if family else "system-ui, sans-serif"
    return css.replace("@BODY@", body)


GUIDE = ("To save a PDF: open this page in a browser, choose Print, then Save as PDF "
         "(the page is laid out for A4).")


def _section(brand: dict, key: str) -> dict:
    value = brand.get(key)
    return value if isinstance(value, dict) else {}


def _texts(value) -> list[str]:
    return [v for v in value if isinstance(v, str) and v.strip()] if isinstance(value, list) else []


def _check_brand(brand: dict) -> None:
    """The parts the guidelines read must have the right types; a missing part is only left out."""
    problems = [e for e in validate_brand(brand, "draft")
                if re.match(r"[a-z_]+", e).group() in READS and e not in
                [f"{key} is missing" for key in READS]]
    if problems:
        raise UserError("brand.json has values the guidelines cannot use: " + "; ".join(problems)
                        + "; fix them, then build the guidelines again")


def _brand_hexes(brand: dict) -> list[str]:
    hexes = []
    for spec in _section(brand, "colors").values():
        try:
            hexes.append(normalize_hex(spec.get("hex")))
        except (AttributeError, ValueError):
            continue
    return sorted(set(hexes))


def _load_variants(ws: Path, brand: dict, warnings: list[str]) -> dict:
    variants = _section(brand, "logo").get("variants")
    if not isinstance(variants, dict):
        raise UserError("brand.json has no logo variants")
    for name in launch.REQUIRED:
        if name not in variants:
            raise UserError(f"logo variant {name} is missing from brand.json; "
                            "add it before building the guidelines")
    loaded = {}
    for name in sorted(variants):
        if not _VARIANT_NAME.match(name):
            warnings.append(f"logo variant {name!r}: its name is not safe for a file name, left out")
            continue
        loaded[name] = launch.load_variant(ws, name, variants[name])
    return loaded


def _standalone(var: launch.Variant) -> str:
    root = ET.Element(launch.svg_tag("svg"), {"viewBox": var.viewbox, **var.attrs})
    root.extend(copy.deepcopy(c) for c in var.children)
    return ET.tostring(root, encoding="unicode") + "\n"


def _write_logo(stage: Path, name: str, var: launch.Variant) -> None:
    (stage / "logo" / f"{name}.svg").write_text(_standalone(var), encoding="utf-8")


def _cover(brand: dict, name: str) -> str:
    tagline = _section(brand, "identity").get("tagline")
    tag = (f'<p class="tagline"{dir_attrs(tagline)}>{_e(tagline)}</p>'
           if isinstance(tagline, str) and tagline.strip() else "")
    return (f'<section id="cover"><h1{dir_attrs(name)}>{_e(name)}</h1>{tag}'
            f'<p>Brand guidelines</p><img class="cover-logo" src="logo/lockup.svg" '
            f'alt="{_e(name)} lockup"><p class="guide noprint">{_e(GUIDE)}</p></section>')


def _logo(brand: dict, names: list[str], light: str, dark: str, warnings: list[str]) -> str:
    logo = _section(brand, "logo")
    figs = []
    for name in names:
        src = f"logo/{quote(name)}.svg"
        # inverse lockups on dark only; lockups and one-colour (-mono) variants on light only
        grounds = ([dark] if name.endswith("-inverse") else
                   [light] if name.startswith("lockup") or name.endswith("-mono")
                   else [light, dark])
        panels = " ".join(f'<div class="on" style="background: {bg}"><img src="{_e(src)}" '
                          f'alt="{_e(name)} on {bg}"></div>' for bg in grounds)
        figs.append(f'<figure>{panels}<figcaption>{_e(name)}: on '
                    f'{" and on ".join(grounds)}</figcaption></figure>')
    clear = logo.get("clear_space")
    if not (isinstance(clear, str) and clear.strip()):
        warnings.append("logo.clear_space is empty, so the clear space box has no rule")
        clear = "not set yet"
    size = logo.get("min_size_px")
    rules = (f'<h3>Clear space</h3><figure><div class="clear-box"><img src="logo/lockup.svg" '
             f'alt="lockup with its clear space"></div><figcaption>Keep the dashed area empty: '
             f'{_e(clear)}</figcaption></figure>')
    if isinstance(size, int) and not isinstance(size, bool) and size > 0:
        rules += (f'<h3>Smallest size</h3><figure><img src="logo/mark.svg" width="{size}" '
                  f'height="{size}" alt="mark at its smallest size"><figcaption>Never smaller than '
                  f'{size} px</figcaption></figure>')
    else:
        warnings.append("logo.min_size_px is not set, so the guidelines give no smallest size")
    return (f'<section id="logo"><h2>Logo</h2><div class="grid">{"".join(figs)}</div>'
            f'{rules}</section>')


MISUSE = (
    ("stretched", "Stretched: keep the proportions"),
    ("rotated", "Rotated: keep it upright"),
    ("recoloured", "Recoloured off-palette: use the brand colours only"),
    ("outlined", "Outlined: keep the shapes filled"),
    ("shadow", "Drop shadow: no effects on the mark"),
    ("busy", "Busy background: give it a calm surface"),
)


def _drawn(elem: ET.Element):
    """The shapes under elem that draw, leaving out masks, clip paths and other definitions."""
    for child in elem:
        tag = launch.local_name(child.tag) if isinstance(child.tag, str) else ""
        if tag in NOT_DRAWN:
            continue
        if tag in SHAPES:
            yield child
        yield from _drawn(child)


def _off_palette(brand_hexes: list[str], count: int) -> list[str]:
    """count fixed off-palette colours, each far from every brand colour when possible."""
    def far(c: str) -> bool:
        a = parse_hex(c)
        return all(sum((x - y) ** 2 for x, y in zip(a, parse_hex(h))) > 80 ** 2 for h in brand_hexes)
    usable = [c for c in OFF_PALETTE if far(c)] or [c for c in OFF_PALETTE if c not in brand_hexes]
    return [usable[i % len(usable)] for i in range(count)]


def _recolour(nested: ET.Element, brand_hexes: list[str]) -> None:
    """Paint every drawn colour of the mark with its own off-palette colour."""
    shapes = list(_drawn(nested))
    inherited = nested.get("fill") or "#000000"
    paints: list[str] = []
    for e in shapes:
        for key in ("fill", "stroke"):
            value = e.get(key) if key == "stroke" else (e.get("fill") or inherited)
            if value and value != "none" and value not in paints:
                paints.append(value)
    swap = dict(zip(paints, _off_palette(brand_hexes, len(paints))))
    for e in shapes:
        fill = e.get("fill") or inherited
        if fill in swap:
            e.set("fill", swap[fill])
        if e.get("stroke") in swap:
            e.set("stroke", swap[e.get("stroke")])


def _panel(i: int, kind: str, label: str, mark: launch.Variant, light: str, ink: str,
           brand_hexes: list[str]) -> str:
    q = launch.svg_tag
    root = ET.Element(q("svg"), {"viewBox": "0 0 160 160", "width": "160", "height": "160",
                                 "role": "img", "aria-label": label})
    pid = f"misuse-{i}"
    defs = ET.SubElement(root, q("defs"))
    ET.SubElement(root, q("rect"), {"width": "160", "height": "160", "fill": light})
    box = (10, 45, 140, 70) if kind == "stretched" else (30, 30, 100, 100)
    nested = launch.nested(mark, i, box)
    holder = ET.SubElement(root, q("g"))
    if kind == "stretched":
        nested.set("preserveAspectRatio", "none")
    elif kind == "rotated":
        holder.set("transform", "rotate(25 80 80)")
    elif kind == "recoloured":
        _recolour(nested, brand_hexes)
    elif kind == "outlined":
        width = launch.num(float(mark.viewbox.split()[2]) * 0.02)
        for e in _drawn(nested):
            e.set("fill", "none")
            e.set("stroke", ink)
            e.set("stroke-width", width)
    elif kind == "shadow":
        f = ET.SubElement(defs, q("filter"), {"id": f"{pid}-f", "x": "-20%", "y": "-20%",
                                              "width": "150%", "height": "150%"})
        ET.SubElement(f, q("feDropShadow"), {"dx": "5", "dy": "5", "stdDeviation": "3",
                                             "flood-color": "#000000", "flood-opacity": "0.6"})
        holder.set("filter", f"url(#{pid}-f)")
    else:
        p = ET.SubElement(defs, q("pattern"), {"id": f"{pid}-p", "width": "20", "height": "20",
                                               "patternUnits": "userSpaceOnUse",
                                               "patternTransform": "rotate(35)"})
        ET.SubElement(p, q("rect"), {"width": "20", "height": "20", "fill": "#F2C14E"})
        ET.SubElement(p, q("rect"), {"width": "10", "height": "20", "fill": "#3A7D44"})
        ET.SubElement(p, q("circle"), {"cx": "15", "cy": "10", "r": "4", "fill": "#C2185B"})
        ET.SubElement(root, q("rect"), {"width": "160", "height": "160", "fill": f"url(#{pid}-p)"})
        root.remove(holder)
        root.append(holder)
    holder.append(nested)
    cross = ET.SubElement(root, q("g"), {"class": "cross", "stroke": CROSS, "stroke-width": "6",
                                         "stroke-linecap": "round"})
    ET.SubElement(cross, q("line"), {"x1": "14", "y1": "14", "x2": "146", "y2": "146"})
    ET.SubElement(cross, q("line"), {"x1": "146", "y1": "14", "x2": "14", "y2": "146"})
    if not len(defs):
        root.remove(defs)
    return ET.tostring(root, encoding="unicode")


def _misuse(mark: launch.Variant, light: str, ink: str, brand_hexes: list[str]) -> str:
    figs = [f'<figure class="misuse" data-misuse="{kind}">{_panel(i, kind, label, mark, light, ink, brand_hexes)}'
            f'<figcaption><strong>Don\'t:</strong> {_e(label)}</figcaption></figure>'
            for i, (kind, label) in enumerate(MISUSE, 1)]
    return ('<!-- vst:misuse-start --><section id="misuse"><h2>Logo misuse</h2><p>Never change the '
            f'mark. Each of these is wrong:</p><div class="grid">{"".join(figs)}</div></section>'
            '<!-- vst:misuse-end -->')


def _colour(brand: dict, warnings: list[str]) -> str:
    colors = _section(brand, "colors")
    hexes, rows = {}, []
    roles = sorted(r for r in colors if not r.startswith("dark-")) + \
        sorted(r for r in colors if r.startswith("dark-"))
    for role in roles:
        spec = colors[role] if isinstance(colors[role], dict) else {}
        try:
            hexes[role] = normalize_hex(spec.get("hex"))
        except ValueError:
            warnings.append(f"colors.{role}: not a hex colour, left out")
            continue
        use = spec.get("use") if isinstance(spec.get("use"), str) else ""
        rows.append(f'<tr><td><span class="chip" style="background: {hexes[role]}"></span></td>'
                    f'<td>{_e(role)}</td><td>{hexes[role]}</td><td>{_e(use)}</td></tr>')
    pairs = []
    for i, pair in enumerate(brand.get("contrast_pairs") or []):
        if not isinstance(pair, dict):
            continue
        fg, bg, low = pair.get("fg"), pair.get("bg"), pair.get("min")
        if fg not in hexes or bg not in hexes or not isinstance(low, (int, float)):
            warnings.append(f"contrast_pairs[{i}]: a colour role or the minimum is missing, left out")
            continue
        ratio = contrast_ratio(hexes[fg], hexes[bg])
        verdict = "passes" if ratio >= low else '<span class="fail">below the minimum</span>'
        pairs.append(f'<tr class="pair"><td>{_e(fg)}</td><td>{_e(bg)}</td>'
                     f'<td><span class="sample" style="color: {hexes[fg]}; background: '
                     f'{hexes[bg]}">Aa</span></td><td>{ratio:.2f}</td><td>{low:g}</td>'
                     f'<td>{verdict}</td></tr>')
    table = ('<h3>Contrast</h3><table><tr><th>Text</th><th>Background</th><th>Sample</th>'
             f'<th>Ratio</th><th>Minimum</th><th>Result</th></tr>{"".join(pairs)}</table>'
             if pairs else "")
    return ('<section id="colour"><h2>Colour</h2><table><tr><th></th><th>Role</th><th>Hex</th>'
            f'<th>Use</th></tr>{"".join(rows)}</table>{table}</section>')


def _arabic_slugs() -> tuple[set[str], set[str]]:
    """(slugs, family names) of catalogue families that cover Arabic."""
    try:
        cat = fonts.load_catalogue()
    except UserError:
        return set(), set()
    found = [f for f in cat["families"] if "arabic" in f.get("scripts", [])]
    return {f["slug"] for f in found}, {f["family"] for f in found}


def _covers_arabic(fam: dict, slugs: set[str], names: set[str]) -> bool:
    files = fam.get("files") if isinstance(fam.get("files"), list) else []
    family = fam.get("family")
    return (isinstance(family, str) and family in names) or any(
        isinstance(f, str) and Path(f).parent.name in slugs for f in files)


def _type(brand: dict, name: str, faces: str, warnings: list[str]) -> str:
    typo = _section(brand, "typography")
    scale = sorted({s for s in typo.get("scale") or [] if isinstance(s, int) and not isinstance(s, bool) and s > 0},
                   reverse=True)
    if not scale:
        warnings.append("typography.scale is empty, so the type section shows 16 px only")
        scale = [16]
    body = min(scale, key=lambda x: (abs(x - 16), x))  # the size nearest 16 px reads as body text
    labels, heading = [], 0
    for size in scale:
        if size > body:
            heading += 1
            labels.append(f"H{heading}")
        else:
            labels.append("Body" if size == body else "Small")
    latin = name if not has_arabic(name) else DEFAULT_NAME
    identity = _section(brand, "identity")
    arabic = next((s for s in (identity.get("spelling"), identity.get("name"))
                   if isinstance(s, str) and has_arabic(s)), ARABIC_SAMPLE)
    slugs, names = _arabic_slugs()
    blocks = []
    families = typo.get("families") if isinstance(typo.get("families"), list) else []
    for i, fam in enumerate(families, 1):
        if not isinstance(fam, dict):
            continue
        family = fam.get("family") if isinstance(fam.get("family"), str) else ""
        files = fam.get("files") if isinstance(fam.get("files"), list) else []
        if not SAFE_NAME.match(family):
            first = files[0] if files and isinstance(files[0], str) else ""
            family = Path(first).parent.name if first else ""
        if not SAFE_NAME.match(family):
            warnings.append(f"typography family {i}: its name is not safe for a font name, left out")
            continue
        if f'font-family: "{family}"' not in faces:
            warnings.append(f'typography family "{family}": no font file under kit/type/, '
                            "shown in a fallback font")
        role = fam.get("role") if isinstance(fam.get("role"), str) and fam.get("role") else "role not set"
        ar = _covers_arabic(fam, slugs, names)
        lines = []
        for label, size in zip(labels, scale):
            style = _e(f'font-family: "{family}"; font-size: {size}px')
            lines.append(f'<div class="scale-row"><span class="size">{label} · {size} px</span>'
                         f'<p style="{style}" dir="ltr">{_e(latin)}</p></div>')
            if ar:
                lines.append(f'<div class="scale-row"><span class="size">{label} · {size} px</span>'
                             f'<p style="{style}" dir="rtl" lang="ar">{_e(arabic)}</p></div>')
        blocks.append(f'<h3>{_e(role)} · {_e(family)}</h3>{"".join(lines)}')
    return f'<section id="type"><h2>Type</h2>{"".join(blocks)}</section>'


def _voice(brand: dict, warnings: list[str]) -> str:
    voice = _section(brand, "voice")
    parts = []
    for key, title in (("tone", "Traits"), ("use", "Do"), ("avoid", "Don't")):
        items = _texts(voice.get(key))
        if items:
            parts.append(f"<h3>{title}</h3><ul>"
                         + "".join(f"<li{dir_attrs(t)}>{_e(t)}</li>" for t in items) + "</ul>")
    if not parts:
        warnings.append("brand.json voice is empty (tone, use, avoid), so the guidelines "
                        "have no voice section")
        return ""
    return f'<section id="voice"><h2>Voice</h2>{"".join(parts)}</section>'


def _applied(ws: Path, up: str, rel: str, command: str, warnings: list[str]) -> str:
    folder = ws / rel
    files = []
    if folder.is_dir() and not folder.is_symlink():
        files = sorted(p.name for p in folder.iterdir()
                       if p.suffix.lower() in (".png", ".svg") and p.is_file() and not p.is_symlink())
    if not files:
        warnings.append(f"{rel}/ has no launch files yet, so the guidelines have no "
                        f"applied section; run {command}, then build the guidelines again")
        return ""
    figs = "".join(f'<figure><img src="{_e(up + rel + "/" + quote(n))}" alt="{_e(n)}">'
                   f'<figcaption>{_e(n)}</figcaption></figure>' for n in files)
    return (f'<section id="applied" class="applied"><h2>Applied</h2><p>The launch files, made '
            f'from the approved logo.</p><div class="grid">{figs}</div></section>')


def _page(ws: Path, brand: dict, variants: dict, up: str, draft_round: str | None,
          warnings: list[str]) -> str:
    raw = _section(brand, "identity").get("name")
    name = raw.strip() if isinstance(raw, str) and raw.strip() else DEFAULT_NAME
    light = launch.role_hex(brand, "background", "#FFFFFF")
    dark = launch.role_hex(brand, "dark-background", "#111111")
    ink = launch.role_hex(brand, "text", "#1D1D1F")
    faces = font_faces(ws, warnings, up, listed_only=True)
    rel, command = (("deliveries/launch", "vst.py export launch") if draft_round is None else
                    (f"work/{draft_round}/launch", f"vst.py export launch --draft --round {draft_round}"))
    body = (_cover(brand, name) + _logo(brand, list(variants), light, dark, warnings)
            + _misuse(variants["mark"], light, ink, _brand_hexes(brand)) + _colour(brand, warnings)
            + _type(brand, name, faces, warnings) + _voice(brand, warnings)
            + _applied(ws, up, rel, command, warnings))
    return ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'<title>{_e(f"Brand guidelines · {name}")}</title>\n<style>\n{faces}{_css(brand, warnings)}</style>\n'
            f'</head>\n<body>\n{body}\n</body>\n</html>\n')


def build_guidelines(ws: Path, draft: bool = False, round_id: str | None = None) -> dict:
    """Build kit/guidelines/ (approved) or work/<round>/guidelines/ (draft)."""
    ws = Path(ws)
    if draft:
        rid = launch.draft_round(ws, round_id)
    elif round_id is not None:
        raise UserError("--round is only for a draft; add --draft")
    else:
        launch.require_locked(ws, PARTS, "build the guidelines (or show the client a draft "
                                         "first: vst.py guidelines --draft)")
    brand = load_brand(ws / "brand.json")
    _check_brand(brand)
    warnings: list[str] = []
    variants = _load_variants(ws, brand, warnings)
    warnings += launch.edge_warnings(brand, variants["mark"])
    if draft:
        parent, rel, up = round_folder(ws, rid), f"work/{rid}", "../../../"
        parent.mkdir(parents=True, exist_ok=True)
    else:
        parent, rel, up = ws / "kit", "kit", "../../"
        if parent.is_symlink() or (parent.exists() and not parent.is_dir()):
            raise UserError("kit is not a folder, not written")
        parent.mkdir(exist_ok=True)

    def build(stage: Path) -> list[str]:
        (stage / "logo").mkdir()
        for name, var in variants.items():
            _write_logo(stage, name, var)
        _write_atomic(stage / "index.html", _page(ws, brand, variants, up, rid if draft else None, warnings))
        return sorted(f"{rel}/guidelines/" + p.relative_to(stage).as_posix()
                      for p in stage.rglob("*") if p.is_file())

    files = launch.swap_folder(parent, "guidelines", build, f"{rel}/guidelines")
    return {"draft": draft, "files": files, "warnings": warnings}

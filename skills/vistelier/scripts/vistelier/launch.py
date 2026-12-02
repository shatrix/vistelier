"""Launch essentials: favicons, app icons, link preview, README headers and banners.

Every file is composed from the locked logo variants. The variants are inlined as nested <svg>
elements, so the delivered SVGs are self-contained and font-free. All files are built in a
temporary folder and swapped into deliveries/launch/ at the end.
"""
import copy
import os
import re
import shutil
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Callable, TypeVar

from . import locks, qa, render
from .board import round_folder
from .brandfile import load_brand
from .cli_util import UserError
from .color import normalize_hex
from .state import check_round_id, load_state
from .text import has_arabic

T = TypeVar("T")
NS = "http://www.w3.org/2000/svg"
XLINK = "http://www.w3.org/1999/xlink"
ET.register_namespace("", NS)
ET.register_namespace("xlink", XLINK)

REQUIRED = ("mark", "lockup", "lockup-inverse")
OPTIONAL = ("icon", "lockup-ar", "lockup-ar-inverse")
ALLOWED_TAGS = frozenset((
    "svg", "g", "path", "rect", "circle", "ellipse", "line", "polyline", "polygon", "defs",
    "linearGradient", "radialGradient", "stop", "clipPath", "mask", "use", "title", "desc"))
ALLOWED_ATTRS = frozenset((
    "id", "d", "x", "y", "width", "height", "cx", "cy", "r", "rx", "ry", "x1", "y1", "x2", "y2",
    "points", "transform", "viewBox", "preserveAspectRatio", "fill", "fill-rule", "fill-opacity",
    "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin", "stroke-miterlimit",
    "stroke-dasharray", "stroke-opacity", "opacity", "clip-path", "clip-rule", "mask", "offset",
    "stop-color", "stop-opacity", "gradientUnits", "gradientTransform", "spreadMethod", "fx", "fy",
    "href", "version"))
PRESENTATION = frozenset((
    "fill", "fill-rule", "fill-opacity", "stroke", "stroke-width", "stroke-linecap",
    "stroke-linejoin", "stroke-miterlimit", "stroke-dasharray", "stroke-opacity", "opacity",
    "clip-path", "clip-rule", "mask", "stop-color", "stop-opacity"))
_IGNORED_ATTR = re.compile(r"(data-|aria-).*|role|class\Z")
_URL_CALL = re.compile(r"url\(", re.I)
_URL_OK = re.compile(r"url\(\s*(['\"]?)#[^()\s'\"]*\1\s*\)", re.I)
_ID_REF = re.compile(r"url\(\s*(['\"]?)#")
_XML_ENCODING = re.compile(rb"^\s*<\?xml[^>]*?encoding\s*=\s*[\"']([^\"']+)", re.I)
_URL_REF = re.compile(r"url\(\s*['\"]?#([^()\s'\"]*)")
# elements that never draw on their own: a display:none on them must not remove them
NON_RENDERING = frozenset(("defs", "linearGradient", "radialGradient", "stop", "clipPath", "mask"))
_NUM = re.compile(r"\s*(-?\d+(?:\.\d+)?)")


def svg_tag(tag: str) -> str:
    return f"{{{NS}}}{tag}"


def num(v: float) -> str:
    text = f"{v:.2f}".rstrip("0").rstrip(".")
    return text or "0"


class Variant:
    def __init__(self, name: str, viewbox: str, attrs: dict, children: list):
        self.name, self.viewbox, self.attrs, self.children = name, viewbox, attrs, children


def local_name(name: str) -> str:
    return name.rsplit("}", 1)[-1]


def _viewbox(root: ET.Element) -> str | None:
    vb = root.get("viewBox")
    if vb:
        parts = re.split(r"[\s,]+", vb.strip())
        try:
            nums = [float(p) for p in parts]
        except ValueError:
            return None
        return " ".join(parts) if len(nums) == 4 and nums[2] > 0 and nums[3] > 0 else None
    sizes = [_NUM.match(root.get(k) or "") for k in ("width", "height")]
    if all(sizes) and all(float(m.group(1)) > 0 for m in sizes):
        return f"0 0 {sizes[0].group(1)} {sizes[1].group(1)}"
    return None


def _apply_style(elem: ET.Element, label: str) -> None:
    """Turn style="prop: value" into presentation attributes (the style value wins)."""
    text = elem.attrib.pop("style", None)
    if text is None:
        return
    low = text.lower()
    if "\\" in text or "@" in text or "expression" in low or len(_URL_CALL.findall(text)) != len(
            _URL_OK.findall(text)):
        raise UserError(f"{label}: its style has something that is not allowed")
    for decl in re.sub(r"/\*.*?\*/", "", text, flags=re.S).split(";"):
        prop, sep, value = decl.partition(":")
        prop, value = prop.strip().lower(), re.sub(r"\s*!important\s*\Z", "", value.strip(), flags=re.I)
        if sep and prop in PRESENTATION and value:
            elem.set(prop, value)


def _declarations(text: str) -> dict:
    out = {}
    for decl in re.sub(r"/\*.*?\*/", "", text, flags=re.S).split(";"):
        prop, sep, value = decl.partition(":")
        if sep:
            out[prop.strip().lower()] = re.sub(r"\s*!important\s*\Z", "", value.strip(),
                                               flags=re.I).strip().lower()
    return out


def _hidden(elem: ET.Element) -> bool:
    """Hidden by display:none or visibility:hidden, as an attribute or in style (the style wins)."""
    values = {k: (elem.get(k) or "").strip().lower() for k in ("display", "visibility")}
    values.update({k: v for k, v in _declarations(elem.get("style") or "").items() if k in values})
    return values["display"] == "none" or values["visibility"] in ("hidden", "collapse")


def _check_attrs(elem: ET.Element, label: str) -> None:
    for key in ("display", "visibility"):
        elem.attrib.pop(key, None)  # the hidden ones were removed with their content
    _apply_style(elem, label)
    for key in list(elem.attrib):
        if _IGNORED_ATTR.match(key):
            del elem.attrib[key]  # does not affect how the shapes draw
            continue
        value = elem.attrib[key]
        if key.startswith("{"):
            if key == f"{{{XLINK}}}href":
                name = "href"
            else:
                del elem.attrib[key]  # editor metadata (inkscape, sodipodi) and the like
                continue
        else:
            name = key
        if name.lower().startswith("on"):
            raise UserError(f"{label}: has the event attribute {name}, which is not allowed")
        if name not in ALLOWED_ATTRS:
            raise UserError(f"{label}: has the attribute {name}, which is not allowed "
                            "(use plain shapes with fill and stroke attributes)")
        if name == "href" and not value.startswith("#"):
            raise UserError(f"{label}: links to something outside the file ({value[:60]})")
        if "\\" in value:
            raise UserError(f"{label}: the {name} value has a backslash, which is not allowed")
        if len(_URL_CALL.findall(value)) != len(_URL_OK.findall(value)):
            raise UserError(f"{label}: the {name} value refers to something outside the file")


def _clean(elem: ET.Element, label: str) -> None:
    """Allowlist: only plain shapes, gradients, clips and masks; no text, style, script, image."""
    for child in list(elem):
        if not isinstance(child.tag, str) or not child.tag.startswith(f"{{{NS}}}"):
            elem.remove(child)  # editor metadata (inkscape, sodipodi) and the like
            continue
        if local_name(child.tag) == "metadata" or (
                _hidden(child) and local_name(child.tag) not in NON_RENDERING):
            elem.remove(child)  # hidden editor layers (guides, sketches) never draw
            continue
        if local_name(child.tag) not in ALLOWED_TAGS:
            raise UserError(f"{label}: has <{local_name(child.tag)}>, which is not allowed "
                            "(convert text to outlines; no style, script or image)")
        _clean(child, label)
    _check_attrs(elem, label)


def _check_references(root: ET.Element, label: str) -> None:
    """Every url(#id) and href="#id" must point at an element that is still in the file."""
    ids = {e.get("id") for e in root.iter() if e is not root and e.get("id")}
    for e in root.iter():
        for key, value in e.attrib.items():
            if key == "id":
                continue
            found = [value[1:]] if local_name(key) == "href" and value.startswith("#") \
                else _URL_REF.findall(value)
            for ref in found:
                if ref not in ids:
                    raise UserError(f"{label}: refers to #{ref}, which is not in the file "
                                    "(was it in a hidden layer?)")


def load_variant(ws: Path, name: str, spec: dict) -> Variant:
    rel = spec.get("svg") if isinstance(spec, dict) else None
    if not isinstance(rel, str) or not rel:
        raise UserError(f"logo variant {name} has no svg file")
    label = f"logo variant {name} ({rel})"
    path = (ws / rel).resolve()
    if Path(rel).is_absolute() or not path.is_relative_to(ws.resolve()):
        raise UserError(f"{label}: is outside the workspace")
    try:
        data = qa.read_bytes(path, root=ws)
    except UserError as e:
        raise UserError(f"{label}: {e}") from None
    low = data.lower()
    if b"<!doctype" in low or b"<!entity" in low:
        raise UserError(f"{label}: has a DOCTYPE or ENTITY, which is not allowed")
    declared = _XML_ENCODING.match(data)
    if b"\x00" in data or data[:2] in (b"\xff\xfe", b"\xfe\xff") or (
            declared and declared.group(1).lower() not in (b"utf-8", b"us-ascii")):
        raise UserError(f"{label}: must be UTF-8 text")
    try:
        root = ET.fromstring(data)
    except ET.ParseError as e:
        raise UserError(f"{label}: is not valid SVG ({e})") from None
    if root.tag != svg_tag("svg"):
        raise UserError(f"{label}: is not an SVG file")
    viewbox = _viewbox(root)
    if viewbox is None:
        raise UserError(f"{label}: has no usable viewBox or width and height")
    if _hidden(root):
        raise UserError(f"{label}: is hidden (display:none or visibility:hidden on the svg), "
                        "so there is nothing to draw")
    _clean(root, label)
    _check_references(root, label)
    skip = {"id", "x", "y", "width", "height", "viewBox", "preserveAspectRatio", "version",
            "transform", "href"}
    attrs = {k: v for k, v in root.attrib.items() if k in ALLOWED_ATTRS and k not in skip}
    children = list(root)
    if root.get("transform"):
        group = ET.Element(svg_tag("g"), {"transform": root.get("transform")})
        group.extend(children)
        children = [group]
    return Variant(name, viewbox, attrs, children)


def _prefix_attrs(e: ET.Element, prefix: str) -> None:
    for key, value in list(e.attrib.items()):
        if key == "id":
            e.set(key, prefix + value)
        elif local_name(key) == "href" and value.startswith("#"):
            e.set(key, "#" + prefix + value[1:])
        elif "url(" in value:
            e.set(key, _ID_REF.sub(lambda m: f"url({m.group(1)}#{prefix}", value))


def _prefix_ids(elem: ET.Element, prefix: str) -> None:
    for e in elem.iter():
        _prefix_attrs(e, prefix)


def nested(var: Variant, index: int, box: tuple) -> ET.Element:
    x, y, w, h = box
    el = ET.Element(svg_tag("svg"), {"x": num(x), "y": num(y), "width": num(w), "height": num(h),
                                "viewBox": var.viewbox, "preserveAspectRatio": "xMidYMid meet"})
    root_attrs = ET.Element(svg_tag("g"), var.attrs)
    _prefix_attrs(root_attrs, f"v{index}-")
    el.attrib.update(root_attrs.attrib)
    for child in var.children:
        copied = copy.deepcopy(child)
        _prefix_ids(copied, f"v{index}-")
        el.append(copied)
    return el


def compose(width: int, height: int, background: str | None, placed: list) -> str:
    """One SVG document: an optional background and the variants placed as (variant, box)."""
    root = ET.Element(svg_tag("svg"), {"width": str(width), "height": str(height),
                                  "viewBox": f"0 0 {width} {height}"})
    if background:
        ET.SubElement(root, svg_tag("rect"), {"width": str(width), "height": str(height), "fill": background})
    for i, (var, box) in enumerate(placed, 1):
        root.append(nested(var, i, box))
    return ET.tostring(root, encoding="unicode") + "\n"


def _margin_box(w: int, h: int, mx: float, my: float) -> tuple:
    return (w * mx, h * my, w * (1 - 2 * mx), h * (1 - 2 * my))


def _stack(box: tuple, count: int) -> list[tuple]:
    x, y, w, h = box
    gap = 0.08 * h if count > 1 else 0
    each = (h - gap * (count - 1)) / count
    return [(x, y + i * (each + gap), w, each) for i in range(count)]


def _wide(w, h, bg, variants, mx, my) -> str:
    boxes = _stack(_margin_box(w, h, mx, my), len(variants))
    return compose(w, h, bg, list(zip(variants, boxes)))


def _square(size: int, bg: str | None, var: Variant, inset: float) -> str:
    pad = size * inset
    return compose(size, size, bg, [(var, (pad, pad, size - 2 * pad, size - 2 * pad))])


def role_hex(brand: dict, role: str, fallback: str) -> str:
    try:
        return normalize_hex(brand["colors"][role]["hex"])
    except (KeyError, TypeError, ValueError):
        return fallback


def _load_all(ws: Path, brand: dict) -> dict:
    logo = brand.get("logo")
    variants = logo.get("variants") if isinstance(logo, dict) else None
    if not isinstance(variants, dict):
        raise UserError("brand.json has no logo variants")
    for name in REQUIRED:
        if name not in variants:
            raise UserError(f"logo variant {name} is missing from brand.json; add it before exporting")
    return {name: load_variant(ws, name, variants[name])
            for name in REQUIRED + OPTIONAL if name in variants}


# (file, size text, use); sources go in src/, deliveries at the top
INFO = {
    "favicon.ico": ("16, 32 and 48 px", "Classic browser tab icon: <link rel=\"icon\" href=\"/favicon.ico\" sizes=\"48x48\">"),
    "favicon.svg": ("scalable", "Modern browser tab icon: <link rel=\"icon\" href=\"/favicon.svg\" type=\"image/svg+xml\">"),
    "apple-touch-icon.png": ("180 x 180", "iOS home-screen icon"),
    "icon-192.png": ("192 x 192", "Web app manifest icon"),
    "icon-512.png": ("512 x 512", "Web app manifest icon, large"),
    "icon-maskable-512.png": ("512 x 512", "Web app manifest maskable icon; the mark stays in the central 60%"),
    "app-icon-1024.png": ("1024 x 1024", "App store and master app icon"),
    "android-foreground-432.png": ("432 x 432", "Android adaptive icon, foreground layer; the mark stays in the central 60%"),
    "android-background-432.png": ("432 x 432", "Android adaptive icon, background layer"),
    "avatar-400.png": ("400 x 400", "Profile picture for social accounts"),
    "link-preview.png": ("1200 x 630", "Link preview: og:image and twitter:image"),
    "readme-header-light.svg": ("1280 x 320, scalable", "README header on light backgrounds"),
    "readme-header-light.png": ("1280 x 320", "README header on light backgrounds, raster"),
    "readme-header-dark.svg": ("1280 x 320, scalable", "README header on dark backgrounds"),
    "readme-header-dark.png": ("1280 x 320", "README header on dark backgrounds, raster"),
    "banner-x.png": ("1500 x 500", "Banner for X"),
    "banner-linkedin.png": ("1584 x 396", "Banner for LinkedIn"),
}


def _readme(name: str, sources: list[str]) -> str:
    lines = [f"# Launch essentials{' for ' + name if name else ''}", "",
             "Composed from the approved logo variants. Every SVG is self-contained and has no live text.",
             "", "| File | Size | Use |", "| --- | --- | --- |"]
    for file in sorted(INFO):
        lines.append(f"| `{file}` | {INFO[file][0]} | {INFO[file][1].replace('|', '/')} |")
    for src in sources:
        lines.append(f"| `src/{src}` | scalable | Composed source of the matching PNG |")
    return "\n".join(lines) + "\n"


NOT_CHECKED = [
    "Not checked by a script, look by eye: that the mark stays inside the safe zone "
    "(the central 60%) of the maskable and Android icons",
    "Not checked by a script, look by eye: that the mark still reads at small sizes "
    "(the 16 and 32 px favicon)",
]
# only for a brand with Arabic: an Arabic name or spelling, or a lockup-ar variant
ARABIC_CHECK = "Not checked by a script, look by eye: Arabic letter joining and dots in the lockups"


def _build(ws: Path, stage: Path, brand: dict, v: dict) -> list[str]:
    """Write every file into stage; return notes."""
    notes = []
    surface = role_hex(brand, "surface", role_hex(brand, "background", "#FFFFFF"))
    light_bg = role_hex(brand, "background", "#FFFFFF")
    dark_bg = role_hex(brand, "dark-background", "#111111")
    mark = v["mark"]
    stack_ar = has_arabic_name(brand)
    src = stage / "src"
    src.mkdir()

    any_icon = _square(1024, None, v["icon"], 0) if "icon" in v else _square(1024, surface, mark, 0.125)
    sources = {
        "icon.svg": any_icon,
        "icon-maskable.svg": _square(1024, surface, mark, 0.2),
        "android-foreground.svg": _square(432, None, mark, 0.2),
        "android-background.svg": compose(432, 432, surface, []),
        "link-preview.svg": _wide(1200, 630, light_bg, _lockups(v, stack_ar), 0.15, 0.17),
        "banner-x.svg": _wide(1500, 500, light_bg, _lockups(v, stack_ar), 0.2, 0.2),
        "banner-linkedin.svg": _wide(1584, 396, light_bg, _lockups(v, stack_ar), 0.2, 0.15),
    }
    dark = [v["lockup-inverse"]] + (
        [v["lockup-ar-inverse"]] if stack_ar and "lockup-ar-inverse" in v else [])
    if "lockup-ar" in v and not stack_ar:
        notes.append("lockup-ar is not used: the brand identity has no Arabic spelling, "
                     "so the layouts use lockup alone and the file stays in kit/logo/")
    elif stack_ar and "lockup-ar" in v and "lockup-ar-inverse" not in v:
        notes.append("lockup-ar-inverse is missing, so the dark README header shows only the first lockup")
    top = {
        "favicon.svg": _square(64, None, mark, 0),
        "readme-header-light.svg": _wide(1280, 320, light_bg, _lockups(v, stack_ar), 0.1, 0.12),
        "readme-header-dark.svg": _wide(1280, 320, dark_bg, dark, 0.1, 0.12),
    }
    for name, text in sources.items():
        (src / name).write_text(text, encoding="utf-8")
    for name, text in top.items():
        (stage / name).write_text(text, encoding="utf-8")

    rasters = [
        ("apple-touch-icon.png", "icon.svg", 180, 180), ("icon-192.png", "icon.svg", 192, 192),
        ("icon-512.png", "icon.svg", 512, 512), ("icon-maskable-512.png", "icon-maskable.svg", 512, 512),
        ("app-icon-1024.png", "icon.svg", 1024, 1024),
        ("android-foreground-432.png", "android-foreground.svg", 432, 432),
        ("android-background-432.png", "android-background.svg", 432, 432),
        ("avatar-400.png", "icon.svg", 400, 400), ("link-preview.png", "link-preview.svg", 1200, 630),
        ("banner-x.png", "banner-x.svg", 1500, 500), ("banner-linkedin.png", "banner-linkedin.svg", 1584, 396),
    ]
    for png, source, w, h in rasters:
        render.svg_to_png(src / source, stage / png, w, h)
    for kind in ("light", "dark"):
        render.svg_to_png(stage / f"readme-header-{kind}.svg", stage / f"readme-header-{kind}.png", 1280, 320)
    work = stage / ".work"
    work.mkdir()
    pngs = []
    for size in (16, 32, 48):
        render.svg_to_png(stage / "favicon.svg", work / f"{size}.png", size, size)
        pngs.append(work / f"{size}.png")
    render.write_ico(pngs, stage / "favicon.ico")
    shutil.rmtree(work)
    name = brand.get("identity", {}).get("name", "") if isinstance(brand.get("identity"), dict) else ""
    (stage / "README.md").write_text(_readme(name if isinstance(name, str) else "", sorted(sources)),
                                     encoding="utf-8")
    arabic = [ARABIC_CHECK] if stack_ar or "lockup-ar" in v else []
    return notes + NOT_CHECKED[:1] + arabic + NOT_CHECKED[1:]


_SHAPES = frozenset(("path", "rect", "circle", "ellipse", "line", "polyline", "polygon"))
# shapes inside these only shape or paint other shapes
_NOT_DRAWN = frozenset(("defs", "mask", "clipPath", "linearGradient", "radialGradient", "pattern"))


def _first_fill(elems: list, inherited: str) -> str | None:
    """The fill of the first shape that paints a fill, inheriting it from groups."""
    for e in elems:
        tag = local_name(e.tag) if isinstance(e.tag, str) else ""
        if tag in _NOT_DRAWN:
            continue
        fill = (e.get("fill") or inherited).strip()
        if tag in _SHAPES:
            if fill.lower() != "none":
                return fill
            continue
        found = _first_fill(list(e), fill)
        if found is not None:
            return found
    return None


def edge_warnings(brand: dict, mark: Variant) -> list[str]:
    """A warning for each background role that has the exact colour of the mark's first
    painted shape (its outermost shape): on that background the mark's edge disappears."""
    fill = _first_fill(mark.children, mark.attrs.get("fill") or "#000000")
    try:
        fill = normalize_hex(fill)
    except ValueError:
        return []  # a gradient or a named colour is not compared
    return [f"the mark's outer shape is the same colour as {role} ({fill}), so its edge "
            "disappears there" for role in ("background", "dark-background")
            if role_hex(brand, role, "") == fill]


def has_arabic_name(brand: dict) -> bool:
    """True when the brand's identity says the name has an Arabic spelling."""
    identity = brand.get("identity")
    if not isinstance(identity, dict):
        return False
    return any(isinstance(identity.get(k), str) and has_arabic(identity[k])
               for k in ("spelling", "name"))


def _lockups(v: dict, stack_ar: bool) -> list[Variant]:
    return [v["lockup"]] + ([v["lockup-ar"]] if stack_ar and "lockup-ar" in v else [])


def _verify(stage: Path) -> list[str]:
    problems = []
    for path in sorted(p for p in stage.rglob("*") if p.is_file()):
        rel = path.relative_to(stage).as_posix()
        if path.suffix == ".png":
            size = PNG_EXPECTED.get(path.name)
            found = qa.check_png(path, *(size or (None, None)), root=stage)
        elif path.suffix == ".ico":
            found = qa.check_ico(path, [16, 32, 48], root=stage)
        elif path.suffix == ".svg":
            found = qa.check_file(path, root=stage)
            if not found and qa.svg_has_text(path, root=stage):
                found = ["has <text>"]
        else:
            found = qa.check_file(path, min_bytes=1, root=stage)
        problems += [f"{rel}: {p}" for p in found]
    return problems


PNG_EXPECTED = {n: tuple(int(x) for x in re.findall(r"\d+", INFO[n][0])[:2])
                for n in INFO if n.endswith(".png")}


def draft_round(ws: Path, round_id: str | None) -> str:
    if round_id is None:
        round_id = load_state(ws).get("round") or None
    if not round_id:
        raise UserError("no current round; pass --round ID, such as system-r01, "
                        "or set one with vst.py step")
    check_round_id(round_id)
    return round_id


def require_locked(ws: Path, parts: tuple[str, ...], hint: str) -> None:
    """Each part must be locked and unchanged since; hint says what to run after locking."""
    for part in parts:
        if part not in load_state(ws).get("locks", {}):
            raise UserError(f"{part} is not locked; get the client's approval and run: "
                            f"vst.py lock {part} --note \"why it is approved\", then {hint}")
        stored = load_state(ws)["locks"][part]
        if not isinstance(stored, dict) or locks.part_digest(ws, part) != stored.get("sha256"):
            raise UserError(f"{part} changed after it was approved; ask the client and lock it again")


def swap_folder(parent: Path, name: str, build: Callable[[Path], T], label: str | None = None) -> T:
    """Build parent/name in a temporary folder, then swap it into place.

    The earlier folder is put back when the swap fails; when even that fails, it is kept and
    the error says where. label names parent/name in messages (default: name)."""
    final = parent / name
    label = label or name
    if final.is_symlink() or final.is_file():
        raise UserError(f"{label} is not a folder, not replaced")
    stage = Path(tempfile.mkdtemp(dir=parent, prefix=f".{name}-"))
    old = None
    keep_old = False
    try:
        result = build(stage)
        os.chmod(stage, 0o755)
        if final.exists():
            old = Path(tempfile.mkdtemp(dir=parent, prefix=f".{name}-old-"))
            os.rename(final, old / name)
        try:
            os.rename(stage, final)
        except BaseException:
            if old is not None:
                try:
                    os.rename(old / name, final)
                except OSError:
                    keep_old = True
                    raise UserError(f"could not put the earlier {label} back; "
                                    f"it is kept in {old / name}") from None
            raise
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        if old is not None and not keep_old:
            shutil.rmtree(old, ignore_errors=True)
        raise
    if old is not None:
        shutil.rmtree(old, ignore_errors=True)
    return result


def _target(ws: Path, draft: bool, round_id: str | None) -> tuple[Path, str]:
    """(the folder that holds launch/, its workspace-relative name)."""
    if draft:
        rid = draft_round(ws, round_id)
        parent, rel = round_folder(ws, rid), f"work/{rid}"
        parent.mkdir(parents=True, exist_ok=True)
        return parent, rel
    if round_id is not None:
        raise UserError("--round is only for a draft; add --draft")
    require_locked(ws, ("logo",), "export (or show the client a draft first: "
                                  "vst.py export launch --draft)")
    parent = ws / "deliveries"
    if parent.is_symlink() or (parent.exists() and not parent.is_dir()):
        raise UserError("deliveries is not a folder, not written")
    return parent, "deliveries"


def export_launch(ws: Path, draft: bool = False, round_id: str | None = None) -> dict:
    """Build the launch files into deliveries/launch/ (approved) or work/<round>/launch/ (draft)."""
    ws = Path(ws)
    if draft:
        draft_round(ws, round_id)  # a bad round id fails before anything else
    else:
        parent, parent_rel = _target(ws, False, round_id)
    brand = load_brand(ws / "brand.json")
    variants = _load_all(ws, brand)
    render.require_rsvg()
    if draft:
        parent, parent_rel = _target(ws, True, round_id)
    parent.mkdir(exist_ok=True)

    def build(stage: Path) -> tuple[list[str], list[str], list[str]]:
        notes = _build(ws, stage, brand, variants)
        problems = _verify(stage)
        files = sorted(f"{parent_rel}/launch/" + p.relative_to(stage).as_posix()
                       for p in stage.rglob("*") if p.is_file())
        return notes, problems, files

    notes, problems, files = swap_folder(parent, "launch", build, f"{parent_rel}/launch")
    if draft:
        notes = ["Draft for the client to look at; nothing is locked and deliveries/ "
                 "is not touched"] + notes
    return {"draft": draft, "files": files, "problems": problems, "notes": notes}

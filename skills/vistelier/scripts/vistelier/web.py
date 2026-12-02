"""Shared page assets for the landing page and the one-page PDF.

Both packages produce a self-contained folder: the page, its stylesheet, the approved logo,
the listed brand fonts and an optional real screenshot. Nothing is loaded from the network.
"""
import json
from pathlib import Path
from urllib.parse import quote

from . import board, launch, qa, sheet
from .cli_util import UserError
from .text import dir_attrs

DEFAULT_FONT = "system-ui, sans-serif"
FONT_FORMATS = {".woff2": "woff2", ".woff": "woff", ".ttf": "truetype", ".otf": "opentype"}
SAFE_URL = ("#", "/", "http://", "https://", "mailto:")


def escape(value) -> str:
    return board.escape("" if value is None else str(value))


def colors(brand: dict) -> dict:
    return {role: launch.role_hex(brand, role, fallback) for role, fallback in (
        ("background", "#FFFFFF"), ("surface", "#FFFFFF"), ("text", "#1D1D1F"),
        ("muted", "#66666B"), ("primary", "#E0245E"), ("accent", "#0B5FFF"),
        ("on-primary", "#FFFFFF"), ("dark-background", "#101116"),
        ("dark-surface", "#1B1D22"), ("dark-text", "#E7EAF9"),
        ("dark-muted", "#A1A4B1"), ("dark-primary", "#2FD8C4"))}


def font_stack(brand: dict) -> str:
    typo = brand.get("typography") if isinstance(brand.get("typography"), dict) else {}
    families = typo.get("families") if isinstance(typo.get("families"), list) else []
    for role in ("text", "display", "mono"):
        for fam in families:
            if isinstance(fam, dict) and fam.get("role") == role:
                family = fam.get("family")
                if isinstance(family, str) and sheet.SAFE_NAME.match(family):
                    return f'"{family}", {DEFAULT_FONT}'
    return DEFAULT_FONT


def _brand_fonts(brand: dict) -> list[tuple[str, str, str]]:
    """(family, workspace path, format) for every font file the brand lists."""
    typo = brand.get("typography") if isinstance(brand.get("typography"), dict) else {}
    families = typo.get("families") if isinstance(typo.get("families"), list) else []
    out = []
    for fam in families:
        if not isinstance(fam, dict):
            continue
        family = fam.get("family")
        files = fam.get("files") if isinstance(fam.get("files"), list) else []
        if not isinstance(family, str) or not sheet.SAFE_NAME.match(family):
            continue
        for value in files:
            if not isinstance(value, str):
                continue
            path = Path(value)
            fmt = FONT_FORMATS.get(path.suffix.lower())
            if fmt is None:
                continue
            out.append((family, value, fmt))
    return out


def logo_path(ws: Path, inverse: bool = False) -> Path | None:
    names = ("lockup-inverse", "mark", "lockup") if inverse else ("lockup", "mark")
    for name in names:
        path = ws / "kit" / "logo" / f"{name}.svg"
        if path.is_file() and not path.is_symlink():
            return path
    return None


def copy_assets(ws: Path, stage: Path, warnings: list[str], inverse: bool = False,
                screenshot: str | None = None) -> dict:
    """Copy the logo, listed fonts and optional screenshot into stage/assets."""
    assets = stage / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    brand = brand_file(ws)
    logo = logo_path(ws, inverse)
    logo_rel = ""
    if logo is None:
        warnings.append("no approved logo file was found; the page uses the brand name only")
    else:
        spec = none_variant(brand, logo)
        variant = launch.load_variant(ws, logo.stem, spec)
        w, h = _viewbox_size(variant.viewbox)
        target = assets / "logo.svg"
        target.write_text(launch.compose(w, h, None, [(variant, (0, 0, w, h))]),
                          encoding="utf-8")
        logo_rel = "assets/logo.svg"
    fonts = []
    fonts_dir = assets / "fonts"
    fonts_dir.mkdir(parents=True, exist_ok=True)
    seen = set()
    for family, rel, fmt in _brand_fonts(brand):
        source = ws / rel
        if source.is_symlink() or not source.is_file():
            warnings.append(f"{rel}: the font file is missing; the page uses the fallback font")
            continue
        name = source.name
        if name in seen:
            continue
        seen.add(name)
        target = fonts_dir / name
        target.write_bytes(qa.read_bytes(source, root=ws))
        fonts.append({"family": family, "file": f"assets/fonts/{quote(name)}", "format": fmt})
    screenshot_rel = ""
    if screenshot:
        source = Path(screenshot)
        if source.is_symlink() or not source.is_file():
            warnings.append(f"{screenshot}: the screenshot is missing; the page uses the brand panel")
        else:
            target = assets / "screenshot.png"
            target.write_bytes(qa.read_bytes(source, root=ws))
            screenshot_rel = "assets/screenshot.png"
    return {"logo": logo_rel, "fonts": fonts, "screenshot": screenshot_rel}


def brand_file(ws: Path) -> dict:
    from .brandfile import load_brand
    return load_brand(ws / "brand.json")


def none_variant(brand: dict, logo: Path) -> dict:
    """The brand.json entry for a logo path, so the launch cleaner can read it."""
    logo_data = brand.get("logo") if isinstance(brand.get("logo"), dict) else {}
    variants = logo_data.get("variants") if isinstance(logo_data.get("variants"), dict) else {}
    spec = variants.get(logo.stem)
    if not isinstance(spec, dict):
        raise UserError(f"{logo.name}: the logo is not registered in brand.json")
    return spec


def _viewbox_size(viewbox: str) -> tuple[float, float]:
    parts = [p for p in viewbox.replace(",", " ").split() if p]
    try:
        values = [float(p) for p in parts]
    except ValueError:
        values = []
    if len(values) != 4 or values[2] <= 0 or values[3] <= 0:
        raise UserError(f"the logo viewBox is not usable ({viewbox!r})")
    return values[2], values[3]


def copy_launch_assets(ws: Path, stage: Path, warnings: list[str]) -> dict:
    """Copy the approved favicon and link preview into a published page."""
    assets = stage / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    source = ws / "deliveries" / "launch"
    out = {}
    for name, key in (("favicon.svg", "favicon_svg"), ("favicon.ico", "favicon_ico"),
                      ("link-preview.png", "link_preview")):
        path = source / name
        if path.is_symlink() or not path.is_file():
            warnings.append(f"{name}: the launch file is missing; the page has no {name}")
            continue
        target = assets / name
        target.write_bytes(qa.read_bytes(path, root=ws))
        out[key] = f"assets/{name}"
    return out


def font_css(fonts: list[dict]) -> str:
    out = []
    for font in fonts:
        family = escape(font["family"])
        out.append(f'@font-face {{ font-family: "{family}"; '
                   f'src: url("{font["file"]}") format("{font["format"]}"); '
                   'font-display: swap; }')
    return "\n".join(out)


def read_copy(ws: Path, round_id: str, data: dict) -> dict:
    rel = data.get("copy") if isinstance(data.get("copy"), str) else ""
    if not rel:
        raise UserError("the package has no copy file; start it again with --copy FILE")
    path = board.round_folder(ws, round_id) / rel
    try:
        raw = qa.read_text(path, root=ws)
    except UserError as e:
        raise UserError(f"{path}: {e}") from None
    try:
        copy = json.loads(raw)
    except ValueError as e:
        raise UserError(f"{path}: not valid JSON ({e})") from None
    if not isinstance(copy, dict):
        raise UserError(f"{path}: the copy must be a JSON object")
    return copy


def copy_value(copy: dict, key: str, default: str = "") -> str:
    value = copy.get(key, default)
    return value.strip() if isinstance(value, str) else ""


def copy_points(copy: dict) -> list[str]:
    points = copy.get("points")
    if not isinstance(points, list):
        return []
    return [p.strip() for p in points if isinstance(p, str) and p.strip()][:3]


def site_url(copy: dict) -> str:
    value = copy_value(copy, "site_url")
    return value.rstrip("/") if value.startswith(("http://", "https://")) else ""


def cta_url(copy: dict) -> tuple[str, str | None]:
    url = copy_value(copy, "cta_url", "#")
    if not url:
        return "#", "the call-to-action has no URL; add cta_url to the copy before publishing"
    if url == "#":
        return "#", ("the call-to-action points to #; set cta_url to a real route or link "
                     "before publishing")
    if not url.startswith(SAFE_URL):
        return "#", f"the call-to-action URL is not a plain link ({url[:60]}); the button points to #"
    return url, None


def printable_url(copy: dict) -> tuple[str, str | None]:
    """The address a printed PDF can show. Anchors and relative paths are not printable."""
    url = copy_value(copy, "cta_url")
    if url.startswith(("http://", "https://")):
        return url, None
    if url.startswith("mailto:"):
        address = url.removeprefix("mailto:").strip()
        if address:
            return address, None
    return "", ("the PDF call to action has no printable address; set cta_url to a full "
                "https:// link or an email")


def text_attrs(text: str) -> str:
    return dir_attrs(text)


def screenshot_from_data(ws: Path, round_id: str, data: dict) -> str | None:
    inputs = data.get("inputs") if isinstance(data.get("inputs"), list) else []
    for entry in inputs:
        if not isinstance(entry, dict) or not isinstance(entry.get("file"), str):
            continue
        path = board.round_folder(ws, round_id) / entry["file"]
        if path.is_file() and not path.is_symlink():
            return str(path)
    return None


def project_name(ws: Path, brand: dict) -> str:
    identity = brand.get("identity") if isinstance(brand.get("identity"), dict) else {}
    name = identity.get("name") if isinstance(identity.get("name"), str) else ""
    return name.strip() or ws.parent.name


def product_noun(ws: Path) -> str:
    return "game" if _type(ws) == "game" else "product" if _type(ws) == "physical" else "project"


def _type(ws: Path) -> str:
    try:
        data = json.loads((ws / "records" / "project.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "unknown"
    value = data.get("type_guess") if isinstance(data, dict) else None
    return value if isinstance(value, str) else "unknown"


def image_word(ws: Path) -> str:
    return "photo" if _type(ws) == "physical" else "screenshot"


def screenshot_alt(ws: Path, name: str = "") -> str:
    subject = name.strip() or f"the {product_noun(ws)}"
    return f"{image_word(ws).capitalize()} of {subject}"

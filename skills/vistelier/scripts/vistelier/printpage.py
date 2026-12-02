"""A one-page A4 PDF built from the approved brand kit and a copy file."""
from pathlib import Path

from . import board, launch, render
from .cli_util import UserError
from .text import dir_attrs
from . import web

A4_MM = (210, 297)
A4_PREVIEW = (794, 1123)  # A4 at about 96 dpi


def _page(brand: dict, copy: dict, assets: dict) -> str:
    c = web.colors(brand)
    name = assets.get("name", "")
    headline = web.copy_value(copy, "headline", name)
    subhead = web.copy_value(copy, "subhead")
    points = web.copy_points(copy)
    features_title = web.copy_value(copy, "features_title", "What you get")
    cta = web.copy_value(copy, "cta")
    url, _ = web.printable_url(copy)
    footer = web.copy_value(copy, "footer", name)
    logo = assets.get("logo", "")
    shot = assets.get("screenshot", "")
    faces = web.font_css(assets.get("fonts", []))
    font = web.font_stack(brand)
    logo_html = (f'<img class="logo" src="{web.escape(logo)}" alt="{web.escape(name)} logo">'
                 if logo else f'<span class="wordmark">{web.escape(name)}</span>')
    eyebrow = web.copy_value(copy, "eyebrow", assets.get("tagline", "")) or assets.get("tagline", "")
    eyebrow_html = f'<p class="eyebrow">{web.escape(eyebrow)}</p>' if eyebrow else ""
    subhead_html = (f'<p class="subhead"{dir_attrs(subhead)}>{web.escape(subhead)}</p>'
                    if subhead else "")
    points_html = "".join(
        f'<article class="point"><span class="num">0{i}</span>'
        f'<p{dir_attrs(point)}>{web.escape(point)}</p></article>'
        for i, point in enumerate(points, 1))
    points_section = (f'<section class="points"><h2{dir_attrs(features_title)}>'
                      f'{web.escape(features_title)}</h2>'
                      f'<div class="point-grid">{points_html}</div></section>'
                      if points_html else "")
    if shot:
        art = (f'<figure class="art"><img src="{web.escape(shot)}" '
               f'alt="{web.escape(web.screenshot_alt(assets["ws"], assets.get("name", "")))}">'
               '</figure>')
    else:
        art = f'<div class="art brand-panel">{logo_html}</div>'
    cta_html = ""
    if cta:
        cta_html = f'<span class="cta"{dir_attrs(cta)}>{web.escape(cta)}</span>'
    url_html = (f'<p class="url">{web.escape(url)}</p>'
                if url and url != "#" else "")
    return f'''<!doctype html>
<html lang="en" dir="auto"><head><meta charset="utf-8">
<title>{web.escape(headline)}</title>
<style>
{faces}
@page {{ size: A4; margin: 0; }}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; width: {A4_MM[0]}mm; height: {A4_MM[1]}mm; }}
body {{ font: 14px/1.4 {font}; color: {c["text"]}; background: {c["background"]}; }}
.page {{ width: {A4_MM[0]}mm; height: {A4_MM[1]}mm; padding: 16mm 16mm 14mm;
         background: {c["background"]}; color: {c["text"]};
         -webkit-print-color-adjust: exact; print-color-adjust: exact; overflow: hidden;
         display: flex; flex-direction: column; }}
header {{ display: flex; align-items: center; justify-content: space-between; gap: 10mm; }}
.logo {{ display: block; max-height: 12mm; max-width: 72mm; }}
.wordmark {{ font-weight: 700; letter-spacing: -.03em; }}
.eyebrow {{ margin: 0; color: {c["primary"]}; font-size: 8pt; font-weight: 700;
            letter-spacing: .12em; text-transform: uppercase; }}
h1 {{ margin: 10mm 0 0; max-width: 155mm; font-size: 31pt; line-height: 1.03;
      letter-spacing: -.045em; }}
.subhead {{ max-width: 146mm; margin: 5mm 0 0; color: {c["muted"]}; font-size: 12pt; line-height: 1.45; }}
.art {{ margin: 9mm 0 0; padding: 5mm; border: .4mm solid {c["primary"]}33; border-radius: 6mm;
        background: {c["surface"]}; }}
.art img {{ display: block; width: 100%; max-height: 78mm; object-fit: contain; margin: 0 auto; }}
.brand-panel {{ display: grid; place-items: center; min-height: 62mm; }}
.brand-panel .logo {{ max-height: 22mm; max-width: 85mm; }}
.points {{ margin-top: 9mm; }}
.points h2 {{ margin: 0 0 4mm; font-size: 15pt; letter-spacing: -.02em; }}
.point-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 4mm; }}
.point {{ padding: 4mm; border: .35mm solid {c["primary"]}33; border-radius: 4mm;
          background: {c["surface"]}; }}
.num {{ display: block; margin-bottom: 2.5mm; color: {c["primary"]}; font-size: 7pt;
        font-weight: 700; letter-spacing: .12em; }}
.point p {{ margin: 0; font-size: 10pt; }}
footer {{ margin-top: auto; padding-top: 9mm; display: flex; align-items: end;
          justify-content: space-between; gap: 8mm; border-top: .3mm solid {c["primary"]}33; }}
.footer-copy {{ color: {c["muted"]}; font-size: 8.5pt; }}
.cta {{ display: inline-block; margin-bottom: 1mm; color: {c["primary"]}; font-size: 10pt;
        font-weight: 700; }}
.url {{ margin: 0; color: {c["muted"]}; font-size: 8pt; overflow-wrap: anywhere; }}
</style></head>
<body><main class="page">
<header>{logo_html}{eyebrow_html}</header>
<h1{dir_attrs(headline)}>{web.escape(headline)}</h1>
{subhead_html}
{art}
{points_section}
<footer><div class="footer-copy">{web.escape(footer)}</div><div>{cta_html}{url_html}</div></footer>
</main></body></html>
'''


def build(ws: Path, round_id: str, package_id: str, first_only: bool = True) -> dict:
    from . import packages
    ws = Path(ws)
    data = packages.package_data(ws, round_id)
    if data.get("id") != package_id:
        raise UserError(f"work/{round_id}/package.json is for {data.get('id')!r}, not {package_id!r}")
    if package_id != "one-page-pdf":
        raise UserError(f"{package_id} is not a one-page PDF")
    brand = web.brand_file(ws)
    copy = web.read_copy(ws, round_id, data)
    preview_dir = board.round_folder(ws, round_id) / "preview"
    preview_dir.mkdir(parents=True, exist_ok=True)
    source_dir = board.round_folder(ws, round_id) / "print"
    source_dir.mkdir(parents=True, exist_ok=True)
    parent = ws / "deliveries"
    parent.mkdir(exist_ok=True)
    warnings: list[str] = []

    def make(stage: Path):
        source = web.screenshot_from_data(ws, round_id, data)
        assets = web.copy_assets(ws, source_dir, warnings, inverse=False, screenshot=source)
        assets["name"] = web.project_name(ws, brand)
        assets["tagline"] = _tagline(brand)
        assets["ws"] = ws
        cta_warning = web.cta_url(copy)[1]
        if cta_warning and cta_warning not in warnings:
            warnings.append(cta_warning)
        print_warning = web.printable_url(copy)[1]
        if print_warning and print_warning not in warnings:
            warnings.append(print_warning)
        if not web.copy_value(copy, "cta"):
            warnings.append("the copy has no call to action; add cta before publishing")
        html = source_dir / "one-page.html"
        html.write_text(_page(brand, copy, assets), encoding="utf-8")
        pdf = stage / "one-page.pdf"
        render.html_to_pdf(html, pdf)
        info = render.pdf_info(pdf)
        pages = info.get("pages")
        if pages != 1:
            raise UserError(f"one-page.pdf has {pages!r} pages, expected 1")
        size = info.get("first_page_pt")
        if not (isinstance(size, list) and len(size) == 2
                and all(isinstance(v, (int, float)) for v in size)
                and abs(size[0] - 595.28) < 2 and abs(size[1] - 841.89) < 2):
            raise UserError(f"one-page.pdf is not A4 ({size!r})")
        (stage / "README.md").write_text(_readme(ws, round_id, copy, warnings), encoding="utf-8")
        preview = preview_dir / "one-page-a4.png"
        render.html_to_png(html, preview, *A4_PREVIEW)
        files = sorted(f"deliveries/print/{p.relative_to(stage).as_posix()}"
                       for p in stage.rglob("*") if p.is_file())
        return files, preview.relative_to(ws).as_posix(), ["one-page-a4"]

    files, preview, sizes = launch.swap_folder(parent, "print", make, "deliveries/print")
    return {"files": files, "previews": [preview], "warnings": warnings, "sizes": sizes,
            "first_piece": "one-page-a4"}


def _tagline(brand: dict) -> str:
    identity = brand.get("identity") if isinstance(brand.get("identity"), dict) else {}
    value = identity.get("tagline") if isinstance(identity.get("tagline"), str) else ""
    return value.strip()


def _readme(ws: Path, round_id: str, copy: dict, warnings: list[str]) -> str:
    lines = [
        "# One-page PDF", "",
        "A single A4 page built from the approved brand kit and the client's copy.",
        "", "Open `one-page.pdf` to review it. It is a one-page office-print PDF, not a",
        "print-shop proof: it has no bleed or CMYK conversion. Ask a print shop for their",
        "current requirements before a commercial print run.",
        "", "## Files", "", "- `one-page.pdf` — the A4 page",
        "- `README.md` — this note",
        "", "## Copy", "",
        f"- Headline: {web.escape(copy.get('headline', ''))}",
        f"- Call to action: {web.escape(copy.get('cta', ''))}",
        "", "## Checks", "",
        "- one page, A4 page size",
        "- local logo and fonts; no remote assets",
        "- body copy fits inside the page",
        "", f"The preview is in `work/{round_id}/preview/one-page-a4.png`.",
        "The PDF is not uploaded anywhere and is not a print-shop proof.",
    ]
    if warnings:
        lines += ["", "## Warnings", ""] + [f"- {w}" for w in warnings]
    return "\n".join(lines) + "\n"

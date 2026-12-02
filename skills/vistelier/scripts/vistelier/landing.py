"""One-page launch site built from the approved brand kit and a copy file."""
from pathlib import Path

from . import board, launch, render
from .cli_util import UserError
from .text import dir_attrs
from . import web

DESKTOP = (1280, 800)
PHONE = (390, 844)


def _page(brand: dict, copy: dict, assets: dict) -> str:
    name = assets.get("name", "")
    headline = web.copy_value(copy, "headline", name)
    subhead = web.copy_value(copy, "subhead")
    points = web.copy_points(copy)
    features_title = web.copy_value(copy, "features_title", "What you get")
    closing_title = web.copy_value(copy, "closing_title", "Ready to take a look?")
    cta = web.copy_value(copy, "cta", "Learn more")
    url, warning = web.cta_url(copy)
    footer = web.copy_value(copy, "footer", name)
    logo = assets.get("logo", "")
    shot = assets.get("screenshot", "")
    font = web.font_stack(brand)
    faces = web.font_css(assets.get("fonts", []))
    logo_html = (f'<img class="logo" src="{web.escape(logo)}" alt="{web.escape(name)} logo">'
                 if logo else f'<span class="wordmark">{web.escape(name)}</span>')
    eyebrow = web.copy_value(copy, "eyebrow", assets.get("tagline", "")) or assets.get("tagline", "")
    eyebrow_html = (f'<p class="eyebrow">{web.escape(eyebrow)}</p>' if eyebrow else "")
    subhead_html = (f'<p class="subhead"{web.text_attrs(subhead)}>{web.escape(subhead)}</p>'
                    if subhead else "")
    points_html = "".join(
        f'<article class="point"><span class="point-number">0{i}</span>'
        f'<p{web.text_attrs(point)}>{web.escape(point)}</p></article>'
        for i, point in enumerate(points, 1))
    features = (f'<section id="features" class="features"><div class="wrap">'
                f'<h2{dir_attrs(features_title)}>{web.escape(features_title)}</h2>'
                f'<div class="point-grid">{points_html}</div></div></section>'
                if points_html else "")
    if shot:
        art = (f'<figure class="art"><img src="{web.escape(shot)}" '
               f'alt="{web.escape(web.screenshot_alt(assets["ws"], assets.get("name", "")))}">'
               '</figure>')
    else:
        art = f'<div class="art brand-panel">{logo_html}</div>'
    cta_html = (f'<a class="cta" href="{web.escape(url)}"{dir_attrs(cta)}>{web.escape(cta)}</a>'
                if cta else "")
    footer_html = web.escape(footer)
    favicon_svg = assets.get("favicon_svg", "")
    favicon_ico = assets.get("favicon_ico", "")
    preview = assets.get("link_preview", "")
    site = web.site_url(copy)
    preview_url = f"{site}/{preview}" if site and preview else preview
    icon_links = ""
    if favicon_svg:
        icon_links += f'<link rel="icon" href="{web.escape(favicon_svg)}" type="image/svg+xml">\n'
    if favicon_ico:
        icon_links += f'<link rel="icon" href="{web.escape(favicon_ico)}" sizes="any">\n'
    social_meta = ""
    if preview:
        social_meta = (f'<meta property="og:image" content="{web.escape(preview_url)}">\n'
                       '<meta property="og:image:width" content="1200">\n'
                       '<meta property="og:image:height" content="630">\n'
                       '<meta name="twitter:card" content="summary_large_image">\n')
        if site:
            social_meta += f'<meta property="og:url" content="{web.escape(site)}">\n'
    return f'''<!doctype html>
<html lang="en" dir="auto"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{web.escape(headline)}</title>
<meta name="description" content="{web.escape(subhead or eyebrow)}">
<meta property="og:title" content="{web.escape(headline)}">
<meta property="og:description" content="{web.escape(subhead or eyebrow)}">
<meta property="og:type" content="website">
{icon_links}{social_meta}<link rel="stylesheet" href="styles.css">
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="site-header">
  <div class="wrap header-inner">{logo_html}{cta_html}</div>
</header>
<main id="main">
  <section class="hero wrap">
    <div class="hero-copy">{eyebrow_html}
      <h1{dir_attrs(headline)}>{web.escape(headline)}</h1>
      {subhead_html}
      {cta_html}
    </div>
    {art}
  </section>
  {features}
  <section class="cta-band"><div class="wrap cta-band-inner">
    <h2{dir_attrs(closing_title)}>{web.escape(closing_title)}</h2>
    {cta_html}
  </div></section>
</main>
<footer class="site-footer"><div class="wrap">{footer_html}</div></footer>
</body></html>
'''


def _styles(brand: dict, assets: dict) -> str:
    c = web.colors(brand)
    font = web.font_stack(brand)
    faces = web.font_css(assets.get("fonts", []))
    return f'''{faces}
:root {{
  --background: {c["background"]};
  --surface: {c["surface"]};
  --text: {c["text"]};
  --muted: {c["muted"]};
  --primary: {c["primary"]};
  --on-primary: {c["on-primary"]};
  --line: {c["primary"]}33;
}}
* {{ box-sizing: border-box; }}
html {{ scroll-behavior: smooth; }}
body {{ margin: 0; background: var(--background); color: var(--text);
        font: 17px/1.55 {font}; }}
img {{ max-width: 100%; }}
a {{ color: inherit; }}
.wrap {{ width: min(1120px, calc(100% - 48px)); margin: 0 auto; }}
.skip {{ position: absolute; left: -999px; top: 8px; background: var(--text);
         color: var(--background); padding: 8px 12px; }}
.skip:focus {{ left: 8px; z-index: 5; }}
.site-header {{ padding: 22px 0; }}
.header-inner {{ display: flex; align-items: center; justify-content: space-between; gap: 24px; }}
.logo {{ display: block; max-height: 40px; max-width: min(220px, 58vw); }}
.wordmark {{ font-weight: 700; letter-spacing: -0.03em; }}
.hero {{ display: grid; grid-template-columns: 1.08fr 0.92fr; gap: 56px;
         align-items: center; padding: 58px 0 78px; }}
.hero-copy {{ max-width: 650px; }}
.eyebrow {{ margin: 0 0 16px; color: var(--primary); font-size: 13px; font-weight: 700;
            letter-spacing: .12em; text-transform: uppercase; }}
h1 {{ margin: 0; max-width: 13ch; font-size: clamp(42px, 6vw, 82px); line-height: 1.02;
      letter-spacing: -.045em; }}
.subhead {{ max-width: 54ch; margin: 24px 0 0; color: var(--muted); font-size: clamp(18px, 2vw, 22px); }}
.cta {{ display: inline-flex; align-items: center; justify-content: center; min-height: 48px;
        margin-top: 30px; padding: 12px 22px; border-radius: 999px; background: var(--primary);
        color: var(--on-primary); font-size: 15px; font-weight: 700; text-decoration: none; }}
.cta:hover {{ filter: brightness(1.08); }}
.art {{ margin: 0; padding: 22px; border: 1px solid var(--line); border-radius: 28px;
        background: var(--surface); overflow: hidden; }}
.art img {{ display: block; width: 100%; height: auto; border-radius: 16px; }}
.brand-panel {{ display: grid; place-items: center; min-height: 340px; }}
.brand-panel .logo {{ max-height: 76px; max-width: 72%; }}
.features {{ padding: 58px 0 44px; border-top: 1px solid var(--line); }}
.features h2, .cta-band h2 {{ margin: 0 0 26px; font-size: clamp(28px, 3.4vw, 42px);
                              line-height: 1.08; letter-spacing: -.035em; }}
.point-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; }}
.point {{ padding: 22px; border: 1px solid var(--line); border-radius: 20px; background: var(--surface); }}
.point-number {{ display: block; margin-bottom: 18px; color: var(--primary);
                 font-size: 12px; font-weight: 700; letter-spacing: .12em; }}
.point p {{ margin: 0; }}
.cta-band {{ margin: 30px 0 0; padding: 44px 0; background: var(--surface);
             border-top: 1px solid var(--line); border-bottom: 1px solid var(--line); }}
.cta-band-inner {{ display: flex; align-items: center; justify-content: space-between; gap: 28px; }}
.cta-band h2 {{ margin: 0; }}
.site-footer {{ padding: 28px 0 40px; color: var(--muted); font-size: 14px; }}
:focus-visible {{ outline: 3px solid var(--primary); outline-offset: 4px; }}
@media (max-width: 760px) {{
  .wrap {{ width: min(100% - 32px, 640px); }}
  .hero {{ grid-template-columns: 1fr; gap: 30px; padding: 32px 0 46px; }}
  h1 {{ font-size: clamp(38px, 12vw, 58px); }}
  .point-grid {{ grid-template-columns: 1fr; }}
  .cta-band-inner {{ align-items: flex-start; flex-direction: column; }}
  .header-inner .cta {{ display: none; }}
}}
@media (prefers-reduced-motion: reduce) {{
  html {{ scroll-behavior: auto; }}
}}
'''


def build(ws: Path, round_id: str, package_id: str, first_only: bool = True) -> dict:
    from . import packages
    ws = Path(ws)
    data = packages.package_data(ws, round_id)
    if data.get("id") != package_id:
        raise UserError(f"work/{round_id}/package.json is for {data.get('id')!r}, not {package_id!r}")
    if package_id != "landing-page":
        raise UserError(f"{package_id} is not a landing page")
    brand = web.brand_file(ws)
    copy = web.read_copy(ws, round_id, data)
    preview_dir = board.round_folder(ws, round_id) / "preview"
    preview_dir.mkdir(parents=True, exist_ok=True)
    parent = ws / "deliveries"
    parent.mkdir(exist_ok=True)
    warnings: list[str] = []

    def make(stage: Path):
        source = web.screenshot_from_data(ws, round_id, data)
        assets = web.copy_assets(ws, stage, warnings, inverse=False, screenshot=source)
        assets.update(web.copy_launch_assets(ws, stage, warnings))
        assets["name"] = web.project_name(ws, brand)
        assets["tagline"] = _tagline(brand)
        assets["ws"] = ws
        cta_warning = web.cta_url(copy)[1]
        if cta_warning and cta_warning not in warnings:
            warnings.append(cta_warning)
        if not web.copy_value(copy, "cta"):
            warnings.append("the copy has no call to action; add cta before publishing")
        if assets.get("link_preview") and not web.site_url(copy):
            warnings.append("the link preview is relative; set site_url to the public site "
                            "after hosting")
        (stage / "index.html").write_text(_page(brand, copy, assets), encoding="utf-8")
        (stage / "styles.css").write_text(_styles(brand, assets), encoding="utf-8")
        (stage / "README.md").write_text(_readme(ws, round_id, data, copy, first_only, warnings),
                                         encoding="utf-8")
        files = sorted(f"deliveries/landing/{p.relative_to(stage).as_posix()}"
                       for p in stage.rglob("*") if p.is_file())
        previews = []
        desktop = preview_dir / "landing-desktop.png"
        render.html_to_png(stage / "index.html", desktop, *DESKTOP)
        previews.append(desktop.relative_to(ws).as_posix())
        if not first_only:
            phone = preview_dir / "landing-phone.png"
            render.html_to_png(stage / "index.html", phone, *PHONE)
            previews.append(phone.relative_to(ws).as_posix())
        sizes = ["landing-desktop"] if first_only else ["landing-desktop", "landing-phone"]
        return files, previews, sizes

    files, previews, sizes = launch.swap_folder(parent, "landing", make, "deliveries/landing")
    return {"files": files, "previews": previews, "warnings": warnings, "sizes": sizes,
            "first_piece": "landing-desktop"}


def _tagline(brand: dict) -> str:
    identity = brand.get("identity") if isinstance(brand.get("identity"), dict) else {}
    value = identity.get("tagline") if isinstance(identity.get("tagline"), str) else ""
    return value.strip()


def _readme(ws: Path, round_id: str, data: dict, copy: dict, first_only: bool,
            warnings: list[str]) -> str:
    lines = [
        "# Landing page", "",
        "A single responsive page built from the approved brand kit and the client's copy.",
        "", "Open `index.html` in a browser. No build step and no server are needed.",
        "", "To publish, upload this folder to any static host. The previews are in",
        f"`work/{round_id}/preview/` and are not needed on the server.",
        "", "## Files", "", "- `index.html` — the page",
        "- `styles.css` — the styles and local font faces",
        "- `assets/` — the cleaned approved logo, listed brand fonts, favicon, link preview",
        "  and the optional screenshot",
        "", "## Copy", "",
        f"- Headline: {web.escape(copy.get('headline', ''))}",
        f"- Call to action: {web.escape(copy.get('cta', ''))}",
        "", "## Checks", "",
        "- " + ("desktop preview rendered in the browser" if first_only
                else "desktop and phone previews rendered in the browser"),
        "- local assets only; no remote fonts, images or scripts",
        "- copy from the client brief; no invented claims",
        "- `og:image` uses `site_url` when you set it; otherwise it is relative",
        "", "The page is not a deployed site. Hosting and a domain are the client's choice.",
    ]
    if first_only:
        lines += ["", "The phone preview is built after the first piece is approved."]
    if warnings:
        lines += ["", "## Warnings", ""] + [f"- {w}" for w in warnings]
    return "\n".join(lines) + "\n"

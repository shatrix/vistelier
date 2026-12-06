"""A short silent logo-loop video built from the approved brand kit."""
import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

from . import board, launch, render
from .cli_util import UserError
from . import web

FPS = 24
SECONDS = 4
FRAMES = FPS * SECONDS
POSTER_FRAME = FRAMES // 2
KEY_FRAMES = (1, POSTER_FRAME + 1, FRAMES)  # kept as SVG after encoding
FRAME_NAME = re.compile(r"frame-\d{4}\.(svg|png)")
SQUARE = ("motion-square", 1080, 1080)
WIDE = ("motion-wide", 1920, 1080)


def _logo(ws: Path, brand: dict, inverse: bool) -> tuple[launch.Variant, bool] | None:
    path = web.logo_path(ws, inverse=inverse)
    if path is None:
        return None
    spec = web.none_variant(brand, path)
    variant = launch.load_variant(ws, path.stem, spec)
    return variant, path.stem == "lockup-inverse"


def _aspect(viewbox: str) -> float:
    try:
        values = [float(p) for p in viewbox.replace(",", " ").split()]
    except ValueError:
        return 1.0
    if len(values) != 4 or values[2] <= 0 or values[3] <= 0:
        return 1.0
    return values[2] / values[3]


def _frame_svg(width: int, height: int, brand: dict,
               logo: tuple[launch.Variant, bool], index: int) -> str:
    c = web.colors(brand)
    variant, dark = logo
    background = c["dark-background"] if dark else c["background"]
    surface = c["dark-surface"] if dark else c["surface"]
    accent = c["dark-primary"] if dark else c["primary"]
    viewbox = variant.viewbox
    aspect = _aspect(viewbox)
    progress = index / (FRAMES - 1)
    # A quiet four-second loop: fade in, hold, fade out. The first and last frames are blank
    # enough to loop cleanly.
    if progress < 0.16:
        opacity = progress / 0.16
        scale = 0.965 + 0.035 * opacity
    elif progress > 0.84:
        opacity = (1 - progress) / 0.16
        scale = 1.0 + 0.035 * (1 - opacity)
    else:
        opacity = 1.0
        scale = 1.0
    opacity = max(0.0, min(1.0, opacity))
    line_grow = max(0.0, min(1.0, (progress - 0.12) / 0.30))
    if progress > 0.78:
        line_grow *= max(0.0, (1 - progress) / 0.22)
    logo_w = min(width * 0.64, height * 0.76)
    logo_h = logo_w / max(0.1, aspect)
    x = (width - logo_w) / 2
    y = (height - logo_h) / 2 - 18
    cx, cy = width / 2, height / 2
    line_max = min(logo_w * 0.42, 250)
    line_w = line_max * line_grow
    line_x = (width - line_w) / 2
    line_y = y + logo_h + max(24, height * 0.045)
    logo_el = launch.nested(variant, 1, (x, y, logo_w, logo_h))
    logo_svg = ET.tostring(logo_el, encoding="unicode")
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
<defs>
  <linearGradient id="bg" x1="0" y1="0" x2="0.6" y2="1">
    <stop offset="0" stop-color="{surface}"/>
    <stop offset="1" stop-color="{background}"/>
  </linearGradient>
  <radialGradient id="glow" cx="50%" cy="45%" r="52%">
    <stop offset="0" stop-color="{accent}" stop-opacity="0.13"/>
    <stop offset="1" stop-color="{accent}" stop-opacity="0"/>
  </radialGradient>
</defs>
<rect width="{width}" height="{height}" fill="url(#bg)"/>
<rect width="{width}" height="{height}" fill="url(#glow)"/>
<g opacity="{opacity:.3f}" transform="translate({cx:.2f} {cy:.2f}) scale({scale:.4f}) translate({-cx:.2f} {-cy:.2f})">
  {logo_svg}
  <rect x="{line_x:.2f}" y="{line_y:.2f}" width="{line_w:.2f}" height="{max(4, height // 180)}" rx="{max(2, height // 360)}" fill="{accent}" opacity="{line_grow:.3f}"/>
</g>
</svg>
'''


def build(ws: Path, round_id: str, package_id: str, first_only: bool = True) -> dict:
    from . import packages
    ws = Path(ws)
    data = packages.package_data(ws, round_id)
    if data.get("id") != package_id:
        raise UserError(f"work/{round_id}/package.json is for {data.get('id')!r}, not {package_id!r}")
    if package_id != "motion-video":
        raise UserError(f"{package_id} is not a motion video")
    brand = web.brand_file(ws)
    logo = _logo(ws, brand, inverse=True) or _logo(ws, brand, inverse=False)
    if logo is None:
        raise UserError("the approved kit has no logo file for the motion video")
    sizes = [SQUARE] if first_only else [SQUARE, WIDE]
    frames_root = board.round_folder(ws, round_id) / "motion" / "frames"
    _check_no_links(ws, round_id, frames_root)
    frames_root.mkdir(parents=True, exist_ok=True)
    parent = ws / "deliveries"
    parent.mkdir(exist_ok=True)
    warnings: list[str] = []
    if not logo[1]:
        warnings.append("the inverse logo is missing; the video uses the standard lockup on a light background")

    def make(stage: Path):
        files = []
        for name, width, height in sizes:
            frame_dir = frames_root / name
            _check_no_links(ws, round_id, frame_dir)
            if frame_dir.is_dir():
                # an earlier build's frames: the folder is ours and not a link, so clear it
                # whole; rmtree removes a link inside it without following it
                shutil.rmtree(frame_dir)
            frame_dir.mkdir(parents=True)
            for index in range(FRAMES):
                svg = frame_dir / f"frame-{index + 1:04d}.svg"
                png = frame_dir / f"frame-{index + 1:04d}.png"
                svg.write_text(_frame_svg(width, height, brand, logo, index), encoding="utf-8")
                render.svg_to_png(svg, png, width, height)
            video = stage / f"logo-loop-{'square' if name == 'motion-square' else 'wide'}.mp4"
            render.frames_to_video(frame_dir, FPS, video)
            info = render.video_info(video)
            stream = (info.get("streams") or [{}])[0]
            if (stream.get("width"), stream.get("height")) != (width, height):
                raise UserError(f"{video.name}: video size is not {width}x{height}")
            if stream.get("codec_name") != "h264":
                raise UserError(f"{video.name}: video codec is not H.264")
            duration = info.get("format", {}).get("duration") if isinstance(info.get("format"), dict) else None
            try:
                duration_ok = abs(float(duration) - SECONDS) <= 0.25
            except (TypeError, ValueError):
                duration_ok = False
            if not duration_ok:
                raise UserError(f"{video.name}: duration is {duration!r}, expected {SECONDS}s")
            poster = stage / f"poster-{'square' if name == 'motion-square' else 'wide'}.png"
            shutil.copy2(frame_dir / f"frame-{POSTER_FRAME + 1:04d}.png", poster)
            _prune_frames(frame_dir)
            files += [f"deliveries/motion/{video.name}", f"deliveries/motion/{poster.name}"]
        (stage / "README.md").write_text(_readme(ws, round_id, sizes, warnings),
                                         encoding="utf-8")
        files.append("deliveries/motion/README.md")
        return sorted(files), [s[0] for s in sizes]

    files, sizes_done = launch.swap_folder(parent, "motion", make, "deliveries/motion")
    return {"files": files, "warnings": warnings, "sizes": sizes_done,
            "first_piece": "motion-square"}


def _check_no_links(ws: Path, round_id: str, folder: Path) -> None:
    """Refuse a frames folder reached through a link: frames are written and deleted there."""
    round_dir = board.round_folder(ws, round_id)
    path = round_dir
    for part in folder.relative_to(round_dir).parts:
        path = path / part
        if path.is_symlink() or (path.exists() and not path.is_dir()):
            raise UserError(f"{path.relative_to(ws).as_posix()} is a link or a file, not written")
    if not folder.resolve().is_relative_to(Path(ws).resolve()):
        raise UserError(f"work/{round_id}/motion is outside the workspace, not written")


def _prune_frames(frame_dir: Path) -> None:
    """Keep the first, middle and last frame as SVG; the rest (about 25 MB for both sizes)
    are rebuilt exactly from the approved logo whenever the loop is made again. Only the
    loop's own frame files are deleted, never a link or anything else in the folder."""
    names = {f"frame-{n:04d}.svg" for n in KEY_FRAMES}
    for path in frame_dir.iterdir():
        if (path.name not in names and FRAME_NAME.fullmatch(path.name)
                and path.is_file() and not path.is_symlink()):
            path.unlink()


def _readme(ws: Path, round_id: str, sizes: list[tuple[str, int, int]], warnings: list[str]) -> str:
    lines = [
        "# Motion video", "",
        "A short, silent logo loop made from the approved logo, colours and type. It is",
        "rendered from code and SVG frames; no generative video was used.",
        "", "## Files", "",
    ]
    for name, width, height in sizes:
        label = "square" if name == "motion-square" else "wide"
        lines += [f"- `logo-loop-{label}.mp4` — {width}×{height}, {SECONDS} seconds, H.264",
                  f"- `poster-{label}.png` — a still from the loop"]
    lines += [
        "- `README.md` — this note",
        "", "The MP4 has no audio. Sound is not part of this package.",
        "", "## Use", "",
        "Use the square loop on social posts and the wide loop on a site or a larger screen.",
        "The poster is for places that need a still image before the video plays.",
        "", "## Checks", "",
        "- exact video size",
        "- H.264, silent, one short loop",
        "- no remote assets; the logo is the approved file",
        "", f"Key frames (first, middle, last) are kept as SVG in `work/{round_id}/motion/frames/`;",
        "the other frames are rebuilt from the approved logo each time the loop is made.",
    ]
    if warnings:
        lines += ["", "## Warnings", ""] + [f"- {w}" for w in warnings]
    return "\n".join(lines) + "\n"

"""Capture a local page or URL with the browser capability."""
from pathlib import Path

from . import render
from .cli_util import UserError


def capture(source: str, out: Path, width: int, height: int, wait_ms: int = 500,
            wait_selector: str | None = None) -> dict:
    """Render a local page or loopback URL at an exact size."""
    if width <= 0 or height <= 0 or width > 4096 or height > 4096:
        raise UserError("width and height must be between 1 and 4096")
    if not (source.startswith(("http://", "https://")) or Path(source).is_file()):
        raise UserError(f"{source}: file not found")
    out = Path(out)
    if out.suffix.lower() != ".png":
        raise UserError("--out must be a .png file")
    render.page_to_png(source, out, width, height, wait_ms)
    return {"source": source, "out": str(out), "width": width, "height": height}

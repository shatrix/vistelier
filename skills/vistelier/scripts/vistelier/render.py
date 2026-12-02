"""Raster output: SVG to PNG through rsvg-convert, and a favicon ICO writer. Outlined SVG only."""
import json
import os
import shutil
import socket
import struct
import tempfile
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

from . import env, qa
from .cli_util import UserError

TIMEOUT = 60


def _temp_for(dest: Path, suffix: str = ".part") -> Path:
    """Refuse a symlink destination; make an exclusive temp file beside it."""
    if dest.is_symlink():
        raise UserError(f"{dest.name}: is a symlink, not written")
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=dest.parent, prefix=".vst-", suffix=suffix)
    os.close(fd)
    return Path(name)


def rsvg_path() -> str | None:
    return shutil.which("rsvg-convert")


def require_rsvg() -> str:
    found = rsvg_path()
    if found:
        return found
    install = " && ".join(env.load_routing()["tools"]["rsvg"]["install"])
    raise UserError(f"rsvg-convert is not installed. Ask the client to run in their own terminal: {install}")


def svg_to_png(svg: Path, png: Path, width: int, height: int) -> None:
    tool = require_rsvg()
    svg, png = Path(svg).resolve(), Path(png)
    png = png.parent.resolve() / png.name
    tmp = _temp_for(png)
    cmd = [tool, "-w", str(width), "-h", str(height), "-o", str(tmp), str(svg)]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        tmp.unlink(missing_ok=True)
        raise UserError(f"{svg.name}: rendering took longer than {TIMEOUT} seconds") from None
    except OSError as e:
        raise UserError(f"{svg.name}: rsvg-convert could not run ({e.strerror or e})") from None
    try:
        if proc.returncode != 0:
            reason = (proc.stderr or "").strip().splitlines()
            raise UserError(f"{svg.name}: rsvg-convert failed" + (f" ({reason[-1]})" if reason else ""))
        if qa.png_size(tmp) != (width, height):
            raise UserError(f"{svg.name}: rendered size is not {width}x{height}")
        os.chmod(tmp, 0o644)  # mkstemp makes 0600
        os.replace(tmp, png)
    finally:
        tmp.unlink(missing_ok=True)


def _page_url(source) -> str:
    """A local file URI or a loopback URL; never a remote page."""
    if isinstance(source, str) and source.startswith(("http://", "https://")):
        parts = urlsplit(source)
        if parts.hostname not in ("localhost", "127.0.0.1", "::1"):
            raise UserError("capture is limited to a local file or a loopback URL")
        return source
    path = Path(source).resolve()
    if not path.is_file():
        raise UserError(f"{source}: file not found")
    return path.as_uri()


LOOPBACK = "localhost,127.0.0.1,[::1]"


def _dead_port() -> socket.socket:
    """A loopback port that refuses every connection: bound, never listening. Used as the
    browser's proxy so any request to another host fails and nothing leaves the computer."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    return sock


def page_to_png(source, png: Path, width: int, height: int, wait_ms: int = 300) -> None:
    """Render a local page or loopback URL with Playwright at an exact viewport size.

    Only local files and loopback addresses load. Every other request (a remote font, image,
    script or a redirect) goes to a dead local proxy and fails."""
    tool = shutil.which("playwright")
    if not tool:
        install = " && ".join(env.load_routing()["tools"]["browser"]["install"])
        raise UserError("playwright is not installed. Ask the client to run in their own "
                        f"terminal: {install}")
    url = _page_url(source)
    png = Path(png)
    png = png.parent.resolve() / png.name
    tmp = _temp_for(png, ".png")  # Playwright infers the format from the extension
    dead = _dead_port()
    cmd = [tool, "screenshot", f"--viewport-size={width},{height}",
           "--wait-for-timeout", str(max(0, wait_ms)),
           "--proxy-server", f"http://127.0.0.1:{dead.getsockname()[1]}",
           "--proxy-bypass", LOOPBACK, url, str(tmp)]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        tmp.unlink(missing_ok=True)
        raise UserError(f"{url}: browser render took longer than {TIMEOUT} seconds") from None
    except OSError as e:
        tmp.unlink(missing_ok=True)
        raise UserError(f"{url}: playwright could not run ({e.strerror or e})") from None
    finally:
        dead.close()
    try:
        if proc.returncode != 0:
            reason = (proc.stderr or proc.stdout or "").strip().splitlines()
            raise UserError(f"{url}: playwright failed"
                            + (f" ({reason[-1]})" if reason else ""))
        if qa.png_size(tmp) != (width, height):
            raise UserError(f"{url}: rendered size is not {width}x{height}")
        os.chmod(tmp, 0o644)
        os.replace(tmp, png)
    finally:
        tmp.unlink(missing_ok=True)


def html_to_png(html: Path, png: Path, width: int, height: int, wait_ms: int = 300) -> None:
    """Render a local HTML file with Playwright at an exact viewport size."""
    page_to_png(html, png, width, height, wait_ms)


def page_to_pdf(source, pdf: Path, wait_ms: int = 300) -> None:
    """Print a local page or loopback URL to an A4 PDF with Playwright."""
    tool = shutil.which("playwright")
    if not tool:
        install = " && ".join(env.load_routing()["tools"]["browser"]["install"])
        raise UserError("playwright is not installed. Ask the client to run in their own "
                        f"terminal: {install}")
    url = _page_url(source)
    pdf = Path(pdf)
    pdf = pdf.parent.resolve() / pdf.name
    tmp = _temp_for(pdf, ".pdf")
    dead = _dead_port()
    cmd = [tool, "pdf", "--paper-format", "A4", "--wait-for-timeout",
           str(max(0, wait_ms)), "--proxy-server",
           f"http://127.0.0.1:{dead.getsockname()[1]}", "--proxy-bypass", LOOPBACK, url,
           str(tmp)]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        tmp.unlink(missing_ok=True)
        raise UserError(f"{url}: browser print took longer than {TIMEOUT} seconds") from None
    except OSError as e:
        tmp.unlink(missing_ok=True)
        raise UserError(f"{url}: playwright could not run ({e.strerror or e})") from None
    finally:
        dead.close()
    try:
        if proc.returncode != 0:
            reason = (proc.stderr or proc.stdout or "").strip().splitlines()
            raise UserError(f"{url}: playwright failed"
                            + (f" ({reason[-1]})" if reason else ""))
        if tmp.stat().st_size < 64:
            raise UserError(f"{url}: the PDF is empty")
        os.chmod(tmp, 0o644)
        os.replace(tmp, pdf)
    finally:
        tmp.unlink(missing_ok=True)


def html_to_pdf(html: Path, pdf: Path, wait_ms: int = 300) -> None:
    """Print a local HTML file to an A4 PDF."""
    page_to_pdf(html, pdf, wait_ms)


def require_pdfcraft() -> str:
    found = shutil.which("pdfcraft-cli")
    if found:
        return found
    install = " && ".join(env.load_routing()["tools"]["pdfcraft"]["install"])
    raise UserError("pdfcraft-cli is not installed. Ask the client to run in their own "
                    f"terminal: {install}")


def pdf_info(path: Path) -> dict:
    """Summary of a PDF from pdfcraft-cli, with a plain error when it cannot be read."""
    tool = require_pdfcraft()
    try:
        proc = subprocess.run([tool, "info", str(path)], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        raise UserError(f"{path}: pdfcraft took longer than {TIMEOUT} seconds") from None
    except OSError as e:
        raise UserError(f"{path}: pdfcraft could not run ({e.strerror or e})") from None
    if proc.returncode != 0:
        reason = (proc.stderr or proc.stdout or "").strip().splitlines()
        raise UserError(f"{path}: pdfcraft failed" + (f" ({reason[-1]})" if reason else ""))
    try:
        data = json.loads(proc.stdout)
    except ValueError:
        raise UserError(f"{path}: pdfcraft returned unreadable information") from None
    if not isinstance(data, dict):
        raise UserError(f"{path}: pdfcraft returned unreadable information")
    return data


def require_ffmpeg() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    install = " && ".join(env.load_routing()["tools"]["ffmpeg"]["install"])
    raise UserError("ffmpeg is not installed. Ask the client to run in their own terminal: "
                    f"{install}")


def require_ffprobe() -> str:
    found = shutil.which("ffprobe")
    if found:
        return found
    install = " && ".join(env.load_routing()["tools"]["ffmpeg"]["install"])
    raise UserError("ffprobe is not installed. Ask the client to run in their own terminal: "
                    f"{install}")


def frames_to_video(frames: Path, fps: int, video: Path) -> None:
    """Encode frame-0001.png ... as a silent H.264 MP4."""
    tool = require_ffmpeg()
    frames = Path(frames)
    video = Path(video)
    video = video.parent.resolve() / video.name
    tmp = _temp_for(video, ".mp4")
    cmd = [tool, "-y", "-loglevel", "error", "-framerate", str(fps),
           "-i", str(frames / "frame-%04d.png"), "-c:v", "libx264",
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", str(tmp)]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        tmp.unlink(missing_ok=True)
        raise UserError(f"{video.name}: encoding took longer than {TIMEOUT} seconds") from None
    except OSError as e:
        tmp.unlink(missing_ok=True)
        raise UserError(f"{video.name}: ffmpeg could not run ({e.strerror or e})") from None
    try:
        if proc.returncode != 0:
            reason = (proc.stderr or proc.stdout or "").strip().splitlines()
            raise UserError(f"{video.name}: ffmpeg failed"
                            + (f" ({reason[-1]})" if reason else ""))
        if tmp.stat().st_size < 64:
            raise UserError(f"{video.name}: the video is empty")
        os.chmod(tmp, 0o644)
        os.replace(tmp, video)
    finally:
        tmp.unlink(missing_ok=True)


def video_info(path: Path) -> dict:
    """Video stream and duration summary from ffprobe."""
    tool = require_ffprobe()
    try:
        proc = subprocess.run([tool, "-v", "error", "-select_streams", "v:0", "-show_entries",
                               "stream=width,height,codec_name:format=duration", "-of", "json",
                               str(path)], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        raise UserError(f"{path}: ffprobe took longer than {TIMEOUT} seconds") from None
    except OSError as e:
        raise UserError(f"{path}: ffprobe could not run ({e.strerror or e})") from None
    if proc.returncode != 0:
        reason = (proc.stderr or proc.stdout or "").strip().splitlines()
        raise UserError(f"{path}: ffprobe failed" + (f" ({reason[-1]})" if reason else ""))
    try:
        data = json.loads(proc.stdout)
    except ValueError:
        raise UserError(f"{path}: ffprobe returned unreadable information") from None
    if not isinstance(data, dict):
        raise UserError(f"{path}: ffprobe returned unreadable information")
    return data


def write_ico(pngs: list[Path], ico: Path) -> None:
    """ICONDIR plus one 16-byte entry per PNG (embedded as PNG data), sizes ascending."""
    items = []
    for p in pngs:
        w, h = qa.png_size(p)
        if w > 256 or h > 256:
            raise UserError(f"{Path(p).name}: larger than 256 pixels, not allowed in an ICO")
        items.append((w, h, qa.read_bytes(p)))
    if not items:
        raise UserError("no PNG files given for the ICO")
    items.sort(key=lambda i: (i[0], i[1]))
    out = bytearray(struct.pack("<HHH", 0, 1, len(items)))
    offset = 6 + 16 * len(items)
    for w, h, data in items:
        out += struct.pack("<BBBBHHII", w % 256, h % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    for _, _, data in items:
        out += data
    ico = Path(ico)
    ico = ico.parent.resolve() / ico.name
    tmp = _temp_for(ico)
    try:
        tmp.write_bytes(bytes(out))
        os.chmod(tmp, 0o644)  # mkstemp makes 0600
        os.replace(tmp, ico)
    finally:
        tmp.unlink(missing_ok=True)

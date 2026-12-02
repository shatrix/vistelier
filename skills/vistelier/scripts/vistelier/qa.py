"""File, PNG and SVG checks. Reads only regular, non-symlink files and never more than 20 MB."""
import errno
import os
import re
import stat
import struct
from pathlib import Path

from .cli_util import UserError
from .color import normalize_hex

MAX_BYTES = 20 * 1024 * 1024
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
SYMLINK = "symlink, not read"
TOO_BIG = "skipped, larger than 20 MB"


class Unreadable(UserError):
    """A file Vistelier refuses to read; the message is the reason."""


def _inside(real: str, root: Path) -> bool:
    top = os.path.realpath(root)
    return real == top or real.startswith(top.rstrip(os.sep) + os.sep)


def _open_safe(path, root=None) -> tuple[int, int]:
    """Open a regular file for reading; return (fd, size). Raise Unreadable with the reason."""
    path = Path(path)
    if path.is_symlink():
        raise Unreadable(SYMLINK)
    try:
        if root is not None and not _inside(os.path.realpath(path), Path(root)):
            raise Unreadable("outside the project, not read")
        # O_NOFOLLOW closes the gap between the check above and the open; O_NONBLOCK keeps a
        # named pipe from hanging us.
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        raise Unreadable("file not found") from None
    except OSError as e:
        raise Unreadable(SYMLINK if e.errno == errno.ELOOP else f"cannot be read ({e.strerror})") from None
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise Unreadable("not a regular file")
        if info.st_size > MAX_BYTES:
            raise Unreadable(TOO_BIG)
        return fd, info.st_size
    except BaseException:
        os.close(fd)
        raise


def locate(project: Path, name: str, cwd: Path | None = None) -> Path:
    """The file a command-line name means: under --project first, else under the current folder.

    A name that exists in neither place is taken from --project, so the report says not found.
    Confinement to the project is still checked when the file is opened.
    """
    first = Path(project) / name
    if os.path.lexists(first):
        return first
    second = Path(cwd if cwd is not None else os.getcwd()) / name
    return second if os.path.lexists(second) else first


def read_bytes(path, root=None, limit: int | None = None) -> bytes:
    fd, _ = _open_safe(path, root)
    with os.fdopen(fd, "rb") as f:
        return f.read(MAX_BYTES if limit is None else limit)


def read_text(path, root=None) -> str:
    return read_bytes(path, root).decode("utf-8", errors="replace")


def png_size(path, root=None) -> tuple[int, int]:
    head = read_bytes(path, root, 24)
    if len(head) < 24 or head[:8] != PNG_SIGNATURE or head[12:16] != b"IHDR":
        raise UserError(f"{path}: not a PNG file")
    return struct.unpack(">II", head[16:24])


def check_file(path, min_bytes: int = 64, root=None) -> list[str]:
    try:
        fd, size = _open_safe(path, root)
    except Unreadable as e:
        return [str(e)]
    os.close(fd)
    if size < min_bytes:
        return [f"only {size} bytes, expected at least {min_bytes}"]
    return []


def check_png(path, width: int | None, height: int | None, root=None) -> list[str]:
    problems = check_file(path, root=root)
    if problems:
        return problems
    try:
        w, h = png_size(path, root)
    except UserError:
        return ["not a PNG file"]
    if width is not None and w != width:
        problems.append(f"width is {w}, expected {width}")
    if height is not None and h != height:
        problems.append(f"height is {h}, expected {height}")
    return problems


_TEXT_TAG = re.compile(r"<text[\s>/]", re.I)
_URL = re.compile(r"url\([^)\n]{0,300}\)", re.I)
_COLOUR_ATTR = re.compile(
    r"(?<![\w:-])(?:fill|stroke|stop-color|flood-color|lighting-color|color|bgcolor)"
    r"\s{0,20}=\s{0,20}(?:\"([^\"]{0,300})\"|'([^']{0,300})')", re.I)
_STYLE_ATTR = re.compile(
    r"(?<![\w:-])style\s{0,20}=\s{0,20}(?:\"([^\"]{0,5000})\"|'([^']{0,5000})')", re.I)
_BLOCK = re.compile(r"\{([^{}]*)\}")
_DECL = re.compile(r"(?<![\w-])[\w-]{1,60}\s{0,5}:\s{0,5}([^;{}]{1,300})")
_HEX = re.compile(r"#([0-9a-fA-F]{3,8})(?![\w-])")
_RGB = re.compile(r"rgba?\(\s{0,5}(\d{1,3})\s{0,5},\s{0,5}(\d{1,3})\s{0,5},\s{0,5}(\d{1,3})\s{0,5}[,)]",
                  re.I)


def _remove(text: str, start: str, end: str) -> str:
    """Drop every start...end span (an unclosed one runs to the end); one pass, linear."""
    if start not in text:
        return text
    out, pos = [], 0
    while (i := text.find(start, pos)) != -1:
        out.append(text[pos:i])
        j = text.find(end, i + len(start))
        if j == -1:
            return "".join(out)
        pos = j + len(end)
    out.append(text[pos:])
    return "".join(out)


def _style_bodies(text: str) -> list[str]:
    low, bodies, pos = text.lower(), [], 0
    while (i := low.find("<style", pos)) != -1:
        gt = low.find(">", i)
        if gt == -1:
            break
        end = low.find("</style", gt)
        end = len(text) if end == -1 else end
        bodies.append(text[gt + 1:end])
        pos = end + 1
    return bodies


def svg_has_text(path, root=None) -> bool:
    return bool(_TEXT_TAG.search(_remove(read_text(path, root), "<!--", "-->")))


def _in_value(value: str, found: set[str]) -> None:
    value = _URL.sub("", value)
    for m in _HEX.finditer(value):
        digits = m.group(1)
        if len(digits) in (4, 8):  # drop the alpha digit(s)
            digits = digits[:len(digits) // 4 * 3] if len(digits) == 4 else digits[:6]
        if len(digits) in (3, 6):
            found.add(normalize_hex("#" + digits))
    for m in _RGB.finditer(value):
        r, g, b = (int(x) for x in m.groups())
        if max(r, g, b) <= 255:
            found.add(normalize_hex(f"#{r:02X}{g:02X}{b:02X}"))


def _in_declarations(css: str, found: set[str]) -> None:
    for m in _DECL.finditer(css):
        _in_value(m.group(1), found)


def colours_in(text: str, css: bool = False) -> set[str]:
    """Normalised colours from CSS contexts only; never from plain text, ids or links.

    css=True: the text is a stylesheet, so only declarations inside {...} count.
    css=False (SVG, HTML): colour attributes, style="..." values and <style> bodies.
    """
    found: set[str] = set()
    text = _remove(text, "/*", "*/") if css else _remove(text, "<!--", "-->")
    if css:
        for m in _BLOCK.finditer(text):
            _in_declarations(m.group(1), found)
        return found
    for m in _COLOUR_ATTR.finditer(text):
        _in_value(m.group(1) or m.group(2) or "", found)
    for m in _STYLE_ATTR.finditer(text):
        _in_declarations(m.group(1) or m.group(2) or "", found)
    for body in _style_bodies(text):
        for m in _BLOCK.finditer(_remove(body, "/*", "*/")):
            _in_declarations(m.group(1), found)
    return found


def svg_colours(path, root=None) -> set[str]:
    return colours_in(read_text(path, root))


def check_ico(path, sizes: list[int], root=None) -> list[str]:
    """Problems with an ICO header or directory, or a listed square size that is missing."""
    problems = check_file(path, min_bytes=22, root=root)
    if problems:
        return problems
    data = read_bytes(path, root)
    if data[:4] != b"\x00\x00\x01\x00":
        return ["not an ICO file"]
    count = struct.unpack("<H", data[4:6])[0]
    if count == 0 or len(data) < 6 + 16 * count:
        return ["the ICO header is truncated"]
    found = set()
    for i in range(count):
        w, h, _, _, planes, bpp, length, offset = struct.unpack("<BBBBHHII", data[6 + 16 * i:22 + 16 * i])
        if offset + length > len(data):
            return ["the ICO data is truncated"]
        if offset < 6 + 16 * count or data[offset:offset + 8] != PNG_SIGNATURE:
            return [f"entry {i + 1} does not hold PNG data"]
        if planes != 1 or bpp != 32:
            return [f"entry {i + 1} is not 32-bit"]
        found.add((w or 256, h or 256))
    return [f"missing the {s}x{s} size" for s in sizes if (s, s) not in found]

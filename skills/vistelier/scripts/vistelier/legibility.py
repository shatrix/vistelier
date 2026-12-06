"""How wide a lockup must be shown before its smallest line of lettering can be read.

A lockup often stacks the name over a smaller line ("Example" over "Studio Tools"). Scaled
into a narrow slot (a store panel, a post header) that line shrinks to a few pixels. The
letters are outlines, so the line is found from the pixels: render the lockup, split it into
side-by-side blocks (the mark, the lettering), split each block into rows of ink, and take the
shortest row in any block that has two or more rows.
"""
import math
import struct
import tempfile
import zlib
from pathlib import Path

from . import launch, qa, render
from .cli_util import UserError

REFERENCE_WIDTH = 1000  # rendered width for the measurement
MIN_LINE_PX = 10        # a line of lettering shorter than this does not read on a screen
MARK_SHARE = 0.25       # a row covering less of the line beside it than this is a dot or accent


def decode_png(data: bytes) -> tuple[int, int, list[bytes]]:
    """(width, height, rows of alpha bytes) for an 8-bit, non-interlaced PNG."""
    if data[:8] != qa.PNG_SIGNATURE:
        raise UserError("not a PNG file")
    pos, idat, header = 8, [], None
    while pos + 8 <= len(data):
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + length]
        if kind == b"IHDR":
            header = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            idat.append(body)
        elif kind == b"IEND":
            break
        pos += 12 + length
    if header is None:
        raise UserError("PNG has no header")
    width, height, depth, colour, _, _, interlace = header
    channels = {0: 1, 2: 3, 4: 2, 6: 4}.get(colour)
    if depth != 8 or channels is None or interlace:
        raise UserError("only 8-bit, non-interlaced PNGs can be measured")
    raw = zlib.decompress(b"".join(idat))
    stride = width * channels
    rows, prev = [], bytearray(stride)
    for y in range(height):
        start = y * (stride + 1)
        kind, line = raw[start], bytearray(raw[start + 1:start + 1 + stride])
        for i in range(stride):
            a = line[i - channels] if i >= channels else 0
            b = prev[i]
            c = prev[i - channels] if i >= channels else 0
            if kind == 1:
                line[i] = (line[i] + a) & 0xFF
            elif kind == 2:
                line[i] = (line[i] + b) & 0xFF
            elif kind == 3:
                line[i] = (line[i] + (a + b) // 2) & 0xFF
            elif kind == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 0xFF
        prev = line
        if colour in (4, 6):  # alpha is the last channel
            rows.append(bytes(line[channels - 1::channels]))
        else:  # no alpha: dark pixels are ink
            rows.append(bytes(255 - v for v in line[0::channels]))
    return width, height, rows


def _runs(flags: list[bool], min_gap: int) -> list[tuple[int, int]]:
    """Runs of True as (start, end), joining runs split by gaps shorter than min_gap."""
    runs: list[list[int]] = []
    for i, on in enumerate(flags):
        if not on:
            continue
        if runs and i - runs[-1][1] < min_gap:
            runs[-1][1] = i + 1
        else:
            runs.append([i, i + 1])
    return [(a, b) for a, b in runs]


def _is_mark(cols: list[int], tall: int, beside: list[int]) -> bool:
    """True when a row of ink is a dot or accent riding on the line beside it: it covers less
    than MARK_SHARE of that line's columns and sits inside that line's width. A round dot may
    overhang its stem, so the width is widened by the row's own height."""
    return (bool(beside) and len(cols) < MARK_SHARE * len(beside)
            and beside[0] - tall <= cols[0] and cols[-1] <= beside[-1] + tall)


def line_heights(width: int, height: int, alpha: list[bytes]) -> list[int]:
    """The height of every row of ink in each side-by-side block that has two or more rows.
    Dots and accents (the dot of an i, an acute) leave their own thin row above or below the
    word; they are marks on that line, not a line of lettering, so they are left out."""
    ink = [[v > 127 for v in row] for row in alpha]
    columns = [any(ink[y][x] for y in range(height)) for x in range(width)]
    blocks = _runs(columns, max(2, width // 100))
    heights: list[int] = []
    for x0, x1 in blocks:
        rows = [any(ink[y][x0:x1]) for y in range(height)]
        found = _runs(rows, 1)  # any empty row splits two lines
        cols = [[x for x in range(x0, x1) if any(ink[y][x] for y in range(a, b))]
                for a, b in found]
        lines = [found[i] for i in range(len(found))
                 if not any(_is_mark(cols[i], found[i][1] - found[i][0], cols[j])
                            for j in (i - 1, i + 1)
                            if 0 <= j < len(found))]
        if len(lines) >= 2:
            heights += [b - a for a, b in lines]
    return heights


def _aspect(ws: Path, rel: str) -> float:
    variant = launch.load_variant(ws, "lockup", {"svg": rel})
    _, _, w, h = (float(n) for n in variant.viewbox.split())
    return w / h


def min_width(ws: Path, rel: str) -> int | None:
    """The narrowest width, in pixels, at which every line of the lockup is at least
    MIN_LINE_PX tall; None for a single line, where the slot's height already decides."""
    ws = Path(ws)
    aspect = _aspect(ws, rel)
    height = max(1, round(REFERENCE_WIDTH / aspect))
    with tempfile.TemporaryDirectory(prefix="vst-legibility-") as tmp:
        png = Path(tmp) / "lockup.png"
        render.svg_to_png(ws / rel, png, REFERENCE_WIDTH, height)
        heights = line_heights(*decode_png(png.read_bytes()))
    if not heights:
        return None
    return math.ceil(REFERENCE_WIDTH * MIN_LINE_PX / min(heights))


def warning_text(rel: str, need: int, slot: int, where: str) -> str:
    return (f"{rel}: its smallest line of lettering only reads at {need} px wide or more, "
            f"but {where} shows it at about {slot} px; make that line larger or leave it out "
            "of the lockup")


def lockup_warning(ws: Path, rel: str, slot: int, where: str) -> str | None:
    """A plain warning when the lockup's smallest line would not read at slot pixels wide."""
    try:
        need = min_width(ws, rel)
    except UserError:
        return None
    if need is None or need <= slot:
        return None
    return warning_text(rel, need, slot, where)

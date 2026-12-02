#!/usr/bin/env python3
"""Small helpers for scripted ArtCraft builds and QA. Standard library only, except the optional
audio and image checks (numpy, Pillow) and the decoders they call (ffmpeg).

Use from a build script:
    import sys; sys.path.insert(0, "/path/to/skills/artcraft/scripts")
    from artcraft_helpers import run_cli, write_json, write_lines, svg_doc, outline_svg

Command line (QA):
    python3 artcraft_helpers.py audio FILE [--onsets LOW_HZ HIGH_HZ]   band energy per second + note onsets
    python3 artcraft_helpers.py image FILE...                          size, mode, mean brightness
"""
import json
import os
import re
import subprocess
import sys

# ----------------------------------------------------------------------------- running the CLIs
ERROR_PATTERNS = (
    re.compile(r'"ok"\s*:\s*false'),
    re.compile(r'"errors"\s*:\s*\[\s*[^\]\s]'),          # a non-empty errors list
    re.compile(r'^error[:\s]', re.M),
)


class ArtCraftError(RuntimeError):
    pass


def run_cli(args, check_output=None, cwd=None, allow_errors=False, timeout=None):
    """Run an ArtCraft CLI. Raise ArtCraftError when the exit code is non-zero, when the output
    reports a failed step ("ok": false, a non-empty "errors" list, a line starting with "error:"),
    or when `check_output` (a path or list of paths) does not exist afterwards or is empty.
    Returns the CompletedProcess (stdout and stderr as text)."""
    res = subprocess.run(args, capture_output=True, text=True, cwd=cwd, timeout=timeout)
    out = (res.stdout or "") + "\n" + (res.stderr or "")
    problem = None
    if res.returncode != 0:
        problem = f"exit status {res.returncode}"
    elif not allow_errors and any(p.search(out) for p in ERROR_PATTERNS):
        problem = "a step reported an error"
    if problem is None and check_output:
        paths = [check_output] if isinstance(check_output, str) else list(check_output)
        for p in paths:
            full = p if os.path.isabs(p) or not cwd else os.path.join(cwd, p)
            if not os.path.exists(full) or os.path.getsize(full) == 0:
                problem = f"expected output missing or empty: {p}"
                break
    if problem:
        raise ArtCraftError(f"{' '.join(map(str, args[:4]))} …: {problem}\n--- output (tail) ---\n{out[-3000:]}")
    return res


def json_lines(text):
    """Parse the JSON objects printed one per line (most CLIs print one per step)."""
    out = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return out


# ----------------------------------------------------------------------------- writing step files
def ensure_dir(path):
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)


def write_text(path, text):
    ensure_dir(path)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def write_json(path, data, indent=1):
    """A JSON step file: FigCraft/EffectCraft lists of {"command", "params"}, SolidCraft
    {"commands": [...]}, TextureCraft/MaterialCraft {"steps": [...], "save": ...}, WordCraft jobs."""
    return write_text(path, json.dumps(data, indent=indent, ensure_ascii=False) + "\n")


def write_lines(path, steps, style="eq"):
    """A line-based command file. steps: [(id, params_or_None)].
    style "eq":    id={json}      DeckCraft --cmd-file, GridCraft/MailCraft/WordCraft --cmd
    style "space": id {json}      DesignCraft script, SoundCraft script, CADCraft --cmd
    style "jsonl": {"id", "params"} per line   FilmCraft run, EffectCraft/GridCraft JSONL"""
    lines = []
    for cid, params in steps:
        if style == "jsonl":
            lines.append(json.dumps({"id": cid, "params": params or {}}, ensure_ascii=False))
        elif params is None:
            lines.append(cid)
        else:
            sep = "=" if style == "eq" else " "
            lines.append(f"{cid}{sep}{json.dumps(params, ensure_ascii=False)}")
    return write_text(path, "\n".join(lines) + "\n")


# ----------------------------------------------------------------------------- SVG
def svg_doc(width, height, body, background=None):
    """A minimal SVG document. Draw at final pixel coordinates (FigCraft must not resize imported
    SVGs; EffectCraft keeps SVG coordinates as comp coordinates)."""
    bg = f'<rect width="{width:g}" height="{height:g}" fill="{background}"/>' if background else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:g}" height="{height:g}" '
            f'viewBox="0 0 {width:g} {height:g}">{bg}{body}</svg>\n')


def svg_text(x, y, text, size, fill, family="Noto Sans", weight=400, anchor="start", tracking_em=0.0):
    """An SVG <text> element (convert it to outlines with outline_svg before delivery)."""
    esc = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    ls = f' letter-spacing="{tracking_em * size:.2f}"' if tracking_em else ""
    return (f'<text x="{x:g}" y="{y:g}" font-family="{family}" font-weight="{weight}" font-size="{size:g}" '
            f'fill="{fill}" text-anchor="{anchor}"{ls}>{esc}</text>')


def outline_svg(src, dst):
    """Convert all text in an SVG to paths with VectorCraft (no fonts needed afterwards)."""
    run_cli(["vectorcraft-cli", "convert", src, dst, "--outline-text"], check_output=dst)
    return dst


def text_width(text, size, font_file):
    """Advance width of a string in pixels (Pillow), e.g. to size a label or check a line fits."""
    from PIL import ImageFont
    f = ImageFont.truetype(font_file, size=1000)
    return f.getlength(text) * size / 1000


def font_file(family_style):
    """Path of an installed font, e.g. font_file("Noto Sans:black") (fontconfig's fc-match)."""
    return subprocess.run(["fc-match", "-f", "%{file}", family_style], capture_output=True,
                          text=True, check=True).stdout.strip()


# ----------------------------------------------------------------------------- QA: images
def image_report(paths):
    from PIL import Image, ImageStat
    rows = []
    for p in paths:
        im = Image.open(p)
        g = im.convert("L")
        rows.append({"file": p, "size": im.size, "mode": im.mode,
                     "mean_brightness": round(ImageStat.Stat(g).mean[0], 1)})
    return rows


# ----------------------------------------------------------------------------- QA: audio
def load_audio_mono(path, rate=48000):
    """Decode any audio/video file to mono float32 samples with ffmpeg."""
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "quiet", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(rate), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32), rate


BANDS = ((20, 100, "sub"), (100, 300, "low"), (300, 1000, "lowmid"), (1000, 4000, "mid"), (4000, 16000, "high"))


def band_energy(x, rate, window_s=1.0):
    """Share of energy per frequency band for each window, plus overall. Warning signs: most energy
    below 300 Hz with almost nothing above 1 kHz (a hum on small speakers); one band at ~90 %."""
    import numpy as np
    w = int(rate * window_s)
    rows, total = [], np.zeros(len(BANDS))
    for i in range(0, max(1, len(x) - w + 1), w):
        s = x[i:i + w]
        if len(s) < w:
            break
        sp = np.abs(np.fft.rfft(s * np.hanning(len(s)))) ** 2
        f = np.fft.rfftfreq(len(s), 1 / rate)
        e = np.array([sp[(f >= a) & (f < b)].sum() for a, b, _ in BANDS])
        total += e
        t = e.sum() + 1e-12
        rows.append({"t": round(i / rate, 2), "level_db": round(10 * np.log10(t / w + 1e-12), 1),
                     **{name: round(100 * v / t) for v, (_, _, name) in zip(e, BANDS)}})
    t = total.sum() + 1e-12
    overall = {name: round(100 * v / t) for v, (_, _, name) in zip(total, BANDS)}
    return rows, overall


def onsets(x, rate, low=300.0, high=3200.0, threshold_std=3.0):
    """Note onset times (s) by spectral flux in a band that contains the notes you are timing."""
    import numpy as np
    n, hop = 2048, 240
    lo, hi = int(low / rate * n), int(high / rate * n)
    prev, flux, times = None, [], []
    win = np.hanning(n)
    for i in range(0, len(x) - n, hop):
        sp = np.abs(np.fft.rfft(x[i:i + n] * win))[lo:hi]
        if prev is not None:
            flux.append(np.maximum(sp - prev, 0).sum())
            times.append((i + n / 2) / rate)
        prev = sp
    flux = np.array(flux)
    if flux.size < 3:
        return []
    thr = flux.mean() + threshold_std * flux.std()
    return [round(times[i], 2) for i in range(1, len(flux) - 1)
            if flux[i] > thr and flux[i] >= flux[i - 1] and flux[i] > flux[i + 1]]


def _main(argv):
    if len(argv) >= 2 and argv[0] == "audio":
        path = argv[1]
        low, high = 300.0, 3200.0
        if "--onsets" in argv:
            k = argv.index("--onsets")
            low, high = float(argv[k + 1]), float(argv[k + 2])
        x, rate = load_audio_mono(path)
        rows, overall = band_energy(x, rate)
        print(f"{path}: {len(x) / rate:.2f} s")
        print("t(s)  level   " + "  ".join(f"{b[2]:>6}" for b in BANDS))
        for r in rows:
            print(f"{r['t']:5.1f} {r['level_db']:6.1f}   " + "  ".join(f"{r[b[2]]:5d}%" for b in BANDS))
        print("all           " + "  ".join(f"{overall[b[2]]:5d}%" for b in BANDS))
        print(f"onsets {low:g}-{high:g} Hz:", onsets(x, rate, low, high))
        return 0
    if len(argv) >= 2 and argv[0] == "image":
        for row in image_report(argv[1:]):
            print(json.dumps(row))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))

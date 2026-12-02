"""Brand consistency lint: colours in deliveries/ and kit/ must be brand colours."""
import hashlib
import os
import re
from pathlib import Path

from . import qa
from .brandfile import load_brand
from .color import normalize_hex

EXTENSIONS = (".svg", ".css", ".html")
SCANNED = ("deliveries", "kit")
SKIPPED = Path("kit") / "tokens"
# the agent's own convention sketches, kept with the references but never client files
SKETCHES = Path("sketches")
# a mask only shapes what it is applied to; its black and white are not paint
_MASK = re.compile(r"<mask[\s>].*?</mask\s*>", re.I | re.S)


# Marker pair in the generated guidelines page: its misuse examples (deliberately off-brand).
# The markers must pair strictly (start, end, start, end ...); any other order exempts nothing.
START, END = "<!-- vst:misuse-start -->", "<!-- vst:misuse-end -->"


def _exempt_page(rel: Path) -> bool:
    parts = rel.parts
    return rel.name == "index.html" and (parts == ("kit", "guidelines", "index.html") or (
        len(parts) == 4 and parts[0] == "work" and parts[2] == "guidelines"))


def _without_exempt(text: str) -> str:
    out, pos = [], 0
    while True:
        start = text.find(START, pos)
        end = text.find(END, pos)
        if start < 0 and end < 0:
            return "".join(out) + text[pos:]
        if start < 0 or end < start:
            return text  # an end with no start
        end = text.find(END, start)
        if end < 0 or START in text[start + len(START):end]:
            return text  # unmatched or nested start
        out.append(text[pos:start])
        pos = end + len(END)


def _brand_colours(ws: Path) -> set[str]:
    colours = load_brand(ws / "brand.json").get("colors")
    allowed: set[str] = set()
    for spec in (colours.values() if isinstance(colours, dict) else ()):
        try:
            allowed.add(normalize_hex(spec["hex"]))
        except (TypeError, KeyError, ValueError):
            pass
    return allowed


def _digest(path: Path) -> str:
    """sha256 of a file's bytes, or "" for an empty file (an empty file is never a copy)."""
    h = hashlib.sha256()
    size = 0
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            size += len(chunk)
            h.update(chunk)
    return h.hexdigest() if size else ""


def _copied_references(ws: Path) -> list[str]:
    """Files in kit/ or deliveries/ that are byte-identical to a client reference file."""
    refs = ws / "records" / "references"
    if refs.is_symlink() or not refs.is_dir():
        return []
    known: dict[str, str] = {}
    for path in sorted(refs.rglob("*")):
        inside = path.relative_to(refs)
        if inside.parts[:1] == SKETCHES.parts:
            continue
        if path.is_file() and not path.is_symlink() and not any(
                p.is_symlink() for p in inside.parents):
            try:
                digest = _digest(path)
                if digest:
                    known.setdefault(digest, path.relative_to(ws).as_posix())
            except OSError:
                pass
    findings = []
    for top in SCANNED:
        if (ws / top).is_symlink():
            continue
        for folder, dirs, files in os.walk(ws / top, followlinks=False):
            dirs.sort()
            for name in sorted(files):
                path = Path(folder) / name
                if path.is_symlink():
                    continue
                try:
                    digest = _digest(path)
                except OSError:
                    continue
                if digest in known:
                    findings.append(f"{path.relative_to(ws).as_posix()} is a copy of {known[digest]}; "
                                    "reference files are for comparison only")
    return findings


def lint_workspace(ws) -> list[str]:
    ws = Path(ws)
    allowed = _brand_colours(ws)
    findings: list[str] = _copied_references(ws)
    for top in SCANNED:
        start = ws / top
        if start.is_symlink():
            findings.append(f"{top}: {qa.SYMLINK}")
            continue
        for folder, dirs, files in os.walk(start, followlinks=False):
            here = Path(folder)
            rel_dir = here.relative_to(ws)
            dirs[:] = sorted(d for d in dirs if rel_dir / d != SKIPPED)
            for d in list(dirs):
                if (here / d).is_symlink():  # os.walk lists these but never enters them
                    findings.append(f"{(rel_dir / d).as_posix()}: {qa.SYMLINK}")
                    dirs.remove(d)
            for name in sorted(files):
                if not name.lower().endswith(EXTENSIONS):
                    continue
                rel = (rel_dir / name).as_posix()
                try:
                    text = qa.read_text(here / name, ws)
                except qa.Unreadable as e:
                    findings.append(f"{rel}: {e}")
                    continue
                if _exempt_page(Path(rel)):
                    text = _without_exempt(text)
                if name.lower().endswith(".svg"):
                    text = _MASK.sub("", text)
                findings += [f"{rel}: {c} is not a brand colour"
                             for c in sorted(qa.colours_in(text, css=name.lower().endswith(".css")) - allowed)]
    return sorted(findings)

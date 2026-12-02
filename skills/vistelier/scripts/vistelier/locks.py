"""Locks for approved brand parts: a lock records a hash, check finds later changes."""
import datetime
import hashlib
import json
from pathlib import Path

from .brandfile import load_brand
from .cli_util import UserError
from .state import load_state, save_state

LOCKABLE = ("identity", "colors", "typography", "logo", "voice", "imagery", "motion", "sound")


def _check_part(part: str) -> None:
    if part not in LOCKABLE:
        raise UserError(f"{part!r} cannot be locked; choose one of: " + ", ".join(LOCKABLE))


def _logo_files(ws: Path, logo: dict) -> list[Path]:
    variants = logo.get("variants")
    named = {p for spec in (variants.values() if isinstance(variants, dict) else [])
             if isinstance(spec, dict) for p in spec.values() if isinstance(p, str)}
    root = ws.resolve()
    files = []
    for name in sorted(named):
        path = (ws / name).resolve()
        if not path.is_relative_to(root):
            raise UserError(f"{name} is outside the workspace")
        if not path.is_file():
            raise UserError(f"{name}: logo file not found")
        files.append(path)
    return files


def _digest(ws: Path, part: str, brand: dict) -> str:
    _check_part(part)
    if part not in brand:
        raise UserError(f"brand.json has no {part} section")
    digest = hashlib.sha256(json.dumps(brand[part], sort_keys=True, separators=(",", ":"),
                                       ensure_ascii=False).encode("utf-8"))
    if part == "logo" and isinstance(brand[part], dict):
        root = ws.resolve()
        for path in _logo_files(ws, brand[part]):
            # Each file enters with its path and its own hash, so bytes cannot move
            # from one file to the next without changing the digest.
            name = path.relative_to(root).as_posix().encode("utf-8")
            digest.update(b"\0" + name + b"\0" + hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def part_digest(ws: Path, part: str) -> str:
    _check_part(part)
    return _digest(ws, part, load_brand(ws / "brand.json"))


def lock_part(ws: Path, part: str, note: str) -> dict:
    digest = part_digest(ws, part)
    studio = load_state(ws)
    entry = {"sha256": digest, "date": datetime.date.today().isoformat(), "note": note}
    studio.setdefault("locks", {})[part] = entry
    save_state(ws, studio)
    return entry


def unlock_part(ws: Path, part: str) -> None:
    _check_part(part)
    studio = load_state(ws)
    if part not in studio.get("locks", {}):
        raise UserError(f"{part} is not locked")
    del studio["locks"][part]
    save_state(ws, studio)


def check_locks(ws: Path) -> list[str]:
    locks = load_state(ws).get("locks", {})
    if not locks:
        return []
    try:
        brand = load_brand(ws / "brand.json")
    except UserError as e:
        return [f"brand.json could not be read: {e}"]
    violations = []
    for part, entry in sorted(locks.items()):
        when = entry.get("date", "unknown date") if isinstance(entry, dict) else "unknown date"
        sentence = f"{part} changed after it was approved (locked {when})"
        try:
            current = _digest(ws, part, brand)
        except UserError as e:
            violations.append(f"{sentence}: {e}")
            continue
        if not isinstance(entry, dict) or current != entry.get("sha256"):
            violations.append(sentence)
    return violations

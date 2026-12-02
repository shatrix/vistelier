"""Safe helpers for the routine parts of brand.json.

The model still makes the creative decisions; these commands keep the JSON valid, atomic and
inside the workspace, so a small model does not have to hand-edit it.
"""
import re
from pathlib import Path

from .brandfile import load_brand, validate_brand
from .cli_util import UserError
from .state import load_state, write_record

VARIANT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
PARTS = {"identity": "identity", "logo": "logo", "typography": "typography", "voice": "voice"}


def _path(ws: Path) -> Path:
    path = Path(ws) / "brand.json"
    if path.is_symlink():
        raise UserError("brand.json is a link, not written")
    return path


def _refuse_locked(ws: Path, part: str) -> None:
    if part in load_state(ws).get("locks", {}):
        raise UserError(f"{part} is locked; run: vst.py unlock {part}, then change it")


def _write(ws: Path, brand: dict) -> None:
    write_record(_path(ws), brand)


def _inside(ws: Path, value: str, what: str) -> str:
    """A workspace-relative path; accept a project-root form only when it points inside."""
    if not isinstance(value, str) or not value:
        raise UserError(f"{what} must be a file path")
    given = Path(value)
    if given.is_absolute():
        real = given.resolve()
        if not real.is_relative_to(ws.resolve()):
            raise UserError(f"{what} is outside the workspace: {value}")
        if not real.is_file() or given.is_symlink():
            raise UserError(f"{what} must be a regular file inside the workspace: {value}")
        return real.relative_to(ws.resolve()).as_posix()
    candidate = ws / given
    if candidate.exists() or candidate.is_symlink():
        real = candidate.resolve()
        if not real.is_relative_to(ws.resolve()):
            raise UserError(f"{what} is outside the workspace: {value}")
        if not real.is_file() or candidate.is_symlink():
            raise UserError(f"{what} must be a regular file inside the workspace: {value}")
        return real.relative_to(ws.resolve()).as_posix()
    project_form = ws.parent / given
    if project_form.exists() or project_form.is_symlink():
        real = project_form.resolve()
        if not real.is_relative_to(ws.resolve()):
            raise UserError(f"{what} is outside the workspace: {value}")
        if not real.is_file() or project_form.is_symlink():
            raise UserError(f"{what} must be a regular file inside the workspace: {value}")
        return real.relative_to(ws.resolve()).as_posix()
    raise UserError(f"{what} not found: {value}")


def set_identity(ws: Path, name: str | None = None, spelling: str | None = None,
                 tagline: str | None = None, story: str | None = None) -> dict:
    if all(v is None for v in (name, spelling, tagline, story)):
        raise UserError("give at least one of --name, --spelling, --tagline or --story")
    _refuse_locked(ws, "identity")
    brand = load_brand(_path(ws))
    identity = brand.get("identity")
    if not isinstance(identity, dict):
        identity = {}
    for key, value in (("name", name), ("spelling", spelling), ("tagline", tagline),
                       ("story", story)):
        if value is not None:
            identity[key] = value.strip()
    brand["identity"] = identity
    _write(ws, brand)
    return identity


def add_logo_variant(ws: Path, name: str, svg: str, png: str | None = None,
                     pdf: str | None = None) -> dict:
    if not VARIANT.fullmatch(name):
        raise UserError(f"{name!r} is not a variant name; use letters, digits, - and _")
    _refuse_locked(ws, "logo")
    brand = load_brand(_path(ws))
    logo = brand.get("logo")
    if not isinstance(logo, dict):
        logo = {}
    variants = logo.get("variants")
    if not isinstance(variants, dict):
        variants = {}
    spec = {"svg": _inside(ws, svg, "the svg")}
    for key, value in (("png", png), ("pdf", pdf)):
        if value is not None:
            spec[key] = _inside(ws, value, f"the {key}")
    variants[name] = spec
    logo["variants"] = variants
    brand["logo"] = logo
    _write(ws, brand)
    return {"name": name, **spec}


def set_logo_rules(ws: Path, clear_space: str | None = None,
                   min_size_px: int | None = None) -> dict:
    if clear_space is None and min_size_px is None:
        raise UserError("give --clear-space, --min-size, or both")
    _refuse_locked(ws, "logo")
    brand = load_brand(_path(ws))
    logo = brand.get("logo")
    if not isinstance(logo, dict):
        logo = {}
    if clear_space is not None:
        text = clear_space.strip()
        if not text:
            raise UserError("--clear-space must not be empty")
        logo["clear_space"] = text
    if min_size_px is not None:
        if isinstance(min_size_px, bool) or not isinstance(min_size_px, int) or min_size_px <= 0:
            raise UserError("--min-size must be a whole number greater than 0")
        logo["min_size_px"] = min_size_px
    brand["logo"] = logo
    _write(ws, brand)
    return {"clear_space": logo.get("clear_space"), "min_size_px": logo.get("min_size_px")}


def set_type_scale(ws: Path, sizes: list[int]) -> list[int]:
    _refuse_locked(ws, "typography")
    if not sizes:
        raise UserError("give at least one type size in pixels")
    if any(isinstance(v, bool) or not isinstance(v, int) or v <= 0 or v > 512 for v in sizes):
        raise UserError("type sizes must be whole numbers from 1 to 512")
    scale = sorted(set(sizes))
    brand = load_brand(_path(ws))
    typo = brand.get("typography")
    if not isinstance(typo, dict):
        typo = {}
    typo["scale"] = scale
    brand["typography"] = typo
    _write(ws, brand)
    return scale


def _text_list(values: list[str], what: str) -> list[str]:
    cleaned = [v.strip() for v in values if v.strip()]
    if not cleaned:
        raise UserError(f"{what} must have at least one non-empty line")
    return cleaned


def set_voice(ws: Path, tone: list[str] | None = None, use: list[str] | None = None,
              avoid: list[str] | None = None) -> dict:
    if tone is None and use is None and avoid is None:
        raise UserError("give at least one of --tone, --use or --avoid")
    _refuse_locked(ws, "voice")
    brand = load_brand(_path(ws))
    voice = brand.get("voice")
    if not isinstance(voice, dict):
        voice = {}
    for key, values in (("tone", tone), ("use", use), ("avoid", avoid)):
        if values is not None:
            voice[key] = _text_list(values, f"--{key}")
    brand["voice"] = voice
    _write(ws, brand)
    return voice


def check_brand(ws: Path) -> dict:
    """Problems that stop a draft, and warnings about kit fields still empty."""
    brand = load_brand(_path(ws))
    problems = validate_brand(brand, "draft")
    warnings: list[str] = []
    identity = brand.get("identity") if isinstance(brand.get("identity"), dict) else {}
    if not isinstance(identity.get("name"), str) or not identity["name"].strip():
        warnings.append("identity.name is empty; the kit needs a name")
    typo = brand.get("typography") if isinstance(brand.get("typography"), dict) else {}
    scale = typo.get("scale")
    if not (isinstance(scale, list) and scale):
        warnings.append("typography.scale is empty; the guidelines will show 16 px only")
    logo = brand.get("logo") if isinstance(brand.get("logo"), dict) else {}
    if not isinstance(logo.get("clear_space"), str) or not logo["clear_space"].strip():
        warnings.append("logo.clear_space is empty")
    size = logo.get("min_size_px")
    if not (isinstance(size, int) and not isinstance(size, bool) and size > 0):
        warnings.append("logo.min_size_px is not set")
    voice = brand.get("voice") if isinstance(brand.get("voice"), dict) else {}
    if not any(isinstance(voice.get(k), list) and voice[k] for k in ("tone", "use", "avoid")):
        warnings.append("voice is empty")
    return {"problems": problems, "warnings": warnings}

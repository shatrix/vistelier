"""Kit helpers: draft, completeness check and the explicit approval build."""
from pathlib import Path

from . import board, brandfile, guidelines, launch, locks, render, sheet, state, tokens
from .cli_util import UserError, read_json

LOCK_PARTS = ("identity", "colors", "logo", "typography", "voice")
APPROVAL_PREFIX = "client approved the kit:"
GENERIC_APPROVALS = frozenset(("start", "go", "ok", "okay", "continue", "begin", "proceed"))


def client_words(said: str) -> str:
    """Strip an existing approval prefix so the lock note never says it twice."""
    if not isinstance(said, str):
        raise UserError("--said must quote what the client approved")
    words = said.strip()
    while words.lower().startswith(APPROVAL_PREFIX):
        words = words[len(APPROVAL_PREFIX):].strip()
    if not words:
        raise UserError("--said must quote what the client approved")
    return words


def approval_warning(words: str) -> str | None:
    """A generic command is not a clear kit approval; warn, but do not block."""
    if words.strip().lower().strip(" .,!") in GENERIC_APPROVALS:
        return (f"the approval words are only {words.strip()!r}; confirm the client meant "
                "the kit gate before treating this as approval")
    return None



def _logo_problems(ws: Path, brand: dict) -> list[str]:
    problems = []
    logo = brand.get("logo") if isinstance(brand.get("logo"), dict) else {}
    variants = logo.get("variants") if isinstance(logo.get("variants"), dict) else {}
    for name in launch.REQUIRED:
        spec = variants.get(name)
        if not isinstance(spec, dict) or not isinstance(spec.get("svg"), str):
            problems.append(f"logo variant {name} is missing its svg")
            continue
        try:
            launch.load_variant(ws, name, spec)
        except UserError as e:
            problems.append(str(e))
    for name, spec in sorted(variants.items()):
        if not isinstance(spec, dict):
            continue
        for key in ("svg", "png", "pdf"):
            rel = spec.get(key)
            if not isinstance(rel, str):
                continue
            target = (ws / rel).resolve()
            if Path(rel).is_absolute() or not target.is_relative_to(ws.resolve()):
                problems.append(f"logo variant {name}: {key} is outside the workspace")
            elif not target.is_file() or (ws / rel).is_symlink():
                problems.append(f"logo variant {name}: {key} file not found: {rel}")
    return problems


# Store panels and post headers give a lockup about this much width.
LOCKUP_SLOT_PX = 320


def lockup_warnings(ws: Path, logo: dict) -> list[str]:
    """A warning for each lockup whose smallest line of lettering cannot be read at the width
    the after-kit images give it, so the line is fixed before the kit is approved."""
    from . import legibility
    variants = logo.get("variants") if isinstance(logo.get("variants"), dict) else {}
    out = []
    for name in sorted(variants):
        spec = variants[name]
        rel = spec.get("svg") if isinstance(spec, dict) else None
        if name.startswith("lockup") and isinstance(rel, str) and (ws / rel).is_file():
            text = legibility.lockup_warning(ws, rel, LOCKUP_SLOT_PX,
                                             "a store image or post header")
            if text:
                out.append(text)
    return out


def check_kit(ws: Path) -> dict:
    """Problems that block approval, and warnings about artifacts not built yet."""
    ws = Path(ws)
    brand = brandfile.load_brand(ws / "brand.json")
    problems = brandfile.validate_brand(brand, "approved")
    warnings: list[str] = []

    identity = brand.get("identity") if isinstance(brand.get("identity"), dict) else {}
    if not isinstance(identity.get("name"), str) or not identity["name"].strip():
        problems.append("identity.name is empty")
    typo = brand.get("typography") if isinstance(brand.get("typography"), dict) else {}
    scale = typo.get("scale")
    if not (isinstance(scale, list) and scale):
        problems.append("typography.scale is empty; the guidelines would show 16 px only")
    families = typo.get("families") if isinstance(typo.get("families"), list) else []
    for i, fam in enumerate(families):
        if not isinstance(fam, dict):
            continue
        for rel in fam.get("files", []) if isinstance(fam.get("files"), list) else []:
            if not isinstance(rel, str):
                continue
            target = (ws / rel).resolve()
            if Path(rel).is_absolute() or not target.is_relative_to(ws.resolve()):
                problems.append(f"typography.families[{i}] file is outside the workspace: {rel}")
            elif not target.is_file() or (ws / rel).is_symlink():
                problems.append(f"typography.families[{i}] file not found: {rel}")
    logo = brand.get("logo") if isinstance(brand.get("logo"), dict) else {}
    clear = logo.get("clear_space")
    if not isinstance(clear, str) or not clear.strip():
        problems.append("logo.clear_space is empty")
    size = logo.get("min_size_px")
    if not (isinstance(size, int) and not isinstance(size, bool) and size > 0):
        problems.append("logo.min_size_px must be a whole number greater than 0")
    problems += _logo_problems(ws, brand)
    voice = brand.get("voice") if isinstance(brand.get("voice"), dict) else {}
    if not (isinstance(voice.get("tone"), list) and voice["tone"]):
        problems.append("voice.tone is empty")
    if not ((isinstance(voice.get("use"), list) and voice["use"])
            or (isinstance(voice.get("avoid"), list) and voice["avoid"])):
        problems.append("voice.use or voice.avoid needs at least one line")

    warnings += lockup_warnings(ws, logo)
    if not (ws / "kit" / "guidelines" / "index.html").is_file():
        warnings.append("final guidelines are not built yet; kit approve builds them after approval")
    if not (ws / "deliveries" / "launch").is_dir():
        warnings.append("final launch delivery is not built yet; kit approve builds it after approval")
    if not (ws / "kit" / "tokens").is_dir():
        warnings.append("tokens are not written yet; kit approve writes them")
    locked = state.load_state(ws).get("locks", {})
    for part in LOCK_PARTS:
        if part not in locked:
            warnings.append(f"{part} is not locked yet (expected before approval)")
    return {"problems": problems, "warnings": warnings}


def draft(ws: Path, round_id: str | None = None) -> dict:
    """Build the brand sheet, launch draft and guidelines draft for the kit round."""
    ws = Path(ws)
    rid = launch.draft_round(ws, round_id)
    report = check_kit(ws)
    if report["problems"]:
        raise UserError("the kit is not ready: " + "; ".join(report["problems"]))
    render.require_rsvg()
    brand_sheet, sheet_warnings = sheet.build_brand_sheet(ws, rid)
    launch_result = launch.export_launch(ws, draft=True, round_id=rid)
    guide_result = guidelines.build_guidelines(ws, draft=True, round_id=rid)
    folder = board.round_folder(ws, rid)
    if not (folder / "round.json").is_file():
        from . import rounds
        rounds.new_round(
            ws, rid, "system", "Do you approve this kit?",
            "The brand sheet, launch files and guidelines are ready.",
            options=["A=launch/favicon.svg"], labels=["A=Your kit"],
            images=["A=launch/link-preview.png", "A=launch/app-icon-1024.png"],
            recommendation="A", why="Every file is checked and on-brand.")
    board_path, board_warnings = board.build_board(ws, rid)
    files = [brand_sheet.relative_to(ws).as_posix()]
    files += launch_result["files"] + guide_result["files"]
    warnings = [w for w in report["warnings"]
                if not w.startswith("final guidelines are not built yet")
                and not w.startswith("final launch delivery is not built yet")]
    warnings += sheet_warnings + launch_result.get("notes", []) \
        + guide_result["warnings"] + board_warnings
    return {"draft": True, "round": rid, "files": sorted(files),
            "warnings": warnings, "board": str(board_path),
            "problems": launch_result["problems"]}


def _direction_gate_warnings(ws: Path) -> list[str]:
    """A clean project must record the direction and logo choices before locking."""
    current = state.load_state(ws)
    gates = current.get("gates") if isinstance(current.get("gates"), dict) else {}
    missing = [g for g in ("directions", "logo") if g not in gates]
    if not missing:
        return []
    try:
        project = read_json(Path(ws) / "records" / "project.json")
    except UserError:
        project = {}
    art = project.get("existing_art") if isinstance(project, dict) else None
    if isinstance(art, list) and any(isinstance(a, str) and a for a in art):
        return ["the client already had art, so the directions and logo gates were not "
                "recorded; the existing brand was used"]
    raise UserError("the brand direction is not approved yet; record these gates first: "
                    + ", ".join(missing))


def approve(ws: Path, said: str, why: str = "", round_id: str | None = None) -> dict:
    """The explicit post-yes build: tokens, locks, launch, guidelines, decisions."""
    ws = Path(ws)
    words = client_words(said)
    report = check_kit(ws)
    if report["problems"]:
        raise UserError("the kit is not ready: " + "; ".join(report["problems"]))
    gate_warnings = _direction_gate_warnings(ws)
    brand = brandfile.load_brand(ws / "brand.json")
    errors = brandfile.validate_brand(brand, "approved")
    if errors:
        raise UserError("brand.json has problems: " + "; ".join(errors))
    render.require_rsvg()
    token_files = tokens.write_tokens(brand, ws / "kit" / "tokens")
    note = f"{APPROVAL_PREFIX} {words}"
    for part in LOCK_PARTS:
        locks.lock_part(ws, part, note)
    launch_result = launch.export_launch(ws)
    guide_result = guidelines.build_guidelines(ws)
    violations = locks.check_locks(ws)
    if violations:
        raise UserError("the kit was built but a lock check failed: " + "; ".join(violations))
    shown = ["kit"]
    state.record_decision(ws, "system", shown, words, "kit approved",
                          why.strip() or "client approved logo, colours, type, voice and "
                                         "launch files", [])
    state.record_decision(ws, "packages", shown, words, "launch-essentials",
                          "the quick path ends with the launch essentials", [])
    current = state.load_state(ws)
    from . import handover
    handover_result = handover.generate(ws)
    files = [p.relative_to(ws).as_posix() for p in token_files]
    files += launch_result["files"] + guide_result["files"] + handover_result["files"]
    warnings = gate_warnings + launch_result.get("notes", []) + guide_result["warnings"] \
        + handover_result["warnings"]
    short = approval_warning(words)
    if short:
        warnings.insert(0, short)
    return {"draft": False, "files": sorted(set(files)), "warnings": warnings,
            "locks": sorted(current.get("locks", {})),
            "round": round_id or current.get("round"),
            "handover": handover_result["handover"],
            "approval_words": words,
            "problems": launch_result["problems"]}

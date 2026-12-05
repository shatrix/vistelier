"""Round helpers: a valid round.json, all review artifacts and the board in few commands."""
from pathlib import Path

from . import board, neighbours, sheet
from .cli_util import UserError
from .state import STEPS, _dump, _write_atomic, check_round_id

DEFAULT_CONTEXT = "Open the page and tell me which one feels right."


def _normalise(ws: Path, round_id: str, value: str, what: str) -> str:
    """Store a file relative to work/<round>/; accept a project, workspace or absolute path."""
    if not value:
        raise UserError(f"{what} must be a file path")
    round_root = (Path(ws) / "work" / round_id).resolve()
    given = Path(value)
    if given.is_absolute():
        real = given.resolve()
        if not real.is_relative_to(round_root):
            raise UserError(f"{what} must be inside work/{round_id}/: {value}")
        rel = real.relative_to(round_root)
    else:
        parts = given.parts
        rel = given
        for i in range(len(parts) - 1):
            if parts[i] == "work" and parts[i + 1] == round_id:
                rel = Path(*parts[i + 2:])
                break
    if (not rel.parts or rel.name in ("", ".") or ".." in rel.parts
            or rel.is_absolute()):
        raise UserError(f"{what} must be a file inside work/{round_id}/: {value}")
    return rel.as_posix()


def _gather_options(ws: Path, round_id: str, options: list[str], labels: list[str],
                    notes: list[str], images: list[str]) -> list[dict]:
    by_label = {}
    for item in labels:
        opt_id, sep, text = item.partition("=")
        if not sep or not opt_id:
            raise UserError("--label must look like A=Quiet ring")
        by_label[opt_id] = text
    by_note = {}
    for item in notes:
        opt_id, sep, text = item.partition("=")
        if not sep or not opt_id:
            raise UserError("--note must look like A=Calm and plain")
        by_note[opt_id] = text
    by_image: dict[str, list[str]] = {}
    for item in images:
        opt_id, sep, text = item.partition("=")
        if not sep or not opt_id or not text:
            raise UserError("--image must look like A=work/round/a.png")
        by_image.setdefault(opt_id, []).append(
            _normalise(ws, round_id, text, "the image"))
    out, seen = [], set()
    for item in options:
        opt_id, sep, rel = item.partition("=")
        if not sep or not opt_id or not rel:
            raise UserError("--option must look like A=mark-a.svg")
        if opt_id in seen:
            raise UserError(f"option id {opt_id!r} is used twice")
        seen.add(opt_id)
        spec = {"id": opt_id, "label": by_label.get(opt_id, opt_id),
                "images": by_image.get(opt_id, []),
                "svg": _normalise(ws, round_id, rel, "the svg")}
        if opt_id in by_note:
            spec["note"] = by_note[opt_id]
        out.append(spec)
    unknown = sorted((set(by_label) | set(by_note) | set(by_image)) - seen)
    if unknown:
        raise UserError("these labels, notes or images name no option: " + ", ".join(unknown))
    return out


def _planned_labels(ws: Path, round_id: str, options: list[str], labels: list[str]) -> list[str]:
    """With a directions plan, each option is named as the client already heard it."""
    from . import directions
    if directions.load_plan(ws, round_id) is None:
        return labels
    given = {}
    for item in labels:
        opt_id, sep, text = item.partition("=")
        if sep and opt_id:
            given[opt_id] = text
    merged = directions.check_labels(ws, round_id, given)
    ids = [item.partition("=")[0] for item in options]
    return [f"{k}={v}" for k, v in merged.items() if k in ids or k in given]


def new_round(ws: Path, round_id: str, gate: str, question: str, context: str | None = None,
              options: list[str] | None = None, labels: list[str] | None = None,
              notes: list[str] | None = None, images: list[str] | None = None,
              recommendation: str | None = None, why: str = "") -> dict:
    """Write work/<round>/round.json from plain option flags. Never overwrites one."""
    ws = Path(ws)
    check_round_id(round_id)
    if gate not in STEPS:
        raise UserError(f"{gate!r} is not a step; choose one of: " + ", ".join(STEPS))
    if not isinstance(question, str) or not question.strip():
        raise UserError("the round needs a question")
    folder = board.round_folder(ws, round_id)
    path = folder / "round.json"
    if path.exists():
        raise UserError(f"work/{round_id}/round.json already exists; edit it or use another "
                        "round id")
    labels = _planned_labels(ws, round_id, options or [], labels or [])
    parsed = _gather_options(ws, round_id, options or [], labels, notes or [], images or [])
    if not parsed:
        raise UserError("give at least one option with --option A=file.svg")
    ids = {o["id"] for o in parsed}
    if recommendation is not None and recommendation not in ids:
        raise UserError("--recommendation must name one of the options")
    data = {"id": round_id, "gate": gate, "question": question.strip(),
            "context": (context or DEFAULT_CONTEXT).strip(),
            "options": parsed}
    if recommendation is not None:
        data["recommendation"] = {"option": recommendation, "why": why.strip()}
    folder.mkdir(parents=True, exist_ok=True)
    _write_atomic(path, _dump(data))
    return data


def _look_image(ws: Path, round_id: str, warnings: list[str]) -> str | None:
    """work/<round>/look.png: every option on one screen, so the review takes one look instead
    of a hand-made capture of each page. Skipped quietly when no browser is installed."""
    import shutil as _shutil
    from . import render
    if not _shutil.which("playwright"):
        return None
    html = sheet.build_look(ws, round_id)
    png = board.round_output(ws, round_id, "look.png")
    try:
        render.page_to_png(html, png, *sheet.LOOK_SIZE)
    except UserError as e:
        warnings.append(f"look.png: {e}")
        return None
    return f"work/{round_id}/look.png"


def finish_round(ws: Path, round_id: str) -> dict:
    """Build the sheet, neighbours, checks, review template and board for a round."""
    from . import review as review_mod

    ws = Path(ws)
    data = board.load_round(ws, round_id)
    sheet_path, sheet_warnings = sheet.build_sheet(ws, round_id)
    warnings = [f"sheet: {w}" for w in sheet_warnings]
    look = _look_image(ws, round_id, warnings)
    notes: list[str] = [f"contact sheet: {sheet_path.relative_to(ws).as_posix()}"]
    marks = []
    for opt in data["options"]:
        rel = opt.get("svg")
        if rel:
            target, reason = board.round_file(ws, round_id, rel)
            if target is not None and reason == "":
                marks.append(str(target))
    found = neighbours.find_neighbours(ws, round_id)
    near_path = None
    if marks and found:
        try:
            near_path, info, near_warnings = neighbours.build_neighbours(ws, round_id, marks)
            warnings += near_warnings
            if near_path is not None:
                notes.append(f"neighbours: {info['neighbours']} shown")
        except UserError as e:
            warnings.append(f"neighbours: {e}")
    elif marks:
        warnings.append("neighbours: no client files or sketches to compare with yet")
    facts = review_mod.build_review(ws, round_id)
    problems = list(facts["problems"])
    warnings += [w for w in facts["warnings"] if w not in warnings]
    board_path, board_warnings = board.build_board(ws, round_id)
    warnings += board_warnings
    review_path = review_mod.write_review(ws, round_id, notes)
    return {"round": round_id, "gate": data.get("gate"), "problems": problems,
            "warnings": warnings, "sheet": str(sheet_path),
            "review": review_path.relative_to(ws).as_posix(),
            "neighbours": str(near_path) if near_path else None,
            "board": str(board_path), "look": look}


def show_round(ws: Path, round_id: str) -> dict:
    path, warnings = board.build_board(ws, round_id)
    return {"board": str(path), "warnings": warnings}

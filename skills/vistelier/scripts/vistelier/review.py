"""Review facts and the one short critique file the board reads.

The model still makes the subjective judgement. Scripts collect the measurable facts and
write the exact verdict line, so a small model cannot lose a round to formatting.
"""
from pathlib import Path

from . import board, lint, qa
from .cli_util import UserError
from .state import _write_atomic, critique_verdict, round_requires_critique

QUESTIONS = {
    "directions": [
        "Does any direction look like a common icon, a competitor or another brand?",
        "Does each mark still read at 16 px, and in one colour?",
        "Can you say in one sentence why the chosen shape belongs to this project?",
    ],
    "logo": [
        "Does any mark look like a common icon or another brand?",
        "Does the smallest version still read, and is the one-colour version clean?",
        "Does it fit the brief in one sentence?",
    ],
    "system": [
        "Is every file on-brand, and does the type scale read at every size?",
        "Do the launch images hold at small sizes and on light and dark?",
        "Is the guidelines page complete and printable?",
    ],
    "packages": [
        "Is the first piece on-brand and useful for its channel?",
        "Is every claim true, with no invented customer, number or testimonial?",
        "Would a stranger understand it in a few seconds?",
    ],
}


def tier(gate: str | None) -> int:
    """0 no critique, 1 the short review. The scored review is the client's request,
    not a tier this function picks."""
    return 1 if round_requires_critique(gate) else 0


def machine_checks(ws: Path, round_id: str) -> dict:
    """File, size and lint facts for a round. No subjective judgement."""
    ws = Path(ws)
    data = board.load_round(ws, round_id)
    problems: list[str] = []
    warnings: list[str] = []
    notes: list[str] = []
    for opt in data["options"]:
        rel = opt.get("svg")
        if rel:
            target, reason = board.round_file(ws, round_id, rel)
            if reason == "outside":
                problems.append(f"option {opt['id']}: svg {rel} is outside the round folder")
            elif reason == "missing":
                problems.append(f"option {opt['id']}: svg {rel} is missing")
            else:
                found = qa.check_file(target, root=ws)
                if not found and qa.svg_has_text(target, root=ws):
                    found = ["has <text>; outline the letters"]
                problems += [f"option {opt['id']}: {p}" for p in found]
        for rel in opt.get("images", []):
            target, reason = board.round_file(ws, round_id, rel)
            if reason == "outside":
                problems.append(f"option {opt['id']}: image {rel} is outside the round folder")
            elif reason == "missing":
                problems.append(f"option {opt['id']}: image {rel} is missing")
            elif target.suffix.lower() == ".png":
                problems += [f"option {opt['id']}: {rel}: {p}"
                             for p in qa.check_png(target, None, None, root=ws)]
            elif target.suffix.lower() == ".ico":
                problems += [f"option {opt['id']}: {rel}: {p}"
                             for p in qa.check_ico(target, [16, 32, 48], root=ws)]
            else:
                problems += [f"option {opt['id']}: {rel}: {p}"
                             for p in qa.check_file(target, root=ws)]
    from . import marks
    for opt_id, name in marks.unchanged(ws, round_id).items():
        problems.append(f"option {opt_id}: {name} is still the unchanged starting shape from "
                        "vst.py mark start; change it into the direction's own idea")
    findings = lint.lint_workspace(ws)
    problems += [f"lint: {f}" for f in findings]
    folder = ws / "work" / round_id
    for name, label in (("sheet.html", "contact sheet"),
                        ("neighbours.html", "neighbour page"),
                        ("brand-sheet.html", "brand sheet"),
                        ("guidelines/index.html", "guidelines")):
        if (folder / name).is_file():
            continue
        if name == "neighbours.html":
            warnings.append("no neighbour page yet; draw convention sketches or add the "
                            "client's reference files")
        elif name == "sheet.html":
            warnings.append("no contact sheet yet; run vst.py round finish")
    return {"data": data, "problems": problems, "warnings": warnings, "notes": notes}


def build_review(ws: Path, round_id: str) -> dict:
    facts = machine_checks(ws, round_id)
    gate = facts["data"].get("gate")
    return {"round": round_id, "gate": gate, "tier": tier(gate),
            "requires_critique": round_requires_critique(gate),
            "problems": facts["problems"], "warnings": facts["warnings"],
            "notes": facts["notes"],
            "look": (f"work/{round_id}/look.png"
                     if (Path(ws) / "work" / round_id / "look.png").is_file() else None),
            "questions": QUESTIONS.get(gate, [
                "Does this look right for the project?",
                "Would a stranger understand it quickly?",
            ])}


def write_review(ws: Path, round_id: str, notes: list[str] | None = None) -> Path:
    """Write work/<round>/review.md. Safe to call again after the critique."""
    ws = Path(ws)
    facts = build_review(ws, round_id)
    verdict = critique_verdict(ws, round_id)
    lines = [f"# Review: {round_id}", "", f"Gate: {facts['gate']}", ""]
    lines.append("## Machine facts")
    lines += [f"- {p}" for p in facts["problems"]] or ["- None."]
    lines += ["", "## Notes"]
    all_notes = list(facts["notes"]) + list(notes or [])
    lines += [f"- {n}" for n in all_notes] or ["- None."]
    lines += ["", "## Warnings"]
    lines += [f"- {w}" for w in facts["warnings"]] or ["- None."]
    if facts["requires_critique"]:
        lines += ["", "## Critique", f"Verdict: {verdict or 'missing'}"]
    lines += ["", "## Questions for the reviewer"]
    lines += [f"{i}. {q}" for i, q in enumerate(facts["questions"], 1)]
    lines += ["", "Write the critique with:",
              f"  vst.py critique {round_id} --verdict ready|fix --note \"...\""]
    path = board.round_output(ws, round_id, "review.md")
    _write_atomic(path, "\n".join(lines) + "\n")
    return path


def write_critique(ws: Path, round_id: str, verdict: str, note: str,
                   scores: str | None = None, checked: str | None = None,
                   force: bool = False) -> dict:
    """Write work/<round>/critique.md with the exact first line the board reads."""
    ws = Path(ws)
    verdict = verdict.strip().lower()
    if verdict not in ("ready", "fix"):
        raise UserError("--verdict must be ready or fix")
    note = note.strip()
    if not note:
        raise UserError("--note must say what you checked, or the one thing to fix")
    review = build_review(ws, round_id)
    if verdict == "ready" and review["problems"] and not force:
        first = "; ".join(review["problems"][:3])
        raise UserError("the round still has problems: " + first
                        + ". Fix them, or pass --force with a reason in --note")
    lines = [f"Verdict: {verdict}", "", note]
    if scores:
        lines += ["", f"Scores: {scores.strip()}"]
    if checked:
        lines += ["", f"Checked: {checked.strip()}"]
    if force and review["problems"]:
        lines += ["", "Forced despite: " + "; ".join(review["problems"][:5])]
    if not review["requires_critique"]:
        lines += ["", "No review needed: this round does not require a critique."]
    path = board.round_output(ws, round_id, "critique.md")
    _write_atomic(path, "\n".join(lines).rstrip() + "\n")
    review_path = write_review(ws, round_id)
    return {"critique": path.relative_to(ws).as_posix(), "verdict": verdict,
            "review": review_path.relative_to(ws).as_posix(),
            "problems": review["problems"], "warnings": review["warnings"]}

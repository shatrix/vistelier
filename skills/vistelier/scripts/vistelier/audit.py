"""Audit a workspace for the slips field runs showed: files in the wrong place, work the CLI
did not make, decisions that were never recorded and folders that grew too large.

Every finding names the check, a plain message and the fix. A "problem" should be fixed before
the handover; a "warning" is worth a look.
"""
from pathlib import Path

from . import journey, locks, packages, state
from .cli_util import UserError, read_json

LARGE_BYTES = 20 * 1024 * 1024
ROUND_FILES = ("round.json", "package.json", "directions.json", "starters.json")


def _size(folder: Path) -> int:
    total = 0
    for path in folder.rglob("*"):
        if path.is_file() and not path.is_symlink():
            total += path.stat().st_size
    return total


def _mb(n: int) -> str:
    return f"{n / 1_000_000:.0f} MB"


def _finding(check: str, level: str, message: str, fix: str) -> dict:
    return {"check": check, "level": level, "message": message, "fix": fix}


def _nested(ws: Path) -> list[dict]:
    inner = ws / ws.name
    if not inner.is_dir() or inner.is_symlink():
        return []
    files = sorted(p.relative_to(ws.parent).as_posix() for p in inner.rglob("*") if p.is_file())
    shown = ", ".join(files[:3]) + (" ..." if len(files) > 3 else "")
    return [_finding("nested-workspace", "problem",
                     f"{ws.name}/{ws.name}/ holds {len(files)} file(s) that belong in "
                     f"{ws.name}/: {shown}",
                     f"move them up one level into {ws.name}/ and delete {ws.name}/{ws.name}/; "
                     f"give paths as work/... or {ws.name}/work/..., both mean the same file")]


def _work_folders(ws: Path) -> list[dict]:
    work = ws / "work"
    if not work.is_dir():
        return []
    out = []
    loose = sorted(p.name for p in work.iterdir() if p.is_file())
    if loose:
        out.append(_finding("loose-work-files", "warning",
                            "files directly in work/, outside any round: " + ", ".join(loose),
                            "keep working files inside a round folder, work/<round>/, or "
                            "delete them"))
    stray = sorted(p.name for p in work.iterdir()
                   if p.is_dir() and not any((p / f).is_file() for f in ROUND_FILES))
    if stray:
        out.append(_finding("stray-work-folders", "warning",
                            "folders in work/ that are not rounds (no round.json or "
                            "package.json): " + ", ".join(stray),
                            "make work inside a round with vst.py round new or vst.py package "
                            "start; delete scratch folders before the handover"))
    for folder in sorted(p for p in work.iterdir() if p.is_dir() and not p.is_symlink()):
        size = _size(folder)
        if size > LARGE_BYTES:
            out.append(_finding("large-work-folder", "warning",
                                f"work/{folder.name}/ is {_mb(size)}",
                                "delete rendered frames or captures that a command can make "
                                "again; keep sources and the files the client saw"))
    return out


def _hand_made_samples(ws: Path) -> list[dict]:
    out = []
    work = ws / "work"
    if not work.is_dir():
        return out
    for folder in sorted(p for p in work.iterdir() if p.is_dir()):
        try:
            data = read_json(folder / "round.json") if (folder / "round.json").is_file() else None
        except UserError:
            continue
        if not isinstance(data, dict) or data.get("gate") != "directions":
            continue
        samples = sorted(p.name for p in folder.glob("*-sample.*"))
        if samples and not (folder / "directions.json").is_file():
            out.append(_finding("hand-made-samples", "warning",
                                f"work/{folder.name}/ has sample files with no directions "
                                f"plan, so they were made by hand: " + ", ".join(samples),
                                f"plan with vst.py directions plan and make the samples with "
                                f"vst.py directions sample, so names and pages stay in step"))
    return out


def _names(ws: Path) -> list[dict]:
    """Direction names must be the same in the plan, the round and the recorded decision."""
    out = []
    work = ws / "work"
    if not work.is_dir():
        return out
    try:
        decisions = read_json(ws / state.DECISIONS)
    except UserError:
        decisions = []
    decisions = decisions if isinstance(decisions, list) else []
    for folder in sorted(p for p in work.iterdir() if p.is_dir()):
        path = folder / "round.json"
        if not path.is_file():
            continue
        try:
            data = read_json(path)
        except UserError:
            continue
        if not isinstance(data, dict) or not isinstance(data.get("options"), list):
            continue
        labels = {o.get("id"): o.get("label") for o in data["options"] if isinstance(o, dict)}
        plan_path = folder / "directions.json"
        if plan_path.is_file():
            try:
                plan = read_json(plan_path)
            except UserError:
                plan = {}
            for opt in plan.get("options", []) if isinstance(plan, dict) else []:
                if isinstance(opt, dict) and labels.get(opt.get("id")) not in (None, opt.get("name")):
                    out.append(_finding(
                        "direction-names", "problem",
                        f"work/{folder.name}: {opt.get('id')} is {opt.get('name')!r} in the "
                        f"plan but {labels.get(opt.get('id'))!r} on the board",
                        "use the planned name everywhere; the client already heard it"))
        shown_labels = set(labels.values())
        for d in decisions:
            if not isinstance(d, dict) or d.get("round") != folder.name:
                continue
            if d.get("gate") != data.get("gate") or d.get("gate") not in ("directions", "logo"):
                continue
            unknown = [s for s in d.get("shown", []) if isinstance(s, str)
                       and s not in shown_labels and s not in labels]
            if unknown:
                out.append(_finding(
                    "direction-names", "warning",
                    f"the {d.get('gate')} decision for {folder.name} names options the "
                    "board does not show: " + ", ".join(unknown),
                    "record the decision with the names on the board"))
    return out


def _packages(ws: Path, st: dict) -> list[dict]:
    """After the kit, every package is made, declined or still being offered. At the handover
    an open one is a problem: a "stop here" that was never recorded comes back next time."""
    from . import kit
    locked = st.get("locks") if isinstance(st.get("locks"), dict) else {}
    if not all(part in locked for part in kit.LOCK_PARTS):
        return []
    remaining = [p["id"] for p in packages.entries(ws)
                 if p.get("state", {}).get("status") not in ("done", "skipped")]
    if not remaining:
        return []
    at_end = st.get("step") == "handover" or st.get("open_question") == journey.HANDOVER_QUESTION
    return [_finding("open-packages", "problem" if at_end else "warning",
                     "these packages are neither made nor declined: " + ", ".join(remaining),
                     "if the client said stop, run vst.py package stop --said \"<their "
                     "words>\"; otherwise ask about the next one")]


def audit(ws: Path) -> dict:
    ws = Path(ws)
    st = state.load_state(ws)
    findings = (_nested(ws) + _work_folders(ws) + _hand_made_samples(ws) + _names(ws)
                + _packages(ws, st))
    for rid in state.rounds_missing_critique(ws):
        findings.append(_finding("missing-critique", "warning",
                                 f"work/{rid} has no critique",
                                 f"run vst.py review {rid}, then vst.py critique {rid}"))
    for violation in locks.check_locks(ws):
        findings.append(_finding("locked-part-changed", "problem", violation,
                                 "undo the change, or unlock the part only if the client "
                                 "asked for it"))
    problems = sum(1 for f in findings if f["level"] == "problem")
    warnings = len(findings) - problems
    if not findings:
        tell = "The workspace is tidy: nothing to fix before the handover."
    else:
        tell = (f"I found {problems} problem{'s' * (problems != 1)} and {warnings} "
                f"warning{'s' * (warnings != 1)} in the workspace; I'll fix them before the "
                "handover.")
    return {"findings": findings, "problems": problems, "warnings": warnings,
            "tell_client": tell}

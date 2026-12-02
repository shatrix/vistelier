"""Studio state (studio.json), the decisions record and the journal."""
import datetime
import json
import os
import tempfile
from pathlib import Path

from .cli_util import UserError, read_json
from .workspace import MARKER

STEPS = ("hello", "discovery", "taste", "brief", "directions", "logo", "system",
         "packages", "handover")
MODES = ("quick", "full")
GATES = ("taste", "brief", "directions", "logo", "system")
CRITIQUE_GATES = ("directions", "logo", "system", "packages")
DECISIONS = Path("records") / "decisions.json"
JOURNAL = Path("records") / "journal.md"


def round_requires_critique(gate) -> bool:
    """Only client-facing creative rounds need a critique; taste tiles do not."""
    return gate in CRITIQUE_GATES


def check_round_id(round_id) -> None:
    """The one check every round id goes through: a plain folder name under work/."""
    if (not isinstance(round_id, str) or not round_id or round_id.startswith(".")
            or any(c in round_id for c in ("/", "\\", "\0"))):
        raise UserError(f"{round_id!r} is not a round id, such as logo-r01")


def _dump(data) -> str:
    return json.dumps(data, sort_keys=True, indent=2, ensure_ascii=False) + "\n"


def _write_atomic(path: Path, text: str) -> None:
    """Write a temporary file next to the target, then replace the target."""
    try:
        mode = path.stat().st_mode & 0o7777
    except FileNotFoundError:
        umask = os.umask(0)
        os.umask(umask)
        mode = 0o644 & ~umask
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    try:
        os.chmod(tmp, mode)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def write_record(path: Path, data) -> None:
    """Write a JSON record file in the workspace's standard format."""
    _write_atomic(Path(path), _dump(data))


def load_state(ws: Path) -> dict:
    path = Path(ws) / MARKER
    state = read_json(path)
    if not isinstance(state, dict):
        raise UserError(f"{path}: must be a JSON object")
    for key in ("gates", "locks"):
        if not isinstance(state.get(key, {}), dict):
            raise UserError(f"{path}: {key} must be an object")
    if "product_changes" in state and not isinstance(state["product_changes"], list):
        raise UserError(f"{path}: product_changes must be a list")
    if "packages" in state and not isinstance(state["packages"], list):
        raise UserError(f"{path}: packages must be a list")
    return state


def save_state(ws: Path, state: dict) -> None:
    _write_atomic(Path(ws) / MARKER, _dump(state))


def get_mode(state: dict) -> str:
    """The studio mode; a missing or invalid key reads as quick."""
    mode = state.get("mode")
    return mode if mode in MODES else "quick"


def _check_mode(mode: str) -> None:
    if mode not in MODES:
        raise UserError(f"{mode!r} is not a mode; choose one of: " + ", ".join(MODES))


def set_mode(ws: Path, mode: str) -> dict:
    _check_mode(mode)
    state = load_state(ws)
    state["mode"] = mode
    save_state(ws, state)
    return state


def set_step(ws: Path, step: str, open_question: str | None = None,
             round: str | None = None, mode: str | None = None) -> dict:
    if step not in STEPS:
        raise UserError(f"{step!r} is not a step; choose one of: " + ", ".join(STEPS))
    if mode is not None:
        _check_mode(mode)
    if round:
        check_round_id(round)
    state = load_state(ws)
    if state.get("step") != step:
        state["round"] = None  # a round belongs to the step it was made for
    state["step"] = step
    if mode is not None:
        state["mode"] = mode
    state["open_question"] = open_question or None
    if round is not None:
        state["round"] = round or None
    save_state(ws, state)
    return state


def _load_decisions(ws: Path) -> list:
    path = Path(ws) / DECISIONS
    decisions = read_json(path)
    if not isinstance(decisions, list):
        raise UserError(f"{path}: must be a JSON list")
    return decisions


def _journal_with(ws: Path, entry: str) -> str:
    path = Path(ws) / JOURNAL
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        text = "# Journal\n"
    except (UnicodeDecodeError, OSError):
        raise UserError(f"{path}: cannot be read as text") from None
    title, _, rest = text.partition("\n")
    if not title.startswith("# "):
        title, rest = "# Journal", text
    return f"{title}\n\n{entry}\n{rest.lstrip(chr(10))}"


def record_decision(ws: Path, gate: str, shown: list[str], said: str, chosen: str,
                    why: str, rejected: list[dict],
                    round_id: str | None = None) -> dict:
    if gate not in STEPS:
        raise UserError(f"{gate!r} is not a gate or step; choose one of: " + ", ".join(STEPS))
    if not isinstance(rejected, list) or not all(isinstance(r, dict) for r in rejected):
        raise UserError("rejected must be a list of objects")
    # Read and check everything first, so a broken file stops us before any write.
    state = load_state(ws)
    decisions = _load_decisions(ws)
    date = datetime.date.today().isoformat()
    decision = {"date": date, "gate": gate, "round": round_id or state.get("round"),
                "shown": list(shown), "said": said, "chosen": chosen, "why": why,
                "rejected": list(rejected)}
    lines = [f"## {date} · {gate}: {chosen}", ""]
    if said:
        lines += [f"The client said: {said}", ""]
    lines += [f"Why: {why}", ""]
    journal = _journal_with(ws, "\n".join(lines))
    decisions.append(decision)
    _write_atomic(Path(ws) / DECISIONS, _dump(decisions))
    _write_atomic(Path(ws) / JOURNAL, journal)
    state["open_question"] = None  # the decision answers it
    if gate in GATES:
        state.setdefault("gates", {})[gate] = {"date": date, "chosen": chosen}
    save_state(ws, state)
    return decision


def resume_point(state: dict) -> str:
    parts = [f"step {state.get('step')}"]
    if state.get("round"):
        parts.append(f"round {state['round']}")
    if state.get("open_question"):
        parts.append(f"waiting for: {state['open_question']}")
    return ", ".join(parts)


def critique_verdict(ws: Path, round_id: str) -> str | None:
    """"ready" or "fix" from the first line of the round's critique.md; None without one."""
    try:
        text = (Path(ws) / "work" / round_id / "critique.md").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    lines = text.lstrip("\ufeff").splitlines()
    first = lines[0].strip() if lines else ""
    return {"Verdict: ready": "ready", "Verdict: fix": "fix"}.get(first)


def has_critique(ws: Path, round_id: str) -> bool:
    """True when the round's critique.md starts with 'Verdict: ready' or 'Verdict: fix'."""
    return critique_verdict(ws, round_id) is not None


def rounds_missing_critique(ws: Path) -> list[str]:
    """Sorted round ids that need a critique and do not have a valid one."""
    work = Path(ws) / "work"
    if not work.is_dir():
        return []
    missing = []
    for folder in work.iterdir():
        path = folder / "round.json"
        if not path.is_file():
            continue
        try:
            data = read_json(path)
        except UserError:
            missing.append(folder.name)
            continue
        gate = data.get("gate") if isinstance(data, dict) else None
        if round_requires_critique(gate) and not has_critique(ws, folder.name):
            missing.append(folder.name)
    return sorted(missing)

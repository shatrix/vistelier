"""`start`: studio step 0 in one command."""
from pathlib import Path

from . import board, env, scan, services, state, workspace
from . import journey
from .cli_util import UserError


def start(project_root: Path, folder: str | None = None, open_board: bool = False,
          mode: str | None = None) -> dict:
    if mode is not None and mode not in state.MODES:
        raise UserError(f"{mode!r} is not a mode; choose one of: " + ", ".join(state.MODES))
    project_root = Path(project_root)
    if not project_root.is_dir():
        raise UserError(f"{project_root}: not a folder")
    ws = workspace.find_workspace(project_root)
    new = ws is None
    warnings: list[str] = []
    if not new and folder and ws.name != folder:
        warnings.append(f"The existing workspace {ws.name} was used; the folder {folder} was ignored.")
    if new:
        # scan first, so the new workspace is not part of the scan and gets the project name
        found = scan.scan_project(project_root, set())
        ws = workspace.init_workspace(project_root, folder, found["name"])
    found = scan.scan_project(project_root, {ws})
    environment = env.environment(env.load_routing())
    state.write_record(ws / "records" / "project.json", found)
    state.write_record(ws / "records" / "environment.json", environment)
    current = state.load_state(ws)
    if mode is not None or new:
        current = state.set_mode(ws, mode or "quick")
    if current.get("step") == "hello":
        current = state.set_step(ws, "discovery", round="")
    path, board_warnings = board.build_board(ws)
    warnings += board_warnings
    manifest = services.load_services()
    type_id = found["type_guess"] if isinstance(found.get("type_guess"), str) else "unknown"
    offering = services.for_type(manifest, type_id)
    type_label = board.TYPE_LABELS.get(type_id, "Not sure yet")
    intro = services.build_intro(found["name"], type_label, offering["now"],
                                 manifest["not_yet_summary"], offering["packages"],
                                 state.get_mode(current))
    tell_client, next_action = journey.for_step(current.get("step") or "discovery",
                                               current.get("round"),
                                               current.get("open_question"),
                                               state.get_mode(current),
                                               bool(current.get("locks")))
    result = {
        "workspace": str(ws), "new": new, "step": current.get("step"),
        "mode": state.get_mode(current),
        "resume": state.resume_point(current),
        "project": {"name": found["name"], "type_guess": found["type_guess"],
                    "existing_art": found["existing_art"]},
        "missing_capabilities": environment["missing_capabilities"],
        "install_offers": environment["install_offers"],
        "install_commands": environment["install_commands"],
        "intro": intro,
        "services": {"now": offering["now"], "next": offering["next"],
                     "packages": offering["packages"],
                     "not_yet": manifest["not_yet_summary"]},
        "tell_client": tell_client,
        "next": next_action,
        "board": str(path),
    }
    if result["step"] == "discovery" and not current.get("open_question"):
        # The intro already ends with the first question: say it once, then wait.
        result["tell_client"] = intro
        result["next"] = {"action": "wait",
                          "then_ask": list(journey.DISCOVERY_QUESTIONS[1:])}
    if warnings:
        result["warnings"] = warnings
    if open_board:
        result["opened"] = board.open_board(path)
    return result

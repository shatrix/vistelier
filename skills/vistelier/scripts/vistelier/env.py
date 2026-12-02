"""Find the tools on this machine and route each capability to the first one that is installed."""
import json
import os
import shutil
import signal
import subprocess
import tempfile
from pathlib import Path

from .cli_util import UserError

ROUTING_FILE = Path(__file__).resolve().parents[2] / "references" / "tools" / "routing.json"
VERSION_TIMEOUT = 5
MAX_OUTPUT = 4096  # only this much of a version command's output is read


def load_routing() -> dict:
    routing = json.loads(ROUTING_FILE.read_text(encoding="utf-8"))
    for tool_id, tool in routing["tools"].items():
        commands = tool.get("install")
        if not (isinstance(commands, list) and commands
                and all(isinstance(c, str) and c.strip() for c in commands)):
            raise UserError(f"routing.json: the tool {tool_id} needs an install list of command strings")
    return routing


def _first_line(text: str) -> str | None:
    for line in text.splitlines():
        if line.strip():
            return line.strip()
    return None


def _version(executable: str, args: list[str]) -> str | None:
    """First line of the version command's stdout (stderr only if stdout is empty).

    Output goes to temporary files and only its first 4 KB is read. None if the command
    fails, takes over 5 s or prints nothing."""
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        try:
            proc = subprocess.Popen([executable, *args], stdin=subprocess.DEVNULL,
                                    stdout=out, stderr=err, start_new_session=True)
        except OSError:
            return None
        try:
            proc.wait(timeout=VERSION_TIMEOUT)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)  # the tool and anything it started
            except OSError:
                proc.kill()
            proc.wait()
            return None
        if proc.returncode != 0:
            return None
        texts = []
        for f in (out, err):
            f.seek(0)
            texts.append(f.read(MAX_OUTPUT).decode("utf-8", errors="replace"))
    return _first_line(texts[0]) or _first_line(texts[1])


def detect_tools(routing: dict, path: str | None = None) -> dict[str, dict]:
    found = {}
    for tool_id, tool in routing["tools"].items():
        command = tool["command"]
        executable = shutil.which(command, path=path)
        found[tool_id] = {
            "command": command,
            "found": executable is not None,
            "version": _version(executable, tool["version_args"]) if executable else None,
        }
    return found


def route(routing: dict, detected: dict, capability: str) -> str | None:
    for tool_id in routing["capabilities"].get(capability, []):
        if detected.get(tool_id, {}).get("found"):
            return tool_id
    return None


def environment(routing: dict, path: str | None = None) -> dict:
    detected = detect_tools(routing, path)
    capabilities = {cap: route(routing, detected, cap) for cap in routing["capabilities"]}
    missing = sorted(c for c, t in capabilities.items() if t is None)
    offers = install_offers(routing, missing)
    commands = []  # each command once, in the order the sorted offers first need it
    for offer in offers:
        commands += [c for c in offer["install"] if c not in commands]
    return {"tools": detected, "capabilities": capabilities, "missing_capabilities": missing,
            "install_offers": offers, "install_commands": commands}


def install_offers(routing: dict, missing: list[str]) -> list[dict]:
    """For each missing capability: its first route's tool and the commands that install it.

    Vistelier never runs these; the agent shows them and runs them only after the client says yes."""
    offers = []
    for capability in sorted(missing):
        tool_id = routing["capabilities"][capability][0]
        offers.append({"capability": capability, "tool": tool_id,
                       "install": list(routing["tools"][tool_id]["install"])})
    return offers

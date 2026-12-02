"""CLI contract helpers: one JSON object on stdout, exit 0 or 1."""
import json
import sys
from pathlib import Path
from typing import Any, NoReturn


class UserError(Exception):
    """An expected, user-facing error. Its message is a plain sentence."""


def _print(obj: dict) -> None:
    sys.stdout.write(json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False) + "\n")


def emit(*, code: int = 0, **fields: Any) -> NoReturn:
    """Print {"ok": true, ...} and exit; a non-zero code is for reports that must stop a build."""
    _print({"ok": True, **fields})
    sys.exit(code)


def fail(message: str) -> NoReturn:
    _print({"ok": False, "error": message})
    sys.exit(1)


def read_json(path: Path) -> Any:
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise UserError(f"{path}: not found") from None
    except UnicodeDecodeError:
        raise UserError(f"{path}: not valid UTF-8 text") from None
    except OSError as e:
        raise UserError(f"{path}: cannot be read ({e.strerror})") from None
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise UserError(f"{path}: invalid JSON at line {e.lineno}: {e.msg}") from None

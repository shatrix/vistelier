"""Test helpers: sys.path setup, temp dirs and a CLI runner."""
import json
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "vistelier" / "scripts"
VST = SCRIPTS / "vst.py"

if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


def temp_dir() -> tempfile.TemporaryDirectory:
    return tempfile.TemporaryDirectory(prefix="vst test ü ")


def run_cli(*args: str, cwd: Path) -> tuple[int, dict]:
    """Run vst.py with args in cwd; return (exit code, parsed stdout JSON)."""
    proc = subprocess.run(
        [sys.executable, str(VST), *args],
        cwd=str(cwd), capture_output=True, text=True, encoding="utf-8",
    )
    try:
        return proc.returncode, json.loads(proc.stdout)
    except json.JSONDecodeError:
        raise AssertionError(
            f"vst.py {' '.join(args)}: stdout is not JSON "
            f"(exit code {proc.returncode}); stdout: {proc.stdout!r}; stderr: {proc.stderr!r}"
        ) from None


def write_png(path: Path, width: int, height: int, rgb: tuple = (34, 85, 170)) -> None:
    """Write a small solid-colour PNG, for fixtures and a browser stub."""
    def chunk(kind: bytes, data: bytes) -> bytes:
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    row = bytes(rgb) * width
    raw = b"".join(b"\x00" + row for _ in range(height))
    data = (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw))
            + chunk(b"IEND", b""))
    Path(path).write_bytes(data)

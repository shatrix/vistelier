"""Find and initialise the Vistelier workspace (brand/ or vistelier/)."""
import datetime
from pathlib import Path

from .cli_util import UserError, read_json

WORKSPACE_DIRS = (
    "kit/logo", "kit/icons", "kit/colors", "kit/type", "kit/guidelines", "kit/tokens",
    "deliveries", "sources", "work", "board", "build", "records/references", "retired",
)
CANDIDATE_FOLDERS = ("brand", "vistelier")
TEMPLATES = Path(__file__).resolve().parent.parent.parent / "assets" / "workspace"
MARKER = Path("records") / "studio.json"


class WorkspaceConflict(UserError):
    """The target folder exists but was not made by Vistelier."""


def _is_ours(folder: Path) -> bool:
    marker = folder / MARKER
    if not marker.is_file():
        return False
    data = read_json(marker)  # a broken marker is reported by file and line
    return isinstance(data, dict) and data.get("tool") == "vistelier"


def find_workspace(project_root: Path) -> Path | None:
    for name in CANDIDATE_FOLDERS:
        folder = Path(project_root) / name
        if _is_ours(folder):
            return folder
    return None


def init_workspace(project_root: Path, folder: str | None = None, project_name: str = "") -> Path:
    """Create the workspace tree and copy templates; existing files are never overwritten."""
    return _init(Path(project_root), folder, project_name)[0]


def _init(project_root: Path, folder: str | None, project_name: str) -> tuple[Path, list[str]]:
    if folder is not None and (
            folder in ("", ".", "..") or "/" in folder or "\\" in folder
            or Path(folder).is_absolute()):
        raise UserError("folder must be a plain folder name, like brand or vistelier")
    if folder is None:
        existing = find_workspace(project_root)
        folder = existing.name if existing else "brand"
    ws = project_root / folder
    if ws.exists() and not _is_ours(ws):
        raise WorkspaceConflict(
            f"{folder}/ already exists and was not made by Vistelier; "
            "run again with --folder vistelier")
    today = datetime.date.today().isoformat()
    name = project_name or project_root.resolve().name
    created: list[str] = []
    # The marker goes first, so an interrupted init still leaves a folder we recognise.
    templates = sorted(TEMPLATES.rglob("*"), key=lambda p: p.relative_to(TEMPLATES) != MARKER)
    for src in templates:
        if not src.is_file():
            continue
        rel = src.relative_to(TEMPLATES)
        dest = ws / rel
        if dest.exists():
            continue
        text = src.read_text(encoding="utf-8")
        text = text.replace("{{PROJECT_NAME}}", name).replace("{{DATE}}", today)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8")
        created.append(rel.as_posix())
    for d in WORKSPACE_DIRS:
        target = ws / d
        if not target.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            created.append(d + "/")
    return ws, sorted(created)


def init_with_report(project_root: Path, folder: str | None = None,
                     project_name: str = "") -> tuple[Path, list[str]]:
    """Like init_workspace, also returning the relative paths created this run."""
    return _init(Path(project_root), folder, project_name)


def out_path(ws: Path, value: str) -> Path:
    """The file a command-line output path means. A relative path is read from the workspace,
    except one that starts with the workspace's own folder name (brand/work/a.png), which is
    read from the project root, so it never becomes brand/brand/work/a.png. Absolute paths are
    kept. The caller still checks that the result is inside the workspace."""
    given = Path(value)
    if given.is_absolute():
        return given
    if len(given.parts) > 1 and given.parts[0] == Path(ws).name:
        return Path(ws).parent / given
    return Path(ws) / given


def in_path(ws: Path, value: str, cwd: Path | None = None) -> Path:
    """The existing file a command-line input path means: from the current folder, the project
    root or the workspace, the first that exists. A name found nowhere is read as an output
    path, so the error names the place a model most likely meant."""
    given = Path(value)
    if given.is_absolute():
        return given
    here = Path(cwd) if cwd is not None else Path.cwd()
    for base in (here, Path(ws).parent, Path(ws)):
        if (base / given).exists():
            return base / given
    return out_path(ws, value)

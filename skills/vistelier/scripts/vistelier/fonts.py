"""Font catalogue: find families and fetch them with checked, all-or-nothing downloads."""
import datetime
import hashlib
import re
import shutil
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .brandfile import FONT_ROLES, load_brand
from .cli_util import UserError, read_json
from .state import _write_atomic, load_state, write_record

CATALOGUE = Path(__file__).resolve().parent.parent.parent / "references" / "library" / "fonts.json"
DEFAULT_PREFIX = "https://raw.githubusercontent.com/google/fonts/"
GENRES = ("sans", "serif", "display", "script", "mono", "kufi", "naskh", "ruqaa")
TIMEOUT = 30
MAX_BYTES = 20 * 1024 * 1024
LICENCE = "OFL-1.1"
LICENCES_FILE = Path("records") / "assets-licences.md"
_SLUG = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_SHA = re.compile(r"^[0-9a-f]{64}$")


def _bad(path: Path, why: str) -> UserError:
    return UserError(f"{path}: {why}")


def _check_file(path: Path, where: str, spec, need_path: bool) -> None:
    if not isinstance(spec, dict):
        raise _bad(path, f"{where} must be an object")
    keys = ("path", "url", "sha256", "bytes") if need_path else ("url", "sha256", "bytes")
    for key in keys:
        if key not in spec:
            raise _bad(path, f"{where}.{key} is missing")
    if need_path:
        name = spec["path"]
        if (not isinstance(name, str) or not Path(name).name or Path(name).name == "OFL.txt"
                or "\0" in name or "\\" in name or name.startswith("/")
                or ".." in name.split("/")):
            raise _bad(path, f"{where}.path must be a plain relative file path")
    if not isinstance(spec["url"], str) or not spec["url"]:
        raise _bad(path, f"{where}.url must be text")
    if not isinstance(spec["sha256"], str) or not _SHA.match(spec["sha256"]):
        raise _bad(path, f"{where}.sha256 must be 64 lower-case hex characters")
    size = spec["bytes"]
    if not isinstance(size, int) or isinstance(size, bool) or size < 0:
        raise _bad(path, f"{where}.bytes must be a whole number")


def load_catalogue(path: Path | None = None) -> dict:
    path = Path(path) if path is not None else CATALOGUE
    data = read_json(path)
    if not isinstance(data, dict):
        raise _bad(path, "must be a JSON object")
    for key in ("source", "commit"):
        if not isinstance(data.get(key), str):
            raise _bad(path, f"{key} must be text")
    families = data.get("families")
    if not isinstance(families, list):
        raise _bad(path, "families must be a list")
    seen = set()
    for i, fam in enumerate(families):
        where = f"families[{i}]"
        if not isinstance(fam, dict):
            raise _bad(path, f"{where} must be an object")
        slug = fam.get("slug")
        if not isinstance(slug, str) or not _SLUG.match(slug):
            raise _bad(path, f"{where}.slug must be lower-case letters, digits and hyphens")
        if slug in seen:
            raise _bad(path, f"{where}.slug {slug!r} is listed twice")
        seen.add(slug)
        for key in ("family", "character", "licence"):
            if not isinstance(fam.get(key), str):
                raise _bad(path, f"{where}.{key} must be text")
        for key in ("scripts", "uses", "pairs"):
            v = fam.get(key)
            if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
                raise _bad(path, f"{where}.{key} must be a list of text")
        if fam.get("genre") not in GENRES:
            raise _bad(path, f"{where}.genre must be one of: " + ", ".join(GENRES))
        files = fam.get("files")
        if not isinstance(files, list) or not files:
            raise _bad(path, f"{where}.files must be a list with at least one file")
        for j, spec in enumerate(files):
            _check_file(path, f"{where}.files[{j}]", spec, True)
        _check_file(path, f"{where}.licence_file", fam.get("licence_file"), False)
        weights = fam.get("weights", [400])
        if not isinstance(weights, list) or not all(
                isinstance(w, int) and not isinstance(w, bool) for w in weights):
            raise _bad(path, f"{where}.weights must be a list of whole numbers")
    return data


def find(catalogue: dict, script: str | None = None, genre: str | None = None) -> list[dict]:
    """Summaries (no download details) of the families that match, sorted by slug."""
    out = []
    for fam in catalogue["families"]:
        if script is not None and script not in fam["scripts"]:
            continue
        if genre is not None and fam["genre"] != genre:
            continue
        summary = {k: fam[k] for k in ("slug", "family", "scripts", "genre", "character",
                                       "uses", "pairs", "licence")}
        summary["bytes"] = _total_bytes(fam)
        out.append(summary)
    return sorted(out, key=lambda f: f["slug"])


def _total_bytes(fam: dict) -> int:
    """The download size: every font file and the licence."""
    return sum(f["bytes"] for f in fam["files"]) + fam["licence_file"]["bytes"]


def size_text(n: int) -> str:
    """A download size in plain words: KB below 0.1 MB, else MB with one decimal."""
    if n < 100_000:
        return f"{max(1, round(n / 1000))} KB"
    return f"{n / 1_000_000:.1f} MB"


def _source(url: str) -> str:
    """Where the files come from, in a form the client recognises."""
    parts = urllib.parse.urlsplit(url)
    path = [p for p in parts.path.split("/") if p]
    if parts.netloc == "raw.githubusercontent.com" and len(path) >= 2:
        return f"github.com/{path[0]}/{path[1]}"
    return parts.netloc or parts.scheme


def _url_ok(url: str, prefix: str) -> bool:
    """Inside the allowed address, and no dot-segments that a server could resolve outside it."""
    if not url.startswith(prefix):
        return False
    segments = urllib.parse.unquote(urllib.parse.urlsplit(url).path).split("/")
    return ".." not in segments


class _Guard(urllib.request.HTTPRedirectHandler):
    """Follow redirects only to addresses inside the allowed prefix."""

    def __init__(self, prefix: str):
        self.prefix = prefix

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _url_ok(newurl, self.prefix):
            raise UserError(f"{req.full_url}: redirected outside {self.prefix}; not downloaded")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _download(url: str, name: str, prefix: str = DEFAULT_PREFIX) -> bytes:
    opener = urllib.request.build_opener(_Guard(prefix))
    try:
        with opener.open(url, timeout=TIMEOUT) as resp:
            data = resp.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as e:
        raise UserError(f"{name}: download failed (HTTP {e.code})") from None
    except UserError as e:
        raise UserError(f"{name}: {e}") from None
    except (urllib.error.URLError, OSError, ValueError) as e:
        reason = getattr(e, "reason", None) or getattr(e, "strerror", None) or e
        raise UserError(f"{name}: download failed ({reason})") from None
    if len(data) > MAX_BYTES:
        raise UserError(f"{name}: larger than the 20 MB limit")
    return data


def _verify(data: bytes, spec: dict, name: str) -> None:
    if len(data) != spec["bytes"]:
        raise UserError(f"{name}: expected {spec['bytes']} bytes, got {len(data)}")
    if hashlib.sha256(data).hexdigest() != spec["sha256"]:
        raise UserError(f"{name}: checksum does not match the catalogue")


def _targets(fam: dict) -> list[tuple[str, dict]]:
    """(file name inside kit/type/<slug>/, catalogue entry) for the fonts and the licence."""
    return [(Path(f["path"]).name, f) for f in fam["files"]] + [("OFL.txt", fam["licence_file"])]


def _present(folder: Path, targets) -> bool:
    if not folder.is_dir():
        return False
    for name, spec in targets:
        path = folder / name
        try:
            data = path.read_bytes()
        except OSError:
            return False
        if len(data) != spec["bytes"] or hashlib.sha256(data).hexdigest() != spec["sha256"]:
            return False
    return True


def _check_unlocked(ws: Path) -> None:
    if "typography" in load_state(ws).get("locks", {}):
        raise UserError("typography is locked; run: vst.py unlock typography, "
                        "then set the font role")


def _plan_role(ws: Path, fam: dict, slug: str, role: str, names: list[str]) -> dict:
    """The new brand.json content; raises before anything is written."""
    path = ws / "brand.json"
    brand = load_brand(path)
    typo = brand.get("typography", {})
    if not isinstance(typo, dict) or not isinstance(typo.get("families", []), list):
        raise UserError(f"{path}: typography must be an object with a families list")
    kept = [f for f in typo.get("families", [])
            if not (isinstance(f, dict) and f.get("role") == role)]
    kept.append({"family": fam["family"], "role": role, "weights": fam.get("weights", [400]),
                 "licence": LICENCE, "files": [f"kit/type/{slug}/{n}" for n in names]})
    typo["families"] = kept
    brand["typography"] = typo
    return brand


def _plan_log(ws: Path, fam: dict, slug: str) -> str | None:
    """The new assets-licences.md text, or None when the slug is already listed."""
    path = ws / LICENCES_FILE
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        text = ("# Assets and licences\n\n| Asset | Source | Licence | Date added |\n"
                "| --- | --- | --- | --- |\n")
    except (UnicodeDecodeError, OSError):
        raise UserError(f"{path}: cannot be read as text") from None
    marker = f"kit/type/{slug}/"
    if marker in text:
        return None
    if not text.endswith("\n"):
        text += "\n"
    return (text + f"| {fam['family']} ({marker}) | {fam['files'][0]['url'].rsplit('/', 1)[0]}/ "
            f"| {LICENCE} | {datetime.date.today().isoformat()} |\n")


def fetch(ws: Path, slug: str, yes: bool, role: str | None = None,
          catalogue: dict | None = None, allowed_prefix: str = DEFAULT_PREFIX) -> dict:
    ws = Path(ws)
    if role is not None and role not in FONT_ROLES:
        raise UserError(f"{role!r} is not a font role; choose one of: " + ", ".join(FONT_ROLES))
    catalogue = catalogue if catalogue is not None else load_catalogue()
    fam = next((f for f in catalogue["families"] if f["slug"] == slug), None)
    if fam is None:
        raise UserError(f"{slug!r} is not in the font catalogue; run: vst.py fonts find")
    if not yes:
        names = [n for n, _ in _targets(fam)]
        raise UserError(f"fetching fonts downloads files. Ask the client first: {fam['family']}, "
                        f"{len(names)} files ({', '.join(names)}), "
                        f"{size_text(_total_bytes(fam))} from {_source(fam['files'][0]['url'])}, "
                        f"free under the {LICENCE}; then pass --yes")
    if role is not None:
        _check_unlocked(ws)
    targets = _targets(fam)
    names = [n for n, _ in targets]
    if len(set(names)) != len(names):
        raise UserError(f"{slug}: the catalogue lists two files with the same name")
    for name, spec in targets:
        if not _url_ok(spec["url"], allowed_prefix):
            raise UserError(f"{name}: the address is outside {allowed_prefix}; not downloaded")
    # Read and check everything that will be written before downloading anything.
    new_brand = _plan_role(ws, fam, slug, role, [n for n in names if n != "OFL.txt"]) \
        if role is not None else None
    new_log = _plan_log(ws, fam, slug)
    type_dir = ws / "kit" / "type"
    final = type_dir / slug
    already = _present(final, targets)
    created = False
    if not already:
        if final.exists():
            raise UserError(f"kit/type/{slug}/ exists but does not match the catalogue; "
                            "move it away, then fetch again")
        type_dir.mkdir(parents=True, exist_ok=True)
        tmp = type_dir / f".fetch-{slug}-tmp"
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir()
        try:
            for name, spec in targets:
                data = _download(spec["url"], name, allowed_prefix)
                _verify(data, spec, name)
                (tmp / name).write_bytes(data)
            tmp.rename(final)
            created = True
        except BaseException:
            shutil.rmtree(tmp, ignore_errors=True)
            raise
    try:
        if new_log is not None:
            (ws / LICENCES_FILE).parent.mkdir(parents=True, exist_ok=True)
            _write_atomic(ws / LICENCES_FILE, new_log)
        if new_brand is not None:
            write_record(ws / "brand.json", new_brand)
    except BaseException:
        if created:
            shutil.rmtree(final, ignore_errors=True)
        raise
    return {"slug": slug, "family": fam["family"], "already": already,
            "folder": f"kit/type/{slug}", "files": names, "role": role,
            "licence_logged": new_log is not None}

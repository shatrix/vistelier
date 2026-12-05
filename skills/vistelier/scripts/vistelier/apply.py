"""Apply prepared brand files to the product, with a plan, diff, backup and undo."""
import datetime
import difflib
import hashlib
import json
import shutil
from pathlib import Path

from . import board, kit, state
from .cli_util import UserError, read_json

PLAN = "apply.plan.json"
DIFF = "apply.diff"
BACKUP = "apply-backup"
BACKUP_MANIFEST = "apply.backup.json"
LOCKFILES = frozenset(("package-lock.json", "yarn.lock", "pnpm-lock.yaml", "Cargo.lock",
                       "poetry.lock", "Gemfile.lock", "composer.lock"))
BLOCKED = frozenset((".git", "node_modules", "dist", "build", ".ssh"))
SECRETS = frozenset((".npmrc", ".pypirc", ".netrc", ".htpasswd", "credentials.json",
                     "secrets.json"))
SECRET_SUFFIXES = (".pem", ".key", ".p12", ".pfx", ".keystore", ".jks")
BINARY = frozenset((".png", ".ico", ".icns", ".woff", ".woff2", ".ttf", ".otf"))
# App icons often live in a build folder even though they are source files, not build output.
# Allow only the conventional icon locations; everything else under build/ stays protected.
ICON_DIRS = (("build", "icons"), ("src-tauri", "icons"))
ICON_FILES = frozenset(("build/icon.png", "build/icon.ico", "build/icon.icns",
                        "build/icon.svg"))


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _is_icon_source(rel: Path) -> bool:
    if rel.as_posix() in ICON_FILES:
        return True
    return any(rel.parts[:len(prefix)] == prefix for prefix in ICON_DIRS)


def _target(ws: Path, value: str) -> tuple[Path, str]:
    project = Path(ws).parent.resolve()
    given = Path(value)
    path = given if given.is_absolute() else project / given
    real = path.resolve()
    if not real.is_relative_to(project) or real.is_relative_to(Path(ws).resolve()):
        raise UserError(f"{value}: target must be inside the project, outside the workspace")
    rel = real.relative_to(project)
    name = rel.name.lower()
    blocked = any(p in BLOCKED for p in rel.parts)
    if (blocked and not _is_icon_source(rel)) or rel.name in LOCKFILES \
            or name.startswith(".env") or name in SECRETS or name.startswith("id_rsa") \
            or name.startswith("id_ed25519") or name.endswith(SECRET_SUFFIXES):
        raise UserError(f"{value}: target is a protected file")
    if path.is_symlink():
        raise UserError(f"{value}: is a symlink, not written")
    if path.exists() and not path.is_file():
        raise UserError(f"{value}: is not a regular file")
    return path, rel.as_posix()


def _source(ws: Path, value: str) -> tuple[Path, str]:
    root = Path(ws).resolve()
    given = Path(value)
    candidates = [given] if given.is_absolute() else [root / given, root.parent / given]
    for path in candidates:
        if not (path.exists() or path.is_symlink()):
            continue
        real = path.resolve()
        if not real.is_relative_to(root):
            raise UserError(f"{value}: source must be inside the workspace")
        if not real.is_file() or path.is_symlink():
            raise UserError(f"{value}: source must be a regular file")
        if real.stat().st_size > 20 * 1024 * 1024:
            raise UserError(f"{value}: source is larger than 20 MB")
        return real, real.relative_to(root).as_posix()
    raise UserError(f"{value}: source not found")


def _live_apply(ws: Path, round_id: str) -> bool:
    """True when this round was applied and not undone: its backup holds the originals."""
    path = board.round_folder(ws, round_id) / BACKUP_MANIFEST
    if not path.is_file():
        return False
    data = read_json(path)
    return not (isinstance(data, dict) and data.get("undone"))


def _plan_path(ws: Path, round_id: str) -> Path:
    return board.round_folder(ws, round_id) / PLAN


def load_plan(ws: Path, round_id: str) -> dict | None:
    path = _plan_path(ws, round_id)
    if not path.is_file():
        return None
    data = read_json(path)
    if not isinstance(data, dict) or not isinstance(data.get("entries"), list) \
            or not isinstance(data.get("hash"), str):
        raise UserError(f"{path}: not a valid apply plan")
    return {"path": path.relative_to(ws).as_posix(), "data": data}


def _entries_hash(entries: list[dict]) -> str:
    clean = [{k: e[k] for k in ("target", "source", "before", "after", "kind")}
             for e in sorted(entries, key=lambda x: x["target"])]
    return _sha(json.dumps(clean, sort_keys=True, separators=(",", ":")).encode("utf-8"))


def plan(ws: Path, round_id: str, pairs: list[str]) -> dict:
    ws = Path(ws)
    folder = board.round_folder(ws, round_id)
    if not pairs:
        raise UserError("give at least one --file TARGET=SOURCE")
    if _live_apply(ws, round_id):
        raise UserError(f"round {round_id} is already applied; undo it first, or start a new "
                        "round for further changes so the first backup is kept")
    entries = []
    diffs = []
    binaries = []
    seen = set()
    for pair in pairs:
        target_arg, sep, source_arg = pair.partition("=")
        if not sep or not target_arg or not source_arg:
            raise UserError("--file must look like TARGET=SOURCE")
        target, target_rel = _target(ws, target_arg)
        source, source_rel = _source(ws, source_arg)
        if target_rel in seen:
            raise UserError(f"{target_rel}: target is listed twice")
        seen.add(target_rel)
        before = target.read_bytes() if target.is_file() else None
        after = source.read_bytes()
        if before == after:
            raise UserError(f"{target_rel}: already matches {source_rel}")
        try:
            after_text = after.decode("utf-8")
        except UnicodeDecodeError:
            if source.suffix.lower() not in BINARY:
                raise UserError(f"{source_rel}: binary files must be a font or favicon image")
        try:
            before_text = before.decode("utf-8") if before is not None else ""
            after_text = after.decode("utf-8")
            text = True
        except UnicodeDecodeError:
            text = False
        kind = "text" if text else "binary"
        if text:
            diff = "".join(difflib.unified_diff(
                before_text.splitlines(keepends=True), after_text.splitlines(keepends=True),
                fromfile=f"a/{target_rel}", tofile=f"b/{target_rel}"))
            if diff:
                diffs.append(diff)
        else:
            binaries.append(target_rel)
        entries.append({"target": target_rel, "source": source_rel,
                        "before": _sha(before) if before is not None else None,
                        "after": _sha(after), "kind": kind})
    plan_data = {"schema": 1, "round": round_id, "entries": entries,
                 "hash": _entries_hash(entries)}
    folder.mkdir(parents=True, exist_ok=True)
    state._write_atomic(folder / PLAN, json.dumps(plan_data, sort_keys=True, indent=2) + "\n")
    diff_text = "\n".join(diffs)
    if binaries:
        diff_text += ("\n" if diff_text else "") + ("Binary files; see the plan hashes: "
                                                    + ", ".join(binaries) + "\n")
    state._write_atomic(folder / DIFF, diff_text or "No text changes; see the plan hashes.\n")
    from . import packages
    packages.set_status(ws, "apply-brand", "first-ready", round=round_id,
                        first_piece="diff preview",
                        files=[f"work/{round_id}/{PLAN}", f"work/{round_id}/{DIFF}"])
    changed = [e["target"] for e in entries if e["before"] is not None]
    added = [e["target"] for e in entries if e["before"] is None]
    noun = packages.product_noun(ws)
    return {"plan": f"work/{round_id}/{PLAN}", "diff": f"work/{round_id}/{DIFF}",
            "files": [e["target"] for e in entries],
            "changed": changed, "new": added, "summary": change_summary(changed, added),
            "entries": entries,
            "tell_client": f"The plan and diff are ready: {change_summary(changed, added)}. "
                           f"The {noun} is untouched until you say yes.",
            "next": {"action": "ask",
                     "prompt": f"Do you approve these exact {noun} files?",
                     "if_yes": f'vst.py apply run --round {round_id} --said "<their words>"',
                     "if_no": "vst.py package skip apply-brand",
                     "if_stop": packages.STOP_COMMAND}}


def change_summary(changed: list[str], added: list[str]) -> str:
    """"5 changed files and 6 new files": how a person counts a change, not one total."""
    def count(n: int, word: str) -> str:
        return f"{n} {word} file" + ("" if n == 1 else "s")
    parts = [count(len(changed), "changed")] if changed else []
    parts += [count(len(added), "new")] if added else []
    return " and ".join(parts) or "no files"


def _current(path: Path) -> bytes | None:
    return path.read_bytes() if path.is_file() else None


def run(ws: Path, round_id: str, said: str) -> dict:
    ws = Path(ws)
    words = kit.client_words(said)
    locked = state.load_state(ws).get("locks", {})
    missing = [p for p in kit.LOCK_PARTS if p not in locked]
    if missing:
        raise UserError("the brand kit is not approved yet; approve and lock the kit before "
                        "applying it to the product")
    if kit.approval_warning(words):
        raise UserError(f"{words!r} is not a clear yes to these exact files; show the client "
                        "the diff, ask, and quote their answer in --said")
    if _live_apply(ws, round_id):
        raise UserError(f"round {round_id} is already applied; undo it first, or start a new "
                        "round for further changes so the first backup is kept")
    loaded = load_plan(ws, round_id)
    if loaded is None:
        raise UserError("no apply plan; run vst.py apply plan first")
    from . import packages
    pkg_state = packages._state_entry(ws, "apply-brand") or {}
    if pkg_state.get("round") != round_id \
            or pkg_state.get("status") not in ("first-ready", "first-approved"):
        raise UserError("this plan has not been shown as the latest apply plan; run vst.py "
                        f"apply plan --round {round_id} again and show the diff")
    data = loaded["data"]
    entries = data["entries"]
    if _entries_hash(entries) != data.get("hash"):
        raise UserError("the apply plan has changed; run vst.py apply plan again")
    warnings: list[str] = []
    folder = board.round_folder(ws, round_id)
    backup_dir = folder / BACKUP
    if backup_dir.is_symlink():
        raise UserError("apply-backup is a link, not written")
    if backup_dir.exists() and not backup_dir.is_dir():
        raise UserError("apply-backup is not a folder, not written")
    prepared = []
    for entry in entries:
        target_path, target_rel = _target(ws, entry["target"])
        if target_rel != entry["target"]:
            raise UserError(f"{entry['target']}: target changed path")
        source_path, source_rel = _source(ws, entry["source"])
        if source_rel != entry["source"]:
            raise UserError(f"{entry['source']}: source changed path")
        before = _current(target_path)
        after = source_path.read_bytes()
        if (before is not None and _sha(before) != entry["before"]) \
                or (before is None and entry["before"] is not None) \
                or _sha(after) != entry["after"]:
            raise UserError(f"{entry['target']}: changed after the plan; make a new plan")
        prepared.append((entry, target_path, before, after))
    if backup_dir.exists():
        shutil.rmtree(backup_dir)
    backup_dir.mkdir(parents=True)
    backups = []
    for entry, target, before, after in prepared:
        if before is not None:
            backup = backup_dir / entry["target"]
            backup.parent.mkdir(parents=True, exist_ok=True)
            backup.write_bytes(before)
        backups.append({"target": entry["target"], "existed": before is not None,
                        "after": entry["after"]})
    manifest = {"schema": 1, "round": round_id, "entries": backups,
                "said": words, "date": datetime.date.today().isoformat()}
    state._write_atomic(folder / BACKUP_MANIFEST,
                        json.dumps(manifest, sort_keys=True, indent=2) + "\n")
    written = []
    try:
        for entry, target, before, after in prepared:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(after)
            written.append((entry, target))
    except BaseException:
        for entry, target in reversed(written):
            backup = backup_dir / entry["target"]
            if backup.is_file():
                target.write_bytes(backup.read_bytes())
            else:
                target.unlink(missing_ok=True)
        raise
    changes = state.load_state(ws)
    changes.setdefault("product_changes", []).append({
        "date": datetime.date.today().isoformat(), "round": round_id,
        "files": [e["target"] for e in entries], "said": words, "action": "apply"})
    state.save_state(ws, changes)
    from . import packages
    packages.set_status(ws, "apply-brand", "done", round=round_id,
                        first_piece="diff preview", approved=_today(),
                        files=[e["target"] for e in entries])
    state.record_decision(ws, "packages",
                          [f"work/{round_id}/{PLAN}", f"work/{round_id}/{DIFF}"], words,
                          "apply-brand",
                          "the client approved the exact files: "
                          + ", ".join(e["target"] for e in entries), [],
                          round_id=round_id)
    packages._refresh_board(ws)
    following = packages.next_after_kit(ws, lead="")
    tell = ("The approved brand files are applied. The backups and the record are in the "
            "workspace, and I can undo it at any time.")
    if following:
        tell += " " + following[0]
    return {"applied": [e["target"] for e in entries], "round": round_id,
            "backup": f"work/{round_id}/{BACKUP_MANIFEST}",
            "warnings": warnings,
            "tell_client": tell,
            "next": following[1] if following else
            {"action": "wait", "question": "Anything else before we finish?"}}


def undo(ws: Path, round_id: str, force: bool = False) -> dict:
    ws = Path(ws)
    folder = board.round_folder(ws, round_id)
    path = folder / BACKUP_MANIFEST
    manifest = read_json(path)
    if not isinstance(manifest, dict) or not isinstance(manifest.get("entries"), list):
        raise UserError(f"{path}: not a valid apply backup")
    if manifest.get("undone") and not force:
        raise UserError(f"round {round_id} was already undone")
    restores = []
    for entry in manifest["entries"]:
        if not isinstance(entry, dict) or not isinstance(entry.get("target"), str):
            raise UserError(f"{path}: not a valid apply backup")
        target, target_rel = _target(ws, entry["target"])
        current = _current(target)
        backup = folder / BACKUP / target_rel
        if entry.get("existed") and not backup.is_file():
            raise UserError(f"{entry['target']}: the backup is missing, not restored")
        if current is not None and _sha(current) != entry.get("after") and not force:
            raise UserError(f"{entry['target']}: changed since apply; pass --force to undo")
        restores.append((entry, target, backup))
    for entry, target, backup in restores:
        if entry.get("existed"):
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(backup.read_bytes())
        else:
            target.unlink(missing_ok=True)
    manifest["undone"] = _today()
    state._write_atomic(path, json.dumps(manifest, sort_keys=True, indent=2) + "\n")
    changes = state.load_state(ws)
    changes.setdefault("product_changes", []).append({
        "date": datetime.date.today().isoformat(), "round": round_id,
        "files": [e["target"] for e in manifest["entries"]], "said": "undo",
        "action": "undo"})
    state.save_state(ws, changes)
    from . import packages
    packages.set_status(ws, "apply-brand", "skipped", round=round_id,
                        first_piece="diff preview", files=[])
    packages._refresh_board(ws)
    following = packages.next_after_kit(ws, lead="")
    tell = (f"The {packages.product_noun(ws)} files are back to their before-apply state. "
            "If you want a different "
            "version later, I can plan it again in a new round.")
    if following:
        tell += " " + following[0]
    return {"restored": [e["target"] for e in manifest["entries"]], "round": round_id,
            "tell_client": tell,
            "next": following[1] if following else
            {"action": "wait", "question": "Anything else before we finish?"}}


def _today() -> str:
    return datetime.date.today().isoformat()

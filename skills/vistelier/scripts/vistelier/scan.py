"""Bounded scan of a project folder: name, languages, existing art and a type guess."""
import fnmatch
import json
import os
import re
from pathlib import Path

from .project_types import SIGNALS, TYPES

SKIP_DIRS = frozenset((".git", "node_modules", ".venv", "venv", "dist", "build", "target",
                       ".next", "__pycache__", "vendor",
                       ".agents", ".claude", ".codex", ".opencode",
                       "tests", "test", "fixtures"))
MAX_FILES = 20000
MAX_READ = 64 * 1024
EXCERPT = 600
ART_CAP = 200
MANIFESTS = ("package.json", "pyproject.toml", "Cargo.toml", "pubspec.yaml", "go.mod",
             "Gemfile", "composer.json")
ART_EXTS = (".svg", ".png", ".ico")
ART_WORDS = ("logo", "icon", "favicon", "brand")
_TOKEN = re.compile(r"[\w@/.\-]+")


def _read(path: Path, root: Path) -> str:
    """Read up to 64 KB of a regular file that really lives inside the project; never a symlink."""
    try:
        if path.is_symlink() or not path.is_file():
            return ""
        real = Path(os.path.realpath(path))
        if real != root and root not in real.parents:
            return ""
        with open(real, "rb") as f:
            return f.read(MAX_READ).decode("utf-8", errors="replace")
    except OSError:
        return ""


def _json_object(text: str) -> dict:
    try:
        data = json.loads(text)
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


_STR = re.compile(r"[\"']([^\"']+)[\"']")
_DEP_NAME = re.compile(r"[A-Za-z0-9_.@/\-]+")
_KEY = re.compile(r"^\s*[\"']?([A-Za-z0-9_.@/\-]+)[\"']?\s*[=:]")


def _value(line: str) -> str:
    m = re.match(r"^\s*[\w.\-]+\s*[:=]\s*[\"']?(.*?)[\"']?\s*$", line)
    return m.group(1) if m else ""


def _toml_info(text: str) -> tuple[str, str, set[str]]:
    pkg = desc = ""
    deps: set[str] = set()
    section = ""
    in_array = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("[") and not in_array:
            section = stripped.strip("[]").strip()
            if section.endswith("dependencies") or ".dependencies." in section:
                m = re.match(r"^(?:[\w\-]+\.)*dependencies\.([\w.@/\-]+)$", section)
                if m:
                    deps.add(m.group(1))
            continue
        if section in ("project", "package", "tool.poetry"):
            if re.match(r"^name\s*=", stripped) and not pkg:
                pkg = _value(stripped)
            elif re.match(r"^description\s*=", stripped) and not desc:
                desc = _value(stripped)
            if section == "project":
                content = None
                if re.match(r"^dependencies\s*=", stripped):
                    in_array, content = True, stripped.split("=", 1)[1]
                elif in_array:
                    content = stripped
                if content is not None:
                    for item in _STR.findall(content):
                        m = _DEP_NAME.match(item)
                        if m:
                            deps.add(m.group(0))
                    if "]" in content:
                        in_array = False
        elif section.endswith("dependencies") and not section.endswith("optional-dependencies"):
            m = _KEY.match(line)
            if m and m.group(1) != "python":
                deps.add(m.group(1))
    return pkg, desc, deps


def _manifest_info(name: str, text: str) -> tuple[str, str, set[str]]:
    """Return (name, description, dependency names) from one manifest."""
    if name in ("package.json", "composer.json"):
        data = _json_object(text)
        deps: set[str] = set()
        for key in ("dependencies", "devDependencies", "require", "require-dev"):
            if isinstance(data.get(key), dict):
                deps.update(str(k) for k in data[key])
        pkg = data.get("name") if isinstance(data.get("name"), str) else ""
        desc = data.get("description") if isinstance(data.get("description"), str) else ""
        return pkg, desc, deps
    if name in ("pyproject.toml", "Cargo.toml"):
        return _toml_info(text)
    if name == "Gemfile":
        return "", "", set(re.findall(r"^\s*gem\s+[\"']([^\"']+)[\"']", text, re.M))
    if name == "go.mod":
        m = re.search(r"^module\s+(\S+)", text, re.M)
        pkg = m.group(1).rstrip("/").rsplit("/", 1)[-1] if m else ""
        deps = set()
        in_block = False
        for line in text.splitlines():
            line = line.split("//")[0].strip()
            if in_block:
                in_block = line != ")"
                path = line.split()[0] if line and line != ")" else ""
            elif line.startswith("require ("):
                in_block, path = True, ""
            elif line.startswith("require "):
                parts = line.split()
                path = parts[1] if len(parts) > 1 else ""
            else:
                path = ""
            if path:
                deps.update((path, path.rstrip("/").rsplit("/", 1)[-1]))
        return pkg, "", deps
    if name == "pubspec.yaml":
        pkg = desc = ""
        deps = set()
        section = ""
        for line in text.splitlines():
            if line and not line[0].isspace() and not line.startswith("#"):
                section = line.split(":")[0].strip()
                if section == "name" and not pkg:
                    pkg = _value(line)
                elif section == "description" and not desc:
                    desc = _value(line)
            elif section in ("dependencies", "dev_dependencies"):
                m = re.match(r"^ {1,4}([\w\-]+)\s*:", line)
                if m:
                    deps.add(m.group(1))
        return pkg, desc, deps
    return "", "", set()


def _readme_parts(text: str) -> tuple[str, str]:
    """Return (first '# ' heading, first plain paragraph line)."""
    heading = description = ""
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("# "):
            heading = heading or line[2:].strip()
        elif not line.startswith(("#", "!", "[", "<", "```")) and not description:
            description = line[:200]
    return heading, description


def _has_keyword(text: str, keyword: str) -> bool:
    return re.search(r"(?<!\w)" + re.escape(keyword.lower()) + r"(?!\w)", text) is not None


def scan_project(root: Path, skip: set[Path]) -> dict:
    root = Path(root).resolve()
    skip_paths = {os.path.realpath(p) for p in skip}
    file_names: set[str] = set()
    dir_names: set[str] = set()
    languages: dict[str, int] = {}
    art: list[str] = []
    count = 0
    truncated = False
    for current, subdirs, names in os.walk(root, onerror=lambda e: None):
        subdirs[:] = sorted(d for d in subdirs if d not in SKIP_DIRS
                            and os.path.realpath(os.path.join(current, d)) not in skip_paths)
        dir_names.update(subdirs)
        for fname in sorted(names):
            if count >= MAX_FILES:
                truncated = True
                break
            count += 1
            file_names.add(fname)
            stem, ext = os.path.splitext(fname)
            if ext:
                languages[ext.lower()] = languages.get(ext.lower(), 0) + 1
            if ext.lower() in ART_EXTS and any(w in stem.lower() for w in ART_WORDS):
                art.append(Path(os.path.relpath(os.path.join(current, fname), root)).as_posix())
        if truncated:
            break

    # Text sources: only the README, the manifests and *.godot files at the top level.
    try:
        top = sorted(p.name for p in root.iterdir() if p.is_file() and not p.is_symlink())
    except OSError:
        top = []
    readme = next((n for n in top if n.upper().startswith("README")), None)
    readme_text = _read(root / readme, root) if readme else ""
    manifest_name = manifest_desc = ""
    deps: set[str] = set()
    texts = [readme_text]
    for fname in top:
        if fname in MANIFESTS or fname.endswith(".godot"):
            text = _read(root / fname, root)
            texts.append(text)
            if fname in MANIFESTS:
                n, d, found = _manifest_info(fname, text)
                manifest_name = manifest_name or n
                manifest_desc = manifest_desc or d
                deps |= found
    haystack = "\n".join(texts).lower()
    dep_names = {d.lower() for d in deps}

    heading, first_line = _readme_parts(readme_text)
    scores = {t: 0 for t in TYPES}
    found: set[str] = set()
    for type_id in TYPES:
        for kind, pattern, weight in SIGNALS[type_id]:
            if kind == "file":
                hit = any(fnmatch.fnmatchcase(n.lower(), pattern.lower()) for n in file_names)
            elif kind == "dir":
                hit = pattern in dir_names
            elif kind == "dep":
                hit = pattern.lower() in dep_names or any(
                    d.startswith(pattern.lower() + "/") for d in dep_names)
            else:
                hit = _has_keyword(haystack, pattern)
            if hit:
                scores[type_id] += weight
                found.add(f"{kind}:{pattern}")
    best = max(scores.values())
    leaders = [t for t in TYPES if scores[t] == best]
    guess = leaders[0] if best > 0 and len(leaders) == 1 else "unknown"
    return {
        "name": manifest_name or heading or root.name,
        "description": manifest_desc or first_line,
        "readme_excerpt": readme_text.strip()[:EXCERPT],
        "languages": dict(sorted(languages.items())),
        "type_guess": guess,
        "type_scores": scores,
        "signals_found": sorted(found),
        "existing_art": sorted(art)[:ART_CAP],
        "existing_art_more": max(0, len(art) - ART_CAP),
        "files_scanned": count,
        "truncated": truncated,
    }

"""Package catalogue, state and offer after the brand kit."""
import datetime
import shutil
from pathlib import Path

from . import board, journey, qa, services, state
from .brandfile import load_brand
from .cli_util import UserError, read_json

PACKAGE_JSON = "package.json"
FIRST = {"store-screenshots": "store-wide", "social-posts": "social-square",
         "apply-brand": "diff preview", "landing-page": "landing-desktop",
         "one-page-pdf": "one-page-a4", "motion-video": "motion-square"}
WHY = {
    "apply-brand": "the approved brand is ready to use in your project; this is the shortest "
                   "route to a finished result",
    "store-screenshots": "one real screenshot and the approved kit make an image ready for a "
                         "store page or website; it is the next useful piece",
    "social-posts": "one real screenshot and the approved kit give a launch post in three "
                    "sizes",
    "landing-page": "one page that says what the project is, shows it, and gives people one "
                    "clear next step",
    "one-page-pdf": "one A4 page that carries the brand into a document you can print or share",
    "motion-video": "a short, silent logo loop that gives the brand movement on social and on "
                    "the web",
}
SIZES = {
    "store-wide": (1920, 1080), "store-small": (1280, 720),
    "social-square": (1080, 1080), "social-portrait": (1080, 1350),
    "social-link": (1200, 630), "landing-desktop": (1280, 800),
    "landing-phone": (390, 844), "one-page-a4": (794, 1123),
    "motion-square": (1080, 1080), "motion-wide": (1920, 1080),
}
STORE = ("store-wide", "store-small")
SOCIAL = ("social-square", "social-portrait", "social-link")
COPY_PACKAGES = ("landing-page", "one-page-pdf")
SCREENSHOT_PACKAGES = ("store-screenshots", "social-posts", "landing-page", "one-page-pdf")


def manifest() -> dict:
    return services.load_services()


def project_type(ws: Path) -> str:
    try:
        project = read_json(Path(ws) / "records" / "project.json")
    except UserError:
        return "unknown"
    if isinstance(project, dict) and isinstance(project.get("type_guess"), str):
        return project["type_guess"]
    return "unknown"


def product_noun(ws: Path) -> str:
    """The plain word for what the client is making: "game", "product" or "project"."""
    return {"game": "game", "physical": "product"}.get(project_type(ws), "project")


def image_word(ws: Path, type_id: str | None = None) -> str:
    """What the client supplies for image packages: a photo of a physical product, otherwise
    a screenshot."""
    return "photo" if (type_id or project_type(ws)) == "physical" else "screenshot"


def _environment(ws: Path) -> dict:
    try:
        data = read_json(Path(ws) / "records" / "environment.json")
    except UserError:
        return {}
    return data if isinstance(data, dict) else {}


def missing_tools(ws: Path, pkg: dict) -> list[str]:
    """Tools from the last env check that this package still needs.

    A package names a capability ("vector", "video", "pdf") or a tool ("browser").
    Capabilities are mapped to the tool that fills them; tools are read from their own
    found flag. This keeps a detected browser from being reported as missing just because
    the environment stores it under "capture" and "web".
    """
    if pkg.get("id") == "apply-brand":
        return []  # a prepared file copy; no external tool is needed
    data = _environment(ws)
    caps = data.get("capabilities") if isinstance(data.get("capabilities"), dict) else {}
    tools = data.get("tools") if isinstance(data.get("tools"), dict) else {}
    if not caps and not tools:
        return []
    available = {v for v in caps.values() if isinstance(v, str) and v}
    required = pkg.get("tools") if isinstance(pkg.get("tools"), list) else []
    missing = []
    for tool in required:
        if not isinstance(tool, str):
            continue
        if tool in caps:
            if caps[tool] is None:
                missing.append(tool)
        elif tool in tools:
            entry = tools[tool]
            if not isinstance(entry, dict) or not entry.get("found"):
                missing.append(tool)
        elif tool not in available:
            missing.append(tool)
    return missing


def entries(ws: Path, type_id: str | None = None) -> list[dict]:
    manifest_ = manifest()
    offering = services.for_type(manifest_, type_id or project_type(ws))
    current = state.load_state(ws)
    current_packages = current.get("packages")
    by_id = {p["id"]: p for p in (current_packages if isinstance(current_packages, list) else [])
             if isinstance(p, dict) and isinstance(p.get("id"), str)}
    out = []
    for entry in offering["packages"]:
        copy = dict(entry)
        copy["state"] = by_id.get(entry["id"], {})
        copy["missing_tools"] = missing_tools(ws, entry)
        out.append(copy)
    return out


def entry(package_id: str) -> dict:
    for pkg in manifest()["packages"]:
        if pkg["id"] == package_id:
            return pkg
    raise UserError(f"{package_id!r} is not a package; choose one of: "
                    + ", ".join(p["id"] for p in manifest()["packages"]))


def offer(ws: Path, type_id: str | None = None) -> list[dict]:
    out = [p for p in entries(ws, type_id)
           if p.get("state", {}).get("status") not in ("done", "skipped")]
    if not out:
        return []
    out[0]["recommended"] = True
    out[0]["why"] = WHY.get(out[0]["id"], "it is the next package in the catalogue") \
        .replace("screenshot", image_word(ws, type_id))
    return out[:3]


ROUND_PREFIX = {"apply-brand": "apply", "store-screenshots": "store",
                "social-posts": "social", "landing-page": "landing",
                "one-page-pdf": "print", "motion-video": "motion"}
IN_PROGRESS = ("started", "first-ready", "first-approved")
# The client's "stop here": every open package is recorded as declined at once.
STOP_COMMAND = 'vst.py package stop --said "<their words>"'


def _free_round(ws: Path, package_id: str) -> str:
    prefix = ROUND_PREFIX.get(package_id, "package")
    for n in range(1, 100):
        rid = f"{prefix}-r{n:02d}"
        if not (Path(ws) / "work" / rid).exists():
            return rid
    return f"{prefix}-r99"


def _plan_summary(ws: Path, round_id: str) -> str:
    """": 5 changed files and 6 new files" from the round's apply plan, or "" without one."""
    from . import apply
    try:
        loaded = apply.load_plan(ws, round_id)
    except UserError:
        return ""
    entries = loaded["data"].get("entries") if isinstance(loaded, dict) else None
    if not isinstance(entries, list):
        return ""
    entries = [e for e in entries if isinstance(e, dict) and isinstance(e.get("target"), str)]
    return ": " + apply.change_summary([e["target"] for e in entries if e.get("before")],
                                       [e["target"] for e in entries if not e.get("before")])


def _guide(pkg: dict) -> list[dict]:
    return [journey.read(journey.AFTER_KIT, pkg["label"], "What the client supplies", "Checks")]


def next_after_kit(ws: Path, lead: str = "The kit is done.") -> tuple[str, dict] | None:
    """(tell_client, next) once the kit is approved, or None when no package applies.

    A package in progress always comes first. Otherwise one recommendation, its first piece
    and one question, never a menu."""
    ws = Path(ws)
    all_entries = entries(ws)
    for pkg in all_entries:
        st = pkg.get("state", {})
        status = st.get("status")
        rid = st.get("round")
        if status not in IN_PROGRESS or not isinstance(rid, str):
            continue
        label = pkg["label"].lower()
        noun = product_noun(ws)
        if pkg["id"] == "apply-brand":
            if status == "started":
                return (f"I'm preparing the brand files for the {noun} in the workspace. The "
                        f"{noun} is untouched.",
                        {"action": "make",
                         "prompt": f"Prepare the changed files in work/{rid}/apply/, then run "
                                   f"vst.py apply plan --round {rid} --file TARGET=SOURCE ...",
                         "package": pkg["id"], "round": rid, "read": _guide(pkg)})
            return (f"The diff is ready: it shows the exact {noun} files that would change"
                    f"{_plan_summary(ws, rid)}. The {noun} is untouched until you say yes.",
                    {"action": "ask", "prompt": f"Do you approve these exact {noun} files?",
                     "package": pkg["id"], "round": rid,
                     "if_yes": f"vst.py apply run --round {rid} --said \"<their words>\"",
                     "if_no": f"vst.py package skip {pkg['id']}",
                     "if_stop": STOP_COMMAND})
        if status == "started":
            return (f"I'm building the first {label} piece.",
                    {"action": "run", "command": f"vst.py package finish {pkg['id']}",
                     "package": pkg["id"], "round": rid, "read": _guide(pkg)})
        return (f"The first {label} piece is ready to show.",
                {"action": "ask", "prompt": "Do you approve the first piece?",
                 "package": pkg["id"], "round": rid,
                 "if_yes": f"vst.py package approve {pkg['id']} --said \"<their words>\"",
                 "if_no": f"vst.py package skip {pkg['id']}",
                 "if_stop": STOP_COMMAND})
    choices = offer(ws)
    if not choices:
        return None
    first = choices[0]
    rid = _free_round(ws, first["id"])
    start = f"vst.py package start {first['id']} --round {rid}"
    without_image = None
    if first["id"] == "store-screenshots":
        start += " --screenshot FILE"
    elif first["id"] == "social-posts":
        without_image = start + ' --caption "<a short headline from the brief>"'
        start += " --screenshot FILE"
    elif first["id"] in COPY_PACKAGES:
        start += f" --copy work/{rid}/copy.json"
    question = f"Shall I make {first['first_piece']} first?"
    tell = f"{lead} The next most useful thing: {first['intro']}."
    if first["id"] == "store-screenshots":
        tell += f" For that I need one real {image_word(ws)} of the {product_noun(ws)}."
    elif first["id"] == "social-posts":
        tell += (f" I can use a real {image_word(ws)} of the {product_noun(ws)}; without one I "
                 "make them from your logo and colours.")
    elif first["id"] in COPY_PACKAGES:
        tell += (" I'll write the words from your brief; a real "
                 f"{image_word(ws)} of the {product_noun(ws)} is optional.")
    elif first["id"] == "motion-video":
        tell += " It uses your approved logo; no photo is needed."
    missing = first.get("missing_tools") if isinstance(first.get("missing_tools"), list) else []
    if missing:
        tell += (" Before I start, you need to install: " + ", ".join(missing)
                 + ". I'll give you the exact command.")
    tell += " If you would rather stop here, just say so. " + question
    action = {"action": "ask", "prompt": question, "package": first["id"], "if_yes": start,
              "if_no": f"vst.py package skip {first['id']}", "if_stop": STOP_COMMAND,
              "read": _guide(first)}
    if without_image:
        action["if_yes_without_image"] = without_image
    return tell.strip(), action


def skip(ws: Path, package_id: str, said: str = "") -> dict:
    """The client does not want this package now; it leaves the offer and is recorded."""
    pkg = entry(package_id)
    current = _state_entry(ws, package_id) or {}
    if current.get("status") == "done":
        raise UserError(f"{package_id} is already done")
    rid = current.get("round")
    state.record_decision(ws, "packages", [package_id], said.strip() if said else "",
                          f"skip {package_id}", "the client does not want this package now",
                          [], round_id=rid if isinstance(rid, str) else None)
    set_status(ws, package_id, "skipped", **({"round": rid} if isinstance(rid, str) else {}))
    _refresh_board(ws)
    following = next_after_kit(ws, lead="")
    tell, next_action = following or (
        "Everything is ready. I'll show you where each file is.",
        {"action": "wait", "question": "Anything missing before we finish?"})
    return {"package": package_id, "skipped": True,
            "tell_client": f"Skipped {pkg['label'].lower()}. " + tell, "next": next_action}


HANDOVER_STEP = journey.HANDOVER_STEP


def stop(ws: Path, said: str) -> dict:
    """The client wants no more packages now ("stop here"): every package that is not done is
    recorded as skipped in one decision, so no later status offers them again."""
    if not isinstance(said, str) or not said.strip():
        raise UserError("--said needs the client's own words, such as \"stop here\"")
    open_entries = [p for p in entries(ws) if p.get("state", {}).get("status") != "done"]
    ids = [p["id"] for p in open_entries]
    if ids:
        state.record_decision(ws, "packages", ids, said.strip(), "stop after the kit",
                              "the client wants no more packages now",
                              [{"option": i, "why": "declined: stop here"} for i in ids])
        for pkg in open_entries:
            rid = pkg.get("state", {}).get("round")
            set_status(ws, pkg["id"], "skipped",
                       **({"round": rid} if isinstance(rid, str) else {}))
        _refresh_board(ws)
    labels = [p["label"].lower() for p in open_entries]
    if not labels:
        lead = "Nothing more to make."
    elif len(labels) == 1:
        lead = f"Stopped here; I won't make the {labels[0]}."
    else:
        lead = f"Stopped here; I won't make the {', '.join(labels[:-1])} or {labels[-1]}."
    return {"skipped": ids, "stopped": True,
            "tell_client": lead + " Any of them can still be made later if you ask. "
                                  "I'll hand over the files and what is still open.",
            "next": {"action": "run", "command": HANDOVER_STEP, "then": "vst.py handover"}}


def _state_entry(ws: Path, package_id: str) -> dict | None:
    current = state.load_state(ws)
    for pkg in current.get("packages", []):
        if isinstance(pkg, dict) and pkg.get("id") == package_id:
            return pkg
    return None


def _sync_package_status(ws: Path, round_id: str, status: str) -> None:
    path = package_path(ws, round_id)
    if not path.is_file():
        return
    data = package_data(ws, round_id)
    if data.get("status") != status:
        data["status"] = status
        state._write_atomic(path, state._dump(data))


def _refresh_board(ws: Path) -> None:
    """Keep the client page current; a board failure must not undo a package result."""
    try:
        board.build_board(ws)
    except (UserError, OSError):
        pass


def set_status(ws: Path, package_id: str, status: str, **fields) -> dict:
    current = state.load_state(ws)
    packages = current.get("packages")
    if not isinstance(packages, list):
        packages = []
    found = None
    for pkg in packages:
        if isinstance(pkg, dict) and pkg.get("id") == package_id:
            found = pkg
            break
    if found is None:
        found = {"id": package_id}
        packages.append(found)
    found["status"] = status
    found.update(fields)
    current["packages"] = packages
    round_id = fields.get("round")
    if isinstance(round_id, str):
        _sync_package_status(ws, round_id, status)
    state.save_state(ws, current)
    return found


def package_path(ws: Path, round_id: str) -> Path:
    return board.round_folder(ws, round_id) / PACKAGE_JSON


def package_data(ws: Path, round_id: str) -> dict:
    path = package_path(ws, round_id)
    data = read_json(path)
    if not isinstance(data, dict):
        raise UserError(f"{path}: must be a JSON object")
    if not isinstance(data.get("id"), str):
        raise UserError(f"{path}: id must be text")
    return data


def _source(ws: Path, value: str) -> Path:
    project = Path(ws).parent
    given = Path(value)
    candidates = [given] if given.is_absolute() else [project / given, Path(ws) / given]
    for candidate in candidates:
        if candidate.exists() or candidate.is_symlink():
            real = candidate.resolve()
            if not real.is_relative_to(project.resolve()):
                raise UserError(f"{value}: is outside the project")
            if not real.is_file() or candidate.is_symlink():
                raise UserError(f"{value}: must be a regular file")
            return real
    raise UserError(f"{value}: file not found")


COPY_KEYS = {"headline", "subhead", "points", "cta", "cta_url", "footer", "eyebrow",
             "features_title", "closing_title", "site_url"}
SAFE_CTA = ("#", "/", "http://", "https://", "mailto:")


def _copy_data(ws: Path, value: str) -> dict:
    path = _source(ws, value)
    try:
        raw = qa.read_text(path, root=ws.parent)
    except UserError as e:
        raise UserError(f"{value}: {e}") from None
    try:
        data = read_json_text(raw)
    except ValueError as e:
        raise UserError(f"{value}: not valid JSON ({e})") from None
    if not isinstance(data, dict):
        raise UserError(f"{value}: the copy must be a JSON object")
    unknown = sorted(set(data) - COPY_KEYS)
    if unknown:
        raise UserError(f"{value}: unknown copy field(s): " + ", ".join(unknown))
    headline = data.get("headline")
    if not isinstance(headline, str) or not headline.strip() or len(headline.strip()) > 120:
        raise UserError(f"{value}: headline must be 1 to 120 characters")
    for key, limit in (("subhead", 240), ("cta", 40), ("footer", 200), ("eyebrow", 60),
                       ("features_title", 80), ("closing_title", 100), ("site_url", 500)):
        field = data.get(key, "")
        if not isinstance(field, str) or len(field.strip()) > limit:
            raise UserError(f"{value}: {key} must be text up to {limit} characters")
    points = data.get("points")
    if not isinstance(points, list) or not 1 <= len(points) <= 3 \
            or not all(isinstance(p, str) and p.strip() and len(p.strip()) <= 120 for p in points):
        raise UserError(f"{value}: points must be one to three strings of up to 120 characters")
    url = data.get("cta_url", "")
    if not isinstance(url, str) or len(url.strip()) > 500:
        raise UserError(f"{value}: cta_url must be text up to 500 characters")
    if url.strip() and not url.strip().startswith(SAFE_CTA):
        raise UserError(f"{value}: cta_url must start with #, /, http://, https:// or mailto:")
    site = data.get("site_url", "")
    if not isinstance(site, str) or (site.strip() and not site.strip().startswith(("http://", "https://"))):
        raise UserError(f"{value}: site_url must start with http:// or https://")
    return data


def read_json_text(text: str):
    import json
    return json.loads(text)


def start(ws: Path, package_id: str, round_id: str, screenshots: list[str] | None = None,
          caption: str | None = None, copy_file: str | None = None) -> dict:
    ws = Path(ws)
    pkg = entry(package_id)
    if pkg.get("stage") != "now":
        raise UserError(f"{package_id} is not available yet")
    allowed = services.for_type(manifest(), project_type(ws))["packages"]
    if package_id not in {p["id"] for p in allowed}:
        raise UserError(f"{pkg['label']} is not available for this project type yet")
    folder = board.round_folder(ws, round_id)
    path = folder / PACKAGE_JSON
    if path.exists():
        raise UserError(f"work/{round_id}/{PACKAGE_JSON} already exists")
    if copy_file and package_id not in COPY_PACKAGES:
        raise UserError("--copy is for landing-page or one-page-pdf")
    inputs = []
    headline = caption.strip() if isinstance(caption, str) else ""
    brand_only = package_id == "social-posts" and not screenshots
    if brand_only and not headline:
        raise UserError("a post without a photo or screenshot needs a short headline: add "
                        "--caption \"...\", written from the brief")
    inputs_dir = folder / "inputs"
    values = screenshots or []
    if package_id in COPY_PACKAGES:
        if not copy_file:
            raise UserError(f"give a copy file for {package_id} with --copy FILE")
        copy_data = _copy_data(ws, copy_file)
        target_copy = folder / "inputs" / "copy.json"
        inputs_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(_source(ws, copy_file), target_copy)
    else:
        copy_data = None
    if package_id in SCREENSHOT_PACKAGES and values and not brand_only:
        inputs_dir.mkdir(parents=True, exist_ok=True)
        for i, value in enumerate(values, 1):
            source = _source(ws, value)
            problems = qa.check_png(source, None, None, root=ws.parent)
            if problems:
                raise UserError(f"{value}: {'; '.join(problems)}")
            name = f"{i:02d}-{source.name}"
            target = inputs_dir / name
            shutil.copy2(source, target)
            inputs.append({"file": f"inputs/{name}",
                           "caption": caption.strip() if caption and i == 1 else ""})
    if package_id == "store-screenshots" and not inputs:
        raise UserError(f"give at least one real {image_word(ws)} of the "
                        f"{product_noun(ws)} with --screenshot FILE")
    if package_id == "social-posts" and not brand_only and not inputs:
        raise UserError(f"give at least one real {image_word(ws)} of the "
                        f"{product_noun(ws)} with --screenshot FILE")
    data = {"schema": 1, "id": package_id, "round": round_id,
            "first_piece": FIRST[package_id], "inputs": inputs,
            "status": "started"}
    if copy_data is not None:
        data["copy"] = "inputs/copy.json"
    if brand_only:
        data["headline"] = headline
    folder.mkdir(parents=True, exist_ok=True)
    state._write_atomic(path, state._dump(data))
    set_status(ws, package_id, "started", round=round_id, first_piece=FIRST[package_id],
               files=[])
    next_command = (f"vst.py apply plan --round {round_id} --file TARGET=SOURCE ..."
                    if package_id == "apply-brand" else
                    f"vst.py package finish {package_id}")
    return {"package": data, "path": path.relative_to(ws).as_posix(),
            "tell_client": f"I started {pkg['label']}. The first piece will be {FIRST[package_id]}"
                           + (", made from your logo and colours." if brand_only else "."),
            "next": {"action": "run", "command": next_command}}


def _build(ws: Path, round_id: str, package_id: str, first_only: bool) -> dict:
    if package_id in ("store-screenshots", "social-posts"):
        from . import compose
        return compose.build(ws, round_id, package_id, first_only=first_only)
    if package_id == "landing-page":
        from . import landing
        return landing.build(ws, round_id, package_id, first_only=first_only)
    if package_id == "one-page-pdf":
        from . import printpage
        return printpage.build(ws, round_id, package_id, first_only=first_only)
    if package_id == "motion-video":
        from . import motion
        return motion.build(ws, round_id, package_id, first_only=first_only)
    raise UserError(f"{package_id} has no builder")


def finish(ws: Path, package_id: str) -> dict:
    ws = Path(ws)
    pkg = entry(package_id)
    current = _state_entry(ws, package_id)
    if current is None:
        raise UserError(f"{package_id} has not been started")
    round_id = current.get("round")
    if not isinstance(round_id, str):
        raise UserError(f"{package_id} has no round")
    if package_id == "apply-brand":
        if current.get("status") not in ("started", "first-ready"):
            raise UserError(f"{package_id} is already {current.get('status')}; "
                            "start a new round to plan it again")
        from . import apply as apply_mod
        plan = apply_mod.load_plan(ws, round_id)
        if plan is None:
            raise UserError("no apply plan; run vst.py apply plan first")
        planned = [plan["path"], f"work/{round_id}/{apply_mod.DIFF}"]
        set_status(ws, package_id, "first-ready", round=round_id,
                   first_piece="diff preview", files=planned)
        return {"package": package_id, "round": round_id, "first_ready": True,
                "files": planned, "warnings": [],
                "tell_client": f"The apply plan is ready to show; the {product_noun(ws)} is "
                               "untouched.",
                "next": {"action": "ask",
                         "prompt": f"Do you approve these {product_noun(ws)} files?",
                         "if_yes": f'vst.py apply run --round {round_id} --said "<their words>"',
                         "if_no": f"vst.py package skip {package_id}", "if_stop": STOP_COMMAND}}
    if current.get("status") != "started":
        raise UserError(f"{package_id} is already {current.get('status')}; "
                        "start a new round to rebuild it")
    result = _build(ws, round_id, package_id, first_only=True)
    set_status(ws, package_id, "first-ready", round=round_id,
               first_piece=FIRST[package_id], files=result["files"])
    return {"package": package_id, "round": round_id, **result,
            "tell_client": f"The first {pkg['label'].lower()} piece is ready to show.",
            "next": {"action": "ask", "prompt": "Do you approve the first piece?",
                     "if_yes": f'vst.py package approve {package_id} --said "<their words>"',
                     "if_no": f"vst.py package skip {package_id}", "if_stop": STOP_COMMAND}}


def approve(ws: Path, package_id: str, said: str) -> dict:
    from . import kit
    ws = Path(ws)
    words = kit.client_words(said)
    pkg = entry(package_id)
    current = _state_entry(ws, package_id)
    if current is None or current.get("status") not in ("first-ready", "first-approved"):
        raise UserError(f"{package_id} has no first piece to approve")
    round_id = current.get("round")
    if not isinstance(round_id, str):
        raise UserError(f"{package_id} has no round")
    shown = current.get("files") if isinstance(current.get("files"), list) else []
    shown = [f for f in shown if isinstance(f, str)] or [package_id]
    if package_id == "apply-brand":
        # One approval, one command: the client's yes to the diff is the apply run.
        from . import apply as apply_mod
        return apply_mod.run(ws, round_id, words)
    set_status(ws, package_id, "first-approved", round=round_id, approved=_today())
    state.record_decision(ws, "packages", shown, words, package_id,
                          f"client approved the {pkg['label'].lower()} first piece", [],
                          round_id=round_id)
    result = _build(ws, round_id, package_id, first_only=False)
    set_status(ws, package_id, "done", round=round_id, approved=_today(),
               files=result["files"])
    _refresh_board(ws)
    tell, next_action = next_after_kit(ws, lead="") or (
        "", {"action": "wait", "question": "Anything else before we finish?"})
    return {"package": package_id, "round": round_id, **result,
            "tell_client": f"The {pkg['label'].lower()} package is finished. {tell.strip()}".strip(),
            "next": next_action}


def check(ws: Path, package_id: str) -> dict:
    pkg = entry(package_id)
    current = _state_entry(ws, package_id)
    problems = []
    if current is None:
        problems.append(f"{package_id} has not been started")
    elif current.get("round"):
        try:
            package_data(ws, current["round"])
        except UserError as e:
            problems.append(str(e))
    return {"package": pkg, "state": current, "problems": problems}


def _today() -> str:
    return datetime.date.today().isoformat()

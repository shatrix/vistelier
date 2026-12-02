"""The studio board: one self-contained HTML page that shows the client a question and options."""
import html
import shutil
import subprocess
from pathlib import Path
from urllib.parse import quote

from .cli_util import UserError, read_json
from .state import (DECISIONS, STEPS, check_round_id, critique_verdict, get_mode,
                    load_state, round_requires_critique)
from .text import dir_attrs
from . import services

CSS_FILE = Path(__file__).resolve().parents[2] / "assets" / "board" / "board.css"

TYPE_LABELS = {
    "saas": "Web app or online service", "mobile": "Mobile app", "desktop": "Desktop app",
    "oss": "Open-source project", "game": "Game", "ecommerce": "Online shop",
    "physical": "Physical product", "personal": "Personal brand",
    "agency": "Agency or services", "media": "Media or content", "unknown": "Not sure yet",
}

CAPABILITY_LABELS = {
    "vector": "Logos and vector art", "ui": "Screens and social images",
    "print": "Print layouts", "deck": "Slide decks", "photo": "Photo editing",
    "raw": "RAW photos", "motion": "Motion graphics", "animation2d": "2D animation",
    "video": "Video editing", "model3d": "3D models", "material": "Materials and textures",
    "render3d": "3D renders", "sound": "Sound and music", "web": "Web pages",
    "capture": "Screenshots and screen recordings", "pdf": "PDF checks",
}

NEXT_STEPS = {
    "hello": "We meet and look at what you already have.",
    "discovery": "You tell us about the project and who it is for.",
    "taste": "You react to a few references so we learn your taste.",
    "brief": "We write the brief and you approve it.",
    "directions": "You see a few different directions and pick one.",
    "logo": "You choose the logo from a short list.",
    "system": "Colours, type and icons come together as one system.",
    "packages": "You choose what to make next from the packages that are ready; one at a time.",
    "handover": "You get the finished kit and a guide to using it.",
}


def escape(value) -> str:
    """Text for HTML content and attribute values."""
    return html.escape("" if value is None else str(value), quote=True)


_e = escape  # the short name used inside the page builders


def _text(data: dict, key: str, where: Path) -> str:
    value = data.get(key, "")
    if value is None:
        return ""
    if not isinstance(value, str):
        raise UserError(f"{where}: {key} must be text")
    return value


def round_folder(ws: Path, round_id: str) -> Path:
    """work/<round>, after checking that neither it nor work/ is a link or a plain file."""
    check_round_id(round_id)
    work = Path(ws) / "work"
    folder = work / round_id
    for path, rel in ((work, "work"), (folder, f"work/{round_id}")):
        if path.is_symlink():
            raise UserError(f"{rel} is a link, not written")
    if (work.exists() and not work.is_dir()) or (folder.exists() and not folder.is_dir()):
        raise UserError(f"work/{round_id} is not a folder, not written")
    return folder


def round_output(ws: Path, round_id: str, name: str) -> Path:
    """work/<round>/<name>, after checking that nothing on the way is a link or a wrong type."""
    folder = round_folder(ws, round_id)
    out = folder / name
    if out.is_symlink():
        raise UserError(f"work/{round_id}/{name} is a link, not written")
    if out.exists() and not out.is_file():
        raise UserError(f"work/{round_id}/{name} is not a file, not written")
    return out


def load_round(ws: Path, round_id: str) -> dict:
    check_round_id(round_id)
    path = Path(ws) / "work" / round_id / "round.json"
    data = read_json(path)
    if not isinstance(data, dict):
        raise UserError(f"{path}: must be a JSON object")
    options = data.get("options")
    if not isinstance(options, list) or not options:
        raise UserError(f"{path}: options must be a non-empty list")
    seen: set[str] = set()
    for i, opt in enumerate(options, 1):
        if not isinstance(opt, dict) or not isinstance(opt.get("id"), str) or not opt["id"]:
            raise UserError(f"{path}: option {i} needs an id")
        if opt["id"] in seen:
            raise UserError(f"{path}: option id {opt['id']!r} is used twice")
        seen.add(opt["id"])
        if not isinstance(opt.get("images", []), list) or not all(
                isinstance(x, str) for x in opt.get("images", [])):
            raise UserError(f"{path}: images of option {opt['id']} must be a list of file names")
        if not isinstance(opt.get("svg", ""), str):
            raise UserError(f"{path}: svg of option {opt['id']} must be a file name")
    rec = data.get("recommendation")
    if rec is not None and not isinstance(rec, dict):
        raise UserError(f"{path}: recommendation must be an object")
    if rec is not None:
        if not isinstance(rec.get("option"), str) or rec["option"] not in seen:
            raise UserError(f"{path}: recommendation option must be the id of one of the options")
        if not isinstance(rec.get("why", ""), str):
            raise UserError(f"{path}: recommendation why must be text")
    for key in ("question", "context", "gate"):
        _text(data, key, path)
    return data


def _optional(path: Path):
    if not Path(path).exists():
        return None
    return read_json(path)


def round_file(ws: Path, round_id: str, rel: str) -> tuple[Path | None, str]:
    """A file inside the round folder: (path, "") or (None, "outside" | "missing")."""
    round_dir = (Path(ws) / "work" / round_id).resolve()
    target = (round_dir / rel).resolve()
    if Path(rel).is_absolute() or not target.is_relative_to(round_dir):
        return None, "outside"
    if not target.is_file():
        return None, "missing"
    return target, ""


def _image(ws: Path, round_id: str, rel: str, label: str, warnings: list[str]) -> str:
    target, reason = round_file(ws, round_id, rel)
    if reason == "outside":
        warnings.append(f"{rel}: image is outside the round folder, left out")
        return ""
    if reason == "missing":
        warnings.append(f"{rel}: image not found in work/{round_id}/")
        return f'<p class="missing">Image not found: {_e(rel)}</p>'
    src = "../work/" + quote(round_id) + "/" + quote(Path(rel).as_posix())
    return f'<img src="{_e(src)}" alt="{_e(label)}" loading="lazy">'


def _mode_label(ws: Path) -> str:
    return "Full journey" if get_mode(load_state(ws)) == "full" else "Quick path"


def _decided(ws: Path) -> str:
    decisions = _optional(Path(ws) / DECISIONS)
    if not isinstance(decisions, list) or not decisions:
        return '<p class="muted">Nothing decided yet.</p>'
    items = []
    for d in reversed(decisions):
        if not isinstance(d, dict):
            continue
        items.append(f'<li><span class="date">{_e(d.get("date"))}</span> '
                     f'<strong>{_e(d.get("gate"))}:</strong> {_e(d.get("chosen"))}'
                     f'<span class="why"> &mdash; {_e(d.get("why"))}</span></li>')
    return '<ul class="decided">' + "".join(items) + "</ul>"


def _round_body(ws: Path, round_id: str, warnings: list[str]) -> tuple[str, str]:
    data = load_round(ws, round_id)
    rec = data.get("recommendation") or {}
    rec_id = rec.get("option")
    cards = []
    for opt in data["options"]:
        label = opt.get("label") or opt["id"]
        # an option with no images shows its mark's SVG, when it names one
        pictures = opt.get("images") or ([opt["svg"]] if opt.get("svg") else [])
        imgs = "".join(_image(ws, round_id, r, label, warnings) for r in pictures)
        cls = ' class="recommended"' if rec_id is not None and opt["id"] == rec_id else ""
        badge = '<p class="badge">Recommended</p>' if cls else ""
        note = f'<p class="note"{dir_attrs(str(opt.get("note")))}>{_e(opt.get("note"))}</p>' if opt.get("note") else ""
        cards.append(f'<article{cls} id="option-{_e(opt["id"])}">{badge}'
                     f'<h3><span class="oid">{_e(opt["id"])}</span> <span{dir_attrs(label)}>{_e(label)}</span></h3>'
                     f'<div class="images">{imgs}</div>{note}</article>')
    context = f'<p class="context"{dir_attrs(str(data.get("context")))}>{_e(data.get("context"))}</p>' if data.get("context") else ""
    rec_html = ""
    if rec:
        names = {o["id"]: o.get("label") or o["id"] for o in data["options"]}
        pick = names.get(rec_id, rec_id)
        rec_html = (f'<section><h2>Our recommendation</h2><p class="rec">'
                    f'<strong>{_e(rec_id)}{" · " + _e(pick) if pick != rec_id else ""}</strong>'
                    f'</p><p>{_e(rec.get("why"))}</p></section>')
    question = data.get("question") or "What do you think?"
    review = ""
    verdict = critique_verdict(ws, round_id)
    required = round_requires_critique(data.get("gate"))
    if required and verdict == "fix":
        warnings.append(f"work/{round_id}/critique.md says fix: the round is not ready to show; "
                        "fix what it found and review it again")
        review = ('<p class="warning">I&rsquo;m still checking this round. Treat it as a '
                  'preview.</p>')
    if required and verdict is None:
        warnings.append(f"work/{round_id}/critique.md is missing or has no valid "
                        "'Verdict: ready' or 'Verdict: fix' first line; review the round first")
        review = ('<p class="warning">I&rsquo;m still checking this round. Treat it as a '
                  'preview.</p>')
    if (Path(ws) / "work" / round_id / "sheet.html").is_file():
        review += (f'<p><a href="../work/{_e(quote(round_id))}/sheet.html">'
                   'Contact sheet: the marks at real sizes</a></p>')
    if (Path(ws) / "work" / round_id / "brand-sheet.html").is_file():
        review += (f'<p><a href="../work/{_e(quote(round_id))}/brand-sheet.html">'
                   'Brand sheet: logo, colours and type on one page</a></p>')
    if (Path(ws) / "work" / round_id / "taste.html").is_file():
        review += (f'<p><a href="../work/{_e(quote(round_id))}/taste.html">'
                   'Taste tiles: say which feel right and which feel wrong</a></p>')
    if (Path(ws) / "work" / round_id / "neighbours.html").is_file():
        review += (f'<p><a href="../work/{_e(quote(round_id))}/neighbours.html">'
                   'Neighbour test: the mark among the marks it will sit next to</a></p>')
    if (Path(ws) / "work" / round_id / "guidelines" / "index.html").is_file():
        review += (f'<p><a href="../work/{_e(quote(round_id))}/guidelines/index.html">'
                   'Brand guidelines: logo, colour, type and voice in one document</a></p>')
    body = (f'<header><p class="eyebrow">{_e(_mode_label(ws))} · {_e(data.get("gate") or "Round")} · {_e(round_id)}</p>'
            f'<h1{dir_attrs(question)}>{_e(question)}</h1>{context}{review}</header>'
            f'<section><h2>Options</h2><div class="grid">{"".join(cards)}</div></section>'
            f'{rec_html}<section><h2>Decided so far</h2>{_decided(ws)}</section>')
    return body, question


def _welcome_body(ws: Path) -> str:
    project = _optional(Path(ws) / "records" / "project.json")
    environment = _optional(Path(ws) / "records" / "environment.json")
    project = project if isinstance(project, dict) else None
    environment = environment if isinstance(environment, dict) else None
    if project:
        name = project.get("name")
        if not isinstance(name, str) or not name:
            name = Path(ws).resolve().parent.name
        guess_id = project.get("type_guess")
        guess = TYPE_LABELS.get(guess_id, "Not sure yet") if isinstance(guess_id, str) \
            else "Not sure yet"
        art_list = project.get("existing_art")
        art = [a for a in art_list if isinstance(a, str)] if isinstance(art_list, list) else []
        more = project.get("existing_art_more")
        more = int(more) if isinstance(more, (int, float)) and not isinstance(more, bool) \
            and more == more and abs(more) != float("inf") and more > 0 else 0
        art_html = ("<ul>" + "".join(f"<li>{_e(a)}</li>" for a in art) + "</ul>") if art else \
            '<p class="muted">No logos or icons found.</p>'
        if more:
            art_html += f'<p class="muted">and {_e(more)} more</p>'
        found = (f'<section><h2>What we found</h2><dl><dt>Project</dt><dd>{_e(name)}</dd>'
                 f'<dt>Looks like</dt><dd>{_e(guess)}</dd></dl>'
                 f'<h3>Existing art</h3>{art_html}</section>')
    else:
        name = Path(ws).resolve().parent.name
        found = ('<section><h2>What we found</h2><p class="muted">Project not scanned yet.'
                 '</p></section>')
    type_id = project.get("type_guess") if project else "unknown"
    try:
        manifest = services.load_services()
        offering = services.for_type(manifest, type_id if isinstance(type_id, str) else "unknown")
        now_items = "".join(f"<li><strong>{_e(entry['label'])}</strong> "
                            f"{_e(entry['description'])}</li>" for entry in offering["now"])
        package_items = "".join(f"<li><strong>{_e(entry['label'])}</strong> "
                                f"{_e(entry['description'])}</li>"
                                for entry in offering["packages"])
        package_html = (f'<h3>After the kit</h3><ul>{package_items}</ul>'
                        if package_items else "")
        offers = (f'<section><h2>What Vistelier can make now</h2>'
                  f'<ul>{now_items}</ul>{package_html}<p class="muted">Not yet: '
                  f'{_e(manifest["not_yet_summary"])}.</p></section>')
    except (UserError, KeyError, TypeError) as e:
        offers = (f'<section><h2>What Vistelier can make now</h2>'
                  f'<p class="muted">The services list could not be read: {_e(e)}</p></section>')
    if environment:
        caps = environment.get("capabilities")
        caps = caps if isinstance(caps, dict) else {}
        have = [(c, t) for c, t in sorted(caps.items(), key=lambda kv: str(kv[0]))
                if isinstance(c, str) and isinstance(t, str) and t]
        missing_list = environment.get("missing_capabilities")
        missing = [m for m in missing_list if isinstance(m, str)] \
            if isinstance(missing_list, list) else []
        have_html = ("<ul class=\"caps\">" + "".join(f"<li>{_e(CAPABILITY_LABELS.get(c, c))} <small class='muted'>{_e(t)}</small></li>"
                                      for c, t in have) + "</ul>") if have else \
            '<p class="muted">None yet.</p>'
        miss_html = ("<ul>" + "".join(f"<li>{_e(CAPABILITY_LABELS.get(m, m))}</li>" for m in missing) + "</ul>") if missing \
            else '<p class="muted">Nothing is missing.</p>'
        install_html = ('<p class="muted">You can install these yourself. Ask me for the commands: '
                        'you run them in your own terminal, and your password is typed there, '
                        'never in the chat.</p>') if missing else ""
        tools = (f'<section><h2>Creative apps found</h2>'
                 f'<p class="muted">These are the apps on this computer, not a promise that '
                 f'every discipline is ready yet.</p>{have_html}'
                 f'<h3>Not available on this computer</h3>{miss_html}{install_html}</section>')
    else:
        tools = ('<section><h2>Creative apps found</h2><p class="muted">Tools not checked yet.'
                 '</p></section>')
    steps = "".join(f"<li><strong>{_e(s.capitalize())}</strong> {_e(NEXT_STEPS.get(s, ''))}</li>"
                    for s in STEPS)
    return (f'<header><p class="eyebrow">{_e(_mode_label(ws))} · Studio board</p><h1>{_e(name)}</h1>'
            f'<p class="context">Welcome. This page is where we show you the work and ask for '
            f'your decisions.</p></header><div class="cols">{found}{offers}{tools}</div>'
            f'<section><h2>What happens next</h2><ol class="steps">{steps}</ol></section>'
            f'<section><h2>Decided so far</h2>{_decided(ws)}</section>')


def _status_body(ws: Path, handover: bool) -> str:
    from . import packages

    current = load_state(ws)
    project = _optional(Path(ws) / "records" / "project.json")
    project = project if isinstance(project, dict) else {}
    brand = _optional(Path(ws) / "brand.json")
    identity = brand.get("identity") if isinstance(brand, dict) else {}
    identity = identity if isinstance(identity, dict) else {}
    name = identity.get("name") if isinstance(identity.get("name"), str) else ""
    if not name.strip():
        name = project.get("name") if isinstance(project.get("name"), str) else ""
    name = name.strip() or Path(ws).resolve().parent.name
    delivered = []
    for item in current.get("packages", []):
        if not isinstance(item, dict) or item.get("status") != "done":
            continue
        package_id = item.get("id")
        try:
            label = packages.entry(package_id)["label"] if isinstance(package_id, str) else ""
        except UserError:
            label = package_id if isinstance(package_id, str) else "Package"
        files = item.get("files") if isinstance(item.get("files"), list) else []
        delivered.append(f"<li><strong>{_e(label)}</strong> "
                         f"<span class=\"muted\">{len(files)} file(s)</span></li>")
    delivered_html = ("<ul>" + "".join(delivered) + "</ul>" if delivered else
                      '<p class="muted">No packages are recorded.</p>')
    offer = packages.offer(ws)
    if offer:
        first = offer[0]
        next_html = (f'<p class="context">The next package is '
                     f'<strong>{_e(first.get("label", first.get("id")))}</strong> &mdash; '
                     f'{_e(first.get("intro", ""))}.</p>'
                     '<p class="muted">One decision at a time; the next question is in the '
                     'chat.</p>')
    else:
        next_html = ('<p class="context">All available packages for this project type are '
                     'done.</p>')
    if handover:
        eyebrow = "Handover"
        heading = f"Handover: {name}"
        context = "The kit and the packages below are ready."
        if (Path(ws) / "HANDOVER.md").is_file():
            context += ' <a href="../HANDOVER.md">Read the full handover</a>.'
    else:
        eyebrow = "Packages"
        heading = f"Packages: {name}"
        context = "The approved packages and the next one are below."
    return (f'<header><p class="eyebrow">{_e(_mode_label(ws))} · {_e(eyebrow)}</p>'
            f'<h1>{_e(heading)}</h1><p class="context">{context}</p></header>'
            f'<div class="cols"><section><h2>Delivered</h2>{delivered_html}</section>'
            f'<section><h2>Next</h2>{next_html}</section></div>'
            f'<section><h2>Decided so far</h2>{_decided(ws)}</section>')


def build_board(ws: Path, round_id: str | None = None,
                handover: bool = False) -> tuple[Path, list[str]]:
    ws = Path(ws)
    current = load_state(ws)
    explicit = round_id
    if explicit is not None:
        check_round_id(explicit)
    if round_id is None:
        round_id = current.get("round") or None
    warnings: list[str] = []
    if handover or (explicit is None and current.get("step") == "handover"):
        body, title = _status_body(ws, handover=True), "Handover"
    elif explicit is None and current.get("step") == "packages":
        body, title = _status_body(ws, handover=False), "Packages"
    else:
        if round_id and explicit is None and \
                not (ws / "work" / round_id / "round.json").is_file():
            # work/ is git-ignored, so a fresh clone has the round in state but not on disk
            warnings.append(f"round {round_id} has no work/{round_id}/round.json here; "
                            "showing the welcome board")
            round_id = None
        if round_id:
            body, title = _round_body(ws, round_id, warnings)
        else:
            body, title = _welcome_body(ws), "Studio board"
    css = CSS_FILE.read_text(encoding="utf-8")
    page = ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            '<meta name="color-scheme" content="light dark">\n'
            f'<title>{_e(title)}</title>\n<style>\n{css}</style>\n</head>\n'
            f'<body>\n<main>\n{body}\n</main>\n</body>\n</html>\n')
    out = ws / "board" / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    return out, warnings


def open_board(path: Path) -> bool:
    """Open the board in the default browser; False when there is no xdg-open."""
    opener = shutil.which("xdg-open")
    if not opener:
        return False
    try:
        subprocess.Popen([opener, str(path)], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    except OSError:
        return False
    return True

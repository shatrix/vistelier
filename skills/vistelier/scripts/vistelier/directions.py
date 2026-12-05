"""Directions as data: names fixed once, one font question, and samples made by the CLI.

A field run asked about fonts with one set of direction names and showed the board with
another, and hand-built each direction's sample page. Here the plan comes first:
work/<round>/directions.json holds each direction's name, note, colour and fonts. The font
question, the samples and `round new` all read that file, so the names cannot drift.
"""
import re
import shlex
from pathlib import Path
from urllib.parse import quote

from . import board, fonts, palette, render
from .brandfile import load_brand
from .cli_util import UserError, read_json
from .color import normalize_hex
from .state import _dump, _write_atomic

PLAN = "directions.json"
QUESTION = "Which one feels most like you?"
SAMPLE_SIZE = (1200, 540)
_ID = re.compile(r"^[A-F]$")
_NAME = re.compile(r"^[^\x00-\x1f]{1,24}$")
STAND_IN = {"sans": "system-ui, sans-serif", "serif": "Georgia, serif",
            "display": "Georgia, serif", "mono": "ui-monospace, monospace"}


def plan_path(ws: Path, round_id: str) -> Path:
    return board.round_output(ws, round_id, PLAN)


def load_plan(ws: Path, round_id: str) -> dict | None:
    path = Path(ws) / "work" / round_id / PLAN
    if not path.is_file():
        return None
    data = read_json(path)
    if not isinstance(data, dict) or not isinstance(data.get("options"), list):
        raise UserError(f"work/{round_id}/{PLAN}: not a directions plan; run vst.py directions plan")
    if data.get("round") != round_id:
        raise UserError(f"work/{round_id}/{PLAN}: it names another round; run vst.py "
                        "directions plan again")
    for opt in data["options"]:
        if not (isinstance(opt, dict) and isinstance(opt.get("id"), str) and _ID.match(opt["id"])
                and isinstance(opt.get("name"), str) and _NAME.match(opt["name"])
                and isinstance(opt.get("note", ""), str) and isinstance(opt.get("fonts"), dict)):
            raise UserError(f"work/{round_id}/{PLAN}: an option is not valid; run vst.py "
                            "directions plan again")
    return data


def _pairs(values: list[str], flag: str, example: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for item in values:
        opt_id, sep, text = item.partition("=")
        opt_id, text = opt_id.strip(), text.strip()
        if not sep or not _ID.match(opt_id) or not text:
            raise UserError(f"{flag} must look like {example}")
        if opt_id in out:
            raise UserError(f"{flag} gives {opt_id} twice")
        out[opt_id] = text
    return out


def _family(catalogue: dict, slug: str) -> dict:
    fam = next((f for f in catalogue["families"] if f["slug"] == slug), None)
    if fam is None:
        raise UserError(f"{slug!r} is not in the font catalogue; run: vst.py fonts find")
    return fam


def make_plan(ws: Path, round_id: str, names: list[str], notes: list[str], colors: list[str],
              display: list[str], text: list[str]) -> dict:
    """Write work/<round>/directions.json. A plan can be changed until the round is made."""
    ws = Path(ws)
    by_name = _pairs(names, "--name", "A=Sturdy")
    if not 2 <= len(by_name) <= 3:
        raise UserError("give two or three directions with --name A=... --name B=...")
    for opt_id, name in by_name.items():
        if not _NAME.match(name):
            raise UserError(f"{opt_id}: a direction name is one short line, 24 characters at most")
    lowered = [n.lower() for n in by_name.values()]
    if len(set(lowered)) != len(lowered):
        raise UserError("each direction needs its own name")
    extra = {"--note": _pairs(notes, "--note", "A=Calm and plain"),
             "--color": _pairs(colors, "--color", "A=#7A2E1D"),
             "--display": _pairs(display, "--display", "A=archivo-black"),
             "--text": _pairs(text, "--text", "A=public-sans")}
    for flag, values in extra.items():
        unknown = sorted(set(values) - set(by_name))
        if unknown:
            raise UserError(f"{flag} names no direction: " + ", ".join(unknown))
    if (ws / "work" / round_id / "round.json").exists():
        raise UserError(f"work/{round_id}/round.json already exists, so the names are fixed; "
                        "start a new round to plan new directions")
    catalogue = fonts.load_catalogue()
    options = []
    for opt_id in sorted(by_name):
        color = extra["--color"].get(opt_id)
        if color is None:
            raise UserError(f"{opt_id}: give its main colour with --color {opt_id}=#RRGGBB")
        try:
            color = normalize_hex(color)
        except ValueError:
            raise UserError(f"{opt_id}: {color!r} is not a colour like #1A2B3C") from None
        option = {"id": opt_id, "name": by_name[opt_id], "color": color,
                  "note": extra["--note"].get(opt_id, ""), "fonts": {}}
        for role in ("display", "text"):
            slug = extra[f"--{role}"].get(opt_id)
            if slug is None:
                raise UserError(f"{opt_id}: give its {role} font with --{role} {opt_id}=SLUG "
                                "(see vst.py fonts find)")
            _family(catalogue, slug)
            option["fonts"][role] = slug
        options.append(option)
    data = {"round": round_id, "fonts": "planned", "options": options}
    path = plan_path(ws, round_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    _write_atomic(path, _dump(data))
    return data


def _slugs(data: dict) -> list[str]:
    return sorted({s for o in data["options"] for s in o.get("fonts", {}).values()})


def _present(ws: Path, catalogue: dict, slug: str) -> bool:
    return fonts._present(Path(ws) / "kit" / "type" / slug, fonts._targets(_family(catalogue, slug)))


def font_question(ws: Path, data: dict) -> tuple[str, dict]:
    """(tell_client, next) after a plan: one question naming every direction and its fonts,
    or straight on to the marks when every font is already here."""
    catalogue = fonts.load_catalogue()
    rid = shlex.quote(data["round"])
    missing = [s for s in _slugs(data) if not _present(ws, catalogue, s)]
    draw = {"action": "make",
            "prompt": f"Draw each direction's mark as work/{rid}/a.svg, b.svg ... (a lockup "
                      f"as a-lockup.svg is optional), then run the command.",
            "command": f"vst.py directions sample {rid}"}
    if not missing:
        return (f"The {len(data['options'])} directions are planned and their fonts are "
                "already here. I'll draw the marks next.", draw)
    total = sum(fonts._total_bytes(_family(catalogue, s)) for s in missing)
    parts = []
    for opt in data["options"]:
        families = [_family(catalogue, opt["fonts"][r])["family"] for r in ("display", "text")]
        uniq = list(dict.fromkeys(families))
        parts.append(f"{opt['name']} uses {' and '.join(uniq)}")
    tell = ("Before I draw, the directions need free fonts: " + "; ".join(parts) + ". "
            f"That is {len(missing)} font famil{'y' if len(missing) == 1 else 'ies'}, "
            f"{fonts.size_text(total)} in all, from the google/fonts repository, free under the "
            "OFL. May I download them?")
    return tell, {"action": "ask", "prompt": "May I download these fonts?",
                  "if_yes": f"vst.py directions fonts {rid} --yes",
                  "if_no": f"vst.py directions fonts {rid} --stand-in"}


def get_fonts(ws: Path, round_id: str, yes: bool, stand_in: bool) -> dict:
    """Fetch every font in the plan after the client's yes, or record stand-in fonts."""
    ws = Path(ws)
    data = load_plan(ws, round_id)
    if data is None:
        raise UserError(f"no directions plan; run vst.py directions plan {round_id} first")
    if yes == stand_in:
        raise UserError("give --yes (the client agreed to the download) or --stand-in "
                        "(they did not)")
    fetched = []
    if yes:
        for slug in _slugs(data):
            result = fonts.fetch(ws, slug, True)
            fetched.append({"slug": slug, "family": result["family"],
                            "already": result["already"]})
    data["fonts"] = "fetched" if yes else "stand-in"
    _write_atomic(plan_path(ws, round_id), _dump(data))
    tell = ("The fonts are in the workspace. I'll draw the marks next." if yes else
            "I'll draw with stand-in fonts and say so on the board.")
    return {"round": round_id, "fonts": data["fonts"], "fetched": fetched,
            "tell_client": tell,
            "next": {"action": "make",
                     "prompt": f"Draw each direction's mark as work/{round_id}/a.svg, b.svg "
                               "... (a lockup as a-lockup.svg is optional), then run the "
                               "command.",
                     "command": f"vst.py directions sample {_quote(round_id)}"}}


def _name(ws: Path) -> str:
    try:
        brand = load_brand(ws / "brand.json")
    except UserError:
        brand = {}
    identity = brand.get("identity") if isinstance(brand.get("identity"), dict) else {}
    if isinstance(identity.get("name"), str) and identity["name"].strip():
        return identity["name"].strip()
    try:
        project = read_json(ws / "records" / "project.json")
    except UserError:
        project = {}
    if isinstance(project, dict) and isinstance(project.get("name"), str) and project["name"]:
        return project["name"]
    return ws.parent.name


def _weight(fam: dict, file_name: str) -> str:
    """The CSS font-weight of one file: a range for a variable font, else 700 for Bold."""
    weights = fam.get("weights") if isinstance(fam.get("weights"), list) else [400]
    if "[" in file_name:  # google/fonts names variable fonts like Family[wght].ttf
        return f"{min(weights)} {max(weights)}"
    return "700" if "bold" in file_name.lower() else "400"


def _faces(ws: Path, catalogue: dict, opt: dict, stand_in: bool) -> tuple[str, dict]:
    """@font-face rules for the direction's fonts, and the CSS stack for each role."""
    faces, stacks = [], {}
    for role in ("display", "text"):
        fam = _family(catalogue, opt["fonts"][role])
        fallback = STAND_IN.get(fam["genre"], "system-ui, sans-serif")
        folder = ws / "kit" / "type" / fam["slug"]
        if stand_in or not _present(ws, catalogue, fam["slug"]):
            stacks[role] = fallback
            continue
        for spec in fam["files"]:
            name = Path(spec["path"]).name
            fmt = "truetype" if name.lower().endswith(".ttf") else "opentype"
            style = "italic" if "italic" in name.lower() else "normal"
            url = "../../" + quote((folder / name).relative_to(ws).as_posix())
            faces.append(f'@font-face {{ font-family: "{fam["family"]}"; src: url("{url}") '
                         f'format("{fmt}"); font-weight: {_weight(fam, name)}; '
                         f'font-style: {style}; }}')
        stacks[role] = f'"{fam["family"]}", {fallback}'
    return "\n".join(sorted(set(faces))), stacks


def _mark(folder: Path, opt_id: str) -> tuple[str, str | None]:
    low = opt_id.lower()
    mark = folder / f"{low}.svg"
    if not mark.is_file() or mark.is_symlink():
        raise UserError(f"work/{folder.name}/{low}.svg is missing: draw direction {opt_id}'s "
                        "mark there first")
    lockup = folder / f"{low}-lockup.svg"
    return mark.name, (lockup.name if lockup.is_file() and not lockup.is_symlink() else None)


def sample_html(ws: Path, folder: Path, opt: dict, catalogue: dict, stand_in: bool) -> str:
    """One page: the logo on a card, a browser tab, a phone icon and the colours."""
    e = board.escape
    width, height = SAMPLE_SIZE
    colors = palette.make_palette(from_hex=opt["color"])["light"]
    faces, stack = _faces(ws, catalogue, opt, stand_in)
    mark, lockup = _mark(folder, opt["id"])
    name = _name(ws)
    logo = (f'<img class="lockup" src="{quote(lockup)}" alt="{e(name)} lockup">' if lockup else
            f'<div class="pair"><img class="mark" src="{quote(mark)}" alt="">'
            f'<span class="word">{e(name)}</span></div>')
    swatches = "".join(
        f'<div class="sw"><i style="background:{colors[r]}"></i><b>{e(r)}</b>'
        f'<span>{colors[r]}</span></div>'
        for r in ("primary", "accent", "background", "text"))
    fonts_line = " · ".join(dict.fromkeys(
        _family(catalogue, opt["fonts"][r])["family"] for r in ("display", "text")))
    if stand_in:
        fonts_line += " (stand-in fonts)"
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width={width}, initial-scale=1">
<title>{e(opt["id"])} · {e(opt["name"])}</title>
<style>
{faces}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; width: {width}px; height: {height}px; overflow: hidden; }}
body {{ background: {colors["background"]}; color: {colors["text"]};
        font: 16px/1.45 {stack["text"]}; padding: 40px 48px; display: grid;
        grid-template-columns: 1.1fr 0.9fr; gap: 40px; }}
.eyebrow {{ font-size: 13px; letter-spacing: 0.14em; text-transform: uppercase; font-weight: 700;
            color: {colors["primary"]}; margin: 0 0 16px; }}
.card {{ background: {colors["surface"]}; border-radius: 18px; padding: 28px 30px; }}
.lockup {{ display: block; width: 100%; max-height: 150px; object-fit: contain;
           object-position: left center; }}
.pair {{ display: flex; align-items: center; gap: 18px; }}
.mark {{ width: 96px; height: 96px; }}
.word {{ font: 44px/1.05 {stack["display"]}; font-weight: 700; }}
h1 {{ font: 34px/1.15 {stack["display"]}; font-weight: 700; margin: 26px 0 8px; }}
p {{ margin: 0 0 18px; max-width: 34em; }}
.btn {{ display: inline-block; background: {colors["primary"]}; color: {colors["on-primary"]};
        border-radius: 10px; padding: 12px 20px; font-weight: 700; }}
.link {{ margin-left: 18px; color: {colors["accent"]}; text-decoration: underline; }}
.fonts {{ margin-top: 22px; font-size: 13px; color: {colors["muted"]}; }}
.right {{ display: flex; flex-direction: column; gap: 22px; }}
.tab {{ display: flex; align-items: center; gap: 10px; background: #FFFFFF; border-radius: 10px;
        padding: 10px 14px; box-shadow: 0 6px 20px rgb(0 0 0 / 0.08); font: 14px system-ui,
        sans-serif; color: #202124; }}
.tab img {{ width: 16px; height: 16px; }}
.phone {{ display: flex; gap: 28px; align-items: flex-end; }}
.app {{ text-align: center; font: 13px system-ui, sans-serif; color: {colors["text"]}; }}
.app div {{ width: 120px; height: 120px; border-radius: 28px; background: {colors["primary"]};
            display: grid; place-items: center; margin-bottom: 8px; }}
.app.light div {{ background: #FFFFFF; box-shadow: 0 6px 20px rgb(0 0 0 / 0.08); }}
.app img {{ width: 76px; height: 76px; }}
.small img {{ width: 32px; height: 32px; }}
.sws {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; }}
.sw {{ font-size: 12px; }} .sw i {{ display: block; height: 54px; border-radius: 10px;
        border: 1px solid rgb(0 0 0 / 0.08); margin-bottom: 6px; }}
.sw b, .sw span {{ display: block; }}
</style></head>
<body>
<main>
<p class="eyebrow">{e(opt["id"])} · {e(opt["name"])}</p>
<div class="card">{logo}</div>
<h1>{e(name)}</h1>
<p>{e(opt.get("note") or "")}</p>
<span class="btn">Continue</span><span class="link">Learn more</span>
<p class="fonts">{e(fonts_line)}</p>
</main>
<aside class="right">
<div class="tab"><img src="{quote(mark)}" alt="">{e(name)}</div>
<div class="phone">
<div class="app"><div><img src="{quote(mark)}" alt=""></div>{e(name)}</div>
<div class="app light"><div><img src="{quote(mark)}" alt=""></div>{e(name)}</div>
<div class="app small"><div style="width:60px;height:60px;border-radius:14px"><img src="{quote(mark)}" alt=""></div>32 px</div>
</div>
<div class="sws">{swatches}</div>
</aside>
</body></html>
'''


def make_samples(ws: Path, round_id: str) -> dict:
    """Render work/<round>/<id>-sample.png for every planned direction, then hand over the
    exact round command, names and notes filled in from the plan."""
    ws = Path(ws)
    data = load_plan(ws, round_id)
    if data is None:
        raise UserError(f"no directions plan; run vst.py directions plan {round_id} first")
    folder = board.round_folder(ws, round_id)
    catalogue = fonts.load_catalogue()
    stand_in = data.get("fonts") == "stand-in"
    for opt in data["options"]:
        _mark(folder, opt["id"])  # every mark first, so nothing is half made
    images = []
    for opt in data["options"]:
        low = opt["id"].lower()
        html = board.round_output(ws, round_id, f"{low}-sample.html")
        png = board.round_output(ws, round_id, f"{low}-sample.png")
        html.write_text(sample_html(ws, folder, opt, catalogue, stand_in), encoding="utf-8")
        render.html_to_png(html, png, *SAMPLE_SIZE)
        images.append(f"work/{round_id}/{png.name}")
    return {"round": round_id, "images": images, "fonts": data.get("fonts"),
            "tell_client": "Each direction is drawn and shown in use. I'll check them before "
                           "you see them.",
            "next": {"action": "run", "command": round_command(data),
                     "then": f"vst.py round finish {_quote(round_id)}"}}


def _quote(value: str) -> str:
    """One shell word: the command is meant to be copied into a shell as it is."""
    return shlex.quote(value)


def round_command(data: dict) -> str:
    """The exact `round new` for the plan; only the recommendation is left to choose."""
    rid = _quote(data["round"])
    parts = [f"vst.py round new {rid} --gate directions --question {_quote(QUESTION)}"]
    if data.get("fonts") == "stand-in":
        parts.append("--context " + _quote("Three directions, each shown in use. The fonts "
                                           "are stand-ins until you agree to the download."))
    for opt in data["options"]:
        low = opt["id"].lower()
        parts.append(f"--option {opt['id']}={low}.svg --label {_quote(opt['id'] + '=' + opt['name'])}"
                     f" --image {opt['id']}={low}-sample.png")
        if opt.get("note"):
            parts.append(f"--note {_quote(opt['id'] + '=' + opt['note'])}")
    parts.append('--recommendation <ID> --why "<why it fits the brief>"')
    return " ".join(parts)


def check_labels(ws: Path, round_id: str, labels: dict[str, str]) -> dict[str, str]:
    """Labels for `round new`: from the plan when it exists, and never different from it."""
    data = load_plan(ws, round_id)
    if data is None:
        return labels
    planned = {o["id"]: o["name"] for o in data["options"] if isinstance(o, dict)}
    for opt_id, label in labels.items():
        if opt_id in planned and label != planned[opt_id]:
            raise UserError(f"{opt_id} is named {planned[opt_id]!r} in work/{round_id}/{PLAN}, "
                            f"not {label!r}; the client already heard that name")
    return {**planned, **labels}

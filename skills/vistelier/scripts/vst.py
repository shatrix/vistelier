#!/usr/bin/env python3
"""Vistelier CLI. Every subcommand prints one JSON object on stdout."""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from vistelier import VERSION, cli_util  # noqa: E402


FOUND = "project folder (default: the current folder; inside brand/, the project that holds it)"
NOT_FOUND = ("no Vistelier workspace found; run this from your project folder (the one that "
             "holds brand/), or run: vst.py init")


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        cli_util.fail(message[0].upper() + message[1:])


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(prog="vst.py", description="Vistelier command-line tool")
    sub = parser.add_subparsers(dest="command", metavar="COMMAND", required=True)
    sub.add_parser("version", help="print the Vistelier version")
    init = sub.add_parser("init", help="create the brand workspace in a project")
    init.add_argument("--project", default=".", help="project folder (default: current)")
    init.add_argument("--folder", help="workspace folder name (default: brand)")
    init.add_argument("--name", default="", help="project name (default: folder name)")
    tokens = sub.add_parser("tokens", help="write design tokens from brand.json to kit/tokens/")
    tokens.add_argument("--approved", action="store_true",
                        help="also run the approval checks (required roles, a licensed type "
                             "family, contrast pairs)")
    tokens.add_argument("--project", default=None, help=FOUND)
    for name, text in (("lock", "lock an approved brand part"),
                       ("unlock", "unlock a brand part")):
        p = sub.add_parser(name, help=text)
        p.add_argument("part", help="brand part, such as colors or logo")
        if name == "lock":
            p.add_argument("--note", required=True, help="why it is approved")
        p.add_argument("--project", default=None, help=FOUND)
    pal = sub.add_parser("palette", help="build a colour palette with guaranteed contrast")
    pal.add_argument("--mood", help="one of: calm, bold, warm, fresh, serious, playful, "
                                    "natural, luxurious")
    pal.add_argument("--from", dest="from_hex", metavar="HEX", help="a starting colour, #RRGGBB")
    pal.add_argument("--neutral", metavar="HEX",
                     help="a colour, #RRGGBB, that tints the neutrals (background, surface, "
                          "text, muted) instead of the starting colour")
    pal.add_argument("--write", action="store_true", help="save the palette into brand.json")
    pal.add_argument("--project", default=None, help=FOUND)
    fontp = sub.add_parser("fonts", help="find and fetch open-licence fonts")
    fsub = fontp.add_subparsers(dest="fonts_command", metavar="COMMAND", required=True)
    ffind = fsub.add_parser("find", help="list catalogue fonts, optionally by script or genre")
    ffind.add_argument("--script", help="writing system, such as latin or arabic")
    ffind.add_argument("--genre", help="sans, serif, display, script, mono, kufi, naskh or ruqaa")
    ffetch = fsub.add_parser("fetch", help="download a font family after the client agreed")
    ffetch.add_argument("slug", help="font slug from fonts find")
    ffetch.add_argument("--role", help="also set this brand role: display, text or mono")
    ffetch.add_argument("--yes", action="store_true",
                        help="the client agreed to the download")
    ffetch.add_argument("--project", default=None, help=FOUND)
    brandp = sub.add_parser("brand", help="write routine brand.json fields safely")
    bsub = brandp.add_subparsers(dest="brand_command", metavar="COMMAND", required=True)
    bi = bsub.add_parser("identity", help="set the name, spelling, tagline or story")
    for flag in ("name", "spelling", "tagline", "story"):
        bi.add_argument(f"--{flag}", default=None)
    bi.add_argument("--project", default=None, help=FOUND)
    blogo = bsub.add_parser("logo", help="register a logo variant or its rules")
    lsub = blogo.add_subparsers(dest="logo_command", metavar="COMMAND", required=True)
    ladd = lsub.add_parser("add", help="register an existing logo file")
    ladd.add_argument("name")
    ladd.add_argument("--svg", required=True)
    ladd.add_argument("--png")
    ladd.add_argument("--pdf")
    ladd.add_argument("--project", default=None, help=FOUND)
    lrules = lsub.add_parser("rules", help="set clear space and smallest size")
    lrules.add_argument("--clear-space")
    lrules.add_argument("--min-size", type=int)
    lrules.add_argument("--project", default=None, help=FOUND)
    btype = bsub.add_parser("type-scale", help="set the typography scale in pixels")
    btype.add_argument("sizes", help="comma-separated sizes, such as 14,16,20,28,40")
    btype.add_argument("--project", default=None, help=FOUND)
    bvoice = bsub.add_parser("voice", help="set voice traits, use and avoid lines")
    for flag in ("tone", "use", "avoid"):
        bvoice.add_argument(f"--{flag}", action="append", default=None,
                            help=f"comma-separated {flag} lines (repeatable)")
    bvoice.add_argument("--project", default=None, help=FOUND)
    bcheck = bsub.add_parser("check", help="report brand.json problems and empty kit fields")
    bcheck.add_argument("--project", default=None, help=FOUND)
    dirp = sub.add_parser("directions", help="plan, fetch fonts for and sample the directions")
    dsub = dirp.add_subparsers(dest="directions_command", metavar="COMMAND", required=True)
    dplan = dsub.add_parser("plan", help="fix each direction's name, colour and fonts first")
    dplan.add_argument("round")
    dplan.add_argument("--name", action="append", default=[], metavar="ID=NAME")
    dplan.add_argument("--note", action="append", default=[], metavar="ID=NOTE")
    dplan.add_argument("--color", action="append", default=[], metavar="ID=HEX")
    dplan.add_argument("--display", action="append", default=[], metavar="ID=SLUG")
    dplan.add_argument("--text", action="append", default=[], metavar="ID=SLUG")
    dplan.add_argument("--project", default=None, help=FOUND)
    dfonts = dsub.add_parser("fonts", help="fetch the plan's fonts after a yes, or use stand-ins")
    dfonts.add_argument("round")
    dfonts.add_argument("--yes", action="store_true", help="the client agreed to the download")
    dfonts.add_argument("--stand-in", action="store_true", help="the client said no")
    dfonts.add_argument("--project", default=None, help=FOUND)
    dsample = dsub.add_parser("sample", help="render each direction's applied sample")
    dsample.add_argument("round")
    dsample.add_argument("--project", default=None, help=FOUND)
    markp = sub.add_parser("mark", help="start a mark from a code-drawn shape on a grid")
    msub = markp.add_subparsers(dest="mark_command", metavar="COMMAND", required=True)
    mstart = msub.add_parser("start", help="write a starting shape and its construction grid")
    mstart.add_argument("round")
    mstart.add_argument("option", help="the option letter, such as A")
    mstart.add_argument("--method", required=True,
                        help="grid, monogram, emblem or abstract (see logo-methods.md)")
    mstart.add_argument("--color", help="fill colour (default: the planned or main colour)")
    mstart.add_argument("--project", default=None, help=FOUND)
    roundp = sub.add_parser("round", help="create, finish or show a round")
    rsub = roundp.add_subparsers(dest="round_command", metavar="COMMAND", required=True)
    rnew = rsub.add_parser("new", help="write a valid round.json from option flags")
    rnew.add_argument("round")
    rnew.add_argument("--gate", required=True)
    rnew.add_argument("--question", required=True)
    rnew.add_argument("--context")
    rnew.add_argument("--option", action="append", default=[], metavar="ID=FILE")
    rnew.add_argument("--label", action="append", default=[], metavar="ID=LABEL")
    rnew.add_argument("--note", action="append", default=[], metavar="ID=NOTE")
    rnew.add_argument("--image", action="append", default=[], metavar="ID=FILE")
    rnew.add_argument("--recommendation")
    rnew.add_argument("--why", default="")
    rnew.add_argument("--project", default=None, help=FOUND)
    rfinish = rsub.add_parser("finish", help="build sheet, checks, review template and board")
    rfinish.add_argument("round")
    rfinish.add_argument("--project", default=None, help=FOUND)
    rshow = rsub.add_parser("show", help="rebuild the board for a round")
    rshow.add_argument("round")
    rshow.add_argument("--project", default=None, help=FOUND)
    reviewp = sub.add_parser("review", help="show machine facts and review questions")
    reviewp.add_argument("round")
    reviewp.add_argument("--project", default=None, help=FOUND)
    critiquep = sub.add_parser("critique", help="write the round critique in the expected format")
    critiquep.add_argument("round")
    critiquep.add_argument("--verdict", required=True, help="ready or fix")
    critiquep.add_argument("--note", required=True)
    critiquep.add_argument("--scores")
    critiquep.add_argument("--checked")
    critiquep.add_argument("--force", action="store_true",
                           help="write ready despite machine problems (the note says why)")
    critiquep.add_argument("--project", default=None, help=FOUND)
    kitp = sub.add_parser("kit", help="draft, check or approve the brand kit")
    ksub = kitp.add_subparsers(dest="kit_command", metavar="COMMAND", required=True)
    kdraft = ksub.add_parser("draft", help="build the brand sheet, launch draft and guidelines draft")
    kdraft.add_argument("--round")
    kdraft.add_argument("--project", default=None, help=FOUND)
    kcheck = ksub.add_parser("check", help="report missing kit fields and artifacts")
    kcheck.add_argument("--project", default=None, help=FOUND)
    kapprove = ksub.add_parser("approve", help="the explicit post-yes build: tokens, locks, launch, guidelines")
    kapprove.add_argument("--said", required=True, help="what the client approved, in their words")
    kapprove.add_argument("--why", default="")
    kapprove.add_argument("--round")
    kapprove.add_argument("--project", default=None, help=FOUND)
    handoverp = sub.add_parser("handover", help="write the handover summary, READMEs and rebuild script")
    handoverp.add_argument("--project", default=None, help=FOUND)
    packagep = sub.add_parser("package", help="list and run a package after the kit")
    psub = packagep.add_subparsers(dest="package_command", metavar="COMMAND", required=True)
    plist = psub.add_parser("list", help="show the packages for this project")
    plist.add_argument("--type", help="project type, such as game")
    plist.add_argument("--project", default=None, help=FOUND)
    pstart = psub.add_parser("start", help="start a package round")
    pstart.add_argument("package")
    pstart.add_argument("--round", required=True)
    pstart.add_argument("--screenshot", action="append", default=[], metavar="FILE")
    pstart.add_argument("--caption", help="a short headline; social posts with no "
                        "screenshot or photo are made from the logo, colours and this line")
    pstart.add_argument("--copy", metavar="FILE", help="JSON copy for landing-page or "
                        "one-page-pdf: headline, subhead, points, cta, cta_url, footer")
    pstart.add_argument("--project", default=None, help=FOUND)
    pfinish = psub.add_parser("finish", help="build the first piece")
    pfinish.add_argument("package")
    pfinish.add_argument("--project", default=None, help=FOUND)
    papprove = psub.add_parser("approve", help="approve the first piece and build the rest")
    papprove.add_argument("package")
    papprove.add_argument("--said", required=True)
    papprove.add_argument("--project", default=None, help=FOUND)
    pskip = psub.add_parser("skip", help="the client does not want this package now")
    pskip.add_argument("package")
    pskip.add_argument("--said", default="", help="the client's own words, for the record")
    pskip.add_argument("--project", default=None, help=FOUND)
    pstop = psub.add_parser("stop", help="the client wants no more packages now (\"stop here\")")
    pstop.add_argument("--said", required=True, help="the client's own words")
    pstop.add_argument("--project", default=None, help=FOUND)
    pcheck = psub.add_parser("check", help="report package state and files")
    pcheck.add_argument("package")
    pcheck.add_argument("--project", default=None, help=FOUND)
    capturep = sub.add_parser("capture", help="capture a local page with the browser")
    capturep.add_argument("source")
    capturep.add_argument("--out", required=True)
    capturep.add_argument("--width", type=int, default=1280)
    capturep.add_argument("--height", type=int, default=720)
    capturep.add_argument("--wait-ms", type=int, default=500)
    capturep.add_argument("--project", default=None, help=FOUND)
    applyp = sub.add_parser("apply", help="plan, run or undo a product brand change")
    asub = applyp.add_subparsers(dest="apply_command", metavar="COMMAND", required=True)
    aplan = asub.add_parser("plan", help="write a plan and diff; touch no product file")
    aplan.add_argument("--round", required=True)
    aplan.add_argument("--file", action="append", default=[], metavar="TARGET=SOURCE")
    aplan.add_argument("--project", default=None, help=FOUND)
    arun = asub.add_parser("run", help="apply an approved plan")
    arun.add_argument("--round", required=True)
    arun.add_argument("--said", required=True)
    arun.add_argument("--project", default=None, help=FOUND)
    aundo = asub.add_parser("undo", help="restore the backups")
    aundo.add_argument("--round", required=True)
    aundo.add_argument("--force", action="store_true")
    aundo.add_argument("--project", default=None, help=FOUND)
    check = sub.add_parser("check", help="report locked parts that changed; exits 1 if any")
    check.add_argument("--project", default=None, help=FOUND)
    status = sub.add_parser("status", help="show the studio's step, gates and resume point")
    status.add_argument("--brief", action="store_true",
                        help="only the step, the resume line, tell_client and next")
    step = sub.add_parser("step", help="move the studio to a step")
    step.add_argument("step", help="step name, such as logo")
    step.add_argument("--question", help="the open question the studio waits on")
    step.add_argument("--mode", help="quick or full")
    step.add_argument("--round", help="the current round id, such as logo-r02")
    decide = sub.add_parser("decide", help="record a decision in decisions.json and journal.md")
    decide.add_argument("--gate", required=True, help="gate, such as logo")
    decide.add_argument("--chosen", required=True, help="what was chosen")
    decide.add_argument("--why", required=True, help="why it was chosen")
    decide.add_argument("--said", default="", help="what the client said")
    decide.add_argument("--shown", default="", help="options shown, comma-separated")
    decide.add_argument("--rejected-json", default="[]",
                        help='rejected options, JSON like [{"option": "A", "why": "busy"}]')
    scan = sub.add_parser("scan", help="scan the project and guess its type")
    envp = sub.add_parser("env", help="detect installed tools and route each capability")
    board = sub.add_parser("board", help="build the studio board, board/index.html")
    board.add_argument("--round", help="round id (default: the current round, else the welcome board)")
    board.add_argument("--open", action="store_true", help="open the board in the browser")
    sheetp = sub.add_parser("sheet", help="build the contact sheet of a round's marks")
    sheetp.add_argument("round", help="round id, such as logo-r01")
    sheetp.add_argument("--brand", action="store_true",
                        help="build the one-page brand sheet, work/ROUND/brand-sheet.html, "
                             "from brand.json instead")
    tilesp = sub.add_parser("tiles", help="build the taste tiles page of a round, work/ROUND/taste.html")
    tilesp.add_argument("round", help="round id, such as taste-r01")
    tilesp.add_argument("--count", type=int, default=9, help="how many tiles, 6 to 9 (default: 9)")
    neighp = sub.add_parser("neighbours", help="show a mark among its neighbours, work/ROUND/neighbours.html")
    neighp.add_argument("round", help="round id, such as logo-r01")
    neighp.add_argument("--mark", action="append", default=[], metavar="FILE",
                        help="the mark to test, an SVG or PNG in work/ROUND/ or kit/logo/ (repeatable)")
    tastep = sub.add_parser("taste", help="record which taste tiles felt right and wrong")
    tastep.add_argument("round", help="round id, such as taste-r01")
    tastep.add_argument("--right", default="", help="letters that felt right, such as A,C")
    tastep.add_argument("--wrong", default="", help="letters that felt wrong, such as F")
    tastep.add_argument("--note", help="what the client said, in their words")
    qap = sub.add_parser("qa", help="check delivered files (size, PNG dimensions, SVG text)")
    qap.add_argument("files", nargs="+", metavar="FILE", help="files to check")
    qap.add_argument("--width", type=int, help="expected PNG width in pixels")
    qap.add_argument("--height", type=int, help="expected PNG height in pixels")
    qap.add_argument("--no-text", action="store_true",
                     help="SVG files must have no <text> (letters turned into outlines)")
    exportp = sub.add_parser("export", help="export delivery files from the locked brand")
    esub = exportp.add_subparsers(dest="export_command", metavar="COMMAND", required=True)
    launchp = esub.add_parser("launch", help="favicons, app icons, link preview, README headers, banners")
    launchp.add_argument("--draft", action="store_true",
                         help="build a draft into work/ROUND/launch/ to show the client; "
                              "needs no lock and never touches deliveries/")
    launchp.add_argument("--round", help="round id for --draft (default: the current round)")
    launchp.add_argument("--project", default=None, help=FOUND)
    guidep = sub.add_parser("guidelines", help="build the brand guidelines, kit/guidelines/index.html")
    guidep.add_argument("--draft", action="store_true",
                        help="build a draft into work/ROUND/guidelines/ to show the client; "
                             "needs no lock and never touches kit/")
    guidep.add_argument("--round", help="round id for --draft (default: the current round)")
    lintp = sub.add_parser("lint", help="find colours in deliveries/ and kit/ that are not brand colours")
    auditp = sub.add_parser("audit", help="report workspace slips before the handover; exits 1 on problems")
    startp = sub.add_parser("start", help="studio step 0: workspace, scan, tools and welcome board")
    startp.add_argument("--folder", help="workspace folder name (default: brand)")
    startp.add_argument("--mode", help="quick or full (default: quick for a new workspace)")
    startp.add_argument("--open", action="store_true", help="open the board in the browser")
    for p in (startp, qap):
        p.add_argument("--project", default=".", help="project folder (default: current)")
    for p in (status, step, decide, scan, envp, board, sheetp, tilesp, neighp, tastep, lintp,
              guidep, auditp):
        p.add_argument("--project", default=None, help=FOUND)
    return parser


def _split(text: str) -> list[str]:
    return [item.strip() for item in text.split(",") if item.strip()]


def _rejected(text: str) -> list[dict]:
    try:
        rejected = json.loads(text)
    except json.JSONDecodeError as e:
        raise cli_util.UserError(
            f"--rejected-json is not valid JSON: {e.msg} (column {e.colno})") from None
    if not isinstance(rejected, list) or not all(isinstance(r, dict) for r in rejected):
        raise cli_util.UserError("--rejected-json must be a list of objects")
    return rejected


SKILL_DIR = Path(__file__).resolve().parent.parent


def _check_not_skill(project: Path) -> None:
    """The workspace belongs in the client's project, never in this skill's own folder."""
    if project == SKILL_DIR or SKILL_DIR in project.parents:
        raise cli_util.UserError(
            f"{project} is the skill's own folder; run vst.py from the client's project "
            "folder, or pass --project")


def _find_ws(project_arg: str | None) -> Path:
    """The workspace of --project, or, without it, of the current folder. Run from inside a
    workspace folder (brand/ or below it), it is that workspace: a parent is used only when the
    current folder is inside the parent's own workspace and the current user owns it, so a
    brand/ in some unrelated folder above (/tmp, home) is never picked up."""
    from vistelier import workspace
    if project_arg is not None:
        project = Path(project_arg).resolve()
        if not project.is_dir():
            raise cli_util.UserError(f"{project_arg}: not a folder")
    else:
        project = Path.cwd().resolve()
    _check_not_skill(project)
    ws = workspace.find_workspace(project)
    if ws is not None:
        return ws
    if project_arg is None:
        for parent in project.parents:
            ws = workspace.find_workspace(parent)
            if ws is None:
                continue
            if project.is_relative_to(ws.resolve()) and os.stat(ws).st_uid == os.getuid():
                return ws
            break  # the nearest workspace above does not hold the current folder
    raise cli_util.UserError(NOT_FOUND)


def _after_kit(ws, st: dict, tell: str, next_action: dict) -> tuple[str, dict]:
    """Once the kit is approved, the next action is one package offer, not a goodbye."""
    from vistelier import journey, kit, packages
    locks = st.get("locks") if isinstance(st.get("locks"), dict) else {}
    if not all(part in locks for part in kit.LOCK_PARTS):
        return tell, next_action
    if st.get("step") not in ("system", "packages", "handover"):
        return tell, next_action
    question = st.get("open_question")
    if question and question != journey.HANDOVER_QUESTION:
        return tell, next_action
    return packages.next_after_kit(ws) or (tell, next_action)


def main(argv=None) -> None:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "version":
            cli_util.emit(version=VERSION)
        if args.command == "init":
            from vistelier import workspace
            project = Path(args.project).resolve()
            if not project.is_dir():
                raise cli_util.UserError(f"{args.project}: not a folder")
            _check_not_skill(project)
            ws, created = workspace.init_with_report(project, args.folder, args.name)
            cli_util.emit(workspace=str(ws), created=created)
        if args.command == "start":
            from vistelier import start
            project = Path(args.project).resolve()
            if not project.is_dir():
                raise cli_util.UserError(f"{args.project}: not a folder")
            _check_not_skill(project)
            cli_util.emit(**start.start(project, args.folder, args.open, args.mode))
        if args.command == "tokens":
            from vistelier import brandfile, tokens
            ws = _find_ws(args.project)
            project = ws.parent
            brand = brandfile.load_brand(ws / "brand.json")
            errors = brandfile.validate_brand(brand, "approved" if args.approved else "draft")
            if errors:
                raise cli_util.UserError("brand.json has problems: " + "; ".join(errors))
            written = tokens.write_tokens(brand, ws / "kit" / "tokens")
            cli_util.emit(files=[p.relative_to(project).as_posix() for p in written])
        if args.command == "palette":
            from vistelier import palette
            result = palette.make_palette(args.mood, args.from_hex, args.neutral)
            if args.write:
                palette.write_palette(_find_ws(args.project), result)
            cli_util.emit(written=args.write, **result)
        if args.command == "fonts":
            from vistelier import fonts
            if args.fonts_command == "find":
                if args.genre is not None and args.genre not in fonts.GENRES:
                    raise cli_util.UserError(
                        f"{args.genre!r} is not a genre; choose one of: " + ", ".join(fonts.GENRES))
                cli_util.emit(families=fonts.find(fonts.load_catalogue(), args.script, args.genre))
            ws = _find_ws(args.project)
            cli_util.emit(**fonts.fetch(ws, args.slug, args.yes, args.role))
        if args.command == "brand":
            from vistelier import brandops
            ws = _find_ws(args.project)
            if args.brand_command == "identity":
                cli_util.emit(identity=brandops.set_identity(
                    ws, args.name, args.spelling, args.tagline, args.story))
            if args.brand_command == "logo":
                if args.logo_command == "add":
                    cli_util.emit(variant=brandops.add_logo_variant(
                        ws, args.name, args.svg, args.png, args.pdf))
                cli_util.emit(rules=brandops.set_logo_rules(ws, args.clear_space, args.min_size))
            if args.brand_command == "type-scale":
                try:
                    sizes = [int(x) for x in _split(args.sizes)]
                except ValueError:
                    raise cli_util.UserError("type sizes must be whole numbers, such as 14,16,20")
                cli_util.emit(scale=brandops.set_type_scale(ws, sizes))
            if args.brand_command == "voice":
                values = {key: [x for group in (getattr(args, key) or [])
                                for x in _split(group)]
                          for key in ("tone", "use", "avoid")}
                cli_util.emit(voice=brandops.set_voice(
                    ws, values["tone"] or None, values["use"] or None,
                    values["avoid"] or None))
            result = brandops.check_brand(ws)
            cli_util.emit(code=1 if result["problems"] else 0, **result)
        if args.command == "directions":
            from vistelier import directions
            ws = _find_ws(args.project)
            if args.directions_command == "plan":
                data = directions.make_plan(ws, args.round, args.name, args.note, args.color,
                                            args.display, args.text)
                tell, next_action = directions.font_question(ws, data)
                cli_util.emit(plan=f"work/{args.round}/{directions.PLAN}",
                              directions=[{"id": o["id"], "name": o["name"]}
                                          for o in data["options"]],
                              tell_client=tell, next=next_action)
            if args.directions_command == "fonts":
                cli_util.emit(**directions.get_fonts(ws, args.round, args.yes, args.stand_in))
            cli_util.emit(**directions.make_samples(ws, args.round))
        if args.command == "mark":
            from vistelier import marks
            cli_util.emit(**marks.start(_find_ws(args.project), args.round, args.option,
                                        args.method, args.color))
        if args.command == "round":
            from vistelier import rounds
            ws = _find_ws(args.project)
            if args.round_command == "new":
                data = rounds.new_round(ws, args.round, args.gate, args.question, args.context,
                                        args.option, args.label, args.note, args.image,
                                        args.recommendation, args.why)
                cli_util.emit(round=data,
                              tell_client="The round is saved. I'll build the sheet and checks.",
                              next={"action": "run",
                                    "command": f"vst.py round finish {args.round}"})
            if args.round_command == "finish":
                result = rounds.finish_round(ws, args.round)
                cli_util.emit(**result,
                              tell_client="The options are ready to review before I show them.",
                              next={"action": "run", "command": f"vst.py review {args.round}"})
            result = rounds.show_round(ws, args.round)
            cli_util.emit(**result)
        if args.command == "review":
            from vistelier import review
            ws = _find_ws(args.project)
            result = review.build_review(ws, args.round)
            path = review.write_review(ws, args.round)
            result["review"] = path.relative_to(ws).as_posix()
            cli_util.emit(**result,
                          tell_client="I'm checking the round before showing it.",
                          next={"action": "review",
                                "prompt": (f"Look at {result['look']} once: every option "
                                           "at real sizes, on dark and as a silhouette. "
                                           if result.get("look") else "")
                                          + "Answer the questions above, then run one of these.",
                                "if_ready": f"vst.py critique {args.round} --verdict ready "
                                            "--note \"<what you checked>\"",
                                "if_fix": f"vst.py critique {args.round} --verdict fix "
                                          "--note \"<the one fix>\""})
        if args.command == "critique":
            from vistelier import review
            ws = _find_ws(args.project)
            result = review.write_critique(ws, args.round, args.verdict, args.note,
                                           args.scores, args.checked, args.force)
            cli_util.emit(**result,
                          tell_client="The round is reviewed. I'll show it on the board.",
                          next={"action": "run", "command": f"vst.py board --round {args.round}"})
        if args.command == "kit":
            from vistelier import kit
            ws = _find_ws(args.project)
            if args.kit_command == "check":
                result = kit.check_kit(ws)
                cli_util.emit(code=1 if result["problems"] else 0, **result)
            if args.kit_command == "draft":
                result = kit.draft(ws, args.round)
                cli_util.emit(**result,
                              tell_client="The kit is ready for you to approve. I recommend "
                                          "approving; you decide.",
                              next={"action": "ask",
                                    "prompt": "Do you approve this kit?",
                                    "if_yes": 'vst.py kit approve --said "<their words>"',
                                    "if_no": 'vst.py step system --question "What would you '
                                             'change in the kit?"'})
            result = kit.approve(ws, args.said, args.why, args.round)
            from vistelier import packages
            offer_next = packages.next_after_kit(ws)
            if offer_next:
                tell, next_action = offer_next
                tell = "The kit is approved, locked and built. " + tell.removeprefix(
                    "The kit is done. ")
            else:
                tell = "The kit is approved, locked and built."
                next_action = {"action": "step", "step": "handover",
                               "command": packages.HANDOVER_STEP, "then": "vst.py handover"}
            cli_util.emit(**result, tell_client=tell, next=next_action)
        if args.command == "handover":
            from vistelier import handover
            ws = _find_ws(args.project)
            cli_util.emit(**handover.generate(ws))
        if args.command == "package":
            from vistelier import packages
            ws = _find_ws(args.project)
            if args.package_command == "list":
                entries = packages.entries(ws, args.type)
                cli_util.emit(packages=entries, offer=packages.offer(ws, args.type))
            if args.package_command == "start":
                cli_util.emit(**packages.start(ws, args.package, args.round,
                                               args.screenshot, args.caption, args.copy))
            if args.package_command == "finish":
                cli_util.emit(**packages.finish(ws, args.package))
            if args.package_command == "approve":
                cli_util.emit(**packages.approve(ws, args.package, args.said))
            if args.package_command == "skip":
                cli_util.emit(**packages.skip(ws, args.package, args.said))
            if args.package_command == "stop":
                cli_util.emit(**packages.stop(ws, args.said))
            result = packages.check(ws, args.package)
            cli_util.emit(code=1 if result["problems"] else 0, **result)
        if args.command == "capture":
            from vistelier import capture, qa, workspace
            ws = _find_ws(args.project)
            # work/x.png and brand/work/x.png both mean the same file
            out = workspace.out_path(ws, args.out)
            if not out.resolve().is_relative_to(ws.resolve()):
                raise cli_util.UserError(
                    f"--out must be inside the workspace, such as work/<round>/{Path(args.out).name}")
            source = args.source
            if not source.startswith(("http://", "https://")):
                source = str(workspace.in_path(ws, source))
            result = capture.capture(source, out, args.width, args.height, args.wait_ms)
            result["source"] = args.source
            result["out"] = out.resolve().relative_to(ws.resolve()).as_posix()
            problems = qa.check_png(out, args.width, args.height, root=ws.parent)
            cli_util.emit(code=1 if problems else 0, **result, problems=problems)
        if args.command == "apply":
            from vistelier import apply
            ws = _find_ws(args.project)
            if args.apply_command == "plan":
                cli_util.emit(**apply.plan(ws, args.round, args.file))
            if args.apply_command == "run":
                cli_util.emit(**apply.run(ws, args.round, args.said))
            cli_util.emit(**apply.undo(ws, args.round, args.force))
        if args.command in ("lock", "unlock", "check"):
            from vistelier import locks
            ws = _find_ws(args.project)
            if args.command == "lock":
                cli_util.emit(part=args.part, lock=locks.lock_part(ws, args.part, args.note))
            if args.command == "unlock":
                locks.unlock_part(ws, args.part)
                cli_util.emit(part=args.part)
            violations = locks.check_locks(ws)
            # still a normal report, but build scripts stop on exit 1
            cli_util.emit(violations=violations, code=1 if violations else 0)
        if args.command == "scan":
            from vistelier import scan, state
            ws = _find_ws(args.project)
            result = scan.scan_project(ws.parent, {ws})
            state.write_record(ws / "records" / "project.json", result)
            cli_util.emit(**result)
        if args.command == "env":
            from vistelier import env, state
            ws = _find_ws(args.project)
            result = env.environment(env.load_routing())
            state.write_record(ws / "records" / "environment.json", result)
            cli_util.emit(**result)
        if args.command == "board":
            from vistelier import board
            ws = _find_ws(args.project)
            path, warnings = board.build_board(ws, args.round)
            fields = {"board": str(path), "warnings": warnings}
            if args.open:
                fields["opened"] = board.open_board(path)
            cli_util.emit(**fields)
        if args.command == "sheet":
            from vistelier import sheet
            ws = _find_ws(args.project)
            build = sheet.build_brand_sheet if args.brand else sheet.build_sheet
            path, warnings = build(ws, args.round)
            cli_util.emit(sheet=str(path), warnings=warnings)
        if args.command in ("tiles", "taste"):
            from vistelier import tiles
            ws = _find_ws(args.project)
            if args.command == "tiles":
                path, warnings = tiles.build_tiles(ws, args.round, args.count)
                mapping = cli_util.read_json(path.parent / "tiles.json")
                cli_util.emit(page=path.relative_to(ws).as_posix(), tiles=mapping,
                              warnings=warnings)
            cli_util.emit(taste=tiles.record_taste(ws, args.round, _split(args.right),
                                                   _split(args.wrong), args.note))
        if args.command == "neighbours":
            from vistelier import neighbours
            ws = _find_ws(args.project)
            path, info, warnings = neighbours.build_neighbours(ws, args.round, args.mark)
            cli_util.emit(page=path.relative_to(ws).as_posix(), warnings=warnings, **info)
        if args.command == "qa":
            from vistelier import qa
            project = Path(args.project).resolve()
            if not project.is_dir():
                raise cli_util.UserError(f"{args.project}: not a folder")
            results = {}
            for name in args.files:
                # relative names are taken from --project, then from the current folder
                path = qa.locate(project, name)
                if not os.path.lexists(path):
                    from vistelier import workspace
                    ws = workspace.find_workspace(project) or (
                        project if workspace.find_workspace(project.parent) == project else None)
                    if ws is not None:  # kit/x.svg from the project, brand/kit/x.svg from brand/
                        path = workspace.in_path(ws, name)
                if path.suffix.lower() == ".png":
                    problems = qa.check_png(path, args.width, args.height, root=project)
                elif path.suffix.lower() == ".ico":
                    problems = qa.check_ico(path, [16, 32, 48], root=project)
                else:
                    problems = qa.check_file(path, root=project)
                    if not problems and args.no_text and path.suffix.lower() == ".svg" \
                            and qa.svg_has_text(path, root=project):
                        problems.append("has <text>; convert the letters to outlines")
                results[name] = problems
            cli_util.emit(results=results, code=1 if any(results.values()) else 0)
        if args.command == "export":
            from vistelier import launch
            result = launch.export_launch(_find_ws(args.project), args.draft, args.round)
            cli_util.emit(code=1 if result["problems"] else 0, **result)
        if args.command == "guidelines":
            from vistelier import guidelines
            cli_util.emit(**guidelines.build_guidelines(_find_ws(args.project), args.draft,
                                                        args.round))
        if args.command == "audit":
            from vistelier import audit
            result = audit.audit(_find_ws(args.project))
            cli_util.emit(code=1 if result["problems"] else 0, **result)
        if args.command == "lint":
            from vistelier import lint
            findings = lint.lint_workspace(_find_ws(args.project))
            cli_util.emit(findings=findings, code=1 if findings else 0)
        if args.command in ("status", "step", "decide"):
            from vistelier import journey, services, state
            ws = _find_ws(args.project)
            if args.command == "step":
                st = state.set_step(ws, args.step, args.question, args.round, args.mode)
            elif args.command == "decide":
                state.record_decision(ws, args.gate, _split(args.shown), args.said,
                                      args.chosen, args.why, _rejected(args.rejected_json))
                st = state.load_state(ws)
            else:
                st = state.load_state(ws)
            project_type = "unknown"
            project_name = ws.parent.name
            try:
                project = cli_util.read_json(ws / "records" / "project.json")
                if isinstance(project, dict) and isinstance(project.get("type_guess"), str):
                    project_type = project["type_guess"]
                if isinstance(project, dict) and isinstance(project.get("name"), str):
                    project_name = project["name"]
            except (cli_util.UserError, OSError):
                pass
            manifest = services.load_services()
            offering = services.for_type(manifest, project_type)
            from vistelier import packages
            package_entries = packages.entries(ws)
            package_offer = packages.offer(ws)
            if args.command == "decide":
                tell, next_action = journey.for_gate(args.gate, st.get("round"),
                                                     state.get_mode(st))
            else:
                tell, next_action = journey.for_status(
                    st.get("step"), st.get("round"), st.get("open_question"),
                    state.get_mode(st), bool(st.get("locks")))
            if (st.get("step") == "discovery" and not st.get("open_question")
                    and args.command != "decide"):
                from vistelier import board
                tell = services.first_question(
                    project_name, board.TYPE_LABELS.get(project_type, "Not sure yet"))
            tell, next_action = _after_kit(ws, st, tell, next_action)
            if getattr(args, "brief", False):
                cli_util.emit(step=st.get("step"), mode=state.get_mode(st),
                              round=st.get("round"), open_question=st.get("open_question"),
                              resume=state.resume_point(st), tell_client=tell,
                              next=next_action)
            cli_util.emit(step=st.get("step"), mode=state.get_mode(st), round=st.get("round"),
                          open_question=st.get("open_question"),
                          gates=st.get("gates", {}), resume=state.resume_point(st),
                          rounds_missing_critique=state.rounds_missing_critique(ws),
                          services={"now": offering["now"], "next": offering["next"],
                                    "packages": offering["packages"],
                                    "not_yet": manifest["not_yet_summary"]},
                          packages=package_entries, offer=package_offer,
                          tell_client=tell, next=next_action)
    except cli_util.UserError as e:
        cli_util.fail(str(e))
    except OSError as e:
        where = e.filename or "the workspace"
        cli_util.fail(f"could not write {where}: {e.strerror or e}")


if __name__ == "__main__":
    main()

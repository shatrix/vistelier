"""The services manifest: what Vistelier offers now, next and later.

A *capability* is what an installed tool can do. A *service* is what Vistelier offers the
client now. A *package* is a scoped deliverable with a first piece and an approval. Only
services and packages are ever shown to the client.
"""
from pathlib import Path

from .cli_util import UserError, read_json
from .project_types import TYPES

SKILL_ROOT = Path(__file__).resolve().parent.parent.parent
SERVICES_FILE = SKILL_ROOT / "references" / "services.json"
PROJECT_TYPES = set(TYPES) | {"unknown"}


def _bad(message: str) -> UserError:
    return UserError(f"services.json: {message}")


def _check_entry(entry, where: str, ids: set[str]) -> str:
    if not isinstance(entry, dict):
        raise _bad(f"{where} must be an object")
    for key in ("id", "label"):
        if not isinstance(entry.get(key), str) or not entry[key].strip():
            raise _bad(f"{where}.{key} must be text")
    entry_id = entry["id"]
    if entry_id in ids:
        raise _bad(f"the id {entry_id!r} is used twice")
    ids.add(entry_id)
    return entry_id


def _check_guide(entry: dict, where: str) -> None:
    guide = entry.get("guide")
    if not isinstance(guide, str) or not guide:
        raise _bad(f"{where}.guide must be a path")
    path = (SKILL_ROOT / guide).resolve()
    if not path.is_relative_to(SKILL_ROOT):
        raise _bad(f"{where}.guide is outside the skill")
    if not path.is_file():
        raise _bad(f"{where}.guide does not exist: {guide}")


def _check_package(entry: dict, where: str) -> None:
    for key in ("description", "intro", "stage", "first_piece"):
        if not isinstance(entry.get(key), str) or not entry[key].strip():
            raise _bad(f"{where}.{key} must be text")
    if entry["stage"] not in ("now", "next", "later"):
        raise _bad(f"{where}.stage must be now, next or later")
    for key in ("outputs", "commands", "checks", "tools", "inputs"):
        value = entry.get(key)
        if not (isinstance(value, list) and value
                and all(isinstance(x, str) and x.strip() for x in value)):
            raise _bad(f"{where}.{key} must be a non-empty list of text")
    _check_guide(entry, where)


def _check_now(entry: dict, where: str) -> None:
    for key in ("description", "intro"):
        if not isinstance(entry.get(key), str) or not entry[key].strip():
            raise _bad(f"{where}.{key} must be text")
    for key in ("outputs", "commands", "checks"):
        value = entry.get(key)
        if not (isinstance(value, list) and value
                and all(isinstance(x, str) and x.strip() for x in value)):
            raise _bad(f"{where}.{key} must be a non-empty list of text")
    _check_guide(entry, where)


def load_services(path: Path | None = None) -> dict:
    """Load and validate the services manifest."""
    path = Path(path) if path is not None else SERVICES_FILE
    data = read_json(path)
    if not isinstance(data, dict):
        raise _bad("must be a JSON object")
    if data.get("schema") != 1 or isinstance(data.get("schema"), bool):
        raise _bad("schema must be the number 1")
    summary = data.get("not_yet_summary")
    if not isinstance(summary, str) or not summary.strip():
        raise _bad("not_yet_summary must be text")
    ids: set[str] = set()
    for list_name in ("now", "next", "later"):
        entries = data.get(list_name)
        if not isinstance(entries, list) or (list_name != "next" and not entries):
            raise _bad(f"{list_name} must be a list"
                       + ("" if list_name == "next" else " with at least one entry"))
        for i, entry in enumerate(entries):
            entry_id = _check_entry(entry, f"{list_name}[{i}]", ids)
            if list_name == "now":
                _check_now(entry, f"{list_name}[{i}]")
            if entry_id in ("", "."):
                raise _bad(f"{list_name}[{i}].id is not usable")
    packages = data.get("packages")
    if not isinstance(packages, list) or not packages:
        raise _bad("packages must be a non-empty list")
    for i, entry in enumerate(packages):
        _check_entry(entry, f"packages[{i}]", ids)
        _check_package(entry, f"packages[{i}]")
    now_ids = {e["id"] for e in data["now"]}
    next_ids = {e["id"] for e in data["next"]}
    later_ids = {e["id"] for e in data["later"]}
    package_ids = {e["id"] for e in data["packages"]}
    if (now_ids & next_ids or now_ids & later_ids or next_ids & later_ids
            or now_ids & package_ids or next_ids & package_ids or later_ids & package_ids):
        raise _bad("now, next, later and packages must not share ids")
    project_types = data.get("project_types")
    if not isinstance(project_types, dict):
        raise _bad("project_types must be an object")
    missing = sorted(PROJECT_TYPES - set(project_types))
    extra = sorted(set(project_types) - PROJECT_TYPES)
    if missing:
        raise _bad("project_types is missing: " + ", ".join(missing))
    if extra:
        raise _bad("project_types has unknown: " + ", ".join(extra))
    for type_id, spec in project_types.items():
        if not isinstance(spec, dict):
            raise _bad(f"project_types.{type_id} must be an object")
        for key, allowed in (("now", now_ids), ("next", next_ids | later_ids),
                             ("packages", package_ids)):
            value = spec.get(key)
            if not (isinstance(value, list) and all(isinstance(x, str) for x in value)):
                raise _bad(f"project_types.{type_id}.{key} must be a list of ids")
            unknown = sorted(set(value) - allowed)
            if unknown:
                raise _bad(f"project_types.{type_id}.{key} names unknown ids: "
                           + ", ".join(unknown))
            if len(set(value)) != len(value):
                raise _bad(f"project_types.{type_id}.{key} names an id twice")
    return data


def for_type(manifest: dict, type_id: str | None) -> dict:
    """Return the now and next entries for a project type."""
    key = type_id if type_id in manifest["project_types"] else "unknown"
    spec = manifest["project_types"][key]
    by_id = {entry["id"]: entry for entry in manifest["now"] + manifest["next"]
             + manifest["later"] + manifest["packages"]}
    return {"type": key,
            "now": [by_id[i] for i in spec["now"]],
            "next": [by_id[i] for i in spec["next"]],
            "packages": [by_id[i] for i in spec.get("packages", [])]}


GUESS_WORDS = {"Media or content": "a media or content project",
               "Agency or services": "an agency or service business"}


def _with_article(label: str) -> str:
    if label in GUESS_WORDS:
        return GUESS_WORDS[label]
    lower = label[:1].lower() + label[1:]
    article = "an" if lower[:1] in "aeiou" else "a"
    return f"{article} {lower}"


NUMBER_WORDS = {3: "three", 6: "six"}
PACKAGE_PROMO = {
    "apply-brand": "add the new look to your project's files",
    "store-screenshots": "branded screenshots for a store page or website",
    "social-posts": "launch posts for social media",
    "landing-page": "a one-page launch site",
    "one-page-pdf": "a one-page PDF you can print or share",
    "motion-video": "a short silent logo loop",
}
QUICK_STEPS = (
    "You tell me about the project. I ask three short questions, one at a time.",
    "I show you three different looks and say which one I would pick. You choose.",
    "I finish the logo, colours, fonts and files. You check them and say yes.",
)
FULL_STEPS = (
    "You tell me about the project.",
    "You look at a few style samples and say which feel right.",
    "I write a one-page summary for you to check.",
    "I show you three different looks. You choose one.",
    "I finish the logo. You check it at real sizes.",
    "I add colours, fonts and the files. You check them and say yes.",
)


def first_question(project_name: str, type_label: str) -> str:
    """The opening question, with the guess from the project files when there is one."""
    name = project_name.strip() or "this project"
    question = f"First question: what is {name}, and who is it for?"
    if type_label and type_label != "Not sure yet":
        question += (f" From your files I guess it is {_with_article(type_label)}; "
                     "just tell me if that is wrong.")
    return question


def build_intro(project_name: str, type_label: str, now: list[dict],
                not_yet_summary: str, packages: list[dict] | None = None,
                mode: str = "quick") -> str:
    """The first message to the client: short, plain, and ending in one question."""
    name = project_name.strip() or "this project"
    lines = [
        "Hi, I'm Vistelier. I design how your project looks, right here on your computer.",
        "",
        f"For {name} I can make:",
    ]
    lines += [f"  - {entry['intro']}" for entry in now]
    if packages:
        lines += ["", "After your brand kit is ready, I can also put it to work:"]
        lines += [f"  - {PACKAGE_PROMO.get(entry['id'], entry['label'].lower())}"
                  for entry in packages]
    lines += ["", f"Not yet: {not_yet_summary}.", "",
              "No AI image, video, voice or music generators, and nothing is uploaded. I only change your project's "
              "files if you see the exact changes and say yes.", ""]
    steps = FULL_STEPS if mode == "full" else QUICK_STEPS
    count = NUMBER_WORDS.get(len(steps), str(len(steps)))
    lines.append(f"How it works, in {count} steps:" if mode != "full"
                 else f"How it works: {count} steps, and I stop after each one so you can "
                      "check it.")
    lines += [f"  {i}. {text}" for i, text in enumerate(steps, 1)]
    lines.append("")
    lines.append(first_question(name, type_label))
    return "\n".join(lines)

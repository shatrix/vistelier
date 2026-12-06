"""State-aware next actions and plain client lines for the studio journey.

The fields are deliberately small: a weak model can follow the chain without rereading the
long guides, while a strong model can still choose its own words.
"""
from .state import STEPS, get_mode

HANDOVER_QUESTION = "Anything missing before we finish?"
HANDOVER_STEP = f'vst.py step handover --question "{HANDOVER_QUESTION}"'
# Asked one at a time, each with a guess from the project scan.
DISCOVERY_QUESTIONS = (
    "What is it, and who is it for?",
    "How should it feel? Three words are enough, for example calm, friendly or bold.",
    "Is there anything it must not look like?",
)

GATE_STEP = {
    "taste": "brief",
    "brief": "directions",
    "directions": "logo",
    "logo": "system",
    "system": "packages",
    "packages": "handover",
}


# Guides a step needs, as paths from the skill folder. A model reads only these sections; the
# headings are checked by the tests, so a renamed heading fails the build, not the run.
STRATEGY = "references/desks/strategy.md"
IDENTITY = "references/desks/identity.md"
LOGO_METHODS = "references/library/logo-methods.md"
AFTER_KIT = "references/packages/after-kit.md"


def read(path: str, *sections: str) -> dict:
    """One guide to read: the named sections only, or the whole file when none are named."""
    return {"file": path, "sections": list(sections)} if sections else {"file": path}


def _action(kind: str, **fields) -> dict:
    return {"action": kind, **fields}


def for_step(step: str, round_id: str | None = None, open_question: str | None = None,
             mode: str | None = None, locked: bool = False) -> tuple[str, dict]:
    """(tell_client, next) for a step. Questions win: the studio waits for the client."""
    if open_question:
        return open_question, _action("wait", question=open_question)
    if step == "system" and locked:
        return ("The kit is approved and locked. I'll hand over the files and the open items.",
                _action("step", step="handover", command=HANDOVER_STEP,
                        then="vst.py handover"))
    if mode is None:
        mode = "quick"
    if step == "hello":
        return ("I'll set up the studio and read your project.",
                _action("run", command="vst.py start"))
    if step == "discovery":
        return ("First question: what is the project, and who is it for? I made a guess from "
                "your files; just correct it.",
                _action("wait", then_ask=list(DISCOVERY_QUESTIONS[1:])))
    if step == "taste":
        command = f"vst.py tiles {round_id}" if round_id else "vst.py tiles taste-r01"
        return ("I'll show you a few contrasting style tiles. Say which feel right and which "
                "feel wrong.", _action("run", command=command))
    if step == "brief":
        return ("I'll write the one-page brief from your answers and the project, then show it "
                "to you.",
                _action("make", prompt="Write records/brief.md, show it in a few lines, then "
                                       "ask: Is this right?",
                        if_yes='vst.py decide --gate brief --chosen "brief v1" --why "the '
                               'client confirmed the one-page brief" --said "<their words>"',
                        read=[read(STRATEGY, "Writing the brief", "Honesty")]))
    if step == "directions":
        rid = round_id or "directions-r01"
        return ("I'll make three genuinely different directions, check them and show them on "
                "the board.",
                _action("make", prompt="Plan the three directions (name, colour, fonts) before "
                                       "drawing; then draw each mark and make the samples.",
                        command=f"vst.py directions plan {rid} --name A=<name> "
                                "--color A=<#RRGGBB> --display A=<font slug> "
                                "--text A=<font slug> ...",
                        then=f"vst.py directions sample {rid}",
                        read=[read(IDENTITY, "Make them differ", "Banned defaults",
                                   "Building in VectorCraft"), read(LOGO_METHODS)]))
    if step == "logo":
        code = "vst.py round finish " + (round_id or "logo-r01")
        return ("I'll refine the chosen direction and show the marks at real sizes.",
                _action("make", prompt="Make the logo round in the round folder, then run "
                                       f"{code}.", then=code,
                        read=[read(IDENTITY, "The five tests", "Variants the export needs",
                                   "Clear space and smallest size")]))
    if step == "system":
        code = "vst.py kit draft" + (f" --round {round_id}" if round_id else "")
        return ("I'll build the brand sheet, the launch files and the guidelines for you to "
                "approve.", _action("run", command=code))
    if step == "packages":
        return ("The kit is the current package. I'll hand over the files and what is still "
                "open.",
                _action("step", step="handover", command=HANDOVER_STEP,
                        then="vst.py handover"))
    if step == "handover":
        return ("Everything is ready. I'll show you where each file is and what could not be "
                "checked.", _action("wait", question="Anything missing before we finish?"))
    return (f"Step: {step}.", _action("wait", question=f"Ready for {step}?"))


def for_gate(gate: str, round_id: str | None = None, mode: str | None = None) -> tuple[str, dict]:
    """(tell_client, next) after a gate is recorded."""
    step = GATE_STEP.get(gate)
    if step is None:
        return ("Recorded.", _action("run", command="vst.py status"))
    tells = {
        "taste": "The brief is next. I'll write it from what you said.",
        "brief": "I'll make three different directions for you to choose from.",
        "directions": "The direction is chosen. I'll finish the mark and build the kit.",
        "logo": "The mark is chosen. I'll bring colours, type and the launch files together.",
        "system": "The kit is approved and locked. I'll hand over the files.",
        "packages": "Recorded. I'll hand over the files and the open items.",
    }
    return tells.get(gate, "Recorded."), _action("step", step=step, command=f"vst.py step {step}")


def for_status(step: str | None, round_id: str | None, open_question: str | None,
               mode: str | None, locked: bool = False) -> tuple[str, dict]:
    if not step:
        return for_step("hello", round_id, open_question, mode, locked)
    return for_step(step, round_id, open_question, mode, locked)


def mode_label(mode: str | None) -> str:
    return "full journey" if get_mode({"mode": mode}) == "full" else "quick path"


def step_list() -> tuple[str, ...]:
    return STEPS

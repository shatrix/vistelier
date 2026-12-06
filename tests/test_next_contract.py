"""Every `next` a command returns can be followed without reading the guides.

A small model follows `next` literally, so each one is either a wait on the client, a question
with a command for each answer, or an exact vst.py command.
"""
import re
import unittest
from pathlib import Path

from tests.helpers import VST, run_cli, temp_dir, write_png
from vistelier import journey, packages, state
from vistelier.state import write_record
from vistelier.workspace import init_workspace

SKILL = VST.parent.parent
COMMAND_KEYS = ("command", "then", "if_yes", "if_no", "if_stop", "if_ready", "if_fix",
                "if_yes_without_image")


def problems(action: dict) -> list[str]:
    kind = action.get("action")
    found = []
    if kind == "wait":
        if not (action.get("question") or action.get("then_ask")):
            found.append("a wait names no question")
    elif kind == "ask":
        if not action.get("prompt"):
            found.append("an ask has no prompt")
        if not (action.get("if_yes") and action.get("if_no")):
            found.append("an ask lacks if_yes or if_no")
    elif kind == "review":
        if not (action.get("if_ready") and action.get("if_fix")):
            found.append("a review lacks if_ready or if_fix")
    elif not any(action.get(k) for k in ("command", "then", "if_yes")):
        found.append(f"a {kind!r} action has no command")
    for key in COMMAND_KEYS:
        value = action.get(key)
        if value is not None and not (isinstance(value, str) and value.startswith("vst.py ")):
            found.append(f"{key} is not a vst.py command: {value!r}")
        if isinstance(value, str) and "|" in value.replace("\\|", ""):
            found.append(f"{key} offers a choice inside one command: {value!r}")
    for guide in action.get("read", []):
        path = SKILL / guide["file"]
        if not path.is_file():
            found.append(f"read names a missing guide: {guide['file']}")
            continue
        headings = set(re.findall(r"^#{2,3} (.+)$", path.read_text(encoding="utf-8"), re.M))
        for section in guide.get("sections", []):
            if section not in headings:
                found.append(f"{guide['file']} has no section {section!r}")
    return found


class NextContractTests(unittest.TestCase):
    def assertActionable(self, action, where):
        self.assertEqual(problems(action), [], f"{where}: {action}")

    def test_every_step_and_gate(self):
        for step in state.STEPS:
            for mode in ("quick", "full"):
                for locked in (False, True):
                    _, action = journey.for_step(step, f"{step}-r01", None, mode, locked)
                    self.assertActionable(action, f"step {step} {mode} locked={locked}")
            _, action = journey.for_step(step, None, "Which one?")
            self.assertActionable(action, f"step {step} waiting")
        for gate in list(journey.GATE_STEP) + ["unknown"]:
            _, action = journey.for_gate(gate, f"{gate}-r01")
            self.assertActionable(action, f"gate {gate}")

    def test_make_steps_name_only_the_guides_they_need(self):
        wanted = {"brief": ["references/desks/strategy.md"],
                  "directions": ["references/desks/identity.md",
                                 "references/library/logo-methods.md"],
                  "logo": ["references/desks/identity.md"]}
        for step, files in wanted.items():
            _, action = journey.for_step(step, f"{step}-r01")
            self.assertEqual([g["file"] for g in action["read"]], files, step)
        _, action = journey.for_step("directions", "directions-r01")
        self.assertIn("Building in VectorCraft", action["read"][0]["sections"])
        self.assertNotIn("sections", action["read"][1])  # the whole of logo-methods.md
        self.assertActionable(action, "directions")
        self.assertEqual(problems({"action": "run", "command": "vst.py x",
                                   "read": [journey.read(journey.IDENTITY, "No such part")]}),
                         ["references/desks/identity.md has no section 'No such part'"])

    def test_package_offers_and_answers(self):
        with temp_dir() as tmp:
            root = Path(tmp)
            ws = init_workspace(root)
            write_record(ws / "records" / "project.json",
                         {"name": "Example Game", "type_guess": "game", "existing_art": []})
            write_png(root / "screen.png", 800, 450)
            seen = 0
            while True:
                following = packages.next_after_kit(ws)
                if following is None:
                    break
                _, action = following
                self.assertActionable(action, f"offer {action.get('package')}")
                self.assertEqual(action["read"][0]["file"], journey.AFTER_KIT)
                self.assertEqual(action["if_stop"], packages.STOP_COMMAND)
                packages.skip(ws, action["package"])
                seen += 1
            self.assertEqual(seen, 6)
            packages.start(ws, "store-screenshots", "store-r09", [str(root / "screen.png")])
            for status in ("started", "first-ready"):
                packages.set_status(ws, "store-screenshots", status, round="store-r09")
                _, action = packages.next_after_kit(ws)
                self.assertActionable(action, f"store {status}")
            result = packages.stop(ws, "stop here")
            self.assertActionable(result["next"], "package stop")

    def test_cli_round_review_and_status(self):
        with temp_dir() as tmp:
            root = Path(tmp)
            ws = init_workspace(root)
            (ws / "work" / "logo-r01").mkdir(parents=True)
            (ws / "work" / "logo-r01" / "a.svg").write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">'
                '<rect width="10" height="10"/></svg>', encoding="utf-8")
            code, out = run_cli("round", "new", "logo-r01", "--gate", "logo", "--question",
                                "Which mark?", "--option", "A=a.svg", cwd=root)
            self.assertEqual(code, 0, out)
            self.assertActionable(out["next"], "round new")
            code, out = run_cli("review", "logo-r01", cwd=root)
            self.assertEqual(code, 0, out)
            self.assertActionable(out["next"], "review")
            self.assertEqual(out["next"]["if_ready"],
                             'vst.py critique logo-r01 --verdict ready --note "<what you checked>"')
            for args in (("status",), ("status", "--brief"), ("step", "logo"),
                         ("decide", "--gate", "logo", "--chosen", "A", "--why", "reads")):
                code, out = run_cli(*args, cwd=root)
                self.assertEqual(code, 0, out)
                self.assertActionable(out["next"], " ".join(args))

    def test_status_brief_is_small_and_keeps_the_resume_fields(self):
        with temp_dir() as tmp:
            root = Path(tmp)
            init_workspace(root)
            _, full = run_cli("status", cwd=root)
            _, brief = run_cli("status", "--brief", cwd=root)
        self.assertEqual(sorted(brief), ["mode", "next", "ok", "open_question", "resume",
                                         "round", "step", "tell_client"])
        for key in ("step", "mode", "resume", "tell_client", "next"):
            self.assertEqual(brief[key], full[key], key)
        self.assertLess(len(str(brief)), len(str(full)) / 5)


if __name__ == "__main__":
    unittest.main()

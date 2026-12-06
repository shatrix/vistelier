import json
import os
import shlex
import unittest
from pathlib import Path
from unittest import mock

from tests.helpers import run_cli, temp_dir
from tests.test_compose import _stub_playwright
from vistelier import directions, rounds
from vistelier.cli_util import UserError
from vistelier.state import write_record
from vistelier.workspace import init_workspace

MARK = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
        '<circle cx="50" cy="50" r="40" fill="#223355"/></svg>')
PLAN = ["--name", "A=Sturdy", "--name", "B=Open", "--name", "C=Spark",
        "--color", "A=#7A2E1D", "--color", "B=#1F5C3A", "--color", "C=#1D5F8A",
        "--display", "A=archivo-black", "--text", "A=public-sans",
        "--display", "B=lora", "--text", "B=figtree",
        "--display", "C=figtree", "--text", "C=lora",
        "--note", "A=Calm and plain"]


def _flags(args: list[str]) -> dict:
    out: dict[str, list[str]] = {}
    for flag, value in zip(args[::2], args[1::2]):
        out.setdefault(flag[2:], []).append(value)
    return out


class DirectionsTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.ws = init_workspace(self.root)
        write_record(self.ws / "records" / "project.json",
                     {"name": "Example Project", "type_guess": "web", "existing_art": []})
        self.rid = "directions-r01"

    def _plan(self, args=PLAN):
        f = _flags(args)
        return directions.make_plan(self.ws, self.rid, f.get("name", []), f.get("note", []),
                                    f.get("color", []), f.get("display", []), f.get("text", []))

    def _marks(self):
        folder = self.ws / "work" / self.rid
        for low in ("a", "b", "c"):
            (folder / f"{low}.svg").write_text(MARK, encoding="utf-8")

    def test_plan_fixes_names_and_the_font_question_uses_them(self):
        # A field run asked about fonts for Bench, Counter and River, then showed Bench,
        # Loop and Bend on the board.
        code, out = run_cli("directions", "plan", self.rid, *PLAN, cwd=self.root)
        self.assertEqual((code, out["ok"]), (0, True), out)
        self.assertEqual([d["name"] for d in out["directions"]], ["Sturdy", "Open", "Spark"])
        tell = out["tell_client"]
        for part in ("Sturdy uses Archivo Black and Public Sans", "Open uses Lora and Figtree",
                     "Spark uses Figtree and Lora", "4 font families", "OFL",
                     "May I download them?"):
            self.assertIn(part, tell)
        self.assertEqual(out["next"]["if_yes"], f"vst.py directions fonts {self.rid} --yes")
        self.assertEqual(out["next"]["if_no"], f"vst.py directions fonts {self.rid} --stand-in")
        plan = json.loads((self.ws / "work" / self.rid / "directions.json").read_text())
        self.assertEqual(plan["options"][0], {"id": "A", "name": "Sturdy", "color": "#7A2E1D",
                                              "note": "Calm and plain", "fonts": {
                                                  "display": "archivo-black",
                                                  "text": "public-sans"}})

    def test_plan_with_fonts_present_goes_straight_to_the_marks(self):
        data = self._plan()
        with mock.patch("vistelier.directions._present", return_value=True):
            tell, nxt = directions.font_question(self.ws, data)
        self.assertTrue(tell.startswith("The 3 directions are planned"))
        self.assertEqual(nxt["command"], f"vst.py directions sample {self.rid}")

    def test_plan_refuses_unclear_input(self):
        cases = [
            (["--name", "A=Sturdy", "--color", "A=#111111"], "two or three directions"),
            (PLAN[:2] + ["--name", "B=sturdy"] + PLAN[4:], "its own name"),
            (["--name", "G=Sturdy"] + PLAN[2:], "--name must look like"),
            ([a.replace("archivo-black", "no-such-font") for a in PLAN], "not in the font"),
            (PLAN[:10] + PLAN[12:], "C: give its main colour"),
            (PLAN + ["--note", "D=Extra"], "--note names no direction: D"),
        ]
        for args, message in cases:
            with self.assertRaises(UserError) as cm:
                self._plan(args)
            self.assertIn(message, str(cm.exception), args)

    def test_plan_is_fixed_once_the_round_exists(self):
        self._plan()
        self._marks()
        rounds.new_round(self.ws, self.rid, "directions", "Which one?",
                         options=["A=a.svg", "B=b.svg", "C=c.svg"])
        with self.assertRaises(UserError) as cm:
            self._plan()
        self.assertIn("names are fixed", str(cm.exception))

    def test_fonts_after_yes_fetch_each_family_once(self):
        self._plan()
        fetched = []

        def fake_fetch(ws, slug, yes, role=None):
            fetched.append((slug, yes, role))
            return {"family": slug.title(), "already": False}

        with mock.patch("vistelier.fonts.fetch", side_effect=fake_fetch):
            result = directions.get_fonts(self.ws, self.rid, True, False)
        self.assertEqual([f[0] for f in fetched],
                         ["archivo-black", "figtree", "lora", "public-sans"])
        self.assertTrue(all(f[1] is True and f[2] is None for f in fetched))
        self.assertEqual(result["next"]["command"], f"vst.py directions sample {self.rid}")
        self.assertEqual(directions.load_plan(self.ws, self.rid)["fonts"], "fetched")

    def test_fonts_need_exactly_one_answer(self):
        self._plan()
        for yes, stand_in in ((False, False), (True, True)):
            with self.assertRaises(UserError):
                directions.get_fonts(self.ws, self.rid, yes, stand_in)
        with mock.patch("vistelier.fonts.fetch") as fetch:
            result = directions.get_fonts(self.ws, self.rid, False, True)
        fetch.assert_not_called()
        self.assertEqual(result["fonts"], "stand-in")

    def test_samples_are_made_by_the_cli_and_feed_the_exact_round_command(self):
        stub = _stub_playwright(self.root / "bin")
        env = mock.patch.dict(os.environ, {"PATH": f"{stub.parent}:{os.environ['PATH']}"})
        env.start()
        self.addCleanup(env.stop)
        self._plan()
        directions.get_fonts(self.ws, self.rid, False, True)
        with self.assertRaises(UserError) as cm:
            directions.make_samples(self.ws, self.rid)
        self.assertIn("a.svg is missing", str(cm.exception))
        self.assertFalse((self.ws / "work" / self.rid / "a-sample.png").exists())
        self._marks()
        (self.ws / "work" / self.rid / "b-lockup.svg").write_text(MARK, encoding="utf-8")
        code, out = run_cli("directions", "sample", self.rid, cwd=self.root)
        self.assertEqual((code, out["ok"]), (0, True), out)
        self.assertEqual(out["images"], [f"work/{self.rid}/{x}-sample.png" for x in "abc"])
        page_a = (self.ws / "work" / self.rid / "a-sample.html").read_text(encoding="utf-8")
        page_b = (self.ws / "work" / self.rid / "b-sample.html").read_text(encoding="utf-8")
        self.assertIn("A · Sturdy", page_a)
        self.assertIn("Example Project", page_a)
        self.assertIn("(stand-in fonts)", page_a)
        self.assertNotIn("@font-face", page_a)
        self.assertIn('src="b-lockup.svg"', page_b)
        self.assertNotIn("http", page_a.replace('content="width', ""))
        command = out["next"]["command"].replace("<ID>", "A").replace(
            "<why it fits the brief>", "reads at 16 px")
        args = shlex.split(command)
        self.assertEqual(args[:2], ["vst.py", "round"])
        code, made = run_cli(*args[1:], cwd=self.root)
        self.assertEqual((code, made["ok"]), (0, True), made)
        options = made["round"]["options"]
        self.assertEqual([(o["id"], o["label"], o["images"]) for o in options],
                         [("A", "Sturdy", ["a-sample.png"]), ("B", "Open", ["b-sample.png"]),
                          ("C", "Spark", ["c-sample.png"])])
        self.assertIn("stand-ins", made["round"]["context"])

    def test_suggested_round_command_is_safe_to_paste_into_a_shell(self):
        import subprocess
        import sys
        from tests.helpers import VST
        hostile = "A=Calm $(touch PWNED) `touch PWNED2` 'quoted' \\ \"x\""
        self._plan(PLAN[:-1] + [hostile])
        self._marks()
        command = directions.round_command(directions.load_plan(self.ws, self.rid))
        command = command.replace("<ID>", "A").replace("<why it fits the brief>", "plain")
        command = command.replace("vst.py", f"{shlex.quote(sys.executable)} {shlex.quote(str(VST))}", 1)
        proc = subprocess.run(command, shell=True, cwd=self.root, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertFalse((self.root / "PWNED").exists())
        self.assertFalse((self.root / "PWNED2").exists())
        made = json.loads((self.ws / "work" / self.rid / "round.json").read_text())
        self.assertEqual(made["options"][0]["note"], hostile[2:])

    def test_a_hand_edited_plan_with_a_bad_option_is_refused(self):
        self._plan()
        path = self.ws / "work" / self.rid / "directions.json"
        data = json.loads(path.read_text())
        data["options"][0]["id"] = "A; rm -rf x"
        path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(UserError) as cm:
            directions.load_plan(self.ws, self.rid)
        self.assertIn("not valid", str(cm.exception))

    def test_a_plan_copied_from_another_round_is_refused(self):
        self._plan()
        path = self.ws / "work" / self.rid / "directions.json"
        data = json.loads(path.read_text())
        data["round"] = "x; touch PWNED"
        path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(UserError) as cm:
            directions.load_plan(self.ws, self.rid)
        self.assertIn("names another round", str(cm.exception))
        self.assertEqual(directions.round_command({"round": "x; touch PWNED", "options": []})
                         .split(" --gate")[0], "vst.py round new 'x; touch PWNED'")

    def test_round_new_keeps_the_planned_names(self):
        self._plan()
        self._marks()
        with self.assertRaises(UserError) as cm:
            rounds.new_round(self.ws, self.rid, "directions", "Which one?",
                             options=["A=a.svg", "B=b.svg"], labels=["A=Counter"])
        self.assertIn("named 'Sturdy'", str(cm.exception))
        data = rounds.new_round(self.ws, self.rid, "directions", "Which one?",
                                options=["A=a.svg", "B=b.svg", "C=c.svg"])
        self.assertEqual([o["label"] for o in data["options"]], ["Sturdy", "Open", "Spark"])

    def test_variable_and_static_font_weights(self):
        self.assertEqual(directions._weight({"weights": [300, 900]}, "Figtree[wght].ttf"),
                         "300 900")
        self.assertEqual(directions._weight({"weights": [400, 700]}, "Amiri-Bold.ttf"), "700")
        self.assertEqual(directions._weight({"weights": [400, 700]}, "Amiri-Regular.ttf"), "400")


if __name__ == "__main__":
    unittest.main()

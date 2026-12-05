import json
import os
import unittest
from pathlib import Path

from tests.helpers import run_cli, temp_dir
from tests.test_next_contract import problems as next_problems
from vistelier import directions, marks, qa, review, rounds
from vistelier.cli_util import UserError
from vistelier.state import write_record
from vistelier.workspace import init_workspace


class MarkStarterTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.ws = init_workspace(self.root)
        write_record(self.ws / "records" / "project.json",
                     {"name": "Example Project", "type_guess": "web", "existing_art": []})
        self.folder = self.ws / "work" / "logo-r01"

    def test_every_method_writes_a_clean_mark_and_its_grid(self):
        for opt_id, method in zip("ABCD", sorted(marks.METHODS)):
            result = marks.start(self.ws, "logo-r01", opt_id, method, "#1F5C3A")
            mark = self.ws / result["svg"]
            self.assertEqual(qa.check_file(mark, root=self.ws), [], method)
            self.assertFalse(qa.svg_has_text(mark, root=self.ws), method)
            text = mark.read_text(encoding="utf-8")
            self.assertIn('viewBox="0 0 96 96"', text)
            self.assertIn('fill="#1F5C3A"', text)
            sketch = (self.ws / result["construction"]).read_text(encoding="utf-8")
            self.assertEqual(sketch.count("<path d=\"M"), 1 + 9, method)  # shape + 9 grid lines
            self.assertEqual(next_problems(result["next"]), [], method)
            self.assertEqual(result["next"]["read"][0]["sections"], [marks.METHODS[method][0]])
        starters = json.loads((self.folder / "starters.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(starters), list("ABCD"))
        self.assertEqual(starters["A"]["method"], "abstract")

    def test_the_colour_comes_from_the_plan_then_the_brand(self):
        directions.make_plan(self.ws, "directions-r01", ["A=Sturdy", "B=Open"], [],
                             ["A=#7A2E1D", "B=#1F5C3A"], ["A=lora", "B=figtree"],
                             ["A=figtree", "B=lora"])
        result = marks.start(self.ws, "directions-r01", "B", "grid")
        self.assertEqual(result["color"], "#1F5C3A")
        self.assertEqual(result["next"]["then"], "vst.py directions sample directions-r01")
        self.assertEqual(marks.start(self.ws, "logo-r01", "A", "grid")["color"], "#222222")

    def test_refusals(self):
        marks.start(self.ws, "logo-r01", "A", "grid")
        cases = [(("A", "emblem"), "already exists"),
                 (("B", "wordmark"), "starts from the font"),
                 (("B", "lettermark"), "2. Lettermark"),
                 (("B", "spiral"), "must be one of"),
                 (("b", "grid"), "capital letter"),
                 (("G", "grid"), "capital letter")]
        for (opt_id, method), message in cases:
            with self.assertRaises(UserError) as cm:
                marks.start(self.ws, "logo-r01", opt_id, method)
            self.assertIn(message, str(cm.exception))
        with self.assertRaises(UserError):
            marks.start(self.ws, "logo-r01", "B", "grid", "not-a-colour")
        with self.assertRaises(UserError):
            marks.start(self.ws, "../outside", "B", "grid")

    def test_a_linked_round_folder_is_refused(self):
        outside = self.root / "elsewhere"
        outside.mkdir()
        os.symlink(outside, self.ws / "work" / "logo-r02")
        with self.assertRaises(UserError):
            marks.start(self.ws, "logo-r02", "A", "grid")
        self.assertEqual(list(outside.iterdir()), [])

    def test_the_same_method_twice_is_a_warning(self):
        marks.start(self.ws, "logo-r01", "A", "grid")
        result = marks.start(self.ws, "logo-r01", "B", "grid")
        self.assertEqual(result["warnings"],
                         ["A also starts from grid; give each direction its own method"])
        # A round with only its starters so far is work in progress, not a stray folder.
        from vistelier import audit
        self.assertEqual(audit.audit(self.ws)["findings"], [])

    def test_the_review_refuses_an_unchanged_starter(self):
        marks.start(self.ws, "logo-r01", "A", "emblem")
        rounds.new_round(self.ws, "logo-r01", "logo", "Which mark?", options=["A=a.svg"])
        found = review.machine_checks(self.ws, "logo-r01")["problems"]
        self.assertIn("option A: a.svg is still the unchanged starting shape from vst.py mark "
                      "start; change it into the direction's own idea", found)
        with self.assertRaises(UserError) as cm:
            review.write_critique(self.ws, "logo-r01", "ready", "checked")
        self.assertIn("unchanged starting shape", str(cm.exception))
        mark = self.folder / "a.svg"
        mark.write_text(mark.read_text(encoding="utf-8").replace("M60 48A12", "M60 40A12"),
                        encoding="utf-8")
        found = review.machine_checks(self.ws, "logo-r01")["problems"]
        self.assertFalse([p for p in found if "starting shape" in p], found)

    def test_cli(self):
        code, out = run_cli("mark", "start", "logo-r01", "A", "--method", "abstract",
                            cwd=self.root)
        self.assertEqual((code, out["ok"], out["svg"]), (0, True, "work/logo-r01/a.svg"), out)
        code, out = run_cli("mark", "start", "logo-r01", "B", "--method", "wordmark",
                            cwd=self.root)
        self.assertEqual((code, out["ok"]), (1, False))
        self.assertIn("starts from the font", out["error"])


if __name__ == "__main__":
    unittest.main()

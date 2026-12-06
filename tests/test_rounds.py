import json
import unittest
from pathlib import Path

from tests.helpers import ROOT, run_cli, temp_dir
from vistelier import rounds
from vistelier.cli_util import UserError
from vistelier.workspace import init_workspace

FIX = ROOT / "tests" / "fixtures" / "brand-kit"


class RoundTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.ws = init_workspace(self.root)
        self.dir = self.ws / "work" / "logo-r01"
        self.dir.mkdir(parents=True)
        for name in ("a", "b"):
            (self.dir / f"{name}.svg").write_text(
                (FIX / ("mark.svg" if name == "a" else "lockup.svg")).read_text(encoding="utf-8"),
                encoding="utf-8")

    def test_new_round(self):
        data = rounds.new_round(
            self.ws, "logo-r01", "logo", "Which one?", "Two marks.",
            ["A=a.svg", "B=b.svg"], ["A=Quiet", "B=Bold"], ["A=Calm"],
            recommendation="A", why="reads small")
        self.assertEqual(data["id"], "logo-r01")
        self.assertEqual([o["id"] for o in data["options"]], ["A", "B"])
        self.assertEqual(data["options"][0]["label"], "Quiet")
        self.assertEqual(data["options"][0]["note"], "Calm")
        self.assertEqual(data["recommendation"], {"option": "A", "why": "reads small"})
        on_disk = json.loads((self.dir / "round.json").read_text(encoding="utf-8"))
        self.assertEqual(on_disk, data)
        self.assertTrue((self.dir / "round.json").read_text(encoding="utf-8").endswith("\n"))

    def test_new_round_refusals(self):
        rounds.new_round(self.ws, "logo-r01", "logo", "Which one?", options=["A=a.svg"])
        with self.assertRaises(UserError):
            rounds.new_round(self.ws, "logo-r01", "logo", "Which one?", options=["A=a.svg"])
        with self.assertRaises(UserError):
            rounds.new_round(self.ws, "logo-r02", "logo", "Q", options=["A=a.svg", "A=b.svg"])
        with self.assertRaises(UserError):
            rounds.new_round(self.ws, "logo-r02", "logo", "Q", options=["A=../x.svg"])
        with self.assertRaises(UserError):
            rounds.new_round(self.ws, "logo-r02", "logo", "Q", options=["A=a.svg"],
                             recommendation="B")
        with self.assertRaises(UserError):
            rounds.new_round(self.ws, "logo-r02", "not-a-step", "Q", options=["A=a.svg"])

    def test_finish_builds_and_reviews(self):
        rounds.new_round(self.ws, "logo-r01", "logo", "Which one?",
                         options=["A=a.svg", "B=b.svg"], labels=["A=Quiet", "B=Bold"])
        result = rounds.finish_round(self.ws, "logo-r01")
        self.assertTrue((self.dir / "sheet.html").is_file())
        self.assertTrue((self.dir / "review.md").is_file())
        self.assertTrue((self.ws / "board" / "index.html").is_file())
        self.assertTrue(any("no neighbour" in w for w in result["warnings"]), result)
        self.assertFalse(any("no contact sheet" in w for w in result["warnings"]), result)
        review = (self.dir / "review.md").read_text(encoding="utf-8")
        self.assertIn("Questions for the reviewer", review)
        self.assertIn("vst.py critique", review)
        self.assertIn("## Notes", review)
        self.assertIn("contact sheet", review)

    def test_finish_renders_one_look_image_for_the_review(self):
        import os
        from unittest import mock
        from tests.helpers import write_png
        from tests.test_compose import _stub_playwright
        write_png(self.dir / "a-sample.png", 120, 62)
        rounds.new_round(self.ws, "logo-r01", "logo", "Which one?", None,
                         ["A=a.svg", "B=b.svg"], ["A=Quiet", "B=Bold"], [],
                         images=["A=a-sample.png"])
        stub = _stub_playwright(self.root / "bin")
        with mock.patch.dict(os.environ, {"PATH": f"{stub.parent}:{os.environ['PATH']}"}):
            result = rounds.finish_round(self.ws, "logo-r01")
            self.assertEqual(result["look"], "work/logo-r01/look.png")
            code, out = run_cli("review", "logo-r01", cwd=self.root)
        self.assertEqual(code, 0, out)
        self.assertEqual(out["look"], "work/logo-r01/look.png")
        self.assertTrue(out["next"]["prompt"].startswith("Look at work/logo-r01/look.png once"))
        page = (self.dir / "look.html").read_text(encoding="utf-8")
        for needle in ("A · Quiet", "B · Bold", "brand background", "on dark", "one colour",
                       'width="16" height="16"', 'class="sample" src="a-sample.png"'):
            self.assertIn(needle, page)
        self.assertEqual(page.count('class="sample"'), 1)  # B has no sample image
        self.assertNotIn("http", page)

    def test_finish_without_a_browser_has_no_look_and_no_warning(self):
        from unittest import mock
        rounds.new_round(self.ws, "logo-r01", "logo", "Which one?", None, ["A=a.svg"], [], [])
        with mock.patch("shutil.which", return_value=None):
            result = rounds.finish_round(self.ws, "logo-r01")
        self.assertIsNone(result["look"])
        self.assertFalse(any("look" in w for w in result["warnings"]))
        self.assertFalse((self.dir / "look.png").exists())

    def test_workspace_paths_are_normalised(self):
        data = rounds.new_round(self.ws, "logo-r01", "logo", "Q",
                                options=["A=work/logo-r01/a.svg"],
                                images=["A=brand/work/logo-r01/a.png"])
        self.assertEqual(data["options"][0]["svg"], "a.svg")
        self.assertEqual(data["options"][0]["images"], ["a.png"])

    def test_images_are_checked(self):
        (self.dir / "a.png").write_bytes(b"x" * 100)
        rounds.new_round(self.ws, "logo-r01", "logo", "Which one?",
                         options=["A=a.svg"], images=["A=a.png"])
        result = rounds.finish_round(self.ws, "logo-r01")
        self.assertTrue(any("not a PNG" in p for p in result["problems"]), result)

    def test_show(self):
        rounds.new_round(self.ws, "logo-r01", "logo", "Which one?", options=["A=a.svg"])
        result = rounds.show_round(self.ws, "logo-r01")
        self.assertTrue(Path(result["board"]).is_file())

    def test_cli(self):
        code, out = run_cli("round", "new", "logo-r01", "--gate", "logo",
                            "--question", "Which one?", "--option", "A=a.svg",
                            cwd=self.root)
        self.assertEqual((code, out["ok"]), (0, True))
        self.assertEqual(out["next"]["command"], "vst.py round finish logo-r01")
        code, out = run_cli("round", "finish", "logo-r01", cwd=self.root)
        self.assertEqual((code, out["ok"]), (0, True))
        self.assertTrue(Path(out["sheet"]).is_file())
        code, out = run_cli("round", "show", "logo-r01", cwd=self.root)
        self.assertEqual((code, out["ok"]), (0, True))
        code, out = run_cli("round", "new", "logo-r01", "--gate", "logo",
                            "--question", "Q", "--option", "A=a.svg", cwd=self.root)
        self.assertEqual((code, out["ok"]), (1, False))


if __name__ == "__main__":
    unittest.main()

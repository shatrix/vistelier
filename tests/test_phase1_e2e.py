"""Phase 1 end to end: intro, helpers, round, review, kit draft, explicit approval."""
import json
import shutil
import unittest
from pathlib import Path

from tests.helpers import ROOT, run_cli, temp_dir
from vistelier.state import load_state

FIX = ROOT / "tests" / "fixtures"
RSVG = shutil.which("rsvg-convert")


@unittest.skipUnless(RSVG, "rsvg-convert is not installed")
class Phase1EndToEnd(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        shutil.copytree(FIX / "projects" / "game", self.root, dirs_exist_ok=True)
        self.ws = self.root / "brand"

    def vst(self, *args):
        code, out = run_cli(*args, cwd=self.root)
        self.assertEqual(code, 0, (args, out))
        self.assertTrue(out["ok"], (args, out))
        return out

    def test_phase_one_path(self):
        out = self.vst("start")
        self.assertIn("I can make:", out["intro"])
        self.assertEqual(out["next"]["action"], "wait")

        self.vst("brand", "identity", "--name", "Example Project",
                 "--tagline", "Clear by default")
        self.vst("palette", "--mood", "calm", "--write")

        logo = self.ws / "kit" / "logo"
        logo.mkdir(parents=True, exist_ok=True)
        for name in ("mark", "lockup", "lockup-inverse"):
            shutil.copy(FIX / "brand-kit" / f"{name}.svg", logo / f"{name}.svg")
            self.vst("brand", "logo", "add", name, "--svg", f"brand/kit/logo/{name}.svg")
        self.vst("brand", "logo", "rules", "--clear-space", "Half the mark height",
                 "--min-size", "16")
        self.vst("brand", "type-scale", "14,16,20,28,40")
        self.vst("brand", "voice", "--tone", "calm,plain", "--use", "short sentences",
                 "--avoid", "hype")

        fonts = self.ws / "kit" / "type" / "example-sans"
        fonts.mkdir(parents=True, exist_ok=True)
        for name in ("ExampleSans-Regular.ttf", "ExampleSans-Bold.ttf", "OFL.txt"):
            shutil.copy(FIX / "fonts" / name, fonts / name)
        brand_path = self.ws / "brand.json"
        brand = json.loads(brand_path.read_text(encoding="utf-8"))
        brand["typography"]["families"] = [{
            "family": "Example Sans", "role": "display", "weights": [400, 700],
            "licence": "SIL OFL 1.1",
            "files": ["kit/type/example-sans/ExampleSans-Regular.ttf",
                      "kit/type/example-sans/ExampleSans-Bold.ttf"]}]
        brand_path.write_text(json.dumps(brand, indent=2, sort_keys=True) + "\n",
                              encoding="utf-8")
        check = self.vst("brand", "check")
        self.assertEqual(check["problems"], [])
        self.vst("decide", "--gate", "taste", "--chosen", "quick path",
                 "--why", "the client chose the short route", "--said", "quick path")
        self.vst("decide", "--gate", "brief", "--chosen", "brief v1",
                 "--why", "confirmed", "--said", "quick path")

        d = self.ws / "work" / "directions-r01"
        d.mkdir(parents=True, exist_ok=True)
        shutil.copy(logo / "mark.svg", d / "a.svg")
        shutil.copy(logo / "lockup.svg", d / "b.svg")
        self.vst("round", "new", "directions-r01", "--gate", "directions",
                 "--question", "Which feels right?", "--option", "A=a.svg",
                 "--label", "A=Quiet", "--option", "B=b.svg", "--label", "B=Bold",
                 "--recommendation", "B", "--why", "It reads at small sizes.")
        finished = self.vst("round", "finish", "directions-r01")
        self.assertTrue((d / "sheet.html").is_file())
        self.assertTrue((d / "review.md").is_file())
        self.assertTrue(Path(finished["board"]).is_file())
        review = self.vst("review", "directions-r01")
        self.assertEqual(review["tier"], 1)
        self.assertTrue(review["questions"])
        self.vst("critique", "directions-r01", "--verdict", "ready",
                 "--note", "Checked by eye; the fixture marks are clear.", "--force")
        self.vst("decide", "--gate", "directions", "--chosen", "B", "--shown", "A,B",
                 "--why", "It reads at small sizes.", "--said", "B")
        self.vst("decide", "--gate", "logo", "--chosen", "B", "--shown", "A,B",
                 "--why", "The chosen direction's mark.", "--said", "B")

        self.vst("step", "system", "--question", "Do you approve this kit?",
                 "--round", "system-r01")
        self.vst("kit", "draft")
        self.assertTrue((self.ws / "work" / "system-r01" / "brand-sheet.html").is_file())
        self.assertTrue((self.ws / "work" / "system-r01" / "guidelines" / "index.html").is_file())
        self.assertTrue((self.ws / "work" / "system-r01" / "round.json").is_file())
        check = self.vst("kit", "check")
        self.assertEqual(check["problems"], [])
        approved = self.vst("kit", "approve", "--said", "Yes, I approve this kit.")
        self.assertTrue((self.ws / "deliveries" / "launch" / "favicon.ico").is_file())
        self.assertTrue((self.ws / "kit" / "guidelines" / "index.html").is_file())
        self.assertIn("colors", approved["locks"])
        self.vst("step", "handover", "--question", "Anything missing before we finish?")
        packages = self.vst("package", "list")
        self.assertEqual([p["id"] for p in packages["offer"]],
                         ["apply-brand", "store-screenshots", "social-posts"])
        status = self.vst("status")
        self.assertEqual([p["id"] for p in status["offer"]],
                         ["apply-brand", "store-screenshots", "social-posts"])
        for gate in ("taste", "brief", "directions", "logo", "system"):
            self.assertIn(gate, status["gates"])
        self.vst("check")
        self.assertTrue(load_state(self.ws)["locks"])
        self.assertIn("system", load_state(self.ws)["gates"])


if __name__ == "__main__":
    unittest.main()

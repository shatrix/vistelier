import json
import shutil
import subprocess
import unittest
from pathlib import Path

from tests.helpers import ROOT, run_cli, temp_dir
from vistelier import handover, kit
from vistelier.cli_util import UserError
from vistelier.state import load_state, write_record
from vistelier.workspace import init_workspace

FIX = ROOT / "tests" / "fixtures"
RSVG = shutil.which("rsvg-convert")


class KitTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.ws = init_workspace(self.root)
        write_record(self.ws / "records" / "project.json",
                     {"name": "Example Project", "type_guess": "game", "existing_art": []})
        brand = json.loads((FIX / "brand" / "valid.json").read_text(encoding="utf-8"))
        brand["logo"] = {"clear_space": "Half the mark height", "min_size_px": 16,
                         "variants": {name: {"svg": f"kit/logo/{name}.svg"}
                                      for name in ("mark", "lockup", "lockup-inverse")}}
        (self.ws / "kit" / "logo").mkdir(parents=True, exist_ok=True)
        for name in ("mark", "lockup", "lockup-inverse"):
            shutil.copy(FIX / "brand-kit" / f"{name}.svg", self.ws / "kit" / "logo" / f"{name}.svg")
        (self.ws / "kit" / "type").mkdir(parents=True, exist_ok=True)
        shutil.copy(FIX / "fonts" / "ExampleSans-Regular.ttf",
                    self.ws / "kit" / "type" / "ExampleSans-Regular.ttf")
        brand["typography"]["families"] = [{
            "family": "Example Sans", "role": "display", "weights": [400],
            "licence": "SIL OFL 1.1", "files": ["kit/type/ExampleSans-Regular.ttf"]}]
        (self.ws / "brand.json").write_text(json.dumps(brand, indent=2, sort_keys=True) + "\n",
                                            encoding="utf-8")
        self.brand = brand

    def write_brand(self):
        (self.ws / "brand.json").write_text(
            json.dumps(self.brand, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    def test_check_complete(self):
        result = kit.check_kit(self.ws)
        self.assertEqual(result["problems"], [])
        self.assertTrue(any("guidelines" in w for w in result["warnings"]))

    def test_check_missing_fields(self):
        self.brand["typography"]["scale"] = []
        self.brand["voice"] = {"tone": [], "use": [], "avoid": []}
        self.brand["logo"]["clear_space"] = ""
        self.brand["logo"]["min_size_px"] = 0
        self.write_brand()
        result = kit.check_kit(self.ws)
        text = " ".join(result["problems"])
        self.assertIn("typography.scale", text)
        self.assertIn("voice.tone", text)
        self.assertIn("logo.clear_space", text)
        self.assertIn("logo.min_size_px", text)

    def test_check_missing_logo(self):
        (self.ws / "kit" / "logo" / "mark.svg").unlink()
        result = kit.check_kit(self.ws)
        self.assertTrue(any("mark" in p for p in result["problems"]), result)

    def test_approve_needs_said(self):
        with self.assertRaises(UserError):
            kit.approve(self.ws, "  ")

    def test_client_words_strip_the_prefix(self):
        self.assertEqual(kit.client_words("client approved the kit: Yes, lock it"),
                         "Yes, lock it")
        self.assertEqual(kit.client_words(
            "Client approved the kit: client approved the kit: Yes"), "Yes")
        with self.assertRaises(UserError):
            kit.client_words("client approved the kit:   ")

    def test_generic_approval_warns(self):
        self.assertIn("confirm the client", kit.approval_warning("start"))
        self.assertIn("confirm the client", kit.approval_warning("Go"))
        self.assertIsNone(kit.approval_warning("Yes, approve and lock"))

    def test_approve_refuses_incomplete(self):
        self.brand["typography"]["scale"] = []
        self.write_brand()
        with self.assertRaises(UserError) as cm:
            kit.approve(self.ws, "yes")
        self.assertIn("typography.scale", str(cm.exception))
        self.assertEqual(load_state(self.ws).get("locks", {}), {})

    def test_approve_refuses_missing_direction_gates(self):
        with self.assertRaises(UserError) as cm:
            kit.approve(self.ws, "yes")
        self.assertIn("directions", str(cm.exception))
        self.assertIn("logo", str(cm.exception))
        self.assertEqual(load_state(self.ws).get("locks", {}), {})

    @unittest.skipUnless(RSVG, "rsvg-convert is not installed")
    def test_draft_and_approve(self):
        state = load_state(self.ws)
        state["step"] = "system"
        state["round"] = "system-r01"
        state["gates"] = {
            "taste": {"date": "2026-11-30", "chosen": "quick path"},
            "brief": {"date": "2026-11-30", "chosen": "brief v1"},
            "directions": {"date": "2026-11-30", "chosen": "Example"},
            "logo": {"date": "2026-11-30", "chosen": "Example"},
        }
        (self.ws / "records" / "studio.json").write_text(
            json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        draft = kit.draft(self.ws)
        self.assertTrue(draft["draft"])
        self.assertTrue((self.ws / "work" / "system-r01" / "brand-sheet.html").is_file())
        self.assertTrue((self.ws / "work" / "system-r01" / "guidelines" / "index.html").is_file())
        self.assertTrue((self.ws / "work" / "system-r01" / "round.json").is_file())
        self.assertFalse((self.ws / "deliveries" / "launch").exists())
        approved = kit.approve(
            self.ws, "client approved the kit: Yes, I approve this kit", "approved")
        self.assertFalse(approved["draft"])
        self.assertTrue((self.ws / "deliveries" / "launch" / "favicon.ico").is_file())
        self.assertTrue((self.ws / "kit" / "guidelines" / "index.html").is_file())
        self.assertTrue((self.ws / "kit" / "tokens" / "tokens.css").is_file())
        self.assertEqual(sorted(load_state(self.ws)["locks"]),
                         ["colors", "identity", "logo", "typography", "voice"])
        self.assertIn("gates", load_state(self.ws))
        self.assertIn("system", load_state(self.ws)["gates"])
        css = (self.ws / "kit" / "tokens" / "tokens.css").read_text(encoding="utf-8")
        self.assertIn("--text-1: 12px;", css)
        self.assertEqual(approved["handover"], "HANDOVER.md")
        self.assertTrue((self.ws / "HANDOVER.md").is_file())
        locks_state = load_state(self.ws)["locks"]
        self.assertEqual(locks_state["logo"]["note"],
                         "client approved the kit: Yes, I approve this kit")
        decisions = json.loads((self.ws / "records" / "decisions.json").read_text(encoding="utf-8"))
        self.assertEqual(decisions[-1]["said"], "Yes, I approve this kit")
        self.assertTrue((self.ws / "kit" / "logo" / "README.md").is_file())
        self.assertTrue((self.ws / "kit" / "tokens" / "README.md").is_file())
        self.assertTrue((self.ws / "kit" / "guidelines" / "README.md").is_file())
        self.assertTrue((self.ws / "build" / "rebuild.sh").is_file())
        self.assertTrue((self.ws / "build" / "README.md").is_file())
        hand = (self.ws / "HANDOVER.md").read_text(encoding="utf-8")
        self.assertIn("Handover:", hand)
        self.assertIn("Not in this release", hand)
        self.assertIn("Sound, 3D, product screens", hand)
        self.assertIn("mobile app-store screenshot sizes", hand)
        self.assertNotIn("Motion, sound, video, 3D and landing pages", hand)
        self.assertIn("sh brand/build/rebuild.sh", hand)
        self.assertIn("recorded product changes: none", hand)
        self.assertIn("apply package is available", hand)
        self.assertIn("Next packages", hand)
        self.assertIn("Apply the brand", hand)
        self.assertNotIn("The game files were not changed", hand)
        self.assertNotIn("no findings..", hand)
        board_page = (self.ws / "board" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Handover: Example Project", board_page)
        self.assertIn("Apply the brand", board_page)
        self.assertNotIn("Do you approve this kit?", board_page)
        self.assertIn("board/index.html", approved["files"])
        subprocess.run(["sh", "-n", str(self.ws / "build" / "rebuild.sh")], check=True)
        again = handover.generate(self.ws)
        self.assertEqual(again["handover"], "HANDOVER.md")
        self.assertEqual(again["next"]["action"], "ask")
        self.assertEqual(again["next"]["package"], "apply-brand")
        self.assertIn("Shall I make", again["tell_client"])
        # The packages are offered, not reported; other slips are.
        slips = [w for w in again["warnings"] if w.startswith("audit:")]
        self.assertEqual(slips, ["audit: work/system-r01 has no critique; fix: run vst.py "
                                 "review system-r01, then vst.py critique system-r01"])
        (self.ws / "work" / "scratch").mkdir()
        slips = [w for w in handover.generate(self.ws)["warnings"] if w.startswith("audit:")]
        self.assertEqual(len(slips), 2, slips)
        self.assertIn("not rounds (no round.json or package.json): scratch", slips[0])
        (self.ws / "work" / "scratch").rmdir()
        code, out = run_cli("handover", cwd=self.root)
        self.assertEqual((code, out["ok"], out["handover"]), (0, True, "HANDOVER.md"))
        run_cli("step", "handover", "--question", "Anything missing before we finish?",
                cwd=self.root)
        code, out = run_cli("status", cwd=self.root)
        self.assertEqual((out["next"]["action"], out["next"]["package"]), ("ask", "apply-brand"))
        self.assertIn("package start apply-brand", out["next"]["if_yes"])
        studio = load_state(self.ws)
        studio["product_changes"] = [{
            "date": "2026-11-30", "files": ["index.html", "src/style.css"],
            "said": "apply it", "round": "apply-r01"}]
        (self.ws / "records" / "studio.json").write_text(
            json.dumps(studio, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        handover.generate(self.ws)
        hand = (self.ws / "HANDOVER.md").read_text(encoding="utf-8")
        self.assertIn("index.html", hand)
        self.assertIn("src/style.css", hand)
        self.assertIn("client said: apply it", hand)
        self.assertIn("These are the product changes recorded by Vistelier", hand)

    @unittest.skipUnless(RSVG, "rsvg-convert is not installed")
    def test_cli(self):
        code, out = run_cli("kit", "check", cwd=self.root)
        self.assertEqual((code, out["ok"], out["problems"]), (0, True, []))
        self.brand["typography"]["scale"] = []
        self.write_brand()
        code, out = run_cli("kit", "check", cwd=self.root)
        self.assertEqual((code, out["ok"]), (1, True))

    def test_handover_needs_an_approved_kit(self):
        with self.assertRaises(UserError):
            handover.generate(self.ws)

    def test_cli_missing_said(self):
        code, out = run_cli("kit", "approve", cwd=self.root)
        self.assertEqual(code, 1)
        self.assertIn("required", out["error"])


if __name__ == "__main__":
    unittest.main()

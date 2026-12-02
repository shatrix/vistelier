import hashlib
import json
import shutil
import unittest
from pathlib import Path

from tests.helpers import ROOT, run_cli, temp_dir
from vistelier.state import load_state, set_step, write_record

FIXTURES = ROOT / "tests" / "fixtures" / "projects"


def tree_hash(root: Path, skip: Path | None = None) -> dict:
    out = {}
    for p in sorted(root.rglob("*")):
        if skip and (p == skip or skip in p.parents):
            continue
        out[p.relative_to(root).as_posix()] = (
            hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else "dir")
    return out


class StartTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.base = Path(self._tmp.name)

    def project(self, kind="saas") -> Path:
        dest = self.base / f"p {kind}"
        shutil.copytree(FIXTURES / kind, dest)
        return dest

    def test_every_fixture(self):
        for fixture in sorted(p.name for p in FIXTURES.iterdir() if p.is_dir()):
            with self.subTest(fixture=fixture):
                proj = self.project(fixture)
                code, out = run_cli("start", "--project", str(proj), cwd=self.base)
                self.assertEqual(code, 0, out)
                self.assertTrue(out["ok"])
                self.assertTrue(out["new"])
                self.assertEqual(out["step"], "discovery")
                self.assertIn("discovery", out["resume"])
                self.assertEqual(set(out["project"]), {"name", "type_guess", "existing_art"})
                self.assertIsInstance(out["missing_capabilities"], list)
                self.assertEqual([o["capability"] for o in out["install_offers"]],
                                 out["missing_capabilities"])
                self.assertIsInstance(out["install_commands"], list)
                self.assertTrue(Path(out["board"]).is_file())
                self.assertTrue((proj / "brand" / "board" / "index.html").is_file())
                self.assertTrue((proj / "brand" / "records" / "project.json").is_file())
                self.assertTrue((proj / "brand" / "records" / "environment.json").is_file())
                self.assertIn("I can make:", out["intro"])
                self.assertEqual(out["intro"].count("?"), 1)
                self.assertIn("Not yet", out["intro"])
                self.assertNotIn("vst.py", out["intro"])
                # the intro asks the first question; say it once, then wait
                self.assertEqual(out["tell_client"], out["intro"])
                self.assertEqual(set(out["next"]), {"action", "then_ask"})
                self.assertEqual(out["next"]["action"], "wait")
                self.assertEqual(len(out["next"]["then_ask"]), 2)
                self.assertNotIn("who is it for", json.dumps(out["next"]))
                code, st = run_cli("status", "--project", str(proj), cwd=self.base)
                self.assertEqual(code, 0, st)
                self.assertEqual(st["tell_client"].count("who is it for?"), 1)
                self.assertEqual(st["tell_client"], out["intro"].splitlines()[-1])
                self.assertEqual(set(st["next"]), {"action", "then_ask"})
                self.assertNotIn("who is it for", json.dumps(st["next"]))
                self.assertTrue(out["services"]["now"])

    def test_game_intro_names_the_next_packages_without_offering_them(self):
        proj = self.project("game")
        code, out = run_cli("start", "--project", str(proj), cwd=self.base)
        self.assertEqual(code, 0, out)
        self.assertEqual([s["id"] for s in out["services"]["packages"]],
                         ["apply-brand", "store-screenshots", "social-posts",
                          "landing-page", "one-page-pdf", "motion-video"])
        self.assertIn("launch posts for social media", out["intro"])
        self.assertIn("branded screenshots for a store page or website", out["intro"])
        self.assertIn("a one-page launch site", out["intro"])
        self.assertIn("a one-page PDF you can print or share", out["intro"])
        self.assertIn("a short silent logo loop", out["intro"])
        self.assertIn("mobile app-store screenshot sizes", out["intro"])
        self.assertNotIn("SoundCraft", out["intro"])
        self.assertNotIn("EffectCraft", out["intro"])

    def test_second_run_keeps_state_and_edits(self):
        proj = self.project()
        run_cli("start", "--project", str(proj), cwd=self.base)
        brief = proj / "brand" / "records" / "brief.md"
        brief.write_text("My edited brief\n", encoding="utf-8")
        run_cli("step", "taste", "--project", str(proj), cwd=self.base)
        code, out = run_cli("start", "--project", str(proj), cwd=self.base)
        self.assertEqual(code, 0, out)
        self.assertFalse(out["new"])
        self.assertEqual(out["step"], "taste")
        self.assertEqual(brief.read_text(encoding="utf-8"), "My edited brief\n")

    def test_second_run_after_hello_start_stays_discovery(self):
        proj = self.project()
        run_cli("start", "--project", str(proj), cwd=self.base)
        code, out = run_cli("start", "--project", str(proj), cwd=self.base)
        self.assertEqual((code, out["new"], out["step"]), (0, False, "discovery"))

    def test_keeps_round_and_shows_question(self):
        proj = self.project()
        run_cli("start", "--project", str(proj), cwd=self.base)
        ws = proj / "brand"
        d = ws / "work" / "logo-r01"
        d.mkdir(parents=True)
        (d / "round.json").write_text(json.dumps({
            "id": "logo-r01", "gate": "logo", "question": "Which mark feels right?",
            "options": [{"id": "A", "label": "Mark A", "images": []}]}), encoding="utf-8")
        set_step(ws, "logo", None, "logo-r01")
        code, out = run_cli("start", "--project", str(proj), cwd=self.base)
        self.assertEqual(code, 0, out)
        self.assertEqual(out["step"], "logo")
        self.assertIn("logo-r01", out["resume"])
        self.assertIn("Which mark feels right?",
                      Path(out["board"]).read_text(encoding="utf-8"))

    def test_missing_round_folder_falls_back_to_welcome(self):
        proj = self.project()
        run_cli("start", "--project", str(proj), cwd=self.base)
        set_step(proj / "brand", "logo", None, "logo-r09")
        code, out = run_cli("start", "--project", str(proj), cwd=self.base)
        self.assertEqual(code, 0, out)
        self.assertTrue(any("logo-r09" in w for w in out["warnings"]), out)
        self.assertIn("What happens next", Path(out["board"]).read_text(encoding="utf-8"))
        code, out = run_cli("board", "--round", "logo-r09", "--project", str(proj),
                            cwd=self.base)
        self.assertEqual(code, 1, out)

    def test_refuses_the_skill_folder(self):
        skill = ROOT / "skills" / "vistelier"
        for sub in ("", "scripts"):
            target = str(skill / sub) if sub else str(skill)
            for cmd in ("init", "start", "status"):
                code, out = run_cli(cmd, "--project", target, cwd=self.base)
                self.assertEqual((code, out["ok"]), (1, False), (cmd, sub, out))
                self.assertIn("skill's own folder", out["error"])
        self.assertFalse((skill / "brand").exists())

    def test_product_files_untouched(self):
        proj = self.project()
        before = tree_hash(proj)
        run_cli("start", "--project", str(proj), cwd=self.base)
        run_cli("start", "--project", str(proj), cwd=self.base)
        after = tree_hash(proj, skip=proj / "brand")
        self.assertEqual(before, after)

    def test_custom_folder(self):
        proj = self.project()
        code, out = run_cli("start", "--project", str(proj), "--folder", "vistelier",
                            cwd=self.base)
        self.assertEqual(code, 0, out)
        self.assertTrue((proj / "vistelier" / "board" / "index.html").is_file())

    def test_foreign_brand_folder_is_a_plain_error(self):
        proj = self.project()
        (proj / "brand").mkdir()
        (proj / "brand" / "mine.txt").write_text("x", encoding="utf-8")
        code, out = run_cli("start", "--project", str(proj), cwd=self.base)
        self.assertEqual(code, 1)
        self.assertFalse(out["ok"])
        self.assertIn("error", out)

    def test_not_a_folder(self):
        code, out = run_cli("start", "--project", str(self.base / "nope"), cwd=self.base)
        self.assertEqual(code, 1)
        self.assertFalse(out["ok"])

    def test_start_rewrites_hand_edited_bad_records(self):
        proj = self.project()
        run_cli("start", "--project", str(proj), cwd=self.base)
        ws = proj / "brand"
        write_record(ws / "records" / "project.json", {
            "name": 5, "type_guess": ["x"], "existing_art": "logo.svg",
            "existing_art_more": "many"})
        write_record(ws / "records" / "environment.json", {
            "capabilities": ["vector"], "missing_capabilities": "video"})
        code, out = run_cli("start", "--project", str(proj), cwd=self.base)
        self.assertEqual(code, 0, out)
        rec = json.loads((ws / "records" / "project.json").read_text(encoding="utf-8"))
        self.assertIsInstance(rec, dict)
        self.assertIsInstance(rec["type_guess"], str)
        self.assertIsInstance(rec["existing_art"], list)
        env = json.loads((ws / "records" / "environment.json").read_text(encoding="utf-8"))
        self.assertIsInstance(env["capabilities"], dict)
        self.assertIsInstance(env["missing_capabilities"], list)

    def test_hello_clears_stale_round(self):
        proj = self.project()
        run_cli("start", "--project", str(proj), cwd=self.base)
        ws = proj / "brand"
        set_step(ws, "hello", None, "logo-r09")
        code, out = run_cli("start", "--project", str(proj), cwd=self.base)
        self.assertEqual(code, 0, out)
        self.assertEqual(out["step"], "discovery")
        self.assertNotIn("logo-r09", out["resume"])
        self.assertFalse(load_state(ws).get("round"))
        self.assertIn("What happens next", Path(out["board"]).read_text(encoding="utf-8"))

    def test_other_folder_for_existing_workspace_warns(self):
        proj = self.project()
        run_cli("start", "--project", str(proj), cwd=self.base)
        code, out = run_cli("start", "--project", str(proj), "--folder", "vistelier",
                            cwd=self.base)
        self.assertEqual(code, 0, out)
        self.assertFalse(out["new"])
        self.assertTrue(any("existing workspace" in w for w in out["warnings"]))
        self.assertFalse((proj / "vistelier").exists())


if __name__ == "__main__":
    unittest.main()

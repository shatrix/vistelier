import json
import unittest
from pathlib import Path

from tests.helpers import run_cli, temp_dir, write_png
from vistelier import apply, kit, locks, packages
from vistelier.cli_util import UserError
from vistelier.state import load_state, write_record
from vistelier.workspace import init_workspace


class ApplyTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.ws = init_workspace(self.root)
        write_record(self.ws / "records" / "project.json",
                     {"name": "Example Game", "type_guess": "game", "existing_art": []})
        (self.root / "index.html").write_text("<h1>Old</h1>\n", encoding="utf-8")
        (self.root / "src").mkdir()
        (self.root / "src" / "style.css").write_text("body { color: red; }\n", encoding="utf-8")
        source = self.ws / "work" / "apply-r01" / "apply"
        source.mkdir(parents=True)
        (source / "index.html").write_text("<h1>New</h1>\n", encoding="utf-8")
        (source / "style.css").write_text("body { color: var(--brand); }\n", encoding="utf-8")
        for part in kit.LOCK_PARTS:
            locks.lock_part(self.ws, part, "client approved the kit: yes")

    def test_plan_does_not_touch_product(self):
        before = (self.root / "index.html").read_bytes()
        result = apply.plan(self.ws, "apply-r01", [
            "index.html=work/apply-r01/apply/index.html",
            "src/style.css=work/apply-r01/apply/style.css"])
        self.assertIn("work/apply-r01/apply.plan.json", result["plan"])
        self.assertEqual((self.root / "index.html").read_bytes(), before)
        diff = (self.ws / "work" / "apply-r01" / "apply.diff").read_text(encoding="utf-8")
        self.assertIn("-<h1>Old</h1>", diff)
        self.assertIn("+<h1>New</h1>", diff)
        self.assertEqual(len(result["entries"]), 2)
        self.assertEqual(load_state(self.ws)["packages"][0]["status"], "first-ready")

    def test_plan_counts_changed_and_new_files_apart(self):
        # A field run told the client "the exact change is 11 files": 5 edits and 6 new files.
        source = self.ws / "work" / "apply-r01" / "apply"
        (source / "brand.css").write_text(":root { --brand: #123456; }\n", encoding="utf-8")
        (source / "fav.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>\n",
                                        encoding="utf-8")
        result = apply.plan(self.ws, "apply-r01", [
            "index.html=work/apply-r01/apply/index.html",
            "src/brand.css=work/apply-r01/apply/brand.css",
            "public/fav.svg=work/apply-r01/apply/fav.svg"])
        self.assertEqual(result["changed"], ["index.html"])
        self.assertEqual(result["new"], ["src/brand.css", "public/fav.svg"])
        self.assertEqual(result["summary"], "1 changed file and 2 new files")
        self.assertIn("ready: 1 changed file and 2 new files.", result["tell_client"])
        nxt = result["next"]
        self.assertEqual(nxt["if_yes"], 'vst.py apply run --round apply-r01 --said "<their words>"')
        self.assertEqual(nxt["if_no"], "vst.py package skip apply-brand")
        self.assertEqual(nxt["if_stop"], packages.STOP_COMMAND)
        tell, _ = packages.next_after_kit(self.ws)
        self.assertIn("would change: 1 changed file and 2 new files.", tell)

    def test_change_summary_words(self):
        self.assertEqual(apply.change_summary(["a"] * 5, ["b"] * 6),
                         "5 changed files and 6 new files")
        self.assertEqual(apply.change_summary([], ["b"]), "1 new file")
        self.assertEqual(apply.change_summary(["a", "b"], []), "2 changed files")

    def test_run_and_undo(self):
        plan = apply.plan(self.ws, "apply-r01", [
            "index.html=work/apply-r01/apply/index.html",
            "src/style.css=work/apply-r01/apply/style.css"])
        result = apply.run(self.ws, "apply-r01", "Yes, apply these files")
        self.assertEqual((self.root / "index.html").read_text(), "<h1>New</h1>\n")
        self.assertIn("index.html", result["applied"])
        self.assertTrue((self.ws / "work" / "apply-r01" / "apply.backup.json").is_file())
        changes = load_state(self.ws)["product_changes"]
        self.assertEqual(changes[-1]["files"], ["index.html", "src/style.css"])
        self.assertEqual(load_state(self.ws)["packages"][-1]["status"], "done")
        apply.undo(self.ws, "apply-r01")
        self.assertEqual((self.root / "index.html").read_text(), "<h1>Old</h1>\n")
        self.assertEqual((self.root / "src" / "style.css").read_text(),
                         "body { color: red; }\n")
        self.assertEqual(load_state(self.ws)["product_changes"][-1]["action"], "undo")

    def test_undo_refuses_a_missing_backup(self):
        apply.plan(self.ws, "apply-r01", ["index.html=work/apply-r01/apply/index.html"])
        apply.run(self.ws, "apply-r01", "Yes, apply these files")
        (self.ws / "work" / "apply-r01" / "apply-backup" / "index.html").unlink()
        with self.assertRaises(UserError) as cm:
            apply.undo(self.ws, "apply-r01")
        self.assertIn("backup is missing", str(cm.exception))
        self.assertEqual((self.root / "index.html").read_text(), "<h1>New</h1>\n")

    def test_plan_refuses_protected_and_outside(self):
        for pair in ("../outside.html=work/apply-r01/apply/index.html",
                     "index.html=../outside.html",
                     ".git/config=work/apply-r01/apply/index.html",
                     "package-lock.json=work/apply-r01/apply/index.html",
                     "build/output.js=work/apply-r01/apply/index.html",
                     "dist/icon.png=work/apply-r01/apply/favicon.png"):
            with self.subTest(pair=pair), self.assertRaises(UserError):
                apply.plan(self.ws, "apply-r01", [pair])

    def test_plan_allows_desktop_icon_sources(self):
        source = self.ws / "work" / "apply-r01" / "apply" / "icon.png"
        write_png(source, 32, 32)
        (self.root / "build" / "icons").mkdir(parents=True)
        write_png(self.root / "build" / "icons" / "icon.png", 16, 16)
        result = apply.plan(self.ws, "apply-r01", [
            "build/icons/icon.png=work/apply-r01/apply/icon.png",
            "build/icon.png=work/apply-r01/apply/icon.png",
            "src-tauri/icons/icon.png=work/apply-r01/apply/icon.png",
        ])
        self.assertEqual(sorted(result["files"]),
                         ["build/icon.png", "build/icons/icon.png",
                          "src-tauri/icons/icon.png"])

    def test_plan_refuses_unlisted_binary(self):
        source = self.ws / "work" / "apply-r01" / "apply" / "asset.bin"
        source.write_bytes(b"\xff\xfe\x00")
        with self.assertRaises(UserError) as cm:
            apply.plan(self.ws, "apply-r01", ["asset.bin=work/apply-r01/apply/asset.bin"])
        self.assertIn("font or favicon", str(cm.exception))

    def test_plan_accepts_a_favicon_or_font(self):
        source = self.ws / "work" / "apply-r01" / "apply" / "favicon.png"
        write_png(source, 32, 32)
        result = apply.plan(self.ws, "apply-r01",
                            ["favicon.png=work/apply-r01/apply/favicon.png"])
        self.assertEqual(result["entries"][0]["kind"], "binary")
        diff = (self.ws / "work" / "apply-r01" / "apply.diff").read_text(encoding="utf-8")
        self.assertIn("Binary files", diff)
        self.assertIn("favicon.png", diff)

    def test_second_run_keeps_the_first_backup(self):
        apply.plan(self.ws, "apply-r01", ["index.html=work/apply-r01/apply/index.html"])
        apply.run(self.ws, "apply-r01", "Yes, apply these files")
        backup = self.ws / "work" / "apply-r01" / "apply-backup" / "index.html"
        original = backup.read_bytes()
        with self.assertRaises(UserError):
            apply.run(self.ws, "apply-r01", "Yes, apply these files")
        self.assertEqual(backup.read_bytes(), original)
        self.assertTrue((self.ws / "work" / "apply-r01" / "apply.backup.json").is_file())

    def test_changed_source_or_target_is_refused(self):
        apply.plan(self.ws, "apply-r01", ["index.html=work/apply-r01/apply/index.html"])
        (self.ws / "work" / "apply-r01" / "apply" / "index.html").write_text(
            "<h1>Changed</h1>\n", encoding="utf-8")
        with self.assertRaises(UserError) as cm:
            apply.run(self.ws, "apply-r01", "yes")
        self.assertIn("changed", str(cm.exception))

    def test_package_apply_flow(self):
        packages.start(self.ws, "apply-brand", "apply-r01")
        apply.plan(self.ws, "apply-r01",
                   ["index.html=work/apply-r01/apply/index.html"])
        first = packages.finish(self.ws, "apply-brand")
        self.assertTrue(first["first_ready"])
        self.assertIn("work/apply-r01/apply.diff", first["files"])
        result = packages.approve(self.ws, "apply-brand", "Yes, these files")
        self.assertEqual(result["applied"], ["index.html"])
        with self.assertRaises(UserError):
            apply.run(self.ws, "apply-r01", "Yes, these files")
        status = load_state(self.ws)["packages"]
        self.assertEqual(status[-1]["status"], "done")
        self.assertIn("index.html", load_state(self.ws)["product_changes"][-1]["files"])
        package = json.loads((self.ws / "work" / "apply-r01" / "package.json").read_text())
        self.assertEqual(package["status"], "done")
        decisions = json.loads((self.ws / "records" / "decisions.json").read_text())
        approval = next(d for d in decisions if d["gate"] == "packages"
                        and "apply.diff" in " ".join(d["shown"]))
        self.assertEqual(approval["round"], "apply-r01")
        self.assertEqual(decisions[-1]["round"], "apply-r01")

    def test_cli_plan_and_undo(self):
        code, out = run_cli("apply", "plan", "--round", "apply-r01",
                            "--file", "index.html=work/apply-r01/apply/index.html",
                            cwd=self.root)
        self.assertEqual((code, out["ok"]), (0, True))
        code, out = run_cli("apply", "run", "--round", "apply-r01",
                            "--said", "client approved the kit: yes", cwd=self.root)
        self.assertEqual((code, out["ok"]), (0, True))
        self.assertIn("index.html", out["applied"])
        code, out = run_cli("apply", "undo", "--round", "apply-r01", cwd=self.root)
        self.assertEqual((code, out["ok"]), (0, True))
        self.assertEqual((self.root / "index.html").read_text(), "<h1>Old</h1>\n")

    def test_run_refuses_without_an_approved_kit(self):
        for part in kit.LOCK_PARTS:
            locks.unlock_part(self.ws, part)
        apply.plan(self.ws, "apply-r01", ["index.html=work/apply-r01/apply/index.html"])
        with self.assertRaises(UserError) as cm:
            apply.run(self.ws, "apply-r01", "Yes, apply these files")
        self.assertIn("kit is not approved", str(cm.exception))
        self.assertEqual((self.root / "index.html").read_text(), "<h1>Old</h1>\n")

    def test_run_refuses_a_generic_yes(self):
        apply.plan(self.ws, "apply-r01", ["index.html=work/apply-r01/apply/index.html"])
        for words in ("ok", "Go.", "continue"):
            with self.subTest(words=words), self.assertRaises(UserError) as cm:
                apply.run(self.ws, "apply-r01", words)
            self.assertIn("not a clear yes", str(cm.exception))
        self.assertEqual((self.root / "index.html").read_text(), "<h1>Old</h1>\n")

    def test_run_refuses_a_plan_that_is_not_the_latest(self):
        apply.plan(self.ws, "apply-r01", ["index.html=work/apply-r01/apply/index.html"])
        packages.set_status(self.ws, "apply-brand", "first-ready", round="apply-r02")
        with self.assertRaises(UserError) as cm:
            apply.run(self.ws, "apply-r01", "Yes, apply these files")
        self.assertIn("latest apply plan", str(cm.exception))

    def test_replan_in_an_applied_round_keeps_the_original(self):
        source = self.ws / "work" / "apply-r01" / "apply" / "index.html"
        apply.plan(self.ws, "apply-r01", ["index.html=work/apply-r01/apply/index.html"])
        apply.run(self.ws, "apply-r01", "Yes, apply these files")
        source.write_text("<h1>Newer</h1>\n", encoding="utf-8")
        with self.assertRaises(UserError) as cm:
            apply.plan(self.ws, "apply-r01", ["index.html=work/apply-r01/apply/index.html"])
        self.assertIn("already applied", str(cm.exception))
        apply.undo(self.ws, "apply-r01")
        self.assertEqual((self.root / "index.html").read_text(), "<h1>Old</h1>\n")

    def test_undo_then_apply_again_in_the_same_round(self):
        source = self.ws / "work" / "apply-r01" / "apply" / "index.html"
        apply.plan(self.ws, "apply-r01", ["index.html=work/apply-r01/apply/index.html"])
        apply.run(self.ws, "apply-r01", "Yes, apply these files")
        apply.undo(self.ws, "apply-r01")
        with self.assertRaises(UserError):
            apply.undo(self.ws, "apply-r01")
        source.write_text("<h1>Newer</h1>\n", encoding="utf-8")
        apply.plan(self.ws, "apply-r01", ["index.html=work/apply-r01/apply/index.html"])
        apply.run(self.ws, "apply-r01", "Yes, the newer version")
        self.assertEqual((self.root / "index.html").read_text(), "<h1>Newer</h1>\n")
        apply.undo(self.ws, "apply-r01")
        self.assertEqual((self.root / "index.html").read_text(), "<h1>Old</h1>\n")

    def test_secrets_are_protected_and_a_brand_folder_is_not(self):
        for pair in (".npmrc=work/apply-r01/apply/index.html",
                     "certs/server.pem=work/apply-r01/apply/index.html",
                     ".ssh/config=work/apply-r01/apply/index.html",
                     ".env.local=work/apply-r01/apply/index.html"):
            with self.subTest(pair=pair), self.assertRaises(UserError):
                apply.plan(self.ws, "apply-r01", [pair])
        result = apply.plan(self.ws, "apply-r01",
                            ["src/brand/theme.css=work/apply-r01/apply/style.css"])
        self.assertEqual(result["files"], ["src/brand/theme.css"])


if __name__ == "__main__":
    unittest.main()

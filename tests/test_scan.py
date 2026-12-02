import json
import shutil
import time
import unittest
from pathlib import Path

from tests.helpers import ROOT, run_cli, temp_dir
from vistelier.project_types import SIGNALS, TYPES
from vistelier.scan import scan_project

FIXTURES = ROOT / "tests" / "fixtures" / "projects"


class ScanTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def copy_fixture(self, name: str) -> Path:
        dest = self.root / name
        shutil.copytree(FIXTURES / name, dest)
        return dest

    def test_types(self):
        self.assertEqual(TYPES, ("saas", "mobile", "desktop", "oss", "game", "ecommerce",
                                 "physical", "personal", "agency", "media"))
        self.assertEqual(set(SIGNALS), set(TYPES))
        for signals in SIGNALS.values():
            for kind, pattern, weight in signals:
                self.assertIn(kind, {"file", "dir", "dep", "keyword"})
                self.assertTrue(pattern)
                self.assertGreater(weight, 0)

    def test_each_fixture_guesses_its_own_type(self):
        for type_id in TYPES:
            with self.subTest(type_id):
                result = scan_project(self.copy_fixture(type_id), set())
                self.assertEqual(result["type_guess"], type_id, result["type_scores"])
                self.assertEqual(set(result["type_scores"]), set(TYPES))
                others = [s for t, s in result["type_scores"].items() if t != type_id]
                self.assertLess(max(others), result["type_scores"][type_id])
                self.assertFalse(result["truncated"])

    def test_result_shape_and_names(self):
        result = scan_project(self.copy_fixture("saas"), set())
        self.assertEqual(set(result), {"name", "description", "readme_excerpt", "languages",
                                       "type_guess", "type_scores", "signals_found",
                                       "existing_art", "existing_art_more", "files_scanned", "truncated"})
        self.assertEqual(result["name"], "example-dashboard")
        self.assertEqual(result["description"], "Weekly goals for teams")
        self.assertEqual(result["files_scanned"], 3)
        self.assertEqual(result["languages"], {".json": 1, ".md": 1, ".svg": 1})
        self.assertIn("dep:next", result["signals_found"])
        self.assertEqual(result["name"], scan_project(self.root / "saas", set())["name"])

    def test_name_from_readme_heading_then_folder(self):
        self.assertEqual(scan_project(self.copy_fixture("media"), set())["name"], "Example Hour")
        bare = self.root / "bare folder ü"
        bare.mkdir()
        (bare / "notes.txt").write_text("x")
        self.assertEqual(scan_project(bare, set())["name"], "bare folder ü")

    def test_existing_art(self):
        saas = self.copy_fixture("saas")
        (saas / "assets").mkdir()
        (saas / "assets" / "Favicon.ICO").write_bytes(b"")
        (saas / "assets" / "photo.png").write_bytes(b"")
        result = scan_project(saas, set())
        self.assertEqual(result["existing_art"], ["assets/Favicon.ICO", "logo.svg"])

    def test_skipped_folders(self):
        saas = self.copy_fixture("saas")
        base = scan_project(saas, set())["files_scanned"]
        for name in ("node_modules", ".git", "dist", "target", "vendor",
                     ".agents", ".claude", ".codex", ".opencode"):
            (saas / name).mkdir()
            for i in range(100):
                (saas / name / f"f{i}.js").write_text("x")
        (saas / "brand").mkdir()
        (saas / "brand" / "logo.svg").write_text("x")
        result = scan_project(saas, {(saas / "brand").resolve()})
        self.assertEqual(result["files_scanned"], base)
        self.assertEqual(result["existing_art"], ["logo.svg"])

    def test_test_fixture_folders_do_not_count(self):
        app = self.root / "webapp"
        (app / "src").mkdir(parents=True)
        (app / "README.md").write_text("# Webapp\n\nA dashboard.\n", encoding="utf-8")
        for top in ("tests", "test", "fixtures"):
            for sub in ("android", "ios"):
                (app / top / "fixtures" / sub).mkdir(parents=True)
            (app / top / "fixtures" / "app-logo.svg").write_text("x")
            (app / top / "fixtures" / "pubspec.yaml").write_text("name: x\n")
        result = scan_project(app, set())
        self.assertNotEqual(result["type_guess"], "mobile")
        self.assertEqual(result["type_scores"]["mobile"], 0)
        self.assertEqual(result["existing_art"], [])
        (app / "android").mkdir()
        (app / "ios").mkdir()
        self.assertEqual(scan_project(app, set())["type_guess"], "mobile")

    def test_node_modules_thousand_files(self):
        saas = self.copy_fixture("saas")
        base = scan_project(saas, set())["files_scanned"]
        nm = saas / "node_modules" / "pkg"
        nm.mkdir(parents=True)
        for i in range(1000):
            (nm / f"f{i}.js").write_text("x")
        self.assertEqual(scan_project(saas, set())["files_scanned"], base)

    def test_truncates_at_20000_files(self):
        big = self.root / "big"
        big.mkdir()
        for d in range(21):
            sub = big / f"d{d}"
            sub.mkdir()
            for i in range(1000 if d < 20 else 50):
                (sub / f"f{i}.txt").touch()
        start = time.monotonic()
        result = scan_project(big, set())
        self.assertLess(time.monotonic() - start, 10)
        self.assertTrue(result["truncated"])
        self.assertEqual(result["files_scanned"], 20000)

    def test_exactly_20000_files_is_not_truncated(self):
        big = self.root / "big"
        big.mkdir()
        for i in range(20000):
            (big / f"f{i}.txt").touch()
        result = scan_project(big, set())
        self.assertEqual((result["files_scanned"], result["truncated"]), (20000, False))

    def test_big_readme(self):
        proj = self.root / "bigreadme"
        proj.mkdir()
        (proj / "README.md").write_text("# Big One\n\n" + ("podcast " * 700000), encoding="utf-8")
        result = scan_project(proj, set())
        self.assertLessEqual(len(result["readme_excerpt"]), 600)
        self.assertEqual(result["name"], "Big One")

    def test_binary_and_broken_files_are_tolerated(self):
        proj = self.root / "odd"
        proj.mkdir()
        (proj / "README.md").write_bytes(b"\xff\xfe\x00 not text \xc3")
        (proj / "package.json").write_text("{broken")
        result = scan_project(proj, set())
        self.assertEqual(result["type_guess"], "unknown")

    def test_empty_folder_is_unknown(self):
        empty = self.root / "empty one"
        empty.mkdir()
        result = scan_project(empty, set())
        self.assertEqual((result["type_guess"], result["name"]), ("unknown", "empty one"))
        self.assertEqual((result["files_scanned"], result["languages"]), (0, {}))
        self.assertEqual(set(result["type_scores"].values()), {0})

    def test_tie_is_unknown(self):
        proj = self.root / "tie"
        proj.mkdir()
        (proj / "README.md").write_text("A podcast and a portfolio.")
        result = scan_project(proj, set())
        self.assertEqual(result["type_scores"]["media"], result["type_scores"]["personal"])
        self.assertEqual(result["type_guess"], "unknown")

    def test_symlinked_readme_and_manifest_not_read(self):
        outside = self.root / "outside"
        outside.mkdir()
        (outside / "secret.md").write_text("# Leaked\n\nTOPSECRET podcast episode", "utf-8")
        (outside / "pkg.json").write_text('{"name": "leaked", "dependencies": {"next": "1"}}')
        proj = self.root / "linked"
        proj.mkdir()
        (proj / "README.md").symlink_to(outside / "secret.md")
        (proj / "package.json").symlink_to(outside / "pkg.json")
        result = scan_project(proj, set())
        self.assertEqual(result["readme_excerpt"], "")
        self.assertEqual((result["name"], result["type_guess"]), ("linked", "unknown"))
        self.assertNotIn("TOPSECRET", json.dumps(result))

    def test_manifest_prose_does_not_score(self):
        proj = self.root / "prose"
        proj.mkdir()
        (proj / "pyproject.toml").write_text(
            '[project]\nname = "tidy-tool"\ndescription = "next express rails react"\n'
            'dependencies = [\n  "requests>=2",\n]\n')
        (proj / "Gemfile").write_text('# next express\ngem "rake"\n')
        result = scan_project(proj, set())
        self.assertEqual(result["type_scores"]["saas"], 0)
        self.assertEqual(result["name"], "tidy-tool")
        self.assertEqual(result["description"], "next express rails react")

    def test_manifest_dependency_sections(self):
        cases = {
            "pyproject.toml": ('[project]\nname = "x"\ndependencies = ["django>=4", "a"]\n',
                               "dep:django"),
            "Cargo.toml": ('[package]\nname = "x"\n[dependencies]\nbevy = "0.13"\n',
                           "dep:bevy"),
            "pubspec.yaml": ("name: x\ndependencies:\n  expo: 1\n", "dep:expo"),
            "Gemfile": ("source 'https://rubygems.org'\ngem 'rails', '~> 7'\n", "dep:rails"),
            "go.mod": ("module example.com/x\n\nrequire (\n\tgithub.com/a/phaser v1\n)\n",
                       "dep:phaser"),
        }
        for fname, case in cases.items():
            with self.subTest(fname):
                proj = self.root / ("m-" + fname)
                proj.mkdir()
                (proj / fname).write_text(case[0])
                self.assertIn(case[1], scan_project(proj, set())["signals_found"])

    def test_existing_art_is_capped(self):
        proj = self.root / "art"
        proj.mkdir()
        for i in range(205):
            (proj / f"logo{i:03d}.svg").touch()
        result = scan_project(proj, set())
        self.assertEqual((len(result["existing_art"]), result["existing_art_more"]), (200, 5))
        self.assertEqual(scan_project(self.copy_fixture("saas"), set())["existing_art_more"], 0)

    def test_skip_path_through_symlinked_root(self):
        saas = self.copy_fixture("saas")
        (saas / "brand").mkdir()
        (saas / "brand" / "logo.svg").write_text("x")
        link = self.root / "link"
        link.symlink_to(saas)
        result = scan_project(link, {link / "brand"})
        self.assertEqual(result["existing_art"], ["logo.svg"])

    def test_cli_writes_project_record(self):
        proj = self.copy_fixture("saas")
        self.assertEqual(run_cli("init", cwd=proj)[0], 0)
        (proj / "brand" / "extra-logo.svg").write_text("x")
        code, out = run_cli("scan", cwd=proj)
        self.assertEqual((code, out["ok"], out["type_guess"]), (0, True, "saas"))
        self.assertEqual(out["existing_art"], ["logo.svg"])
        record = json.loads((proj / "brand" / "records" / "project.json").read_text("utf-8"))
        self.assertEqual({k: v for k, v in out.items() if k != "ok"}, record)

    def test_cli_without_workspace_fails(self):
        code, out = run_cli("scan", cwd=self.copy_fixture("saas"))
        self.assertEqual((code, out["ok"]), (1, False))


if __name__ == "__main__":
    unittest.main()

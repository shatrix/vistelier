import copy
import hashlib
import json
import unittest
import urllib.request
from unittest import mock
from pathlib import Path

from tests.helpers import run_cli, temp_dir
from vistelier import fonts
from vistelier.cli_util import UserError
from vistelier.workspace import init_workspace

FIX = Path(__file__).resolve().parent / "fixtures" / "fonts"


def spec(name, path=None):
    data = (FIX / name).read_bytes()
    out = {"url": (FIX / name).resolve().as_uri(), "sha256": hashlib.sha256(data).hexdigest(),
           "bytes": len(data)}
    if path:
        out["path"] = path
    return out


def family(slug, name, scripts, genre, files):
    return {"slug": slug, "family": name, "scripts": scripts, "genre": genre,
            "character": "Plain and friendly", "uses": ["body"], "pairs": [],
            "licence": "OFL-1.1", "weights": [400, 700] if len(files) > 1 else [400],
            "files": [spec(f, f"ofl/{slug}/{f}") for f in files],
            "licence_file": spec("OFL.txt")}


def catalogue():
    return {"source": "google/fonts", "commit": "abc", "families": [
        family("example-sans", "Example Sans", ["latin"], "sans",
               ["ExampleSans-Regular.ttf", "ExampleSans-Bold.ttf"]),
        family("example-naskh", "Example Naskh", ["arabic", "latin"], "naskh",
               ["ExampleNaskh-Regular.ttf"]),
        family("another-arabic", "Another Arabic", ["arabic"], "kufi",
               ["ExampleNaskh-Regular.ttf"]),
    ]}


class CatalogueTests(unittest.TestCase):
    def test_shipped_catalogue_loads(self):
        cat = fonts.load_catalogue()
        self.assertEqual(cat["source"], "google/fonts")

    def test_bad_shape(self):
        with temp_dir() as d:
            p = Path(d) / "c.json"
            for bad in ({}, {"source": "x", "commit": "", "families": {}},
                        {"source": "x", "commit": "", "families": [{"slug": "../x"}]}):
                p.write_text(json.dumps(bad), encoding="utf-8")
                with self.assertRaises(UserError):
                    fonts.load_catalogue(p)
            good = catalogue()
            p.write_text(json.dumps(good), encoding="utf-8")
            self.assertEqual(len(fonts.load_catalogue(p)["families"]), 3)

    def test_find(self):
        cat = catalogue()
        self.assertEqual([f["slug"] for f in fonts.find(cat, "arabic", None)],
                         ["another-arabic", "example-naskh"])
        self.assertEqual([f["slug"] for f in fonts.find(cat, None, "sans")], ["example-sans"])
        self.assertEqual(len(fonts.find(cat, None, None)), 3)
        self.assertNotIn("files", fonts.find(cat, None, None)[0])
        sans = fonts.find(cat, None, "sans")[0]
        self.assertEqual(sans["bytes"], sum(f["bytes"] for f in cat["families"][0]["files"])
                         + cat["families"][0]["licence_file"]["bytes"])


class FetchBase(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.ws = init_workspace(self.root)
        self.cat = catalogue()

    def fetch(self, slug="example-sans", **kw):
        kw.setdefault("yes", True)
        kw.setdefault("catalogue", self.cat)
        kw.setdefault("allowed_prefix", "file://")
        return fonts.fetch(self.ws, slug, **kw)

    def type_entries(self):
        return sorted(p.name for p in (self.ws / "kit" / "type").iterdir())


class FetchTests(FetchBase):
    def test_requires_yes(self):
        before = self.type_entries()
        with self.assertRaises(UserError) as cm:
            self.fetch(yes=False)
        message = str(cm.exception)
        self.assertIn("--yes", message)
        self.assertIn("Ask the client first: Example Sans, 3 files", message)
        for name in ("ExampleSans-Regular.ttf", "ExampleSans-Bold.ttf", "OFL.txt"):
            self.assertIn(name, message)
        self.assertIn("KB", message)
        self.assertEqual(before, self.type_entries())

    def test_size_text(self):
        self.assertEqual(fonts.size_text(89), "1 KB")
        self.assertEqual(fonts.size_text(45_000), "45 KB")
        self.assertEqual(fonts.size_text(612_345), "0.6 MB")
        self.assertEqual(fonts.size_text(12_500_000), "12.5 MB")

    def test_good_fetch_and_twice(self):
        out = self.fetch()
        self.assertFalse(out["already"])
        folder = self.ws / "kit" / "type" / "example-sans"
        self.assertEqual(sorted(p.name for p in folder.iterdir()),
                         ["ExampleSans-Bold.ttf", "ExampleSans-Regular.ttf", "OFL.txt"])
        self.assertEqual(self.type_entries(), ["example-sans"])
        out = self.fetch()
        self.assertTrue(out["already"])
        log = (self.ws / "records" / "assets-licences.md").read_text(encoding="utf-8")
        self.assertEqual(log.count("kit/type/example-sans/"), 1)
        self.assertIn("OFL-1.1", log)

    def test_sha_mismatch(self):
        self.cat["families"][0]["files"][1]["sha256"] = "0" * 64
        brand = (self.ws / "brand.json").read_bytes()
        with self.assertRaises(UserError) as cm:
            self.fetch(role="display")
        self.assertIn("ExampleSans-Bold.ttf", str(cm.exception))
        self.assertEqual(self.type_entries(), [])
        self.assertEqual(brand, (self.ws / "brand.json").read_bytes())
        self.assertNotIn("example-sans",
                         (self.ws / "records" / "assets-licences.md").read_text(encoding="utf-8"))

    def test_size_mismatch_and_missing_file(self):
        self.cat["families"][0]["files"][0]["bytes"] += 1
        with self.assertRaises(UserError):
            self.fetch()
        self.assertEqual(self.type_entries(), [])
        self.cat = catalogue()
        self.cat["families"][0]["files"][0]["url"] = (FIX / "nope.ttf").resolve().as_uri()
        with self.assertRaises(UserError) as cm:
            self.fetch()
        self.assertIn("ExampleSans-Regular.ttf", str(cm.exception))
        self.assertEqual(self.type_entries(), [])

    def test_url_outside_prefix(self):
        with self.assertRaises(UserError):
            self.fetch(allowed_prefix="https://raw.githubusercontent.com/google/fonts/")
        self.assertEqual(self.type_entries(), [])

    def test_unknown_slug(self):
        with self.assertRaises(UserError):
            self.fetch("nope")

    def test_role_sets_typography_and_replaces(self):
        self.fetch(role="display")
        self.fetch("example-naskh", role="display")
        self.fetch("example-sans", role="text")
        fams = json.loads((self.ws / "brand.json").read_text(encoding="utf-8"))[
            "typography"]["families"]
        by_role = {f["role"]: f for f in fams}
        self.assertEqual(len(fams), 2)
        self.assertEqual(by_role["display"]["family"], "Example Naskh")
        self.assertEqual(by_role["text"], {
            "family": "Example Sans", "role": "text", "weights": [400, 700],
            "licence": "OFL-1.1",
            "files": ["kit/type/example-sans/ExampleSans-Regular.ttf",
                      "kit/type/example-sans/ExampleSans-Bold.ttf"]})

    def test_bad_role(self):
        with self.assertRaises(UserError):
            self.fetch(role="heading")

    def test_locked_typography_refused(self):
        code, _ = run_cli("lock", "typography", "--note", "x", cwd=self.root)
        self.assertEqual(code, 0)
        brand = (self.ws / "brand.json").read_bytes()
        with self.assertRaises(UserError) as cm:
            self.fetch(role="display")
        self.assertIn("locked", str(cm.exception))
        self.assertEqual(self.type_entries(), [])
        self.assertEqual(brand, (self.ws / "brand.json").read_bytes())
        self.fetch()  # without a role the lock does not matter

    def test_mismatched_existing_folder_untouched(self):
        folder = self.ws / "kit" / "type" / "example-sans"
        folder.mkdir()
        (folder / "mine.txt").write_text("keep", encoding="utf-8")
        with self.assertRaises(UserError):
            self.fetch()
        self.assertEqual([p.name for p in folder.iterdir()], ["mine.txt"])
        self.assertEqual(self.type_entries(), ["example-sans"])


class RiskTests(FetchBase):
    def test_size_cap(self):
        with mock.patch.object(fonts, "MAX_BYTES", 5):
            with self.assertRaises(UserError) as cm:
                self.fetch()
        self.assertIn("ExampleSans-Regular.ttf", str(cm.exception))
        self.assertEqual(self.type_entries(), [])

    def test_hostile_paths(self):
        p = self.root / "c.json"
        for bad in ("../x", "..", "/abs/x", "a/../x", "a\\b", "a\0b", ""):
            cat = catalogue()
            cat["families"][0]["files"][0]["path"] = bad
            p.write_text(json.dumps(cat), encoding="utf-8")
            with self.subTest(path=bad), self.assertRaises(UserError):
                fonts.load_catalogue(p)

    def test_dot_segments_refused(self):
        self.cat["families"][0]["files"][0]["url"] = \
            "file:///a/b/../../c/ExampleSans-Regular.ttf"
        with self.assertRaises(UserError):
            self.fetch(allowed_prefix="file:///a/b/")
        self.assertEqual(self.type_entries(), [])

    def test_redirect_guard(self):
        guard = fonts._Guard("https://raw.githubusercontent.com/google/fonts/")
        req = urllib.request.Request("https://raw.githubusercontent.com/google/fonts/a.ttf")
        for bad in ("https://evil.example/a.ttf", "file:///etc/passwd",
                    "https://raw.githubusercontent.com/google/fonts/../../x/a.ttf",
                    "https://raw.githubusercontent.com/google/fonts/%2e%2e/x/a.ttf"):
            with self.subTest(url=bad), self.assertRaises(UserError):
                guard.redirect_request(req, None, 302, "Found", {}, bad)
        ok = guard.redirect_request(req, None, 302, "Found", {},
                                    "https://raw.githubusercontent.com/google/fonts/b.ttf")
        self.assertEqual(ok.full_url, "https://raw.githubusercontent.com/google/fonts/b.ttf")

    def test_broken_brand_json_changes_nothing(self):
        (self.ws / "brand.json").write_text("{ not json", encoding="utf-8")
        log = self.ws / "records" / "assets-licences.md"
        before = log.read_bytes()
        with self.assertRaises(UserError):
            self.fetch(role="display")
        self.assertEqual(self.type_entries(), [])
        self.assertEqual(before, log.read_bytes())

    def test_bad_typography_shape_changes_nothing(self):
        brand = json.loads((self.ws / "brand.json").read_text(encoding="utf-8"))
        brand["typography"] = []
        (self.ws / "brand.json").write_text(json.dumps(brand), encoding="utf-8")
        with self.assertRaises(UserError):
            self.fetch(role="text")
        self.assertEqual(self.type_entries(), [])

    def test_late_write_failure_removes_folder(self):
        with mock.patch.object(fonts, "write_record", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                self.fetch(role="display")
        self.assertEqual(self.type_entries(), [])


class FontsCliTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.ws = init_workspace(self.root)

    def test_find_shipped(self):
        code, out = run_cli("fonts", "find", "--script", "arabic", cwd=self.root)
        self.assertEqual((code, out["ok"]), (0, True))
        slugs = [f["slug"] for f in out["families"]]
        self.assertGreaterEqual(len(slugs), 10)
        self.assertIn("cairo", slugs)
        self.assertEqual(slugs, sorted(slugs))

    def test_find_bad_genre(self):
        code, out = run_cli("fonts", "find", "--genre", "wobbly", cwd=self.root)
        self.assertEqual((code, out["ok"]), (1, False))

    def test_fetch_without_yes(self):
        code, out = run_cli("fonts", "fetch", "cairo", cwd=self.root)
        self.assertEqual((code, out["ok"]), (1, False))
        self.assertIn("--yes", out["error"])
        self.assertIn("Ask the client first: Cairo,", out["error"])
        self.assertIn("MB from github.com/google/fonts", out["error"])
        self.assertEqual(list((self.ws / "kit" / "type").iterdir()), [])

    def test_fetch_unknown_with_yes(self):
        code, out = run_cli("fonts", "fetch", "example-sans", "--yes", cwd=self.root)
        self.assertEqual((code, out["ok"]), (1, False))
        self.assertIn("catalogue", out["error"])


if __name__ == "__main__":
    unittest.main()


class ShippedCatalogueContent(unittest.TestCase):
    """The shipped catalogue and guide, read from disk only (no network)."""

    @classmethod
    def setUpClass(cls):
        cls.cat = fonts.load_catalogue()
        cls.fams = cls.cat["families"]
        cls.guide = (fonts.CATALOGUE.parent / "fonts.md").read_text(encoding="utf-8")

    def test_size_and_scripts(self):
        self.assertGreaterEqual(len(self.fams), 34)
        self.assertGreaterEqual(sum("arabic" in f["scripts"] for f in self.fams), 10)
        self.assertGreaterEqual(sum("latin" in f["scripts"] and "arabic" not in f["scripts"]
                                    for f in self.fams), 24)

    def test_required_arabic_families_present(self):
        slugs = {f["slug"] for f in self.fams}
        for slug in ("ibm-plex-sans-arabic", "readex-pro", "cairo", "tajawal", "almarai",
                     "reem-kufi", "changa", "lalezar", "amiri", "noto-naskh-arabic",
                     "aref-ruqaa", "baloo-bhaijaan-2"):
            self.assertIn(slug, slugs)

    def test_pairs_exist_and_cross_scripts(self):
        by = {f["slug"]: f for f in self.fams}
        for f in self.fams:
            self.assertTrue(f["pairs"], f["slug"])
            for p in f["pairs"]:
                self.assertIn(p, by)
                self.assertIn(f["slug"], by[p]["pairs"], f"{f['slug']} <-> {p} not mutual")
            if "arabic" in f["scripts"]:
                self.assertTrue(any("arabic" not in by[p]["scripts"] for p in f["pairs"]))
        latin_with_arabic = [f for f in self.fams if "arabic" not in f["scripts"]
                             and any("arabic" in by[p]["scripts"] for p in f["pairs"])]
        self.assertGreaterEqual(len(latin_with_arabic), 8)

    def test_urls_and_hashes(self):
        prefix = f"https://raw.githubusercontent.com/google/fonts/{self.cat['commit']}/"
        self.assertRegex(self.cat["commit"], r"^[0-9a-f]{40}$")
        for f in self.fams:
            self.assertEqual(f["licence"], "OFL-1.1")
            for spec in f["files"] + [f["licence_file"]]:
                self.assertTrue(spec["url"].startswith(prefix), spec["url"])
                self.assertRegex(spec["sha256"], r"^[0-9a-f]{64}$")
                self.assertGreater(spec["bytes"], 0)
            self.assertTrue(f["licence_file"]["url"].endswith("/OFL.txt"))

    def test_file_names_unique_within_family(self):
        for f in self.fams:
            names = [Path(x["path"]).name for x in f["files"]]
            self.assertEqual(len(names), len(set(names)), f["slug"])
            self.assertLessEqual(len(names), 2, f["slug"])

    def test_guide_names_every_family(self):
        for f in self.fams:
            self.assertIn(f["family"], self.guide)
            self.assertIn(f["slug"], self.guide)

    def test_catalogue_file_is_deterministic(self):
        text = fonts.CATALOGUE.read_text(encoding="utf-8")
        self.assertEqual(text, json.dumps(self.cat, indent=2, sort_keys=True,
                                          ensure_ascii=False) + "\n")
        self.assertEqual([f["slug"] for f in self.fams], sorted(f["slug"] for f in self.fams))

import json
import os
import unittest
from pathlib import Path

from tests.helpers import run_cli, temp_dir
from vistelier.cli_util import UserError
from vistelier import text
from vistelier.board import build_board
from vistelier.sheet import build_brand_sheet, build_sheet
from vistelier.state import rounds_missing_critique
from vistelier.workspace import init_workspace

SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><circle cx="5" cy="5" r="4"/></svg>'


class TextTests(unittest.TestCase):
    def test_has_arabic(self):
        self.assertTrue(text.has_arabic("مرحبا"))
        self.assertTrue(text.has_arabic("a ﭐ"))
        self.assertFalse(text.has_arabic("Headline"))

    def test_text_dir(self):
        self.assertEqual(text.text_dir("مرحبا"), "rtl")
        self.assertEqual(text.text_dir("123 مرحبا"), "rtl")
        self.assertEqual(text.text_dir("Headline مرحبا"), "ltr")
        self.assertEqual(text.text_dir(""), "ltr")
        self.assertEqual(text.text_dir("؟ Hello"), "ltr")
        self.assertEqual(text.text_dir("، Hello"), "ltr")
        self.assertFalse(text.has_arabic("\u0661\u0662\u0663 \u061f \u060c"))


class SheetTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.ws = init_workspace(self.root)
        self.dir = self.ws / "work" / "logo-r01"
        self.dir.mkdir(parents=True)

    def make_round(self, label="Mark A", svg="a.svg", critique="Verdict: ready\n"):
        opt = {"id": "A", "label": label, "images": []}
        if svg:
            opt["svg"] = svg
        data = {"id": "logo-r01", "gate": "logo", "question": "Which mark?", "options": [opt]}
        (self.dir / "round.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        (self.dir / "a.svg").write_text(SVG, encoding="utf-8")
        if critique is not None:
            (self.dir / "critique.md").write_text(critique, encoding="utf-8")

    def sheet(self):
        path, warnings = build_sheet(self.ws, "logo-r01")
        return path.read_text(encoding="utf-8"), warnings

    def test_sizes_backgrounds_and_safe_zone(self):
        self.make_round()
        html, warnings = self.sheet()
        self.assertEqual(warnings, [])
        for n in (16, 32, 48, 64, 256, 512):
            self.assertIn(f'width="{n}"', html)
        self.assertIn("#FFFFFF", html)
        self.assertIn("#111111", html)
        self.assertIn("brightness(0)", html)
        self.assertIn("safe", html)
        self.assertIn('src="a.svg"', html)
        self.assertNotIn("<script", html)
        self.assertNotIn("http", html.replace("http://www.w3.org", ""))

    def test_brand_background(self):
        self.make_round()
        brand = json.loads((self.ws / "brand.json").read_text(encoding="utf-8"))
        brand["colors"] = {"background": {"hex": "#F5F0E6"}}
        (self.ws / "brand.json").write_text(json.dumps(brand), encoding="utf-8")
        html, _ = self.sheet()
        self.assertIn("#F5F0E6", html)

    def test_direction(self):
        self.make_round(label="علامة")
        html, _ = self.sheet()
        self.assertIn('dir="rtl" lang="ar"', html)
        self.make_round(label="Mark A")
        html, _ = self.sheet()
        self.assertIn('dir="ltr"', html)
        self.assertNotIn('lang="ar"', html)

    def test_board_direction(self):
        self.make_round(label="علامة")
        path, _ = build_board(self.ws, "logo-r01")
        page = path.read_text(encoding="utf-8")
        self.assertIn('dir="rtl" lang="ar"', page)
        self.make_round(label="Mark A")
        page = build_board(self.ws, "logo-r01")[0].read_text(encoding="utf-8")
        self.assertIn('dir="ltr"', page)

    def test_outside_svg_warns_and_is_not_linked(self):
        self.make_round(svg="../../brand.json")
        html, warnings = self.sheet()
        self.assertTrue(any("brand.json" in w for w in warnings))
        self.assertNotIn("src=", html.split("<body")[1])

    def test_missing_svg_warns(self):
        self.make_round(svg="nope.svg")
        _, warnings = self.sheet()
        self.assertTrue(any("nope.svg" in w for w in warnings))

    def test_twice_identical(self):
        self.make_round()
        first = build_sheet(self.ws, "logo-r01")[0].read_bytes()
        second = build_sheet(self.ws, "logo-r01")[0].read_bytes()
        self.assertEqual(first, second)

    def test_font_url_escaped_and_family_name(self):
        self.make_round()
        folder = self.ws / "kit" / "type" / "example-sans"
        folder.mkdir(parents=True)
        (folder / "Example Sans-Regular.ttf").write_bytes(b"x")
        (folder / "OFL.txt").write_text("licence", encoding="utf-8")
        brand = json.loads((self.ws / "brand.json").read_text(encoding="utf-8"))
        brand["typography"] = {"families": [{
            "family": "Example Sans", "licence": "OFL-1.1", "role": "text", "weights": [400],
            "files": ["kit/type/example-sans/Example Sans-Regular.ttf"]}], "scale": [16]}
        (self.ws / "brand.json").write_text(json.dumps(brand), encoding="utf-8")
        html, _ = self.sheet()
        self.assertIn("../../kit/type/example-sans/Example%20Sans-Regular.ttf", html)
        self.assertIn('font-family: "Example Sans"', html)
        self.assertNotIn("OFL.txt", html)

    def test_unsafe_family_names_use_slug(self):
        self.make_round()
        brand = json.loads((self.ws / "brand.json").read_text(encoding="utf-8"))
        fams = []
        for slug, fam in (("one-font", "A</style><script>1</script>"), ("two-font", "A\nB")):
            folder = self.ws / "kit" / "type" / slug
            folder.mkdir(parents=True)
            (folder / "F.ttf").write_bytes(b"x")
            fams.append({"family": fam, "licence": "OFL-1.1", "role": "text",
                         "weights": [400], "files": [f"kit/type/{slug}/F.ttf"]})
        brand["typography"] = {"families": fams, "scale": [16]}
        (self.ws / "brand.json").write_text(json.dumps(brand), encoding="utf-8")
        html, warnings = self.sheet()
        self.assertNotIn("</style><script", html)
        self.assertNotIn("<script", html)
        self.assertIn('font-family: "one-font"', html)
        self.assertIn('font-family: "two-font"', html)
        self.assertEqual(warnings, [])

    def test_unsafe_slug_font_skipped_with_warning(self):
        self.make_round()
        folder = self.ws / "kit" / "type" / "bad\"name"
        folder.mkdir(parents=True)
        (folder / "F.ttf").write_bytes(b"x")
        html, warnings = self.sheet()
        self.assertNotIn("@font-face", html)
        self.assertEqual(len(warnings), 1)

    def test_missing_image_named_outside_keeps_placeholder(self):
        self.make_round()
        data = json.loads((self.dir / "round.json").read_text(encoding="utf-8"))
        data["options"][0]["images"] = ["outside-logo.png"]
        (self.dir / "round.json").write_text(json.dumps(data), encoding="utf-8")
        path, warnings = build_board(self.ws, "logo-r01")
        self.assertIn("Image not found: outside-logo.png", path.read_text(encoding="utf-8"))
        self.assertTrue(any("not found" in w for w in warnings))

    def test_symlinked_svg_outside_warns(self):
        self.make_round(svg="link.svg")
        (self.root / "secret.svg").write_text(SVG, encoding="utf-8")
        (self.dir / "link.svg").symlink_to(self.root / "secret.svg")
        html, warnings = self.sheet()
        self.assertTrue(any("link.svg" in w for w in warnings))
        self.assertNotIn("src=", html.split("<body")[1])

    def test_unsafe_round_id_cli(self):
        self.make_round()
        code, out = run_cli("sheet", "../x", "--project", str(self.root), cwd=self.root)
        self.assertEqual(code, 1)
        self.assertFalse(out["ok"])
        self.assertIn("not a round id", out["error"])

    def test_project_path_with_space_and_umlaut(self):
        self.make_round()
        self.assertIn("ü ", str(self.root))
        code, out = run_cli("sheet", "logo-r01", "--project", str(self.root), cwd=self.root)
        self.assertEqual(code, 0, out)
        code, out = run_cli("board", "--round", "logo-r01", "--project", str(self.root),
                            cwd=self.root)
        self.assertEqual(code, 0, out)
        self.assertTrue(Path(out["board"]).is_file())

    def test_font_family_falls_back_to_slug(self):
        self.make_round()
        folder = self.ws / "kit" / "type" / "other-font"
        folder.mkdir(parents=True)
        (folder / "F.woff2").write_bytes(b"x")
        html, _ = self.sheet()
        self.assertIn('font-family: "other-font"', html)

    def test_critique_warning_on_board_and_status(self):
        self.make_round(critique=None)
        path, warnings = build_board(self.ws, "logo-r01")
        self.assertIn("still checking", path.read_text(encoding="utf-8"))
        self.assertTrue(any("critique" in w for w in warnings))
        self.assertEqual(rounds_missing_critique(self.ws), ["logo-r01"])
        (self.dir / "critique.md").write_text("Verdict: maybe\n", encoding="utf-8")
        self.assertEqual(rounds_missing_critique(self.ws), ["logo-r01"])
        (self.dir / "critique.md").write_text("  Verdict: fix  \nMore\n", encoding="utf-8")
        self.assertEqual(rounds_missing_critique(self.ws), [])

    def test_critique_ready_no_warning_and_sheet_link(self):
        self.make_round()
        build_sheet(self.ws, "logo-r01")
        path, warnings = build_board(self.ws, "logo-r01")
        page = path.read_text(encoding="utf-8")
        self.assertNotIn("Not reviewed yet", page)
        self.assertEqual(warnings, [])
        self.assertIn('href="../work/logo-r01/sheet.html"', page)

    def set_brand(self, **parts):
        brand = json.loads((self.ws / "brand.json").read_text(encoding="utf-8"))
        brand.update(parts)
        (self.ws / "brand.json").write_text(json.dumps(brand, ensure_ascii=False), encoding="utf-8")

    def typography(self, *fams):
        out = []
        for role, family, slug in fams:
            folder = self.ws / "kit" / "type" / slug
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "F.ttf").write_bytes(b"x")
            out.append({"family": family, "licence": "OFL-1.1", "role": role, "weights": [400],
                        "files": [f"kit/type/{slug}/F.ttf"]})
        return {"families": out, "scale": [16]}

    def test_type_specimens(self):
        self.make_round()
        self.set_brand(identity={"name": "Example Project", "spelling": "", "tagline": "",
                                 "story": ""},
                       typography=self.typography(("display", "Example Sans", "example-sans"),
                                                  ("text", "A</p><script>", "other-font")))
        html, warnings = self.sheet()
        self.assertEqual(warnings, [])
        self.assertIn('style="font-family: &quot;Example Sans&quot;"', html)
        self.assertIn('style="font-family: &quot;other-font&quot;"', html)
        self.assertNotIn("<script", html)
        self.assertEqual(html.count('class="specimen"'), 2)
        self.assertIn("display", html)
        self.assertIn('dir="ltr">Example Project</p>', html)
        self.assertNotIn('lang="ar"', html)

    def test_specimen_default_and_arabic_name(self):
        self.make_round()
        self.set_brand(typography=self.typography(("display", "Example Naskh", "example-naskh")))
        html, _ = self.sheet()
        self.assertIn(">Example Project</p>", html)
        self.set_brand(identity={"name": "مشروع تجريبي", "spelling": "", "tagline": "", "story": ""})
        html, _ = self.sheet()
        self.assertIn('dir="rtl" lang="ar">مشروع تجريبي</p>', html)

    def test_brand_sheet(self):
        self.make_round()
        logo = self.ws / "kit" / "logo"
        logo.mkdir(parents=True, exist_ok=True)
        (logo / "mark one.svg").write_text(SVG, encoding="utf-8")
        self.set_brand(
            identity={"name": "Example <Project>", "spelling": "", "tagline": "", "story": ""},
            colors={"primary": {"hex": "#2255aa", "name": "Deep blue", "use": "Buttons"},
                    "accent": {"hex": "red; background: url(x)", "name": "Bad", "use": ""}},
            logo={"variants": {"mark": {"svg": "kit/logo/mark one.svg"},
                               "lockup": {"svg": "../outside.svg"},
                               "lockup-inverse": {"svg": "kit/logo/missing.svg"}},
                  "clear_space": "Half the mark's height", "min_size_px": 24},
            typography=self.typography(("display", "Example Sans", "example-sans")))
        path, warnings = build_brand_sheet(self.ws, "logo-r01")
        self.assertEqual(path, self.dir / "brand-sheet.html")
        html = path.read_text(encoding="utf-8")
        self.assertIn('src="../../kit/logo/mark%20one.svg"', html)
        self.assertIn("#2255AA", html)
        self.assertIn("Deep blue", html)
        self.assertIn("Buttons", html)
        self.assertNotIn("url(x)", html)
        self.assertIn("Example &lt;Project&gt;", html)
        self.assertIn("Half the mark&#x27;s height", html)
        self.assertIn("24 px", html)
        self.assertIn('class="specimen"', html)
        self.assertIn("../../kit/type/example-sans/F.ttf", html)
        self.assertNotIn("<script", html)
        self.assertNotIn("outside.svg\"", html)
        self.assertEqual(len(warnings), 3, warnings)
        self.assertEqual(path.read_bytes(), build_brand_sheet(self.ws, "logo-r01")[0].read_bytes())

    def test_contact_sheet_silhouette_note(self):
        self.make_round()
        html, _ = self.sheet()
        self.assertIn("A mark on its own tile shows as a solid shape here; give it a one-colour "
                      "knockout variant (such as mark-mono) for one-colour uses.", html)

    def brand_with_marks(self, mark_svg=SVG, mono=True, colors=None):
        self.make_round()
        logo = self.ws / "kit" / "logo"
        logo.mkdir(parents=True, exist_ok=True)
        (logo / "mark.svg").write_text(mark_svg, encoding="utf-8")
        variants = {"mark": {"svg": "kit/logo/mark.svg"}}
        if mono:
            (logo / "mark-mono.svg").write_text(SVG, encoding="utf-8")
            variants["mark-mono"] = {"svg": "kit/logo/mark-mono.svg"}
        self.set_brand(logo={"variants": variants}, colors=colors or {})
        path, warnings = build_brand_sheet(self.ws, "logo-r01")
        return path.read_text(encoding="utf-8"), warnings

    def test_brand_sheet_silhouette_uses_mono(self):
        html, _ = self.brand_with_marks()
        row = html.split("One-colour silhouette")[1]
        self.assertIn('class="row silhouette"', row)
        self.assertIn('src="../../kit/logo/mark-mono.svg"', row)
        html, _ = self.brand_with_marks(mono=False)
        self.assertNotIn("One-colour silhouette", html)

    def test_brand_sheet_warns_mark_edge(self):
        tile = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">'
                '<defs><mask id="m"><rect width="10" height="10" fill="#FFFFFF"/></mask></defs>'
                '<g><rect width="10" height="10" style="fill: #0a0b0c"/></g>'
                '<circle cx="5" cy="5" r="3" fill="#FFFFFF"/></svg>')
        colors = {"background": {"hex": "#FFFFFF"}, "dark-background": {"hex": "#0A0B0C"}}
        _, warnings = self.brand_with_marks(tile, colors=colors)
        self.assertIn("the mark's outer shape is the same colour as dark-background (#0A0B0C), "
                      "so its edge disappears there", warnings)
        self.assertFalse([w for w in warnings if "as background" in w])
        _, warnings = self.brand_with_marks(tile.replace("#0a0b0c", "#123456"), colors=colors)
        self.assertFalse([w for w in warnings if "edge disappears" in w])
        # an inherited fill counts too
        inherited = tile.replace('<g>', '<g fill="#ffffff">').replace(' style="fill: #0a0b0c"', "")
        _, warnings = self.brand_with_marks(inherited, colors=colors)
        self.assertIn("the mark's outer shape is the same colour as background (#FFFFFF), "
                      "so its edge disappears there", warnings)

    def test_board_links_brand_sheet(self):
        self.make_round()
        path, _ = build_board(self.ws, "logo-r01")
        self.assertNotIn("brand-sheet.html", path.read_text(encoding="utf-8"))
        build_brand_sheet(self.ws, "logo-r01")
        path, warnings = build_board(self.ws, "logo-r01")
        self.assertEqual(warnings, [])
        self.assertIn('href="../work/logo-r01/brand-sheet.html"', path.read_text(encoding="utf-8"))

    def test_brand_sheet_cli(self):
        code, out = run_cli("sheet", "system-r01", "--brand", "--project", str(self.root),
                            cwd=self.root)
        self.assertEqual(code, 0, out)
        self.assertTrue((self.ws / "work" / "system-r01" / "brand-sheet.html").is_file())
        self.assertEqual(Path(out["sheet"]).name, "brand-sheet.html")
        code, out = run_cli("sheet", "../x", "--brand", "--project", str(self.root), cwd=self.root)
        self.assertEqual((code, out["ok"]), (1, False))

    def test_brand_sheet_refuses_unreadable_brand_json(self):
        for text in ("{not json", "[1, 2]", '"text"'):
            (self.ws / "brand.json").write_text(text, encoding="utf-8")
            with self.assertRaises(UserError) as cm:
                build_brand_sheet(self.ws, "logo-r01")
            self.assertIn("brand.json", str(cm.exception))
            self.assertFalse((self.dir / "brand-sheet.html").exists())
        (self.ws / "brand.json").write_bytes(b"\xff\xfe\x00")
        with self.assertRaises(UserError):
            build_brand_sheet(self.ws, "logo-r01")
        code, out = run_cli("sheet", "logo-r01", "--brand", "--project", str(self.root),
                            cwd=self.root)
        self.assertEqual((code, out["ok"]), (1, False))
        self.assertIn("brand.json", out["error"])

    def test_sheets_refuse_symlinks(self):
        self.make_round()
        elsewhere = self.root / "elsewhere"
        elsewhere.mkdir()
        for build in (build_sheet, build_brand_sheet):
            name = "sheet.html" if build is build_sheet else "brand-sheet.html"
            # a symlinked output file
            target = elsewhere / "target.html"
            target.write_text("keep", encoding="utf-8")
            os.symlink(target, self.dir / name)
            with self.assertRaises(UserError) as cm:
                build(self.ws, "logo-r01")
            self.assertEqual(str(cm.exception), f"work/logo-r01/{name} is a link, not written")
            self.assertEqual(target.read_text(encoding="utf-8"), "keep")
            (self.dir / name).unlink()
        # a symlinked round folder
        moved = self.root / "moved-round"
        self.dir.rename(moved)
        os.symlink(moved, self.dir)
        for build in (build_sheet, build_brand_sheet):
            with self.assertRaises(UserError) as cm:
                build(self.ws, "logo-r01")
            self.assertEqual(str(cm.exception), "work/logo-r01 is a link, not written")
        self.assertEqual(sorted(p.name for p in moved.iterdir()),
                         ["a.svg", "critique.md", "round.json"])
        self.dir.unlink()
        moved.rename(self.dir)
        # a symlinked work/
        work = self.ws / "work"
        work.rename(self.root / "moved-work")
        os.symlink(self.root / "moved-work", work)
        for build in (build_sheet, build_brand_sheet):
            with self.assertRaises(UserError) as cm:
                build(self.ws, "logo-r01")
            self.assertEqual(str(cm.exception), "work is a link, not written")
        self.assertFalse((self.root / "moved-work" / "logo-r01" / "sheet.html").exists())
        self.assertFalse((self.root / "moved-work" / "logo-r01" / "brand-sheet.html").exists())

    def test_cli(self):
        self.make_round()
        code, out = run_cli("sheet", "logo-r01", "--project", str(self.root), cwd=self.root)
        self.assertEqual(code, 0, out)
        self.assertTrue(out["ok"])
        self.assertTrue(Path(out["sheet"]).is_file())
        self.assertEqual(out["warnings"], [])
        code, out = run_cli("status", "--project", str(self.root), cwd=self.root)
        self.assertEqual(out["rounds_missing_critique"], [])
        code, out = run_cli("sheet", "nope", "--project", str(self.root), cwd=self.root)
        self.assertEqual(code, 1)
        self.assertFalse(out["ok"])


if __name__ == "__main__":
    unittest.main()

import json
import os
import shutil
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

from tests.helpers import ROOT, run_cli, temp_dir
from vistelier import brandfile, launch, locks, palette, qa
from vistelier.cli_util import UserError
from vistelier.workspace import init_workspace

KIT = ROOT / "tests" / "fixtures" / "brand-kit"
SVG_NS = "{http://www.w3.org/2000/svg}"
RSVG = shutil.which("rsvg-convert")

PNG_SIZES = {
    "apple-touch-icon.png": (180, 180), "icon-192.png": (192, 192), "icon-512.png": (512, 512),
    "icon-maskable-512.png": (512, 512), "app-icon-1024.png": (1024, 1024),
    "android-foreground-432.png": (432, 432), "android-background-432.png": (432, 432),
    "avatar-400.png": (400, 400), "link-preview.png": (1200, 630),
    "readme-header-light.png": (1280, 320), "readme-header-dark.png": (1280, 320),
    "banner-x.png": (1500, 500), "banner-linkedin.png": (1584, 396),
}
SVGS = ["favicon.svg", "readme-header-light.svg", "readme-header-dark.svg"]


class LaunchBase(unittest.TestCase):
    ar = False

    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.ws = init_workspace(self.root)
        palette.write_palette(self.ws, palette.make_palette("calm"))
        names = ["mark", "lockup", "lockup-inverse"] + (["lockup-ar"] if self.ar else [])
        variants = {}
        (self.ws / "kit" / "logo").mkdir(parents=True, exist_ok=True)
        for n in names:
            shutil.copy(KIT / f"{n}.svg", self.ws / "kit" / "logo" / f"{n}.svg")
            for ext in ("png", "pdf"):
                (self.ws / "kit" / "logo" / f"{n}.{ext}").write_bytes(b"x")
            variants[n] = {k: f"kit/logo/{n}.{k}" for k in ("svg", "png", "pdf")}
        self.set_logo(variants)

    def brand(self):
        return brandfile.load_brand(self.ws / "brand.json")

    def set_logo(self, variants):
        brand = self.brand()
        brand["logo"] = {"variants": variants, "clear_space": "x", "min_size_px": 16}
        (self.ws / "brand.json").write_text(json.dumps(brand), encoding="utf-8")

    def lock(self):
        locks.lock_part(self.ws, "logo", "x")

    def svg(self, name):
        return self.ws / "kit" / "logo" / f"{name}.svg"

    @property
    def out(self):
        return self.ws / "deliveries" / "launch"


@unittest.skipUnless(RSVG, "rsvg-convert not installed")
class ExportTests(LaunchBase):
    def test_all_files_and_sizes(self):
        self.lock()
        result = launch.export_launch(self.ws)
        self.assertEqual(result["problems"], [])
        for name, size in PNG_SIZES.items():
            self.assertEqual(qa.png_size(self.out / name), size, name)
        for name in SVGS + ["README.md", "favicon.ico"]:
            self.assertTrue((self.out / name).is_file(), name)
        self.assertEqual(qa.check_ico(self.out / "favicon.ico", [16, 32, 48], root=self.ws), [])
        self.assertTrue(list((self.out / "src").glob("*.svg")))
        self.assertIn("deliveries/launch/favicon.ico", result["files"])
        self.assertEqual(result["files"], sorted(result["files"]))
        self.assertEqual(self.out.stat().st_mode & 0o777, 0o755)
        self.assertEqual((self.out / "icon-192.png").stat().st_mode & 0o777, 0o644)
        self.assertEqual([p.name for p in (self.ws / "deliveries").iterdir()], ["launch"])
        readme = (self.out / "README.md").read_text(encoding="utf-8")
        for name in list(PNG_SIZES) + SVGS + ["favicon.ico"]:
            self.assertIn(name, readme)

    def test_svgs_self_contained(self):
        self.lock()
        launch.export_launch(self.ws)
        for path in self.out.rglob("*.svg"):
            text = path.read_text(encoding="utf-8")
            self.assertFalse(qa.svg_has_text(path), path.name)
            self.assertNotIn("ns0:", text)
            self.assertNotIn("<!DOCTYPE", text)
            self.assertNotIn("href", text)
            ET.fromstring(text)

    def test_editor_file_accepted_and_cleaned(self):
        shutil.copy(KIT / "editor-style.svg", self.svg("mark"))
        self.lock()
        launch.export_launch(self.ws)
        text = (self.out / "favicon.svg").read_text(encoding="utf-8")
        self.assertIn('fill="#123456"', text)
        self.assertIn('stroke="none"', text)
        for gone in ("data-name", "sodipodi", "inkscape", "style=", "class=", "metadata", "aria-", "font-size"):
            self.assertNotIn(gone, text)
        self.assertIn("<title>", text)

    def test_ids_do_not_collide(self):
        self.lock()
        launch.export_launch(self.ws)
        root = ET.parse(self.out / "readme-header-dark.svg").getroot()
        ids = [e.get("id") for e in root.iter() if e.get("id")]
        self.assertTrue(ids)
        self.assertEqual(len(ids), len(set(ids)))
        for e in root.iter():
            fill = e.get("fill") or ""
            if fill.startswith("url(#"):
                self.assertIn(fill[5:-1], ids)

    def test_same_bytes_twice(self):
        self.lock()
        launch.export_launch(self.ws)
        first = {p: p.read_bytes() for p in self.out.rglob("*") if p.suffix in (".svg", ".md")}
        launch.export_launch(self.ws)
        second = {p: p.read_bytes() for p in self.out.rglob("*") if p.suffix in (".svg", ".md")}
        self.assertEqual(first, second)
        self.assertTrue(first)

    def test_refusal_keeps_earlier_delivery(self):
        self.lock()
        launch.export_launch(self.ws)
        (self.out / "marker.txt").write_text("keep")
        self.svg("lockup").write_text(self.svg("lockup").read_text().replace(
            "<defs>", "<text>x</text><defs>"), encoding="utf-8")
        self.lock()
        with self.assertRaises(UserError):
            launch.export_launch(self.ws)
        self.assertEqual((self.out / "marker.txt").read_text(), "keep")
        self.assertEqual([p.name for p in (self.ws / "deliveries").iterdir()], ["launch"])

    def _failing_rename(self, fail_calls):
        real, calls = os.rename, []

        def fake(a, b):
            calls.append((a, b))
            if len(calls) in fail_calls:
                raise OSError("boom")
            real(a, b)
        return fake

    def test_swap_failure_restores_old_delivery(self):
        self.lock()
        launch.export_launch(self.ws)
        (self.out / "marker.txt").write_text("keep")
        with mock.patch.object(launch.os, "rename", self._failing_rename({2})):
            with self.assertRaises(OSError):
                launch.export_launch(self.ws)
        self.assertEqual((self.out / "marker.txt").read_text(), "keep")
        self.assertEqual([p.name for p in (self.ws / "deliveries").iterdir()], ["launch"])

    def test_restore_failure_keeps_old_folder(self):
        self.lock()
        launch.export_launch(self.ws)
        (self.out / "marker.txt").write_text("keep")
        with mock.patch.object(launch.os, "rename", self._failing_rename({2, 3})):
            with self.assertRaises(UserError) as cm:
                launch.export_launch(self.ws)
        message = str(cm.exception)
        kept = Path(message.rsplit("kept in ", 1)[1])
        self.assertEqual((kept / "marker.txt").read_text(), "keep")

    def test_rerun_replaces_stale_files(self):
        self.lock()
        launch.export_launch(self.ws)
        (self.out / "stale.txt").write_text("old")
        launch.export_launch(self.ws)
        self.assertFalse((self.out / "stale.txt").exists())

    def test_cli(self):
        self.lock()
        code, data = run_cli("export", "launch", "--project", str(self.root), cwd=self.root)
        self.assertEqual((code, data["ok"], data["problems"]), (0, True, []))
        self.assertTrue((self.out / "favicon.ico").is_file())


@unittest.skipUnless(RSVG, "rsvg-convert not installed")
class ArabicTests(LaunchBase):
    ar = True

    def set_identity(self, **fields):
        brand = self.brand()
        brand["identity"] = {"name": "Example Project", "spelling": "", "tagline": "",
                             "story": "", **fields}
        (self.ws / "brand.json").write_text(json.dumps(brand, ensure_ascii=False), encoding="utf-8")

    def counts(self):
        self.lock()
        launch.export_launch(self.ws)
        return [len(ET.parse(self.out / p).getroot().findall(SVG_NS + "svg")) for p in (
            "src/link-preview.svg", "readme-header-light.svg", "readme-header-dark.svg")]

    def test_stacked_when_spelling_is_arabic(self):
        self.set_identity(spelling="مشروع تجريبي")
        self.assertEqual(self.counts(), [2, 2, 1])

    def test_stacked_when_name_is_arabic(self):
        self.set_identity(name="مشروع تجريبي")
        self.assertEqual(self.counts(), [2, 2, 1])

    def test_arabic_note_with_lockup_ar(self):
        self.lock()
        notes = launch.export_launch(self.ws)["notes"]
        self.assertTrue(any("Arabic letter joining" in n for n in notes), notes)

    def test_arabic_note_with_arabic_name_only(self):
        brand = self.brand()
        del brand["logo"]["variants"]["lockup-ar"]
        brand["identity"] = {"name": "Example Project", "spelling": "مشروع تجريبي",
                             "tagline": "", "story": ""}
        (self.ws / "brand.json").write_text(json.dumps(brand, ensure_ascii=False), encoding="utf-8")
        self.lock()
        notes = launch.export_launch(self.ws)["notes"]
        self.assertTrue(any("Arabic letter joining" in n for n in notes), notes)

    def test_no_arabic_note_without_arabic(self):
        brand = self.brand()
        del brand["logo"]["variants"]["lockup-ar"]
        (self.ws / "brand.json").write_text(json.dumps(brand), encoding="utf-8")
        self.lock()
        notes = launch.export_launch(self.ws)["notes"]
        self.assertFalse(any("Arabic" in n for n in notes), notes)
        self.assertTrue(any("small sizes" in n for n in notes), notes)

    def test_latin_name_uses_lockup_alone(self):
        self.set_identity(spelling="Example Project")
        self.assertEqual(self.counts(), [1, 1, 1])
        result = launch.export_launch(self.ws)
        self.assertTrue(any("lockup-ar is not used" in n and "kit/logo" in n for n in result["notes"]))
        self.assertFalse(list(self.out.rglob("*lockup-ar*")))

    def test_no_identity_uses_lockup_alone(self):
        self.assertEqual(self.counts(), [1, 1, 1])


class RefusalTests(LaunchBase):
    def refused(self, *words):
        with self.assertRaises(UserError) as cm:
            launch.export_launch(self.ws)
        for w in words:
            self.assertIn(w, str(cm.exception))
        self.assertFalse((self.ws / "deliveries" / "launch").exists())
        return str(cm.exception)

    def test_not_locked(self):
        self.refused("logo", "lock")

    def test_missing_variant(self):
        brand = self.brand()
        del brand["logo"]["variants"]["lockup-inverse"]
        self.set_logo(brand["logo"]["variants"])
        self.lock()
        self.refused("lockup-inverse")

    def test_text_refused_naming_variant(self):
        self.svg("mark").write_text(self.svg("mark").read_text().replace(
            "</svg>", "<text x='1'>A</text></svg>"), encoding="utf-8")
        self.lock()
        self.refused("mark", "text")

    def test_doctype_and_entity_refused(self):
        for head in ("<!DOCTYPE svg>", '<!DOCTYPE svg [<!ENTITY a "b">]>', "<!doctype svg>"):
            self.svg("lockup").write_text(head + (KIT / "lockup.svg").read_text(), encoding="utf-8")
            self.lock()
            self.refused("lockup")

    def test_script_foreign_and_external_href_refused(self):
        for bad in ("<script>1</script>", "<foreignObject/>",
                    '<use href="http://example.com/a.svg#b"/>',
                    '<image xmlns:xlink="http://www.w3.org/1999/xlink" xlink:href="a.png"/>',
                    '<rect style="fill:url(http://example.com/x)"/>'):
            self.svg("mark").write_text((KIT / "mark.svg").read_text().replace("</svg>", bad + "</svg>"),
                                        encoding="utf-8")
            self.lock()
            self.refused("mark")

    def test_utf16_and_garbage_refused(self):
        self.svg("mark").write_bytes((KIT / "mark.svg").read_text().encode("utf-16"))
        self.lock()
        self.refused("mark")
        self.svg("mark").write_text("not svg", encoding="utf-8")
        self.lock()
        self.refused("mark")

    def test_outside_path(self):
        (self.root / "outside.svg").write_text((KIT / "mark.svg").read_text(), encoding="utf-8")
        self.lock()
        brand = self.brand()
        brand["logo"]["variants"]["mark"]["svg"] = "../outside.svg"
        self.set_logo(brand["logo"]["variants"])
        self.refused("outside")

    def test_no_rsvg(self):
        self.lock()
        with temp_dir() as empty, mock.patch.dict(os.environ, {"PATH": empty}):
            self.refused("apt install librsvg2-bin")

    def test_changed_after_lock(self):
        self.lock()
        self.svg("lockup").write_text(self.svg("lockup").read_text() + "\n", encoding="utf-8")
        self.refused("changed after it was approved")

    def test_allowlist_refusals(self):
        bad = {
            "onload": ('<rect width="1" height="1" onload="x()"/>', "onload"),
            "animate": ('<rect width="1" height="1"><animate attributeName="href" to="http://e.x"/></rect>',
                        "animate"),
            "style element": ("<style>rect{fill:red}</style>", "style"),
            "style css escape": ('<rect width="1" height="1" style="fill:u\\72l(http://e.x/a)"/>', "style"),
            "style external url": ('<rect width="1" height="1" style="fill:url(http://e.x/a)"/>', "style"),
            "style import": ('<rect width="1" height="1" style="@import x"/>', "style"),
            "css escape": ('<rect width="1" height="1" fill="u\\72l(http://e.x/a)"/>', "backslash"),
            "external url": ('<rect width="1" height="1" fill="url(http://e.x/a)"/>', "outside"),
            "prefixed text": ('<svg:text xmlns:svg="http://www.w3.org/2000/svg">A</svg:text>', "text"),
            "image": ('<image width="1" height="1"/>', "image"),
        }
        for label, (markup, word) in bad.items():
            self.svg("mark").write_text((KIT / "mark.svg").read_text().replace("</svg>", markup + "</svg>"),
                                        encoding="utf-8")
            self.lock()
            self.refused("mark", word)

    def test_root_attribute_filtered(self):
        self.svg("mark").write_text((KIT / "mark.svg").read_text().replace("<svg ", '<svg onclick="x()" ', 1),
                                    encoding="utf-8")
        self.lock()
        self.refused("mark", "onclick")

    def test_symlinked_variant_outside(self):
        outside = self.root / "outside.svg"
        outside.write_text((KIT / "mark.svg").read_text(), encoding="utf-8")
        self.lock()
        self.svg("mark").unlink()
        self.svg("mark").symlink_to(outside)
        self.refused("outside")

    def test_absolute_variant_path(self):
        outside = self.root / "outside.svg"
        outside.write_text((KIT / "mark.svg").read_text(), encoding="utf-8")
        self.lock()
        brand = self.brand()
        brand["logo"]["variants"]["mark"]["svg"] = str(outside)
        self.set_logo(brand["logo"]["variants"])
        self.refused("outside")

    def test_deliveries_is_a_file(self):
        self.lock()
        (self.ws / "deliveries").rmdir() if (self.ws / "deliveries").is_dir() else None
        (self.ws / "deliveries").write_text("x")
        with self.assertRaises(UserError) as cm:
            launch.export_launch(self.ws)
        self.assertIn("deliveries", str(cm.exception))

    def test_cli_not_locked(self):
        code, data = run_cli("export", "launch", "--project", str(self.root), cwd=self.root)
        self.assertEqual((code, data["ok"]), (1, False))
        self.assertIn("lock", data["error"])


class FilterTests(LaunchBase):
    """The logo filter and the composer, without rendering."""

    def variant(self, markup, root_attrs=""):
        self.svg("mark").write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"{root_attrs}>'
            f'{markup}</svg>', encoding="utf-8")
        return launch.load_variant(self.ws, "mark", {"svg": "kit/logo/mark.svg"})

    def test_hidden_layers_removed(self):
        for hidden in ('<g style="display:none">{}</g>', '<g display="none">{}</g>',
                       '<g style="visibility: hidden !important">{}</g>',
                       '<g visibility="hidden">{}</g>', '<g><g style="DISPLAY:NONE">{}</g></g>'):
            guide = '<rect width="100" height="100" fill="#FF0000"/>'
            var = self.variant(hidden.format(guide) + '<circle cx="50" cy="50" r="10" fill="#123456"/>')
            text = launch.compose(100, 100, None, [(var, (0, 0, 100, 100))])
            self.assertNotIn("#FF0000", text, hidden)
            self.assertIn("#123456", text, hidden)

    def test_visible_display_values_accepted(self):
        var = self.variant('<g display="inline" style="display:inline;visibility:visible">'
                           '<circle cx="50" cy="50" r="10" fill="#123456"/></g>')
        text = launch.compose(100, 100, None, [(var, (0, 0, 100, 100))])
        self.assertIn("#123456", text)
        self.assertNotIn("display", text)
        self.assertNotIn("visibility", text)

    def test_defs_and_gradients_survive_the_hidden_rule(self):
        for tag in ("defs", "linearGradient", "radialGradient", "clipPath", "mask"):
            hide = 'style="display:none"' if tag != "defs" else 'display="none"'
            if tag == "defs":
                markup = ('<defs %s><linearGradient id="g"><stop offset="0" stop-color="#123456"/>'
                          '</linearGradient></defs><rect width="100" height="100" fill="url(#g)"/>' % hide)
            elif tag in ("linearGradient", "radialGradient"):
                markup = ('<%s id="g" %s><stop offset="0" stop-color="#123456"/></%s>'
                          '<rect width="100" height="100" fill="url(#g)"/>' % (tag, hide, tag))
            elif tag == "clipPath":
                markup = ('<clipPath id="g" %s><rect width="50" height="50"/></clipPath>'
                          '<rect width="100" height="100" clip-path="url(#g)"/>' % hide)
            else:
                markup = ('<mask id="g" %s><rect width="50" height="50" fill="#FFFFFF"/></mask>'
                          '<rect width="100" height="100" mask="url(#g)"/>' % hide)
            var = self.variant(markup)
            text = launch.compose(100, 100, None, [(var, (0, 0, 100, 100))])
            self.assertIn('id="v1-g"', text, tag)
            self.assertNotIn("display", text, tag)

    def test_stop_with_hidden_style_survives(self):
        var = self.variant('<linearGradient id="g"><stop offset="0" stop-color="#123456" '
                           'style="display:none"/></linearGradient>'
                           '<rect width="100" height="100" fill="url(#g)"/>')
        text = launch.compose(100, 100, None, [(var, (0, 0, 100, 100))])
        self.assertIn("#123456", text)

    def test_dangling_references_refused(self):
        cases = ('<rect width="1" height="1" fill="url(#nowhere)"/>',
                 '<use href="#nowhere"/>',
                 '<use xmlns:xlink="http://www.w3.org/1999/xlink" xlink:href="#nowhere"/>',
                 '<rect width="1" height="1" style="fill:url(#nowhere)"/>',
                 # the shape with the id is a hidden layer, so it is gone
                 '<g id="a" style="display:none"><rect width="1" height="1"/></g>'
                 '<use href="#a"/>')
        for markup in cases:
            with self.assertRaises(UserError, msg=markup) as cm:
                self.variant(markup)
            message = str(cm.exception)
            self.assertIn("mark.svg", message, markup)
            self.assertIn("#a," if "id=\"a\"" in markup else "#nowhere,", message, markup)

    def test_dangling_reference_names_the_id(self):
        with self.assertRaises(UserError) as cm:
            self.variant('<rect width="1" height="1" fill="url(#missing-id)"/>')
        self.assertIn("missing-id", str(cm.exception))

    def test_quoted_url_references_accepted(self):
        var = self.variant('<linearGradient id="g"><stop offset="0" stop-color="#123456"/>'
                           '</linearGradient><rect width="9" height="9" fill="url(\'#g\')"/>')
        text = launch.compose(100, 100, None, [(var, (0, 0, 100, 100))])
        self.assertIn("url('#v1-g')", text)

    def test_references_to_existing_ids_accepted(self):
        var = self.variant('<g id="a"><rect width="1" height="1"/></g><use href="#a"/>')
        self.assertTrue(var.children)

    def test_hidden_root_refused(self):
        for attrs in (' style="display:none"', ' display="none"', ' visibility="hidden"',
                      ' style="visibility:hidden"'):
            with self.assertRaises(UserError, msg=attrs) as cm:
                self.variant('<circle cx="50" cy="50" r="10"/>', attrs)
            self.assertIn("mark.svg", str(cm.exception))
            self.assertIn("hidden", str(cm.exception))

    def test_root_attribute_ids_prefixed(self):
        var = self.variant('<defs><linearGradient id="g"><stop offset="0" stop-color="#123456"/>'
                           '</linearGradient><clipPath id="c"><rect width="50" height="50"/></clipPath>'
                           '</defs><rect width="100" height="100"/>',
                           ' fill="url(#g)" clip-path="url(#c)"')
        root = ET.fromstring(launch.compose(100, 100, None, [(var, (0, 0, 100, 100))]))
        nested = root.find(SVG_NS + "svg")
        self.assertEqual(nested.get("fill"), "url(#v1-g)")
        self.assertEqual(nested.get("clip-path"), "url(#v1-c)")
        ids = {e.get("id") for e in root.iter() if e.get("id")}
        self.assertEqual(ids, {"v1-g", "v1-c"})


@unittest.skipUnless(RSVG, "rsvg-convert not installed")
class DraftTests(LaunchBase):
    def round_dir(self, rid="system-r01"):
        return self.ws / "work" / rid

    def test_draft_without_lock(self):
        result = launch.export_launch(self.ws, draft=True, round_id="system-r01")
        self.assertTrue(result["draft"])
        self.assertEqual(result["problems"], [])
        out = self.round_dir() / "launch"
        self.assertTrue((out / "favicon.ico").is_file())
        self.assertEqual(qa.png_size(out / "icon-512.png"), (512, 512))
        self.assertFalse((self.ws / "deliveries" / "launch").exists())
        self.assertIn("work/system-r01/launch/favicon.ico", result["files"])
        self.assertEqual([p.name for p in self.round_dir().iterdir()], ["launch"])

    def test_draft_uses_current_round_and_twice_same_bytes(self):
        from vistelier.state import set_step
        set_step(self.ws, "system", "Do you approve this kit?", "system-r01")
        launch.export_launch(self.ws, draft=True)
        out = self.round_dir() / "launch"
        first = {p: p.read_bytes() for p in out.rglob("*.svg")}
        launch.export_launch(self.ws, draft=True)
        self.assertEqual(first, {p: p.read_bytes() for p in out.rglob("*.svg")})
        self.assertTrue(first)

    def test_draft_files_show_on_board(self):
        from vistelier.board import build_board
        launch.export_launch(self.ws, draft=True, round_id="system-r01")
        data = {"id": "system-r01", "gate": "system", "question": "Do you approve this kit?",
                "options": [{"id": "A", "label": "Kit", "images": [
                    "launch/icon-512.png", "launch/link-preview.png"]}]}
        (self.round_dir() / "round.json").write_text(json.dumps(data), encoding="utf-8")
        (self.round_dir() / "critique.md").write_text("Verdict: ready\n", encoding="utf-8")
        path, warnings = build_board(self.ws, "system-r01")
        self.assertEqual(warnings, [])
        self.assertIn("../work/system-r01/launch/icon-512.png", path.read_text(encoding="utf-8"))

    def test_draft_still_checks_variants(self):
        self.svg("mark").write_text((KIT / "mark.svg").read_text().replace(
            "</svg>", "<text>A</text></svg>"), encoding="utf-8")
        with self.assertRaises(UserError) as cm:
            launch.export_launch(self.ws, draft=True, round_id="system-r01")
        self.assertIn("mark", str(cm.exception))
        self.assertFalse((self.round_dir() / "launch").exists())

    def test_notes_name_what_was_not_checked(self):
        result = launch.export_launch(self.ws, draft=True, round_id="system-r01")
        notes = " ".join(result["notes"])
        for words in ("safe zone", "small"):
            self.assertIn(words, notes)
        self.assertNotIn("Arabic", notes)  # this brand has no Arabic

    def test_cli_draft(self):
        code, data = run_cli("export", "launch", "--draft", "--round", "system-r01",
                             "--project", str(self.root), cwd=self.root)
        self.assertEqual((code, data["ok"], data["draft"]), (0, True, True), data)
        self.assertTrue((self.round_dir() / "launch" / "link-preview.png").is_file())
        self.assertFalse((self.ws / "deliveries" / "launch").exists())


class DraftRefusalTests(LaunchBase):
    def test_no_round(self):
        with self.assertRaises(UserError) as cm:
            launch.export_launch(self.ws, draft=True)
        self.assertIn("round", str(cm.exception))

    def test_bad_round_id(self):
        for rid in ("../x", "a/b", "..", "."):
            with self.assertRaises(UserError):
                launch.export_launch(self.ws, draft=True, round_id=rid)
        self.assertFalse((self.ws / "x").exists())

    def test_round_without_draft_refused(self):
        code, data = run_cli("export", "launch", "--round", "system-r01",
                             "--project", str(self.root), cwd=self.root)
        self.assertEqual((code, data["ok"]), (1, False))
        self.assertIn("--draft", data["error"])

    def test_cli_error_names_subcommand(self):
        for args in (("export",), ("fonts",)):
            code, data = run_cli(*args, cwd=self.root)
            self.assertEqual((code, data["ok"]), (1, False))
            self.assertNotIn("_command", data["error"])
            self.assertIn("COMMAND", data["error"])


if __name__ == "__main__":
    unittest.main()

import json
import re
import shutil
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

from tests.helpers import ROOT, run_cli, temp_dir
from vistelier import brandfile, color, guidelines, launch, lint, locks, palette
from vistelier.board import build_board
from vistelier.cli_util import UserError
from vistelier.workspace import init_workspace

KIT = ROOT / "tests" / "fixtures" / "brand-kit"
FONTS = ROOT / "tests" / "fixtures" / "fonts"
SVG = "{http://www.w3.org/2000/svg}"
MARK_PATH = 'd="M30 70 L50 28 L70 70 Z"'
SECTIONS = ["cover", "logo", "misuse", "colour", "type", "voice", "applied"]
MISUSE = ["stretched", "rotated", "recoloured", "outlined", "shadow", "busy background"]


class GuidelinesBase(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.ws = init_workspace(self.root)
        palette.write_palette(self.ws, palette.make_palette("calm"))
        (self.ws / "kit" / "logo").mkdir(parents=True, exist_ok=True)
        variants = {}
        for n in ("mark", "lockup", "lockup-inverse"):
            shutil.copy(KIT / f"{n}.svg", self.ws / "kit" / "logo" / f"{n}.svg")
            variants[n] = {"svg": f"kit/logo/{n}.svg"}
        folder = self.ws / "kit" / "type" / "example-sans"
        folder.mkdir(parents=True)
        shutil.copy(FONTS / "ExampleSans-Regular.ttf", folder / "ExampleSans-Regular.ttf")
        brand = self.brand()
        brand["identity"] = {"name": "Example Project", "spelling": "", "story": "",
                             "tagline": "Headline for the example"}
        brand["logo"] = {"variants": variants, "clear_space": "the height of the triangle",
                         "min_size_px": 24}
        brand["typography"] = {"families": [{
            "family": "Example Sans", "role": "text", "weights": [400], "licence": "OFL-1.1",
            "files": ["kit/type/example-sans/ExampleSans-Regular.ttf"]}], "scale": [16, 24, 40]}
        brand["voice"] = {"tone": ["calm", "plain"], "use": ["Say what it does"],
                          "avoid": ["Exclamation marks"]}
        self.write(brand)

    def brand(self):
        return brandfile.load_brand(self.ws / "brand.json")

    def write(self, brand):
        (self.ws / "brand.json").write_text(json.dumps(brand, ensure_ascii=False), encoding="utf-8")

    def lock(self, parts=("logo", "colors", "typography")):
        for part in parts:
            locks.lock_part(self.ws, part, "x")

    @property
    def out(self):
        return self.ws / "kit" / "guidelines"

    def page(self, folder=None):
        return ((folder or self.out) / "index.html").read_text(encoding="utf-8")

    def section(self, html, name):
        start = html.index(f'<section id="{name}"')
        return html[start:html.index("</section>", start)]


class FinalTests(GuidelinesBase):
    def test_final_needs_locks(self):
        for missing in ("logo", "colors", "typography"):
            self.lock([p for p in ("logo", "colors", "typography") if p != missing])
            with self.assertRaises(UserError) as cm:
                guidelines.build_guidelines(self.ws)
            self.assertIn(f"{missing} is not locked", str(cm.exception))
            self.assertIn("vst.py guidelines --draft", str(cm.exception))
            for part in ("logo", "colors", "typography"):
                if part != missing:
                    locks.unlock_part(self.ws, part)
        self.assertEqual(list(self.out.iterdir()), [])  # the empty folder the workspace made

    def test_changed_after_lock(self):
        self.lock()
        brand = self.brand()
        brand["colors"]["primary"]["hex"] = "#010203"
        self.write(brand)
        with self.assertRaises(UserError) as cm:
            guidelines.build_guidelines(self.ws)
        self.assertEqual(str(cm.exception),
                         "colors changed after it was approved; ask the client and lock it again")
        self.assertEqual(list(self.out.iterdir()), [])

    def test_final_writes_kit_only(self):
        self.lock()
        others = sorted(p for p in self.ws.rglob("*") if "guidelines" not in p.parts
                        and p.name != "studio.json")
        result = guidelines.build_guidelines(self.ws)
        self.assertFalse(result["draft"])
        self.assertIn("kit/guidelines/index.html", result["files"])
        self.assertIn("kit/guidelines/logo/mark.svg", result["files"])
        self.assertEqual(result["files"], sorted(result["files"]))
        self.assertEqual(others, sorted(p for p in self.ws.rglob("*")
                                        if "guidelines" not in p.parts and p.name != "studio.json"))
        self.assertEqual(sorted(p.relative_to(self.ws).as_posix() for p in self.out.rglob("*")
                                if p.is_file()),
                         ["kit/guidelines/index.html", "kit/guidelines/logo/lockup-inverse.svg",
                          "kit/guidelines/logo/lockup.svg", "kit/guidelines/logo/mark.svg"])

    def test_round_without_draft_refused(self):
        with self.assertRaises(UserError) as cm:
            guidelines.build_guidelines(self.ws, round_id="system-r01")
        self.assertIn("--draft", str(cm.exception))

    def test_swap_keeps_old_on_failure(self):
        self.lock()
        guidelines.build_guidelines(self.ws)
        before = self.page()
        with mock.patch.object(guidelines, "_write_logo", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError):
                guidelines.build_guidelines(self.ws)
        self.assertEqual(self.page(), before)
        self.assertEqual([p.name for p in (self.ws / "kit").iterdir()
                          if p.name.startswith(".guidelines")], [])

    def test_kit_guidelines_is_a_file(self):
        self.lock()
        self.out.rmdir()
        self.out.write_text("x")
        with self.assertRaises(UserError) as cm:
            guidelines.build_guidelines(self.ws)
        self.assertIn("kit/guidelines is not a folder", str(cm.exception))


class DraftTests(GuidelinesBase):
    def test_draft_no_locks(self):
        kit_before = sorted(p.relative_to(self.ws) for p in (self.ws / "kit").rglob("*"))
        result = guidelines.build_guidelines(self.ws, draft=True, round_id="system-r01")
        folder = self.ws / "work" / "system-r01" / "guidelines"
        self.assertTrue(result["draft"])
        self.assertTrue((folder / "index.html").is_file())
        self.assertTrue((folder / "logo" / "mark.svg").is_file())
        self.assertIn("work/system-r01/guidelines/index.html", result["files"])
        self.assertEqual(kit_before,
                         sorted(p.relative_to(self.ws) for p in (self.ws / "kit").rglob("*")))
        # fonts one level deeper than kit/guidelines
        self.assertIn("../../../kit/type/example-sans/ExampleSans-Regular.ttf", self.page(folder))

    def test_draft_uses_open_round(self):
        from vistelier.state import set_step
        set_step(self.ws, "system", "Do you approve the system?", "system-r02")
        guidelines.build_guidelines(self.ws, draft=True)
        self.assertTrue((self.ws / "work" / "system-r02" / "guidelines" / "index.html").is_file())

    def test_draft_needs_a_round(self):
        with self.assertRaises(UserError) as cm:
            guidelines.build_guidelines(self.ws, draft=True)
        self.assertIn("round", str(cm.exception))
        for rid in ("../x", "a/b"):
            with self.assertRaises(UserError):
                guidelines.build_guidelines(self.ws, draft=True, round_id=rid)

    def test_board_links_guidelines(self):
        guidelines.build_guidelines(self.ws, draft=True, round_id="system-r01")
        rdir = self.ws / "work" / "system-r01"
        data = {"id": "system-r01", "gate": "system", "question": "Do you approve the system?",
                "options": [{"id": "A", "label": "System"}]}
        (rdir / "round.json").write_text(json.dumps(data), encoding="utf-8")
        (rdir / "critique.md").write_text("Verdict: ready\n", encoding="utf-8")
        path, _ = build_board(self.ws, "system-r01")
        self.assertIn('href="../work/system-r01/guidelines/index.html"',
                      path.read_text(encoding="utf-8"))


class ContentTests(GuidelinesBase):
    def build(self):
        self.lock()
        return guidelines.build_guidelines(self.ws)

    def launch_files(self):
        out = self.ws / "deliveries" / "launch"
        (out / "src").mkdir(parents=True)
        (out / "icon-512.png").write_bytes(b"png")
        (out / "favicon.svg").write_text("<svg/>")
        (out / "README.md").write_text("x")
        (out / "src" / "icon.svg").write_text("<svg/>")

    def test_sections_in_order(self):
        self.launch_files()
        self.build()
        ids = re.findall(r'<section id="([a-z]+)"', self.page())
        self.assertEqual(ids, SECTIONS)

    def test_cover_and_logo(self):
        self.build()
        html = self.page()
        cover = self.section(html, "cover")
        self.assertIn("Example Project", cover)
        self.assertIn("Headline for the example", cover)
        self.assertIn('src="logo/lockup.svg"', cover)
        logo = self.section(html, "logo")
        for name in ("mark", "lockup", "lockup-inverse"):
            self.assertIn(f'src="logo/{name}.svg"', logo)
        light = brandfile.load_brand(self.ws / "brand.json")["colors"]["background"]["hex"]
        dark = self.brand()["colors"]["dark-background"]["hex"]
        self.assertIn(color.normalize_hex(light), logo)
        self.assertIn(color.normalize_hex(dark), logo)
        self.assertIn("dashed", html)
        self.assertIn("the height of the triangle", logo)
        self.assertIn('width="24"', logo)
        self.assertIn("24 px", logo)

    def test_misuse_panels(self):
        self.build()
        misuse = self.section(self.page(), "misuse")
        panels = re.findall(r"<figure class=\"misuse\".*?</figure>", misuse, re.S)
        self.assertEqual(len(panels), 6)
        for panel, label in zip(panels, MISUSE):
            self.assertIn(label, panel.lower())
            self.assertIn(MARK_PATH, panel)
            self.assertIn('class="cross"', panel)
        ids = re.findall(r' id="([^"]+)"', misuse)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertIn("preserveAspectRatio=\"none\"", panels[0])
        self.assertIn("rotate(", panels[1])
        self.assertIn(f'fill="{guidelines.OFF_PALETTE[0]}"', panels[2])
        self.assertIn('fill="none"', panels[3])
        self.assertIn("feDropShadow", panels[4])
        self.assertIn("<pattern", panels[5])

    def test_misuse_keeps_gradient_ids_unique(self):
        brand = self.brand()
        brand["logo"]["variants"]["mark"]["svg"] = "kit/logo/lockup.svg"
        self.write(brand)
        self.build()
        misuse = self.section(self.page(), "misuse")
        ids = re.findall(r' id="([^"]+)"', misuse)
        self.assertEqual(len(ids), len(set(ids)))
        for ref in re.findall(r'url\(#([^)]+)\)', misuse):
            self.assertIn(ref, ids)

    def test_colour_table(self):
        self.build()
        colour = self.section(self.page(), "colour")
        brand = self.brand()
        for role, spec in brand["colors"].items():
            self.assertIn(f">{role}<", colour)
            self.assertIn(color.normalize_hex(spec["hex"]), colour)
        self.assertTrue(any(r.startswith("dark-") for r in brand["colors"]))
        rows = re.findall(r'<tr class="pair">.*?</tr>', colour, re.S)
        self.assertEqual(len(rows), len(brand["contrast_pairs"]))
        for row, pair in zip(rows, brand["contrast_pairs"]):
            ratio = color.contrast_ratio(brand["colors"][pair["fg"]]["hex"],
                                         brand["colors"][pair["bg"]]["hex"])
            self.assertIn(f"{ratio:.2f}", row)
            self.assertIn(f">{pair['min']:g}<", row)
            word = "passes" if ratio >= pair["min"] else "below the minimum"
            self.assertIn(word, row)

    def test_colour_failing_pair(self):
        brand = self.brand()
        brand["colors"]["text"]["hex"] = brand["colors"]["background"]["hex"]
        brand["contrast_pairs"] = [{"fg": "text", "bg": "background", "min": 4.5}]
        self.write(brand)
        self.build()
        colour = self.section(self.page(), "colour")
        self.assertIn("1.00", colour)
        self.assertIn("below the minimum", colour)

    def test_body_uses_brand_text_family(self):
        self.lock()
        guidelines.build_guidelines(self.ws)
        page = self.page()
        self.assertIn('font: 16px/1.5 "Example Sans", system-ui, sans-serif;', page)

    def test_unlisted_fonts_are_not_embedded(self):
        folder = self.ws / "kit" / "type" / "other-font"
        folder.mkdir(parents=True)
        (folder / "Other.woff2").write_bytes(b"x")
        self.lock()
        guidelines.build_guidelines(self.ws)
        page = self.page()
        self.assertNotIn("other-font", page)
        self.assertIn('font-family: "Example Sans"', page)

    def test_type_scale(self):
        self.build()
        type_ = self.section(self.page(), "type")
        self.assertIn("Example Sans", type_)
        for size in (16, 24, 40):
            self.assertIn(f"font-size: {size}px", type_)
        self.assertNotIn('dir="rtl"', type_)
        self.assertIn('@font-face { font-family: "Example Sans"', self.page())
        self.assertIn("../../kit/type/example-sans/ExampleSans-Regular.ttf", self.page())

    def test_type_scale_arabic(self):
        folder = self.ws / "kit" / "type" / "noto-naskh-arabic"
        folder.mkdir(parents=True)
        shutil.copy(FONTS / "ExampleNaskh-Regular.ttf", folder / "ExampleNaskh-Regular.ttf")
        brand = self.brand()
        brand["typography"]["families"].append({
            "family": "Noto Naskh Arabic", "role": "display", "weights": [400],
            "licence": "OFL-1.1", "files": ["kit/type/noto-naskh-arabic/ExampleNaskh-Regular.ttf"]})
        self.write(brand)
        self.build()
        type_ = self.section(self.page(), "type")
        rtl = re.findall(r'<p [^>]*dir="rtl"[^>]*>', type_)
        self.assertEqual(len(rtl), 3)  # one per scale size, Arabic family only
        for line in rtl:
            self.assertIn("Noto Naskh Arabic", line)

    def test_optional_sections(self):
        brand = self.brand()
        brand["voice"] = {"tone": [], "use": [], "avoid": []}
        self.write(brand)
        result = self.build()
        html = self.page()
        self.assertNotIn('<section id="voice"', html)
        self.assertNotIn('<section id="applied"', html)
        text = " ".join(result["warnings"])
        self.assertIn("voice", text)
        self.assertIn("deliveries/launch", text)

    def test_scale_labels_by_role(self):
        brand = self.brand()
        brand["typography"]["scale"] = [12, 14, 16, 20, 28, 40]
        self.write(brand)
        self.build()
        labels = re.findall(r'<span class="size">([^<]*)</span>', self.section(self.page(), "type"))
        self.assertEqual(labels, ["H1 · 40 px", "H2 · 28 px", "H3 · 20 px", "Body · 16 px",
                                  "Small · 14 px", "Small · 12 px"])

    def test_scale_labels_single_and_small_scales(self):
        for scale, want in (([16], ["Body · 16 px"]), ([24, 16], ["H1 · 24 px", "Body · 16 px"]),
                            ([14, 18], ["H1 · 18 px", "Body · 14 px"])):
            brand = self.brand()
            brand["typography"]["scale"] = scale
            self.write(brand)
            guidelines.build_guidelines(self.ws, draft=True, round_id="system-r01")
            page = self.page(self.ws / "work" / "system-r01" / "guidelines")
            self.assertEqual(re.findall(r'<span class="size">([^<]*)</span>',
                                        self.section(page, "type")), want, scale)

    def test_family_without_font_file_warns(self):
        brand = self.brand()
        brand["typography"]["families"].append({
            "family": "Missing Serif", "role": "display", "weights": [400], "licence": "OFL-1.1",
            "files": ["kit/type/missing-serif/Missing-Regular.ttf"]})
        self.write(brand)
        result = self.build()
        self.assertIn('typography family "Missing Serif": no font file under kit/type/, '
                      'shown in a fallback font', result["warnings"])
        self.assertFalse([w for w in result["warnings"] if "Example Sans" in w])

    def test_lockups_only_on_their_background(self):
        self.build()
        logo = self.section(self.page(), "logo")
        figs = {m.group(1): m.group(0) for m in re.finditer(
            r'<figure><div class="on".*?<figcaption>([^:<]*):', logo, re.S)}
        light = color.normalize_hex(self.brand()["colors"]["background"]["hex"])
        dark = color.normalize_hex(self.brand()["colors"]["dark-background"]["hex"])
        self.assertEqual(sorted(figs), ["lockup", "lockup-inverse", "mark"])
        self.assertIn(light, figs["lockup"])
        self.assertNotIn(dark, figs["lockup"])
        self.assertIn(dark, figs["lockup-inverse"])
        self.assertNotIn(light, figs["lockup-inverse"])
        self.assertIn(light, figs["mark"])
        self.assertIn(dark, figs["mark"])

    def test_mono_variant_on_light_only(self):
        brand = self.brand()
        shutil.copy(KIT / "mark.svg", self.ws / "kit" / "logo" / "mark-mono.svg")
        brand["logo"]["variants"]["mark-mono"] = {"svg": "kit/logo/mark-mono.svg"}
        self.write(brand)
        self.build()
        logo = self.section(self.page(), "logo")
        figs = {m.group(1): m.group(0) for m in re.finditer(
            r'<figure><div class="on".*?<figcaption>([^:<]*):', logo, re.S)}
        light = color.normalize_hex(self.brand()["colors"]["background"]["hex"])
        dark = color.normalize_hex(self.brand()["colors"]["dark-background"]["hex"])
        self.assertIn(light, figs["mark-mono"])
        self.assertNotIn(dark, figs["mark-mono"])
        self.assertIn(dark, figs["mark"])

    def test_warns_when_mark_edge_matches_a_background(self):
        self.assertFalse([w for w in self.build()["warnings"] if "edge disappears" in w])
        dark = color.normalize_hex(self.brand()["colors"]["dark-background"]["hex"])
        (self.ws / "kit" / "logo" / "mark.svg").write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
            f'<rect width="100" height="100" fill="{dark.lower()}"/>'
            '<path d="M30 70 L50 28 L70 70 Z" fill="#FFFFFF"/></svg>', encoding="utf-8")
        self.assertIn(f"the mark's outer shape is the same colour as dark-background ({dark}), "
                      "so its edge disappears there", self.build()["warnings"])

    def test_draft_applied_note_names_the_draft_export(self):
        result = guidelines.build_guidelines(self.ws, draft=True, round_id="system-r01")
        self.assertTrue(any("vst.py export launch --draft --round system-r01" in w
                            for w in result["warnings"]), result["warnings"])

    def test_final_applied_note_names_the_export(self):
        result = self.build()
        self.assertTrue(any("run vst.py export launch," in w for w in result["warnings"]))

    def test_draft_applied_reads_the_draft_launch_folder(self):
        launch = self.ws / "work" / "system-r01" / "launch"
        launch.mkdir(parents=True)
        (launch / "icon-512.png").write_bytes(b"png")
        result = guidelines.build_guidelines(self.ws, draft=True, round_id="system-r01")
        page = self.page(self.ws / "work" / "system-r01" / "guidelines")
        self.assertIn('src="../../../work/system-r01/launch/icon-512.png"',
                      self.section(page, "applied"))
        self.assertFalse([w for w in result["warnings"] if "launch" in w])

    def test_failing_pair_reads_without_colour(self):
        self.assertIn("text-decoration: underline", guidelines.CSS_TEMPLATE)

    def test_voice_and_applied(self):
        self.launch_files()
        self.build()
        html = self.page()
        voice = self.section(html, "voice")
        for words in ("calm", "Say what it does", "Exclamation marks"):
            self.assertIn(words, voice)
        applied = self.section(html, "applied")
        self.assertIn('src="../../deliveries/launch/icon-512.png"', applied)
        self.assertIn('src="../../deliveries/launch/favicon.svg"', applied)
        self.assertNotIn("README", applied)

    def test_logo_copies_sanitised(self):
        shutil.copy(KIT / "editor-style.svg", self.ws / "kit" / "logo" / "mark.svg")
        self.build()
        text = (self.out / "logo" / "mark.svg").read_text(encoding="utf-8")
        for gone in ("data-name", "inkscape", "style=", "metadata"):
            self.assertNotIn(gone, text)
        self.assertIn('fill="#123456"', text)
        self.assertNotIn("ns0:", text)
        self.assertTrue(text.startswith('<svg xmlns="http://www.w3.org/2000/svg"'))

    def test_print_css(self):
        self.build()
        html = self.page()
        self.assertIn("@page { size: A4", html)
        self.assertIn("PDF", html)

    def test_deterministic(self):
        self.launch_files()
        self.build()
        first = {p: p.read_bytes() for p in self.out.rglob("*") if p.is_file()}
        guidelines.build_guidelines(self.ws)
        self.assertEqual(first, {p: p.read_bytes() for p in self.out.rglob("*") if p.is_file()})

    def test_text_escaped(self):
        brand = self.brand()
        brand["identity"]["name"] = "A</h1><script>1</script>"
        brand["identity"]["tagline"] = '<i>t</i>"'
        brand["voice"]["use"] = ["<b>x</b>"]
        brand["colors"]["primary"]["use"] = "<u>use</u>"
        brand["colors"]['r<s>"q'] = {"hex": "#123456", "name": "odd", "use": "x"}
        self.write(brand)
        self.build()
        html = self.page()
        for raw in ("<script>", "<b>x</b>", "<i>t</i>", "<u>use</u>", 'r<s>"q'):
            self.assertNotIn(raw, html)
        for escaped in ("&lt;i&gt;t&lt;/i&gt;&quot;", "&lt;u&gt;use&lt;/u&gt;", "r&lt;s&gt;&quot;q"):
            self.assertIn(escaped, html)

    def panel(self, kind):
        misuse = self.section(self.page(), "misuse")
        fig = re.search(rf'<figure class="misuse" data-misuse="{kind}">(<svg.*?</svg>)<figcaption', misuse, re.S)
        return ET.fromstring(fig.group(1))

    def set_mark(self, text):
        (self.ws / "kit" / "logo" / "mark.svg").write_text(text, encoding="utf-8")

    def drawn_fills(self, panel):
        nested = panel.find(f".//{SVG}svg")
        return [e.get("fill") for e in nested.iter() if e.tag.rsplit("}", 1)[-1] in
                ("path", "rect", "circle") and e.get("fill")]

    def test_recoloured_changes_a_neutral_mark(self):
        self.set_mark('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
                      '<path d="M10 10 H90 V90 Z" fill="#1D1D1F"/><circle cx="30" cy="70" r="9"/></svg>')
        self.build()
        brand_hexes = {color.normalize_hex(c["hex"]) for c in self.brand()["colors"].values()}
        panel = self.panel("recoloured")
        self.assertNotIn("hueRotate", ET.tostring(panel, encoding="unicode"))
        fills = self.drawn_fills(panel)
        self.assertEqual(len(fills), 2)  # the circle had no fill (black) and is recoloured too
        for fill in fills:
            self.assertNotIn(color.normalize_hex(fill), brand_hexes | {"#1D1D1F", "#000000"})

    def test_recoloured_avoids_a_brand_colour(self):
        brand = self.brand()
        brand["colors"]["accent"]["hex"] = guidelines.OFF_PALETTE[0]
        self.write(brand)
        self.build()
        fills = self.drawn_fills(self.panel("recoloured"))
        self.assertTrue(fills)
        self.assertNotIn(guidelines.OFF_PALETTE[0], fills)

    def test_outlined_leaves_masks_alone(self):
        self.set_mark('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><defs>'
                      '<mask id="m"><rect width="100" height="100" fill="#FFFFFF"/></mask>'
                      '<clipPath id="c"><circle cx="50" cy="50" r="40"/></clipPath></defs>'
                      '<circle cx="50" cy="50" r="46" fill="#2255AA" mask="url(#m)" clip-path="url(#c)"/>'
                      '</svg>')
        self.build()
        for kind in ("outlined", "recoloured"):
            panel = self.panel(kind)
            mask_rect = panel.find(f".//{SVG}mask/{SVG}rect")
            self.assertEqual(mask_rect.get("fill"), "#FFFFFF", kind)
            clip_circle = panel.find(f".//{SVG}clipPath/{SVG}circle")
            self.assertIsNone(clip_circle.get("stroke"), kind)
            self.assertIsNone(clip_circle.get("fill"), kind)
        outer = [e for e in self.panel("outlined").iter(f"{SVG}circle") if e.get("mask")]
        self.assertEqual(outer[0].get("fill"), "none")


MALFORMED = {
    "contrast_pairs": lambda b: b.__setitem__("contrast_pairs", [{"fg": ["a"], "bg": "text", "min": 4.5}]),
    "typography.scale": lambda b: b["typography"].__setitem__("scale", 16),
    "typography.families[0].family": lambda b: b["typography"]["families"][0].__setitem__("family", ["x"]),
    "colors must be an object": lambda b: b.__setitem__("colors", ["x"]),
    "contrast_pairs must be a list": lambda b: b.__setitem__("contrast_pairs", {"a": 1}),
    "contrast_pairs[0].min": lambda b: b.__setitem__("contrast_pairs", [{"fg": "text", "bg": "background", "min": 1e999}]),
    "typography.scale ": lambda b: b["typography"].__setitem__("scale", [True, 16]),
    "typography.families[0].role": lambda b: b["typography"]["families"][0].__setitem__("role", ["r"]),
    "identity.tagline": lambda b: b["identity"].__setitem__("tagline", ["x"]),
    "voice.use": lambda b: b["voice"].__setitem__("use", "say it"),
    "colors.primary": lambda b: b["colors"].__setitem__("primary", "#123456"),
    "icon": lambda b: b["logo"]["variants"].__setitem__("icon", {"svg": "kit/logo/nope.svg"}),
}


class MalformedTests(GuidelinesBase):
    def test_malformed_values_refused(self):
        for field, mutate in MALFORMED.items():
            with self.subTest(field=field):
                self.setUp()
                brand = self.brand()
                mutate(brand)
                self.write(brand)
                with self.assertRaises(UserError) as cm:
                    guidelines.build_guidelines(self.ws, draft=True, round_id="system-r01")
                self.assertIn(field.split(" must")[0].strip(), str(cm.exception))

    def test_cli_malformed_is_one_json_object(self):
        brand = self.brand()
        brand["typography"]["scale"] = 16
        self.write(brand)
        code, data = run_cli("guidelines", "--draft", "--round", "system-r01",
                             "--project", str(self.root), cwd=self.root)
        self.assertEqual((code, data["ok"]), (1, False))
        self.assertIn("typography.scale", data["error"])


class CliTests(GuidelinesBase):
    def test_cli(self):
        self.lock()
        code, data = run_cli("guidelines", "--project", str(self.root), cwd=self.root)
        self.assertEqual((code, data["ok"], data["draft"]), (0, True, False), data)
        self.assertIn("kit/guidelines/index.html", data["files"])
        self.assertIsInstance(data["warnings"], list)

    def test_cli_draft(self):
        code, data = run_cli("guidelines", "--draft", "--round", "system-r01",
                             "--project", str(self.root), cwd=self.root)
        self.assertEqual((code, data["ok"], data["draft"]), (0, True, True), data)
        self.assertIn("work/system-r01/guidelines/index.html", data["files"])

    def test_cli_refusals(self):
        code, data = run_cli("guidelines", "--round", "system-r01",
                             "--project", str(self.root), cwd=self.root)
        self.assertEqual((code, data["ok"]), (1, False))
        self.assertIn("--draft", data["error"])
        code, data = run_cli("guidelines", "--project", str(self.root), cwd=self.root)
        self.assertEqual((code, data["ok"]), (1, False))
        self.assertIn("logo is not locked", data["error"])


class LintExemptionTests(GuidelinesBase):
    def setUp(self):
        super().setUp()
        self.lock()
        guidelines.build_guidelines(self.ws)
        self.page_path = self.out / "index.html"

    def lint_page(self):
        # the fixture logo files in kit/logo are not recoloured to the palette, so look at the page only
        return [f for f in lint.lint_workspace(self.ws) if f.startswith("kit/guidelines/index.html")]

    def test_final_build_lints_clean(self):
        self.assertEqual(self.lint_page(), [])

    def test_colour_outside_markers_flagged(self):
        text = self.page().replace("</body>", '<p style="color:#FF00FF">x</p></body>')
        self.page_path.write_text(text, encoding="utf-8")
        self.assertEqual(self.lint_page(),
                         ["kit/guidelines/index.html: #FF00FF is not a brand colour"])

    def test_unmatched_start_exempts_nothing(self):
        text = self.page().replace("<!-- vst:misuse-end -->", "")
        self.assertIn("vst:misuse-start", text)
        self.page_path.write_text(text, encoding="utf-8")
        self.assertTrue(self.lint_page())

    def test_page_uses_brand_colours_and_no_chrome_markers(self):
        self.assertNotIn("vst:chrome", self.page())
        for token in ("@TEXT@", "@BG@", "@MUTED@", "@PRIMARY@"):
            self.assertNotIn(token, self.page())

    def test_missing_role_warns_and_falls_back(self):
        locks.unlock_part(self.ws, "colors")
        brand = self.brand()
        del brand["colors"]["muted"]
        self.write(brand)
        self.lock(("colors",))
        result = guidelines.build_guidelines(self.ws)
        self.assertIn("colors.muted is missing, so the page uses the neutral #555555",
                      result["warnings"])
        self.assertIn("#555555", self.page())

    def _other(self, rel, text):
        path = self.ws / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return [f for f in lint.lint_workspace(self.ws) if f.startswith(rel)]

    def _marked(self, extra=""):
        return ('<p>x</p>' + extra + '<!-- vst:misuse-start --><i style="color:#FF00FF">x</i>'
                '<!-- vst:misuse-end -->')

    def test_duplicate_start_exempts_nothing(self):
        text = self.page().replace("<!-- vst:misuse-start -->",
                                   "<!-- vst:misuse-start --><!-- vst:misuse-start -->", 1)
        self.page_path.write_text(text, encoding="utf-8")
        self.assertTrue(self.lint_page())

    def test_nested_start_exempts_nothing(self):
        text = self.page().replace("</body>", self._marked(
            '<!-- vst:misuse-start -->') + "</body>")
        self.page_path.write_text(text, encoding="utf-8")
        self.assertTrue(self.lint_page())

    def test_end_without_start_exempts_nothing(self):
        text = self.page().replace("</body>", '<!-- vst:misuse-end --><i style="color:#FF00FF">x</i></body>')
        self.page_path.write_text(text, encoding="utf-8")
        self.assertTrue(self.lint_page())

    def test_draft_page_is_exempt(self):
        findings = self._other("work/system-r01/guidelines/index.html", self._marked())
        self.assertEqual(findings, [])

    def test_other_html_in_kit_is_not_exempt(self):
        self.assertEqual(self._other("kit/page.html", self._marked()),
                         ["kit/page.html: #FF00FF is not a brand colour"])

    def test_deliveries_html_is_not_exempt(self):
        self.assertEqual(self._other("deliveries/page.html", self._marked()),
                         ["deliveries/page.html: #FF00FF is not a brand colour"])

    def test_svg_and_css_are_not_exempt(self):
        self.assertTrue(self._other("kit/a.svg", '<svg xmlns="http://www.w3.org/2000/svg"><!-- vst:misuse-start --><path fill="#FF00FF"/><!-- vst:misuse-end --></svg>'))
        self.assertTrue(self._other("kit/a.css", "/* vst:misuse-start */a{color:#FF00FF}"))


if __name__ == "__main__":
    unittest.main()

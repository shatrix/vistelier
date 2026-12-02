import json
import re
import unittest
from pathlib import Path

from tests.helpers import run_cli, temp_dir
from vistelier import lint, neighbours
from vistelier.board import build_board
from vistelier.cli_util import UserError
from vistelier.workspace import init_workspace

ROUND = "logo-r01"
SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><rect width="10" height="10" fill="#123456"/></svg>'
PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 20


class NeighbourTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.ws = init_workspace(self.root, "brand", "Example Project")
        self.round = self.ws / "work" / ROUND
        self.round.mkdir(parents=True)
        (self.round / "mark.svg").write_text(SVG, encoding="utf-8")
        self.refs = self.ws / "records" / "references"
        self.refs.mkdir(parents=True, exist_ok=True)

    def ref(self, name, text=SVG):
        (self.refs / name).write_text(text, encoding="utf-8")

    def sketch(self, name):
        d = self.round / "conventions"
        d.mkdir(exist_ok=True)
        (d / name).write_text(SVG, encoding="utf-8")

    def build(self, marks=("work/%s/mark.svg" % ROUND,)):
        path, info, warnings = neighbours.build_neighbours(self.ws, ROUND, list(marks))
        return path.read_text(encoding="utf-8"), info, warnings

    def test_sources_both(self):
        self.ref("a.svg")
        self.ref("b.svg")
        self.sketch("c.svg")
        page, info, warnings = self.build()
        self.assertEqual(info, {"neighbours": 3, "sources": ["client", "sketches"]})
        self.assertEqual(warnings, [])
        for name in ("a.svg", "b.svg", "c.svg", "mark.svg"):
            self.assertIn(name, page)
        self.assertIn("c.svg (sketch)", page)
        self.assertIn("../../records/references/a.svg", page)

    def test_no_neighbours(self):
        with self.assertRaises(UserError) as cm:
            self.build()
        self.assertEqual(str(cm.exception), "no neighbours to compare with; draw convention "
                         "sketches in records/references/sketches/ (or work/"
                         f"{ROUND}/conventions/) or add the client's files to records/references/")

    def test_mark_confined(self):
        self.ref("a.svg")
        outside = self.root / "x.svg"
        outside.write_text(SVG, encoding="utf-8")
        (self.ws / "records" / "m.svg").write_text(SVG, encoding="utf-8")
        link = self.round / "link.svg"
        link.symlink_to(outside)
        for bad in ("../x.svg", str(outside), "records/m.svg", f"work/{ROUND}/link.svg",
                    f"work/{ROUND}/missing.svg", f"work/{ROUND}/../../../x.svg"):
            with self.assertRaises(UserError, msg=bad):
                self.build([bad])
        with self.assertRaises(UserError):
            neighbours.build_neighbours(self.ws, ROUND, [])
        (self.ws / "kit" / "logo").mkdir(parents=True, exist_ok=True)
        (self.ws / "kit" / "logo" / "l.svg").write_text(SVG, encoding="utf-8")
        self.build(["kit/logo/l.svg"])
        self.build([str(self.round / "mark.svg")])

    def test_cap_and_order(self):
        for i in range(15):
            self.ref(f"n{i:02d}.svg")
        page, info, warnings = self.build()
        self.assertEqual(info["neighbours"], 11)
        self.assertEqual(len(warnings), 1)
        self.assertIn("4", warnings[0])
        self.assertNotIn("n11.svg", page)
        self.assertIn("n10.svg", page)
        grids = page.split('<div class="grid"')[1:]
        self.assertEqual(len(grids), 4)
        for g in grids:
            cells = re.findall(r'<div class="cell( mark| empty)?" data-cell="(\d+)"', g)
            self.assertEqual(len(cells), 12)
            self.assertEqual([c for c in cells if c[0] == " mark"], [(" mark", "4")])
            by_cell = dict(re.findall(r'data-cell="(\d+)"><img src="[^"]*" alt="([^"]*)"', g))
            fill = [1, 3, 5, 7, 0, 2, 6, 8, 10, 9, 11]  # nearest the mark first
            self.assertEqual(by_cell["4"], "mark.svg")
            self.assertEqual([by_cell[str(c)] for c in fill], [f"n{i:02d}.svg" for i in range(11)])

    def test_few_neighbours_surround_the_mark(self):
        for i in range(3):
            self.ref(f"n{i}.svg")
        page, _, _ = self.build()
        g = page.split('<div class="grid"')[1]
        filled = {int(c) for c in re.findall(r'data-cell="(\d+)"><img', g)}
        self.assertEqual(filled, {1, 3, 4, 5})

    def test_sizes_and_backgrounds(self):
        self.ref("a.svg")
        page, _, _ = self.build()
        for size in (64, 32):
            for tone in ("light", "dark"):
                self.assertIn(f"{size} px on {tone}", page)
        self.assertIn("background: #FFFFFF", page)
        self.assertIn("background: #111111", page)
        self.assert_pairs(page, 1, "#FFFFFF", "#111111")
        brand = json.loads((self.ws / "brand.json").read_text(encoding="utf-8"))
        brand["colors"] = {"background": {"hex": "#EEEEDD"}, "dark-background": {"hex": "#0A0B0C"}}
        (self.ws / "brand.json").write_text(json.dumps(brand), encoding="utf-8")
        page, _, _ = self.build()
        self.assertIn("background: #EEEEDD", page)
        self.assertIn("background: #0A0B0C", page)
        self.assert_pairs(page, 1, "#EEEEDD", "#0A0B0C")

    def assert_pairs(self, page, marks, light, dark):
        grids = page.split('<p class="caption">')[1:]
        self.assertEqual(len(grids), 4 * marks)
        want = [(64, "light", light), (32, "light", light), (64, "dark", dark), (32, "dark", dark)]
        for i, g in enumerate(grids):
            size, tone, bg = want[i % 4]
            self.assertTrue(g.startswith(f"{size} px on {tone}</p>"), g[:40])
            self.assertIn(f"background: {bg};", g)
            widths = set(re.findall(r'<img [^>]*width="(\d+)" height="(\d+)"', g))
            self.assertEqual(widths, {(str(size), str(size))})

    def test_png_and_svg(self):
        self.ref("a.svg")
        (self.refs / "b.png").write_bytes(PNG)
        (self.refs / "c.pdf").write_text("x", encoding="utf-8")
        page, info, warnings = self.build()
        self.assertEqual(info["neighbours"], 2)
        self.assertIn("b.png", page)
        self.assertNotIn("c.pdf", page)
        self.assertEqual(len(warnings), 1)
        self.assertIn("c.pdf", warnings[0])

    def test_notes_files_are_silent(self):
        self.ref("a.svg")
        (self.refs / "neighbours.md").write_text("notes", encoding="utf-8")
        self.sketch("c.svg")
        (self.round / "conventions" / "notes.txt").write_text("n", encoding="utf-8")
        (self.round / "conventions" / "x.pdf").write_text("n", encoding="utf-8")
        _, info, warnings = self.build()
        self.assertEqual(info["neighbours"], 2)
        self.assertEqual(len(warnings), 1)
        self.assertIn("x.pdf", warnings[0])

    def test_mark_path_forms(self):
        self.ref("a.svg")
        rel = f"work/{ROUND}/mark.svg"
        self.build([rel])
        self.build([f"brand/{rel}"])
        code, out = run_cli("neighbours", ROUND, "--mark", f"brand/{rel}", cwd=self.root)
        self.assertEqual((code, out["ok"]), (0, True))
        outside = self.root / "x.svg"
        outside.write_text(SVG, encoding="utf-8")
        (self.ws / "records" / "m.svg").write_text(SVG, encoding="utf-8")
        for bad in ("../x.svg", "x.svg", str(outside), "records/m.svg", "brand/records/m.svg"):
            with self.assertRaises(UserError, msg=bad) as cm:
                self.build([bad])
            self.assertIn(f"a mark must be a file in work/{ROUND}/ or kit/logo/", str(cm.exception))
            self.assertIn(f"such as work/{ROUND}/a.svg", str(cm.exception))
        with self.assertRaises(UserError) as cm:
            self.build([f"work/{ROUND}/missing.svg"])
        self.assertIn("mark file not found", str(cm.exception))

    def test_mark_kinds(self):
        self.ref("a.svg")
        (self.round / "m.png").write_bytes(PNG)
        (self.round / "UP.SVG").write_text(SVG, encoding="utf-8")
        (self.round / "dir.svg").mkdir()
        (self.round / "t.txt").write_text("x", encoding="utf-8")
        page, _, _ = self.build([f"work/{ROUND}/m.png"])
        self.assertIn('alt="m.png"', page)
        page, _, _ = self.build([f"work/{ROUND}/UP.SVG"])
        self.assertIn('alt="UP.SVG"', page)
        for bad, text in ((f"work/{ROUND}/dir.svg", "not found"), (f"work/{ROUND}/t.txt", "SVG or PNG")):
            with self.assertRaises(UserError) as cm:
                self.build([bad])
            self.assertIn(text, str(cm.exception))

    def test_multiple_marks(self):
        self.ref("a.svg")
        (self.round / "m2.svg").write_text(SVG, encoding="utf-8")
        page, _, _ = self.build([f"work/{ROUND}/mark.svg", f"work/{ROUND}/m2.svg"])
        self.assertEqual(page.count("<section>"), 2)
        self.assert_pairs(page, 2, "#FFFFFF", "#111111")
        self.assertLess(page.index("<h2>mark.svg"), page.index("<h2>m2.svg"))

    def test_upper_case_and_same_name(self):
        self.ref("a.svg")
        (self.refs / "B.PNG").write_bytes(PNG)
        self.sketch("a.svg")
        page, info, warnings = self.build()
        self.assertEqual((info["neighbours"], warnings), (3, []))
        self.assertIn("B.PNG", page)
        grid = page.split('<div class="grid"')[1]
        spans = re.findall(r"<span>([^<]*)</span>", grid)
        self.assertEqual(spans.count("a.svg"), 1)
        self.assertEqual(spans.count("a.svg (sketch)"), 1)
        hrefs = re.findall(r'<img src="([^"]*)"', grid)
        self.assertEqual(len(set(hrefs)), 4)

    def shared(self, name, text=SVG):
        d = self.refs / "sketches"
        d.mkdir(exist_ok=True)
        (d / name).write_text(text, encoding="utf-8")

    def test_shared_sketches(self):
        self.shared("s.svg")
        (self.refs / "sketches" / "notes.md").write_text("where they came from", encoding="utf-8")
        page, info, warnings = self.build()
        self.assertEqual((info, warnings), ({"neighbours": 1, "sources": ["sketches"]}, []))
        self.assertIn("s.svg (sketch)", page)
        self.assertIn("../../records/references/sketches/s.svg", page)

    def test_round_sketch_wins_over_shared(self):
        self.shared("c.svg")
        self.shared("d.svg")
        self.sketch("c.svg")
        page, info, warnings = self.build()
        self.assertEqual((info["neighbours"], warnings), (2, []))
        grid = page.split('<div class="grid"')[1]
        self.assertEqual(re.findall(r"<span>([^<]*)</span>", grid).count("c.svg (sketch)"), 1)
        self.assertIn(f"conventions/c.svg", grid)
        self.assertNotIn("sketches/c.svg", grid)
        self.assertIn("sketches/d.svg", grid)

    def test_lint_ignores_shared_sketches(self):
        plain = '<svg xmlns="http://www.w3.org/2000/svg"><circle r="4"/></svg>'
        self.shared("s.svg", plain)
        (self.ws / "kit" / "logo").mkdir(parents=True, exist_ok=True)
        (self.ws / "kit" / "logo" / "s.svg").write_text(plain, encoding="utf-8")
        self.assertEqual(lint.lint_workspace(self.ws), [])
        self.ref("a.svg", plain)
        self.assertEqual(len(lint.lint_workspace(self.ws)), 1)

    def test_deterministic(self):
        self.ref("a.svg")
        first, _, _ = self.build()
        second, _, _ = self.build()
        self.assertEqual(first, second)
        self.assertNotIn("<script", first)

    def test_board_links(self):
        self.ref("a.svg")
        data = {"id": ROUND, "gate": "logo", "question": "Which mark?",
                "options": [{"id": "A", "label": "Mark", "images": []}]}
        (self.round / "round.json").write_text(json.dumps(data), encoding="utf-8")
        (self.round / "critique.md").write_text("Verdict: ready\n", encoding="utf-8")
        path, _ = build_board(self.ws, ROUND)
        self.assertNotIn("neighbours.html", path.read_text(encoding="utf-8"))
        self.build()
        path, _ = build_board(self.ws, ROUND)
        self.assertIn(f'href="../work/{ROUND}/neighbours.html"', path.read_text(encoding="utf-8"))

    def test_lint_copied_reference(self):
        plain = '<svg xmlns="http://www.w3.org/2000/svg"><circle r="4"/></svg>'
        self.ref("a.svg", plain)
        self.assertEqual(lint.lint_workspace(self.ws), [])
        (self.ws / "kit" / "logo").mkdir(parents=True, exist_ok=True)
        (self.ws / "kit" / "logo" / "own.svg").write_text(plain.replace("4", "5"), encoding="utf-8")
        self.assertEqual(lint.lint_workspace(self.ws), [])
        (self.ws / "kit" / "copy.svg").write_text(plain, encoding="utf-8")
        self.assertEqual(lint.lint_workspace(self.ws), [
            "kit/copy.svg is a copy of records/references/a.svg; "
            "reference files are for comparison only"])

    def test_lint_ignores_empty_files(self):
        (self.refs / "empty.txt").write_bytes(b"")
        (self.ws / "kit").mkdir(exist_ok=True)
        (self.ws / "kit" / ".gitkeep").write_bytes(b"")
        self.assertEqual(lint.lint_workspace(self.ws), [])

    def test_cli_contract(self):
        code, out = run_cli("neighbours", ROUND, "--mark", f"work/{ROUND}/mark.svg", cwd=self.root)
        self.assertEqual((code, out["ok"]), (1, False))
        self.assertIn("no neighbours", out["error"])
        self.ref("a.svg")
        self.sketch("c.svg")
        code, out = run_cli("neighbours", ROUND, "--mark", f"work/{ROUND}/mark.svg", cwd=self.root)
        self.assertEqual((code, out["ok"]), (0, True))
        self.assertEqual(out["page"], f"work/{ROUND}/neighbours.html")
        self.assertEqual(out["neighbours"], 2)
        self.assertEqual(out["sources"], ["client", "sketches"])
        self.assertEqual(out["warnings"], [])
        code, out = run_cli("neighbours", ROUND, "--mark", "../x.svg", cwd=self.root)
        self.assertEqual((code, out["ok"]), (1, False))
        code, out = run_cli("neighbours", ROUND, cwd=self.root)
        self.assertEqual((code, out["ok"]), (1, False))

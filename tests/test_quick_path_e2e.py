"""The quick-path guide as code: every step of quick-path.md, in order, on a bilingual project."""
import json
import re
import shutil
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from tests.helpers import ROOT, run_cli, temp_dir
from vistelier.state import load_state

FIX = ROOT / "tests" / "fixtures"
RSVG = shutil.which("rsvg-convert")
SVG_NS = "{http://www.w3.org/2000/svg}"
SAID = "quick path: test"
FIXTURE_COLOURS = {"#2255AA": "primary", "#113366": "primary", "#FFFFFF": "surface",
                   "#AABBEE": "accent", "#EEF3FF": "surface"}


class QuickPathEndToEnd(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        shutil.copytree(FIX / "projects" / "bilingual", self.root, dirs_exist_ok=True)
        self.ws = self.root / "brand"

    def vst(self, *args, expect_exit=0):
        code, out = run_cli(*args, cwd=self.root)
        self.assertEqual(code, expect_exit, (args, out))
        self.assertTrue(out["ok"], (args, out))
        return out

    def write_round(self, rid, options, gate):
        d = self.ws / "work" / rid
        d.mkdir(parents=True, exist_ok=True)
        for name in {o["svg"] for o in options}:
            shutil.copy(FIX / "brand-kit" / name, d / name)
        data = {"id": rid, "gate": gate, "question": "Which one?", "options": options}
        (d / "round.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return d

    def test_bilingual_quick_path(self):
        out = self.vst("start")
        self.assertEqual(out["mode"], "quick")
        self.assertTrue(out["step"] == "discovery")

        self.vst("decide", "--gate", "taste", "--chosen", "quick path",
                 "--why", "the short route", "--said", SAID)
        (self.ws / "records").mkdir(exist_ok=True)
        (self.ws / "records" / "brief.md").write_text("# Brief\n\nExample Project.\n", encoding="utf-8")
        self.vst("step", "brief", "--question", "Is this right?")
        self.vst("decide", "--gate", "brief", "--chosen", "brief v1",
                 "--why", "confirmed", "--said", SAID)

        # Decision 2: fonts are asked for (size, source, licence) before any lockup
        found = self.vst("fonts", "find", "--script", "arabic", "--genre", "sans")
        self.assertTrue(all(f["bytes"] > 0 for f in found["families"]))
        code, refused = run_cli("fonts", "fetch", "cairo", cwd=self.root)
        self.assertEqual((code, refused["ok"]), (1, False))
        self.assertIn("Ask the client first: Cairo,", refused["error"])
        self.assertFalse((self.ws / "kit" / "type" / "cairo").exists())
        # stand-in for `fonts fetch SLUG --yes` after the client's yes (no network in tests)
        (self.ws / "kit" / "type").mkdir(parents=True, exist_ok=True)
        for f in ("ExampleSans-Regular.ttf", "ExampleSans-Bold.ttf", "OFL.txt"):
            shutil.copy(FIX / "fonts" / f, self.ws / "kit" / "type" / f)

        # the directions round: round.json first, then the loop
        self.vst("step", "directions", "--question", "Which one feels most like you?",
                 "--round", "directions-r01")
        d = self.write_round("directions-r01", [
            {"id": "A", "label": "Sturdy", "images": [], "svg": "mark.svg"},
            {"id": "B", "label": "مشروع تجريبي", "images": [], "svg": "lockup-ar.svg"},
            {"id": "C", "label": "Spark", "images": [], "svg": "lockup.svg"}], "directions")
        sheet = self.vst("sheet", "directions-r01")
        self.assertTrue((d / "sheet.html").is_file())
        self.assertEqual(sheet.get("warnings", []), [])
        qa = self.vst("qa", "--no-text", *[f"brand/work/directions-r01/{n}" for n in
                      ("mark.svg", "lockup-ar.svg", "lockup.svg")])
        self.assertEqual([f for f, p in qa["results"].items() if p], [], qa)
        self.vst("lint")
        board = self.vst("board", "--round", "directions-r01")
        self.assertTrue(any("critique" in w for w in board.get("warnings", [])), board)
        html = (self.ws / "board" / "index.html").read_text(encoding="utf-8")
        self.assertIn('dir="rtl" lang="ar"', html)
        self.assertIn("مشروع تجريبي", html)

        (d / "critique.md").write_text("Verdict: fix\n\nThe ring blurs at 16 px.\n", encoding="utf-8")
        board = self.vst("board", "--round", "directions-r01")
        self.assertTrue(any("not ready" in w for w in board["warnings"]), board)
        (d / "critique.md").write_text("Verdict: ready\n\nClear at 16 px.\n", encoding="utf-8")
        board = self.vst("board", "--round", "directions-r01")
        self.assertEqual(board.get("warnings", []), [])
        self.assertEqual(self.vst("status").get("rounds_missing_critique", []), [])

        self.vst("decide", "--gate", "directions", "--chosen", "Sturdy",
                 "--shown", "Sturdy,Open,Spark", "--why", "plain", "--said", SAID,
                 "--rejected-json", '[{"option": "Open", "why": "too light"}]')
        self.vst("decide", "--gate", "logo", "--chosen", "Sturdy", "--shown", "Sturdy",
                 "--why", "checked at 16 px", "--said", SAID)

        # Decision 3: colours, font roles, logo variants (with the Arabic lockup), draft tokens
        self.vst("palette", "--mood", "calm", "--write")
        brand_path = self.ws / "brand.json"
        brand = json.loads(brand_path.read_text(encoding="utf-8"))
        brand["identity"]["name"] = "Example Project"
        brand["identity"]["spelling"] = "مشروع تجريبي"  # the confirmed Arabic spelling
        brand["typography"]["families"] = [{
            "family": "Example Sans", "role": "display", "licence": "SIL OFL 1.1",
            "weights": [400, 700],
            "files": ["kit/type/ExampleSans-Regular.ttf", "kit/type/ExampleSans-Bold.ttf"]}]
        logo = self.ws / "kit" / "logo"
        logo.mkdir(parents=True, exist_ok=True)
        variants = {}
        for name in ("mark", "lockup", "lockup-inverse", "lockup-ar"):
            svg = (FIX / "brand-kit" / f"{name}.svg").read_text(encoding="utf-8")
            # the logo's fills come from the palette
            svg = re.sub("|".join(FIXTURE_COLOURS), lambda m: brand["colors"][
                FIXTURE_COLOURS[m.group(0).upper()]]["hex"], svg, flags=re.I)
            (logo / f"{name}.svg").write_text(svg, encoding="utf-8")
            variants[name] = {"svg": f"kit/logo/{name}.svg"}
        brand["logo"] = {"variants": variants, "clear_space": "Half the mark's height",
                         "min_size_px": 16}
        brand_path.write_text(json.dumps(brand, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        self.vst("tokens")
        self.assertTrue(list((self.ws / "kit" / "tokens").glob("tokens.*")))

        # the kit round: a draft export into the round folder, the brand sheet, the loop
        self.vst("step", "system", "--question", "Do you approve this kit?",
                 "--round", "system-r01")
        d2 = self.ws / "work" / "system-r01"
        if RSVG:
            draft = self.vst("export", "launch", "--draft")
            self.assertTrue(draft["draft"])
            self.assertEqual(draft.get("problems", []), [])
            self.assertTrue(any("Arabic" in n for n in draft["notes"]))
            self.assertFalse((self.ws / "deliveries" / "launch").exists())
            self.assertTrue(all(f.startswith("work/system-r01/launch/") for f in draft["files"]))
            preview = ET.parse(d2 / "launch" / "src" / "link-preview.svg").getroot()
            self.assertEqual(len(preview.findall(SVG_NS + "svg")), 2)  # Latin and Arabic lockups
            option = {"id": "A", "label": "Kit", "svg": "launch/favicon.svg",
                      "images": ["launch/link-preview.png", "launch/app-icon-1024.png"]}
            files = [f"brand/work/system-r01/launch/{n}" for n in
                     ("link-preview.png", "app-icon-1024.png", "favicon.ico")]
            qa = self.vst("qa", *files)
            self.assertEqual([f for f, p in qa["results"].items() if p], [], qa)
        else:
            d2.mkdir(parents=True, exist_ok=True)
            shutil.copy(logo / "lockup.svg", d2 / "lockup.svg")
            option = {"id": "A", "label": "Kit", "svg": "lockup.svg", "images": ["lockup.svg"]}
        brand_sheet = self.vst("sheet", "system-r01", "--brand")
        self.assertEqual(brand_sheet["warnings"], [])
        page = (d2 / "brand-sheet.html").read_text(encoding="utf-8")
        self.assertIn("../../kit/logo/lockup-ar.svg", page)
        self.assertIn('class="specimen"', page)
        (d2 / "round.json").write_text(json.dumps({
            "id": "system-r01", "gate": "system", "question": "Do you approve this kit?",
            "options": [option]}), encoding="utf-8")
        self.assertEqual(self.vst("sheet", "system-r01")["warnings"], [])
        self.vst("lint")
        (d2 / "critique.md").write_text("Verdict: ready\n", encoding="utf-8")
        board = self.vst("board")
        self.assertEqual(board["warnings"], [])
        html = (self.ws / "board" / "index.html").read_text(encoding="utf-8")
        self.assertIn("brand-sheet.html", html)
        self.assertEqual(load_state(self.ws).get("locks", {}), {})  # nothing locked before yes

        # the client says yes: approval checks, locks, the real export, gates
        self.vst("tokens", "--approved")
        for f in sorted((self.ws / "kit" / "tokens").iterdir()):
            self.assertGreater(f.stat().st_size, 0, f.name)
        for part in ("colors", "logo", "typography"):
            self.vst("lock", part, "--note", f"client approved the kit: {SAID}")
        if RSVG:
            out = self.vst("export", "launch")
            self.assertFalse(out["draft"])
            self.assertEqual(out.get("problems", []), [])
            for f in out["files"]:
                self.assertGreater((self.ws / f).stat().st_size, 0, f)
            self.assertTrue((self.ws / "deliveries" / "launch" / "favicon.ico").is_file())
            # from the project root, qa paths start with the workspace folder
            top = sorted("brand/" + f for f in out["files"] if "/src/" not in f)
            pngs = [f for f in top if f.endswith((".png", ".ico"))]
            self.assertTrue(pngs)
            qa = self.vst("qa", *pngs)
            self.assertEqual([f for f, p in qa["results"].items() if p], [], qa)
            svgs = [f for f in top if f.endswith(".svg")]
        else:
            svgs = sorted(f"brand/kit/logo/{n}.svg" for n in variants)
        self.assertTrue(svgs)
        qa = self.vst("qa", "--no-text", *svgs)
        self.assertEqual([f for f, p in qa["results"].items() if p], [], qa)
        self.vst("lint")
        self.vst("decide", "--gate", "system", "--chosen", "kit approved",
                 "--why", "client approved", "--said", SAID)
        self.vst("decide", "--gate", "packages", "--chosen", "launch-essentials",
                 "--why", "quick path ends here", "--said", SAID)
        self.vst("check")
        self.vst("step", "handover", "--question", "Anything missing before we finish?")
        status = self.vst("status")
        self.assertEqual(status["step"], "handover")
        for gate in ("taste", "brief", "directions", "logo", "system"):
            self.assertIn(gate, status["gates"])
        decisions = json.loads((self.ws / "records" / "decisions.json").read_text(encoding="utf-8"))
        self.assertEqual([d["gate"] for d in decisions].count("packages"), 1)
        self.assertTrue({"colors", "logo", "typography"} <= set(load_state(self.ws)["locks"]))


if __name__ == "__main__":
    unittest.main()

"""The slow path as code: every step of journey.md, in order, on the game fixture ("you decide")."""
import json
import re
import shutil
import unittest
from pathlib import Path

from tests.helpers import ROOT, run_cli, temp_dir
from vistelier import tiles as tiles_mod
from vistelier.state import load_state

FIX = ROOT / "tests" / "fixtures"
RSVG = shutil.which("rsvg-convert")
SAID = "you decide"
FIXTURE_COLOURS = {"#2255AA": "primary", "#113366": "primary", "#FFFFFF": "surface",
                   "#AABBEE": "accent", "#EEF3FF": "surface"}
SKETCH = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
          '<{shape} fill="#444444"/></svg>')
SHAPES = {"square": 'rect x="20" y="20" width="60" height="60"',
          "disc": 'circle cx="50" cy="50" r="30"',
          "bar": 'rect x="15" y="40" width="70" height="20"'}


class FullPathEndToEnd(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        shutil.copytree(FIX / "projects" / "game", self.root, dirs_exist_ok=True)
        self.ws = self.root / "brand"

    def vst(self, *args, expect_exit=0):
        code, out = run_cli(*args, cwd=self.root)
        self.assertEqual(code, expect_exit, (args, out))
        self.assertTrue(out["ok"], (args, out))
        return out

    def decide(self, gate, chosen, why, **extra):
        args = ["decide", "--gate", gate, "--chosen", chosen, "--why", why, "--said", SAID]
        for flag, value in extra.items():
            args += [f"--{flag}", value]
        return self.vst(*args)

    def marks_round(self, rid, gate, names):
        d = self.ws / "work" / rid
        d.mkdir(parents=True, exist_ok=True)
        options = []
        for letter, name in zip("ABC", names):
            shutil.copy(FIX / "brand-kit" / f"{name}.svg", d / f"{letter.lower()}.svg")
            options.append({"id": letter, "label": name, "images": [],
                            "svg": f"{letter.lower()}.svg"})
        (d / "round.json").write_text(json.dumps(
            {"id": rid, "gate": gate, "question": "Which one?", "options": options}),
            encoding="utf-8")
        return d

    def test_slow_path(self):
        out = self.vst("start")
        self.assertEqual(out["mode"], "quick")
        self.vst("step", "taste", "--mode", "full", "--round", "taste-r01",
                 "--question", "Which feel right, which feel wrong?")
        self.assertEqual(self.vst("status")["mode"], "full")

        # taste: tiles, the board link, the reaction, the record
        tiles = self.vst("tiles", "taste-r01")
        t = self.ws / "work" / "taste-r01"
        self.assertTrue((t / "taste.html").is_file())
        self.assertTrue((t / "round.json").is_file())
        (t / "critique.md").write_text("Verdict: ready\n\nNine tiles that contrast.\n",
                                       encoding="utf-8")
        board = self.vst("board", "--round", "taste-r01")
        self.assertEqual(board.get("warnings", []), [])
        self.assertIn("taste.html", (self.ws / "board" / "index.html").read_text(encoding="utf-8"))
        taste = self.vst("taste", "taste-r01", "--right", "A,B", "--wrong", "I",
                         "--note", "calm, not loud")
        self.assertTrue((self.ws / "records" / "taste.json").is_file())
        taste_file = json.loads((self.ws / "records" / "taste.json").read_text(encoding="utf-8"))
        mapping = json.loads((t / "tiles.json").read_text(encoding="utf-8"))
        by_id = {x["id"]: x for x in tiles_mod.load_tiles()}
        right, wrong = [by_id[mapping[k]] for k in "AB"], by_id[mapping["I"]]
        want_lean = {a: sum(x["axes"][a] for x in right) - wrong["axes"][a] for a in tiles_mod.AXES}
        self.assertEqual(taste_file["lean"], want_lean)
        self.assertTrue(any(want_lean.values()), want_lean)
        traits = lambda x: {x["motif"], x["genre"], x["density"]}
        want_maybe = sorted(traits(wrong) - traits(right[0]) - traits(right[1]))
        self.assertEqual(taste_file["avoid"], [])  # one wrong tile: only "maybe"
        self.assertEqual(taste_file["maybe_avoid"], want_maybe)
        self.assertTrue(want_maybe, "the chosen tiles should leave something to avoid")
        self.assertEqual(taste["taste"]["right"], taste_file["right"])
        self.decide("taste", "A, B", "calm and plain", shown="A,B,C,D,E,F,G,H,I")

        # brief
        (self.ws / "records" / "brief.md").write_text(
            "# Brief\n\nExample Project is an offline puzzle game. Calm, plain.\n", encoding="utf-8")
        self.vst("step", "brief", "--question", "Is this right?")
        self.decide("brief", "brief v1", "matches the taste record")

        # directions: three marks, convention sketches, the neighbour page
        self.vst("step", "directions", "--question", "Which route?", "--round", "directions-r01")
        d = self.marks_round("directions-r01", "directions", ["mark", "lockup", "lockup-inverse"])
        conv = d / "conventions"
        conv.mkdir()
        for name, shape in SHAPES.items():
            (conv / f"{name}.svg").write_text(SKETCH.format(shape=shape), encoding="utf-8")
        (conv / "notes.md").write_text(
            "- square: a plain square badge\n- disc: a round badge\n- bar: a flat bar\n",
            encoding="utf-8")
        near = self.vst("neighbours", "directions-r01", "--mark", "work/directions-r01/a.svg",
                        "--mark", "work/directions-r01/b.svg")
        self.assertEqual(near.get("warnings", []), [])
        self.assertTrue((d / "neighbours.html").is_file())
        (d / "critique.md").write_text("Verdict: ready\n\nStands apart from the sketches.\n",
                                       encoding="utf-8")
        board = self.vst("board", "--round", "directions-r01")
        self.assertEqual(board.get("warnings", []), [])
        self.assertIn("neighbours.html",
                      (self.ws / "board" / "index.html").read_text(encoding="utf-8"))
        self.decide("directions", "A", "plain", shown="A,B,C")

        # logo round
        self.vst("step", "logo", "--question", "Which mark?", "--round", "logo-r01")
        l = self.marks_round("logo-r01", "logo", ["mark"])
        (l / "critique.md").write_text("Verdict: ready\n", encoding="utf-8")
        self.vst("board", "--round", "logo-r01")
        self.decide("logo", "A", "clear at 16 px", shown="A")

        # system: palette, fonts, logo variants, voice
        self.vst("step", "system", "--question", "Do you approve the system?",
                 "--round", "system-r01")
        self.vst("palette", "--mood", "calm", "--write")
        fonts = self.ws / "kit" / "type" / "example-sans"  # where vst.py fonts fetch lays them out
        fonts.mkdir(parents=True, exist_ok=True)
        for f in ("ExampleSans-Regular.ttf", "ExampleSans-Bold.ttf", "OFL.txt"):
            shutil.copy(FIX / "fonts" / f, fonts / f)
        brand_path = self.ws / "brand.json"
        brand = json.loads(brand_path.read_text(encoding="utf-8"))
        brand["identity"]["name"] = "Example Project"
        brand["typography"]["families"] = [{
            "family": "Example Sans", "role": "display", "licence": "SIL OFL 1.1",
            "weights": [400, 700],
            "files": ["kit/type/example-sans/ExampleSans-Regular.ttf",
                      "kit/type/example-sans/ExampleSans-Bold.ttf"]}]
        logo = self.ws / "kit" / "logo"
        logo.mkdir(parents=True, exist_ok=True)
        variants = {}
        for name in ("mark", "lockup", "lockup-inverse"):
            svg = (FIX / "brand-kit" / f"{name}.svg").read_text(encoding="utf-8")
            svg = re.sub("|".join(FIXTURE_COLOURS), lambda m: brand["colors"][
                FIXTURE_COLOURS[m.group(0).upper()]]["hex"], svg, flags=re.I)
            (logo / f"{name}.svg").write_text(svg, encoding="utf-8")
            variants[name] = {"svg": f"kit/logo/{name}.svg"}
        brand["logo"] = {"variants": variants, "clear_space": "Half the mark's height",
                         "min_size_px": 16}
        brand["voice"] = {"tone": ["calm", "plain"], "use": ["Say what it does"],
                          "avoid": ["Exclamation marks"]}
        brand_path.write_text(json.dumps(brand, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        self.vst("tokens")

        # the draft guidelines come before the yes, and nothing is locked yet
        draft = self.vst("guidelines", "--draft", "--round", "system-r01")
        self.assertTrue(draft["draft"])
        self.assertTrue((self.ws / "work" / "system-r01" / "guidelines" / "index.html").is_file())
        self.assertEqual(load_state(self.ws).get("locks", {}), {})
        self.vst("lint")

        # the yes: approval checks, locks, gate
        self.vst("tokens", "--approved")
        for part in ("logo", "colors", "typography"):
            self.vst("lock", part, "--note", f"approved: {SAID}")
        self.decide("system", "kit approved", "approved")

        # final guidelines, then the launch kit they show
        if RSVG:
            launch = self.vst("export", "launch")
            self.assertEqual(launch.get("problems", []), [])
        else:
            print("rsvg-convert is not installed: the launch export part of this test was skipped")
        self.vst("lint")
        final = self.vst("guidelines")
        self.assertFalse(final["draft"])
        page = (self.ws / "kit" / "guidelines" / "index.html").read_text(encoding="utf-8")
        self.assertIn('@font-face { font-family: "Example Sans"', page)
        self.assertEqual([w for w in final["warnings"] if "font" in w], [])

        status = self.vst("status")
        for gate in ("taste", "brief", "directions", "logo", "system"):
            self.assertIn(gate, status["gates"])
        self.vst("check")
        self.vst("lint")



if __name__ == "__main__":
    unittest.main()

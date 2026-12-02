import json
import re
import unittest
from pathlib import Path

from tests.helpers import run_cli, temp_dir
from vistelier import tiles
from vistelier.board import build_board
from vistelier.cli_util import UserError
from vistelier.workspace import init_workspace

AXES = ("calm_loud", "geometric_organic", "warm_cool", "classic_technical")
GENRES = {"display", "kufi", "mono", "naskh", "ruqaa", "sans", "script", "serif"}
MOTIFS = {"circles", "grid", "blobs", "stripes", "shards", "arches"}
DENSITIES = {"sparse", "medium", "dense"}
HEX = re.compile(r"#[0-9A-Fa-f]{6}\Z")
ROUND = "taste-r01"


def covers_axes(chosen):
    return all({-1, 1} <= {t["axes"][a] for t in chosen} for a in AXES)


class CatalogueTests(unittest.TestCase):
    def test_catalogue_valid(self):
        data = tiles.load_tiles()
        self.assertEqual(len(data), 12)
        ids = [t["id"] for t in data]
        self.assertEqual(ids, [f"t{i:02d}" for i in range(1, 13)])
        for t in data:
            self.assertEqual(set(t), {"id", "name", "axes", "colors", "genre", "motif", "density"})
            self.assertIsInstance(t["name"], str)
            self.assertTrue(t["name"])
            self.assertEqual(set(t["axes"]), set(AXES))
            for v in t["axes"].values():
                self.assertIn(v, (-1, 0, 1))
                self.assertNotIsInstance(v, bool)
            self.assertTrue(3 <= len(t["colors"]) <= 5)
            for c in t["colors"]:
                self.assertRegex(c, HEX)
            self.assertIn(t["genre"], GENRES)
            self.assertIn(t["motif"], MOTIFS)
            self.assertIn(t["density"], DENSITIES)
        for axis in AXES:
            scores = [t["axes"][axis] for t in data]
            self.assertGreaterEqual(scores.count(-1), 2, axis)
            self.assertGreaterEqual(scores.count(1), 2, axis)

    def test_choose_covers_axes(self):
        data = tiles.load_tiles()
        for count in range(6, 10):
            chosen = tiles.choose(data, count)
            self.assertEqual(len(chosen), count)
            self.assertEqual(len({t["id"] for t in chosen}), count)
            self.assertTrue(covers_axes(chosen))
            self.assertEqual([t["id"] for t in chosen], sorted(t["id"] for t in chosen))
            self.assertEqual(chosen, tiles.choose(data, count))

    def test_axis_convention_note(self):
        raw = json.loads(tiles.CATALOGUE.read_text(encoding="utf-8"))
        note = raw["axes"]
        self.assertEqual(set(note), set(AXES))
        for axis, text in note.items():
            low, high = axis.split("_")
            self.assertEqual(text, f"-1 means {low}, +1 means {high}")
        for t in raw["tiles"]:
            self.assertEqual(set(t["axes"]), set(note))

    def test_choose_varies(self):
        data = tiles.load_tiles()
        nine = tiles.choose(data, 9)
        self.assertGreaterEqual(len({t["motif"] for t in nine}), 5)
        self.assertGreaterEqual(len({t["genre"] for t in nine}), 4)
        seen = {t["id"] for n in range(6, 10) for t in tiles.choose(data, n)}
        self.assertTrue(seen & {"t10", "t11", "t12"})
        self.assertNotEqual([t["id"] for t in nine], [f"t{i:02d}" for i in range(1, 10)])

    def test_choose_fills_gaps_first(self):
        # the first tiles in id order cover nothing new; choose must still reach both ends
        flat = {a: 0 for a in AXES}
        same = {"motif": "grid", "genre": "sans", "density": "medium"}
        data = [{"id": f"t{i:02d}", "axes": dict(flat), **same} for i in range(1, 7)]
        data.append({"id": "t07", "axes": {a: -1 for a in AXES}, **same})
        data.append({"id": "t08", "axes": {a: 1 for a in AXES}, **same})
        chosen = tiles.choose(data, 6)
        self.assertEqual([t["id"] for t in chosen], ["t01", "t02", "t03", "t04", "t07", "t08"])


class TilesTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.ws = init_workspace(self.root)
        self.dir = self.ws / "work" / ROUND

    def test_count_out_of_range(self):
        for count in (5, 10):
            with self.assertRaises(UserError):
                tiles.build_tiles(self.ws, ROUND, count)
        self.assertFalse((self.dir / "taste.html").exists())

    def test_page_written(self):
        path, warnings = tiles.build_tiles(self.ws, ROUND)
        self.assertEqual(warnings, [])
        self.assertEqual(path, self.dir / "taste.html")
        page = path.read_text(encoding="utf-8")
        mapping_text = (self.dir / "tiles.json").read_text(encoding="utf-8")
        mapping = json.loads(mapping_text)
        self.assertEqual(sorted(mapping), list("ABCDEFGHI"))
        self.assertEqual(mapping_text, json.dumps(mapping, sort_keys=True, indent=2) + "\n")
        by_id = {t["id"]: t for t in tiles.load_tiles()}
        for letter, tid in mapping.items():
            self.assertIn(f">{letter}<", page)
            self.assertIn(by_id[tid]["name"], page)
        self.assertIn("Headline", page)
        self.assertNotIn("<script", page)
        self.assertEqual(page.count("<svg"), 9)
        first = (page, mapping_text)
        tiles.build_tiles(self.ws, ROUND)
        again = ((self.dir / "taste.html").read_text(encoding="utf-8"),
                 (self.dir / "tiles.json").read_text(encoding="utf-8"))
        self.assertEqual(first, again)

    def test_bad_round_refused(self):
        with self.assertRaises(UserError):
            tiles.build_tiles(self.ws, "../x")
        work = self.ws / "work"
        elsewhere = self.root / "elsewhere"
        elsewhere.mkdir()
        work.rmdir()
        work.symlink_to(elsewhere)
        with self.assertRaises(UserError):
            tiles.build_tiles(self.ws, ROUND)
        self.assertEqual(list(elsewhere.iterdir()), [])

    def _mapping(self):
        tiles.build_tiles(self.ws, ROUND)
        return json.loads((self.dir / "tiles.json").read_text(encoding="utf-8"))

    def test_record_taste(self):
        mapping = self._mapping()
        by_id = {t["id"]: t for t in tiles.load_tiles()}
        rec = tiles.record_taste(self.ws, ROUND, ["A", "C"], ["F"], "Likes it quiet")
        right = [by_id[mapping["A"]], by_id[mapping["C"]]]
        wrong = [by_id[mapping["F"]]]
        self.assertEqual(rec["round"], ROUND)
        self.assertEqual(rec["right"], [t["id"] for t in right])
        self.assertEqual(rec["wrong"], [t["id"] for t in wrong])
        self.assertEqual(rec["note"], "Likes it quiet")
        for axis in AXES:
            expected = sum(t["axes"][axis] for t in right) - sum(t["axes"][axis] for t in wrong)
            self.assertEqual(rec["lean"][axis], expected)
        right_traits = {t[k] for t in right for k in ("motif", "genre", "density")}
        wrong_traits = {t[k] for t in wrong for k in ("motif", "genre", "density")}
        # one wrong tile is weak evidence: its traits are only "maybe" avoided
        self.assertEqual(rec["avoid"], [])
        self.assertEqual(rec["maybe_avoid"], sorted(wrong_traits - right_traits))
        path = self.ws / "records" / "taste.json"
        text = path.read_text(encoding="utf-8")
        self.assertEqual(json.loads(text), rec)
        self.assertEqual(text, json.dumps(rec, sort_keys=True, indent=2) + "\n")
        # re-running overwrites the one record
        rec2 = tiles.record_taste(self.ws, ROUND, [], ["B"], None)
        self.assertIsNone(rec2["note"])
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), rec2)

    def test_avoid_needs_two_wrong_tiles(self):
        cat = tiles.load_tiles()
        traits = lambda t: {t["motif"], t["genre"], t["density"]}
        # two wrong tiles that share a trait no right tile has, plus a trait only one has
        found = None
        for r in cat:
            for i, w1 in enumerate(cat):
                for w2 in cat[i + 1:]:
                    if r in (w1, w2):
                        continue
                    shared = (traits(w1) & traits(w2)) - traits(r)
                    single = (traits(w1) ^ traits(w2)) - traits(r)
                    if shared and single:
                        found = (r, w1, w2)
                        break
                if found:
                    break
            if found:
                break
        r, w1, w2 = found
        self.dir.mkdir(parents=True)
        (self.dir / "tiles.json").write_text(json.dumps(
            {"A": r["id"], "B": w1["id"], "C": w2["id"]}), encoding="utf-8")
        rec = tiles.record_taste(self.ws, ROUND, ["A"], ["B", "C"], None)
        self.assertEqual(rec["avoid"], sorted((traits(w1) & traits(w2)) - traits(r)))
        self.assertEqual(rec["maybe_avoid"], sorted((traits(w1) ^ traits(w2)) - traits(r)))
        self.assertFalse(set(rec["avoid"]) & set(rec["maybe_avoid"]))

    def test_lowercase_letters_accepted(self):
        self._mapping()
        rec = tiles.record_taste(self.ws, ROUND, ["a", "c"], ["f"], None)
        self.assertEqual(rec, tiles.record_taste(self.ws, ROUND, ["A", "C"], ["F"], None))

    def test_taste_refuses(self):
        path = self.ws / "records" / "taste.json"
        with self.assertRaises(UserError):  # no tiles.json yet
            tiles.record_taste(self.ws, ROUND, ["A"], [], None)
        self._mapping()
        for right, wrong in ((["Z"], []), (["A"], ["A"]), ([], []), (["A", "A"], []),
                             ([], ["B", "B"]), (["a", "A"], [])):
            with self.assertRaises(UserError, msg=(right, wrong)):
                tiles.record_taste(self.ws, ROUND, right, wrong, None)
        self.assertFalse(path.exists())
        with self.assertRaises(UserError):
            tiles.record_taste(self.ws, "../x", ["A"], [], None)
        self.assertFalse(path.exists())

    def test_malformed_tiles_json(self):
        self._mapping()
        path = self.dir / "tiles.json"
        for bad in ('{"A": [1]}', '{"AB": "t01"}', '{"": "t01"}', '{"A": "t99"}', '{"A": 1}',
                    '["t01"]', '{}', '{"A": "t01", "B": "t01"}', '{"Z": "t01"}', "not json"):
            path.write_text(bad, encoding="utf-8")
            with self.assertRaises(UserError, msg=bad):
                tiles.record_taste(self.ws, ROUND, ["A"], [], None)
        path.write_text('{"A": [1]}', encoding="utf-8")
        code, out = run_cli("taste", ROUND, "--right", "A", cwd=self.root)
        self.assertEqual((code, out["ok"]), (1, False))
        self.assertIn("tiles.json", out["error"])

    def test_records_links_refused(self):
        self._mapping()
        elsewhere = self.root / "elsewhere"
        elsewhere.mkdir()
        target = elsewhere / "taste.json"
        target.write_text("keep", encoding="utf-8")
        link = self.ws / "records" / "taste.json"
        link.symlink_to(target)
        with self.assertRaises(UserError):
            tiles.record_taste(self.ws, ROUND, ["A"], [], None)
        self.assertEqual(target.read_text(encoding="utf-8"), "keep")
        link.unlink()
        records = self.ws / "records"
        moved = self.root / "moved-records"
        records.rename(moved)
        records.symlink_to(moved)
        with self.assertRaises(UserError):
            tiles.record_taste(self.ws, ROUND, ["A"], [], None)
        self.assertFalse((moved / "taste.json").exists())

    def test_cli_contract(self):
        code, out = run_cli("tiles", ROUND, "--count", "7", cwd=self.root)
        self.assertEqual((code, out["ok"]), (0, True))
        self.assertEqual(out["page"], f"work/{ROUND}/taste.html")
        self.assertEqual(sorted(out["tiles"]), list("ABCDEFG"))
        self.assertEqual(out["warnings"], [])
        code, out = run_cli("taste", ROUND, "--right", "A,C", "--wrong", "F",
                            "--note", "Too busy", cwd=self.root)
        self.assertEqual((code, out["ok"]), (0, True))
        self.assertEqual(out["taste"]["note"], "Too busy")
        self.assertEqual(len(out["taste"]["right"]), 2)
        code, out = run_cli("taste", ROUND, "--right", "H", cwd=self.root)
        self.assertEqual((code, out["ok"]), (1, False))
        self.assertIn("H", out["error"])
        code, out = run_cli("tiles", ROUND, "--count", "12", cwd=self.root)
        self.assertEqual((code, out["ok"]), (1, False))

    def test_board_links_taste(self):
        self.dir.mkdir(parents=True)
        data = {"id": ROUND, "gate": "taste", "question": "Which feel right?",
                "options": [{"id": "A", "label": "Tiles", "images": []}]}
        (self.dir / "round.json").write_text(json.dumps(data), encoding="utf-8")
        (self.dir / "critique.md").write_text("Verdict: ready\n", encoding="utf-8")
        path, _ = build_board(self.ws, ROUND)
        self.assertNotIn("taste.html", path.read_text(encoding="utf-8"))
        tiles.build_tiles(self.ws, ROUND)
        path, _ = build_board(self.ws, ROUND)
        self.assertIn(f'href="../work/{ROUND}/taste.html"', path.read_text(encoding="utf-8"))

    def test_round_file_written_for_board(self):
        tiles.build_tiles(self.ws, ROUND)
        data = json.loads((self.dir / "round.json").read_text(encoding="utf-8"))
        self.assertEqual(data["question"], "Which of these feel right, and which feel wrong?")
        self.assertEqual([o["id"] for o in data["options"]], list("ABCDEFGHI"))
        path, _ = build_board(self.ws, ROUND)
        self.assertIn(f'href="../work/{ROUND}/taste.html"', path.read_text(encoding="utf-8"))
        code, out = run_cli("board", "--round", ROUND, cwd=self.root)
        self.assertEqual((code, out["ok"]), (0, True))

    def test_round_file_never_overwritten(self):
        self.dir.mkdir(parents=True)
        mine = '{"id": "taste-r01", "options": [{"id": "A"}], "question": "Mine"}\n'
        (self.dir / "round.json").write_text(mine, encoding="utf-8")
        tiles.build_tiles(self.ws, ROUND, 6)
        self.assertEqual((self.dir / "round.json").read_text(encoding="utf-8"), mine)


if __name__ == "__main__":
    unittest.main()

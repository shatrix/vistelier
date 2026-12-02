import json
import unittest
from pathlib import Path

from tests.helpers import run_cli, temp_dir
from vistelier import palette
from vistelier.brandfile import validate_brand
from vistelier.cli_util import UserError
from vistelier.color import contrast_ratio
from vistelier.workspace import init_workspace

ROLES = {"background", "surface", "text", "muted", "primary", "on-primary",
         "accent", "success", "error"}
EXPECTED_PAIRS = [
    ("text", "background", 4.5), ("text", "surface", 4.5),
    ("muted", "background", 4.5), ("muted", "surface", 4.5),
    ("on-primary", "primary", 4.5), ("primary", "background", 3),
    ("accent", "background", 3), ("success", "background", 3),
    ("error", "background", 3),
]
FROM = ("#000000", "#FFFFFF", "#777777", "#FF0000", "#00FF00", "#0000FF", "#FFFF00")


class PaletteMathTests(unittest.TestCase):
    def check(self, result):
        self.assertEqual([(p["fg"], p["bg"], p["min"]) for p in result["contrast_pairs"]],
                         EXPECTED_PAIRS)
        for name in ("light", "dark"):
            colors = result[name]
            self.assertEqual(set(colors), ROLES)
            for pair in result["contrast_pairs"]:
                ratio = contrast_ratio(colors[pair["fg"]], colors[pair["bg"]])
                self.assertGreaterEqual(ratio, pair["min"], (name, pair, colors))
        for name in ("light", "dark"):
            for fg, bg, need in EXPECTED_PAIRS:
                self.assertGreaterEqual(contrast_ratio(result[name][fg], result[name][bg]),
                                        need, (name, fg, bg))

    def test_moods_constant(self):
        self.assertEqual(palette.MOODS, ("calm", "bold", "warm", "fresh", "serious",
                                         "playful", "natural", "luxurious"))

    def test_every_mood_meets_contrast(self):
        for mood in palette.MOODS:
            with self.subTest(mood=mood):
                self.check(palette.make_palette(mood=mood))

    def test_from_values_meet_contrast(self):
        for hx in FROM:
            with self.subTest(hex=hx):
                self.check(palette.make_palette(from_hex=hx))

    def test_from_sweep(self):
        from vistelier.palette import to_hex
        levels = ((0.3, 0.05), (0.6, 0.15), (0.9, 0.1))
        for i in range(24):
            for lightness, chroma in levels:
                hx = to_hex(lightness, chroma, i * 15.0)
                with self.subTest(hex=hx):
                    self.check(palette.make_palette(from_hex=hx))

    def test_deterministic(self):
        self.assertEqual(palette.make_palette(mood="warm"), palette.make_palette(mood="warm"))
        self.assertEqual(palette.make_palette(from_hex="#123456"),
                         palette.make_palette(from_hex="#123456"))

    def test_neutral_colour(self):
        from vistelier.palette import _hex_to_oklch
        navy, coral = "#1B2A4A", "#FF6F61"
        plain = palette.make_palette(from_hex=coral)
        result = palette.make_palette(from_hex=coral, neutral_hex=navy)
        self.check(result)
        navy_hue = _hex_to_oklch(navy)[2]
        neutral = ("background", "surface", "text", "muted")
        for name in ("light", "dark"):
            for role in neutral:
                hue = _hex_to_oklch(result[name][role])[2]
                gap = abs((hue - navy_hue + 180) % 360 - 180)
                self.assertLess(gap, 20, (name, role, result[name][role], hue, navy_hue))
            for role in ("primary", "accent", "success", "error"):
                self.assertEqual(result[name][role], plain[name][role], (name, role))
        # without a neutral, nothing changes
        self.assertEqual(palette.make_palette(from_hex=coral, neutral_hex=None), plain)
        for hx in FROM:
            with self.subTest(neutral=hx):
                self.check(palette.make_palette(from_hex=coral, neutral_hex=hx))
                self.check(palette.make_palette(mood="bold", neutral_hex=hx))
        with self.assertRaises(UserError):
            palette.make_palette(from_hex=coral, neutral_hex="navy")

    def test_bad_arguments(self):
        with self.assertRaises(UserError):
            palette.make_palette(mood="calm", from_hex="#123456")
        with self.assertRaises(UserError):
            palette.make_palette()
        with self.assertRaises(UserError):
            palette.make_palette(from_hex="blue")
        with self.assertRaises(UserError) as cm:
            palette.make_palette(mood="sad")
        for mood in palette.MOODS:
            self.assertIn(mood, str(cm.exception))


class PaletteCliTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.ws = init_workspace(self.root)
        self.brand_path = self.ws / "brand.json"

    def brand(self):
        return json.loads(self.brand_path.read_text(encoding="utf-8"))

    def test_preview_does_not_write(self):
        before = self.brand_path.read_bytes()
        code, out = run_cli("palette", "--mood", "calm", cwd=self.root)
        self.assertEqual((code, out["ok"], out["written"]), (0, True, False))
        self.assertEqual(set(out["light"]), ROLES)
        self.assertEqual(before, self.brand_path.read_bytes())

    def test_neutral_flag(self):
        code, plain = run_cli("palette", "--from", "#FF6F61", cwd=self.root)
        code2, out = run_cli("palette", "--from", "#FF6F61", "--neutral", "#1B2A4A",
                             cwd=self.root)
        self.assertEqual((code, code2), (0, 0))
        self.assertEqual(out, {**plain, **{k: out[k] for k in ("light", "dark")}})
        self.assertNotEqual(out["light"]["background"], plain["light"]["background"])
        self.assertEqual(out["light"]["primary"], plain["light"]["primary"])
        code, out = run_cli("palette", "--from", "#FF6F61", "--neutral", "x", cwd=self.root)
        self.assertEqual((code, out["ok"]), (1, False))
        self.assertIn("--neutral", out["error"])

    def test_mood_and_from_together_fail(self):
        code, out = run_cli("palette", "--mood", "calm", "--from", "#123456", cwd=self.root)
        self.assertEqual((code, out["ok"]), (1, False))

    def test_unknown_mood_lists_all(self):
        code, out = run_cli("palette", "--mood", "sad", cwd=self.root)
        self.assertEqual((code, out["ok"]), (1, False))
        for mood in palette.MOODS:
            self.assertIn(mood, out["error"])

    def test_write_is_idempotent_and_valid(self):
        data = self.brand()
        data["typography"]["families"] = [{"family": "Example Sans", "files": [],
                                           "licence": "SIL OFL 1.1", "role": "text",
                                           "weights": [400]}]
        data["identity"]["name"] = "Example Project"
        data["colors"]["brand-extra"] = {"hex": "#112233", "name": "Extra", "use": "Kept"}
        self.brand_path.write_text(json.dumps(data), encoding="utf-8")
        code, out = run_cli("palette", "--from", "#123456", "--write", cwd=self.root)
        self.assertEqual((code, out["written"]), (0, True))
        first = self.brand_path.read_bytes()
        code, _ = run_cli("palette", "--from", "#123456", "--write", cwd=self.root)
        self.assertEqual(code, 0)
        self.assertEqual(first, self.brand_path.read_bytes())
        self.assertTrue(first.endswith(b"\n"))
        brand = self.brand()
        self.assertEqual(validate_brand(brand, "approved"), [])
        self.assertIn("brand-extra", brand["colors"])
        self.assertEqual(brand["colors"]["primary"]["hex"], out["light"]["primary"])
        self.assertEqual(brand["colors"]["dark-primary"]["hex"], out["dark"]["primary"])
        self.assertEqual(len(brand["contrast_pairs"]), 9)

    def test_write_refused_when_colors_locked(self):
        code, _ = run_cli("palette", "--mood", "calm", "--write", cwd=self.root)
        self.assertEqual(code, 0)
        code, _ = run_cli("lock", "colors", "--note", "x", cwd=self.root)
        self.assertEqual(code, 0)
        before = self.brand_path.read_bytes()
        code, out = run_cli("palette", "--mood", "bold", "--write", cwd=self.root)
        self.assertEqual((code, out["ok"]), (1, False))
        self.assertEqual(before, self.brand_path.read_bytes())


if __name__ == "__main__":
    unittest.main()

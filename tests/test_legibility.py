import shutil
import unittest
from pathlib import Path

from tests.helpers import temp_dir, write_png
from vistelier import compose, legibility
from vistelier.workspace import init_workspace

RSVG = shutil.which("rsvg-convert")

# A mark beside two lines of "lettering" drawn as bars: a 100-unit line over a 10-unit line.
TWO_LINES = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 250">
  <circle cx="110" cy="125" r="100" fill="#223355"/>
  <rect x="300" y="40" width="660" height="100" fill="#223355"/>
  <rect x="300" y="180" width="400" height="10" fill="#223355"/>
</svg>
"""
ONE_LINE = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 250">
  <circle cx="110" cy="125" r="100" fill="#223355"/>
  <rect x="300" y="75" width="660" height="100" fill="#223355"/>
</svg>
"""


class DecodeTests(unittest.TestCase):
    def test_decodes_a_plain_rgb_png_as_ink(self):
        with temp_dir() as tmp:
            path = Path(tmp) / "a.png"
            write_png(path, 5, 3, (0, 0, 0))
            w, h, rows = legibility.decode_png(path.read_bytes())
        self.assertEqual((w, h), (5, 3))
        self.assertEqual(rows, [b"\xff" * 5] * 3)  # black on no alpha reads as full ink

    def test_line_heights_split_blocks_then_rows(self):
        # a 4-row block on the left; on the right two lines, 3 rows and 1 row, with a gap
        grid = ["X...................XXXXXXXX",
                "X...................XXXXXXXX",
                "X...................XXXXXXXX",
                "X...........................",
                "X...................XXXX....",
                "............................"]
        alpha = [bytes(255 if c == "X" else 0 for c in row) for row in grid]
        self.assertEqual(legibility.line_heights(28, 6, alpha), [3, 1])

    def test_a_dot_or_accent_over_a_line_is_not_a_line(self):
        # "i" dots above a word, then a small second line: the dots are marks on the word,
        # so the rows that count are the word (3) and the small line (1)
        # the right-hand dot overhangs the word by one column, as a round dot does
        grid = ["X.....................X......X",
                "X.............................",
                "X...................XXXXXXXXX.",
                "X...................XXXXXXXXXX",
                "X...................XXXXXXXXXX",
                "X.............................",
                "X...................XXXXXX...."]
        alpha = [bytes(255 if c == "X" else 0 for c in row) for row in grid]
        self.assertEqual(legibility.line_heights(30, 7, alpha), [3, 1])
        # a single-line word with a dot over it is one line, not two
        one = [row[:30] for row in grid[:5]]
        alpha = [bytes(255 if c == "X" else 0 for c in row) for row in one]
        self.assertEqual(legibility.line_heights(30, 5, alpha), [])

    def test_a_short_line_wider_than_a_quarter_still_counts(self):
        # a small eyebrow over a wide word is a real line, however short
        grid = ["X...................XXXX......",
                "X.............................",
                "X...................XXXXXXXXXX",
                "X...................XXXXXXXXXX"]
        alpha = [bytes(255 if c == "X" else 0 for c in row) for row in grid]
        self.assertEqual(legibility.line_heights(30, 4, alpha), [1, 2])


@unittest.skipUnless(RSVG, "rsvg-convert is not installed")
class MeasureTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.ws = init_workspace(Path(self._tmp.name))
        (self.ws / "kit" / "logo").mkdir(parents=True, exist_ok=True)

    def _lockup(self, text: str) -> str:
        (self.ws / "kit" / "logo" / "lockup.svg").write_text(text, encoding="utf-8")
        return "kit/logo/lockup.svg"

    def test_min_width_follows_the_smallest_line(self):
        # the 10-unit line is 10 px at 1000 px wide, so it needs 1000 px to reach 10 px
        self.assertEqual(legibility.min_width(self.ws, self._lockup(TWO_LINES)), 1000)

    def test_one_line_lockup_has_no_minimum(self):
        self.assertIsNone(legibility.min_width(self.ws, self._lockup(ONE_LINE)))

    def test_warning_names_the_sizes(self):
        rel = self._lockup(TWO_LINES)
        self.assertIsNone(legibility.lockup_warning(self.ws, rel, 1200, "the banner"))
        text = legibility.lockup_warning(self.ws, rel, 300, "the banner")
        self.assertIn("1000 px wide", text)
        self.assertIn("about 300 px", text)


class StoreLayoutTests(unittest.TestCase):
    def test_screenshot_keeps_its_shape_and_never_gets_bars(self):
        for size in ((1920, 1080), (1280, 720)):
            for shot in ((1600, 900), (1440, 900), (390, 844), (2400, 800)):
                box = compose.store_layout(*size, shot, None)
                x, y, w, h = box["shot"]
                self.assertAlmostEqual(w / h, shot[0] / shot[1], delta=0.01, msg=(size, shot))
                self.assertGreaterEqual(min(x, y), box["pad"] - 1, (size, shot))
                self.assertLessEqual(x + w, size[0] - box["pad"], (size, shot))
                self.assertLessEqual(y + h, size[1] - box["pad"], (size, shot))
                px, py, pw, ph = box["panel"]
                self.assertEqual((py, ph), (y, h), "the panel is as tall as the screenshot")
                self.assertGreaterEqual(px, x + w + box["pad"])
                self.assertEqual(px + pw, size[0] - box["pad"])
                self.assertGreaterEqual(pw, round(size[0] * 0.16) - 1, (size, shot))

    def test_panel_widens_for_the_lockup_up_to_a_quarter(self):
        plain = compose.store_layout(1920, 1080, (1600, 900), None)["panel"][2]
        wider = compose.store_layout(1920, 1080, (1600, 900), 420)["panel"][2]
        capped = compose.store_layout(1920, 1080, (1600, 900), 900)["panel"][2]
        self.assertEqual(wider, 420)
        self.assertGreater(wider, plain)
        self.assertEqual(capped, round(1920 * 0.24))


@unittest.skipUnless(RSVG, "rsvg-convert is not installed")
class KitWarningTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.ws = init_workspace(Path(self._tmp.name))
        (self.ws / "kit" / "logo").mkdir(parents=True, exist_ok=True)

    def test_kit_check_warns_about_a_small_second_line(self):
        from vistelier import kit
        for name, text in (("lockup", TWO_LINES), ("lockup-inverse", ONE_LINE),
                           ("mark", TWO_LINES)):
            (self.ws / "kit" / "logo" / f"{name}.svg").write_text(text, encoding="utf-8")
        logo = {"variants": {n: {"svg": f"kit/logo/{n}.svg"}
                             for n in ("lockup", "lockup-inverse", "mark")}}
        warnings = kit.lockup_warnings(self.ws, logo)
        self.assertEqual(len(warnings), 1, warnings)  # marks and one-line lockups are fine
        self.assertTrue(warnings[0].startswith("kit/logo/lockup.svg: its smallest line"))
        self.assertIn("about 320 px", warnings[0])

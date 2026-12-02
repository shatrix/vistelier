import copy
import json
import unittest
from pathlib import Path

from tests.helpers import ROOT, temp_dir
from vistelier.brandfile import load_brand, validate_brand
from vistelier.cli_util import UserError, read_json
from vistelier.color import contrast_ratio, normalize_hex, parse_hex

VALID = ROOT / "tests" / "fixtures" / "brand" / "valid.json"
SKELETON = ROOT / "skills" / "vistelier" / "assets" / "workspace" / "brand.json"


class ColorTests(unittest.TestCase):
    def test_black_on_white(self):
        self.assertEqual(round(contrast_ratio("#000000", "#FFFFFF"), 2), 21.0)

    def test_grey_on_white_and_symmetry(self):
        self.assertAlmostEqual(contrast_ratio("#777777", "#FFFFFF"), 4.48, delta=0.01)
        self.assertEqual(contrast_ratio("#777777", "#FFFFFF"),
                         contrast_ratio("#FFFFFF", "#777777"))

    def test_hex_forms(self):
        self.assertEqual(normalize_hex("#abc"), "#AABBCC")
        self.assertEqual(normalize_hex("#aabbcc"), "#AABBCC")
        self.assertEqual(parse_hex("#0a0B0c"), (10, 11, 12))

    def test_bad_hex(self):
        for bad in ("blue", "#12", "#12345", "#GGGGGG", "123456", "#1234567", ""):
            with self.assertRaises(ValueError, msg=bad):
                parse_hex(bad)


class BrandTests(unittest.TestCase):
    def valid(self):
        return json.loads(VALID.read_text(encoding="utf-8"))

    def test_fixture_valid_at_both_stages(self):
        self.assertEqual(validate_brand(self.valid(), "approved"), [])
        self.assertEqual(validate_brand(self.valid(), "draft"), [])

    def test_missing_accent(self):
        data = self.valid()
        del data["colors"]["accent"]
        errors = validate_brand(data, "approved")
        self.assertTrue(any("accent" in e for e in errors), errors)

    def test_low_contrast(self):
        data = self.valid()
        data["colors"]["accent"]["hex"] = "#FFD000"
        errors = validate_brand(data, "approved")
        hits = [e for e in errors if "contrast" in e]
        ratio = f"{contrast_ratio('#FFD000', '#FFFFFF'):.3f}"
        self.assertTrue(hits and ratio in hits[0], errors)
        self.assertEqual(validate_brand(data, "draft"), [])

    def test_schema_must_be_the_int_one(self):
        for bad in (True, 1.0, "1", 2, None):
            data = self.valid()
            data["schema"] = bad
            errors = validate_brand(data, "draft")
            self.assertTrue(any(e.startswith("schema must be 1") for e in errors), (bad, errors))

    def test_non_finite_numbers_rejected(self):
        for bad in (float("nan"), float("inf"), float("-inf")):
            data = self.valid()
            data["motion"]["durations"]["fast"] = bad
            data["sound"]["loudness_lufs"] = bad
            data["contrast_pairs"][0]["min"] = bad
            errors = validate_brand(data, "approved")
            for needle in ("motion.durations", "sound.loudness_lufs", "contrast_pairs[0].min"):
                self.assertTrue(any(needle in e for e in errors), (bad, needle, errors))

    def test_huge_ints_rejected_without_overflow(self):
        data = self.valid()
        data["motion"]["durations"]["fast"] = 10**400
        data["sound"]["loudness_lufs"] = -10**400
        data["contrast_pairs"][0]["min"] = 10**400
        errors = validate_brand(data, "approved")
        for needle in ("motion.durations", "sound.loudness_lufs", "contrast_pairs[0].min"):
            self.assertTrue(any(needle in e for e in errors), (needle, errors))

    def test_negative_durations_rejected(self):
        data = self.valid()
        data["motion"]["durations"]["fast"] = -0.1
        errors = validate_brand(data, "draft")
        self.assertTrue(any("motion.durations" in e for e in errors), errors)
        data["motion"]["durations"]["fast"] = 0
        self.assertEqual(validate_brand(data, "draft"), [])

    def test_non_finite_numbers_from_json_text(self):
        data = json.loads(VALID.read_text(encoding="utf-8").replace("0.15", "NaN"))
        self.assertTrue(any("motion.durations" in e for e in validate_brand(data, "draft")))

    def test_contrast_error_never_rounds_up_to_the_minimum(self):
        # #777777 on white is 4.478:1; against 4.48 a two-decimal round would read "4.48 below 4.48".
        data = self.valid()
        data["colors"]["primary"]["hex"] = "#777777"
        data["contrast_pairs"][1]["min"] = 4.479
        errors = [e for e in validate_brand(data, "approved") if "contrast" in e]
        self.assertEqual(len(errors), 1, errors)
        shown = errors[0].split(" is ")[1].split(":1")[0]
        self.assertLess(float(shown), 4.479, errors)
        # A ratio a hair under 4.5 must not print as 4.50.
        from vistelier import brandfile
        message = brandfile._contrast_message("primary", "surface", 4.4996, 4.5)
        self.assertNotIn("4.50", message)
        self.assertIn("4.499", message)

    def test_undefined_role_in_pair(self):
        data = self.valid()
        data["contrast_pairs"].append({"fg": "sparkle", "bg": "surface", "min": 3.0})
        errors = validate_brand(data, "approved")
        self.assertTrue(any("sparkle" in e for e in errors), errors)

    def test_logo_variant_needs_only_svg(self):
        data = self.valid()
        data["logo"]["variants"] = {"mark": {"svg": "kit/logo/mark.svg"}}
        self.assertEqual(validate_brand(data, "approved"), [])
        data["logo"]["variants"] = {"mark": {"png": "kit/logo/mark.png"}}
        self.assertTrue(any("variants.mark.svg is missing" in e for e in validate_brand(data, "draft")))
        data["logo"]["variants"] = {"mark": {"svg": "a.svg", "pdf": 3}}
        self.assertTrue(any("variants.mark.pdf must be" in e for e in validate_brand(data, "draft")))

    def test_draft_checks_types_and_hex(self):
        data = self.valid()
        data["colors"]["primary"]["hex"] = "navy"
        data["typography"]["scale"] = "big"
        data["sound"]["loudness_lufs"] = True
        errors = validate_brand(data, "draft")
        for needle in ("colors.primary.hex", "typography.scale", "sound.loudness_lufs"):
            self.assertTrue(any(needle in e for e in errors), (needle, errors))

    def test_approved_needs_name_and_licence(self):
        data = self.valid()
        data["identity"]["name"] = " "
        data["typography"]["families"][0]["licence"] = ""
        errors = validate_brand(data, "approved")
        self.assertTrue(any("identity.name" in e for e in errors), errors)
        self.assertTrue(any("licence" in e for e in errors), errors)
        data["typography"]["families"] = []
        self.assertTrue(any("family" in e for e in validate_brand(data, "approved")))

    def test_missing_section_and_non_object(self):
        data = self.valid()
        del data["voice"]
        self.assertTrue(any("voice" in e for e in validate_brand(data, "draft")))
        self.assertEqual(len(validate_brand([], "draft")), 1)

    def test_does_not_mutate(self):
        data = self.valid()
        before = copy.deepcopy(data)
        validate_brand(data, "approved")
        self.assertEqual(data, before)

    def test_skeleton(self):
        data = load_brand(SKELETON)
        self.assertEqual(validate_brand(data, "draft"), [])
        errors = validate_brand(data, "approved")
        self.assertTrue(errors)
        self.assertTrue(any("primary" in e for e in errors), errors)

    def test_broken_json_names_file_and_line(self):
        with temp_dir() as tmp:
            path = Path(tmp) / "brand.json"
            path.write_text('{\n  "schema": 1,\n  "colors": {,\n}\n', encoding="utf-8")
            with self.assertRaises(UserError) as cm:
                load_brand(path)
            self.assertIn(str(path), str(cm.exception))
            self.assertIn("line 3", str(cm.exception))

    def test_non_object_json(self):
        with temp_dir() as tmp:
            path = Path(tmp) / "brand.json"
            path.write_text("[]", encoding="utf-8")
            with self.assertRaises(UserError):
                load_brand(path)

    def test_non_utf8_file(self):
        with temp_dir() as tmp:
            path = Path(tmp) / "brand.json"
            path.write_bytes(b'{"schema": "\xff\xfe"}')
            with self.assertRaises(UserError) as cm:
                load_brand(path)
            self.assertEqual(str(cm.exception), f"{path}: not valid UTF-8 text")
            with self.assertRaises(UserError) as cm:
                read_json(path)
            self.assertEqual(str(cm.exception), f"{path}: not valid UTF-8 text")


if __name__ == "__main__":
    unittest.main()

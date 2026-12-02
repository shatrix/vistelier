import json
import os
import unittest
from pathlib import Path

from tests.helpers import ROOT, run_cli, temp_dir
from vistelier import brandops
from vistelier.cli_util import UserError
from vistelier.locks import lock_part
from vistelier.state import load_state
from vistelier.workspace import init_workspace

FIX = ROOT / "tests" / "fixtures" / "brand-kit"


class BrandOpsTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.ws = init_workspace(self.root)
        for name in ("mark", "lockup", "lockup-inverse"):
            (self.ws / "kit" / "logo" / f"{name}.svg").write_text(
                (FIX / f"{name}.svg").read_text(encoding="utf-8"), encoding="utf-8")

    def brand(self):
        return json.loads((self.ws / "brand.json").read_text(encoding="utf-8"))

    def test_identity(self):
        brandops.set_identity(self.ws, name="Example Project", tagline="Clear by default")
        identity = self.brand()["identity"]
        self.assertEqual(identity["name"], "Example Project")
        self.assertEqual(identity["tagline"], "Clear by default")
        self.assertEqual(identity["spelling"], "")

    def test_logo_variant_and_rules(self):
        result = brandops.add_logo_variant(self.ws, "mark", "brand/kit/logo/mark.svg")
        self.assertEqual(result["svg"], "kit/logo/mark.svg")
        brandops.add_logo_variant(self.ws, "mark", "kit/logo/mark.svg")
        self.assertEqual(self.brand()["logo"]["variants"]["mark"]["svg"], "kit/logo/mark.svg")
        brandops.set_logo_rules(self.ws, "Half the mark height", 16)
        logo = self.brand()["logo"]
        self.assertEqual(logo["clear_space"], "Half the mark height")
        self.assertEqual(logo["min_size_px"], 16)

    def test_logo_path_refused(self):
        outside = Path(self._tmp.name).parent / "outside.svg"
        outside.write_text("<svg/>", encoding="utf-8")
        for value in ("../outside.svg", str(outside), "missing.svg"):
            with self.subTest(value=value), self.assertRaises(UserError):
                brandops.add_logo_variant(self.ws, "mark", value)
        link = self.ws / "kit" / "logo" / "link.svg"
        link.symlink_to(self.ws / "kit" / "logo" / "mark.svg")
        with self.assertRaises(UserError):
            brandops.add_logo_variant(self.ws, "mark", "kit/logo/link.svg")

    def test_type_scale(self):
        self.assertEqual(brandops.set_type_scale(self.ws, [40, 16, 16, 14]), [14, 16, 40])
        with self.assertRaises(UserError):
            brandops.set_type_scale(self.ws, [])
        with self.assertRaises(UserError):
            brandops.set_type_scale(self.ws, [0])

    def test_voice(self):
        voice = brandops.set_voice(self.ws, ["calm", "plain"], ["short sentences"], ["hype"])
        self.assertEqual(voice["tone"], ["calm", "plain"])
        self.assertEqual(voice["use"], ["short sentences"])
        with self.assertRaises(UserError):
            brandops.set_voice(self.ws, ["  "])

    def test_locked_part_refused(self):
        brandops.set_identity(self.ws, name="Example Project")
        lock_part(self.ws, "identity", "approved")
        with self.assertRaises(UserError):
            brandops.set_identity(self.ws, name="Changed")

    def test_check_warnings(self):
        result = brandops.check_brand(self.ws)
        self.assertEqual(result["problems"], [])
        self.assertTrue(any("typography.scale" in w for w in result["warnings"]))
        brandops.set_identity(self.ws, name="Example Project")
        brandops.set_type_scale(self.ws, [14, 16])
        brandops.set_voice(self.ws, ["calm"], ["short"], ["hype"])
        result = brandops.check_brand(self.ws)
        self.assertFalse(any("typography.scale" in w for w in result["warnings"]))
        self.assertFalse(any("voice" in w for w in result["warnings"]))

    def test_cli(self):
        code, out = run_cli("brand", "identity", "--name", "Example Project", cwd=self.root)
        self.assertEqual((code, out["ok"]), (0, True))
        code, out = run_cli("brand", "logo", "add", "mark", "--svg", "brand/kit/logo/mark.svg",
                            cwd=self.root)
        self.assertEqual((code, out["ok"]), (0, True))
        code, out = run_cli("brand", "logo", "rules", "--clear-space", "Half", "--min-size", "16",
                            cwd=self.root)
        self.assertEqual((code, out["ok"]), (0, True))
        code, out = run_cli("brand", "type-scale", "14,16,20", cwd=self.root)
        self.assertEqual((code, out["scale"]), (0, [14, 16, 20]))
        code, out = run_cli("brand", "voice", "--tone", "calm,plain", "--use", "short",
                            "--avoid", "hype", cwd=self.root)
        self.assertEqual((code, out["ok"]), (0, True))
        code, out = run_cli("brand", "check", cwd=self.root)
        self.assertEqual((code, out["ok"]), (0, True))
        code, out = run_cli("brand", "type-scale", "14,x", cwd=self.root)
        self.assertEqual((code, out["ok"]), (1, False))

    def test_brand_json_is_valid_after_helpers(self):
        brandops.set_identity(self.ws, name="Example Project")
        brandops.set_type_scale(self.ws, [14, 16])
        brandops.set_voice(self.ws, ["calm"], ["short"], ["hype"])
        brandops.add_logo_variant(self.ws, "mark", "kit/logo/mark.svg")
        brandops.set_logo_rules(self.ws, "Half", 16)
        from vistelier.brandfile import validate_brand
        self.assertEqual(validate_brand(self.brand(), "draft"), [])
        self.assertEqual(load_state(self.ws).get("step"), "hello")


if __name__ == "__main__":
    unittest.main()

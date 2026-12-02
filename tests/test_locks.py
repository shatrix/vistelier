import json
import shutil
import unittest
from pathlib import Path

from tests.helpers import ROOT, run_cli, temp_dir
from vistelier.cli_util import UserError
from vistelier.locks import LOCKABLE, check_locks, lock_part, part_digest, unlock_part
from vistelier.workspace import init_workspace

VALID = ROOT / "tests" / "fixtures" / "brand" / "valid.json"


class LockTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.ws = init_workspace(self.root)
        shutil.copy(VALID, self.ws / "brand.json")
        (self.ws / "logo").mkdir()
        (self.ws / "logo" / "primary.svg").write_bytes(b"<svg>one</svg>")
        (self.ws / "logo" / "primary.png").write_bytes(b"png-bytes")
        (self.ws / "logo" / "primary.pdf").write_bytes(b"pdf-bytes")

    def brand(self) -> dict:
        return json.loads((self.ws / "brand.json").read_text(encoding="utf-8"))

    def save(self, data: dict) -> None:
        (self.ws / "brand.json").write_text(json.dumps(data), encoding="utf-8")

    def studio(self) -> dict:
        return json.loads((self.ws / "records" / "studio.json").read_text(encoding="utf-8"))

    def test_lockable_parts(self):
        self.assertEqual(LOCKABLE, ("identity", "colors", "typography", "logo",
                                    "voice", "imagery", "motion", "sound"))

    def test_lock_then_check_is_clean(self):
        entry = lock_part(self.ws, "colors", "approved in round 2")
        self.assertEqual(set(entry), {"sha256", "date", "note"})
        self.assertEqual(entry["note"], "approved in round 2")
        self.assertEqual(self.studio()["locks"]["colors"], entry)
        self.assertEqual(check_locks(self.ws), [])

    def test_studio_keys_preserved_and_formatted(self):
        before = self.studio()
        lock_part(self.ws, "colors", "n")
        after = self.studio()
        del after["locks"]
        before.pop("locks")
        self.assertEqual(after, before)
        text = (self.ws / "records" / "studio.json").read_text(encoding="utf-8")
        self.assertTrue(text.endswith("}\n"))
        self.assertEqual(text, json.dumps(json.loads(text), sort_keys=True, indent=2,
                                          ensure_ascii=False) + "\n")

    def test_changed_hex_is_a_violation(self):
        lock_part(self.ws, "colors", "n")
        data = self.brand()
        data["colors"]["primary"]["hex"] = "#12263B"
        self.save(data)
        out = check_locks(self.ws)
        self.assertEqual(len(out), 1)
        self.assertIn("colors", out[0])
        self.assertRegex(out[0], r"^colors changed after it was approved \(locked \d{4}-\d\d-\d\d\)")

    def test_other_parts_do_not_trigger(self):
        lock_part(self.ws, "colors", "n")
        data = self.brand()
        data["voice"]["tone"] = ["loud"]
        self.save(data)
        self.assertEqual(check_locks(self.ws), [])

    def test_key_order_and_whitespace_do_not_matter(self):
        lock_part(self.ws, "colors", "n")
        data = self.brand()
        data["colors"] = dict(reversed(list(data["colors"].items())))
        (self.ws / "brand.json").write_text(json.dumps(data, indent=8), encoding="utf-8")
        self.assertEqual(check_locks(self.ws), [])

    def test_logo_file_byte_change_is_a_violation(self):
        lock_part(self.ws, "logo", "n")
        self.assertEqual(check_locks(self.ws), [])
        (self.ws / "logo" / "primary.svg").write_bytes(b"<svg>onf</svg>")
        out = check_locks(self.ws)
        self.assertEqual(len(out), 1)
        self.assertIn("logo", out[0])

    def test_logo_missing_file_names_it(self):
        (self.ws / "logo" / "primary.png").unlink()
        with self.assertRaises(UserError) as cm:
            part_digest(self.ws, "logo")
        self.assertIn("logo/primary.png", str(cm.exception))

    def test_logo_missing_file_after_lock_is_a_violation(self):
        lock_part(self.ws, "logo", "n")
        (self.ws / "logo" / "primary.png").unlink()
        out = check_locks(self.ws)
        self.assertEqual(len(out), 1)
        self.assertIn("logo", out[0])

    def test_logo_paths_must_stay_inside_workspace(self):
        outside = self.root / "outside.svg"
        outside.write_bytes(b"x")
        for bad in (str(outside), "../outside.svg", "logo/../../outside.svg"):
            data = self.brand()
            data["logo"]["variants"]["primary"]["svg"] = bad
            self.save(data)
            with self.assertRaises(UserError) as cm:
                part_digest(self.ws, "logo")
            self.assertEqual(str(cm.exception), f"{bad} is outside the workspace")

    def test_logo_symlink_to_outside_file_is_rejected(self):
        outside = self.root / "outside.svg"
        outside.write_bytes(b"x")
        link = self.ws / "logo" / "linked.svg"
        link.symlink_to(outside)
        data = self.brand()
        data["logo"]["variants"]["primary"]["svg"] = "logo/linked.svg"
        self.save(data)
        with self.assertRaises(UserError) as cm:
            part_digest(self.ws, "logo")
        self.assertEqual(str(cm.exception), "logo/linked.svg is outside the workspace")

    def test_logo_bytes_moved_between_files_change_the_digest(self):
        before = part_digest(self.ws, "logo")
        # Files sort pdf, png, svg: the concatenated bytes stay the same.
        (self.ws / "logo" / "primary.pdf").write_bytes(b"pdf-bytespng")
        (self.ws / "logo" / "primary.png").write_bytes(b"-bytes")
        self.assertNotEqual(part_digest(self.ws, "logo"), before)

    def test_unreadable_brand_json_is_one_violation(self):
        lock_part(self.ws, "colors", "n")
        lock_part(self.ws, "voice", "n")
        (self.ws / "brand.json").write_text("{\n oops", encoding="utf-8")
        out = check_locks(self.ws)
        self.assertEqual(len(out), 1)
        self.assertRegex(out[0], r"^brand\.json could not be read: .*brand\.json.*line 2")

    def test_logo_digest_ignores_variant_order_of_listing(self):
        a = part_digest(self.ws, "logo")
        data = self.brand()
        data["logo"]["variants"]["primary"] = dict(
            reversed(list(data["logo"]["variants"]["primary"].items())))
        self.save(data)
        self.assertEqual(part_digest(self.ws, "logo"), a)

    def test_unlock_then_relock(self):
        lock_part(self.ws, "colors", "n")
        data = self.brand()
        data["colors"]["primary"]["hex"] = "#12263B"
        self.save(data)
        self.assertEqual(len(check_locks(self.ws)), 1)
        unlock_part(self.ws, "colors")
        self.assertEqual(self.studio()["locks"], {})
        self.assertEqual(check_locks(self.ws), [])
        lock_part(self.ws, "colors", "again")
        self.assertEqual(check_locks(self.ws), [])

    def test_unknown_part(self):
        for fn in (lambda: lock_part(self.ws, "fonts", "n"),
                   lambda: unlock_part(self.ws, "fonts"),
                   lambda: part_digest(self.ws, "fonts")):
            with self.assertRaises(UserError):
                fn()

    def test_unlock_of_unlocked_part(self):
        with self.assertRaises(UserError):
            unlock_part(self.ws, "colors")

    def test_lock_part_missing_from_brand(self):
        data = self.brand()
        del data["voice"]
        self.save(data)
        with self.assertRaises(UserError):
            lock_part(self.ws, "voice", "n")


class LockCliTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.ws = init_workspace(self.root)
        shutil.copy(VALID, self.ws / "brand.json")

    def test_cli_flow(self):
        code, out = run_cli("lock", "colors", "--note", "approved", cwd=self.root)
        self.assertEqual(code, 0, out)
        self.assertTrue(out["ok"])
        code, out = run_cli("check", cwd=self.root)
        self.assertEqual((code, out), (0, {"ok": True, "violations": []}))
        data = json.loads((self.ws / "brand.json").read_text(encoding="utf-8"))
        data["colors"]["accent"]["hex"] = "#0B5FFE"
        (self.ws / "brand.json").write_text(json.dumps(data), encoding="utf-8")
        code, out = run_cli("check", cwd=self.root)
        self.assertEqual(code, 1)
        self.assertTrue(out["ok"])
        self.assertEqual(len(out["violations"]), 1)
        self.assertIn("colors", out["violations"][0])
        code, out = run_cli("unlock", "colors", cwd=self.root)
        self.assertEqual(code, 0, out)
        code, out = run_cli("check", cwd=self.root)
        self.assertEqual((code, out["violations"]), (0, []))

    def test_cli_errors(self):
        code, out = run_cli("lock", "fonts", "--note", "x", cwd=self.root)
        self.assertEqual((code, out["ok"]), (1, False))
        code, out = run_cli("lock", "colors", cwd=self.root)  # --note is required
        self.assertEqual((code, out["ok"]), (1, False))
        with temp_dir() as empty:
            code, out = run_cli("check", cwd=Path(empty))
            self.assertEqual((code, out["ok"]), (1, False))


if __name__ == "__main__":
    unittest.main()

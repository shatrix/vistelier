import json
import shutil
import unittest
from pathlib import Path

from tests.helpers import ROOT, run_cli, temp_dir
from vistelier import state
from vistelier.cli_util import UserError

FIXTURES = ROOT / "tests" / "fixtures" / "projects"


class ModeTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.base = Path(self._tmp.name)
        self.proj = self.base / "p saas"
        shutil.copytree(FIXTURES / "saas", self.proj)

    def start(self, *extra):
        code, out = run_cli("start", "--project", str(self.proj), *extra, cwd=self.base)
        return code, out

    def status(self):
        return run_cli("status", "--project", str(self.proj), cwd=self.base)

    def test_new_workspace_is_quick(self):
        code, out = self.start()
        self.assertEqual(code, 0, out)
        self.assertEqual(out["mode"], "quick")
        self.assertEqual(self.status()[1]["mode"], "quick")

    def test_start_full_then_kept(self):
        self.assertEqual(self.start("--mode", "full")[1]["mode"], "full")
        code, out = self.start()
        self.assertEqual(out["mode"], "full")
        self.assertEqual(self.status()[1]["mode"], "full")

    def test_start_mode_changes_existing(self):
        self.start()
        self.assertEqual(self.start("--mode", "full")[1]["mode"], "full")

    def test_step_sets_mode(self):
        self.start()
        code, out = run_cli("step", "discovery", "--mode", "full",
                            "--project", str(self.proj), cwd=self.base)
        self.assertEqual(code, 0, out)
        self.assertEqual(out["mode"], "full")
        self.assertEqual(self.status()[1]["mode"], "full")

    def test_bad_mode(self):
        self.start()
        code, out = run_cli("step", "discovery", "--mode", "slow",
                            "--project", str(self.proj), cwd=self.base)
        self.assertEqual(code, 1)
        self.assertFalse(out["ok"])
        self.assertIn("quick", out["error"])
        self.assertIn("full", out["error"])
        code, out = self.start("--mode", "slow")
        self.assertEqual(code, 1)
        self.assertIn("full", out["error"])

    def test_missing_or_invalid_key_reads_quick(self):
        self.start()
        marker = self.proj / "brand" / "records" / "studio.json"
        data = json.loads(marker.read_text(encoding="utf-8"))
        data.pop("mode", None)
        marker.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(self.status()[1]["mode"], "quick")
        self.assertEqual(state.get_mode({"mode": "bogus"}), "quick")
        self.assertEqual(state.get_mode({}), "quick")

    def test_set_mode_rejects_unknown(self):
        self.start()
        with self.assertRaises(UserError) as cm:
            state.set_mode(self.proj / "brand", "slow")
        self.assertIn("quick", str(cm.exception))
        self.assertIn("full", str(cm.exception))

    def test_board_shows_mode(self):
        self.start()
        html = (self.proj / "brand" / "board" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Quick path", html)
        self.start("--mode", "full")
        html = (self.proj / "brand" / "board" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Full journey", html)


if __name__ == "__main__":
    unittest.main()

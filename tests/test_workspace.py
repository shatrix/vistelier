import json
import unittest
from pathlib import Path

from tests.helpers import run_cli, temp_dir
from vistelier.cli_util import UserError
from vistelier.workspace import (WORKSPACE_DIRS, WorkspaceConflict, find_workspace,
                                 init_workspace)

NOT_FOUND = ("no Vistelier workspace found; run this from your project folder (the one that "
             "holds brand/), or run: vst.py init")


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def test_init_creates_tree(self):
        ws = init_workspace(self.root)
        for d in WORKSPACE_DIRS:
            self.assertTrue((ws / d).is_dir(), d)
        studio = json.loads((ws / "records/studio.json").read_text(encoding="utf-8"))
        self.assertEqual(studio["tool"], "vistelier")
        self.assertEqual(find_workspace(self.root), ws)

    def test_name_substituted(self):
        ws = init_workspace(self.root, project_name="Example Project")
        text = (ws / "README.md").read_text(encoding="utf-8")
        self.assertIn("Example Project", text)
        for f in ws.rglob("*"):
            if f.is_file():
                self.assertNotIn("{{", f.read_text(encoding="utf-8"), f.name)

    def test_conflict(self):
        (self.root / "brand").mkdir()
        notes = self.root / "brand" / "notes.txt"
        notes.write_text("mine", encoding="utf-8")
        with self.assertRaises(WorkspaceConflict) as cm:
            init_workspace(self.root)
        self.assertIsInstance(cm.exception, UserError)
        self.assertEqual(str(cm.exception),
                         "brand/ already exists and was not made by Vistelier; "
                         "run again with --folder vistelier")
        self.assertEqual(notes.read_text(encoding="utf-8"), "mine")
        self.assertEqual([p.name for p in (self.root / "brand").iterdir()], ["notes.txt"])
        self.assertIsNone(find_workspace(self.root))

    def test_fallback_folder(self):
        (self.root / "brand").mkdir()
        ws = init_workspace(self.root, folder="vistelier")
        self.assertEqual(ws, self.root / "vistelier")
        self.assertEqual(find_workspace(self.root), ws)

    def test_rerun_keeps_edits(self):
        ws = init_workspace(self.root)
        brief = ws / "records/brief.md"
        brief.write_text("my edits\n", encoding="utf-8")
        (ws / "board").rmdir()
        init_workspace(self.root)
        self.assertEqual(brief.read_text(encoding="utf-8"), "my edits\n")
        self.assertTrue((ws / "board").is_dir())

    def test_space_unicode_path(self):
        project = self.root / "my project ü"
        project.mkdir()
        code, out = run_cli("init", "--name", "Example Project", cwd=project)
        self.assertEqual(code, 0, out)
        self.assertTrue(out["ok"])
        self.assertEqual(out["workspace"], str((project / "brand").resolve()))
        self.assertIn("records/studio.json", out["created"])
        code, out = run_cli("init", cwd=project)
        self.assertEqual((code, out["created"]), (0, []))

    def test_cli_conflict(self):
        (self.root / "brand").mkdir()
        code, out = run_cli("init", cwd=self.root)
        self.assertEqual(code, 1)
        self.assertFalse(out["ok"])
        self.assertIn("--folder vistelier", out["error"])

    def test_marker_written_first(self):
        import vistelier.workspace as w
        real = Path.write_text
        order = []

        def spy(self_, *a, **k):
            order.append(self_.name)
            return real(self_, *a, **k)
        Path.write_text = spy
        try:
            init_workspace(self.root)
        finally:
            Path.write_text = real
        self.assertEqual(order[0], "studio.json")

    def test_bad_folder_names(self):
        for bad in ("../x", "/abs", "", ".", "..", "a/b", "a\\b"):
            with self.assertRaises(UserError, msg=bad) as cm:
                init_workspace(self.root, folder=bad)
            self.assertEqual(str(cm.exception),
                             "folder must be a plain folder name, like brand or vistelier")
        inner = self.root / "inner"
        inner.mkdir()
        code, out = run_cli("init", "--folder", "../x", cwd=inner)
        self.assertEqual(code, 1)
        self.assertFalse((self.root / "x").exists())

    def test_cli_os_error(self):
        (self.root / "brand").mkdir()
        (self.root / "brand" / "records").mkdir()
        (self.root / "brand" / "records" / "studio.json").write_text(
            '{"tool": "vistelier"}', encoding="utf-8")
        (self.root / "brand" / "kit").write_text("a file", encoding="utf-8")
        import subprocess
        import sys
        from tests.helpers import VST
        proc = subprocess.run([sys.executable, str(VST), "init"], cwd=str(self.root),
                              capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 1)
        out = json.loads(proc.stdout)
        self.assertFalse(out["ok"])
        self.assertIn("kit", out["error"])
        self.assertNotIn("Traceback", proc.stderr)

    def test_broken_marker_reported_and_untouched(self):
        marker = self.root / "brand" / "records" / "studio.json"
        marker.parent.mkdir(parents=True)
        marker.write_text('{"tool": ', encoding="utf-8")
        with self.assertRaises(UserError) as cm:
            init_workspace(self.root)
        self.assertIn("invalid JSON at line 1", str(cm.exception))
        self.assertIn("studio.json", str(cm.exception))
        self.assertEqual(marker.read_text(encoding="utf-8"), '{"tool": ')
        code, out = run_cli("init", cwd=self.root)
        self.assertEqual(code, 1)
        self.assertIn("invalid JSON", out["error"])

    def test_find_prefers_brand(self):
        a = init_workspace(self.root, folder="vistelier")
        b = init_workspace(self.root, folder="brand")
        self.assertEqual(find_workspace(self.root), b)
        self.assertNotEqual(a, b)


if __name__ == "__main__":
    unittest.main()


class TemplateTests(unittest.TestCase):
    def test_studio_template_is_canonical(self):
        import json
        from vistelier.workspace import TEMPLATES, MARKER
        text = (TEMPLATES / MARKER).read_text(encoding="utf-8")
        self.assertEqual(text, json.dumps(json.loads(text), sort_keys=True, indent=2) + "\n")


class FindFromInsideTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.ws = init_workspace(self.root, "brand", "Example Project")

    def test_runs_from_inside_the_workspace(self):
        deep = self.ws / "work" / "x"
        deep.mkdir(parents=True)
        for cwd in (self.ws, deep):
            code, out = run_cli("step", "discovery", cwd=cwd)
            self.assertEqual((code, out["ok"], out["step"]), (0, True, "discovery"), cwd)
            code, out = run_cli("tokens", cwd=cwd)
            self.assertEqual((code, out["ok"]), (0, True), cwd)
            self.assertTrue(all(f.startswith("brand/kit/tokens/") for f in out["files"]), out)
        self.assertFalse((self.ws / "brand").exists())
        self.assertFalse((deep / "brand").exists())

    def test_no_walk_up_from_outside_the_workspace(self):
        # a plain subfolder of the project, and a folder beside the workspace one level deeper
        for rel in ("src", "other/deeper"):
            cwd = self.root / rel
            cwd.mkdir(parents=True)
            code, out = run_cli("status", cwd=cwd)
            self.assertEqual((code, out), (1, {"ok": False, "error": NOT_FOUND}), rel)

    def test_other_owner_parent_skipped(self):
        import os
        from unittest import mock
        import vst
        deep = self.ws / "work" / "x"
        deep.mkdir(parents=True)
        real_stat = os.stat
        mine = os.getuid()

        def stat(path, *a, **k):
            st = real_stat(path, *a, **k)
            if Path(path) == self.ws:
                return os.stat_result((st.st_mode, st.st_ino, st.st_dev, st.st_nlink, mine + 1,
                                       st.st_gid, st.st_size, 0, 0, 0))
            return st
        with mock.patch.object(Path, "cwd", return_value=deep), \
                mock.patch("vst.os.stat", stat):
            with self.assertRaises(UserError) as cm:
                vst._find_ws(None)
        self.assertEqual(str(cm.exception), NOT_FOUND)
        with mock.patch.object(Path, "cwd", return_value=deep):
            self.assertEqual(vst._find_ws(None), self.ws)

    def test_out_path_never_doubles_the_workspace(self):
        from vistelier.workspace import in_path, out_path
        self.assertEqual(out_path(self.ws, "work/a.png"), self.ws / "work" / "a.png")
        self.assertEqual(out_path(self.ws, "brand/work/a.png"), self.ws / "work" / "a.png")
        self.assertEqual(out_path(self.ws, "brand"), self.ws / "brand")  # a bare name stays
        absolute = self.root / "x.png"
        self.assertEqual(out_path(self.ws, str(absolute)), absolute)
        (self.ws / "work" / "a.png").write_bytes(b"x")
        for cwd in (self.root, self.ws, self.ws / "work"):
            for name in ("work/a.png", "brand/work/a.png"):
                self.assertEqual(in_path(self.ws, name, cwd).resolve(),
                                 (self.ws / "work" / "a.png").resolve(), (cwd, name))
        self.assertEqual(in_path(self.ws, "brand/work/missing.png", self.ws),
                         self.ws / "work" / "missing.png")

    def test_project_flag_wins(self):
        other = self.root / "other"
        other.mkdir()
        code, out = run_cli("status", "--project", str(other), cwd=self.ws)
        self.assertEqual((code, out["ok"]), (1, False))
        self.assertEqual(out["error"], NOT_FOUND)

    def test_not_found_message(self):
        other = temp_dir()  # outside self.root, whose brand/ would be found by walking up
        self.addCleanup(other.cleanup)
        lone = Path(other.name) / "lone"
        lone.mkdir()
        code, out = run_cli("status", cwd=lone)
        self.assertEqual((code, out), (1, {"ok": False, "error": NOT_FOUND}))

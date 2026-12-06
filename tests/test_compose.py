import json
import os
import shutil
import stat
import struct
import unittest
import zlib
from pathlib import Path
from unittest import mock

from tests.helpers import ROOT, run_cli, temp_dir, write_png
from vistelier import capture, packages, qa
from vistelier.cli_util import UserError
from vistelier.state import load_state
from vistelier.workspace import init_workspace

FIX = ROOT / "tests" / "fixtures"


def _stub_playwright(folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "playwright"
    path.write_text('''#!/usr/bin/env python3
import struct, sys, zlib
from pathlib import Path
w = h = None
for arg in sys.argv:
    if arg.startswith("--viewport-size="):
        w, h = (int(x) for x in arg.split("=", 1)[1].split(","))
out = Path(sys.argv[-1])
import json, os, socket
if os.environ.get("VST_TEST_ARGS"):
    proxy = sys.argv[sys.argv.index("--proxy-server") + 1]
    port = int(proxy.rsplit(":", 1)[1])
    try:
        socket.create_connection(("127.0.0.1", port), timeout=2).close()
        refused = False
    except OSError:
        refused = True
    Path(os.environ["VST_TEST_ARGS"]).write_text(json.dumps({"argv": sys.argv, "refused": refused}))
def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
raw = b"".join(b"\\x00" + bytes((34, 85, 170)) * w for _ in range(h))
out.write_bytes(b"\\x89PNG\\r\\n\\x1a\\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
''', encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return path


class ComposeTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.ws = init_workspace(self.root)
        (self.ws / "records" / "project.json").write_text(
            json.dumps({"name": "Example Game", "type_guess": "game", "existing_art": []}),
            encoding="utf-8")
        brand = json.loads((FIX / "brand" / "valid.json").read_text(encoding="utf-8"))
        (self.ws / "kit" / "logo").mkdir(parents=True, exist_ok=True)
        variants = {}
        for name in ("mark", "lockup", "lockup-inverse"):
            shutil.copy(FIX / "brand-kit" / f"{name}.svg",
                        self.ws / "kit" / "logo" / f"{name}.svg")
            variants[name] = {"svg": f"kit/logo/{name}.svg"}
        brand["logo"] = {"clear_space": "Half", "min_size_px": 16, "variants": variants}
        (self.ws / "kit" / "type" / "example-sans").mkdir(parents=True, exist_ok=True)
        shutil.copy(FIX / "fonts" / "ExampleSans-Regular.ttf",
                    self.ws / "kit" / "type" / "example-sans" / "ExampleSans-Regular.ttf")
        brand["typography"]["families"] = [{
            "family": "Example Sans", "role": "text", "weights": [400],
            "licence": "OFL-1.1", "files": ["kit/type/example-sans/ExampleSans-Regular.ttf"]}]
        (self.ws / "brand.json").write_text(json.dumps(brand), encoding="utf-8")
        self.screen = self.root / "screen.png"
        write_png(self.screen, 800, 450)
        self.bin = _stub_playwright(self.root / "bin")
        self.env = mock.patch.dict(os.environ, {"PATH": f"{self.bin.parent}:{os.environ['PATH']}"})
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_capture_blocks_every_remote_request(self):
        page = self.root / "page.html"
        page.write_text('<img src="http://example.com/x.png">', encoding="utf-8")
        record = self.root / "args.json"
        with mock.patch.dict(os.environ, {"VST_TEST_ARGS": str(record)}):
            capture.capture(str(page), self.root / "out.png", 320, 200)
        seen = json.loads(record.read_text(encoding="utf-8"))
        argv = seen["argv"]
        proxy = argv[argv.index("--proxy-server") + 1]
        self.assertTrue(proxy.startswith("http://127.0.0.1:"))
        self.assertEqual(argv[argv.index("--proxy-bypass") + 1], "localhost,127.0.0.1,[::1]")
        self.assertTrue(seen["refused"], "the proxy port must refuse connections")

    def test_capture_local_page(self):
        page = self.root / "page.html"
        page.write_text("<h1>Example</h1>", encoding="utf-8")
        out = self.root / "captured.png"
        result = capture.capture(str(page), out, 320, 200)
        self.assertTrue(out.is_file())
        self.assertEqual(qa.png_size(out), (320, 200))
        self.assertEqual(result["width"], 320)
        out2 = self.root / "loopback.png"
        capture.capture("http://localhost:5173", out2, 320, 200)
        self.assertEqual(qa.png_size(out2), (320, 200))

    def test_capture_cli_writes_only_in_workspace(self):
        page = self.root / "page.html"
        page.write_text("<h1>Example</h1>", encoding="utf-8")
        code, out = run_cli("capture", str(page), "--out", "work/captured.png",
                            "--width", "320", "--height", "200", cwd=self.root)
        self.assertEqual((code, out["ok"]), (0, True))
        self.assertTrue((self.ws / "work" / "captured.png").is_file())
        code, out = run_cli("capture", str(page), "--out", "../outside.png",
                            "--width", "320", "--height", "200", cwd=self.root)
        self.assertEqual((code, out["ok"]), (1, False))
        self.assertIn("workspace", out["error"])

    def test_capture_accepts_workspace_and_project_paths(self):
        # A field run passed brand/work/... from the project root and got brand/brand/work/.
        round_dir = self.ws / "work" / "directions-r01"
        round_dir.mkdir(parents=True)
        (round_dir / "a.html").write_text("<h1>A</h1>", encoding="utf-8")
        cases = [(self.root, "brand/work/directions-r01/a.html", "brand/work/directions-r01/p1.png"),
                 (self.root, "work/directions-r01/a.html", "work/directions-r01/p2.png"),
                 (self.ws, "work/directions-r01/a.html", "brand/work/directions-r01/p3.png"),
                 (self.ws, "brand/work/directions-r01/a.html", "work/directions-r01/p4.png")]
        for cwd, source, dest in cases:
            code, out = run_cli("capture", source, "--out", dest, "--width", "320",
                                "--height", "200", cwd=cwd)
            self.assertEqual((code, out["ok"]), (0, True), (cwd, source, dest, out))
            name = Path(dest).name
            self.assertEqual(out["out"], f"work/directions-r01/{name}")
            self.assertTrue((round_dir / name).is_file(), name)
        self.assertFalse((self.ws / "brand").exists())

    def test_qa_finds_files_from_root_or_workspace(self):
        logo = self.ws / "kit" / "logo" / "mark.svg"
        for cwd, name in ((self.root, "kit/logo/mark.svg"), (self.root, "brand/kit/logo/mark.svg"),
                          (self.ws, "kit/logo/mark.svg"), (self.ws, "brand/kit/logo/mark.svg")):
            code, out = run_cli("qa", name, cwd=cwd)
            self.assertEqual((code, out["results"][name]), (0, []), (cwd, name))
        self.assertTrue(logo.is_file())

    def test_capture_refuses_remote_url(self):
        with self.assertRaises(UserError) as cm:
            capture.capture("https://example.com", self.root / "remote.png", 320, 200)
        self.assertIn("loopback", str(cm.exception))

    def test_store_screenshots(self):
        packages.start(self.ws, "store-screenshots", "store-r01", [str(self.screen)], "Race")
        first = packages.finish(self.ws, "store-screenshots")
        wide = self.ws / "deliveries" / "screenshots" / "store-wide.png"
        self.assertTrue(wide.is_file())
        self.assertEqual(qa.png_size(wide), (1920, 1080))
        self.assertFalse((self.ws / "deliveries" / "screenshots" / "store-small.png").exists())
        self.assertTrue(any("store-wide" in f for f in first["files"]))
        packages.approve(self.ws, "store-screenshots", "Yes")
        self.assertTrue((self.ws / "deliveries" / "screenshots" / "store-small.png").is_file())
        self.assertTrue((self.ws / "deliveries" / "screenshots" / "README.md").is_file())
        readme = (self.ws / "deliveries" / "screenshots" / "README.md").read_text(encoding="utf-8")
        self.assertTrue(readme.startswith("# Branded screenshots\n"))
        package = json.loads((self.ws / "work" / "store-r01" / "package.json").read_text())
        self.assertEqual(package["status"], "done")
        decisions = json.loads((self.ws / "records" / "decisions.json").read_text())
        self.assertEqual(decisions[-1]["round"], "store-r01")
        self.assertTrue(any("store-wide.png" in s for s in decisions[-1]["shown"]))
        wide = (self.ws / "work" / "store-r01" / "compose" / "store-wide.html").read_text(
            encoding="utf-8")
        # the screenshot keeps its 16:9 shape: 800 x 450 in, so no bars around it
        self.assertIn("width: 1385px; height: 779px;", wide)
        self.assertNotIn("object-fit", wide)
        self.assertIn('class="panel"', wide)
        self.assertIn("lockup-inverse", wide)

    @unittest.skipUnless(shutil.which("rsvg-convert"), "rsvg-convert is not installed")
    def test_stacked_lockup_is_sized_to_read(self):
        stacked = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 250">'
                   '<circle cx="110" cy="125" r="100" fill="#EEF3FF"/>'
                   '<rect x="300" y="40" width="660" height="100" fill="#EEF3FF"/>'
                   '<rect x="300" y="180" width="400" height="25" fill="#EEF3FF"/></svg>')
        for name in ("lockup", "lockup-inverse"):
            (self.ws / "kit" / "logo" / f"{name}.svg").write_text(stacked, encoding="utf-8")
        # the 25-unit line reads at 400 px wide: wider than the 307 px panel of 1280 x 720
        packages.start(self.ws, "store-screenshots", "store-r01", [str(self.screen)], "Race")
        first = packages.finish(self.ws, "store-screenshots")
        self.assertEqual(first["warnings"], [])
        wide = (self.ws / "work" / "store-r01" / "compose" / "store-wide.html").read_text()
        self.assertIn(".logo { display: block; width: 400px;", wide)
        rest = packages.approve(self.ws, "store-screenshots", "Yes")
        self.assertTrue(any(w.startswith("store-small: kit/logo/lockup-inverse.svg")
                            and "400 px wide" in w for w in rest["warnings"]), rest["warnings"])
        packages.start(self.ws, "social-posts", "social-r01", [str(self.screen)], "Race")
        packages.finish(self.ws, "social-posts")
        square = (self.ws / "work" / "social-r01" / "compose" / "social-square.html").read_text()
        self.assertIn(".logo { display: block; width: 400px; height: auto; }", square)

    def test_cli_store(self):
        code, out = run_cli("package", "start", "store-screenshots", "--round", "store-cli",
                            "--screenshot", str(self.screen), cwd=self.root)
        self.assertEqual((code, out["ok"]), (0, True))
        code, out = run_cli("package", "finish", "store-screenshots", cwd=self.root)
        self.assertEqual((code, out["ok"]), (0, True))
        self.assertTrue((self.ws / "deliveries" / "screenshots" / "store-wide.png").is_file())

    def test_store_uses_each_supplied_screenshot(self):
        second = self.root / "screen-2.png"
        write_png(second, 800, 450)
        packages.start(self.ws, "store-screenshots", "store-r01",
                       [str(self.screen), str(second)], "Race")
        packages.finish(self.ws, "store-screenshots")
        packages.approve(self.ws, "store-screenshots", "Yes")
        compose = self.ws / "work" / "store-r01" / "compose"
        wide = (compose / "store-wide.html").read_text(encoding="utf-8")
        small = (compose / "store-small.html").read_text(encoding="utf-8")
        self.assertIn("01-screen.png", wide)
        self.assertIn("02-screen-2.png", small)

    def test_failed_full_build_keeps_approval_and_can_retry(self):
        packages.start(self.ws, "store-screenshots", "store-r01", [str(self.screen)], "Race")
        packages.finish(self.ws, "store-screenshots")
        with mock.patch("vistelier.compose.build", side_effect=UserError("stub failure")):
            with self.assertRaises(UserError):
                packages.approve(self.ws, "store-screenshots", "Yes")
        state = load_state(self.ws)["packages"][-1]
        self.assertEqual(state["status"], "first-approved")
        with self.assertRaises(UserError):
            packages.finish(self.ws, "store-screenshots")
        packages.approve(self.ws, "store-screenshots", "Yes")
        self.assertEqual(load_state(self.ws)["packages"][-1]["status"], "done")
        self.assertTrue((self.ws / "deliveries" / "screenshots" / "store-small.png").is_file())

    def test_social_posts(self):
        packages.start(self.ws, "social-posts", "social-r01", [str(self.screen)], "Race")
        packages.finish(self.ws, "social-posts")
        square = self.ws / "deliveries" / "social" / "social-square.png"
        self.assertTrue(square.is_file())
        self.assertEqual(qa.png_size(square), (1080, 1080))
        square_html = (self.ws / "work" / "social-r01" / "compose" / "social-square.html").read_text(
            encoding="utf-8")
        self.assertIn("object-fit: cover", square_html)
        packages.approve(self.ws, "social-posts", "Yes")
        for name, size in (("social-portrait.png", (1080, 1350)),
                           ("social-link.png", (1200, 630))):
            path = self.ws / "deliveries" / "social" / name
            self.assertTrue(path.is_file(), name)
            self.assertEqual(qa.png_size(path), size)

    def test_social_posts_from_the_brand_alone(self):
        packages.start(self.ws, "social-posts", "social-r01", [], "Small lamps, warm rooms")
        packages.finish(self.ws, "social-posts")
        html = (self.ws / "work" / "social-r01" / "compose" / "social-square.html").read_text(
            encoding="utf-8")
        self.assertIn("lockup-inverse.svg", html)
        self.assertIn("Small lamps, warm rooms", html)
        self.assertNotIn('class="shot"', html)
        packages.approve(self.ws, "social-posts", "Yes")
        for name in ("social-square.png", "social-portrait.png", "social-link.png"):
            self.assertTrue((self.ws / "deliveries" / "social" / name).is_file(), name)
        readme = (self.ws / "deliveries" / "social" / "README.md").read_text(encoding="utf-8")
        self.assertIn("with no photo or screenshot", readme)
        self.assertIn("logo and colours |", readme)


if __name__ == "__main__":
    unittest.main()

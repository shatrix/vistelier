"""Landing page, one-page PDF and motion video package tests."""
import json
import shutil
import unittest
from pathlib import Path
from unittest import mock

from tests.helpers import ROOT, run_cli, temp_dir, write_png
from vistelier import packages, qa, web
from vistelier.cli_util import UserError
from vistelier.state import load_state, write_record
from vistelier.workspace import init_workspace

FIX = ROOT / "tests" / "fixtures"
COPY = {
    "headline": "A clearer way to test",
    "subhead": "Example Project in one clear page.",
    "points": ["A quiet interface", "A real product image", "A clear next step"],
    "cta": "Open the example",
    "cta_url": "https://example.com",
    "footer": "Example Project",
    "features_title": "Why it works",
    "closing_title": "Take a closer look",
    "site_url": "https://example.com",
}


class ProductionTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.ws = init_workspace(self.root)
        write_record(self.ws / "records" / "project.json",
                     {"name": "Example Project", "type_guess": "game", "existing_art": []})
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
        launch = self.ws / "deliveries" / "launch"
        launch.mkdir(parents=True, exist_ok=True)
        (launch / "favicon.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>",
                                            encoding="utf-8")
        (launch / "favicon.ico").write_bytes(b"\x00\x00\x01\x00" + b"\x00" * 30)
        write_png(launch / "link-preview.png", 1200, 630)
        self.screen = self.root / "screen.png"
        write_png(self.screen, 800, 450)
        self.copy_file = self.root / "copy.json"
        self.copy_file.write_text(json.dumps(COPY), encoding="utf-8")

    def fake_png(self, html, png, width, height):
        write_png(Path(png), width, height)

    def test_cta_placeholder_and_printable_url(self):
        url, warning = web.cta_url({"cta_url": "#"})
        self.assertEqual(url, "#")
        self.assertIn("points to #", warning)
        url, warning = web.cta_url({"cta_url": "#features"})
        self.assertEqual((url, warning), ("#features", None))
        url, warning = web.cta_url({"cta_url": "/app"})
        self.assertEqual((url, warning), ("/app", None))
        url, warning = web.printable_url({"cta_url": "https://example.com"})
        self.assertEqual((url, warning), ("https://example.com", None))
        url, warning = web.printable_url({"cta_url": "mailto:hello@example.com"})
        self.assertEqual((url, warning), ("hello@example.com", None))
        url, warning = web.printable_url({"cta_url": "#features"})
        self.assertEqual(url, "")
        self.assertIn("printable address", warning)

    def test_landing_page_copy_and_previews(self):
        logo = self.ws / "kit" / "logo" / "lockup.svg"
        text = logo.read_text(encoding="utf-8")
        extra = ('<defs><linearGradient id="bg"><stop offset="0" stop-color="#ffffff"/>'
                 '<stop offset="1" stop-color="#000000"/></linearGradient></defs>'
                 '<rect x="0" y="0" width="1" height="1" fill="url(#bg)"/>')
        logo.write_text(text.replace("</svg>", extra + "</svg>"), encoding="utf-8")
        packages.start(self.ws, "landing-page", "landing-r01", [str(self.screen)],
                       copy_file=str(self.copy_file))
        with mock.patch("vistelier.render.html_to_png", side_effect=self.fake_png):
            first = packages.finish(self.ws, "landing-page")
            self.assertIn("deliveries/landing/index.html", first["files"])
            self.assertTrue(any(p.endswith("landing-desktop.png") for p in first["previews"]))
            packages.approve(self.ws, "landing-page", "Yes, the page")
        page = (self.ws / "deliveries" / "landing" / "index.html").read_text(encoding="utf-8")
        self.assertIn("A clearer way to test", page)
        self.assertIn("A quiet interface", page)
        self.assertIn("Why it works", page)
        self.assertIn("Take a closer look", page)
        self.assertIn('<section id="features" class="features"><div class="wrap">', page)
        self.assertIn("https://example.com", page)
        self.assertIn("assets/logo.svg", page)
        self.assertIn("assets/screenshot.png", page)
        self.assertIn('alt="Screenshot of Example Project"', page)
        self.assertIn('rel="icon"', page)
        self.assertIn("assets/favicon.svg", page)
        self.assertIn("assets/link-preview.png", page)
        self.assertIn('property="og:image"', page)
        self.assertIn("https://example.com/assets/link-preview.png", page)
        cleaned = (self.ws / "deliveries" / "landing" / "assets" / "logo.svg").read_text(
            encoding="utf-8")
        self.assertIn("v1-bg", cleaned)
        self.assertTrue((self.ws / "deliveries" / "landing" / "assets" / "fonts" /
                         "ExampleSans-Regular.ttf").is_file())
        self.assertTrue((self.ws / "deliveries" / "landing" / "README.md").is_file())
        self.assertEqual(load_state(self.ws)["packages"][-1]["status"], "done")
        self.assertTrue((self.ws / "work" / "landing-r01" / "preview" /
                         "landing-phone.png").is_file())

    def test_cli_landing_start_accepts_copy(self):
        code, out = run_cli("package", "start", "landing-page", "--round", "landing-cli",
                            "--copy", str(self.copy_file), cwd=self.root)
        self.assertEqual((code, out["ok"]), (0, True))
        data = json.loads((self.ws / "work" / "landing-cli" / "package.json").read_text())
        self.assertEqual(data["copy"], "inputs/copy.json")
        self.assertTrue((self.ws / "work" / "landing-cli" / "inputs" / "copy.json").is_file())

    def test_landing_page_needs_copy(self):
        with self.assertRaises(UserError) as cm:
            packages.start(self.ws, "landing-page", "landing-r01")
        self.assertIn("copy", str(cm.exception))
        bad = {"headline": "", "points": ["One"]}
        self.copy_file.write_text(json.dumps(bad), encoding="utf-8")
        with self.assertRaises(UserError):
            packages.start(self.ws, "landing-page", "landing-r02",
                           copy_file=str(self.copy_file))

    def test_one_page_pdf_is_a_single_a4_page(self):
        packages.start(self.ws, "one-page-pdf", "print-r01", [str(self.screen)],
                       copy_file=str(self.copy_file))

        def fake_pdf(html, pdf):
            Path(pdf).write_bytes(b"%PDF-1.4\n% fake\n" + b"x" * 80)

        with mock.patch("vistelier.render.html_to_pdf", side_effect=fake_pdf), \
                mock.patch("vistelier.render.pdf_info",
                           return_value={"pages": 1, "first_page_pt": [595.28, 841.89]}), \
                mock.patch("vistelier.render.html_to_png", side_effect=self.fake_png):
            result = packages.finish(self.ws, "one-page-pdf")
            self.assertIn("deliveries/print/one-page.pdf", result["files"])
            packages.approve(self.ws, "one-page-pdf", "Yes, the page")
        self.assertTrue((self.ws / "deliveries" / "print" / "one-page.pdf").is_file())
        page = (self.ws / "deliveries" / "print" / "README.md").read_text(encoding="utf-8")
        self.assertIn("A4", page)
        self.assertIn("office-print", page)
        self.assertTrue((self.ws / "work" / "print-r01" / "preview" /
                         "one-page-a4.png").is_file())
        source = (self.ws / "work" / "print-r01" / "print" /
                  "one-page.html").read_text(encoding="utf-8")
        self.assertIn("Why it works", source)
        self.assertIn('<p class="url">https://example.com</p>', source)
        self.assertIn('alt="Screenshot of Example Project"', source)
        self.assertEqual(load_state(self.ws)["packages"][-1]["status"], "done")

    def test_pdf_warns_when_the_cta_has_no_printable_address(self):
        copy = dict(COPY)
        copy["cta_url"] = "#"
        path = self.root / "copy-placeholder.json"
        path.write_text(json.dumps(copy), encoding="utf-8")
        packages.start(self.ws, "one-page-pdf", "print-r01", [str(self.screen)],
                       copy_file=str(path))

        def fake_pdf(html, pdf):
            Path(pdf).write_bytes(b"%PDF-1.4\n% fake\n" + b"x" * 80)

        with mock.patch("vistelier.render.html_to_pdf", side_effect=fake_pdf), \
                mock.patch("vistelier.render.pdf_info",
                           return_value={"pages": 1, "first_page_pt": [595.28, 841.89]}), \
                mock.patch("vistelier.render.html_to_png", side_effect=self.fake_png):
            result = packages.finish(self.ws, "one-page-pdf")
        self.assertTrue(any("printable address" in w for w in result["warnings"]))
        source = (self.ws / "work" / "print-r01" / "print" /
                  "one-page.html").read_text(encoding="utf-8")
        self.assertNotIn('<p class="url">', source)

    def test_motion_video_makes_square_then_wide(self):
        logo = self.ws / "kit" / "logo" / "lockup-inverse.svg"
        text = logo.read_text(encoding="utf-8")
        extra = ('<defs><linearGradient id="bg"><stop offset="0" stop-color="#ffffff"/>'
                 '<stop offset="1" stop-color="#000000"/></linearGradient></defs>'
                 '<rect x="0" y="0" width="1" height="1" fill="url(#bg)"/>')
        logo.write_text(text.replace("</svg>", extra + "</svg>"), encoding="utf-8")
        packages.start(self.ws, "motion-video", "motion-r01")

        def fake_svg(svg, png, width, height):
            write_png(Path(png), 2, 2)

        def fake_video(frames, fps, out):
            Path(out).write_bytes(b"fake mp4" * 20)

        def fake_info(path):
            name = Path(path).name
            width = 1920 if "wide" in name else 1080
            height = 1080
            return {"streams": [{"width": width, "height": height,
                                 "codec_name": "h264"}],
                    "format": {"duration": "4.0"}}

        with mock.patch("vistelier.render.svg_to_png", side_effect=fake_svg), \
                mock.patch("vistelier.render.frames_to_video", side_effect=fake_video), \
                mock.patch("vistelier.render.video_info", side_effect=fake_info):
            first = packages.finish(self.ws, "motion-video")
            self.assertIn("deliveries/motion/logo-loop-square.mp4", first["files"])
            packages.approve(self.ws, "motion-video", "Yes, the loop")
        self.assertTrue((self.ws / "deliveries" / "motion" /
                         "logo-loop-square.mp4").is_file())
        self.assertTrue((self.ws / "deliveries" / "motion" /
                         "logo-loop-wide.mp4").is_file())
        self.assertTrue((self.ws / "deliveries" / "motion" /
                         "poster-square.png").is_file())
        self.assertTrue((self.ws / "deliveries" / "motion" / "README.md").is_file())
        frames = self.ws / "work" / "motion-r01" / "motion" / "frames"
        for size in ("motion-square", "motion-wide"):
            # only the key frames stay: a field run kept 192 frames, about 27 MB
            self.assertEqual(sorted(p.name for p in (frames / size).iterdir()),
                             ["frame-0001.svg", "frame-0049.svg", "frame-0096.svg"], size)
        frame = (frames / "motion-square" / "frame-0049.svg").read_text(encoding="utf-8")
        self.assertIn("<svg", frame)
        self.assertIn("url(#bg)", frame)
        self.assertIn("v1-bg", frame)
        self.assertEqual(load_state(self.ws)["packages"][-1]["status"], "done")

    def test_motion_refuses_frames_through_a_link_and_prunes_only_frames(self):
        from vistelier import motion
        packages.start(self.ws, "motion-video", "motion-r01")
        outside = self.root / "outside"
        outside.mkdir()
        (outside / "frame-0002.svg").write_text("keep", encoding="utf-8")
        (self.ws / "work" / "motion-r01" / "motion").symlink_to(outside, target_is_directory=True)
        with self.assertRaises(UserError) as cm:
            motion.build(self.ws, "motion-r01", "motion-video")
        self.assertIn("is a link", str(cm.exception))
        self.assertEqual((outside / "frame-0002.svg").read_text(encoding="utf-8"), "keep")
        folder = self.root / "frames"
        folder.mkdir()
        for name in ("frame-0001.svg", "frame-0002.svg", "frame-0002.png", "notes.txt"):
            (folder / name).write_text("x", encoding="utf-8")
        (folder / "frame-0003.svg").symlink_to(outside / "frame-0002.svg")
        motion._prune_frames(folder)
        self.assertEqual(sorted(p.name for p in folder.iterdir()),
                         ["frame-0001.svg", "frame-0003.svg", "notes.txt"])
        self.assertTrue((outside / "frame-0002.svg").is_file())

    def test_motion_never_writes_through_a_link_in_the_frames_folder(self):
        from vistelier import motion
        packages.start(self.ws, "motion-video", "motion-r01")
        target = self.root / "victim.txt"
        target.write_text("untouched", encoding="utf-8")
        frames = self.ws / "work" / "motion-r01" / "motion" / "frames" / "motion-square"
        frames.mkdir(parents=True)
        (frames / "frame-0002.svg").symlink_to(target)

        def fake_svg(svg, png, width, height):
            write_png(Path(png), 2, 2)

        def fake_video(frames_dir, fps, out):
            Path(out).write_bytes(b"fake mp4" * 20)

        info = {"streams": [{"width": 1080, "height": 1080, "codec_name": "h264"}],
                "format": {"duration": "4.0"}}
        with mock.patch("vistelier.render.svg_to_png", side_effect=fake_svg), \
                mock.patch("vistelier.render.frames_to_video", side_effect=fake_video), \
                mock.patch("vistelier.render.video_info", return_value=info):
            motion.build(self.ws, "motion-r01", "motion-video")
        self.assertEqual(target.read_text(encoding="utf-8"), "untouched")
        self.assertFalse((frames / "frame-0002.svg").is_symlink())

    def test_motion_video_has_no_copy_file(self):
        with self.assertRaises(UserError):
            packages.start(self.ws, "motion-video", "motion-r01",
                           copy_file=str(self.copy_file))


if __name__ == "__main__":
    unittest.main()

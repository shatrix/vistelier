import os
import shutil
import struct
import unittest
import zlib
from pathlib import Path
from unittest import mock

from tests.helpers import temp_dir
from vistelier import qa, render
from vistelier.cli_util import UserError

SVG = ('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10" viewBox="0 0 10 10">'
       '<rect width="10" height="10" fill="#336699"/></svg>')


def tiny_png(size: int) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))
    row = b"\x00" + b"\x33\x66\x99\xff" * size
    return (qa.PNG_SIGNATURE
            + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(row * size))
            + chunk(b"IEND", b""))


class IcoTests(unittest.TestCase):
    def make(self, d: Path, sizes) -> Path:
        pngs = []
        for s in sizes:
            p = d / f"icon {s} ü.png"
            p.write_bytes(tiny_png(s))
            pngs.append(p)
        ico = d / "favicon.ico"
        render.write_ico(pngs, ico)
        return ico

    def test_roundtrip(self):
        with temp_dir() as t:
            ico = self.make(Path(t), [48, 16, 32])
            self.assertEqual(qa.check_ico(ico, [16, 32, 48], root=t), [])
            self.assertEqual(ico.read_bytes()[:6], b"\x00\x00\x01\x00\x03\x00")

    def test_same_bytes_twice_and_256(self):
        with temp_dir() as t:
            d = Path(t)
            a = self.make(d, [16, 256]).read_bytes()
            b = self.make(d, [16, 256]).read_bytes()
            self.assertEqual(a, b)
            self.assertEqual(qa.check_ico(d / "favicon.ico", [16, 256], root=t), [])

    def test_missing_size_and_truncated(self):
        with temp_dir() as t:
            ico = self.make(Path(t), [16, 32])
            self.assertTrue(qa.check_ico(ico, [16, 32, 48], root=t))
            data = ico.read_bytes()
            ico.write_bytes(data[:30])
            self.assertTrue(qa.check_ico(ico, [16, 32], root=t))
            ico.write_bytes(b"nope" * 20)
            self.assertTrue(qa.check_ico(ico, [16], root=t))
            self.assertTrue(qa.check_ico(Path(t) / "none.ico", [16], root=t))

    def test_outside_root(self):
        with temp_dir() as t, temp_dir() as other:
            ico = self.make(Path(other), [16])
            self.assertTrue(qa.check_ico(ico, [16], root=t))


class RsvgTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("rsvg-convert"), "rsvg-convert not installed")
    def test_svg_to_png(self):
        with temp_dir() as t:
            svg, png = Path(t) / "a b ü.svg", Path(t) / "out ü.png"
            svg.write_text(SVG, encoding="utf-8")
            render.svg_to_png(svg, png, 64, 64)
            self.assertEqual(qa.png_size(png), (64, 64))

    @unittest.skipUnless(shutil.which("rsvg-convert"), "rsvg-convert not installed")
    def test_dash_named_relative_input(self):
        with temp_dir() as t:
            (Path(t) / "-x.svg").write_text(SVG, encoding="utf-8")
            old = os.getcwd()
            os.chdir(t)
            try:
                render.svg_to_png(Path("-x.svg"), Path("-o.png"), 32, 32)
            finally:
                os.chdir(old)
            self.assertEqual(qa.png_size(Path(t) / "-o.png"), (32, 32))

    def test_symlink_destination_and_stale_part(self):
        with temp_dir() as t:
            d = Path(t)
            victim = d / "victim.txt"
            victim.write_text("keep")
            src = d / "a.png"
            src.write_bytes(tiny_png(16))
            (d / "out.ico").symlink_to(victim)
            with self.assertRaises(UserError):
                render.write_ico([src], d / "out.ico")
            (d / "ok.ico.part").symlink_to(victim)
            render.write_ico([src], d / "ok.ico")
            self.assertEqual(victim.read_text(), "keep")
            self.assertEqual(qa.check_ico(d / "ok.ico", [16], root=t), [])
            if shutil.which("rsvg-convert"):
                svg = d / "a.svg"
                svg.write_text(SVG, encoding="utf-8")
                (d / "o.png").symlink_to(victim)
                with self.assertRaises(UserError):
                    render.svg_to_png(svg, d / "o.png", 8, 8)
                (d / "p.png.part").symlink_to(victim)
                render.svg_to_png(svg, d / "p.png", 8, 8)
                self.assertEqual(victim.read_text(), "keep")

    def test_outputs_are_world_readable(self):
        with temp_dir() as t:
            d = Path(t)
            src = d / "a.png"
            src.write_bytes(tiny_png(16))
            render.write_ico([src], d / "o.ico")
            self.assertEqual((d / "o.ico").stat().st_mode & 0o777, 0o644)
            if shutil.which("rsvg-convert"):
                svg = d / "a.svg"
                svg.write_text(SVG, encoding="utf-8")
                render.svg_to_png(svg, d / "o.png", 8, 8)
                self.assertEqual((d / "o.png").stat().st_mode & 0o777, 0o644)

    def test_ico_bad_offset_or_data(self):
        with temp_dir() as t:
            ico = Path(t) / "i.ico"
            png = tiny_png(16)
            for offset, body in ((0, png), (22, b"x" * len(png))):
                hdr = struct.pack("<HHH", 0, 1, 1) + struct.pack("<BBBBHHII", 16, 16, 0, 0, 1, 32, len(png), offset)
                ico.write_bytes(hdr + body)
                self.assertTrue(qa.check_ico(ico, [16], root=t))

    @unittest.skipUnless(shutil.which("rsvg-convert"), "rsvg-convert not installed")
    def test_bad_svg_names_file(self):
        with temp_dir() as t:
            svg = Path(t) / "broken.svg"
            svg.write_text("not svg", encoding="utf-8")
            with self.assertRaises(UserError) as cm:
                render.svg_to_png(svg, Path(t) / "o.png", 8, 8)
            self.assertIn("broken.svg", str(cm.exception))

    def test_missing_tool(self):
        with temp_dir() as empty, mock.patch.dict(os.environ, {"PATH": empty}):
            self.assertIsNone(render.rsvg_path())
            with self.assertRaises(UserError) as cm:
                render.require_rsvg()
            self.assertIn("apt install librsvg2-bin", str(cm.exception))
            self.assertIn("rsvg-convert is not installed", str(cm.exception))


if __name__ == "__main__":
    unittest.main()

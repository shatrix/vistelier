import json
import os
import shutil
import struct
import unittest
import zlib
from pathlib import Path

from tests.helpers import ROOT, run_cli, temp_dir
from vistelier import lint, qa
from vistelier.workspace import init_workspace

VALID = ROOT / "tests" / "fixtures" / "brand" / "valid.json"


def png_bytes(w: int, h: int) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))
    raw = b"".join(b"\x00" + b"\x00\x00\x00" * w for _ in range(h))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


class QaTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def write(self, name: str, data) -> Path:
        p = self.root / name
        p.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
        return p

    def test_png_size(self):
        self.assertEqual(qa.png_size(self.write("a.png", png_bytes(3, 2))), (3, 2))

    def test_check_png_reports_width(self):
        p = self.write("a.png", png_bytes(3, 2))
        problems = qa.check_png(p, 4, 2)
        self.assertEqual(len(problems), 1)
        self.assertIn("width is 3, expected 4", problems[0])
        self.assertEqual(qa.check_png(p, 3, 2), [])

    def test_check_png_rejects_non_png(self):
        p = self.write("b.png", b"x" * 200)
        self.assertTrue(qa.check_png(p, None, None))

    def test_check_file(self):
        self.assertTrue(qa.check_file(self.root / "missing.svg"))
        self.assertTrue(qa.check_file(self.write("tiny.svg", "<svg/>")))
        self.assertEqual(qa.check_file(self.write("ok.svg", "x" * 100)), [])

    def test_svg_colours(self):
        p = self.write("c.svg", '<svg><rect fill="#abc" style="stroke:rgb(255,0,0)"/>'
                       '<rect fill="none" stroke="currentColor"/><rect fill="url(#g)"/>'
                       '<rect fill="transparent"/></svg>')
        self.assertEqual(qa.svg_colours(p), {"#AABBCC", "#FF0000"})

    def test_svg_has_text(self):
        self.assertTrue(qa.svg_has_text(self.write("t.svg", "<svg><text x='1'>Hi</text></svg>")))
        self.assertFalse(qa.svg_has_text(self.write("p.svg", "<svg><path d='M0 0'/></svg>")))

    def test_symlink_not_read(self):
        outside = self.write("outside.svg", "<svg><text>x</text></svg>")
        ws = self.root / "proj"
        ws.mkdir()
        link = ws / "link.svg"
        os.symlink(outside, link)
        problems = qa.check_file(link, root=ws)
        self.assertTrue(any("symlink" in p for p in problems))
        with self.assertRaises(qa.Unreadable):
            qa.svg_has_text(link)

    def test_oversize_skipped(self):
        p = self.write("big.svg", "x" * 100)
        old = qa.MAX_BYTES
        qa.MAX_BYTES = 50
        self.addCleanup(setattr, qa, "MAX_BYTES", old)
        self.assertTrue(any("20 MB" in x for x in qa.check_file(p)))


class ExtractionTests(unittest.TestCase):
    def test_no_false_positives(self):
        for text in ('<svg><use xlink:href="#face"/></svg>', '<p>Ticket: #123</p>',
                     '<a href="#bad">x</a>', '<rect data-fill="#ABCDEF"/>',
                     '<p data-style="color:#ABCDEF">x</p>'):
            self.assertEqual(qa.colours_in(text), set(), text)
        self.assertEqual(qa.colours_in("a:not(#bad){margin:0} #face{top:1px}", css=True), set())
        self.assertEqual(qa.colours_in("/* color:#abcdef */ a{margin:0}", css=True), set())

    def test_css_contexts_found(self):
        self.assertEqual(qa.colours_in("<style>.a:hover{color:#f0f}</style>"), {"#FF00FF"})
        self.assertEqual(qa.colours_in('<p style="background: #123">x</p>'), {"#112233"})
        self.assertEqual(qa.colours_in('<rect fill="rgb(1,2,3)"/>'), {"#010203"})
        self.assertEqual(qa.colours_in("a:not(#bad){color:#0f0}", css=True), {"#00FF00"})

    def test_linear_time(self):
        import time
        cases = ["a" * 200000, ".a{margin:0;padding:0;font:12px a,b;color:#fff}" * 100000, "<p style='" * 400000,
                 "<rect fill=" * 400000, "{" * 2000000, "<style>" * 500000]
        for text in cases:
            for css in (False, True):
                t = time.monotonic()
                qa.colours_in(text, css=css)
                self.assertLess(time.monotonic() - t, 3.0, text[:12])


class LintTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.ws = init_workspace(self.root)
        shutil.copy(VALID, self.ws / "brand.json")

    def test_finds_then_clears(self):
        f = self.ws / "deliveries" / "x.svg"
        f.write_text('<svg><rect fill="#FF00FF"/><rect fill="#12263a"/></svg>', encoding="utf-8")
        self.assertEqual(lint.lint_workspace(self.ws),
                         ["deliveries/x.svg: #FF00FF is not a brand colour"])
        f.write_text('<svg><rect fill="#12263A"/></svg>', encoding="utf-8")
        self.assertEqual(lint.lint_workspace(self.ws), [])

    def test_css_html_and_dedupe(self):
        (self.ws / "kit" / "guidelines" / "a.css").write_text(
            "#header a:hover{color:#f0f;border:1px solid rgb(1,2,3)} p{color:#F0F}",
            encoding="utf-8")
        (self.ws / "deliveries" / "p.html").write_text(
            '<a href="#abc">x</a><p style="background:#0B5FFF">', encoding="utf-8")
        self.assertEqual(lint.lint_workspace(self.ws), [
            "kit/guidelines/a.css: #010203 is not a brand colour",
            "kit/guidelines/a.css: #FF00FF is not a brand colour"])

    def test_tokens_ignored(self):
        (self.ws / "kit" / "tokens" / "t.css").write_text(":root{--x:#ABCDEF;color:#ABCDEF}",
                                                         encoding="utf-8")
        self.assertEqual(lint.lint_workspace(self.ws), [])

    def test_white_black_only_if_declared(self):
        (self.ws / "deliveries" / "w.svg").write_text('<svg><rect fill="#000"/></svg>',
                                                      encoding="utf-8")
        self.assertEqual(len(lint.lint_workspace(self.ws)), 1)
        (self.ws / "deliveries" / "w.svg").write_text('<svg><rect fill="#fff"/></svg>',
                                                      encoding="utf-8")
        self.assertEqual(lint.lint_workspace(self.ws), [])  # surface is #FFFFFF

    def test_mask_colours_ignored(self):
        knockout = ('<svg xmlns="http://www.w3.org/2000/svg"><defs><mask id="k">'
                    '<rect width="10" height="10" fill="#FFF"/><circle r="3" fill="#000"/>'
                    '</mask><MASK id="u"><rect fill="#000000"/></MASK></defs>'
                    '<rect width="10" height="10" fill="#12263A" mask="url(#k)"/></svg>')
        (self.ws / "kit" / "logo" / "k.svg").write_text(knockout, encoding="utf-8")
        self.assertEqual(lint.lint_workspace(self.ws), [])
        outside = knockout.replace("<defs>", '<rect fill="#000"/><defs>')
        (self.ws / "kit" / "logo" / "k.svg").write_text(outside, encoding="utf-8")
        self.assertEqual(lint.lint_workspace(self.ws),
                         ["kit/logo/k.svg: #000000 is not a brand colour"])
        # only SVG files: a mask tag written in an HTML page is not skipped
        (self.ws / "kit" / "logo" / "k.svg").unlink()
        (self.ws / "deliveries" / "p.html").write_text(
            '<p>&lt;mask&gt;</p><mask><b style="color:#000"></b></mask>', encoding="utf-8")
        self.assertEqual(lint.lint_workspace(self.ws),
                         ["deliveries/p.html: #000000 is not a brand colour"])

    def test_symlinks_reported_not_read(self):
        outside = self.root / "outside.svg"
        outside.write_text('<svg><rect fill="#123456"/></svg>', encoding="utf-8")
        os.symlink(outside, self.ws / "deliveries" / "l.svg")
        outdir = self.root / "outdir"
        outdir.mkdir()
        (outdir / "d.svg").write_text('<svg><rect fill="#654321"/></svg>', encoding="utf-8")
        os.symlink(outdir, self.ws / "kit" / "linkdir")
        findings = lint.lint_workspace(self.ws)
        self.assertEqual(len(findings), 2)
        self.assertTrue(all("symlink" in x for x in findings))
        self.assertFalse(any("#" in x for x in findings))

    def test_oversize_finding(self):
        (self.ws / "deliveries" / "big.svg").write_text("x" * 100, encoding="utf-8")
        old = lint.qa.MAX_BYTES
        lint.qa.MAX_BYTES = 50
        self.addCleanup(setattr, lint.qa, "MAX_BYTES", old)
        self.assertEqual(lint.lint_workspace(self.ws),
                         ["deliveries/big.svg: skipped, larger than 20 MB"])


class CliTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.ws = init_workspace(self.root)
        shutil.copy(VALID, self.ws / "brand.json")

    def test_qa_exit_codes(self):
        (self.root / "a.png").write_bytes(png_bytes(3, 2) + b"\x00" * 100)
        (self.root / "b.svg").write_text("<svg><path/></svg>" + " " * 60, encoding="utf-8")
        code, out = run_cli("qa", "a.png", "b.svg", "--no-text", cwd=self.root)
        self.assertEqual((code, out["ok"], out["results"]), (0, True, {"a.png": [], "b.svg": []}))
        code, out = run_cli("qa", "a.png", "--width", "9", cwd=self.root)
        self.assertEqual(code, 1)
        self.assertTrue(out["ok"])
        self.assertEqual(len(out["results"]["a.png"]), 1)
        (self.root / "t.svg").write_text("<svg><text>x</text></svg>" + " " * 60, encoding="utf-8")
        code, out = run_cli("qa", "t.svg", "--no-text", cwd=self.root)
        self.assertEqual(code, 1)
        code, out = run_cli("qa", "t.svg", cwd=self.root)
        self.assertEqual(code, 0)

    def test_qa_outside_project_refused(self):
        outside = self.root.parent / "vst-qa-outside.svg"
        outside.write_text("<svg>" + " " * 80 + "</svg>", encoding="utf-8")
        self.addCleanup(outside.unlink)
        code, out = run_cli("qa", str(outside), cwd=self.root)
        self.assertEqual(code, 1)
        self.assertTrue(any("outside" in p for p in out["results"][str(outside)]))

    def test_qa_symlink_and_oversize(self):
        real = self.root / "real.svg"
        real.write_text("<svg>" + " " * 80 + "</svg>", encoding="utf-8")
        os.symlink(real, self.root / "link.svg")
        code, out = run_cli("qa", "link.svg", cwd=self.root)
        self.assertEqual(code, 1)
        self.assertEqual(out["results"]["link.svg"], [qa.SYMLINK])
        with open(self.root / "big.svg", "wb") as f:
            f.truncate(21 * 1024 * 1024)
        code, out = run_cli("qa", "big.svg", cwd=self.root)
        self.assertEqual((code, out["results"]["big.svg"]), (1, [qa.TOO_BIG]))

    def test_qa_ico_checked_as_ico(self):
        (self.root / "bad.ico").write_bytes(b"\x89PNG" + b"\x00" * 100)
        code, out = run_cli("qa", "bad.ico", cwd=self.root)
        self.assertEqual((code, out["results"]), (1, {"bad.ico": ["not an ICO file"]}))

    def test_qa_relative_to_project(self):
        (self.root / "a.svg").write_text("<svg>" + " " * 80 + "</svg>", encoding="utf-8")
        with temp_dir() as other:
            code, out = run_cli("qa", "a.svg", "--project", str(self.root), cwd=Path(other))
            self.assertEqual((code, out["results"]), (0, {"a.svg": []}))

    def test_qa_accepts_workspace_root_and_cwd_forms(self):
        out_dir = self.ws / "deliveries" / "launch"
        out_dir.mkdir(parents=True)
        (out_dir / "x.svg").write_text("<svg>" + " " * 80 + "</svg>", encoding="utf-8")
        # the form used in the guides, from the project root
        rel = f"{self.ws.name}/deliveries/launch/x.svg"
        code, out = run_cli("qa", rel, cwd=self.root)
        self.assertEqual((code, out["results"]), (0, {rel: []}))
        # a path relative to a folder inside the project, with --project pointing at the root
        code, out = run_cli("qa", "x.svg", "--project", str(self.root), cwd=out_dir)
        self.assertEqual((code, out["results"]), (0, {"x.svg": []}))
        # a path relative to the workspace folder itself
        code, out = run_cli("qa", "deliveries/launch/x.svg", "--project", str(self.root),
                            cwd=self.ws)
        self.assertEqual((code, out["results"]), (0, {"deliveries/launch/x.svg": []}))
        # --project naming the workspace, as the first form
        code, out = run_cli("qa", rel, "--project", str(self.ws), cwd=self.root)
        self.assertEqual(code, 0, out)

    def test_qa_cwd_form_keeps_root_confinement(self):
        with temp_dir() as other:
            (Path(other) / "o.svg").write_text("<svg>" + " " * 80 + "</svg>", encoding="utf-8")
            code, out = run_cli("qa", "o.svg", "--project", str(self.root), cwd=Path(other))
            self.assertEqual(code, 1)
            self.assertTrue(any("outside" in p for p in out["results"]["o.svg"]))

    def test_lint_exit_codes(self):
        f = self.ws / "deliveries" / "x.svg"
        f.write_text('<svg><rect fill="#FF00FF"/></svg>', encoding="utf-8")
        code, out = run_cli("lint", cwd=self.root)
        self.assertEqual(code, 1)
        self.assertEqual(out, {"ok": True,
                               "findings": ["deliveries/x.svg: #FF00FF is not a brand colour"]})
        f.write_text('<svg><rect fill="#12263A"/></svg>', encoding="utf-8")
        code, out = run_cli("lint", cwd=self.root)
        self.assertEqual((code, out), (0, {"ok": True, "findings": []}))

    def test_lint_without_workspace(self):
        with temp_dir() as d:
            code, out = run_cli("lint", cwd=Path(d))
            self.assertEqual((code, out["ok"]), (1, False))


if __name__ == "__main__":
    unittest.main()

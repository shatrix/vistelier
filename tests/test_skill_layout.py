import os
import re
import unittest
from pathlib import Path

from tests.helpers import ROOT, run_cli, temp_dir

SKILL = ROOT / "skills" / "vistelier"


def front_matter() -> dict:
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    block = re.match(r"---\n(.*?)\n---\n", text, re.S)
    assert block, "SKILL.md has no front matter"
    fields = {}
    for line in block.group(1).splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip()
    return fields


class SkillLayoutTests(unittest.TestCase):
    def test_front_matter(self):
        fm = front_matter()
        self.assertEqual(fm["name"], "vistelier")
        raw = fm["description"]
        self.assertIn(raw[:1], "'\"", "description must be quoted")
        desc = raw[1:-1] if raw[-1:] == raw[:1] else raw
        self.assertTrue(0 < len(desc) < 1024)
        self.assertIn("Vistelier skill", desc)
        self.assertIn("app icon", desc)
        try:
            import yaml
        except ImportError:
            return
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        parsed = yaml.safe_load(re.match(r"---\n(.*?)\n---\n", text, re.S).group(1))
        self.assertEqual(parsed["name"], "vistelier")
        self.assertEqual(parsed["description"], desc)

    def test_no_symlinks(self):
        for dirpath, dirs, files in os.walk(SKILL):
            for name in dirs + files:
                self.assertFalse(os.path.islink(os.path.join(dirpath, name)), name)

    def test_relative_links_resolve(self):
        root = SKILL.resolve()
        for path in SKILL.rglob("*.md"):
            for target in re.findall(r"\]\(([^)\s]+)\)", path.read_text(encoding="utf-8")):
                if target.startswith(("http://", "https://", "#")):
                    continue
                resolved = (path.parent / target.split("#")[0]).resolve()
                self.assertTrue(resolved.exists(), f"{path}: {target}")
                self.assertTrue(resolved.is_relative_to(root), f"{path}: {target}")

    def test_studio_lead(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertLess(len(text.splitlines()), 250)
        for cmd in ("version", "init", "tokens", "lock", "unlock", "check", "status", "step",
                    "decide", "scan", "env", "board", "qa", "lint", "start", "brand", "round",
                    "review", "critique", "kit", "handover", "package", "capture", "apply"):
            self.assertIn(f"vst.py {cmd}", text, cmd)
        for step in ("hello", "discovery", "taste", "brief", "directions", "logo", "system",
                     "packages", "handover"):
            self.assertIn(f"`{step}`", text, step)
        self.assertIn("references/method/journey.md", text)
        self.assertTrue((SKILL / "references" / "method" / "journey.md").is_file())
        self.assertIn("no finalize", text.lower())

    def test_no_figma_or_generation_words(self):
        files = [SKILL / "SKILL.md", *sorted((SKILL / "references").rglob("*.md"))]
        banned = ("generate an image", "image generation", "text-to-image", "prompt for")
        for path in files:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("figma", text.replace("not Figma", "").lower(), str(path))
            for phrase in banned:
                self.assertNotIn(phrase, text.lower(), f"{path}: {phrase}")

    def test_desk_guides(self):
        refs = SKILL / "references"
        guides = ("desks/strategy.md", "desks/identity.md", "desks/launch.md",
                  "library/logo-methods.md", "library/colour.md", "quality/critique.md")
        for rel in guides:
            text = (refs / rel).read_text(encoding="utf-8")
            self.assertTrue(30 < len(text.splitlines()) < 200, rel)
        identity = (refs / "desks/identity.md").read_text(encoding="utf-8")
        from vistelier import launch
        for name in launch.REQUIRED + launch.OPTIONAL + ("tagline",):
            self.assertIn(f"`{name}`", identity, name)
        self.assertIn("--outline-text", identity)
        critique = (refs / "quality/critique.md").read_text(encoding="utf-8")
        self.assertRegex(critique, r"```\nVerdict: (ready|fix)\n")
        for banned in ("purple-blue tech gradient", "Inter, Poppins or Montserrat",
                       "cream and terracotta", "glassmorphism", "the literal object as logo",
                       "a hidden letter in a circle", "generic SaaS dashboard heroes",
                       "stock-looking 3D blobs"):
            self.assertIn(banned, identity, banned)
        for test in ("Swap test", "Squint and small test", "Read-fresh test", "Neighbour test",
                     "Story test"):
            self.assertIn(f"**{test}**", identity, test)
            self.assertIn(f"**{test}**", critique, test)
        colour = (refs / "library/colour.md").read_text(encoding="utf-8")
        from vistelier import palette
        for mood in palette.MOODS:
            self.assertIn(f"`{mood}`", colour, mood)
        launch_text = (refs / "desks/launch.md").read_text(encoding="utf-8")
        for file in launch.INFO:
            self.assertIn(file, launch_text.replace("` / `", "`\n`"), file)
        self.assertIn("vst.py export launch", launch_text)

    def test_quick_path(self):
        refs = SKILL / "references"
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("references/method/quick-path.md", skill)
        for cmd in ("palette", "fonts find", "fonts fetch", "sheet", "export launch",
                    "start", "step"):
            self.assertIn(f"vst.py {cmd}", skill, cmd)
        self.assertIn("--mode", skill)
        quick = (refs / "method" / "quick-path.md").read_text(encoding="utf-8")
        self.assertTrue(30 < len(quick.splitlines()) < 250)
        order = ("decide --gate taste", "decide --gate brief", "decide --gate directions",
                 "decide --gate logo", "decide --gate system",
                 "decide --gate packages --chosen launch-essentials")
        last = -1
        for gate in order:
            at = quick.find(gate, last + 1)
            self.assertGreater(at, last, gate)
            last = at
        for needle in ("quick path", "palette --write", "--role", "tokens --approved",
                       "lock colors", "lock logo", "lock typography", "export launch",
                       "vst.py sheet", "critique.md", "--mode full", "install_commands",
                       "logo.clear_space", "logo.min_size_px", "you decide", "--yes",
                       "rsvg-convert -o kit/logo/<name>.png",
                       "rsvg-convert -f pdf -o kit/logo/<name>.pdf",
                       "vst.py step system --question", "I recommend approving; you decide",
                       "vst.py kit draft", "vst.py kit check", "vst.py kit approve",
                       "vst.py round new", "vst.py review", "vst.py critique",
                       "decide --gate system", "decide --gate packages --chosen launch-essentials"):
            self.assertIn(needle, quick, needle)
        # draft before the client's yes; approval checks, locks and the real export after it
        draft = quick.find("vst.py export launch --draft")
        yes = quick.find("**When the client says yes**")
        self.assertGreater(draft, 0)
        self.assertLess(draft, yes)
        for needle in ("tokens --approved", "lock colors", "lock logo", "lock typography"):
            self.assertGreater(quick.find(needle), yes, needle)
        self.assertLess(quick.find("lock logo"), quick.rfind("vst.py export launch"))
        self.assertLess(quick.find("vst.py sheet system-r01 --brand"), yes)
        # names and fonts are planned before any mark, and samples come after the marks
        plan, marks = quick.find("vst.py directions plan"), quick.find("Draw three different marks")
        self.assertGreater(plan, 0)
        self.assertLess(plan, marks)
        self.assertLess(marks, quick.find("vst.py directions sample"))
        self.assertLess(quick.find("round new"), quick.find("round finish"))
        for needle in ("text.addFontFiles", "~/.fonts", "VectorCraft's own font library",
                       "warnings"):
            self.assertIn(needle, (refs / "desks" / "identity.md").read_text(encoding="utf-8"),
                          needle)
        self.assertLess(quick.find("palette --mood calm --write"), quick.find("Logo variants and rules"))
        self.assertLess(quick.find("rsvg-convert -o"), quick.find("vst.py lock logo"))
        self.assertLess(quick.find("palette --write"), quick.find("lock colors"))
        for guide in ("strategy.md", "identity.md", "launch.md", "logo-methods.md",
                      "colour.md", "fonts.md", "critique.md"):
            self.assertIn(guide, quick, guide)
        journey = (refs / "method" / "journey.md").read_text(encoding="utf-8")
        self.assertIn("quick-path.md", journey.split("## Step notes")[0])
        board = (refs / "method" / "board.md").read_text(encoding="utf-8")
        for needle in ("sheet", "Verdict: ready", "svg"):
            self.assertIn(needle, board, needle)
        self.assertNotIn("arrives in Phase 1", skill)
        self.assertIn("no finalize", quick.lower())

    def test_after_kit_packages_are_current(self):
        def flat(path: Path) -> str:
            return " ".join(path.read_text(encoding="utf-8").split())

        skill = flat(SKILL / "SKILL.md")
        journey = flat(SKILL / "references" / "method" / "journey.md")
        quick = flat(SKILL / "references" / "method" / "quick-path.md")
        for name in ("apply the brand", "branded screenshots", "social posts",
                     "landing page", "one-page PDF", "motion video"):
            self.assertIn(name, skill, name)
            self.assertIn(name, journey, name)
        self.assertNotIn("landing pages and other project types are not available yet", journey)
        self.assertNotIn("arrives in Phase", skill)
        self.assertIn("mobile app-store screenshot sizes", skill)
        self.assertIn("mobile app-store screenshot sizes", quick)

    def test_artcraft_skill_named_not_linked(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("`../artcraft/SKILL.md`", text)
        self.assertNotRegex(text, r"\]\([^)]*artcraft")

    def test_version_cmd(self):
        with temp_dir() as d:
            self.assertEqual(run_cli("version", cwd=Path(d)),
                             (0, {"ok": True, "version": "0.4.0"}))

    def test_bad_json_message(self):
        from vistelier import cli_util
        with temp_dir() as d:
            p = Path(d) / "x.json"
            p.write_text('{"a": }', encoding="utf-8")
            with self.assertRaises(cli_util.UserError) as ctx:
                cli_util.read_json(p)
            self.assertIn("line 1", str(ctx.exception))


class PublicDocsTests(unittest.TestCase):
    def test_design_describes_the_bundled_artcraft_kit(self):
        text = " ".join((ROOT / "docs" / "design.md")
                        .read_text(encoding="utf-8").split())
        self.assertIn("bundled copy", text)
        self.assertNotIn("fetches a **pinned release**", text)
        self.assertNotIn("no copy kept in this repo", text)

    def test_readme_names_the_app_store_size_limit(self):
        text = " ".join((ROOT / "README.md")
                        .read_text(encoding="utf-8").split())
        self.assertIn("mobile app-store screenshot sizes", text)


if __name__ == "__main__":
    unittest.main()

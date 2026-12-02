"""Tests for install.sh, using the artcraft kit stub (no network)."""
import hashlib
import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

from tests.helpers import ROOT, temp_dir

INSTALL = ROOT / "install.sh"
STUB = ROOT / "tests" / "fixtures" / "artcraft-kit-stub"
BUNDLED = ROOT / "skills" / "artcraft"
TOOLS = ("awk sed grep tail mktemp dirname basename mkdir cp rm find chmod cat diff tr "
         "head wc sort printf echo test").split()
START = "<!-- vistelier-kit:start"


SH = shutil.which("sh")


def sh(*args, home=None, path=None):
    env = dict(os.environ)
    if home is not None:
        env["HOME"] = str(home)
    if path is not None:
        env["PATH"] = str(path)
    return subprocess.run([SH, str(INSTALL), *map(str, args)], capture_output=True,
                          text=True, encoding="utf-8", env=env)


class InstallTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.proj = self.tmp / "my project ü"
        self.proj.mkdir()

    def install(self, *extra):
        r = sh(self.proj, "--artcraft-kit", STUB, *extra)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        return r

    def test_install_copies_block_and_runs_stub(self):
        self.install()
        for d in (".agents", ".claude"):
            self.assertTrue((self.proj / d / "skills/vistelier/SKILL.md").is_file())
        text = (self.proj / "AGENTS.md").read_text(encoding="utf-8")
        self.assertEqual(text.count(START), 1)
        self.assertIn(".agents/skills/vistelier/SKILL.md", text)
        self.assertNotIn("{{SKILL_DIR}}", text)
        self.assertIn("branded screenshots", text)
        self.assertIn("social launch posts", text)
        self.assertIn("landing site", text)
        self.assertIn("never commit", text)
        ran = (self.proj / ".artcraft-stub-ran").read_text(encoding="utf-8").splitlines()
        self.assertEqual(ran, [str(self.proj)])

    def test_stub_gets_same_flags_not_vistelier_ones(self):
        self.install("--no-claude", "--also", "GEMINI.md")
        ran = (self.proj / ".artcraft-stub-ran").read_text(encoding="utf-8").splitlines()
        self.assertEqual(ran, [str(self.proj), "--no-claude", "--also", "GEMINI.md"])

    def test_second_install_keeps_one_block(self):
        self.install()
        self.install()
        text = (self.proj / "AGENTS.md").read_text(encoding="utf-8")
        self.assertEqual(text.count(START), 1)

    def test_also_file_gets_block(self):
        self.install("--also", "GEMINI.md")
        self.assertEqual((self.proj / "GEMINI.md").read_text(encoding="utf-8").count(START), 1)

    def test_no_claude(self):
        self.install("--no-claude")
        self.assertFalse((self.proj / ".claude/skills/vistelier").exists())
        self.assertTrue((self.proj / ".agents/skills/vistelier").is_dir())

    def test_no_artcraft_skips_stub(self):
        r = sh(self.proj, "--no-artcraft")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse((self.proj / ".artcraft-stub-ran").exists())

    def test_existing_different_artcraft_skill_is_kept(self):
        d = self.proj / ".agents/skills/artcraft"
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text("x", encoding="utf-8")
        r = sh(self.proj)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("kept", r.stdout)
        self.assertEqual((d / "SKILL.md").read_text(encoding="utf-8"), "x")

    def same_tree(self, a, b):
        r = subprocess.run(["diff", "-r", str(a), str(b)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_default_install_bundles_artcraft_without_git(self):
        bindir = self.tmp / "bin"
        bindir.mkdir()
        for t in TOOLS:
            found = shutil.which(t)
            if found:
                (bindir / t).symlink_to(found)
        self.assertFalse((bindir / "git").exists())
        r = sh(self.proj, path=bindir)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        for d in (".agents", ".claude"):
            self.assertTrue((self.proj / d / "skills/artcraft/SKILL.md").is_file())
            self.same_tree(BUNDLED, self.proj / d / "skills/artcraft")

    def test_existing_artcraft_without_skill_md_is_kept(self):
        d = self.proj / ".agents/skills/artcraft"
        d.mkdir(parents=True)
        (d / "notes.txt").write_text("mine", encoding="utf-8")
        r = sh(self.proj)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("kept", r.stdout)
        self.assertEqual((d / "notes.txt").read_text(encoding="utf-8"), "mine")

    def test_pycache_never_counts_as_a_difference(self):
        sh(self.proj)
        cache = self.proj / ".agents/skills/artcraft/__pycache__"
        cache.mkdir()
        (cache / "x.pyc").write_bytes(b"x")
        r = sh("--uninstall", self.proj)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("kept", r.stdout)
        self.assertFalse((self.proj / ".agents/skills/artcraft").exists())

    def test_no_claude_skips_claude_artcraft(self):
        r = sh(self.proj, "--no-claude")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((self.proj / ".agents/skills/artcraft/SKILL.md").is_file())
        self.assertFalse((self.proj / ".claude/skills/artcraft").exists())

    def test_global_installs_bundled_artcraft(self):
        home = self.tmp / "home ü"
        home.mkdir()
        r = sh("--global", home=home)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.same_tree(BUNDLED, home / ".agents/skills/artcraft")
        self.same_tree(BUNDLED, home / ".claude/skills/artcraft")

    def test_identical_artcraft_is_refreshed_quietly(self):
        sh(self.proj)
        r = sh(self.proj)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("kept", r.stdout)
        self.same_tree(BUNDLED, self.proj / ".agents/skills/artcraft")

    def test_uninstall_removes_identical_artcraft_and_keeps_modified(self):
        sh(self.proj)
        (self.proj / ".claude/skills/artcraft/SKILL.md").write_text("edited\n", encoding="utf-8")
        r = sh("--uninstall", self.proj)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse((self.proj / ".agents/skills/artcraft").exists())
        self.assertTrue((self.proj / ".claude/skills/artcraft/SKILL.md").is_file())
        self.assertIn("kept", r.stdout)
        self.assertIn("differ", r.stdout)
        self.assertIn("remove it by hand: rm -rf", r.stdout)

    def test_uninstall_leaves_workspace_folders(self):
        for name in ("brand", "vistelier"):
            (self.proj / name).mkdir()
            (self.proj / name / "x.json").write_text("{}\n", encoding="utf-8")
        sh(self.proj)
        sh("--uninstall", self.proj)
        for name in ("brand", "vistelier"):
            self.assertTrue((self.proj / name / "x.json").is_file())

    def test_uninstall_restores_existing_agents_md(self):
        original = "# Notes ü\n\nCustom text.\n\n\nMore text.\n".encode("utf-8")
        (self.proj / "AGENTS.md").write_bytes(original)
        self.install()
        r = sh("--uninstall", self.proj)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.proj / "AGENTS.md").read_bytes(), original)
        self.assertFalse((self.proj / ".agents/skills/vistelier").exists())
        self.assertFalse((self.proj / ".claude/skills/vistelier").exists())

    def test_replace_keeps_rest_of_file(self):
        (self.proj / "AGENTS.md").write_text("top\n", encoding="utf-8")
        self.install()
        p = self.proj / "AGENTS.md"
        p.write_text(p.read_text(encoding="utf-8") + "\nbottom\n", encoding="utf-8")
        self.install()
        text = p.read_text(encoding="utf-8")
        self.assertEqual(text.count(START), 1)
        self.assertTrue(text.startswith("top\n\n"))
        self.assertTrue(text.endswith("\nbottom\n"))

    def test_uninstall_removes_file_it_created(self):
        self.install("--also", "GEMINI.md")
        sh("--uninstall", self.proj, "--also", "GEMINI.md")
        self.assertFalse((self.proj / "AGENTS.md").exists())
        self.assertFalse((self.proj / "GEMINI.md").exists())

    def test_claude_md_importing_agents_md_gets_no_block(self):
        (self.proj / "CLAUDE.md").write_text("@AGENTS.md\n", encoding="utf-8")
        self.install()
        self.assertEqual((self.proj / "CLAUDE.md").read_text(encoding="utf-8"), "@AGENTS.md\n")

    def test_claude_md_without_import_gets_block(self):
        (self.proj / "CLAUDE.md").write_text("Own rules.\n", encoding="utf-8")
        self.install()
        self.assertEqual((self.proj / "CLAUDE.md").read_text(encoding="utf-8").count(START), 1)
        sh("--uninstall", self.proj)
        self.assertEqual((self.proj / "CLAUDE.md").read_text(encoding="utf-8"), "Own rules.\n")

    def test_workspace_survives_uninstall(self):
        rec = self.proj / "brand/records/studio.json"
        rec.parent.mkdir(parents=True)
        rec.write_text("{}\n", encoding="utf-8")
        self.install()
        sh("--uninstall", self.proj)
        self.assertEqual(rec.read_text(encoding="utf-8"), "{}\n")

    def test_pycache_not_copied(self):
        self.install()
        found = [p for p in (self.proj / ".agents").rglob("__pycache__")]
        self.assertEqual(found, [])

    def test_global(self):
        home = self.tmp / "home ü"
        home.mkdir()
        r = sh("--global", "--artcraft-kit", STUB, home=home)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertTrue((home / ".agents/skills/vistelier/SKILL.md").is_file())
        self.assertTrue((home / ".claude/skills/vistelier/SKILL.md").is_file())
        ran = (home / ".artcraft-stub-ran").read_text(encoding="utf-8").splitlines()
        self.assertEqual(ran, ["--global"])

    def test_missing_target_fails_plainly(self):
        r = sh(self.tmp / "nope", "--no-artcraft")
        self.assertEqual(r.returncode, 1)
        self.assertIn("error:", r.stderr)

    def _unterminated(self, name):
        data = ("keep\n" + START + " (managed)\nlost?\nmore\n").encode("utf-8")
        (self.proj / name).write_bytes(data)
        return data

    def test_unterminated_block_blocks_install(self):
        data = self._unterminated("AGENTS.md")
        r = sh(self.proj, "--artcraft-kit", STUB)
        self.assertEqual(r.returncode, 1)
        self.assertIn("AGENTS.md", r.stderr)
        self.assertEqual((self.proj / "AGENTS.md").read_bytes(), data)
        self.assertFalse((self.proj / ".agents").exists())
        self.assertFalse((self.proj / ".artcraft-stub-ran").exists())

    def test_unterminated_block_in_also_file_changes_nothing(self):
        data = self._unterminated("GEMINI.md")
        r = sh(self.proj, "--also", "GEMINI.md", "--no-artcraft")
        self.assertEqual(r.returncode, 1)
        self.assertFalse((self.proj / "AGENTS.md").exists())
        self.assertEqual((self.proj / "GEMINI.md").read_bytes(), data)

    def test_unterminated_block_blocks_uninstall(self):
        self.install()
        data = self._unterminated("CLAUDE.md")
        r = sh("--uninstall", self.proj)
        self.assertEqual(r.returncode, 1)
        self.assertIn("CLAUDE.md", r.stderr)
        self.assertEqual((self.proj / "CLAUDE.md").read_bytes(), data)
        self.assertTrue((self.proj / ".agents/skills/vistelier").is_dir())
        self.assertIn(START, (self.proj / "AGENTS.md").read_text(encoding="utf-8"))

    def test_conflicting_modes_are_usage_errors(self):
        for args in (["--global", "--uninstall"], ["--global", str(self.proj)], ["--uninstall"]):
            r = sh(*args, "--no-artcraft", home=self.tmp)
            self.assertEqual(r.returncode, 2, args)
            self.assertIn("error:", r.stderr)
        r = sh("--bogus")
        self.assertEqual(r.returncode, 2)
        self.assertIn("Install", r.stderr)
        self.assertEqual(r.stdout, "")

    def test_help_goes_to_stdout(self):
        r = sh("-h")
        self.assertEqual(r.returncode, 0)
        self.assertIn("install.sh PROJECT_DIR", r.stdout)

    def test_also_name_with_space(self):
        self.install("--also", "my docs/AI notes.md")
        f = self.proj / "my docs/AI notes.md"
        self.assertEqual(f.read_text(encoding="utf-8").count(START), 1)
        sh("--uninstall", self.proj, "--also", "my docs/AI notes.md")
        self.assertFalse(f.exists())

    def test_no_trailing_newline_gains_exactly_one(self):
        (self.proj / "AGENTS.md").write_bytes(b"no newline")
        self.install()
        sh("--uninstall", self.proj)
        self.assertEqual((self.proj / "AGENTS.md").read_bytes(), b"no newline\n")

    def test_claude_md_import_with_trailing_space_and_lookalike(self):
        (self.proj / "CLAUDE.md").write_text("@AGENTS.md  \n", encoding="utf-8")
        self.install()
        self.assertNotIn(START, (self.proj / "CLAUDE.md").read_text(encoding="utf-8"))
        (self.proj / "CLAUDE.md").write_text("@AGENTSxmd\n", encoding="utf-8")
        self.install()
        self.assertIn(START, (self.proj / "CLAUDE.md").read_text(encoding="utf-8"))

    def test_syntax_under_dash(self):
        dash = shutil.which("dash")
        if dash is None:
            self.skipTest("dash not installed")
        self.assertEqual(subprocess.run([dash, "-n", str(INSTALL)]).returncode, 0)
        for f in [INSTALL, *sorted((ROOT / "scripts").glob("*.sh"))]:
            self.assertEqual(subprocess.run([dash, "-n", str(f)]).returncode, 0, f)
            self.assertEqual(subprocess.run(["sh", "-n", str(f)]).returncode, 0, f)


class SyncTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.repo = self.tmp / "repo ü"
        (self.repo / "scripts").mkdir(parents=True)
        (self.repo / "vendor").mkdir()
        shutil.copy(ROOT / "scripts/sync-artcraft.sh", self.repo / "scripts/sync-artcraft.sh")
        (self.repo / "skills/artcraft").mkdir(parents=True)
        (self.repo / "skills/artcraft/SKILL.md").write_text("old\n", encoding="utf-8")
        (self.repo / "skills/artcraft/stale.txt").write_text("stale\n", encoding="utf-8")
        self.kit = self.tmp / "kit ü"
        (self.kit / "skills/artcraft/sub").mkdir(parents=True)
        (self.kit / "skills/artcraft/SKILL.md").write_text("new\n", encoding="utf-8")
        (self.kit / "skills/artcraft/sub/a.txt").write_text("a\n", encoding="utf-8")
        (self.kit / "skills/artcraft/__pycache__").mkdir()
        (self.kit / "skills/artcraft/__pycache__/x.pyc").write_bytes(b"x")
        (self.kit / "skills/artcraft/link.txt").symlink_to("sub/a.txt")
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
                   GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com")
        for args in (["init", "-q"], ["add", "-f", "."], ["commit", "-q", "-m", "kit"],
                     ["tag", "v9.9.9"]):
            subprocess.run(["git", "-C", str(self.kit), *args], check=True, env=env,
                           capture_output=True)
        self.sha = subprocess.run(["git", "-C", str(self.kit), "rev-parse", "HEAD"],
                                  capture_output=True, text=True, check=True).stdout.strip()

    def run_sync(self, *args):
        return subprocess.run(["sh", str(self.repo / "scripts/sync-artcraft.sh"), *map(str, args)],
                              capture_output=True, text=True, encoding="utf-8")

    def test_sync_copies_and_records(self):
        r = self.run_sync(self.kit)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        dest = self.repo / "skills/artcraft"
        self.assertEqual((dest / "SKILL.md").read_text(encoding="utf-8"), "new\n")
        self.assertTrue((dest / "sub/a.txt").is_file())
        self.assertFalse((dest / "stale.txt").exists())
        self.assertFalse((dest / "__pycache__").exists())
        self.assertFalse((dest / "link.txt").is_symlink())
        self.assertEqual((dest / "link.txt").read_text(encoding="utf-8"), "a\n")
        text = (self.repo / "vendor/artcraft.json").read_text(encoding="utf-8")
        self.assertEqual(json.loads(text), {
            "commit": self.sha, "licence": "Apache-2.0", "ref": "v9.9.9",
            "source": "https://github.com/shatrix/artcraft-agent-kit"})
        self.assertEqual(text, json.dumps(json.loads(text), sort_keys=True, indent=2) + "\n")

    def test_sync_leaves_kit_untouched(self):
        def snapshot():
            return sorted((str(p.relative_to(self.kit)),
                           hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else "")
                          for p in self.kit.rglob("*") if ".git" not in p.parts)
        before = snapshot()
        self.run_sync(self.kit)
        self.assertEqual(snapshot(), before)

    def bundle_intact(self):
        self.assertEqual((self.repo / "skills/artcraft/SKILL.md").read_text(encoding="utf-8"),
                         "old\n")
        self.assertTrue((self.repo / "skills/artcraft/stale.txt").is_file())

    def test_sync_refuses_the_repo_itself(self):
        for kit in (self.repo, self.repo / "skills/artcraft/.."):
            r = self.run_sync(kit)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("error:", r.stderr)
            self.bundle_intact()

    def test_sync_refuses_symlink_into_the_repo(self):
        fake = self.tmp / "linkkit"
        (fake / "skills").mkdir(parents=True)
        (fake / "skills/artcraft").symlink_to(self.repo / "skills/artcraft")
        r = self.run_sync(fake)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("error:", r.stderr)
        self.bundle_intact()

    def test_sync_refuses_dirty_kit(self):
        (self.kit / "skills/artcraft/SKILL.md").write_text("changed\n", encoding="utf-8")
        r = self.run_sync(self.kit)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("uncommitted", r.stderr)
        self.bundle_intact()
        self.assertFalse((self.repo / "vendor/artcraft.json").exists())

    def test_sync_without_git_leaves_bundle_intact(self):
        plain = self.tmp / "plain kit"
        (plain / "skills/artcraft").mkdir(parents=True)
        (plain / "skills/artcraft/SKILL.md").write_text("new\n", encoding="utf-8")
        r = self.run_sync(plain)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("error:", r.stderr)
        self.bundle_intact()
        self.assertEqual(sorted(p.name for p in (self.repo / "skills").iterdir()), ["artcraft"])

    def test_sync_needs_a_kit_folder(self):
        for args in ((), (self.tmp / "nope",)):
            r = self.run_sync(*args)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("error:", r.stderr)
        self.assertEqual((self.repo / "skills/artcraft/SKILL.md").read_text(encoding="utf-8"),
                         "old\n")


class BundleTests(unittest.TestCase):
    def test_vendor_record_matches_bundle(self):
        rec = json.loads((ROOT / "vendor/artcraft.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(rec), ["commit", "licence", "ref", "source"])
        self.assertEqual(len(rec["commit"]), 40)
        self.assertTrue((BUNDLED / "SKILL.md").is_file())

    def test_vendor_commit_matches_local_kit(self):
        value = os.environ.get("VISTELIER_ARTCRAFT_KIT", "").strip()
        if not value or shutil.which("git") is None:
            self.skipTest("set VISTELIER_ARTCRAFT_KIT to a local artcraft kit to check the pin")
        kit = Path(value).expanduser()
        if not (kit / ".git").exists():
            self.skipTest("the configured artcraft kit is not a git checkout")
        head = subprocess.run(["git", "-C", str(kit), "rev-parse", "HEAD"],
                              capture_output=True, text=True).stdout.strip()
        rec = json.loads((ROOT / "vendor/artcraft.json").read_text(encoding="utf-8"))
        self.assertEqual(rec["commit"], head)


if __name__ == "__main__":
    unittest.main()

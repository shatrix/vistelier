import unittest
from pathlib import Path

from tests.helpers import ROOT, run_cli, temp_dir
from vistelier import review, rounds
from vistelier.cli_util import UserError
from vistelier.state import rounds_missing_critique
from vistelier.workspace import init_workspace

FIX = ROOT / "tests" / "fixtures" / "brand-kit"


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.ws = init_workspace(self.root)
        self.dir = self.ws / "work" / "logo-r01"
        self.dir.mkdir(parents=True)
        (self.dir / "a.svg").write_text((FIX / "mark.svg").read_text(encoding="utf-8"),
                                        encoding="utf-8")

    def make(self, gate="logo", svg="a.svg"):
        rounds.new_round(self.ws, "logo-r01", gate, "Which one?", options=[f"A={svg}"])

    def test_tiers(self):
        self.assertEqual(review.tier("taste"), 0)
        self.assertEqual(review.tier("logo"), 1)
        self.assertEqual(review.tier("system"), 1)

    def test_build_review_questions(self):
        self.make()
        facts = review.build_review(self.ws, "logo-r01")
        self.assertEqual(facts["gate"], "logo")
        self.assertEqual(facts["tier"], 1)
        self.assertTrue(facts["requires_critique"])
        self.assertTrue(facts["questions"])
        self.assertEqual(facts["problems"], [])

    def test_critique_writes_exact_first_line(self):
        self.make()
        result = review.write_critique(self.ws, "logo-r01", "ready", "Clear at 16 px.")
        text = (self.dir / "critique.md").read_text(encoding="utf-8")
        self.assertEqual(text.splitlines()[0], "Verdict: ready")
        self.assertIn("Clear at 16 px.", text)
        self.assertEqual(result["verdict"], "ready")
        self.assertEqual(rounds_missing_critique(self.ws), [])
        review_text = (self.dir / "review.md").read_text(encoding="utf-8")
        self.assertIn("Verdict: ready", review_text)
        self.assertNotIn("Verdict: missing", review_text)
        self.assertIn("## Notes", review_text)

    def test_critique_refuses_invalid_input(self):
        self.make()
        with self.assertRaises(UserError):
            review.write_critique(self.ws, "logo-r01", "maybe", "x")
        with self.assertRaises(UserError):
            review.write_critique(self.ws, "logo-r01", "ready", "  ")

    def test_ready_refuses_machine_problems(self):
        self.make(svg="missing.svg")
        facts = review.build_review(self.ws, "logo-r01")
        self.assertTrue(facts["problems"])
        with self.assertRaises(UserError) as cm:
            review.write_critique(self.ws, "logo-r01", "ready", "Looks fine.")
        self.assertIn("missing", str(cm.exception))
        review.write_critique(self.ws, "logo-r01", "ready", "Checked by hand", force=True)
        self.assertIn("Forced despite", (self.dir / "critique.md").read_text(encoding="utf-8"))

    def test_fix_is_allowed_with_problems(self):
        self.make(svg="missing.svg")
        review.write_critique(self.ws, "logo-r01", "fix", "Draw the missing mark.")
        self.assertEqual((self.dir / "critique.md").read_text(encoding="utf-8").splitlines()[0],
                         "Verdict: fix")

    def test_taste_round_is_not_required(self):
        self.make(gate="taste")
        facts = review.build_review(self.ws, "logo-r01")
        self.assertEqual(facts["tier"], 0)
        self.assertFalse(facts["requires_critique"])
        self.assertEqual(rounds_missing_critique(self.ws), [])
        review.write_critique(self.ws, "logo-r01", "ready", "A quick look.")
        self.assertIn("No review needed", (self.dir / "critique.md").read_text(encoding="utf-8"))

    def test_cli(self):
        self.make()
        code, out = run_cli("review", "logo-r01", cwd=self.root)
        self.assertEqual((code, out["ok"], out["tier"]), (0, True, 1))
        code, out = run_cli("critique", "logo-r01", "--verdict", "ready",
                            "--note", "Clear.", cwd=self.root)
        self.assertEqual((code, out["ok"], out["verdict"]), (0, True, "ready"))
        code, out = run_cli("critique", "logo-r01", "--verdict", "fix", "--note", "", cwd=self.root)
        self.assertEqual((code, out["ok"]), (1, False))


if __name__ == "__main__":
    unittest.main()

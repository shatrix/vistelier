import json
import unittest
from pathlib import Path

from tests.helpers import ROOT, temp_dir
from vistelier import services
from vistelier.project_types import TYPES


class ServicesTests(unittest.TestCase):
    def setUp(self):
        self.manifest = services.load_services()

    def test_manifest_and_guides(self):
        self.assertEqual(self.manifest["schema"], 1)
        self.assertTrue(self.manifest["now"])
        root = Path(services.SKILL_ROOT)
        for entry in self.manifest["now"]:
            self.assertTrue((root / entry["guide"]).is_file(), entry["guide"])
            self.assertTrue(entry["intro"])
            self.assertTrue(entry["commands"])
            self.assertTrue(entry["checks"])

    def test_no_id_overlap(self):
        groups = [{e["id"] for e in self.manifest[g]} for g in ("now", "next", "later")]
        self.assertFalse(groups[0] & groups[1])
        self.assertFalse(groups[0] & groups[2])
        self.assertFalse(groups[1] & groups[2])

    def test_all_project_types(self):
        self.assertEqual(set(self.manifest["project_types"]), set(TYPES) | {"unknown"})
        for type_id in TYPES:
            offering = services.for_type(self.manifest, type_id)
            self.assertEqual(offering["type"], type_id)
            self.assertTrue(offering["now"])
            for entry in offering["now"]:
                self.assertIn(entry["id"], {e["id"] for e in self.manifest["now"]})

    def test_game_has_first_packages(self):
        game = services.for_type(self.manifest, "game")
        self.assertEqual([e["id"] for e in game["packages"]],
                         ["apply-brand", "store-screenshots", "social-posts",
                          "landing-page", "one-page-pdf", "motion-video"])
        saas = services.for_type(self.manifest, "saas")
        self.assertEqual([e["id"] for e in saas["packages"]],
                         ["apply-brand", "store-screenshots", "social-posts",
                          "landing-page", "one-page-pdf", "motion-video"])
        for type_id in ("mobile", "physical", "unknown"):
            with self.subTest(type_id=type_id):
                offering = services.for_type(self.manifest, type_id)
                self.assertEqual([e["id"] for e in offering["packages"]],
                                 ["apply-brand", "social-posts", "landing-page",
                                  "one-page-pdf", "motion-video"])

    def test_unknown_type_is_honest(self):
        offering = services.for_type(self.manifest, "not-a-type")
        self.assertEqual(offering["type"], "unknown")
        self.assertTrue(offering["now"])
        self.assertEqual(offering["next"], [])

    def test_intro_is_plain_and_complete(self):
        offering = services.for_type(self.manifest, "game")
        text = services.build_intro("Example Project", "Game", offering["now"],
                                    self.manifest["not_yet_summary"], offering["packages"])
        # "Design how it looks" read as a redesign of the screens; the studio makes a brand.
        self.assertEqual(text.splitlines()[0],
                         "Hi, I'm Vistelier, a small brand studio right here on your computer.")
        self.assertIn("For Example Project I can make", text)
        self.assertIn("Not yet", text)
        self.assertIn("How it works, in three steps:", text)
        self.assertIn("After your brand kit is ready, I can also put it to work:\n"
                      "  - add the new look to your project's files\n"
                      "  - branded screenshots for a store page or website\n"
                      "  - launch posts for social media\n"
                      "  - a one-page launch site\n"
                      "  - a one-page PDF you can print or share\n"
                      "  - a short silent logo loop", text)
        self.assertIn("Not yet: sound, 3D, product screens, trailers, ad campaigns, larger print "
                      "jobs and mobile app-store screenshot sizes.", text)
        self.assertNotIn("marketing material", text)
        self.assertIn("say yes", text)
        self.assertIn("No AI image, video, voice or music generators, and nothing is "
                      "uploaded", text)
        for banned in ("vst.py", "SoundCraft", "EffectCraft", "tokens", "locks", "quick mode",
                       "full mode", "package catalogue", "design values", "SaaS", "redesign"):
            self.assertNotIn(banned, text)

    def test_intro_ends_with_one_question(self):
        text = services.build_intro("Example Project", "Game", self.manifest["now"],
                                    self.manifest["not_yet_summary"])
        self.assertEqual(text.count("?"), 1)
        last = text.splitlines()[-1]
        self.assertTrue(last.startswith("First question: what is Example Project, and who is "
                                        "it for?"))
        self.assertIn("I guess it is a game", last)

    def test_intro_without_a_type(self):
        text = services.build_intro("Example Project", "Not sure yet", self.manifest["now"],
                                    self.manifest["not_yet_summary"])
        self.assertEqual(text.splitlines()[-1],
                         "First question: what is Example Project, and who is it for?")

    def test_intro_on_the_slow_path_does_not_promise_three_steps(self):
        text = services.build_intro("Example Project", "Game", self.manifest["now"],
                                    self.manifest["not_yet_summary"], mode="full")
        self.assertNotIn("three", text.split("How it works")[1].splitlines()[0])
        self.assertIn("How it works: six steps, and I stop after each one", text)
        self.assertEqual(text.count("?"), 1)

    def test_bad_manifests_are_refused(self):
        with temp_dir() as tmp:
            path = Path(tmp) / "services.json"
            for mutate in (
                    lambda d: d["now"][0].pop("guide"),
                    lambda d: d["now"][0].update({"id": d["packages"][0]["id"]}),
                    lambda d: d["packages"][0].pop("guide"),
                    lambda d: d["packages"][0].update({"stage": "someday"}),
                    lambda d: d["project_types"].pop("game"),
                    lambda d: d["project_types"]["game"].update({"now": ["missing"]}),
                    lambda d: d.update({"not_yet_summary": ""})):
                data = json.loads(json.dumps(self.manifest))
                mutate(data)
                path.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaises(services.UserError):
                    services.load_services(path)

    def test_manifest_file_is_deterministic(self):
        path = Path(ROOT) / "skills" / "vistelier" / "references" / "services.json"
        text = path.read_text(encoding="utf-8")
        self.assertTrue(text.endswith("\n"))
        self.assertEqual(json.loads(text), self.manifest)


if __name__ == "__main__":
    unittest.main()

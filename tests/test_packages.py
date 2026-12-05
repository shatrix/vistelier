import json
import unittest
from pathlib import Path
from unittest import mock

from tests.helpers import run_cli, temp_dir, write_png
from vistelier import packages
from vistelier.cli_util import UserError
from vistelier.state import load_state, set_step, write_record
from vistelier.workspace import init_workspace


class PackageTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.ws = init_workspace(self.root)
        write_record(self.ws / "records" / "project.json",
                     {"name": "Example Game", "type_guess": "game", "existing_art": []})
        write_png(self.root / "screen.png", 800, 450)

    def test_offer_follows_the_project_type_and_apply_comes_first(self):
        offer = packages.offer(self.ws)
        self.assertEqual([p["id"] for p in offer],
                         ["apply-brand", "store-screenshots", "social-posts"])
        self.assertTrue(offer[0]["recommended"])
        write_record(self.ws / "records" / "project.json",
                     {"name": "Example App", "type_guess": "saas", "existing_art": []})
        self.assertEqual([p["id"] for p in packages.offer(self.ws)],
                         ["apply-brand", "store-screenshots", "social-posts"])
        write_record(self.ws / "records" / "project.json",
                     {"name": "Example App", "type_guess": "mobile", "existing_art": []})
        self.assertEqual([p["id"] for p in packages.offer(self.ws)],
                         ["apply-brand", "social-posts", "landing-page"])

    def test_offer_after_apply_moves_to_store(self):
        packages.set_status(self.ws, "apply-brand", "done", round="apply-r01")
        offer = packages.offer(self.ws)
        self.assertEqual([p["id"] for p in offer],
                         ["store-screenshots", "social-posts", "landing-page"])
        self.assertIn("store page or website", offer[0]["why"])
        self.assertNotIn("apply", offer[0]["why"])

    def test_start_store_package(self):
        result = packages.start(self.ws, "store-screenshots", "store-r01",
                                [str(self.root / "screen.png")], "Race the sun")
        data = json.loads((self.ws / "work" / "store-r01" / "package.json").read_text())
        self.assertEqual(data["id"], "store-screenshots")
        self.assertEqual(data["first_piece"], "store-wide")
        self.assertEqual(data["inputs"][0]["caption"], "Race the sun")
        self.assertTrue((self.ws / "work" / "store-r01" / "inputs" / "01-screen.png").is_file())
        current = load_state(self.ws)["packages"]
        self.assertEqual(current[0]["id"], "store-screenshots")
        self.assertEqual(current[0]["status"], "started")
        self.assertEqual(result["next"]["command"], "vst.py package finish store-screenshots")

    def test_start_refuses_repeat_and_unknown(self):
        packages.start(self.ws, "store-screenshots", "store-r01",
                       [str(self.root / "screen.png")])
        with self.assertRaises(UserError):
            packages.start(self.ws, "store-screenshots", "store-r01",
                           [str(self.root / "screen.png")])
        with self.assertRaises(UserError):
            packages.start(self.ws, "not-a-package", "store-r02", [str(self.root / "screen.png")])
        with self.assertRaises(UserError):
            packages.start(self.ws, "store-screenshots", "store-r03", [])

    def test_start_apply_needs_no_screenshot(self):
        result = packages.start(self.ws, "apply-brand", "apply-r01")
        self.assertEqual(result["next"]["action"], "run")
        self.assertIn("apply plan", result["next"]["command"])
        data = json.loads((self.ws / "work" / "apply-r01" / "package.json").read_text())
        self.assertEqual(data["inputs"], [])

    def test_cli_list(self):
        code, out = run_cli("package", "list", cwd=self.root)
        self.assertEqual((code, out["ok"]), (0, True))
        self.assertEqual([p["id"] for p in out["offer"]],
                         ["apply-brand", "store-screenshots", "social-posts"])
        self.assertEqual([p["id"] for p in out["packages"]],
                         ["apply-brand", "store-screenshots", "social-posts",
                          "landing-page", "one-page-pdf", "motion-video"])

    def test_status_and_board_offer_packages(self):
        code, out = run_cli("status", cwd=self.root)
        self.assertEqual((code, out["ok"]), (0, True))
        self.assertEqual([p["id"] for p in out["offer"]],
                         ["apply-brand", "store-screenshots", "social-posts"])
        self.assertEqual([p["id"] for p in out["services"]["packages"]],
                         ["apply-brand", "store-screenshots", "social-posts",
                          "landing-page", "one-page-pdf", "motion-video"])
        code, board = run_cli("board", cwd=self.root)
        self.assertEqual((code, board["ok"]), (0, True))
        page = Path(board["board"]).read_text(encoding="utf-8")
        self.assertIn("After the kit", page)
        self.assertIn("Apply the brand", page)

    def test_next_after_kit_is_one_recommendation(self):
        tell, nxt = packages.next_after_kit(self.ws)
        self.assertEqual((nxt["action"], nxt["package"]), ("ask", "apply-brand"))
        self.assertEqual(nxt["if_yes"], "vst.py package start apply-brand --round apply-r01")
        self.assertEqual(nxt["if_no"], "vst.py package skip apply-brand")
        self.assertTrue(tell.startswith("The kit is done."))
        for other in ("branded screenshots", "social posts", "I can also make"):
            self.assertNotIn(other, tell)
        self.assertIn("If you would rather stop here, just say so.", tell)
        self.assertEqual(tell.count("?"), 1)
        self.assertEqual(nxt["prompt"], "Shall I make a diff preview of the exact files first?")
        self.assertTrue(tell.endswith(nxt["prompt"]))
        (self.ws / "work" / "apply-r01").mkdir(parents=True)
        self.assertIn("--round apply-r02", packages.next_after_kit(self.ws)[1]["if_yes"])

    def test_next_after_kit_follows_a_package_in_progress(self):
        packages.start(self.ws, "store-screenshots", "store-r01", [str(self.root / "screen.png")])
        _, nxt = packages.next_after_kit(self.ws)
        self.assertEqual((nxt["action"], nxt["command"]),
                         ("run", "vst.py package finish store-screenshots"))
        packages.set_status(self.ws, "store-screenshots", "first-ready", round="store-r01")
        _, nxt = packages.next_after_kit(self.ws)
        self.assertEqual((nxt["action"], nxt["package"]), ("ask", "store-screenshots"))
        self.assertIn("package approve store-screenshots", nxt["if_yes"])

    def test_offer_warns_about_a_missing_tool(self):
        write_record(self.ws / "records" / "environment.json",
                     {"capabilities": {"browser": None, "vector": "vectorcraft",
                                       "video": "ffmpeg", "pdf": "pdfcraft"}})
        packages.skip(self.ws, "apply-brand")
        tell, _ = packages.next_after_kit(self.ws)
        self.assertIn("need to install: browser", tell)
        self.assertIn("exact command", tell)

    def test_a_detected_browser_is_not_reported_missing(self):
        write_record(self.ws / "records" / "environment.json", {
            "capabilities": {"capture": "browser", "web": "browser",
                             "vector": "vectorcraft", "video": "ffmpeg", "pdf": "pdfcraft"},
            "tools": {"browser": {"command": "playwright", "found": True,
                                  "version": "Version 1.64.1"}},
        })
        store = packages.entry("store-screenshots")
        self.assertEqual(packages.missing_tools(self.ws, store), [])
        write_record(self.ws / "records" / "environment.json", {
            "capabilities": {"capture": None, "web": "browser",
                             "vector": "vectorcraft", "video": "ffmpeg", "pdf": "pdfcraft"},
            "tools": {"browser": {"command": "playwright", "found": False,
                                  "version": None}},
        })
        self.assertEqual(packages.missing_tools(self.ws, store), ["browser"])

    def test_approve_refreshes_the_packages_board(self):
        packages.set_status(self.ws, "social-posts", "first-ready", round="social-r01")
        set_step(self.ws, "packages", None, None)
        with mock.patch.object(packages, "_build",
                               return_value={"files": ["deliveries/social/social-square.png"]}):
            packages.approve(self.ws, "social-posts", "Yes, the post")
        page = (self.ws / "board" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Packages: Example Game", page)
        self.assertIn("Social posts", page)
        self.assertIn("Apply the brand", page)
        self.assertNotIn("Do you approve", page)

    def test_skip_is_recorded(self):
        packages.skip(self.ws, "apply-brand", said="not now, thanks")
        decisions = json.loads((self.ws / "records" / "decisions.json").read_text())
        self.assertEqual((decisions[-1]["gate"], decisions[-1]["chosen"], decisions[-1]["said"]),
                         ("packages", "skip apply-brand", "not now, thanks"))
        journal = (self.ws / "records" / "journal.md").read_text()
        self.assertIn("packages: skip apply-brand", journal)

    def test_list_type_filters_entries_and_offer_alike(self):
        code, out = run_cli("package", "list", "--type", "mobile", cwd=self.root)
        self.assertEqual(code, 0, out)
        self.assertEqual([p["id"] for p in out["packages"]],
                         ["apply-brand", "social-posts", "landing-page", "one-page-pdf",
                          "motion-video"])
        self.assertEqual([p["id"] for p in out["offer"]],
                         ["apply-brand", "social-posts", "landing-page"])
        packages.skip(self.ws, "apply-brand")
        why = packages.offer(self.ws, "physical")[0]["why"]
        self.assertIn("photo", why)
        self.assertNotIn("screenshot", why)

    def test_package_file_has_no_empty_type(self):
        result = packages.start(self.ws, "apply-brand", "apply-r01")
        self.assertNotIn("type", result["package"])
        data = json.loads((self.ws / "work" / "apply-r01" / "package.json").read_text())
        self.assertNotIn("type", data)

    def test_skip_moves_the_offer_on(self):
        result = packages.skip(self.ws, "apply-brand")
        self.assertTrue(result["skipped"])
        self.assertEqual(result["next"]["package"], "store-screenshots")
        self.assertIn("--screenshot FILE", result["next"]["if_yes"])
        self.assertEqual([p["id"] for p in packages.offer(self.ws)],
                         ["store-screenshots", "social-posts", "landing-page"])
        code, out = run_cli("package", "skip", "store-screenshots", cwd=self.root)
        self.assertEqual((code, out["ok"], out["next"]["package"]), (0, True, "social-posts"))
        packages.skip(self.ws, "social-posts")
        _, nxt = packages.next_after_kit(self.ws)
        self.assertEqual(nxt["package"], "landing-page")
        self.assertIn("--copy", nxt["if_yes"])
        packages.skip(self.ws, "landing-page")
        _, nxt = packages.next_after_kit(self.ws)
        self.assertEqual(nxt["package"], "one-page-pdf")
        self.assertIn("--copy", nxt["if_yes"])
        packages.skip(self.ws, "one-page-pdf")
        _, nxt = packages.next_after_kit(self.ws)
        self.assertEqual(nxt["package"], "motion-video")
        self.assertNotIn("--screenshot", nxt["if_yes"])
        self.assertNotIn("--copy", nxt["if_yes"])
        packages.skip(self.ws, "motion-video")
        self.assertIsNone(packages.next_after_kit(self.ws))

    def test_every_offer_carries_the_stop_command(self):
        _, nxt = packages.next_after_kit(self.ws)
        self.assertEqual(nxt["if_stop"], 'vst.py package stop --said "<their words>"')
        packages.start(self.ws, "store-screenshots", "store-r01", [str(self.root / "screen.png")])
        packages.set_status(self.ws, "store-screenshots", "first-ready", round="store-r01")
        _, nxt = packages.next_after_kit(self.ws)
        self.assertEqual(nxt["if_stop"], packages.STOP_COMMAND)

    def test_stop_declines_every_open_package_at_once(self):
        # A field run: the client said "stop here" and the model skipped nothing, so the
        # declined packages were offered again on the next status.
        packages.set_status(self.ws, "apply-brand", "done", round="apply-r01")
        packages.start(self.ws, "store-screenshots", "store-r01", [str(self.root / "screen.png")])
        code, out = run_cli("package", "stop", "--said", "stop here", cwd=self.root)
        self.assertEqual((code, out["ok"], out["stopped"]), (0, True, True), out)
        self.assertEqual(out["skipped"], ["store-screenshots", "social-posts", "landing-page",
                                          "one-page-pdf", "motion-video"])
        self.assertIn("I won't make the branded screenshots, social posts", out["tell_client"])
        self.assertEqual(out["next"]["command"],
                         'vst.py step handover --question "Anything missing before we finish?"')
        self.assertEqual(out["next"]["then"], "vst.py handover")
        statuses = {p["id"]: p["status"] for p in load_state(self.ws)["packages"]}
        self.assertEqual(statuses["apply-brand"], "done")
        self.assertTrue(all(s == "skipped" for k, s in statuses.items() if k != "apply-brand"))
        decisions = json.loads((self.ws / "records" / "decisions.json").read_text())
        self.assertEqual([d["chosen"] for d in decisions], ["stop after the kit"])
        self.assertEqual((decisions[0]["said"], len(decisions[0]["rejected"])), ("stop here", 5))
        self.assertEqual(packages.offer(self.ws), [])
        self.assertIsNone(packages.next_after_kit(self.ws))
        code, out = run_cli("status", cwd=self.root)
        self.assertEqual((code, out["offer"]), (0, []))
        # declined is not forbidden: the client can still ask for one later
        packages.start(self.ws, "motion-video", "motion-r01")
        self.assertEqual(packages._state_entry(self.ws, "motion-video")["status"], "started")

    def test_stop_needs_the_clients_words(self):
        code, out = run_cli("package", "stop", "--said", "  ", cwd=self.root)
        self.assertEqual((code, out["ok"]), (1, False))
        self.assertIn("client's own words", out["error"])
        code, out = run_cli("package", "stop", cwd=self.root)
        self.assertEqual((code, out["ok"]), (1, False))
        self.assertFalse((self.ws / "records" / "decisions.json").read_text().strip("[] \n"))

    def test_other_project_types_get_neutral_words(self):
        write_record(self.ws / "records" / "project.json",
                     {"name": "Example App", "type_guess": "saas", "existing_art": []})
        tell, nxt = packages.next_after_kit(self.ws)
        self.assertEqual(nxt["package"], "apply-brand")
        self.assertNotIn("game", tell)
        result = packages.start(self.ws, "store-screenshots", "store-r01",
                                [str(self.root / "screen.png")])
        self.assertEqual(result["package"]["id"], "store-screenshots")
        packages.set_status(self.ws, "apply-brand", "started", round="apply-r01")
        packages.set_status(self.ws, "store-screenshots", "skipped", round="store-r01")
        tell, _ = packages.next_after_kit(self.ws)
        self.assertIn("for the project", tell)

    def test_mobile_has_no_screenshot_package_yet(self):
        write_record(self.ws / "records" / "project.json",
                     {"name": "Example App", "type_guess": "mobile", "existing_art": []})
        with self.assertRaises(UserError) as cm:
            packages.start(self.ws, "store-screenshots", "store-r01",
                           [str(self.root / "screen.png")])
        self.assertIn("not available for this project type", str(cm.exception))
        packages.start(self.ws, "social-posts", "social-r01", [str(self.root / "screen.png")])

    def test_physical_products_ask_for_a_photo(self):
        write_record(self.ws / "records" / "project.json",
                     {"name": "Example Lamp", "type_guess": "physical", "existing_art": []})
        packages.skip(self.ws, "apply-brand")
        tell, nxt = packages.next_after_kit(self.ws)
        self.assertEqual(nxt["package"], "social-posts")
        self.assertIn("a real photo of the product", tell)
        self.assertNotIn("screenshot", tell)
        self.assertEqual(tell.count("?"), 1)
        self.assertIn("without one I make them from your logo and colours", tell)
        self.assertIn("--screenshot FILE", nxt["if_yes"])
        self.assertNotIn("--screenshot", nxt["if_yes_without_image"])
        self.assertIn("--caption", nxt["if_yes_without_image"])
        with self.assertRaises(UserError) as cm:
            packages.start(self.ws, "social-posts", "social-r01", [])
        self.assertIn("headline", str(cm.exception))

    def test_screen_projects_ask_for_a_screenshot(self):
        packages.skip(self.ws, "apply-brand")
        tell, _ = packages.next_after_kit(self.ws)
        self.assertIn("one real screenshot of the game", tell)

    def test_social_posts_without_an_image_need_a_headline(self):
        with self.assertRaises(UserError) as cm:
            packages.start(self.ws, "social-posts", "social-r01", [])
        self.assertIn("headline", str(cm.exception))
        result = packages.start(self.ws, "social-posts", "social-r01", [],
                                "Small lamps, warm rooms")
        data = json.loads((self.ws / "work" / "social-r01" / "package.json").read_text())
        self.assertEqual((data["inputs"], data["headline"]), ([], "Small lamps, warm rooms"))
        self.assertIn("made from your logo and colours", result["tell_client"])

    def test_store_screenshots_still_need_a_screenshot(self):
        with self.assertRaises(UserError):
            packages.start(self.ws, "store-screenshots", "store-r01", [], "A headline")


if __name__ == "__main__":
    unittest.main()

import json
import unittest
from pathlib import Path

from tests.helpers import run_cli, temp_dir
from vistelier.board import build_board, load_round
from vistelier.cli_util import UserError
from vistelier.state import record_decision, set_step, write_record
from vistelier.workspace import init_workspace


def round_data(**over) -> dict:
    data = {"id": "logo-r01", "gate": "logo", "question": "Which mark feels right?",
            "context": "Three marks, same name.",
            "options": [{"id": "A", "label": "Mark A", "images": ["a.png"], "note": "Quiet"},
                        {"id": "B", "label": "Mark B", "images": ["b.png"], "note": "Bold"}],
            "recommendation": {"option": "B", "why": "It reads small."}}
    data.update(over)
    return data


class BoardTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.ws = init_workspace(self.root)

    def make_round(self, data=None, files=("a.png", "b.png")) -> Path:
        d = self.ws / "work" / "logo-r01"
        d.mkdir(parents=True, exist_ok=True)
        (d / "round.json").write_text(json.dumps(data or round_data()), encoding="utf-8")
        (d / "critique.md").write_text("Verdict: ready\n", encoding="utf-8")
        for f in files:
            (d / f).write_bytes(b"x")
        return d

    def html(self, round_id=None) -> str:
        path, _ = build_board(self.ws, round_id)
        return path.read_text(encoding="utf-8")

    def test_escapes_text(self):
        self.make_round(round_data(options=[
            {"id": "A", "label": "<script>x</script>", "images": [], "note": "n"}],
            recommendation={"option": "A", "why": "<b>w</b>"}))
        text = self.html("logo-r01")
        self.assertIn("&lt;script&gt;", text)
        self.assertNotIn("<script", text)
        self.assertNotIn("<b>w", text)

    def test_svg_shown_when_no_images(self):
        self.make_round(round_data(options=[
            {"id": "A", "label": "Mark A", "svg": "a.svg"},
            {"id": "B", "label": "Mark B", "svg": "b.svg", "images": []},
            {"id": "C", "label": "Mark C", "svg": "a.svg", "images": ["c.png"]},
            {"id": "D", "label": "Mark D", "svg": "../../x.svg"}],
            recommendation=None), files=("a.svg", "b.svg", "c.png"))
        path, warnings = build_board(self.ws, "logo-r01")
        text = path.read_text(encoding="utf-8")
        a = text.split('id="option-A"')[1].split("</article>")[0]
        b = text.split('id="option-B"')[1].split("</article>")[0]
        c = text.split('id="option-C"')[1].split("</article>")[0]
        d = text.split('id="option-D"')[1].split("</article>")[0]
        self.assertIn('src="../work/logo-r01/a.svg"', a)
        self.assertIn('src="../work/logo-r01/b.svg"', b)
        self.assertIn('src="../work/logo-r01/c.png"', c)
        self.assertNotIn("a.svg", c)  # images, when given, are the pictures
        self.assertNotIn("<img", d)  # same confinement as images
        self.assertEqual(warnings, ["../../x.svg: image is outside the round folder, left out"])

    def test_missing_image_warns_and_still_writes(self):
        self.make_round(files=("a.png",))
        path, warnings = build_board(self.ws, "logo-r01")
        self.assertTrue(path.is_file())
        self.assertEqual(path, self.ws / "board" / "index.html")
        self.assertEqual(len(warnings), 1)
        self.assertIn("b.png", warnings[0])

    def test_image_links_and_escape_from_round_dir(self):
        self.make_round(round_data(options=[
            {"id": "A", "label": "A", "images": ["a.png", "../../x.png"], "note": ""}], recommendation=None))
        path, warnings = build_board(self.ws, "logo-r01")
        text = path.read_text(encoding="utf-8")
        self.assertIn('src="../work/logo-r01/a.png"', text)
        self.assertNotIn("x.png\"", text)
        self.assertTrue(any("x.png" in w for w in warnings))

    def test_critique_fix_warns(self):
        d = self.make_round()
        (d / "critique.md").write_text("Verdict: fix\n\nThe mark blurs at 16 px.\n", encoding="utf-8")
        path, warnings = build_board(self.ws, "logo-r01")
        self.assertTrue(any("fix" in w and "not ready" in w for w in warnings), warnings)
        self.assertIn("still checking", path.read_text(encoding="utf-8"))
        self.assertNotIn("critique says fix", path.read_text(encoding="utf-8"))
        (d / "critique.md").write_text("Verdict: ready\n", encoding="utf-8")
        path, warnings = build_board(self.ws, "logo-r01")
        self.assertEqual(warnings, [])
        self.assertNotIn("still checking", path.read_text(encoding="utf-8"))

    def test_recommended_card(self):
        self.make_round()
        text = self.html("logo-r01")
        self.assertEqual(text.count('class="recommended"'), 1)
        self.assertIn('class="recommended" id="option-B"', text)
        self.assertIn("It reads small.", text)

    def test_decisions_newest_first(self):
        self.make_round()
        record_decision(self.ws, "taste", [], "", "Calm and warm", "first why", [])
        record_decision(self.ws, "brief", [], "", "Approved brief", "second why", [])
        text = self.html("logo-r01")
        self.assertLess(text.index("Approved brief"), text.index("Calm and warm"))

    def test_welcome_board(self):
        write_record(self.ws / "records" / "project.json", {
            "name": "Example Project", "type_guess": "saas",
            "existing_art": ["public/logo.svg"], "existing_art_more": 2})
        write_record(self.ws / "records" / "environment.json", {
            "tools": {}, "capabilities": {"vector": "figcraft", "video": None},
            "missing_capabilities": ["video"]})
        text = self.html()
        for needle in ("Example Project", "Web app or online service", "public/logo.svg", "Logos and vector art", "Video editing",
                       "What happens next", "Discovery", "What Vistelier can make now",
                       "Brand kit", "Not yet", "Creative apps found"):
            self.assertIn(needle, text)

    def test_welcome_board_offers_install_when_something_is_missing(self):
        write_record(self.ws / "records" / "environment.json", {
            "tools": {}, "capabilities": {"vector": "figcraft", "video": None},
            "missing_capabilities": ["video"]})
        self.assertIn("You can install these yourself", self.html())
        write_record(self.ws / "records" / "environment.json", {
            "tools": {}, "capabilities": {"vector": "figcraft"}, "missing_capabilities": []})
        self.assertNotIn("You can install these yourself", self.html())

    def test_welcome_board_without_records(self):
        text = self.html()
        self.assertIn("What happens next", text)
        self.assertIn("not scanned yet", text.lower())

    def test_welcome_board_tolerates_malformed_records(self):
        projects = [
            {"name": "Example Project", "type_guess": ["saas"], "existing_art": ["a.svg"]},
            {"name": ["x"], "type_guess": {"a": 1}, "existing_art": "logo.svg"},
            {"name": 7, "type_guess": 3, "existing_art": 5},
            {"name": None, "type_guess": None, "existing_art": {"a": "b"}},
            {"name": "Example Project", "existing_art": ["a.svg", 3, None],
             "existing_art_more": "lots"},
            {"name": "Example Project", "existing_art_more": [1]},
            {"name": "Example Project", "existing_art_more": True},
        ]
        envs = [
            {"capabilities": ["vector"], "missing_capabilities": ["video"]},
            {"capabilities": "vector", "missing_capabilities": "video"},
            {"capabilities": {"vector": "figcraft"}, "missing_capabilities": {"a": 1}},
            {"capabilities": {"vector": ["x"], "ui": {"a": 1}}, "missing_capabilities": [["v"], 3]},
            {"capabilities": None, "missing_capabilities": 4},
        ]
        for project in projects:
            for env in envs:
                with self.subTest(project=project, env=env):
                    write_record(self.ws / "records" / "project.json", project)
                    write_record(self.ws / "records" / "environment.json", env)
                    text = self.html()
                    self.assertIn("What happens next", text)
                    if not isinstance(project.get("name"), str):
                        self.assertIn(f"<h1>{self.root.name}</h1>", text)
                    if not isinstance(project.get("type_guess"), str):
                        self.assertIn("Not sure yet", text)
                    if not isinstance(project.get("existing_art"), list):
                        self.assertIn("No logos or icons found", text)
                    if not isinstance(project.get("existing_art_more"), (int, float)) \
                            or isinstance(project.get("existing_art_more"), bool):
                        self.assertNotIn("more</p>", text)
                    if not isinstance(env.get("capabilities"), dict):
                        self.assertIn("None yet.", text)
                    if not isinstance(env.get("missing_capabilities"), list):
                        self.assertIn("Nothing is missing.", text)

    def test_uses_state_round(self):
        self.make_round()
        set_step(self.ws, "logo", None, "logo-r01")
        self.assertIn("Which mark feels right?", self.html())

    def test_packages_board_lists_delivered_and_next(self):
        from vistelier import packages
        write_record(self.ws / "records" / "project.json",
                     {"name": "Example Project", "type_guess": "saas",
                      "existing_art": []})
        packages.set_status(self.ws, "apply-brand", "done", round="apply-r01",
                            files=["index.html"])
        set_step(self.ws, "packages", None, None)
        text = self.html()
        self.assertIn("Packages: Example Project", text)
        self.assertIn("Apply the brand", text)
        self.assertIn("Branded screenshots", text)
        self.assertNotIn("Do you approve", text)

    def test_broken_round_json(self):
        d = self.make_round()
        (d / "round.json").write_text('{\n "id": "x",\n "options": [,\n}', encoding="utf-8")
        with self.assertRaises(UserError) as cm:
            load_round(self.ws, "logo-r01")
        self.assertIn("line 3", str(cm.exception))
        self.assertIn("round.json", str(cm.exception))
        with self.assertRaises(UserError):
            build_board(self.ws, "logo-r01")

    def test_bad_round_shape(self):
        self.make_round(round_data(options="nope"))
        with self.assertRaises(UserError):
            load_round(self.ws, "logo-r01")
        with self.assertRaises(UserError):
            load_round(self.ws, "../evil")

    def test_recommendation_validated(self):
        for rec in ({"option": "Z", "why": "x"}, {"option": 3, "why": "x"},
                    {"option": "A", "why": 5}, {"why": "x"}, "A"):
            self.make_round(round_data(recommendation=rec))
            with self.assertRaises(UserError) as cm:
                load_round(self.ws, "logo-r01")
            self.assertIn("round.json", str(cm.exception))

    def test_duplicate_option_ids(self):
        self.make_round(round_data(options=[
            {"id": "A", "label": "x"}, {"id": "A", "label": "y"}], recommendation=None))
        with self.assertRaises(UserError) as cm:
            load_round(self.ws, "logo-r01")
        self.assertIn("twice", str(cm.exception))

    def test_missing_records_detected_by_existence(self):
        from vistelier.board import _optional
        self.assertIsNone(_optional(self.ws / "records" / "nope.json"))
        (self.ws / "records" / "bad.json").write_text("{", encoding="utf-8")
        with self.assertRaises(UserError):
            _optional(self.ws / "records" / "bad.json")

    def test_friendly_labels(self):
        write_record(self.ws / "records" / "project.json", {"name": "P", "type_guess": "ecommerce"})
        write_record(self.ws / "records" / "environment.json", {
            "capabilities": {"vector": "vectorcraft", "video": None},
            "missing_capabilities": ["video"]})
        text = self.html()
        for needle in ("Online shop", "Logos and vector art", "Video editing", "vectorcraft"):
            self.assertIn(needle, text)
        self.assertNotIn(">saas<", text)

    def test_no_external_urls(self):
        self.make_round()
        for rid in ("logo-r01", None):
            text = self.html(rid)
            self.assertNotIn("http://", text)
            self.assertNotIn("https://", text)

    def test_deterministic(self):
        self.make_round()
        self.assertEqual(self.html("logo-r01"), self.html("logo-r01"))

    def test_cli(self):
        code, out = run_cli("init", cwd=self.root)
        self.assertEqual(code, 0)
        code, out = run_cli("board", cwd=self.root)
        self.assertEqual(code, 0, out)
        self.assertTrue(out["ok"])
        self.assertTrue(Path(out["board"]).is_file())
        self.assertEqual(out["warnings"], [])
        code, out = run_cli("board", "--round", "nope", cwd=self.root)
        self.assertEqual(code, 1)
        self.assertFalse(out["ok"])

    def test_open_board(self):
        from unittest import mock
        from vistelier import board
        with mock.patch("shutil.which", return_value=None):
            self.assertFalse(board.open_board(self.root / "x.html"))
        with mock.patch("shutil.which", return_value="/usr/bin/xdg-open"), \
                mock.patch("subprocess.Popen") as popen:
            self.assertTrue(board.open_board(self.root / "x.html"))
            self.assertEqual(popen.call_args[0][0][0], "/usr/bin/xdg-open")


if __name__ == "__main__":
    unittest.main()

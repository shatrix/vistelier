import json
import unittest
from pathlib import Path

from tests.helpers import run_cli, temp_dir
from vistelier import audit, kit, locks, packages
from vistelier.state import set_step, write_record
from vistelier.workspace import init_workspace


class AuditTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.ws = init_workspace(self.root)
        write_record(self.ws / "records" / "project.json",
                     {"name": "Example Project", "type_guess": "web", "existing_art": []})

    def checks(self) -> dict:
        return {f["check"]: f for f in audit.audit(self.ws)["findings"]}

    def _round(self, rid: str, gate: str, labels: dict) -> Path:
        folder = self.ws / "work" / rid
        folder.mkdir(parents=True, exist_ok=True)
        options = [{"id": k, "label": v, "svg": f"{k.lower()}.svg", "images": []}
                   for k, v in labels.items()]
        (folder / "round.json").write_text(json.dumps(
            {"id": rid, "gate": gate, "question": "Which one?", "context": "x",
             "options": options}), encoding="utf-8")
        (folder / "critique.md").write_text("Verdict: ready\n\nChecked.\n", encoding="utf-8")
        return folder

    def test_a_tidy_workspace_passes(self):
        self._round("logo-r01", "logo", {"A": "Quiet"})
        code, out = run_cli("audit", cwd=self.root)
        self.assertEqual((code, out["ok"], out["findings"]), (0, True, []), out)
        self.assertIn("tidy", out["tell_client"])

    def test_nested_workspace_is_a_problem(self):
        inner = self.ws / "brand" / "work" / "directions-r01"
        inner.mkdir(parents=True)
        (inner / "a-sample.png").write_bytes(b"x")
        code, out = run_cli("audit", cwd=self.root)
        self.assertEqual((code, out["ok"], out["problems"]), (1, True, 1), out)
        found = out["findings"][0]
        self.assertEqual((found["check"], found["level"]), ("nested-workspace", "problem"))
        self.assertIn("brand/brand/work/directions-r01/a-sample.png", found["message"])

    def test_loose_files_stray_folders_and_large_folders(self):
        work = self.ws / "work"
        (work / "notes.jsonl").write_text("{}", encoding="utf-8")
        (work / "scratch").mkdir()
        big = self._round("motion-r01", "logo", {"A": "Loop"})
        with open(big / "frames.bin", "wb") as f:  # sparse: size without the disk use
            f.truncate(audit.LARGE_BYTES + 1)
        found = self.checks()
        self.assertIn("notes.jsonl", found["loose-work-files"]["message"])
        self.assertIn("scratch", found["stray-work-folders"]["message"])
        self.assertNotIn("motion-r01", found["stray-work-folders"]["message"])
        self.assertIn("work/motion-r01/ is 21 MB", found["large-work-folder"]["message"])
        self.assertTrue(all(f["level"] == "warning" for f in found.values()))

    def test_hand_made_direction_samples_are_flagged(self):
        folder = self._round("directions-r01", "directions", {"A": "Bench"})
        (folder / "a-sample.html").write_text("<p>", encoding="utf-8")
        self.assertIn("a-sample.html", self.checks()["hand-made-samples"]["message"])
        (folder / "directions.json").write_text(json.dumps(
            {"round": "directions-r01", "options": [{"id": "A", "name": "Bench"}]}),
            encoding="utf-8")
        self.assertNotIn("hand-made-samples", self.checks())

    def test_direction_names_must_match_the_plan_and_the_decision(self):
        folder = self._round("directions-r01", "directions", {"A": "Bench", "B": "Loop"})
        (folder / "directions.json").write_text(json.dumps(
            {"round": "directions-r01",
             "options": [{"id": "A", "name": "Bench"}, {"id": "B", "name": "Counter"}]}),
            encoding="utf-8")
        write_record(self.ws / "records" / "decisions.json", [
            {"gate": "directions", "round": "directions-r01", "shown": ["Bench", "River"],
             "chosen": "Bench"},
            {"gate": "system", "round": "directions-r01", "shown": ["kit"], "chosen": "kit"}])
        found = [f for f in audit.audit(self.ws)["findings"] if f["check"] == "direction-names"]
        self.assertEqual([f["level"] for f in found], ["problem", "warning"])
        self.assertIn("'Counter' in the plan but 'Loop' on the board", found[0]["message"])
        self.assertIn("board does not show: River", found[1]["message"])

    def test_open_packages_after_the_kit(self):
        self.assertNotIn("open-packages", self.checks())  # before the kit: nothing to offer
        for part in kit.LOCK_PARTS:
            locks.lock_part(self.ws, part, "client approved the kit: yes")
        found = self.checks()["open-packages"]
        self.assertEqual(found["level"], "warning")
        self.assertIn("package stop", found["fix"])
        set_step(self.ws, "handover", "Anything missing before we finish?")
        self.assertEqual(self.checks()["open-packages"]["level"], "problem")
        packages.stop(self.ws, "stop here")
        self.assertNotIn("open-packages", self.checks())

    def test_a_changed_locked_part_is_a_problem(self):
        brand = self.ws / "brand.json"
        locks.lock_part(self.ws, "identity", "approved")
        data = json.loads(brand.read_text(encoding="utf-8"))
        data.setdefault("identity", {})["name"] = "Changed Name"
        brand.write_text(json.dumps(data), encoding="utf-8")
        found = self.checks()["locked-part-changed"]
        self.assertEqual(found["level"], "problem")


if __name__ == "__main__":
    unittest.main()

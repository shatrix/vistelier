import json
import os
import unittest
from pathlib import Path

from tests.helpers import run_cli, temp_dir
from vistelier.cli_util import UserError
from vistelier.state import (GATES, check_round_id, STEPS, load_state, record_decision, resume_point,
                             save_state, set_step)
from vistelier.workspace import init_workspace


BAD_ROUND_IDS = ("", ".", "..", ".hidden", "../x", "a/b", "a\\b", "a\0b", "/abs")


class RoundIdTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.ws = init_workspace(self.root)

    def test_good_ids_pass(self):
        for rid in ("logo-r01", "system-r12", "a.b", "Ü-1"):
            check_round_id(rid)

    def test_bad_ids_refused(self):
        for rid in BAD_ROUND_IDS:
            with self.assertRaises(UserError, msg=repr(rid)) as cm:
                check_round_id(rid)
            self.assertIn("not a round id", str(cm.exception))

    def test_set_step_refuses_bad_round(self):
        for rid in BAD_ROUND_IDS[1:]:
            with self.assertRaises(UserError, msg=repr(rid)):
                set_step(self.ws, "logo", round=rid)
        self.assertIsNone(load_state(self.ws).get("round"))
        set_step(self.ws, "logo", round="logo-r01")
        set_step(self.ws, "logo", round="")  # the internal way to clear a round
        self.assertIsNone(load_state(self.ws)["round"])

    def test_cli_refuses_bad_round_everywhere(self):
        for rid in ("../x", "", ".hidden", "a/b"):
            for args in (("step", "logo", "--round", rid), ("board", "--round", rid),
                         ("sheet", rid), ("sheet", rid, "--brand"),
                         ("export", "launch", "--draft", "--round", rid)):
                if args[0] == "step" and rid == "":
                    continue  # an empty --round on step clears the round
                code, out = run_cli(*args, "--project", str(self.root), cwd=self.root)
                self.assertEqual((code, out["ok"]), (1, False), (args, out))
        self.assertIsNone(load_state(self.ws).get("round"))


class StateTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.ws = init_workspace(self.root)

    def read(self, rel: str) -> str:
        return (self.ws / rel).read_text(encoding="utf-8")

    def decisions(self) -> list:
        return json.loads(self.read("records/decisions.json"))

    def test_constants(self):
        self.assertEqual(STEPS, ("hello", "discovery", "taste", "brief", "directions",
                                 "logo", "system", "packages", "handover"))
        self.assertEqual(GATES, ("taste", "brief", "directions", "logo", "system"))

    def test_set_step_persists(self):
        state = set_step(self.ws, "logo", "Which mark?")
        self.assertEqual((state["step"], state["open_question"]), ("logo", "Which mark?"))
        again = load_state(self.ws)
        self.assertEqual((again["step"], again["open_question"]), ("logo", "Which mark?"))
        self.assertEqual(again["tool"], "vistelier")
        set_step(self.ws, "system")
        self.assertIsNone(load_state(self.ws)["open_question"])

    def test_unknown_step_rejected(self):
        with self.assertRaises(UserError):
            set_step(self.ws, "party")
        self.assertEqual(load_state(self.ws)["step"], "hello")

    def test_save_is_atomic_and_formatted(self):
        state = load_state(self.ws)
        state["step"] = "brief"
        save_state(self.ws, state)
        text = self.read("records/studio.json")
        self.assertEqual(text, json.dumps(json.loads(text), sort_keys=True, indent=2,
                                          ensure_ascii=False) + "\n")
        self.assertEqual(sorted(os.listdir(self.ws / "records")),
                         ["assets-licences.md", "brief.md", "decisions.json", "journal.md",
                          "placeholders.md", "references", "studio.json"])

    def test_record_decision_for_a_gate(self):
        state = load_state(self.ws)
        state["round"] = "logo-r02"
        save_state(self.ws, state)
        entry = record_decision(self.ws, "logo", ["A", "B"], "B, but warmer", "B",
                                "reads best small", [{"option": "A", "why": "too busy"}])
        self.assertEqual(set(entry), {"date", "gate", "round", "shown", "said", "chosen",
                                      "why", "rejected"})
        self.assertEqual(self.decisions(), [entry])
        self.assertEqual(entry["round"], "logo-r02")
        gate = load_state(self.ws)["gates"]["logo"]
        self.assertEqual(gate, {"date": entry["date"], "chosen": "B"})
        journal = self.read("records/journal.md").splitlines()
        self.assertTrue(journal[0].startswith("# Journal"))
        self.assertIn(f"## {entry['date']} · logo: B", journal)
        text = self.read("records/journal.md")
        self.assertIn("B, but warmer", text)
        self.assertIn("reads best small", text)
        self.assertLess(text.index("· logo: B"), text.index("workspace created"))

    def test_two_decisions_in_order_newest_journal_first(self):
        record_decision(self.ws, "taste", [], "calm", "calm", "fits", [])
        record_decision(self.ws, "logo", ["A"], "A", "A", "simple", [])
        self.assertEqual([d["gate"] for d in self.decisions()], ["taste", "logo"])
        text = self.read("records/journal.md")
        self.assertLess(text.index("· logo: A"), text.index("· taste: calm"))
        self.assertEqual(set(load_state(self.ws)["gates"]), {"taste", "logo"})

    def test_non_gate_decision_leaves_gates_alone(self):
        record_decision(self.ws, "packages", [], "", "web", "needed", [])
        self.assertEqual(load_state(self.ws)["gates"], {})
        self.assertEqual(len(self.decisions()), 1)

    def test_unknown_gate_rejected(self):
        with self.assertRaises(UserError):
            record_decision(self.ws, "logos", [], "", "A", "x", [])
        self.assertEqual(json.loads((self.ws / "records/decisions.json").read_text()), [])

    def test_broken_studio_json_is_reported_and_untouched(self):
        path = self.ws / "records" / "studio.json"
        path.write_text('{\n  "step": "hello",\n  oops\n}\n', encoding="utf-8")
        before = path.read_bytes()
        journal = self.read("records/journal.md")
        for fn in (lambda: load_state(self.ws), lambda: set_step(self.ws, "logo"),
                   lambda: record_decision(self.ws, "logo", [], "", "A", "x", [])):
            with self.assertRaises(UserError) as cm:
                fn()
            self.assertIn("studio.json", str(cm.exception))
            self.assertIn("line 3", str(cm.exception))
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(json.loads((self.ws / "records/decisions.json").read_text()), [])
        self.assertEqual(self.read("records/journal.md"), journal)

    def test_wrong_shapes_rejected(self):
        path = self.ws / "records" / "studio.json"
        for bad in ('[]', '{"gates": []}', '{"locks": 3}'):
            path.write_text(bad, encoding="utf-8")
            with self.assertRaises(UserError):
                load_state(self.ws)

    def test_resume_point(self):
        self.assertEqual(resume_point({"step": "logo", "round": "logo-r02",
                                       "open_question": "Which mark?"}),
                         "step logo, round logo-r02, waiting for: Which mark?")
        self.assertEqual(resume_point({"step": "hello", "round": None, "open_question": None}),
                         "step hello")


class StateCliTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.ws = init_workspace(self.root)

    def test_cli_flow(self):
        code, out = run_cli("status", cwd=self.root)
        self.assertEqual(code, 0, out)
        self.assertEqual((out["step"], out["round"], out["open_question"], out["gates"]),
                         ("hello", None, None, {}))
        self.assertEqual(out["resume"], "step hello")
        code, out = run_cli("step", "logo", "--question", "Which mark?", cwd=self.root)
        self.assertEqual(code, 0, out)
        code, out = run_cli("decide", "--gate", "logo", "--chosen", "B", "--why", "clear",
                            "--said", "B please", "--shown", "A,B,C",
                            "--rejected-json", '[{"option": "A", "why": "busy"}]',
                            cwd=self.root)
        self.assertEqual(code, 0, out)
        code, out = run_cli("status", cwd=self.root)
        self.assertEqual(out["gates"]["logo"]["chosen"], "B")
        self.assertEqual(out["resume"], "step logo")  # the decision answered the question
        d = json.loads((self.ws / "records" / "decisions.json").read_text(encoding="utf-8"))
        self.assertEqual((d[0]["shown"], d[0]["rejected"]),
                         (["A", "B", "C"], [{"option": "A", "why": "busy"}]))

    def test_set_step_round(self):
        state = set_step(self.ws, "directions", round="dir-r01")
        self.assertEqual(state["round"], "dir-r01")
        set_step(self.ws, "directions")
        self.assertEqual(load_state(self.ws)["round"], "dir-r01")

    def test_cli_step_round(self):
        code, out = run_cli("step", "logo", "--round", "logo-r01", cwd=self.root)
        self.assertEqual((code, out["round"]), (0, "logo-r01"))
        self.assertEqual(load_state(self.ws)["round"], "logo-r01")

    def test_step_change_clears_round(self):
        set_step(self.ws, "logo", None, "logo-r01")
        self.assertEqual(set_step(self.ws, "logo", "Q?")["round"], "logo-r01")
        self.assertIsNone(set_step(self.ws, "system")["round"])
        self.assertIsNone(load_state(self.ws)["round"])
        self.assertEqual(set_step(self.ws, "packages", None, "pk-r01")["round"], "pk-r01")

    def test_decide_clears_open_question(self):
        set_step(self.ws, "logo", "Which mark?")
        run_cli("decide", "--gate", "logo", "--chosen", "A", "--why", "clear", cwd=self.root)
        code, out = run_cli("status", cwd=self.root)
        self.assertIsNone(out["open_question"])
        self.assertNotIn("waiting", out["resume"])

    def test_cli_step_empty_round_clears(self):
        run_cli("step", "logo", "--round", "logo-r01", cwd=self.root)
        code, out = run_cli("step", "logo", "--round", "", cwd=self.root)
        self.assertEqual((code, out["round"]), (0, None))
        self.assertIsNone(load_state(self.ws)["round"])

    def test_save_keeps_file_mode(self):
        path = self.ws / "records" / "studio.json"
        os.chmod(path, 0o640)
        save_state(self.ws, load_state(self.ws))
        self.assertEqual(path.stat().st_mode & 0o777, 0o640)

    def test_new_file_mode_follows_umask(self):
        from vistelier.state import _write_atomic
        path = self.ws / "records" / "new.json"
        old = os.umask(0o027)
        try:
            _write_atomic(path, "[]\n")
        finally:
            os.umask(old)
        self.assertEqual(path.stat().st_mode & 0o777, 0o640)

    def test_rejected_must_be_list_of_dicts(self):
        for bad in ("A", ["A"], {"option": "A"}, None):
            with self.assertRaises(UserError, msg=repr(bad)):
                record_decision(self.ws, "logo", [], "", "B", "why", bad)
        self.assertEqual(json.loads((self.ws / "records/decisions.json").read_text()), [])

    def test_cli_errors(self):
        for args in (("step", "party"), ("decide", "--gate", "logo", "--chosen", "B"),
                     ("decide", "--gate", "logo", "--chosen", "B", "--why", "x",
                      "--rejected-json", "{oops"),
                     ("decide", "--gate", "logo", "--chosen", "B", "--why", "x",
                      "--rejected-json", '["A"]')):
            code, out = run_cli(*args, cwd=self.root)
            self.assertEqual((code, out["ok"]), (1, False), args)
        code, out = run_cli("status", cwd=Path(self.root) / "..")
        self.assertEqual(code, 1)


class EmitCodeTests(unittest.TestCase):
    def test_emit_exit_code(self):
        import contextlib
        import io
        from vistelier import cli_util
        for code in (0, 1):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf), self.assertRaises(SystemExit) as cm:
                cli_util.emit(violations=[], code=code)
            self.assertEqual(cm.exception.code, code)
            self.assertEqual(json.loads(buf.getvalue()), {"ok": True, "violations": []})


if __name__ == "__main__":
    unittest.main()

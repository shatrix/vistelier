import unittest

from tests.helpers import run_cli  # noqa: F401  (puts the skill scripts on sys.path)
from vistelier import journey


class JourneyTests(unittest.TestCase):
    def test_step_actions(self):
        tell, action = journey.for_step("discovery")
        self.assertIn("what is the project, and who is it for?", tell)
        self.assertEqual(tell.count("?"), 1)
        # the first question is said once, in tell; next only waits and lists the others
        self.assertEqual(action, {"action": "wait",
                                  "then_ask": list(journey.DISCOVERY_QUESTIONS[1:])})
        tell, action = journey.for_step("taste", "taste-r01")
        self.assertEqual(action, {"action": "run", "command": "vst.py tiles taste-r01"})
        tell, action = journey.for_step("directions", "directions-r01")
        self.assertEqual(action["action"], "make")
        self.assertTrue(action["command"].startswith("vst.py directions plan directions-r01"))
        self.assertEqual(action["then"], "vst.py directions sample directions-r01")
        tell, action = journey.for_step("system", "system-r01")
        self.assertEqual(action, {"action": "run", "command": "vst.py kit draft --round system-r01"})
        tell, action = journey.for_step("handover")
        self.assertEqual(action["action"], "wait")

    def test_open_question_waits(self):
        tell, action = journey.for_step("logo", "logo-r01", "Which mark?")
        self.assertEqual(tell, "Which mark?")
        self.assertEqual(action, {"action": "wait", "question": "Which mark?"})

    def test_gates_advance_one_step(self):
        expected = {"taste": "brief", "brief": "directions", "directions": "logo",
                    "logo": "system", "system": "packages", "packages": "handover"}
        for gate, step in expected.items():
            with self.subTest(gate=gate):
                tell, action = journey.for_gate(gate)
                self.assertEqual(action["action"], "step")
                self.assertEqual(action["step"], step)
                self.assertTrue(tell)

    def test_locked_system_moves_to_handover(self):
        tell, action = journey.for_step("system", "system-r01", None, "quick", True)
        self.assertEqual(action["action"], "step")
        self.assertEqual(action["step"], "handover")
        tell, action = journey.for_status("system", "system-r01", None, "quick", True)
        self.assertEqual(action["step"], "handover")

    def test_status_without_state(self):
        tell, action = journey.for_status(None, None, None, "quick")
        self.assertEqual(action["action"], "run")
        self.assertEqual(action["command"], "vst.py start")

    def test_mode_label(self):
        self.assertEqual(journey.mode_label("full"), "full journey")
        self.assertEqual(journey.mode_label("quick"), "quick path")
        self.assertEqual(journey.mode_label(None), "quick path")

    def test_step_list(self):
        self.assertEqual(journey.step_list()[0], "hello")
        self.assertIn("handover", journey.step_list())


if __name__ == "__main__":
    unittest.main()

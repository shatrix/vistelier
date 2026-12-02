import json
import os
import stat
import time
import unittest
from pathlib import Path
from unittest import mock

from tests.helpers import run_cli, temp_dir
from vistelier import env

CAPABILITIES = ("vector", "ui", "print", "deck", "photo", "raw", "motion", "animation2d",
                "video", "model3d", "material", "render3d", "sound", "web", "capture", "pdf")


def stub(directory: Path, name: str, body: str) -> None:
    path = directory / name
    path.write_text("#!/bin/sh\n" + body + "\n", encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


class EnvTests(unittest.TestCase):
    def setUp(self):
        self._tmp = temp_dir()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.routing = env.load_routing()

    def test_routing_shape(self):
        self.assertEqual(tuple(self.routing["capabilities"]), CAPABILITIES)
        for tool_id, tool in self.routing["tools"].items():
            self.assertIn(tool["kind"], ("artcraft", "external"), tool_id)
            self.assertTrue(tool["command"])
            self.assertIsInstance(tool["version_args"], list)
            self.assertIsInstance(tool["install"], list, tool_id)
            self.assertTrue(tool["install"], tool_id)
            self.assertTrue(all(isinstance(c, str) and c.strip() for c in tool["install"]), tool_id)
            if tool["kind"] == "artcraft":
                self.assertEqual(tool["install"],
                                 ["sh .agents/skills/artcraft/scripts/install.sh"], tool_id)
        for cap, order in self.routing["capabilities"].items():
            self.assertTrue(order, cap)
            for tool_id in order:
                self.assertIn(tool_id, self.routing["tools"])
        caps = self.routing["capabilities"]
        self.assertEqual(caps["ui"], ["figcraft", "browser"])
        self.assertEqual(caps["vector"], ["vectorcraft", "inkscape", "rsvg"])
        self.assertEqual(caps["motion"], ["effectcraft", "blender"])
        self.assertEqual(caps["video"], ["filmcraft", "ffmpeg"])
        self.assertEqual(caps["web"], ["browser"])
        self.assertEqual(caps["capture"], ["browser"])
        self.assertEqual(self.routing["tools"]["browser"]["command"], "playwright")
        for cap in ("model3d", "render3d"):
            self.assertEqual(caps[cap][-1], "blender")
            self.assertEqual(self.routing["tools"][caps[cap][0]]["kind"], "artcraft")

    def test_routing_has_no_figma_or_generation(self):
        text = json.dumps(self.routing).lower()
        self.assertNotIn("figma", text)
        self.assertNotIn("generat", text)

    def test_route_prefers_first_found_tool(self):
        stub(self.bin, "figcraft-cli", 'echo "figcraft-cli 9.9"')
        stub(self.bin, "ffmpeg", 'echo "ffmpeg version 1.2"')
        detected = env.detect_tools(self.routing, path=str(self.bin))
        self.assertEqual(detected["figcraft"],
                         {"command": "figcraft-cli", "found": True, "version": "figcraft-cli 9.9"})
        self.assertEqual(detected["vectorcraft"],
                         {"command": "vectorcraft-cli", "found": False, "version": None})
        self.assertEqual(env.route(self.routing, detected, "ui"), "figcraft")
        self.assertEqual(env.route(self.routing, detected, "video"), "ffmpeg")
        self.assertIsNone(env.route(self.routing, detected, "sound"))

    def test_route_skips_missing_first_choice(self):
        stub(self.bin, "playwright", 'echo "Version 1.0"')
        detected = env.detect_tools(self.routing, path=str(self.bin))
        self.assertEqual(env.route(self.routing, detected, "ui"), "browser")

    def test_slow_tool_is_found_without_version(self):
        stub(self.bin, "figcraft-cli", "sleep 10")
        start = time.monotonic()
        detected = env.detect_tools(self.routing, path=str(self.bin))
        self.assertLess(time.monotonic() - start, 7)
        self.assertEqual(detected["figcraft"],
                         {"command": "figcraft-cli", "found": True, "version": None})

    def test_cli_with_empty_path(self):
        run_cli("init", cwd=self.root)
        with mock.patch.dict(os.environ, {"PATH": ""}):
            code, out = run_cli("env", cwd=self.root)
        self.assertEqual(code, 0, out)
        self.assertTrue(out["ok"])
        self.assertEqual(sorted(out["missing_capabilities"]), sorted(CAPABILITIES))
        self.assertTrue(all(v is None for v in out["capabilities"].values()))
        self.assertTrue(all(not t["found"] for t in out["tools"].values()))
        record = json.loads((self.root / "brand" / "records" / "environment.json")
                            .read_text(encoding="utf-8"))
        self.assertEqual(record, {k: out[k] for k in record})

    def test_cli_in_project_path_with_space_and_umlaut(self):
        project = self.root / "my project ü"
        project.mkdir()
        stub(self.bin, "soundcraft-cli", 'echo "soundcraft-cli 1.0"')
        run_cli("init", cwd=project)
        with mock.patch.dict(os.environ, {"PATH": str(self.bin)}):
            code, out = run_cli("env", "--project", str(project), cwd=self.root)
        self.assertEqual(code, 0, out)
        self.assertEqual(out["capabilities"]["sound"], "soundcraft")
        self.assertTrue((project / "brand" / "records" / "environment.json").is_file())

    def test_failing_version_command_gives_no_version(self):
        stub(self.bin, "figcraft-cli", 'echo "figcraft-cli 1.0"; exit 3')
        detected = env.detect_tools(self.routing, path=str(self.bin))
        self.assertEqual(detected["figcraft"],
                         {"command": "figcraft-cli", "found": True, "version": None})

    def test_version_is_first_stdout_line_not_stderr(self):
        stub(self.bin, "figcraft-cli", 'echo "warning noise" >&2; printf "\\nfigcraft-cli 2.0\\nmore\\n"')
        stub(self.bin, "ffmpeg", 'echo "ffmpeg 3.0" >&2')
        stub(self.bin, "soundcraft-cli", "yes | head -c 5000000")
        detected = env.detect_tools(self.routing, path=str(self.bin))
        self.assertEqual(detected["figcraft"]["version"], "figcraft-cli 2.0")
        self.assertEqual(detected["ffmpeg"]["version"], "ffmpeg 3.0")
        self.assertEqual(detected["soundcraft"]["version"], "y")

    def test_install_field_values(self):
        tools = self.routing["tools"]
        self.assertEqual(tools["blender"]["install"], ["sudo apt install blender"])
        self.assertEqual(tools["ffmpeg"]["install"], ["sudo apt install ffmpeg"])
        self.assertEqual(tools["inkscape"]["install"], ["sudo apt install inkscape"])
        self.assertEqual(tools["rsvg"]["install"], ["sudo apt install librsvg2-bin"])
        self.assertEqual(tools["browser"]["install"],
                         ["sudo apt install pipx", "pipx install playwright",
                          "playwright install chromium"])

    def test_bad_install_field_is_refused(self):
        from vistelier.cli_util import UserError
        bad = json.loads(json.dumps(self.routing))
        bad["tools"]["blender"]["install"] = "sudo apt install blender"
        path = self.root / "routing.json"
        path.write_text(json.dumps(bad), encoding="utf-8")
        with mock.patch.object(env, "ROUTING_FILE", path):
            with self.assertRaises(UserError):
                env.load_routing()

    def test_install_offers_for_every_capability_with_no_tools(self):
        result = env.environment(self.routing, path=str(self.bin))
        offers = result["install_offers"]
        self.assertEqual([o["capability"] for o in offers], sorted(CAPABILITIES))
        for offer in offers:
            first = self.routing["capabilities"][offer["capability"]][0]
            self.assertEqual(offer["tool"], first)
            self.assertEqual(offer["install"], self.routing["tools"][first]["install"])

    def test_install_offers_empty_with_all_tools(self):
        for tool in self.routing["tools"].values():
            stub(self.bin, tool["command"], 'echo "x 1.0"')
        result = env.environment(self.routing, path=str(self.bin))
        self.assertEqual(result["missing_capabilities"], [])
        self.assertEqual(result["install_offers"], [])

    def test_install_offers_only_for_missing(self):
        stub(self.bin, "ffmpeg", 'echo "ffmpeg 1"')
        result = env.environment(self.routing, path=str(self.bin))
        caps = [o["capability"] for o in result["install_offers"]]
        self.assertNotIn("video", caps)
        self.assertIn("sound", caps)

    def test_only_first_choice_offered_when_fallback_also_missing(self):
        result = env.environment(self.routing, path=str(self.bin))
        by_cap = {o["capability"]: o for o in result["install_offers"]}
        self.assertEqual(by_cap["vector"]["tool"], "vectorcraft")
        self.assertEqual(by_cap["video"]["tool"], "filmcraft")
        tools = [o["tool"] for o in result["install_offers"]]
        for fallback in ("inkscape", "rsvg", "ffmpeg", "blender"):
            self.assertNotIn(fallback, tools)

    def test_install_commands_are_distinct_in_first_seen_order(self):
        result = env.environment(self.routing, path=str(self.bin))
        commands = result["install_commands"]
        self.assertEqual(len(commands), len(set(commands)))
        expected = []
        for offer in result["install_offers"]:
            for c in offer["install"]:
                if c not in expected:
                    expected.append(c)
        self.assertEqual(commands, expected)
        self.assertEqual(commands.count("sh .agents/skills/artcraft/scripts/install.sh"), 1)
        for tool in self.routing["tools"].values():
            stub(self.bin, tool["command"], 'echo "x 1.0"')
        self.assertEqual(env.environment(self.routing, path=str(self.bin))["install_commands"], [])

    def test_cli_env_has_install_offers(self):
        run_cli("init", cwd=self.root)
        with mock.patch.dict(os.environ, {"PATH": ""}):
            code, out = run_cli("env", cwd=self.root)
        self.assertEqual(len(out["install_offers"]), len(CAPABILITIES))

    def test_cli_without_workspace_fails(self):
        code, out = run_cli("env", cwd=self.root)
        self.assertEqual(code, 1)
        self.assertFalse(out["ok"])


if __name__ == "__main__":
    unittest.main()

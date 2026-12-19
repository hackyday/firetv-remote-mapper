import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from remotemapper.actions import Executor
from remotemapper.platform_actions import (
    DESTRUCTIVE_SYSTEM_ACTIONS,
    SYSTEM_ACTION_LABELS,
    resolve_system,
)


class FakeBackend:
    name = "fake"

    def __init__(self):
        self.calls = []

    def send_key(self, combo):
        from remotemapper import keycodes

        keycodes.linux_evdev_codes(combo)
        self.calls.append(("key", combo))

    def send_native(self, button):
        self.calls.append(("native", button))

    def type_text(self, text):
        self.calls.append(("text", text))


class PlatformActionTest(unittest.TestCase):
    def test_every_system_action_resolves_on_every_platform(self):
        for action_id in SYSTEM_ACTION_LABELS:
            for platform in ("linux", "windows", "macos"):
                spec = resolve_system(action_id, platform)
                self.assertIn(spec["kind"], ("keys", "exec", "shell"), f"{action_id} on {platform}")

    def test_lock(self):
        self.assertEqual(resolve_system("lock", "linux")["argv"], ["loginctl", "lock-session"])
        self.assertEqual(resolve_system("lock", "windows")["argv"][0], "rundll32.exe")
        self.assertIn("osascript", resolve_system("lock", "macos")["argv"])

    def test_media_keys(self):
        for platform in ("linux", "windows", "macos"):
            self.assertEqual(resolve_system("volume_up", platform), {"kind": "keys", "combo": "volume_up"})
            self.assertEqual(resolve_system("play_pause", platform), {"kind": "keys", "combo": "play_pause"})

    def test_screenshot(self):
        self.assertEqual(resolve_system("screenshot", "linux")["kind"], "shell")
        self.assertEqual(resolve_system("screenshot", "windows")["combo"], "super+printscreen")
        self.assertIn("screencapture", resolve_system("screenshot", "macos")["command"])

    def test_destructive_set(self):
        self.assertIn("shutdown", DESTRUCTIVE_SYSTEM_ACTIONS)
        self.assertNotIn("lock", DESTRUCTIVE_SYSTEM_ACTIONS)

    def test_unknown(self):
        self.assertEqual(resolve_system("nope", "linux"), {"kind": "none"})


class ExecutorTest(unittest.TestCase):
    def setUp(self):
        self.backend = FakeBackend()
        self.logs = []
        self.executor = Executor("linux", self.backend, lambda level, msg: self.logs.append((level, msg)))

    def test_plan_key(self):
        ops = self.executor.plan({"type": "key", "keys": "ctrl+c"})
        self.assertEqual(ops, [{"op": "keys", "combo": "ctrl+c"}])

    def test_plan_passthrough(self):
        ops = self.executor.plan({"type": "passthrough"}, button="select")
        self.assertEqual(ops, [{"op": "native", "button": "select"}])

    def test_plan_url_and_command(self):
        self.assertEqual(self.executor.plan({"type": "url", "url": "example.com"})[0], {"op": "url", "url": "example.com"})
        self.assertEqual(self.executor.plan({"type": "command", "command": "echo hi"})[0]["op"], "command")
        self.assertEqual(self.executor.plan({"type": "app", "target": "firefox"})[0], {"op": "app", "target": "firefox"})

    def test_plan_system_per_platform(self):
        op = self.executor.plan({"type": "system", "action": "lock"}, platform="windows")[0]
        self.assertEqual(op["op"], "exec")
        self.assertEqual(op["argv"][0], "rundll32.exe")
        op = self.executor.plan({"type": "system", "action": "volume_up"}, platform="macos")[0]
        self.assertEqual(op, {"op": "keys", "combo": "volume_up"})

    def test_plan_macro(self):
        action = {
            "type": "macro",
            "steps": [
                {"type": "key", "keys": "ctrl+c"},
                {"type": "delay", "ms": 50},
                {"type": "text", "text": "hello"},
                {"type": "system", "action": "mute"},
            ],
        }
        ops = self.executor.plan(action, "linux")
        self.assertEqual([op["op"] for op in ops], ["keys", "delay", "text", "keys"])
        self.assertEqual(ops[1]["ms"], 50)
        self.assertEqual(ops[3]["combo"], "mute")

    def test_preview_lines(self):
        result = self.executor.preview({"type": "key", "keys": "alt+tab"})
        self.assertTrue(result["ok"])
        self.assertEqual(result["lines"], ["Send keys: alt+tab"])

    def test_execute_key_and_native(self):
        self.assertEqual(self.executor.execute({"type": "key", "keys": "ctrl+t"})["ok"], True)
        self.assertEqual(self.executor.execute({"type": "passthrough"}, "select")["ok"], True)
        self.assertEqual(self.backend.calls, [("key", "ctrl+t"), ("native", "select")])

    def test_execute_macro(self):
        action = {
            "type": "macro",
            "steps": [
                {"type": "key", "keys": "ctrl+a"},
                {"type": "delay", "ms": 5},
                {"type": "text", "text": "hi"},
            ],
        }
        self.assertTrue(self.executor.execute(action)["ok"])
        self.assertEqual(self.backend.calls, [("key", "ctrl+a"), ("text", "hi")])

    def test_execute_invalid_key_reports_error(self):
        result = self.executor.execute({"type": "key", "keys": "ctrl+doesnotexist"})
        self.assertFalse(result["ok"])
        self.assertIn("unknown key", result["error"])

    def test_empty_key_reports_error(self):
        result = self.executor.execute({"type": "key", "keys": ""})
        self.assertFalse(result["ok"])


if __name__ == "__main__":
    unittest.main()
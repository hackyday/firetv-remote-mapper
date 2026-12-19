import os
import sys
import tempfile
import threading
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from remotemapper.actions import Executor
from remotemapper.controller import Controller


class FakeBackend:
    name = "fake"

    def __init__(self):
        self.calls = []
        self.capture = True

    def send_key(self, combo):
        from remotemapper import keycodes

        keycodes.linux_evdev_codes(combo)
        self.calls.append(("key", combo))

    def send_native(self, button):
        self.calls.append(("native", button))

    def type_text(self, text):
        self.calls.append(("text", text))

    def status(self):
        return {
            "backend": "fake",
            "connected": True,
            "capture": self.capture,
            "devices": ["fake"],
            "note": "",
        }

    def set_capture(self, enabled):
        self.capture = bool(enabled)

    def stop(self):
        pass


class ControllerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.keys = []
        self.logs = []
        self.actions = []
        self.controller = Controller(
            os.path.join(self.tmp.name, "config.json"),
            on_key=lambda button, pressed: self.keys.append((button, pressed)),
            on_log=lambda level, message: self.logs.append((level, message)),
            on_action=lambda button, result: self.actions.append((button, result)),
        )
        self.fake = FakeBackend()
        self.controller.backend = self.fake
        self.controller.executor = Executor("linux", self.fake)
        self.controller.capture = True
        self.controller._running = True
        self.worker = threading.Thread(target=self.controller._action_worker, daemon=True)
        self.worker.start()

    def tearDown(self):
        self.controller._running = False
        self.controller._queue.put(None)
        self.worker.join(timeout=1)
        self.tmp.cleanup()

    def _wait_calls(self, timeout=2):
        deadline = time.time() + timeout
        while time.time() < deadline and not self.fake.calls:
            time.sleep(0.01)

    def test_press_runs_mapped_action(self):
        self.controller.config["mappings"]["prime"] = {"default": {"type": "key", "keys": "ctrl+p"}}
        self.controller._button_event("prime", True)
        self._wait_calls()
        self.assertEqual(self.fake.calls, [("key", "ctrl+p")])
        self.assertIn(("prime", True), self.keys)

    def test_capture_off_does_not_run(self):
        self.controller.capture = False
        self.controller.config["mappings"]["prime"] = {"default": {"type": "key", "keys": "ctrl+p"}}
        self.controller._button_event("prime", True)
        time.sleep(0.3)
        self.assertEqual(self.fake.calls, [])

    def test_none_action_not_executed(self):
        self.controller.config["mappings"]["prime"] = {"default": {"type": "none"}}
        self.controller._button_event("prime", True)
        time.sleep(0.3)
        self.assertEqual(self.fake.calls, [])

    def test_passthrough(self):
        self.controller.config["mappings"]["select"] = {"default": {"type": "passthrough"}}
        self.controller._button_event("select", True)
        self._wait_calls()
        self.assertEqual(self.fake.calls, [("native", "select")])

    def test_key_release_does_not_execute(self):
        self.controller.config["mappings"]["prime"] = {"default": {"type": "key", "keys": "ctrl+p"}}
        self.controller._button_event("prime", False)
        time.sleep(0.3)
        self.assertEqual(self.fake.calls, [])
        self.assertIn(("prime", False), self.keys)

    def test_per_os_override_is_used(self):
        self.controller.config["mappings"]["power"] = {
            "default": {"type": "system", "action": "lock"},
            "linux": {"type": "key", "keys": "ctrl+alt+l"},
        }
        self.controller._button_event("power", True)
        self._wait_calls()
        self.assertEqual(self.fake.calls, [("key", "ctrl+alt+l")])

    def test_set_capture_persists_setting(self):
        status = self.controller.set_capture(False)
        self.assertFalse(status["capture"])
        self.assertFalse(self.fake.capture)
        self.assertTrue(os.path.exists(self.controller.config_path))
        import json

        with open(self.controller.config_path, "r", encoding="utf-8") as handle:
            saved = json.load(handle)
        self.assertFalse(saved["settings"]["capture_on_start"])

    def test_apply_preset(self):
        config = self.controller.apply_preset("media")
        self.assertEqual(config["mappings"]["playpause"]["default"], {"type": "system", "action": "play_pause"})
        self.assertIn(("info", "preset applied: media"), self.logs)

    def test_run_action_calls_back(self):
        self.controller.run_action({"type": "key", "keys": "ctrl+p"}, "prime")
        deadline = time.time() + 2
        while time.time() < deadline and not self.actions:
            time.sleep(0.01)
        self.assertTrue(self.actions)
        button, result = self.actions[0]
        self.assertEqual(button, "prime")
        self.assertTrue(result["ok"])


if __name__ == "__main__":
    unittest.main()
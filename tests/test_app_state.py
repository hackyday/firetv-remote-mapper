import os
import sys
import tempfile
import threading
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from remotemapper.actions import Executor
from remotemapper.server import AppState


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

    def status(self):
        return {"backend": "fake", "connected": True, "capture": True, "devices": ["fake"], "note": ""}

    def set_capture(self, enabled):
        pass

    def stop(self):
        pass


class AppStateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.state = AppState(os.path.join(self.tmp.name, "config.json"))
        self.fake = FakeBackend()
        self.state.backend = self.fake
        self.state.executor = Executor("linux", self.fake)
        self.state.capture = True
        self.state._running = True
        self.worker = threading.Thread(target=self.state._action_worker, daemon=True)
        self.worker.start()

    def tearDown(self):
        self.state._running = False
        self.state._actions.put(None)
        self.worker.join(timeout=1)
        self.tmp.cleanup()

    def test_press_runs_mapped_action(self):
        self.state.config["mappings"]["prime"] = {"default": {"type": "key", "keys": "ctrl+p"}}
        self.state._on_button("prime", True)
        deadline = time.time() + 2
        while time.time() < deadline and not self.fake.calls:
            time.sleep(0.01)
        self.assertEqual(self.fake.calls, [("key", "ctrl+p")])

    def test_capture_off_does_not_run(self):
        self.state.capture = False
        self.state.config["mappings"]["prime"] = {"default": {"type": "key", "keys": "ctrl+p"}}
        self.state._on_button("prime", True)
        time.sleep(0.3)
        self.assertEqual(self.fake.calls, [])

    def test_none_action_not_executed(self):
        self.state.config["mappings"]["prime"] = {"default": {"type": "none"}}
        self.state._on_button("prime", True)
        time.sleep(0.3)
        self.assertEqual(self.fake.calls, [])

    def test_passthrough(self):
        self.state.config["mappings"]["select"] = {"default": {"type": "passthrough"}}
        self.state._on_button("select", True)
        deadline = time.time() + 2
        while time.time() < deadline and not self.fake.calls:
            time.sleep(0.01)
        self.assertEqual(self.fake.calls, [("native", "select")])

    def test_key_release_does_not_execute(self):
        self.state.config["mappings"]["prime"] = {"default": {"type": "key", "keys": "ctrl+p"}}
        self.state._on_button("prime", False)
        time.sleep(0.3)
        self.assertEqual(self.fake.calls, [])


if __name__ == "__main__":
    unittest.main()
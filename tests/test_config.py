import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from remotemapper.buttons import BUTTON_IDS
from remotemapper.config import (
    default_config,
    export_config,
    import_config,
    macro_lines,
    normalize_action,
    normalize_config,
    parse_macro_line,
    parse_macro_lines,
    preset_mappings,
    resolve_action,
    save_config,
    load_config,
)


class ConfigTest(unittest.TestCase):
    def test_default_has_all_buttons(self):
        cfg = default_config()
        self.assertEqual(set(cfg["mappings"]), set(BUTTON_IDS))
        self.assertEqual(resolve_action(cfg, "up", "linux"), {"type": "passthrough"})
        self.assertEqual(resolve_action(cfg, "netflix", "windows")["type"], "url")

    def test_per_os_override(self):
        cfg = default_config()
        cfg["mappings"]["power"] = {
            "default": {"type": "system", "action": "lock"},
            "linux": {"type": "command", "command": "notify-send hi"},
        }
        cfg = normalize_config(cfg)
        self.assertEqual(resolve_action(cfg, "power", "linux"), {"type": "command", "command": "notify-send hi"})
        self.assertEqual(resolve_action(cfg, "power", "windows"), {"type": "system", "action": "lock"})

    def test_normalize_mapping_shorthand(self):
        raw = {"mappings": {"up": {"type": "key", "keys": "up"}}}
        cfg = normalize_config(raw)
        self.assertEqual(resolve_action(cfg, "up", "linux"), {"type": "key", "keys": "up"})
        self.assertEqual(resolve_action(cfg, "down", "linux"), {"type": "passthrough"})

    def test_unknown_action(self):
        self.assertEqual(normalize_action({"type": "bogus"}), {"type": "none"})
        self.assertEqual(normalize_action(None), {"type": "none"})
        self.assertEqual(normalize_action({"type": "system", "action": "nope"})["action"], "lock")

    def test_macro_lines_roundtrip(self):
        text = "# comment\nkey ctrl+alt+t\ndelay 250\ntext hello world\nurl https://example.com\napp firefox\nsystem lock\ncommand echo hi\nclipboard copied"
        steps = parse_macro_lines(text)
        self.assertEqual(steps[0], {"type": "key", "keys": "ctrl+alt+t"})
        self.assertEqual(steps[1], {"type": "delay", "ms": 250})
        self.assertEqual(steps[2], {"type": "text", "text": "hello world"})
        self.assertEqual(steps[4], {"type": "app", "target": "firefox"})
        self.assertEqual(parse_macro_line("system lock"), {"type": "system", "action": "lock"})
        normalized = normalize_action({"type": "macro", "steps": steps})
        self.assertEqual(normalized["steps"], steps)
        lines = macro_lines(steps)
        self.assertIn("key ctrl+alt+t", lines)
        self.assertIn("delay 250", lines)

    def test_macro_invalid_line(self):
        with self.assertRaises(ValueError):
            parse_macro_line("delay soon")
        with self.assertRaises(ValueError):
            parse_macro_line("system bogus")
        with self.assertRaises(ValueError):
            parse_macro_line("explode now")

    def test_macro_string_steps_accepted(self):
        action = normalize_action({"type": "macro", "steps": "key ctrl+c\ndelay 100\nnone"})
        self.assertEqual(action["steps"], [{"type": "key", "keys": "ctrl+c"}, {"type": "delay", "ms": 100}])

    def test_presets(self):
        native = preset_mappings("native")
        self.assertEqual(native["up"]["default"], {"type": "passthrough"})
        self.assertEqual(native["prime"]["default"]["type"], "url")
        media = preset_mappings("media")
        self.assertEqual(media["playpause"]["default"], {"type": "system", "action": "play_pause"})

    def test_save_load_roundtrip(self):
        cfg = default_config()
        cfg["mappings"]["home"] = {"default": {"type": "url", "url": "https://example.com"}}
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "sub", "config.json")
            save_config(cfg, path)
            loaded = load_config(path)
            self.assertEqual(resolve_action(loaded, "home", "linux"), {"type": "url", "url": "https://example.com"})

    def test_import_export(self):
        cfg = default_config()
        text = export_config(cfg)
        self.assertEqual(import_config(text), normalize_config(json.loads(text)))


if __name__ == "__main__":
    unittest.main()
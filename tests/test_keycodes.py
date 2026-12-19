import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from remotemapper import keycodes


class KeycodeTest(unittest.TestCase):
    def test_parse_combo(self):
        self.assertEqual(keycodes.parse_combo("Ctrl+Alt+T"), (["ctrl", "alt"], "t"))
        self.assertEqual(keycodes.parse_combo("super+shift+s"), (["super", "shift"], "s"))
        self.assertEqual(keycodes.parse_combo("cmd+space"), (["super"], "space"))
        self.assertEqual(keycodes.parse_combo("f13"), ([], "f13"))
        self.assertEqual(keycodes.parse_combo("play_pause"), ([], "play_pause"))
        self.assertEqual(keycodes.parse_combo("ctrl++"), (["ctrl"], "plus"))

    def test_parse_combo_errors(self):
        with self.assertRaises(ValueError):
            keycodes.parse_combo("")
        with self.assertRaises(ValueError):
            keycodes.parse_combo("ctrl+alt")
        with self.assertRaises(ValueError):
            keycodes.parse_combo("a+b")

    def test_normalize(self):
        self.assertEqual(keycodes.normalize_combo("shift+control+a"), "ctrl+shift+a")
        self.assertEqual(keycodes.normalize_combo("win+d"), "super+d")

    def test_linux_codes(self):
        self.assertEqual(keycodes.linux_evdev_codes("ctrl+alt+t"), [29, 56, 20])
        self.assertEqual(keycodes.linux_evdev_codes("volume_up"), [115])
        with self.assertRaises(KeyError):
            keycodes.linux_evdev_codes("ctrl+doesnotexist")

    def test_windows_codes(self):
        self.assertEqual(keycodes.windows_vk_codes("ctrl+shift+esc"), [(0x11, False), (0x10, False), (0x1B, False)])
        self.assertEqual(keycodes.windows_vk_codes("volume_up"), [(0xAF, True)])

    def test_macos_key(self):
        flags, keycode = keycodes.macos_key("cmd+space")
        self.assertEqual(flags, 0x100000)
        self.assertEqual(keycode, 49)
        flags, keycode = keycodes.macos_key("ctrl+alt+up")
        self.assertEqual(flags, 0x40000 | 0x80000)
        self.assertEqual(keycode, 126)

    def test_text_keys(self):
        keys = keycodes.linux_text_keys("Hi!")
        self.assertEqual(keys[0], (keycodes.LINUX_KEYCODES["h"], True))
        self.assertEqual(keys[1], (keycodes.LINUX_KEYCODES["i"], False))
        self.assertEqual(keys[2], (keycodes.LINUX_KEYCODES["1"], True))
        self.assertEqual(keycodes.linux_text_keys("\n"), [(keycodes.LINUX_KEYCODES["enter"], False)])


if __name__ == "__main__":
    unittest.main()
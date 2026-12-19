import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from remotemapper.buttons import ReportParser, BUTTON_IDS


class ReportParserTest(unittest.TestCase):
    def setUp(self):
        self.parser = ReportParser()

    def test_keyboard_report(self):
        self.assertEqual(self.parser.feed(bytes([0x01, 0x00, 0x4F, 0x00])), [("right", True)])
        self.assertEqual(self.parser.feed(bytes([0x01, 0x00, 0x4F, 0x00])), [])
        self.assertEqual(self.parser.feed(bytes([0x01, 0x00, 0x00, 0x00])), [("right", False)])

    def test_keyboard_two_keys(self):
        events = self.parser.feed(bytes([0x01, 0x00, 0x52, 0x58]))
        self.assertEqual(set(events), {("up", True), ("select", True)})
        events = self.parser.feed(bytes([0x01, 0x00, 0x58, 0x00]))
        self.assertEqual(events, [("up", False)])

    def test_consumer_report(self):
        self.assertEqual(self.parser.feed(bytes([0x02, 0xCD, 0x00, 0x00, 0x00])), [("playpause", True)])
        self.assertEqual(self.parser.feed(bytes([0x02, 0x00, 0x00, 0x00, 0x00])), [("playpause", False)])

    def test_consumer_two_usages(self):
        events = self.parser.feed(bytes([0x02, 0xE9, 0x00, 0xE2, 0x00]))
        self.assertEqual(set(events), {("volup", True), ("mute", True)})

    def test_guide_and_home(self):
        self.assertEqual(self.parser.feed(bytes([0x02, 0x8D, 0x00, 0x00, 0x00])), [("guide", True)])
        self.assertEqual(self.parser.feed(bytes([0x02, 0x00, 0x00, 0x00, 0x00])), [("guide", False)])
        self.assertEqual(self.parser.feed(bytes([0x02, 0x23, 0x02, 0x00, 0x00])), [("home", True)])

    def test_vendor_app_reports(self):
        for code, button in [(0xA1, "prime"), (0xA2, "netflix"), (0xA3, "disney"), (0xA4, "amazonmusic")]:
            self.assertEqual(self.parser.feed(bytes([0xEF, code, 0, 0, 0])), [(button, True)])
            self.assertEqual(self.parser.feed(bytes([0xEF, code, 0, 0, 0])), [])
            self.assertEqual(self.parser.feed(bytes([0xEF, 0, 0, 0, 0])), [(button, False)])

    def test_unknown_and_short_reports(self):
        self.assertEqual(self.parser.feed(b""), [])
        self.assertEqual(self.parser.feed(bytes([0x03, 0x50])), [])
        self.assertEqual(self.parser.feed(bytes([0x01, 0x00])), [])

    def test_all_buttons_covered(self):
        parser = ReportParser()
        seen = set()
        for usage in (0x66, 0x52, 0x51, 0x50, 0x4F, 0x58, 0xF1):
            seen.update(b for b, _ in parser.feed(bytes([0x01, 0, usage, 0])))
        parser = ReportParser()
        for usage in (0x221, 0x223, 0x040, 0x0B4, 0x0CD, 0x0B3, 0x0E2, 0x0E9, 0x0EA, 0x08D):
            seen.update(b for b, _ in parser.feed(bytes([0x02, usage & 0xFF, usage >> 8, 0, 0])))
        parser = ReportParser()
        for code in (0xA1, 0xA2, 0xA3, 0xA4):
            seen.update(b for b, _ in parser.feed(bytes([0xEF, code, 0, 0, 0])))
        self.assertEqual(seen, set(BUTTON_IDS))


if __name__ == "__main__":
    unittest.main()
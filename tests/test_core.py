"""PC-side tests for board/core.py and the pure helpers in the views (run with plain Python)."""
import os
import sys
import types
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "board"))

# Stub the CircuitPython-only modules so the board files import on a PC.
for name in ("board", "digitalio", "neopixel_write", "displayio", "terminalio", "busio",
             "fourwire", "adafruit_st7789", "analogio"):
    sys.modules.setdefault(name, types.ModuleType(name))
sys.modules["adafruit_st7789"].ST7789 = object


class _Font:
    def get_bounding_box(self):
        return (6, 12)

    def get_glyph(self, c):
        return types.SimpleNamespace(tile_index=c - 32)


sys.modules["terminalio"].FONT = _Font()

from core import Core, SESSION, WEEK  # noqa: E402
import led_view  # noqa: E402
import screen_view  # noqa: E402


class CoreTests(unittest.TestCase):
    def test_first_update_does_not_alert(self):
        c = Core(True)
        c.update(85, 96, 1000, 100000, 0)
        self.assertEqual(c.pop_events(), [])
        self.assertEqual(c.alerted, [80, 95])

    def test_crossing_alerts_once_and_highest_only(self):
        c = Core(True)
        c.update(50, 10, 10000, 100000, 0)
        c.update(81, 10, 9880, 99880, 120)
        self.assertEqual(c.pop_events(), [("alert", SESSION, 80)])
        c.update(82, 10, 9760, 99760, 240)
        self.assertEqual(c.pop_events(), [])
        c.update(97, 10, 9640, 99640, 360)
        self.assertEqual(c.pop_events(), [("alert", SESSION, 95)])
        c2 = Core(True)
        c2.update(10, 70, 10000, 100000, 0)
        c2.update(10, 99, 9880, 99880, 120)
        self.assertEqual(c2.pop_events(), [("alert", WEEK, 95)])

    def test_rearm_on_window_reset(self):
        c = Core(True)
        c.update(50, 10, 600, 100000, 0)
        c.update(85, 10, 480, 99880, 120)
        c.pop_events()
        # window resets: seconds jump up by > 10 min vs local countdown
        c.update(2, 10, 18000, 99760, 240)
        self.assertEqual(c.alerted[SESSION], 0)
        c.update(81, 10, 17880, 99640, 360)
        self.assertEqual(c.pop_events(), [("alert", SESSION, 80)])

    def test_no_window_means_zero(self):
        c = Core(True)
        c.update(55, 20, -1, 1000, 0)
        self.assertEqual(c.pct[SESSION], 0.0)
        self.assertEqual(c.left(SESSION, 10), -1)

    def test_countdown_stale_rising(self):
        c = Core(True)
        self.assertTrue(c.waiting)
        c.update(10, 5, 1000, 5000, 100)
        self.assertEqual(c.left(SESSION, 400), 700)
        self.assertEqual(c.left(SESSION, 5000), 0)
        self.assertFalse(c.rising(100))
        c.update(12, 5, 900, 4900, 200)
        self.assertTrue(c.rising(250))
        self.assertFalse(c.rising(200 + 301))
        self.assertFalse(c.stale(200 + 899))
        self.assertTrue(c.stale(200 + 900))
        self.assertEqual(c.age_min(200 + 125), 2)


class FakePx:
    def __init__(self):
        self.pos = [(0, 0, 0)] * 10
        self.brightness = 0.15

    def show(self):
        pass


class LedTests(unittest.TestCase):
    def draw(self, c, now=1000.0):
        px = FakePx()
        led_view.LedView(c, px).draw(now, False)
        return px.pos

    def test_gauge_47(self):
        c = Core(True)
        c.update(47, 0, 10000, 100000, 0)
        pos = self.draw(c, now=1.3)  # blink phase off (int(1.3/0.65)=2 -> on); pick off phase
        pos = self.draw(c, now=0.7)
        self.assertEqual(pos[:4], [led_view.ORANGE] * 4)
        self.assertEqual(pos[4], (178, 49, 14))   # 70 % of orange
        self.assertEqual(pos[5], (0, 0, 0))

    def test_amber_and_red_tip(self):
        c = Core(True)
        c.update(85, 0, 10000, 100000, 0)
        pos = self.draw(c, 0.7)
        self.assertEqual(pos[7], led_view.ORANGE)
        self.assertEqual(pos[8], led_view._scale(led_view.AMBER, 0.5))

    def test_limit(self):
        c = Core(True)
        c.update(100, 0, 10000, 100000, 0)
        pos = self.draw(c, 0.7)
        self.assertEqual(pos[0], led_view.ORANGE)
        self.assertEqual(pos[1:], [led_view.RED] * 9)

    def test_week_time_left_uses_7(self):
        c = Core(True)
        c.update(10, 10, 10000, 9 * 86400, 0)
        c.view = WEEK
        c.show_time_left = True
        pos = self.draw(c, 0.7)
        self.assertEqual(pos[:7], [led_view.PALE[1]] * 7)
        self.assertEqual(pos[7:], [(0, 0, 0)] * 3)

    def test_leds_off_dark(self):
        c = Core(False)
        px = FakePx()
        led_view.LedView(c, px).draw(0.1, False)
        self.assertEqual(px.brightness, 0)


class FmtTests(unittest.TestCase):
    def test_fmt(self):
        f = screen_view.fmt
        self.assertEqual(f(8100, False), "2h 15m")
        self.assertEqual(f(4 * 86400 + 12 * 3600, True), "4d 12h")
        self.assertEqual(f(4 * 86400 + 12 * 3600, True, ""), "4d12h")
        self.assertEqual(f(59, False), "1m")
        self.assertEqual(f(-1, False), "--")
        self.assertEqual(screen_view._big_scale("100%"), 5)
        self.assertEqual(screen_view._big_scale("LIMIT"), 4)
        self.assertEqual(screen_view._big_scale("23h59m"), 3)


if __name__ == "__main__":
    unittest.main()

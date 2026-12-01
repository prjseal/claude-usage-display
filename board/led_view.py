# led_view.py - the LED version: 10-LED ring gauge.
# Positions are clockwise from top right (0) to top left (9); px.py maps them to pixels.
from core import SESSION
from px import OFF

ORANGE = (255, 70, 20)
VIOLET = (110, 30, 255)
AMBER = (255, 150, 0)
RED = (255, 0, 0)
PALE = ((128, 70, 45), (85, 65, 128))   # pale orange / pale violet at ~50 %
STALE_WHITE = (77, 77, 77)               # white at ~30 %
WHITE = (255, 255, 255)
VIEW_COL = (ORANGE, VIOLET)

BRIGHT = 0.15
DIM = 0.04
STEP_S = 0.17     # "in use" refill step
HOLD_STEPS = 5
FLASH_S = 0.23
BLINK_S = 0.65


def _scale(c, f):
    return (int(c[0] * f), int(c[1] * f), int(c[2] * f))


class LedView:
    def __init__(self, core, px):
        self.c = core
        self.px = px
        self.flash = None        # ("view", t0, new_view) or ("soundoff", t0)
        self.last = None

    def event(self, ev, now):
        k = ev[0]
        if k == "view":
            self.flash = ("view", now, ev[1])
        elif k == "sound" and not ev[1]:
            self.flash = ("soundoff", now)

    def _gauge(self, pos, level, n, col, lead):
        if level > n:
            level = n
        full = int(level)
        frac = level - full
        for i in range(full):
            pos[i] = col
        last = full - 1
        if frac > 0.05 and full < n:
            pos[full] = _scale(lead, frac)
            last = full
        elif last >= 0:
            pos[last] = lead
        return last

    def draw(self, now, dark):
        c = self.c
        px = self.px
        pos = [OFF] * 10
        if c.leds_on:
            m = c.view
            col = VIEW_COL[m]
            fl = self.flash
            busy = False
            if fl is not None and fl[0] == "view":
                n = 1 if fl[2] == SESSION else 2
                step = int((now - fl[1]) / FLASH_S)
                if step < 2 * n:
                    busy = True
                    if step % 2 == 0:
                        for i in range(10):
                            pos[i] = col
                else:
                    self.flash = None
            if busy:
                pass
            elif c.show_time_left:
                left = c.left(m, now)
                if left > 0:
                    if m == SESSION:
                        self._gauge(pos, left / 1800, 10, PALE[0], PALE[0])
                    else:
                        self._gauge(pos, left / 86400, 7, PALE[1], PALE[1])
            elif c.limit(m):
                for i in range(1, 10):
                    pos[i] = RED
                pos[0] = col
            else:
                p = c.pct[m]
                lead = RED if p >= 95 else (AMBER if p >= 80 else col)
                level = p / 10
                self._gauge(pos, level, 10, col, lead)
                if c.rising(now):
                    lit = int(level + 0.999)
                    step = int(now / STEP_S) % (lit + HOLD_STEPS)
                    for i in range(step, 10):
                        pos[i] = OFF
            if fl is not None and fl[0] == "soundoff":
                if now - fl[1] < FLASH_S:
                    pos[9] = WHITE
                else:
                    self.flash = None
            if (c.waiting or c.stale(now)) and int(now / BLINK_S) % 2 == 0:
                pos[9] = STALE_WHITE
            b = DIM if dark else BRIGHT
        else:
            b = 0
        if pos != self.last or b != px.brightness:
            self.last = pos
            px.pos = pos
            px.brightness = b
            px.show()

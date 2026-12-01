# screen_view.py - the screen version on the TFT Gizmo (240x240 ST7789).
import gc

import board
import busio
import displayio
import fourwire
from adafruit_st7789 import ST7789

from core import SESSION, WEEK
from gfx import CW, Text, rect

BLACK = 0x000000
BAR_BG = 0x141414
GREY = 0x8A8A8A
WHITE = 0xF2F2F2
ORANGE = 0xD97757
VIOLET = 0x8F6BFF
AMBER = 0xF2A33A
RED = 0xE8302A
PALE = (0xFFC4A5, 0xC8B6FF)
PCOL = (ORANGE, VIOLET)
TRACK = 0x1C1C1E
DIVIDER = 0x262626
LIMIT_BG = 0x3A0D0B
STALE_BAR = 0x3A3A3A
DARK_SEG = 0x0B0B0B
STALE_BLINK = (0x555555, 0x2A2A2A)
BANNER_TEXT = 0x141414
BANNER_LIGHT = 0xE9E7E2

SEG_W = 19      # segment width
TILE_W = 22     # segment + 3 px gap
TILE_H = 12
STEP_S = 0.17
HOLD_STEPS = 5
FRAME_S = 0.1
BLINK_S = 0.65

# bar tiles: 0 empty, 1 full colour1, 2 full colour2, 3-6 partial colour1 (1/5..4/5), 7-10 partial colour2
_T_EMPTY, _T_FULL1, _T_FULL2, _T_PART1, _T_PART2 = 0, 1, 2, 3, 7


def _bar_bitmap():
    bmp = displayio.Bitmap(TILE_W * 11, TILE_H, 4)
    for t in range(11):
        if t == 0:
            fill, c = 0, 1
        elif t <= 2:
            fill, c = SEG_W, t
        else:
            k = (t - 3) % 4 + 1
            c = 1 if t < 7 else 2
            fill = SEG_W * k // 5
        for x in range(TILE_W):
            v = 3 if x >= SEG_W else (c if x < fill else 0)
            for y in range(TILE_H):
                bmp[t * TILE_W + x, y] = v
    return bmp


def _icon_bitmap():
    # two 14x10 tiles: speaker with waves (sound on), speaker with X (sound off)
    bmp = displayio.Bitmap(28, 10, 2)
    for o in (0, 14):
        for y in range(3, 7):
            for x in range(0, 3):
                bmp[o + x, y] = 1
        for x in range(3, 7):
            h = x - 2
            for y in range(5 - h, 5 + h):
                if 0 <= y < 10:
                    bmp[o + x, y] = 1
    for y in (2, 7):          # waves
        bmp[9, y] = 1
        bmp[12, y - 1 if y == 2 else y + 1] = 1
    for y in range(3, 7):
        bmp[10, y] = 1
    for y in range(1, 9):
        bmp[13, y] = 1
    for i in range(5):        # X
        bmp[14 + 8 + i, 2 + i] = 1
        bmp[14 + 12 - i, 2 + i] = 1
    return bmp


def _triangle_bitmap():
    bmp = displayio.Bitmap(7, 6, 2)
    for y in range(6):
        half = (y * 7) // 12
        for x in range(3 - half, 4 + half):
            bmp[x, y] = 1
    return bmp


def fmt(secs, week, sp=" "):
    if secs < 0:
        return "--"
    mins = (int(secs) + 59) // 60
    h, mi = divmod(mins, 60)
    if week and h >= 24:
        return "%dd%s%dh" % (h // 24, sp, h % 24)
    if h:
        return "%dh%s%dm" % (h, sp, mi)
    return "%dm" % mi


def _big_scale(text):
    for s in (5, 4, 3):
        if 6 + len(text) * CW * s <= 126:
            return s
    return 2


class _Panel:
    def __init__(self, root, m, y0, bar_bmp, tri_bmp):
        self.m = m
        col = PCOL[m]
        g, self.bg = rect(0, y0, 240, 104, BLACK, unit=8)
        root.append(g)
        self.label = Text(14, 8, y0 + 3, col, 2, text=("5-HOUR SESSION", "WEEK")[m])
        self.big = Text(6, 6, y0 + 22, WHITE, 5)
        self.small = Text(9, 232, y0 + 26, GREY, 1, align=1)
        self.val = Text(7, 232, y0 + 42, WHITE, 2, align=1)
        self.tag = Text(6, 232, y0 + 66, col, 1, align=1, text="IN USE")
        self.tri_pal = displayio.Palette(2)
        self.tri_pal.make_transparent(0)
        self.tri_pal[1] = col
        self.tri = displayio.TileGrid(tri_bmp, pixel_shader=self.tri_pal, x=232 - 6 * CW - 10, y=y0 + 69)
        self.bar_pal = displayio.Palette(4)
        self.bar_pal[0] = TRACK
        self.bar_pal.make_transparent(3)
        self.bar = displayio.TileGrid(bar_bmp, pixel_shader=self.bar_pal, width=10, height=1,
                                      tile_width=TILE_W, tile_height=TILE_H, x=8, y=y0 + 88)
        for t in (self.label, self.big, self.small, self.val, self.tag):
            root.append(t.group)
        root.append(self.tri)
        root.append(self.bar)
        self.tiles = [0] * 10

    def _pal(self, pal, i, c):
        if pal[i] != c:
            pal[i] = c

    def set_tag(self, on):
        self.tag.hidden = not on
        self.tri.hidden = not on

    def bar_level(self, level, n, lead):
        """Fill `level` segments (float) of the first n; segments >= n use colour2 (dark)."""
        t = self.tiles
        if level > n:
            level = n
        full = int(level)
        frac = level - full
        last = full - 1
        for i in range(10):
            if i >= n:
                t[i] = _T_FULL2
            elif i < full:
                t[i] = _T_FULL1
            elif i == full and frac >= 0.1:
                k = int(frac * 5 + 0.5)
                k = 1 if k < 1 else (4 if k > 4 else k)
                t[i] = _T_PART1 + k - 1
                last = i
            else:
                t[i] = _T_EMPTY
        if lead and last >= 0:
            t[last] = _T_FULL2 if t[last] == _T_FULL1 else t[last] + 4
        return int(level + 0.999)

    def apply_tiles(self, upto=10):
        bar = self.bar
        t = self.tiles
        for i in range(10):
            v = t[i] if i < upto else _T_EMPTY
            if bar[i] != v:
                bar[i] = v

    def draw(self, c, now, stale):
        m = self.m
        col = PCOL[m]
        week = m == WEEK
        p = c.pct[m]
        left = c.left(m, now)
        rising = c.rising(now)
        upto = 10
        if c.show_time_left:
            self._pal(self.bg, 0, BLACK)
            txt = fmt(left, week, "")
            self.big.set(txt)
            self.big.set_scale(_big_scale(txt))
            self.big.color(GREY if stale else PALE[m])
            self.small.set("used")
            self.val.set("%d%%" % int(p))
            c1, c2 = PALE[m], DARK_SEG
            if left < 0:
                level = 0
            else:
                level = left / 86400 if week else left / 1800
            self.bar_level(level, 7 if week else 10, False)
        elif c.limit(m):
            self._pal(self.bg, 0, LIMIT_BG)
            self.big.set("LIMIT")
            self.big.set_scale(_big_scale("LIMIT"))
            self.big.color(GREY if stale else RED)
            self.small.set("back in")
            self.val.set(fmt(left, week))
            c1, c2 = col, RED
            t = self.tiles
            t[0] = _T_FULL1
            for i in range(1, 10):
                t[i] = _T_FULL2
        else:
            self._pal(self.bg, 0, BLACK)
            txt = "%d%%" % int(p)
            self.big.set(txt)
            self.big.set_scale(_big_scale(txt))
            self.big.color(GREY if stale else (RED if p >= 95 else (AMBER if p >= 80 else WHITE)))
            self.small.set("resets in")
            self.val.set(fmt(left, week))
            c1 = col
            c2 = RED if p >= 95 else (AMBER if p >= 80 else col)
            lit = self.bar_level(p / 10, 10, True)
            if rising:
                upto = int(now / STEP_S) % (lit + HOLD_STEPS)
        if stale:
            c1 = c2 = STALE_BAR
        self._pal(self.bar_pal, 1, c1)
        self._pal(self.bar_pal, 2, c2)
        self.apply_tiles(upto)
        self.label.color(GREY if stale else col)
        self.small.color(GREY)
        self.val.color(GREY if stale else WHITE)
        self.set_tag(rising and not stale)


class ScreenView:
    def __init__(self, core):
        self.c = core
        displayio.release_displays()
        spi = busio.SPI(board.SCL, MOSI=board.SDA)
        bus = fourwire.FourWire(spi, command=board.TX, chip_select=board.RX, reset=None,
                                baudrate=24000000)
        self.display = ST7789(bus, width=240, height=240, rowstart=80,
                              backlight_pin=board.A3, rotation=180, auto_refresh=False)
        self.bright = None
        self.main = None   # built on the first update, after the waiting screen is freed (RAM)

        # waiting screen (power-up only)
        w = displayio.Group()
        w.append(Text(12, 120, 64, ORANGE, 2, align=2, text="CLAUDE USAGE").group)
        w.append(Text(11, 120, 100, WHITE, 2, align=2, text="Waiting for").group)
        self.dots = Text(10, 120 - 5 * 2 * CW, 126, WHITE, 2, text="your PC...")
        w.append(self.dots.group)
        w.append(Text(25, 120, 180, GREY, 1, align=2, text="Is the PC script running?").group)
        self.waiting = w

        self.banner = None   # (text, colour, until)
        self.next_frame = 0.0
        self.display.root_group = w

    def _build_main(self):
        self.display.root_group = None
        self.waiting = self.dots = None
        gc.collect()
        root = displayio.Group()
        g, self.top_bg = rect(0, 0, 240, 22, BAR_BG, unit=2)
        root.append(g)
        self.top = Text(20, 6, 5, GREY)
        root.append(self.top.group)
        icon_pal = displayio.Palette(2)
        icon_pal.make_transparent(0)
        icon_pal[1] = GREY
        self.icon = displayio.TileGrid(_icon_bitmap(), pixel_shader=icon_pal, width=1, height=1,
                                       tile_width=14, tile_height=10, x=213, y=6)
        root.append(self.icon)
        root.append(rect(8, 132, 224, 1, DIVIDER)[0])
        bar_bmp = _bar_bitmap()
        tri_bmp = _triangle_bitmap()
        self.panels = (_Panel(root, SESSION, 26, bar_bmp, tri_bmp),
                       _Panel(root, WEEK, 136, bar_bmp, tri_bmp))
        self.main = root
        gc.collect()
        print("screen built, mem_free", gc.mem_free())

    def event(self, ev, now):
        k = ev[0]
        if k == "alert":
            name = "SESSION" if ev[1] == SESSION else "WEEK"
            self.banner = ("%s PASSED %d%%" % (name, ev[2]), AMBER if ev[2] < 95 else RED, now + 4)
        elif k == "sound":
            self.banner = (("SOUND OFF", "SOUND ON")[ev[1]], (0xBBBBBB, 0x5FD38A)[ev[1]], now + 2)
        elif k == "time_left":
            self.banner = (("% USED", "TIME LEFT")[ev[1]], BANNER_LIGHT, now + 1.5)
        elif k == "leds":
            self.banner = (("LEDS OFF", "LEDS ON")[ev[1]], BANNER_LIGHT, now + 1.5)
        self.next_frame = 0  # show it right away

    def _top(self, c):
        if self.top_bg[0] != c:
            self.top_bg[0] = c

    def draw(self, now, dark):
        if now < self.next_frame:
            return
        self.next_frame = now + FRAME_S
        self._draw(now, dark)
        # auto_refresh is off: a background refresh landing inside the light sensor's
        # 2 ms LED blank would stretch it into a visible flicker on the ring.
        self.display.refresh(target_frames_per_second=None)

    def _draw(self, now, dark):
        c = self.c
        b = 0.3 if dark else 1.0
        if b != self.bright:
            self.bright = b
            self.display.brightness = b
        if c.waiting:
            n = int(now / 0.5) % 4
            self.dots.set("your PC" + "." * n)
            return
        if self.main is None:
            self._build_main()
            self.display.root_group = self.main
        stale = c.stale(now)
        bn = self.banner
        if bn is not None and now >= bn[2]:
            bn = self.banner = None
        top = self.top
        if bn is not None:
            self._top(bn[1])
            top.move(120, 2)
            top.set(bn[0])
            top.color(BANNER_TEXT)
            self.icon.hidden = True
        else:
            self.icon.hidden = False
            self.icon[0] = 0 if c.sound_on else 1
            top.move(6, 0)
            age = c.age_min(now)
            if stale:
                self._top(STALE_BLINK[int(now / BLINK_S) % 2])
                top.set("NO UPDATE %d MIN" % age)
                top.color(WHITE)
            else:
                self._top(BAR_BG)
                top.set("Updated just now" if age < 1 else "Updated %d min ago" % age)
                top.color(GREY)
        for p in self.panels:
            p.draw(c, now, stale)

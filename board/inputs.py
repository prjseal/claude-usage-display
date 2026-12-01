# inputs.py - taps, buttons (A, B, A+B chord, A held), slide switch, light sensor (dark room).
# poll() returns a list of event strings:
#   "tap1" single tap, "tap2" double tap, "a", "b", "ab" chord, "a_hold" A held ~1 s,
#   "sw_usage" / "sw_time" slide switch moved, "dark" / "light" dark-room change.
# (Wave detection was tried and removed: too weak in a dim room without visible extra light.)
import struct
import time

import analogio
import board
import busio
import digitalio

# ---- tuning (Stage 4 measurements; see TUNING.md) ----
TAP_FIRST_G = 0.65      # a tap must jolt at least this much
TAP_SECOND_G = 0.35     # second tap of a double can be weaker
TAP_FLOOR_G = 0.25      # ignore anything below this
TAP_CLUSTER_S = 0.12    # one jolt rings for about this long
DOUBLE_WINDOW_S = 0.35  # second tap must start within this of the first
BUTTON_TAP_BLOCK_S = 1.0
STARTUP_TAP_BLOCK_S = 2.0
CHORD_S = 0.25
HOLD_S = 1.0            # hold A this long = switch the ring's session/week view

LIGHT_PERIOD_S = 0.1
LIGHT_EMA = 0.02        # slow "normal" room level (read with the LEDs blanked for ~2 ms)
DARK_ON = 1500          # normal level below this = dark room
DARK_OFF = 2500         # hysteresis

_G_PER_LSB = 0.001      # high-res, +/-2 g: 1 mg per digit (after >> 4)


class _Accel:
    """Minimal LIS3DH driver: 400 Hz, +/-2 g, FIFO in stream mode."""

    ADDR = 0x19

    def __init__(self):
        self.i2c = busio.I2C(board.ACCELEROMETER_SCL, board.ACCELEROMETER_SDA)
        self.buf = bytearray(6 * 32)
        self.mv = memoryview(self.buf)
        self.reg = bytearray(2)
        self._w(0x20, 0x77)  # CTRL_REG1: 400 Hz, XYZ on
        self._w(0x23, 0x88)  # CTRL_REG4: BDU, high-res, +/-2 g
        self._w(0x24, 0x40)  # CTRL_REG5: FIFO enable
        self._w(0x2E, 0x80)  # FIFO_CTRL: stream mode
        self.last = None

    def _w(self, reg, val):
        self.reg[0] = reg
        self.reg[1] = val
        while not self.i2c.try_lock():
            pass
        try:
            self.i2c.writeto(self.ADDR, self.reg)
        finally:
            self.i2c.unlock()

    def _r(self, reg, n):
        self.reg[0] = reg
        mv = self.mv[:n]
        while not self.i2c.try_lock():
            pass
        try:
            self.i2c.writeto_then_readfrom(self.ADDR, self.reg, mv, out_end=1)
        finally:
            self.i2c.unlock()
        return mv

    def peak(self):
        """Largest sample-to-sample change (g, any axis) among samples since last call."""
        src = self._r(0x2F, 1)[0]
        n = 32 if src & 0x40 else src & 0x1F
        if n == 0:
            return 0.0
        data = self._r(0x28 | 0x80, 6 * n)
        best = 0
        last = self.last
        for i in range(n):
            x, y, z = struct.unpack_from("<hhh", data, 6 * i)
            if last is not None:
                d = max(abs(x - last[0]), abs(y - last[1]), abs(z - last[2]))
                if d > best:
                    best = d
            last = (x, y, z)
        self.last = last
        return (best >> 4) * _G_PER_LSB


def _din(pin, pull):
    d = digitalio.DigitalInOut(pin)
    d.switch_to_input(pull=pull)
    return d


class Inputs:
    def __init__(self, pixels=None):
        self.pixels = pixels  # blanked for ~2 ms around each light reading
        self.accel = _Accel()
        self.btn_a = _din(board.BUTTON_A, digitalio.Pull.DOWN)
        self.btn_b = _din(board.BUTTON_B, digitalio.Pull.DOWN)
        self.switch = _din(board.SLIDE_SWITCH, digitalio.Pull.UP)
        self.light = analogio.AnalogIn(board.LIGHT)

        now = time.monotonic()
        self.t_start = now
        # taps
        self.ev_start = None
        self.ev_peak = 0.0
        self.pending = None
        self.last_button = -10.0
        # buttons
        self.prev_a = False
        self.prev_b = False
        self.press_start = 0.0
        self.first = None
        self.chord = False
        self.held = False
        # switch (True = left = usage)
        self.prev_sw = self.switch.value
        # light
        self.next_light = now
        self.normal = None
        self.dark = False
        self.last_light = 0

    @property
    def switch_time_left(self):
        return not self.switch.value  # right = time left

    def poll(self):
        now = time.monotonic()
        ev = []
        self._buttons(now, ev)
        self._switch(ev)
        self._taps(now, ev)
        if now >= self.next_light:
            self.next_light = now + LIGHT_PERIOD_S
            self._light(now, ev)
        return ev

    # ---- buttons ----
    def _buttons(self, now, ev):
        a = self.btn_a.value
        b = self.btn_b.value
        if (a and not self.prev_a) or (b and not self.prev_b):
            self.last_button = now
            if not (self.prev_a or self.prev_b):
                self.press_start = now
                self.first = "a" if a else "b"
                self.chord = a and b
                if self.chord:
                    ev.append("ab")
            elif not self.chord and now - self.press_start <= CHORD_S:
                self.chord = True
                ev.append("ab")
        if (a and not b and self.first == "a" and not self.chord and not self.held
                and now - self.press_start >= HOLD_S):
            self.held = True  # fires once while still held; the release then does nothing
            ev.append("a_hold")
        if (self.prev_a or self.prev_b) and not (a or b):
            self.last_button = now
            if not self.chord and not self.held and self.first:
                ev.append(self.first)
            self.first = None
            self.chord = False
            self.held = False
        self.prev_a = a
        self.prev_b = b

    def _switch(self, ev):
        sw = self.switch.value
        if sw != self.prev_sw:
            self.prev_sw = sw
            self.last_button = time.monotonic()  # flicking the switch jolts the board too
            ev.append("sw_usage" if sw else "sw_time")

    # ---- taps ----
    def _taps(self, now, ev):
        p = self.accel.peak()
        if p > TAP_FLOOR_G:
            if self.ev_start is None:
                self.ev_start = now
                self.ev_peak = p
            elif p > self.ev_peak:
                self.ev_peak = p
        if self.ev_start is not None and now - self.ev_start >= TAP_CLUSTER_S:
            t = self.ev_start
            pk = self.ev_peak
            self.ev_start = None
            blocked = (t - self.last_button < BUTTON_TAP_BLOCK_S
                       or t - self.t_start < STARTUP_TAP_BLOCK_S
                       or self.prev_a or self.prev_b)
            if not blocked:
                if self.pending is not None and t - self.pending <= DOUBLE_WINDOW_S:
                    if pk >= TAP_SECOND_G:
                        self.pending = None
                        ev.append("tap2")
                elif pk >= TAP_FIRST_G:
                    self.pending = t
        if (self.pending is not None and self.ev_start is None
                and now - self.pending > DOUBLE_WINDOW_S + TAP_CLUSTER_S):
            self.pending = None
            ev.append("tap1")

    # ---- light ----
    def _read_light(self):
        """Room level. The LEDs shine into the sensor, so blank them for ~2 ms while reading."""
        px = self.pixels
        if px is None or px.brightness <= 0:
            return self.light.value
        px.raw(0)
        time.sleep(0.002)
        v = self.light.value
        px.show()
        return v

    def _light(self, now, ev):
        r = self._read_light()
        self.last_light = r
        if self.normal is None:
            self.normal = r
            self.dark = r < DARK_ON
            return
        self.normal += (r - self.normal) * LIGHT_EMA
        if self.dark and self.normal > DARK_OFF:
            self.dark = False
            ev.append("light")
        elif not self.dark and self.normal < DARK_ON:
            self.dark = True
            ev.append("dark")

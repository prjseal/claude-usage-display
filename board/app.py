# app.py - main loop: reads the display setting, wires core + inputs + views + sound,
# reads "U,<s%>,<w%>,<s secs>,<w secs>" lines from the PC on the USB data port.
import gc
import time

import usb_cdc

from core import Core
from inputs import Inputs
from px import Pixels
from sound import BEEP_ON, CHIRP_80, CHIRP_95, Sound


def _parse(line):
    try:
        parts = line.strip().split(b",")
        if len(parts) != 5 or parts[0] != b"U":
            return None
        s_pct = float(parts[1])
        w_pct = float(parts[2])
        s_sec = int(parts[3])
        w_sec = int(parts[4])
    except ValueError:
        return None
    if s_sec < -1 or w_sec < -1:
        return None
    return s_pct, w_pct, s_sec, w_sec


def _setting(name):
    # os.getenv() isn't compiled into the CPX build, so read settings.toml by hand.
    try:
        with open("/settings.toml") as f:
            for line in f:
                key, sep, val = line.partition("=")
                if sep and key.strip() == name:
                    val = val.split("#", 1)[0].strip()
                    return val.strip("\"'")
    except OSError:
        pass
    return None


def run():
    mode = _setting("USAGE_DISPLAY") or "leds"
    if mode not in ("leds", "screen", "both"):
        mode = "leds"
    px = Pixels()
    px.brightness = 0
    px.show()
    core = Core(leds_on=(mode != "screen"))
    inp = Inputs(px)
    snd = Sound()

    # The LED view always exists: A+B can switch the ring on in "screen" mode too.
    from led_view import LedView
    views = [LedView(core, px)]
    if mode in ("screen", "both"):
        from screen_view import ScreenView
        views.append(ScreenView(core))

    ser = usb_cdc.data
    if ser is not None:
        ser.timeout = 0
    buf = b""
    gc.collect()
    print("usage light: mode", mode, "mem_free", gc.mem_free())

    while True:
        now = time.monotonic()

        # ---- data from the PC ----
        if ser is not None and ser.in_waiting:
            buf += ser.read(ser.in_waiting)
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                v = _parse(line)
                if v is None:
                    print("bad line:", line)
                    continue
                core.update(v[0], v[1], v[2], v[3], now)
                ser.write(b"OK\n")
            if len(buf) > 200:
                buf = b""

        # ---- controls ----
        for e in inp.poll():
            if e == "tap1":
                core.set_time_left(not core.show_time_left)
            elif e == "tap2":
                core.set_sound(not core.sound_on)
            elif e == "a":
                core.set_sound(True)
            elif e == "b":
                core.set_sound(False)
            elif e == "ab":
                core.toggle_leds()
            elif e == "sw_usage":
                core.set_time_left(False)
            elif e == "sw_time":
                core.set_time_left(True)
            elif e == "a_hold":
                if core.leds_on:
                    core.toggle_view()

        # ---- events -> views and sound ----
        tune = None
        for ev in core.pop_events():
            for v in views:
                v.event(ev, now)
            if ev[0] == "alert" and core.sound_on:
                tune = CHIRP_95 if ev[2] >= 95 else (tune or CHIRP_80)
            elif ev[0] == "sound" and ev[1]:
                tune = tune or BEEP_ON

        for v in views:
            v.draw(now, inp.dark)

        if tune is not None:
            snd.play(tune)

        time.sleep(0.005)

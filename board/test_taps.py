# Stage 4 tap test: 8 g range, single-tap mode on the chip, single vs double decided in software.
# Prints SINGLE / DOUBLE, plus button and switch changes. Ring flashes green (single) / blue (double).
import time

import adafruit_lis3dh
import board
import busio
import digitalio
import neopixel

THRESHOLD = 90
DOUBLE_WINDOW = 0.35

px = neopixel.NeoPixel(board.NEOPIXEL, 10, brightness=0.1, auto_write=True)
px.fill(0)


def din(pin, pull):
    d = digitalio.DigitalInOut(pin)
    d.switch_to_input(pull=pull)
    return d


btn_a = din(board.BUTTON_A, digitalio.Pull.DOWN)
btn_b = din(board.BUTTON_B, digitalio.Pull.DOWN)
switch = din(board.SLIDE_SWITCH, digitalio.Pull.UP)

i2c = busio.I2C(board.ACCELEROMETER_SCL, board.ACCELEROMETER_SDA)
lis = adafruit_lis3dh.LIS3DH_I2C(i2c, address=0x19)
lis.range = adafruit_lis3dh.RANGE_8_G
lis.set_tap(1, THRESHOLD, time_limit=4, time_latency=17, time_window=110)
print("TAP TEST threshold", THRESHOLD)

last = None
last_button = -10.0
pending = None
t0 = time.monotonic()


def flash(c):
    px.fill(c)
    time.sleep(0.12)
    px.fill(0)


while True:
    now = time.monotonic() - t0
    state = (btn_a.value, btn_b.value, switch.value)
    if state != last:
        if last is not None and (state[0] or state[1]):
            last_button = now
        print("%.2f A=%d B=%d SW=%s" % (now, state[0], state[1], "L" if state[2] else "R"))
        last = state
    if lis.tapped:
        if now - last_button < 1.0:
            print("%.2f tap ignored (button)" % now)
        elif pending is not None and now - pending < DOUBLE_WINDOW:
            print("%.2f DOUBLE" % now)
            pending = None
            flash((0, 0, 255))
        else:
            pending = now
    if pending is not None and now - pending >= DOUBLE_WINDOW:
        print("%.2f SINGLE" % pending)
        pending = None
        flash((0, 255, 0))
    time.sleep(0.005)

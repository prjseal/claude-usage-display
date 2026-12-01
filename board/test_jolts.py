# Stage 4 tap calibration: measures the size of every jolt (sample-to-sample change, in g).
# Prints one line per jolt with its peak, plus button/switch changes. Ring flashes white on each jolt.
import time

import adafruit_lis3dh
import board
import busio
import digitalio
import neopixel

FLOOR = 0.25  # g; ignore anything smaller

px = neopixel.NeoPixel(board.NEOPIXEL, 10, brightness=0.05, auto_write=True)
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
lis.range = adafruit_lis3dh.RANGE_2_G
lis.data_rate = adafruit_lis3dh.DATARATE_400_HZ
print("JOLT TEST")

G = 9.80665
last = None
px_prev = lis.acceleration
peak = 0.0
peak_t = 0.0
event_start = None
t0 = time.monotonic()

while True:
    now = time.monotonic() - t0
    state = (btn_a.value, btn_b.value, switch.value)
    if state != last:
        print("%.2f A=%d B=%d SW=%s" % (now, state[0], state[1], "L" if state[2] else "R"))
        last = state
    a = lis.acceleration
    d = max(abs(a[0] - px_prev[0]), abs(a[1] - px_prev[1]), abs(a[2] - px_prev[2])) / G
    px_prev = a
    if d > FLOOR:
        if event_start is None:
            event_start = now
            px.fill((255, 255, 255))
        if d > peak:
            peak = d
            peak_t = now
    if event_start is not None and now - event_start > 0.15:
        print("%.2f JOLT %.2f g" % (event_start, peak))
        px.fill(0)
        event_start = None
        peak = 0.0

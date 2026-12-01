# Stage 4 test: buttons, slide switch, light sensor, taps, speaker.
# Prints events to the console; the PC logs them.
import array
import math
import time

import adafruit_lis3dh
import analogio
import audiocore
import audioio
import board
import busio
import digitalio
import neopixel

px = neopixel.NeoPixel(board.NEOPIXEL, 10, brightness=0.1, auto_write=True)
px.fill(0)


def din(pin, pull):
    d = digitalio.DigitalInOut(pin)
    d.switch_to_input(pull=pull)
    return d


btn_a = din(board.BUTTON_A, digitalio.Pull.DOWN)
btn_b = din(board.BUTTON_B, digitalio.Pull.DOWN)
switch = din(board.SLIDE_SWITCH, digitalio.Pull.UP)
light = analogio.AnalogIn(board.LIGHT)

spk_en = digitalio.DigitalInOut(board.SPEAKER_ENABLE)
spk_en.switch_to_output(value=False)
audio = audioio.AudioOut(board.SPEAKER)


def beep(freq=1000, dur=0.15):
    n = 8000 // freq
    s = array.array("H", [int(32767 + 20000 * math.sin(2 * math.pi * i / n)) for i in range(n)])
    sample = audiocore.RawSample(s, sample_rate=8000)
    spk_en.value = True
    audio.play(sample, loop=True)
    time.sleep(dur)
    audio.stop()
    spk_en.value = False


i2c = busio.I2C(board.ACCELEROMETER_SCL, board.ACCELEROMETER_SDA)
lis = adafruit_lis3dh.LIS3DH_I2C(i2c, address=0x19)
lis.range = adafruit_lis3dh.RANGE_2_G
THRESHOLDS = (40, 60, 80, 110)
lis.set_tap(1, THRESHOLDS[0])  # single-tap mode at the lowest threshold; we log peak g too

print("INPUT TEST START")
beep()

last = (None, None, None)
t0 = time.monotonic()
next_light = 0
while True:
    now = time.monotonic() - t0
    state = (btn_a.value, btn_b.value, switch.value)
    if state != last:
        print("%.2f A=%d B=%d SW=%s" % (now, state[0], state[1], "L" if state[2] else "R"))
        last = state
    if lis.tapped:
        x, y, z = lis.acceleration
        print("%.2f TAP mag=%.1f" % (now, math.sqrt(x * x + y * y + z * z)))
    if now >= next_light:
        print("%.2f LIGHT %d" % (now, light.value))
        next_light = now + 0.5
    time.sleep(0.01)

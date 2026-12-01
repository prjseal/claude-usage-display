# Stage 4 test of the real inputs.py.
# Ring: green = single tap, blue = double tap, violet = wave, yellow = A, cyan = B, white = A+B,
# orange = switch moved. Light level shown as a dim gauge on the ring.
import time

import board
import neopixel

from inputs import Inputs

COL = {"tap1": (0, 255, 0), "tap2": (0, 0, 255), "wave": (140, 0, 255), "a": (255, 200, 0),
       "b": (0, 255, 255), "ab": (255, 255, 255), "sw_usage": (255, 80, 0), "sw_time": (255, 80, 0)}

px = neopixel.NeoPixel(board.NEOPIXEL, 10, brightness=0.1, auto_write=False)
px.fill(0)
px.show()
inp = Inputs(px)
print("INPUTS2 TEST")
flash_until = 0
last_print = 0
while True:
    now = time.monotonic()
    for e in inp.poll():
        print("%.2f %s" % (now, e))
        if e in COL:
            px.fill(COL[e])
            px.show()
            flash_until = now + 0.25
    if flash_until and now > flash_until:
        px.fill(0)
        px.show()
        flash_until = 0
    if now - last_print > 5:
        last_print = now
        print("%.2f light=%d normal=%d dark=%s" % (now, inp.last_light, inp.normal or 0, inp.dark))
    time.sleep(0.005)

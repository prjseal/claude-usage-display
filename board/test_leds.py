# Stage 4 test: lights NeoPixels one at a time in ORDER, slowly.
# The first LED of each pass is green, the rest blue; 2 s dark between passes.
import time

import board
import neopixel

ORDER = [9, 8, 7, 6, 5, 4, 3, 2, 1, 0]
px = neopixel.NeoPixel(board.NEOPIXEL, 10, brightness=0.1, auto_write=True)

while True:
    for n, i in enumerate(ORDER):
        px.fill(0)
        px[i] = (0, 255, 0) if n == 0 else (0, 60, 255)
        time.sleep(1.0)
    px.fill(0)
    time.sleep(2.0)

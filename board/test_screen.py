# Stage 4 screen test: border, "TOP" at the top, big "42%", backlight dim/bright cycle.
import gc
import time

import board
import busio
import displayio
import fourwire
from adafruit_st7789 import ST7789

gc.collect()
print("start mem_free", gc.mem_free())
displayio.release_displays()
spi = busio.SPI(board.SCL, MOSI=board.SDA)
bus = fourwire.FourWire(spi, command=board.TX, chip_select=board.RX, reset=None, baudrate=24000000)
display = ST7789(bus, width=240, height=240, rowstart=80, backlight_pin=board.A3, rotation=180)
gc.collect()
print("display mem_free", gc.mem_free())

import gfx  # noqa: E402

root = displayio.Group()
for x, y, w, h in ((0, 0, 240, 4), (0, 236, 240, 4), (0, 0, 4, 240), (236, 0, 4, 240)):
    root.append(gfx.rect(x, y, w, h, 0xD97757, unit=4)[0])
root.append(gfx.Text(3, 120, 10, 0xFFFFFF, scale=3, align=2, text="TOP").group)
root.append(gfx.Text(4, 120, 90, 0xFFFFFF, scale=5, align=2, text="42%").group)
info = gfx.Text(16, 120, 200, 0x8A8A8A, scale=2, align=2)
root.append(info.group)
display.root_group = root

gc.collect()
print("ui mem_free", gc.mem_free())

levels = (1.0, 0.3, 0.05)
i = 0
while True:
    b = levels[i % len(levels)]
    try:
        display.brightness = b
        info.set("brightness %d%%" % int(b * 100))
        print("brightness", display.brightness)
    except Exception as e:  # noqa
        info.set("no brightness")
        print("brightness error", e)
    i += 1
    time.sleep(3)

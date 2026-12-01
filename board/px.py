# px.py - minimal NeoPixel ring driver (neopixel_write only; the neopixel library needs too much RAM).
import board
import digitalio
import neopixel_write

# Clockwise ring positions (0 = top right ... 9 = top left) -> physical pixel index. Confirmed in Stage 4.
ORDER = (9, 8, 7, 6, 5, 4, 3, 2, 1, 0)
OFF = (0, 0, 0)


class Pixels:
    def __init__(self):
        self.pin = digitalio.DigitalInOut(board.NEOPIXEL)
        self.pin.direction = digitalio.Direction.OUTPUT
        self.pos = [OFF] * 10   # colour per ring position
        self.buf = bytearray(30)
        self.raw_buf = bytearray(30)
        self.brightness = 0.15

    def fill(self, c):
        for i in range(10):
            self.pos[i] = c

    def show(self):
        b = self.brightness
        buf = self.buf
        for p in range(10):
            r, g, bl = self.pos[p]
            i = 3 * ORDER[p]
            buf[i] = int(g * b)      # GRB
            buf[i + 1] = int(r * b)
            buf[i + 2] = int(bl * b)
        neopixel_write.neopixel_write(self.pin, buf)

    def raw(self, level):
        """Every LED, every channel at `level` (0 = blank). For light-sensor probing; show() restores."""
        buf = self.raw_buf
        for i in range(30):
            buf[i] = level
        neopixel_write.neopixel_write(self.pin, buf)

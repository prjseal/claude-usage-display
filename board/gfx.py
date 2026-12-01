# gfx.py - tiny displayio helpers that avoid adafruit_display_text (too big for the CPX's RAM).
# RAM is the constraint here (each object costs ~60-140 bytes), so Text keeps as few
# attributes as possible and scale-1 text is a bare TileGrid without a Group.
import displayio
import terminalio

FONT = terminalio.FONT
CW, CH = FONT.get_bounding_box()[:2]  # character cell size in pixels
_SPACE = FONT.get_glyph(32).tile_index


def _idx(ch):
    g = FONT.get_glyph(ord(ch))
    return g.tile_index if g else _SPACE


class Text:
    """Fixed-capacity text using the built-in font bitmap as tiles.

    align: 0 = left edge at x, 1 = right edge at x, 2 = centred on x.
    `group` is what to append to a parent group.
    """

    def __init__(self, maxlen, x, y, color, scale=1, align=0, text=""):
        pal = displayio.Palette(2)
        pal.make_transparent(0)
        pal[1] = color
        self.grid = displayio.TileGrid(FONT.bitmap, pixel_shader=pal, width=maxlen, height=1,
                                       tile_width=CW, tile_height=CH, default_tile=_SPACE)
        if scale == 1:
            self.group = self.grid
        else:
            self.group = displayio.Group(scale=scale)
            self.group.append(self.grid)
        self.group.y = y
        self.x = x
        self.align = align
        self.text = None
        self.set(text)

    def set(self, text):
        g = self.grid
        n = g.width
        text = text[:n]
        if text == self.text:
            return
        self.text = text
        for i in range(n):
            g[i] = _idx(text[i]) if i < len(text) else _SPACE
        self._place()

    def _place(self):
        w = self.width()
        if self.align == 1:
            self.group.x = self.x - w
        elif self.align == 2:
            self.group.x = self.x - w // 2
        else:
            self.group.x = self.x

    def move(self, x, align):
        if x != self.x or align != self.align:
            self.x = x
            self.align = align
            self._place()

    def set_scale(self, scale):
        # only for Text created with scale > 1 (those have a Group)
        if scale != self.group.scale:
            self.group.scale = scale
            self._place()

    def width(self):
        g = self.group
        return len(self.text) * CW * (1 if g is self.grid else g.scale)

    def color(self, c):
        pal = self.grid.pixel_shader
        if pal[1] != c:
            pal[1] = c

    @property
    def hidden(self):
        return self.group.hidden

    @hidden.setter
    def hidden(self, v):
        self.group.hidden = v


def rect(x, y, w, h, color, unit=1):
    """Solid rectangle. unit>1 uses a tiny bitmap scaled up (w and h must divide by unit).
    Returns (group, palette); change palette[0] to recolour."""
    pal = displayio.Palette(1)
    pal[0] = color
    bmp = displayio.Bitmap(w // unit, h // unit, 1)
    tg = displayio.TileGrid(bmp, pixel_shader=pal, x=x, y=y)
    if unit == 1:
        return tg, pal
    g = displayio.Group(scale=unit, x=x, y=y)
    tg.x = tg.y = 0
    g.append(tg)
    return g, pal

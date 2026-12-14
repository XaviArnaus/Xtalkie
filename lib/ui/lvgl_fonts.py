# ui/lvgl_fonts.py -- text sizes for the LVGL screens.
#
# The firmware has a few built-in fonts only (Montserrat 12, 14 and 16 px so far). A larger text is the biggest font scaled
# up by LVGL, which is fine up to x3 and blurry beyond (measured on the 2.8B). After a firmware rebuild with bigger fonts
# (see the README) pick() finds them by itself and no screen has to change: screens ask for a size in pixels, never a font.
import lvgl as lv

MAX_ZOOM = 3 * 256                   # LVGL zoom: 256 = 1x

_sizes = None


def sizes():
    """The Montserrat sizes this firmware has, small to large."""
    global _sizes
    if _sizes is None:
        found = []
        for name in dir(lv):
            if name.startswith("font_montserrat_"):
                tail = name[len("font_montserrat_"):]
                if tail.isdigit():
                    found.append(int(tail))
        _sizes = sorted(found)
    return _sizes


def pick(size, max_zoom=MAX_ZOOM):
    """(font, zoom, base) for text about `size` pixels high: the largest real font that is not bigger than size (the smallest
    one when size is below all of them), and the zoom (256 = 1x) that brings it to size, capped at max_zoom."""
    have = sizes()
    if not have:
        return None, 256, size
    best = have[0]
    for s in have:
        if s <= size:
            best = s
    zoom = 256
    if size > best:
        zoom = min(max_zoom, size * 256 // best)
    return getattr(lv, "font_montserrat_%d" % best), zoom, best


def text(parent, s, size, color, y, x=0, align=None, max_zoom=MAX_ZOOM):
    """A label `size` pixels high with the colour 0xRRGGBB.

    align=None: centred horizontally, its VISUAL top `y` pixels below the top of `parent` (a scaled label grows around its
    centre, so its layout position is shifted to compensate). Any other align (lv.ALIGN.CENTER, TOP_LEFT ...): placed
    with that alignment and the offsets x, y as they are: a scaled label then keeps its centre.
    max_zoom lets an icon (a symbol glyph) grow beyond what text can stand. Returns (label, visual height)."""
    font, zoom, base = pick(size, max_zoom)
    label = lv.label(parent)
    label.set_text(s)
    if font is not None:
        label.set_style_text_font(font, 0)
    label.set_style_text_color(lv.color_hex(color), 0)
    try:
        h = font.line_height if font is not None else int(base * 1.2)
    except Exception:
        h = int(base * 1.2)
    if zoom != 256:
        label.set_style_transform_scale(zoom, 0)
        label.set_style_transform_pivot_x(lv.pct(50), 0)
        label.set_style_transform_pivot_y(lv.pct(50), 0)
    if align is None:
        shift = (h * zoom // 256 - h) // 2 if zoom != 256 else 0
        label.align(lv.ALIGN.TOP_MID, x, y + shift)
    else:
        label.align(align, x, y)
    return label, h * zoom // 256

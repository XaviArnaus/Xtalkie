# tools/lcd_text_test.py -- text and drawing on the Waveshare ESP32-S3-Touch-LCD-2.8B's screen, without touch.
# Same setup as lcd_color_test.py: press RESET once, run this file ONCE per boot. Page 1 (10 s): one line of text for every
# built-in font size of this firmware, and a line of built-in symbols (bell, wifi, battery ...). Page 2 (about 14 s): three
# plain rectangles without any text that change colour every 2 s. The console lists the fonts and symbols that exist.
import sys

if "/lib" in sys.path:
    sys.path.remove("/lib")
sys.path.insert(0, "/lib")          # our libraries first
import time

import lvgl as lv
import task_handler
from boards import ws28b_lcd as board
from boards.ws28b_lcd.display import Display

board.clean_start()                 # after a software restart the screen needs one more, chip-level restart
disp = Display()
disp.init()
th = task_handler.TaskHandler()     # one per boot: it drives LVGL
screen = lv.screen_active()
screen.set_style_bg_color(lv.color_hex(0x000000), 0)

# ---- page 1: fonts and symbols
all_fonts = [n for n in dir(lv) if n.startswith("font_")]
print("font names:", " ".join(all_fonts))
names = sorted((n for n in all_fonts if n.startswith("font_montserrat")), key=lambda n: int(n.split("_")[-1]))
print("montserrat sizes:", " ".join(n.split("_")[-1] for n in names))
symbols = [n for n in dir(lv.SYMBOL) if not n.startswith("_")]
print("symbols:", " ".join(symbols))

y = 6
for n in names:
    try:
        size = int(n.split("_")[-1])
    except ValueError:
        size = 20
    if y + size + 4 > 560:
        break
    label = lv.label(screen)
    label.set_style_text_font(getattr(lv, n), 0)
    label.set_style_text_color(lv.color_hex(0xFFFFFF), 0)
    label.set_text("%s Hello 0123 ABC" % n[5:])
    label.set_pos(8, y)
    y += size + 6

# the biggest font is only 16: how does the same text look scaled up by LVGL (2x, 3x, 4x)?
biggest = getattr(lv, names[-1]) if names else None
y = y + 10
for scale in (512, 768, 1024):
    try:
        t = lv.label(screen)
        if biggest is not None:
            t.set_style_text_font(biggest, 0)
        t.set_style_text_color(lv.color_hex(0x55FF55), 0)
        t.set_text("Scaled x%d" % (scale // 256))
        t.set_pos(8, y)
        t.set_style_transform_pivot_x(0, 0)
        t.set_style_transform_pivot_y(0, 0)
        t.set_style_transform_scale(scale, 0)
        y += 16 * (scale // 256) + 14
    except Exception as e:
        print("scaled text failed:", e)

row = lv.label(screen)
big = getattr(lv, "font_montserrat_28", None) or getattr(lv, "font_montserrat_24", None) or getattr(lv, "font_montserrat_16", None)
if big is not None:
    row.set_style_text_font(big, 0)
row.set_style_text_color(lv.color_hex(0xFFAA00), 0)
row.set_text(" ".join(getattr(lv.SYMBOL, n) for n in ("BELL", "WIFI", "BATTERY_FULL", "OK", "CLOSE", "VOLUME_MAX", "MUTE") if hasattr(lv.SYMBOL, n)))
row.set_pos(8, 580)
time.sleep(10)

# ---- page 2: plain rectangles, no text, no touch: does a line cross them when the colour changes?
screen.clean()
rects = []
for y in (60, 260, 460):
    r = lv.obj(screen)
    r.set_size(300, 120)
    r.set_pos(90, y)
    rects.append(r)
colors = (0xAA3300, 0x00AA55, 0x2255CC, 0xAA3300, 0x00AA55, 0x2255CC, 0xFFFFFF)
for i, c in enumerate(colors):
    print("rectangles colour", hex(c))
    for r in rects:
        r.set_style_bg_color(lv.color_hex(c), 0)
    time.sleep(2)
print("done")

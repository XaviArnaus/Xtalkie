# tools/lcd_ui_bench.py -- what does each kind of LVGL element cost on the Waveshare ESP32-S3-Touch-LCD-2.8B?
# Each line builds a screen with one kind of element on black, then prints the time of the first draw ("first": cold glyph
# cache and layers) and of a repaint of the same screen ("again": the whole frame is repainted, e.g. after a colour change).
# Same setup as the other lcd_* tools: bin/xtalkie deploy idle --board ws28b_lcd, then  bin/xtalkie run lcd_ui_bench
import sys

if "/lib" in sys.path:
    sys.path.remove("/lib")
sys.path.insert(0, "/lib")          # our libraries first
import time

import machine
import lvgl as lv

from boards import ws28b_lcd as board
from boards.ws28b_lcd.display import Display
from ui import lvgl_fonts as F
from ui import lvgl_screens as S
from ui.lvgl_view import LvglView

CPU_MHZ = 240

board.clean_start()
machine.freq(CPU_MHZ * 1000000)
disp = Display()
disp.init()
view = LvglView()
print("cpu %d MHz" % (machine.freq() // 1000000))


def measure(label, make, repeats=3):
    """make() builds and loads a screen. Time the first draw, then repaints (a bg colour change repaints the whole frame)."""
    make()
    t0 = time.ticks_ms()
    view.refresh()
    first = time.ticks_diff(time.ticks_ms(), t0)
    again = []
    scr = view._screen
    for i in range(repeats):
        scr.set_style_bg_color(lv.color_hex(0x080808 if i % 2 == 0 else 0x000000), 0)
        time.sleep_ms(50)
        t0 = time.ticks_ms()
        view.refresh()
        again.append(time.ticks_diff(time.ticks_ms(), t0))
    print("%-42s first %3d ms   again %s" % (label, first, again))


def screen(build):
    def make():
        scr = view.new_screen(0x000000)
        build(scr)
        view.load(scr)
    return make


def many(n, fn):
    return lambda scr: [fn(scr, i) for i in range(n)]


def theme_button(scr, i):
    b = lv.button(scr)
    b.set_size(300, 80)
    b.align(lv.ALIGN.TOP_MID, 0, 40 + i * 120)


def progress_bar(scr, i):
    b = lv.bar(scr)
    b.set_size(200, 26)
    b.align(lv.ALIGN.TOP_MID, 0, 40 + i * 60)
    b.set_value(60, 0)


measure("empty black screen", screen(lambda scr: None))
measure("8 labels, 16 px (real font)", screen(many(8, lambda scr, i: F.text(scr, "Hello 0123 %d" % i, 16, 0xFFFFFF, 20 + i * 40))))
measure("8 labels, 14 px (real font)", screen(many(8, lambda scr, i: F.text(scr, "Hello 0123 %d" % i, 14, 0xFFFFFF, 20 + i * 40))))
measure("8 labels, 24 px (scaled x1.5)", screen(many(8, lambda scr, i: F.text(scr, "Hello 0123 %d" % i, 24, 0xFFFFFF, 20 + i * 60))))
measure("8 labels, 40 px (scaled x2.5)", screen(many(8, lambda scr, i: F.text(scr, "Hello 0123 %d" % i, 40, 0xFFFFFF, 20 + i * 70))))
measure("3 plain boxes 300x80", screen(many(3, lambda scr, i: S._box(scr, 300, 80, 0x303030).align(lv.ALIGN.TOP_MID, 0, 40 + i * 120))))
measure("3 rounded boxes 300x80 (radius 16)", screen(many(3, lambda scr, i: S._box(scr, 300, 80, 0x303030, 16).align(lv.ALIGN.TOP_MID, 0, 40 + i * 120))))
measure("3 theme buttons 300x80", screen(many(3, theme_button)))
measure("circle 170 px", screen(lambda scr: S._box(scr, 170, 170, 0x1EA050, lv.RADIUS_CIRCLE).align(lv.ALIGN.CENTER, 0, 0)))
measure("2 progress bars", screen(many(2, progress_bar)))
measure("check icon 100 px (2 rotated bars)", screen(lambda scr: S._icon(scr, "check", 100, 0xFFFFFF).align(lv.ALIGN.CENTER, 0, 0)))
measure("bell icon 240 px (5 shapes)", screen(lambda scr: S._icon(scr, "bell", 240, 0xFFFFFF).align(lv.ALIGN.CENTER, 0, 0)))
measure("whole screen red + bell (the bell screen)", lambda: S.draw_alarm(view, 0))
measure("the parent's status screen",
        lambda: S.draw_status(view, "PARENT UNIT", True, (84, False), (76, False), "CHILD", "MENU", "0.12.0 abc1234"))
measure("the menu (7 big buttons)", lambda: S.draw_menu(view, ["TEST LIVE", "TEST ALARM", "VOLUME 3", "MIC 3", "CLIPS OFF", "ROLE", "EXIT"], 2))
print("done")

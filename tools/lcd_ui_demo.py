# tools/lcd_ui_demo.py -- every screen of the LVGL monitor UI on the Waveshare ESP32-S3-Touch-LCD-2.8B, with fake data.
# Same setup as the other lcd_* tools: bin/xtalkie deploy idle --board ws28b_lcd, then  bin/xtalkie run lcd_ui_demo
# (after a RESET button press, or with --boot --watch). Each screen stays up until you touch something (what the touch
# means is printed, e.g. "touch -> ('menu', None)") or for 12 s, then the next one comes. LVGL runs from this loop
# (LvglView.poll), not from the firmware's TaskHandler. A screen that fails to draw prints its error and the demo goes on.
# TIMINGS are printed for every screen: how long it took to build, to draw the first time, and how long LVGL's steps were while it
# was up (average and longest: the longest is how long the touch screen is deaf). Change the two settings below, one at a time,
# to compare:  FULL_BUFFER (whole-frame rendering or the framework's small partial buffers) and CPU_MHZ.
import sys

if "/lib" in sys.path:
    sys.path.remove("/lib")
sys.path.insert(0, "/lib")          # our libraries first
import time

import machine
import lvgl as lv

from boards import ws28b_lcd as board
from boards.ws28b_lcd.display import Display
from boards.ws28b_lcd.touch import Touch
from ui import lvgl_screens as S
from ui.lvgl_view import LvglView

FULL_BUFFER = True
CPU_MHZ = 240
PCLK_HZ = 12_000_000                # the pixel clock: the screen is scanned out of the same PSRAM the CPU draws into

board.clean_start()
machine.freq(CPU_MHZ * 1000000)
print("cpu %d MHz, full buffer: %s, pixel clock %d Hz" % (machine.freq() // 1000000, FULL_BUFFER, PCLK_HZ))
disp = Display()
disp.init(full_buffer=FULL_BUFFER, pclk_hz=PCLK_HZ)
Touch().init()
view = LvglView()

VER = "0.12.0 abc1234"
MENU = ["TEST LIVE", "TEST ALARM", "VOLUME 3", "MIC 3", "CLIPS OFF", "ROLE", "EXIT"]
STEPS = [("CONFIG", "OK"), ("AUDIO", "OK"), ("NETWORK", "SEARCHING"), ("READY", None)]

SCREENS = (
    ("status: parent, linked", lambda: S.draw_status(view, "PARENT UNIT", True, (84, False), (76, False), "CHILD", "MENU", VER)),
    ("status: parent, no link, sound off, warnings",
     lambda: S.draw_status(view, "PARENT UNIT", False, (15, False), (None, True), "CHILD", "MENU", VER, "0.11.1", 3, None, True)),
    ("status: child unit (no buttons)", lambda: S.draw_status(view, "CHILD ROOM", True, (60, False), (84, False), "PARENT", "", VER, None, None, "RESTART: CRASH")),
    ("bell, phase 0 (touch dismisses)", lambda: S.draw_alarm(view, 0)),
    ("bell, phase 1", lambda: S.draw_alarm(view, 1)),
    ("no link, phase 0 (touch mutes)", lambda: S.draw_linklost(view, 0)),
    ("menu (touch an item)", lambda: S.draw_menu(view, MENU, 2)),
    ("role list", lambda: S.draw_menu(view, ["CHILD", "PARENT", "PLAY", "BACK"], 1, "ROLE")),
    ("role confirmation", lambda: S.draw_confirm(view, "play")),
    ("note: SOUND OFF", lambda: S.draw_message(view, "SOUND OFF", "TAP: SOUND ON", S.AMBER)),
    ("live test, listening", lambda: S.draw_test(view, 14, 123, -45.0, None)),
    ("live test, result ok", lambda: S.draw_test(view, 0, 296, -50.0, True)),
    ("start-up screen", lambda: S.draw_boot(view, VER, "parent", STEPS, "HOLD BUTTON 2 S: CHOOSE ROLE")),
)


def wait(seconds):
    """Poll LVGL for `seconds`, or until something is touched. True when it was."""
    t0 = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), t0) < seconds * 1000:
        view.poll(time.ticks_ms())
        if view.events:
            while view.events:
                print("   touch ->", view.events.pop(0))
            return True
        time.sleep_ms(5)
    return False


for name, draw in SCREENS:
    print("SCREEN:", name)
    view.reset_stats()
    try:
        t0 = time.ticks_ms()
        draw()
        t1 = time.ticks_ms()
        view.refresh()
        t2 = time.ticks_ms()
        print("   built in %d ms, first draw %d ms" % (time.ticks_diff(t1, t0), time.ticks_diff(t2, t1)))
    except Exception as e:
        print("   DRAW FAILED:")
        sys.print_exception(e)
        continue
    touched = wait(12)
    n, total, longest = view.stats
    print("   LVGL steps while it was up: %d, average %d ms, longest %d ms" % (n, total // max(1, n), longest))
    if touched:
        wait(0.8)
print("BENCHMARK: changing a button's colour (a small change: what a button press repaints)")
scr = view.new_screen(0x000000)
btn = lv.button(scr)
btn.set_size(300, 100)
btn.align(lv.ALIGN.CENTER, 0, 0)
view.load(scr)
view.refresh()
times = []
for i in range(8):
    btn.set_style_bg_color(lv.color_hex(0xAA3300 if i % 2 else 0x00AA55), 0)
    time.sleep_ms(50)                                  # LVGL redraws on its own timer: let it be due
    t0 = time.ticks_ms()
    view.refresh()
    times.append(time.ticks_diff(time.ticks_ms(), t0))
print("   repaint times, ms:", times)
print("done: the last screen stays up (RESET to leave)")
while True:
    view.poll(time.ticks_ms())
    time.sleep_ms(5)

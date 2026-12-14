# tools/lcd_touch_test.py -- the touch screen of the Waveshare ESP32-S3-Touch-LCD-2.8B: the touch coordinates and a button.
# Same setup as lcd_color_test.py: bin/xtalkie deploy idle --board ws28b_lcd, press RESET once, run this file ONCE per boot
# (it never ends: press RESET to stop it). Touch the screen: the coordinates appear on it and in the console. Three buttons
# (top, centre, bottom) count their taps and change colour.
import sys

if "/lib" in sys.path:
    sys.path.remove("/lib")
sys.path.insert(0, "/lib")          # our libraries first
import time

import lvgl as lv
import task_handler
from boards import ws28b_lcd as board
from boards.ws28b_lcd.display import Display
from boards.ws28b_lcd.touch import Touch

# Experiments with a cold start (when this file is main.py): change one value at a time, copy the file to the board, RESET.
BOOT_DELAY_MS = 0           # wait this long before starting the screen at all (power-up settling)
SETTLE_MS = 100             # wait between the panel's reset and its init sequence (the demo uses 100)
CS_FIRST = True             # True: the panel's chip select is already low while the panel is reset
CS_RELEASE = False         # True: the chip select goes high again once the panel runs (as in Waveshare's demo)
FULL_BUFFER = True          # True (the default): LVGL renders whole frames into a screen-sized buffer; False: small partial buffers

try:
    board.clean_start()                 # after a software restart (a deploy, run --boot) the screen needs one more, chip-level restart
    time.sleep_ms(BOOT_DELAY_MS)
    disp = Display()
    disp.init(settle_ms=SETTLE_MS, cs_first=CS_FIRST, cs_release=CS_RELEASE, full_buffer=FULL_BUFFER)
    touch = Touch()
    touch.init()
except Exception as e:               # as main.py the first message is lost while the USB port comes back: repeat it
    for _ in range(15):
        print("START FAILED:")
        sys.print_exception(e)
        time.sleep(2)
    raise

th = task_handler.TaskHandler()     # one per boot: it drives LVGL (and reads the touch)
screen = lv.screen_active()
screen.set_style_bg_color(lv.color_hex(0x101820), 0)

info = lv.label(screen)
info.set_text("touch the screen")
info.set_style_text_color(lv.color_hex(0xFFFFFF), 0)
info.align(lv.ALIGN.TOP_MID, 0, 40)

def make_button(y):
    """A button 300x120 at vertical offset y from the screen's centre, with its own tap count and colour."""
    b = lv.button(screen)
    b.set_size(300, 120)
    b.align(lv.ALIGN.CENTER, 0, y)
    c = lv.label(b)
    c.set_text("TAP ME")
    c.center()
    n = [0]

    def on_tap(e):
        n[0] += 1
        c.set_text("TAPS: %d" % n[0])
        b.set_style_bg_color(lv.color_hex(0x00AA55 if n[0] % 2 else 0xAA3300), 0)
        print("button at", y, "tap", n[0])

    b.add_event_cb(on_tap, lv.EVENT.CLICKED, None)
    return b


def on_screen(e):
    indev = lv.indev_active()
    if indev is None:
        return
    p = lv.point_t()
    indev.get_point(p)
    info.set_text("%s  x=%d y=%d" % ("release" if e.get_code() == lv.EVENT.RELEASED else "press", p.x, p.y))
    print("touch", p.x, p.y)


buttons = [make_button(y) for y in (-200, 0, 200)]      # top, centre, bottom: does a line follow the button or the screen?
screen.add_event_cb(on_screen, lv.EVENT.PRESSING, None)
screen.add_event_cb(on_screen, lv.EVENT.RELEASED, None)
print("touch ready: touch the screen (RESET to stop)")
while True:
    time.sleep(1)

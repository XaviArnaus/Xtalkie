# tools/lcd_color_test.py -- the first test of the Waveshare ESP32-S3-Touch-LCD-2.8B's screen: red, green, blue, white, black.
# Use a clean board: bin/xtalkie deploy idle --board ws28b_lcd, then press RESET once. Run this file ONCE per boot: the
# screen can only be set up once (press RESET to run it again). In Thonny: open /tools/lcd_color_test.py on the board and Run,
# or at the REPL:  import sys; sys.path.append("/tools"); import lcd_color_test
# Watch the screen: it should show red, green, blue, white and black, two seconds each (the names are printed too).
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
for name, rgb in (("red", 0xFF0000), ("green", 0x00FF00), ("blue", 0x0000FF), ("white", 0xFFFFFF), ("black", 0x000000)):
    print(name)
    screen.set_style_bg_color(lv.color_hex(rgb), 0)
    time.sleep(2)
print("done: the screen is black. RESET before running a test again.")

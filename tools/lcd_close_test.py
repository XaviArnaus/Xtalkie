# tools/lcd_close_test.py -- does shutting the screen down in an orderly way stop the crash at the NEXT connection?
# The problem: after a screen program has run, the next soft reboot (mpremote, Thonny) crashes the chip once. This tool starts the
# screen, closes it with Display.close() (LVGL's refresh timer, LVGL's display, then the RGB panel; each step is announced first, so a
# crash shows where) and ends. Then, at once:
#
#   bin/xtalkie run lcd_close_test
#   bin/xtalkie run font_check          <- if this works THE FIRST TIME, the shutdown works. (Without it: it crashed every time.)
#
# Repeat the pair a few times. Run it plain (not --boot): a crash must not leave a restart loop behind.
import sys

if "/lib" in sys.path:
    sys.path.remove("/lib")
sys.path.insert(0, "/lib")          # our libraries first
import time

from boards import ws28b_lcd as board
from boards.ws28b_lcd.display import Display


def step(msg):
    print("STEP:", msg)
    time.sleep_ms(300)              # let the line reach the computer before a crash can cut the connection


board.clean_start()
step("start the screen")
disp = Display()
disp.init()
time.sleep_ms(1500)                 # the screen is up, black; this is the state in which the next connection used to crash the chip
step("close it, step by step")
disp.close(say=lambda what: step("close: " + what))
step("closed: the program ends now; run font_check next, within a few seconds")

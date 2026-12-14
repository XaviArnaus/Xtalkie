# tools/touch_probe.py -- which address does the GT911 touch controller answer on, and how soon after its reset?
# Press RESET on the board first, then run this once. It resets the chip (through the expander) in several ways and, after
# each, asks addresses 0x14 and 0x5D every 10 ms for 800 ms. The output shows which way works and how long the chip needs.
# Needs no display. Paste the output to whoever is debugging the touch.
import sys

if "/lib" in sys.path:
    sys.path.remove("/lib")
sys.path.insert(0, "/lib")          # our libraries first
import time

from machine import Pin
from boards import ws28b_lcd as board
from drivers.tca9554 import TCA9554

bus = board.i2c()
exp = TCA9554(bus, board.EXP_ADDR)
exp.set(board.EXIO_BUZZER, 0)
print("bus at start:", " ".join("0x%02X" % a for a in bus.scan()))
irq = Pin(board.TOUCH_INT, Pin.IN)


def answers(addr):
    try:
        bus.readfrom(addr, 1)
        return True
    except OSError:
        return False


def attempt(name, int_level, reset_ms, hold_ms, end_high=False):
    """Reset with INT driven to int_level (None: not driven) while the chip leaves reset, hold it hold_ms, then free it."""
    if int_level is not None:
        irq.init(Pin.OUT)
        irq(int_level)
    exp.set(board.EXIO_TOUCH_RST, 0)
    time.sleep_ms(reset_ms)
    exp.set(board.EXIO_TOUCH_RST, 1)
    time.sleep_ms(hold_ms)
    if end_high:
        irq(1)                      # the demo drives INT high at the end of its sequence
        time.sleep_ms(5)
    irq.init(Pin.IN)
    seen = {}
    t0 = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), t0) < 800:
        for a in (0x14, 0x5D):
            if a not in seen and answers(a):
                seen[a] = time.ticks_diff(time.ticks_ms(), t0)
        time.sleep_ms(10)
    print("%-34s ->" % name, ", ".join("0x%02X after %d ms" % (a, ms) for a, ms in sorted(seen.items())) or "nothing answered")


attempt("INT low,  reset 20 ms, hold 60", 0, 20, 60)
attempt("INT high, reset 20 ms, hold 60", 1, 20, 60)
attempt("INT free, reset 20 ms, hold 60", None, 20, 60)
attempt("INT low,  reset 150 ms, hold 50 (demo)", 0, 150, 50, end_high=True)
print("done")

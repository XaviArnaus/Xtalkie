# tools/boot_state.py -- what does the board look like right after each kind of restart? Print it, nothing else.
# Use it as the board's main.py, so it runs at every start:    bin/xtalkie run boot_state --boot      then   bin/xtalkie watch
# Then restart the board in different ways and compare the lines:  the RESET button, bin/xtalkie reset, a power cycle (unplug).
# It starts nothing else: no screen, no touch. It never resets the expander or the touch chip.
import sys

if "/lib" in sys.path:
    sys.path.remove("/lib")
sys.path.insert(0, "/lib")          # our libraries first
import machine
import time

from boards import ws28b_lcd as board

CAUSES = {1: "power on", 2: "hard reset", 3: "watchdog", 4: "deep sleep", 5: "soft reset"}
time.sleep_ms(1500)                 # the USB port needs about a second to come back after a restart: print after that
bus = board.i2c()
for n in range(3):                  # three times, 2 s apart, so a watcher that connects late still gets one
    regs = [bus.readfrom_mem(board.EXP_ADDR, r, 1)[0] for r in (0, 1, 2, 3)]
    print("BOOT-STATE cause=%s" % CAUSES.get(machine.reset_cause(), machine.reset_cause()),
          "expander in=0x%02X out=0x%02X pol=0x%02X cfg=0x%02X" % tuple(regs),
          "I2C:", " ".join("0x%02X" % a for a in bus.scan()))
    time.sleep(2)

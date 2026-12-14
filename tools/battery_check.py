# tools/battery_check.py -- prints what the battery input really reports, once a second for 20 s (the board is the one in config.json).
# Run it on the unit that shows a wrong battery value, once with the USB cable connected and once on battery only, and send me the
# lines. "shows" is what the screen would display. On the 2.8B it prints the voltage at the pin, the voltage after the divider and the
# estimate: compare the voltage with a multimeter on the battery (and set BAT_DIVIDER in boards/ws28b_lcd/__init__.py if it differs).
import sys

if "/lib" in sys.path:
    sys.path.remove("/lib")
sys.path.insert(0, "/lib")          # our libraries first
import gc

gc.collect()
import time

import boards

board = boards.get()                 # the board this unit is configured for (config.json)
bat = boards.load("battery").Battery(board.i2c())
print("board:", boards.name())
for i in range(20):
    print(bat.debug())
    time.sleep(1)

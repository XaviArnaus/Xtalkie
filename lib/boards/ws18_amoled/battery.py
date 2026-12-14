# boards/ws18_amoled/battery.py -- this board's battery: the AXP2101 power chip (drivers/axp2101.py).
#
# Every board offers  Battery(i2c)  with  read() -> (percent or None, external_power, usb_power, battery_present)  that never raises,
# and  debug() -> str  (what tools/battery_check.py prints). The HUD asks the board for it: boards.load("battery").Battery(i2c).
from drivers.axp2101 import AXP2101 as Battery

__all__ = ["Battery"]

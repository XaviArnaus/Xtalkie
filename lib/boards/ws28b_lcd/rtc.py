# boards/ws28b_lcd/rtc.py -- the board's clocks: the ESP32's own clock (survives a restart, lost when the power is cut) and the PCF85063
# chip at 0x51 on the shared I2C bus (keeps counting while the board is off; it answered the I2C scan). At boot init() makes them agree;
# set() sets both. The logic is shared by every board (helpers/clocksync.py); this file only says which chip this board has and on
# which bus. The time is the local time as the person set it (pc/deploy.py, pc/settime.py): no time zone, no daylight saving.
from boards import ws28b_lcd as board
from drivers.pcf85063 import PCF85063
from helpers import clocksync

MIN_YEAR = clocksync.MIN_YEAR       # a clock that still says 2000 was never set
INFO = clocksync.INFO               # what init() found, for the boot line (serial and events.csv)


def _chip(i2c):
    return PCF85063(i2c if i2c is not None else board.i2c())


def init(i2c=None):
    """Make the two clocks agree (the chip wins when it can be trusted). Returns "chip", "system", "system->chip" or "none"."""
    return clocksync.init(_chip, i2c)


def set(t, i2c=None):
    """Set both clocks to t = (year, month, day, weekday, hour, minute, second). Returns True if the chip took it."""
    return clocksync.set_time(_chip, t, i2c)

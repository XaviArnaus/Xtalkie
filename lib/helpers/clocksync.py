# helpers/clocksync.py -- keeps the ESP32's own clock and a battery-backed clock chip in agreement. The logic every board's rtc.py shares;
# a board's rtc.py only says WHICH chip it has and on which bus (boards/<board>/rtc.py).
#
# The ESP32's clock survives a restart but is lost when the power is cut (it starts at 2000); the chip keeps counting while the board
# is off. At boot init() makes them agree; set_time() sets both. The time is the local time as the person set it (pc/deploy.py,
# pc/settime.py): no time zone, no daylight saving.
import time

from helpers.clock import MIN_YEAR

INFO = {"source": "?", "system_was_set": None}     # what init() found, for the boot line (serial and events.csv)


def system_valid():
    return time.localtime()[0] >= MIN_YEAR


def system_tuple():
    t = time.localtime()
    return (t[0], t[1], t[2], t[6], t[3], t[4], t[5])


def set_system(t):
    from machine import RTC
    RTC().datetime((t[0], t[1], t[2], t[3], t[4], t[5], t[6], 0))


def init(chip_factory, i2c=None):
    """Make the two clocks agree. The chip wins when it can be trusted. chip_factory(i2c) returns the chip's driver (datetime(), set(t)).
    Returns where the time came from: "chip" (chip -> system clock), "system" (no chip, or it could not be written: the system clock was
    already set), "system->chip" (the chip was untrusted, so the surviving system clock set it) or "none" (not set anywhere)."""
    INFO["system_was_set"] = system_valid()            # False after a power cut (the ESP32's clock starts at 2000)
    INFO["source"] = _decide(chip_factory, i2c)
    return INFO["source"]


def _decide(chip_factory, i2c):
    chip = None
    try:
        chip = chip_factory(i2c)
        t = chip.datetime()
    except Exception:
        chip, t = None, None                            # no chip answering: the system clock alone
    if t is not None and t[0] >= MIN_YEAR:
        set_system(t)
        return "chip"
    if system_valid():
        if chip is not None:
            try:
                chip.set(system_tuple())
                return "system->chip"
            except Exception:
                pass
        return "system"
    return "none"


def set_time(chip_factory, t, i2c=None):
    """Set both clocks to t = (year, month, day, weekday, hour, minute, second). Returns True if the chip took it."""
    set_system(t)
    try:
        chip_factory(i2c).set(t)
        return True
    except Exception:
        return False

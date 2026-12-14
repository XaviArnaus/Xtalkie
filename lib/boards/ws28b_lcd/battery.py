# boards/ws28b_lcd/battery.py -- this board's battery: no power chip, only an analog input (GPIO 4, board.BAT_ADC) behind a voltage
# divider (board.BAT_DIVIDER). The same interface as the other boards' Battery (see boards/ws18_amoled/battery.py):
#     read()   (percent or None, external_power, usb_power, battery_present), never raises
#     debug()  one line for tools/battery_check.py
#
# What this board cannot tell: whether USB is plugged in or the battery is charging (the charger's status is not wired to a pin we
# read). What it can tell from the voltage: with USB plugged in and NO battery the charger holds the node near its float voltage (measured:
# 4.18 V on the connector, 4.17 V computed), and a battery being topped up reads the same. At or above FLOAT_MV the number is the
# charger's, not a battery's: the unit is on external power and the percentage cannot be known, so read() says that (None, True, True,
# False) and the screen shows "USB" instead of a false percentage. Below it the voltage is the battery's own: the percentage is an
# estimate with the same Li-ion curve the AXP2101 code uses when its gauge reads zero (good to about 10 points, high while charging).
# No battery and no USB = the pin sits near 0 V: battery_present False, percent None. FLOAT_MV is a first value: tune it with a real
# battery (bin/xtalkie run battery_check, USB on and off).
from machine import ADC, Pin

from boards import ws28b_lcd as board
from drivers.axp2101 import estimate_percent

PRESENT_MV = 2800                            # below this at the battery there is no battery (or it is dead flat)
FLOAT_MV = 4140                              # at or above this: the charger's voltage (nothing attached: 4170 mV measured)
SAMPLES = 16                                 # readings averaged (the ADC is noisy)


class Battery:
    def __init__(self, i2c=None):
        self._adc = None                     # the argument is only there to match the other boards

    def _read_adc(self):
        if self._adc is None:
            self._adc = ADC(Pin(board.BAT_ADC), atten=ADC.ATTN_11DB)        # 0 .. ~3.1 V at the pin
        total = 0
        for _ in range(SAMPLES):
            total += self._adc.read_uv()                                    # microvolts, factory-calibrated
        return total / SAMPLES / 1000.0                                     # millivolts at the pin

    def pin_mv(self):
        return self._read_adc()

    def vbat_mv(self):
        """The battery's voltage in mV: the pin's, times the divider's ratio."""
        return int(self._read_adc() * board.BAT_DIVIDER)

    def read(self):
        """(percent or None, external_power, usb_power, battery_present)"""
        try:
            mv = self.vbat_mv()
        except Exception:
            return None, False, False, False
        if mv < PRESENT_MV:
            return None, False, False, False
        if mv >= FLOAT_MV:                       # the charger's voltage: on USB power; whether a battery is there cannot be told
            return None, True, True, False
        return estimate_percent(mv), False, False, True

    def debug(self):
        try:
            pin = self._read_adc()
            mv = int(pin * board.BAT_DIVIDER)
            return ("pin=%d mV  x divider %.2f = battery %d mV  -> shows %s   (check the voltage with a multimeter; "
                    "set BAT_DIVIDER in boards/ws28b_lcd/__init__.py if they differ)" % (pin, board.BAT_DIVIDER, mv, self.read()[:2]))
        except Exception as e:
            return "the battery input is not readable: %s" % e

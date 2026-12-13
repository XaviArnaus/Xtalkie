# drivers/tca9554.py -- TCA9554 8-bit I/O expander (I2C 0x20). No application knowledge: what each pin is wired to
# (panel power, reset, chip select, a buzzer ...) is decided by the board package, lib/boards/<name>/.
# Pins are numbered 0..7, the bit number. Waveshare's schematics and demos call them EXIO1..EXIO8: EXIO1 is pin 0.
REG_INPUT = 0x00
REG_OUTPUT = 0x01
REG_POLARITY = 0x02
REG_CONFIG = 0x03          # bit = 1: input, 0: output


def _bit(pin):
    if not 0 <= pin <= 7:
        raise ValueError("TCA9554 pin must be 0..7 (Waveshare's EXIO1..EXIO8 are pins 0..7), got %r" % (pin,))
    return 1 << pin


class TCA9554:
    def __init__(self, i2c, addr=0x20):
        self.i2c = i2c
        self.addr = addr

    def _rd(self, reg):
        return self.i2c.readfrom_mem(self.addr, reg, 1)[0]

    def _wr(self, reg, val):
        self.i2c.writeto_mem(self.addr, reg, bytes([val & 0xFF]))

    def set(self, pin, level):
        """Drive ONE pin high or low and make it an output; every other pin is left untouched. The level is written
        before the pin becomes an output, so it never glitches (a buzzer on a pin stays silent when it is set low)."""
        bit = _bit(pin)
        out = self._rd(REG_OUTPUT)
        out = (out | bit) if level else (out & ~bit)
        self._wr(REG_OUTPUT, out)                    # set the level first ...
        self._wr(REG_CONFIG, self._rd(REG_CONFIG) & ~bit)   # ... then make it an output

    def get(self, pin):
        return bool(self._rd(REG_INPUT) & _bit(pin))

    def state(self):
        """(inputs, outputs, config) register values, for diagnostics."""
        return self._rd(REG_INPUT), self._rd(REG_OUTPUT), self._rd(REG_CONFIG)

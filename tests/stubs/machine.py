"""Host-side stand-in for MicroPython's `machine` module (tests only)."""
BUTTON = {"fn": lambda: 1}              # BOOT button: 0 = pressed
_F = {"hz": 240000000}


PWRON_RESET, HARD_RESET, WDT_RESET, DEEPSLEEP_RESET, SOFT_RESET = 1, 2, 3, 4, 5
CAUSE = {"v": PWRON_RESET}              # what reset_cause() reports (tests set it)
RESETS = []                             # one entry per machine.reset() call


def reset_cause():
    return CAUSE["v"]


def reset():
    RESETS.append(1)


DEEPSLEEPS = []                         # one entry per machine.deepsleep() call (milliseconds)


class Deepsleep(Exception):
    """The real machine.deepsleep() never returns: the stub raises this to stop the program in the same way."""


def deepsleep(ms=0):
    DEEPSLEEPS.append(ms)
    raise Deepsleep()


class RTC:
    MEM = {"b": b""}                    # RTC memory: shared by all instances, survives "resets" like the real one

    DT = {"t": (2000, 1, 1, 5, 0, 0, 0, 0)}   # the ESP32's own clock, as set by datetime()

    def datetime(self, t=None):
        if t is None:
            return RTC.DT["t"]
        RTC.DT["t"] = tuple(t)

    def memory(self, data=None):
        if data is None:
            return RTC.MEM["b"]
        RTC.MEM["b"] = bytes(data)


def freq(hz=None):
    if hz is None:
        return _F["hz"]
    _F["hz"] = hz


class Pin:
    OUT = 1
    IN = 0
    PULL_UP = 2

    def __init__(self, n=0, *a, **k):
        self.n = n
        self.v = 0

    def value(self, v=None):
        if v is not None:
            self.v = v
            return None
        return BUTTON["fn"]() if self.n == 0 else self.v


class ADC:
    ATTN_0DB, ATTN_2_5DB, ATTN_6DB, ATTN_11DB = 0, 1, 2, 3
    UV = {"v": 1300000}                 # what read_uv() returns, in microvolts; None makes it raise OSError (tests set it)

    def __init__(self, pin, atten=None):
        self.pin = pin
        self.atten = atten

    def read_uv(self):
        if ADC.UV["v"] is None:
            raise OSError("ADC not readable")
        return ADC.UV["v"]


class I2C:
    # expander registers (0x20) and power chip registers (0x34), shared by all instances
    REGS = {0x01: 0xFF, 0x03: 0xFF}
    AXP = {0x00: 0x28, 0x01: 0x20, 0xA4: 76, 0x30: 0, 0x34: 0x10, 0x35: 0x30}

    def __init__(self, *a, **k):
        pass

    def readfrom_mem(self, addr, reg, n):
        return bytes([(I2C.AXP if addr == 0x34 else I2C.REGS).get(reg, 0)])

    def writeto_mem(self, addr, reg, data):
        (I2C.AXP if addr == 0x34 else I2C.REGS)[reg] = data[0]


class I2S:
    TX = 1
    RX = 0
    STEREO = 1

    def __init__(self, *a, **k):
        pass

    def deinit(self):
        pass


class SPI:
    def __init__(self, *a, **k):
        pass


class WDT:
    def __init__(self, timeout=0):
        pass

    def feed(self):
        pass

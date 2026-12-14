"""drivers/lvgl/st7701.py on a fake firmware: the board's init sequence goes out in order, with its delays."""
import sys
import time
import types

from common import check, finish, patch_time

patch_time()
delays = []
time.sleep_ms = lambda ms: delays.append(ms)

# stand-ins for the firmware's modules (the real ones exist only in the lvgl_micropython build)
lv = types.ModuleType("lvgl")


class _ColorFormat:
    RGB565 = "RGB565"


lv.COLOR_FORMAT = _ColorFormat
sys.modules["lvgl"] = lv

firmware = types.ModuleType("st7701")


class FirmwareST7701:
    def __init__(self, **kw):
        self.kw = kw
        self.sent = []
        self.calls = []

    def set_params(self, cmd, params=None):
        self.sent.append((cmd, bytes(params) if params is not None else None))

    def init(self, type=None):
        self.calls.append("init")
        self._spi_3wire_init(type)

    def set_power(self, on):
        self.calls.append("power")

    def set_backlight(self, value):
        self.calls.append("backlight %d" % value)


firmware.ST7701 = FirmwareST7701
sys.modules["st7701"] = firmware

from drivers.lvgl.st7701 import ST7701, send_sequence

SEQ = (
    (0xFF, b"\x77\x01\x00\x00\x13", 0),
    (0x11, b"", 200),
    (0xE5, bytes(range(16)), 0),
    (0x35, b"\x00", 50),
)

d = ST7701(data_bus="bus", spi_3wire="spi", width=480, height=640, sequence=SEQ, backlight_pin=6)
d.init(1)
check(d.sent == [(0xFF, b"\x77\x01\x00\x00\x13"), (0x11, None), (0xE5, bytes(range(16))), (0x35, b"\x00")],
      "the init sequence goes out in order: parameters as given, none for a bare command (%d rows)" % len(d.sent))
check(delays == [200, 50], "a delay follows exactly the rows that have one (%s)" % delays)
check(d.kw["display_width"] == 480 and d.kw["display_height"] == 640 and d.kw["data_bus"] == "bus" and d.kw["spi_3wire"] == "spi",
      "the buses and the size reach the firmware class")
check(d.kw["backlight_pin"] == 6 and d.kw["color_space"] == "RGB565" and d.kw["bus_shared_pins"] is False,
      "other options pass through; RGB565 and separate pins are the defaults")
check(ST7701(data_bus=1, spi_3wire=2, width=1, height=1, sequence=SEQ, bus_shared_pins=True).kw["bus_shared_pins"] is True,
      "a board can override the defaults")

d2 = ST7701(data_bus=1, spi_3wire=2, width=1, height=1, sequence=SEQ)
d2.start(70)
check(d2.calls == ["power", "init", "backlight 70"], "start(): power, init sequence, backlight (%s)" % d2.calls)

many = FirmwareST7701()
send_sequence(many, ((0xB0, bytes(40), 0),))
check(many.sent == [(0xB0, bytes(40))], "a row longer than 16 bytes works (the buffer fits the longest row)")
send_sequence(many, ())
check(len(many.sent) == 1, "an empty sequence sends nothing")
finish()

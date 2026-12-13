"""boards/ws28b_lcd on stand-in hardware: the expander steps, the RGB bus and the link the board builds, the init table."""
import sys
import time
import types

from common import check, finish, patch_time

patch_time()
sleeps = []
time.sleep_ms = lambda ms: sleeps.append(ms)

# ---- stand-ins for the firmware's modules (they exist only in the lvgl_micropython build)
lcd_bus = types.ModuleType("lcd_bus")


class RGBBus:
    def __init__(self, **kw):
        self.kw = kw


lcd_bus.RGBBus = RGBBus
sys.modules["lcd_bus"] = lcd_bus

spi3wire = types.ModuleType("spi3wire")


class Spi3Wire:
    def __init__(self, **kw):
        self.kw = kw


spi3wire.Spi3Wire = Spi3Wire
sys.modules["spi3wire"] = spi3wire

lv = types.ModuleType("lvgl")
lv_inits = []
lv.init = lambda: lv_inits.append(1)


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


class Chip:
    """A TCA9554 on a fake I2C bus: remembers the output register after every write to it."""
    def __init__(self):
        self.r = {0: 0xFF, 1: 0xFF, 3: 0xFF}
        self.out = []

    def readfrom_mem(self, a, reg, n):
        return bytes([self.r.get(reg, 0)])

    def writeto_mem(self, a, reg, d):
        self.r[reg] = d[0]
        if reg == 1:
            self.out.append(d[0])


from boards import ws28b_lcd as board
from boards.ws28b_lcd.display import Display
from boards.ws28b_lcd.panel_init import SEQUENCE

# ---- the board's start-up
chip = Chip()
d = Display(chip)
d.init(80)
check(chip.out == [0x7F, 0x7E, 0x7F, 0x7B],
      "expander: buzzer low first, reset pulse on EXIO1, chip select low on EXIO3 (outputs %s)" % [hex(x) for x in chip.out])
check(chip.r[3] == 0x7A, "expander: only those three pins became outputs (config %02x)" % chip.r[3])
check(sleeps == [10, 100, 200, 150, 200, 100], "reset pulse (10 ms, then 100 ms), then the init sequence's own delays (%s)" % sleeps)

drv = d.driver
bus, link = drv.kw["data_bus"], drv.kw["spi_3wire"]
check([bus.kw["data%d" % i] for i in range(16)] == [5, 45, 48, 47, 21, 14, 13, 12, 11, 10, 9, 46, 3, 8, 18, 17],
      "RGB bus: the 16 data lines B0..B4, G0..G5, R0..R4 as in Waveshare's demo")
check((bus.kw["hsync"], bus.kw["vsync"], bus.kw["de"], bus.kw["pclk"]) == (38, 39, 40, 41), "RGB bus: HSYNC, VSYNC, DE, PCLK")
check(bus.kw["freq"] == 12_000_000 and bus.kw["hsync_back_porch"] == 10 and bus.kw["hsync_front_porch"] == 50
      and bus.kw["hsync_pulse_width"] == 8 and bus.kw["vsync_back_porch"] == 18 and bus.kw["vsync_front_porch"] == 8
      and bus.kw["vsync_pulse_width"] == 2, "RGB bus: the pixel clock that was steady, and the demo's porches")
check("disp" not in bus.kw and len(bus.kw) == 4 + 1 + 16 + 6, "RGB bus: no argument this firmware does not accept (%d)" % len(bus.kw))
check(link.kw == {"sda": 1, "scl": 2, "cs": 16, "freq": 400_000, "use_dc_bit": True} and link.kw["freq"] <= 500_000,
      "3-wire link: GPIO 1 / 2, a dummy chip select, at most 500 kHz")
check(drv.kw["display_width"] == 480 and drv.kw["display_height"] == 640 and drv.kw["backlight_pin"] == 6,
      "driver: 480x640 portrait, backlight on GPIO 6")
check(lv_inits == [1], "LVGL is initialised once")
check(drv.calls == ["power", "init", "backlight 80"] and d.on is True, "driver: power, init sequence, backlight 80 (%s)" % drv.calls)
check(len(drv.sent) == len(SEQUENCE) and drv.sent[0] == (0xFF, b"\x77\x01\x00\x00\x13") and drv.sent[-1] == (0x29, None),
      "the whole init table was sent (%d rows)" % len(drv.sent))

d.hide()
check(drv.calls[-1] == "backlight 0" and d.on is False, "hide(): backlight off")
d.show(30)
check(drv.calls[-1] == "backlight 30" and d.on is True, "show(): backlight on at the given level")
try:
    Display(chip).init()
    again = True
except RuntimeError:
    again = False
check(not again, "a second start in the same boot is refused with a clear message")

# ---- the init table itself
check(all(len(r) == 3 and isinstance(r[0], int) and 0 <= r[0] <= 255 and isinstance(r[1], bytes) and isinstance(r[2], int)
          and r[2] >= 0 for r in SEQUENCE), "init table: every row is (command, bytes, delay)")
check(SEQUENCE[0] == (0xFF, b"\x77\x01\x00\x00\x13", 0) and SEQUENCE[-1] == (0x29, b"", 100), "init table: first and last row")
check(sum(r[2] for r in SEQUENCE) == 650, "init table: the delays of the demo (200 + 150 + 200 + 100 ms)")
check(board.EXIO_LCD_RST == 0 and board.EXIO_LCD_CS == 2 and board.EXIO_BUZZER == 7,
      "expander pins: Waveshare's EXIO1, EXIO3 and EXIO8 are pins 0, 2 and 7")
finish()

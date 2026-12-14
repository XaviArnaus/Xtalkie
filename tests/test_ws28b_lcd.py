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
        self.allocated = []

    def allocate_framebuffer(self, size, flags):
        self.allocated.append((size, flags))
        return bytearray(size)


lcd_bus.RGBBus = RGBBus
lcd_bus.MEMORY_SPIRAM = 4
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


# the firmware's I2C bus (i2c.I2C.Bus / Device) and its touch driver (gt911)
i2c_mod = types.ModuleType("i2c")


class FwBus:
    def __init__(self, **kw):
        self.kw = kw
        self.depth = 0
        self.transfers = 0
        self.unlocked = 0                       # transfers made without holding the lock
        self.regs = {0: 0xFF, 1: 0xFF, 3: 0xFF}
        self.out = []

    def __enter__(self):
        self.depth += 1
        return self

    def __exit__(self, *a):
        self.depth -= 1

    def scan(self):
        return [0x14, 0x20]

    def _transfer(self):
        self.transfers += 1
        if self.depth == 0:
            self.unlocked += 1

    def readfrom_mem(self, addr, memaddr, nbytes, addrsize=8):
        self._transfer()
        return bytes([self.regs.get(memaddr, 0)])

    def writeto_mem(self, addr, memaddr, buf, addrsize=8):
        self._transfer()
        self.regs[memaddr] = buf[0]
        if memaddr == 1:
            self.out.append(buf[0])


class FwDevice:
    def __init__(self, bus, dev_id, reg_bits=8):
        self.bus, self.dev_id, self.reg_bits = bus, dev_id, reg_bits


class _FwI2C:
    Bus = FwBus
    Device = FwDevice


i2c_mod.I2C = _FwI2C
sys.modules["i2c"] = i2c_mod

gt911_mod = types.ModuleType("gt911")


class GT911:
    def __init__(self, device, reset_pin=None, interrupt_pin=None, **kw):
        self.device, self.reset_pin, self.interrupt_pin = device, reset_pin, interrupt_pin
        reset_pin(0)                            # what the real driver's hw_reset does with its reset pin
        reset_pin(1)


gt911_mod.GT911 = GT911
sys.modules["gt911"] = gt911_mod


from boards import ws28b_lcd as board
from boards.ws28b_lcd.display import Display
from boards.ws28b_lcd.panel_init import SEQUENCE

# ---- the board's start-up
chip = Chip()
d = Display(chip)
d.init(80)
check(chip.out == [0x7F, 0x7B, 0x7A, 0x7B, 0x7B],
      "expander: buzzer low first, chip select low, reset pulse on EXIO1, chip select low again (outputs %s)" % [hex(x) for x in chip.out])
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
check(link.kw == {"sda": 1, "scl": 2, "cs": 0, "freq": 400_000, "use_dc_bit": True} and link.kw["freq"] <= 500_000,
      "3-wire link: GPIO 1 / 2, a dummy chip select (GPIO 0, given back after the start), at most 500 kHz")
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

# cs_first: chip select low BEFORE the reset pulse (what a restart without power-off looks like to the panel)
import boards.ws28b_lcd.display as _display_module
_display_module._started = False
chip2 = Chip()
Display(chip2).init(60, cs_first=True)
check(chip2.out == [0x7F, 0x7B, 0x7A, 0x7B, 0x7B],
      "cs_first: buzzer low, chip select low, then the reset pulse (outputs %s)" % [hex(x) for x in chip2.out])
_display_module._started = False
chip3 = Chip()
Display(chip3).init(60, cs_release=True)
check(chip3.out == [0x7F, 0x7B, 0x7A, 0x7B, 0x7B, 0x7F],
      "cs_release: the chip select goes high again once the panel runs (outputs %s)" % [hex(x) for x in chip3.out])
_display_module._started = False
chip4 = Chip()
Display(chip4).init(60, cs_first=False)
check(chip4.out == [0x7F, 0x7E, 0x7F, 0x7B],
      "cs_first=False: the chip select goes low only after the reset pulse (outputs %s)" % [hex(x) for x in chip4.out])

# full_buffer: whole-frame rendering is the default (one screen-sized buffer in PSRAM, allocated after lv.init()); False opts out
check(bus.allocated == [(480 * 640 * 2, 4)] and len(drv.kw["frame_buffer1"]) == 480 * 640 * 2,
      "default: a buffer of exactly width x height x 2 bytes, in PSRAM, handed to the driver (%s)" % bus.allocated)
_display_module._started = False
d5 = Display(Chip())
d5.init(60, full_buffer=False)
bus5, drv5 = d5.driver.kw["data_bus"], d5.driver
check(bus5.allocated == [] and "frame_buffer1" not in drv5.kw,
      "full_buffer=False: the framework chooses LVGL's (small) buffers")
_display_module._started = False
d6 = Display(Chip())
d6.init(60, pclk_hz=9_000_000)
check(d6.driver.kw["data_bus"].kw["freq"] == 9_000_000 and bus.kw["freq"] == 12_000_000,
      "pclk_hz: the pixel clock can be changed for an experiment; the board's 12 MHz is the default")

# ---- the init table itself
check(all(len(r) == 3 and isinstance(r[0], int) and 0 <= r[0] <= 255 and isinstance(r[1], bytes) and isinstance(r[2], int)
          and r[2] >= 0 for r in SEQUENCE), "init table: every row is (command, bytes, delay)")
check(SEQUENCE[0] == (0xFF, b"\x77\x01\x00\x00\x13", 0) and SEQUENCE[-1] == (0x29, b"", 100), "init table: first and last row")
check(sum(r[2] for r in SEQUENCE) == 650, "init table: the delays of the demo (200 + 150 + 200 + 100 ms)")
check(board.EXIO_LCD_RST == 0 and board.EXIO_LCD_CS == 2 and board.EXIO_BUZZER == 7 and board.EXIO_TOUCH_RST == 1,
      "expander pins: Waveshare's EXIO1, EXIO3, EXIO8 and EXIO2 are pins 0, 2, 7 and 1")

# no GPIO is given to two things at once (the dummy chip select is only borrowed during the start-up)
kept = [board.SDA, board.SCL, board.LCD_BL, board.LCD_HSYNC, board.LCD_VSYNC, board.LCD_DE, board.LCD_PCLK,
        board.LCD_SDA, board.LCD_SCL, board.TOUCH_INT, board.BAT_ADC] + list(board.LCD_DATA)
check(len(kept) == len(set(kept)), "pins: every GPIO of the board has one job (%d pins)" % len(kept))
check(board.LCD_CS_DUMMY not in kept, "pins: the dummy chip select borrows no pin that has a job (touch interrupt is GPIO 16)")

# ---- the shared I2C bus and the touch controller
bus = board.i2c()
bus.writeto_mem(0x20, 1, b"\x7f")
bus.readfrom_mem(0x20, 1, 1)
check(bus is board.i2c() and bus.raw.kw == {"host": 0, "scl": 7, "sda": 15, "freq": 400000, "use_locks": True},
      "I2C: one shared hardware bus on GPIO 15 / 7, with locks")
check(bus.raw.transfers == 2 and bus.raw.unlocked == 0, "I2C: every transfer of the chip drivers is made under the lock")
bus.raw.out.clear()

from boards.ws28b_lcd.touch import Touch

t = Touch()
t.init()
dev = t.driver.device
check(dev.dev_id == 0x5D and dev.reg_bits == 16 and dev.bus is bus.raw,
      "touch: the firmware's device at 0x5D (what its reset sequence gives), 16-bit registers, on the shared bus")
check(t.driver.interrupt_pin == 16, "touch: interrupt line on GPIO 16")
check(bus.raw.out == [0x7D, 0x7F] and bus.raw.regs[3] == 0xFD,
      "touch: reset through EXIO2 (low, then high) and nothing else on the expander changes (%s)" % [hex(x) for x in bus.raw.out])
t2 = Touch()
t2.init(addr=0x14)
check(t2.driver.device.dev_id == 0x14, "touch: the other address can be asked for")

# ---- clean_start: a software restart is followed by a chip-level one, and bootinfo's marker survives both
import machine
from helpers import bootinfo

bootinfo.mark(bootinfo.MANUAL)                  # what a role switch or a deploy leaves behind
marker = bytes(machine.RTC().memory())
for cause, what in ((machine.PWRON_RESET, "a power-up"), (0, "the RESET button (reports 0)"), (machine.DEEPSLEEP_RESET, "a wake-up"),
                    (machine.SOFT_RESET, "a soft reboot (Thonny's Run, mpremote run)")):
    machine.CAUSE["v"] = cause
    check(board.clean_start() is False and machine.DEEPSLEEPS == [] and bytes(machine.RTC().memory()) == marker,
          "clean_start: nothing to do after %s" % what)
machine.CAUSE["v"] = machine.HARD_RESET
try:
    board.clean_start()
    hopped = False
except machine.Deepsleep:
    hopped = True
check(hopped and machine.DEEPSLEEPS == [150] and bytes(machine.RTC().memory()) == marker + b"HOP",
      "clean_start: after machine.reset() the chip sleeps 150 ms (and wakes up restarted), a flag behind the marker")
machine.CAUSE["v"] = machine.DEEPSLEEP_RESET     # what the next start reports
check(board.clean_start() is False and bytes(machine.RTC().memory()) == marker and bootinfo.read() == bootinfo.MANUAL
      and machine.DEEPSLEEPS == [150], "clean_start: after the wake-up the flag is removed, the marker is intact, no second hop")
machine.CAUSE["v"] = machine.WDT_RESET
try:
    board.clean_start()
    hopped = False
except machine.Deepsleep:
    hopped = True
check(hopped, "clean_start: a watchdog restart gets the same treatment")
machine.RTC().memory(b"")
machine.CAUSE["v"] = machine.PWRON_RESET

# ---- the battery: an analog input behind a divider (no power chip on this board)
print("-- the battery")
from boards.ws28b_lcd.battery import Battery

bat = Battery()
machine.ADC.UV["v"] = 1_300_000                 # 1.3 V at the pin x the divider (3.0) = 3.9 V at the battery
pct, ext, usb, present = bat.read()
check(present is True and ext is False and usb is False and pct == 60, "battery: 3.9 V is about 60 %% (%s)" % (bat.read(),))
check(bat._adc.pin.n == board.BAT_ADC and bat._adc.atten == machine.ADC.ATTN_11DB, "battery: GPIO 4 with the 11 dB attenuation (up to ~3 V)")
machine.ADC.UV["v"] = 1_334_000                 # 4.002 V at the battery: its own voltage, below the charger's
check(bat.read() == (80, False, False, True), "battery: 4.0 V is 80 %% (%s)" % (bat.read(),))
machine.ADC.UV["v"] = 1_390_000                 # what the board really read on USB with NO battery: 4170 mV
check(bat.read() == (None, True, True, False), "battery: 4.17 V (the charger's, as measured with no battery) is 'on USB, percentage unknown' (%s)" % (bat.read(),))
machine.ADC.UV["v"] = 1_400_000
check(bat.read() == (None, True, True, False), "battery: 4.2 V is the same")
machine.ADC.UV["v"] = 1_379_000                 # 4137 mV: just below the threshold
check(bat.read()[1] is False and bat.read()[0] == 94, "battery: just below the threshold it is still the battery's own voltage (%s)" % (bat.read(),))
machine.ADC.UV["v"] = 1_000_000
check(bat.read() == (0, False, False, True), "battery: 3.0 V is a present battery, empty (%s)" % (bat.read(),))
machine.ADC.UV["v"] = 150_000
check(bat.read() == (None, False, False, False), "battery: nothing connected (the pin near 0 V): no battery, no percentage")
machine.ADC.UV["v"] = None
check(bat.read() == (None, False, False, False) and "not readable" in bat.debug(), "battery: an unreadable input does not raise")
machine.ADC.UV["v"] = 1_300_000
check("3900 mV" in bat.debug() and "1300 mV" in bat.debug(), "battery: debug() shows the pin's and the battery's voltage (%s)" % bat.debug())

from boards.ws18_amoled import battery as amoled_battery
from drivers.axp2101 import AXP2101
check(amoled_battery.Battery is AXP2101, "the AMOLED board's battery is its AXP2101, as before")

# ---- the clock: the logic every board shares (helpers/clocksync.py), with this board's chip (the PCF85063 on the shared bus)
print("-- the clock")
from boards.ws28b_lcd import rtc
from drivers.pcf85063 import PCF85063
from helpers import clocksync


class FakeChip:
    """An I2C bus with a PCF85063 on it (registers 0x00..0x0A), or with nothing on it."""

    def __init__(self, present=True):
        self.regs = [0] * 11
        self.regs[4] = 0x80                       # never set: oscillator-stopped flag
        self.present = present

    def readfrom_mem(self, addr, reg, n):
        if not self.present:
            raise OSError(19)
        return bytes(self.regs[reg:reg + n])

    def writeto_mem(self, addr, reg, data):
        if not self.present:
            raise OSError(19)
        for i, b in enumerate(data):
            self.regs[reg + i] = b


REAL_LOCALTIME = time.localtime
NOW = (2026, 11, 27, 8, 15, 28, 4, 331)           # time.localtime(): (y, m, d, h, mi, s, weekday, yearday)
LOST = (2000, 1, 1, 0, 0, 46, 5, 1)               # an ESP32 clock after a power cut
T = (2026, 11, 27, 4, 8, 15, 28)                  # the same moment as (y, m, d, weekday, h, mi, s)
check(rtc.INFO is clocksync.INFO and rtc.MIN_YEAR == 2024, "the 2.8B's rtc module shares the logic and the state with every board")
machine.RTC.DT["t"] = (2000, 1, 1, 5, 0, 0, 0, 0)
good = FakeChip()
PCF85063(good).set(T)
time.localtime = lambda: LOST
check(rtc.init(good) == "chip" and machine.RTC().datetime()[:7] == T and rtc.INFO == {"source": "chip", "system_was_set": False},
      "clock: the chip is trusted and the ESP32's clock was lost: the chip wins (%s)" % rtc.INFO)
time.localtime = lambda: NOW
stale = FakeChip()
check(rtc.init(stale) == "system->chip" and PCF85063(stale).datetime() == T, "clock: a chip never set takes the ESP32's time")
check(rtc.init(FakeChip(present=False)) == "system", "clock: no chip answering: the ESP32's clock alone")
time.localtime = lambda: LOST
check(rtc.init(FakeChip()) == "none", "clock: nothing set anywhere: 'none'")
target = FakeChip()
check(rtc.set((2026, 11, 27, 4, 8, 30, 0), target) is True and PCF85063(target).datetime() == (2026, 11, 27, 4, 8, 30, 0)
      and machine.RTC().datetime()[:7] == (2026, 11, 27, 4, 8, 30, 0), "clock: set() sets the chip and the ESP32's clock")
check(rtc.set(T, FakeChip(present=False)) is False, "clock: set() says so when the chip did not answer")
time.localtime = REAL_LOCALTIME
from boards.ws18_amoled import rtc as amoled_rtc
check(amoled_rtc.INFO is rtc.INFO, "the AMOLED board's rtc shares the same logic and state")
finish()

# boards/ws28b_lcd/__init__.py -- the Waveshare ESP32-S3-Touch-LCD-2.8B: pins, constants and the shared I2C bus.
# A 480x640 RGB panel (ST7701, in portrait), a GT911 touch controller, a TCA9554 I/O expander, an IMU and a clock chip, and NO
# audio hardware (an I2S amplifier can be added on the header pins). It runs on the lvgl_micropython firmware: the display
# is built by display.py from drivers/lvgl/st7701.py. Selected with "board": "ws28b_lcd" in config.json; see boards/__init__.py.
#
# Pin numbers and timings: Waveshare's ESP-IDF demo for this board (ST7701S.h, TCA9554PWR.h). The pixel clock is lower than
# the demo's 30 MHz: at 30 MHz the picture jumped sideways now and then (the screen is fed from PSRAM); 12 MHz is steady.

SDA, SCL = 15, 7                        # I2C: expander, touch, IMU, clock chip (one shared bus, see i2c())
BOOT = 0                                # BOOT button
CPU_MHZ = 240                           # this board is on mains power and its screen is drawn by the CPU: 240 MHz renders ~30 % faster than 160
                                        # (tools/lcd_ui_bench.py). main.py sets it BEFORE the screen starts: changing the clock while the RGB
                                        # panel is scanning can knock its timing off (the picture shifted sideways once, after the clock change).
HAS_SOUND = False                       # no speaker and no microphone on this board (an I2S amplifier can be added on the header pins:
                                        # then write boards/ws28b_lcd/audio.py and set this True). Without sound the parent unit runs as a
                                        # visual monitor: alerts and the no-link alarm are screens only, and every sound option is greyed out.
BAT_ADC = 4                             # battery voltage (analog)
BAT_DIVIDER = 3.0                       # battery volts = the pin's volts x this. VERIFIED with a multimeter on the battery connector:
                                        # 4.18 V measured, 4.167 V computed from 1.389 V at the pin (0.3 % apart): the 1:2 divider.

LCD_W, LCD_H = 480, 640                 # portrait
UI = "lvgl"                              # the screen is drawn by LVGL, with touch (ui/lvgl_view.py); the AMOLED boards have no UI constant: pixels
LCD_BL = 6                              # backlight (high = on)
LCD_HSYNC, LCD_VSYNC, LCD_DE, LCD_PCLK = 38, 39, 40, 41
LCD_DATA = (5, 45, 48, 47, 21,          # B0..B4
            14, 13, 12, 11, 10, 9,      # G0..G5
            46, 3, 8, 18, 17)           # R0..R4
LCD_PCLK_HZ = 12_000_000
LCD_TIMING = {
    "hsync_back_porch": 10, "hsync_front_porch": 50, "hsync_pulse_width": 8,
    "vsync_back_porch": 18, "vsync_front_porch": 8, "vsync_pulse_width": 2,
}
LCD_SDA, LCD_SCL = 1, 2                 # the panel's register link (3-wire SPI, 9-bit frames)
LCD_CS_DUMMY = 0                        # the link wants a real GPIO for chip select; the panel's CS is EXIO_LCD_CS below.
                                        # GPIO 0 (the BOOT button) is used only during the panel's start-up: display.py then sets it
                                        # back to an input. NOT 16: that is the touch controller's interrupt line.

TOUCH_INT = 16                          # GT911 interrupt. Its level while the chip leaves reset also picks its I2C address:
TOUCH_ADDR = 0x5D                       # INT low (the firmware driver's and Waveshare's reset sequence) -> 0x5D, INT high -> 0x14
                                        # (measured with tools/touch_probe.py; after a plain power-up the chip answers on 0x14)

EXP_ADDR = 0x20                         # TCA9554 I/O expander
# Pins of the expander, 0..7 (Waveshare's names EXIO1..EXIO8 are pins 0..7):
EXIO_LCD_RST = 0                        # EXIO1: panel reset (low = reset)
EXIO_LCD_CS = 2                         # EXIO3: panel chip select (low = selected, kept low)
EXIO_TOUCH_RST = 1                      # EXIO2: touch controller reset (low = reset)
EXIO_BUZZER = 7                         # EXIO8: buzzer (HIGH = sounding: set it low first)


_i2c = None


class LockedBus:
    """The firmware's I2C bus (i2c.I2C.Bus, with its lock) for this board's chip drivers: the same method names as
    machine.I2C, each transfer taken under the lock, because the touch driver reads from LVGL's own task while the
    application may be talking to the expander. `raw` is the firmware's bus itself, for the firmware's own drivers (they
    take the lock by themselves)."""

    def __init__(self, raw):
        self.raw = raw

    def scan(self):
        return self.raw.scan()                      # takes the lock itself

    def readfrom(self, addr, nbytes, stop=True):
        with self.raw:
            return self.raw.readfrom(addr, nbytes, stop)

    def writeto(self, addr, buf, stop=True):
        with self.raw:
            self.raw.writeto(addr, buf, stop)

    def readfrom_mem(self, addr, memaddr, nbytes, addrsize=8):
        with self.raw:
            return self.raw.readfrom_mem(addr, memaddr, nbytes, addrsize)

    def writeto_mem(self, addr, memaddr, buf, addrsize=8):
        with self.raw:
            self.raw.writeto_mem(addr, memaddr, buf, addrsize)


def i2c():
    """The ONE shared I2C bus of this board (expander, touch, IMU, clock chip): the firmware's hardware bus with its locks.
    Created on first use; nothing else may open I2C on these two pins."""
    global _i2c
    if _i2c is None:
        import i2c as firmware
        _i2c = LockedBus(firmware.I2C.Bus(host=0, scl=SCL, sda=SDA, freq=400000, use_locks=True))
    return _i2c


_HOP = b"HOP"                  # appended to RTC memory, after helpers/bootinfo's marker, between the two restarts


def clean_start():
    """Call it first thing at start, BEFORE helpers.bootinfo.begin() (main.py does).

    This board's RGB screen stays blank when the chip was started by a SOFTWARE restart (machine.reset(): a deploy, the
    menu's role switch, a crash or watchdog restart), and works after a chip-level one (RESET button, power-up). Measured
    on the board: none of about ten software restarts brought the screen up; a deep-sleep wake-up (a chip-level restart
    that software can ask for) brought it up 3 times of 3, a soft reboot 1 of 3. So after a software restart this sleeps
    for 150 ms and the wake-up restarts the chip: it does not return. The flag that stops a second hop is kept in RTC
    memory behind bootinfo's marker, which stays intact (and uncounted: begin() reads it after the second start).
    Returns False when the start is fine as it is."""
    import machine
    import time
    rtc = machine.RTC()
    mem = bytes(rtc.memory())
    if mem.endswith(_HOP):
        rtc.memory(mem[:-len(_HOP)])              # the restart we asked for has happened: give the marker back
        return False
    if machine.reset_cause() in (0, machine.PWRON_RESET, machine.DEEPSLEEP_RESET, machine.SOFT_RESET):
        return False                              # RESET button / USB reset (reports 0), power-up, our own hop, or a soft reboot
                                                  # (Thonny's Run, mpremote run): the chip itself was not restarted
    rtc.memory(mem + _HOP)
    print("[board] started after a software restart: restarting the chip once more, so that the screen comes up")
    time.sleep_ms(100)
    machine.deepsleep(150)
    while True:                                   # never reached: deepsleep() does not return
        time.sleep_ms(100)

# boards/ws28b_lcd/display.py -- the 480x640 RGB panel of this board: reset and chip select through the TCA9554 expander,
# the RGB bus, the 3-wire link to the panel's registers, and the ST7701 driver (drivers/lvgl/st7701.py) with this panel's
# init sequence. Drawing is LVGL's: after init(), `lv.screen_active()` is the screen (see tools/lcd_color_test.py).
# "show / hide" are the backlight, like the AMOLED board's display (this LCD is dark when its backlight is off).
import time

from boards import ws28b_lcd as board
from boards.ws28b_lcd.panel_init import SEQUENCE
from drivers.tca9554 import TCA9554

_started = False


class Display:
    def __init__(self, i2c=None, manual=False):
        self.i2c = i2c if i2c is not None else board.i2c()
        self.width = board.LCD_W
        self.height = board.LCD_H
        self.driver = None
        self.on = False

    def init(self, backlight=100, settle_ms=100, cs_first=True, cs_release=False, full_buffer=True, pclk_hz=None):
        """Reset the panel, build the buses, send the init sequence, light the backlight. Once per boot.
        settle_ms: the wait between the panel's reset and its init sequence.
        cs_first: pull the panel's chip select low BEFORE the reset pulse (what a restart without power-off looks like to
        the panel, because the expander keeps its outputs). True is the setting every successful run of the screen used.
        cs_release: let the chip select go high again once the panel runs (Waveshare's demo does).
        full_buffer: give LVGL one buffer as big as the screen (in PSRAM), so it renders whole frames. False: the framework's
        small buffers (1/10 of the screen, in internal RAM) and band-by-band copying, which left a stale row of pixels across
        a button now and then (a thin line in the previous colour). Whole frames are slower to draw: that is the price.
        pclk_hz: the pixel clock, if not the board's (board.LCD_PCLK_HZ). The screen is scanned out of the same PSRAM the CPU draws
        into, so a lower clock leaves the CPU more bandwidth (and lowers the refresh rate): for experiments."""
        global _started
        if _started:
            raise RuntimeError("the RGB panel was already started: it can be set up once per boot (press reset)")
        exp = TCA9554(self.i2c, board.EXP_ADDR)
        exp.set(board.EXIO_BUZZER, 0)                # first: the buzzer sounds while its pin is high
        if cs_first:
            exp.set(board.EXIO_LCD_CS, 0)
        exp.set(board.EXIO_LCD_RST, 0)               # reset pulse
        time.sleep_ms(10)
        exp.set(board.EXIO_LCD_RST, 1)
        time.sleep_ms(settle_ms)
        exp.set(board.EXIO_LCD_CS, 0)                # chip select stays low for the whole init (as in Waveshare's demo)
        _started = True

        import lcd_bus
        import lvgl as lv
        from spi3wire import Spi3Wire
        from drivers.lvgl.st7701 import ST7701

        bus = {"hsync": board.LCD_HSYNC, "vsync": board.LCD_VSYNC, "de": board.LCD_DE, "pclk": board.LCD_PCLK,
               "freq": pclk_hz or board.LCD_PCLK_HZ}
        for i, pin in enumerate(board.LCD_DATA):
            bus["data%d" % i] = pin
        bus.update(board.LCD_TIMING)
        data_bus = lcd_bus.RGBBus(**bus)

        link = Spi3Wire(sda=board.LCD_SDA, scl=board.LCD_SCL, cs=board.LCD_CS_DUMMY,
                        freq=400_000,                # this module accepts at most 500 kHz
                        use_dc_bit=True)             # 9-bit frames: a command / data bit first, then 8 bits

        lv.init()
        buffers = {}
        if full_buffer:                                  # allocated AFTER lv.init(): before it, LVGL's memory is not ready
            buffers["frame_buffer1"] = data_bus.allocate_framebuffer(self.width * self.height * 2, lcd_bus.MEMORY_SPIRAM)
        self.driver = ST7701(data_bus=data_bus, spi_3wire=link, width=self.width, height=self.height,
                             sequence=SEQUENCE, backlight_pin=board.LCD_BL, **buffers)
        self.driver.start(backlight)
        from machine import Pin
        Pin(board.LCD_CS_DUMMY, Pin.IN)              # give the dummy chip-select pin back (GPIO 0 is the BOOT button)
        if cs_release:
            exp.set(board.EXIO_LCD_CS, 1)
        self.on = backlight > 0
        print("[display] panel initialised (%dx%d)" % (self.width, self.height))

    def show(self, brightness=100):
        """Light the backlight (0..100)."""
        self.driver.set_backlight(brightness)
        self.on = brightness > 0

    def hide(self):
        """Dark again: the backlight off."""
        if self.on:
            self.driver.set_backlight(0)
            self.on = False

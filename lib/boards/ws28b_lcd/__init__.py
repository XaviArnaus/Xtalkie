# boards/ws28b_lcd/__init__.py -- the Waveshare ESP32-S3-Touch-LCD-2.8B: pins, constants and the shared I2C bus.
# A 480x640 RGB panel (ST7701, in portrait), a GT911 touch controller, a TCA9554 I/O expander, an IMU and a clock chip, and NO
# audio hardware (an I2S amplifier can be added on the header pins). It runs on the lvgl_micropython firmware: the display
# is built by display.py from drivers/lvgl/st7701.py. Selected with "board": "ws28b_lcd" in config.json; see boards/__init__.py.
#
# Pin numbers and timings: Waveshare's ESP-IDF demo for this board (ST7701S.h, TCA9554PWR.h). The pixel clock is lower than
# the demo's 30 MHz: at 30 MHz the picture jumped sideways now and then (the screen is fed from PSRAM); 12 MHz is steady.

SDA, SCL = 15, 7                        # I2C: expander, touch, IMU, clock chip (a software bus, see i2c())
BOOT = 0                                # BOOT button
BAT_ADC = 4                             # battery voltage (analog)

LCD_W, LCD_H = 480, 640                 # portrait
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
LCD_CS_DUMMY = 16                       # the link wants a real GPIO for chip select; the panel's CS is EXIO_LCD_CS below.
                                        # Nothing is wired to GPIO 16 (free again after the panel is started).

EXP_ADDR = 0x20                         # TCA9554 I/O expander
# Pins of the expander, 0..7 (Waveshare's names EXIO1..EXIO8 are pins 0..7):
EXIO_LCD_RST = 0                        # EXIO1: panel reset (low = reset)
EXIO_LCD_CS = 2                         # EXIO3: panel chip select (low = selected, kept low)
EXIO_BUZZER = 7                         # EXIO8: buzzer (HIGH = sounding: set it low first)


_i2c = None


def i2c():
    """One shared I2C bus object (expander, touch, IMU, clock chip). A software bus: the firmware's own i2c module takes
    the hardware controller for the touch driver, and two owners of the same pins would clash."""
    global _i2c
    if _i2c is None:
        from machine import SoftI2C, Pin
        _i2c = SoftI2C(sda=Pin(SDA), scl=Pin(SCL), freq=400000)
    return _i2c

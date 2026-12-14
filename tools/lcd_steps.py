# tools/lcd_steps.py -- start the screen of the Waveshare ESP32-S3-Touch-LCD-2.8B one step at a time, printing each step FIRST.
# If the chip crashes, the last "STEP:" line that reached the computer is the call that killed it. (The crash message itself goes to
# a console we cannot read, and the USB port vanishes with the chip.) Each step is the same call Display.init() makes, in the
# same order, and the RGB panel's creation is split out of driver.init() so that it shows up as a step of its own.
#
#   bin/xtalkie deploy idle --board ws28b_lcd     (wait ~5 s: the board restarts and hops once)
#   bin/xtalkie run lcd_steps                     (plain run, not --boot: a crash must not leave a restart loop behind)
import sys

if "/lib" in sys.path:
    sys.path.remove("/lib")
sys.path.insert(0, "/lib")          # our libraries first
import time


def step(msg):
    print("STEP:", msg)
    time.sleep_ms(300)              # let the line reach the computer before a crash can cut the connection


step("imports")
import lcd_bus
import lvgl as lv
from spi3wire import Spi3Wire

from boards import ws28b_lcd as board
from boards.ws28b_lcd.panel_init import SEQUENCE
from drivers.lvgl.st7701 import ST7701
from drivers.tca9554 import TCA9554

step("hardware I2C bus and the expander")
exp = TCA9554(board.i2c(), board.EXP_ADDR)

step("panel reset through the expander (buzzer low, chip select low, reset pulse, chip select low)")
exp.set(board.EXIO_BUZZER, 0)
exp.set(board.EXIO_LCD_CS, 0)
exp.set(board.EXIO_LCD_RST, 0)
time.sleep_ms(10)
exp.set(board.EXIO_LCD_RST, 1)
time.sleep_ms(100)
exp.set(board.EXIO_LCD_CS, 0)

step("lcd_bus.RGBBus(...): the RGB bus object")
kw = {"hsync": board.LCD_HSYNC, "vsync": board.LCD_VSYNC, "de": board.LCD_DE, "pclk": board.LCD_PCLK, "freq": board.LCD_PCLK_HZ}
for i, pin in enumerate(board.LCD_DATA):
    kw["data%d" % i] = pin
kw.update(board.LCD_TIMING)
data_bus = lcd_bus.RGBBus(**kw)

step("Spi3Wire(...): the panel's register link")
link = Spi3Wire(sda=board.LCD_SDA, scl=board.LCD_SCL, cs=board.LCD_CS_DUMMY, freq=400_000, use_dc_bit=True)

step("lv.init()")
lv.init()

step("allocate_framebuffer: 614400 bytes in PSRAM")
fb = data_bus.allocate_framebuffer(board.LCD_W * board.LCD_H * 2, lcd_bus.MEMORY_SPIRAM)

step("ST7701(...): the driver object (LVGL's display is created here)")
driver = ST7701(data_bus=data_bus, spi_3wire=link, width=board.LCD_W, height=board.LCD_H, sequence=SEQUENCE,
                backlight_pin=board.LCD_BL, frame_buffer1=fb)

_init_bus = driver._init_bus


def traced_init_bus():
    step("the RGB panel is created and started (data_bus.init: esp_lcd_new_rgb_panel)")
    _init_bus()
    step("the RGB panel is running")


driver._init_bus = traced_init_bus

step("driver.set_power(True)")
driver.set_power(True)
step("driver.init(1): the panel's init sequence over the 3-wire link, then the RGB panel")
driver.init(1)
step("backlight on")
driver.set_backlight(100)
step("ALL STEPS PASSED: the screen starts")

# boards/ws28b_lcd/touch.py -- the GT911 touch controller of this board: its reset line is on the expander, its interrupt
# line on a GPIO, and the driver is the firmware's own (gt911), which registers the touch screen with LVGL.
# Call it after the display is started (Display.init()): LVGL needs the display to attach the touch to.
from boards import ws28b_lcd as board
from drivers.tca9554 import TCA9554


class ExpanderPin:
    """What the firmware's gt911 driver calls its reset pin: pin(0) / pin(1) drive one pin of the expander."""

    def __init__(self, expander, pin):
        self.expander = expander
        self.pin = pin

    def __call__(self, level):
        self.expander.set(self.pin, level)


class Touch:
    def __init__(self, i2c=None):
        self.i2c = i2c if i2c is not None else board.i2c()
        self.driver = None

    def init(self, addr=None):
        """Reset the chip (the driver does it with the interrupt line low, which makes the chip answer on 0x5D), then open it.
        Prints the chip's product id and resolution (the driver does)."""
        import gt911
        import i2c as firmware
        reset = ExpanderPin(TCA9554(self.i2c, board.EXP_ADDR), board.EXIO_TOUCH_RST)
        device = firmware.I2C.Device(bus=self.i2c.raw, dev_id=addr or board.TOUCH_ADDR, reg_bits=16)
        self.driver = gt911.GT911(device, reset_pin=reset, interrupt_pin=board.TOUCH_INT)

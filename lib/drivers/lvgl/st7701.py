# drivers/lvgl/st7701.py -- ST7701 RGB panel on the lvgl_micropython firmware, with the board's own init sequence.
#
# The firmware has an ST7701 class with a few built-in init sequences ("types"). A real panel usually needs the one its
# maker published, so this class takes the sequence from the board instead: rows of (command, parameter bytes, delay in
# ms after the command). It adds nothing else: the RGB bus, the 3-wire SPI link, the buffers and the backlight are the
# firmware's, built and handed in by the board package.
import time

import lvgl as lv                   # the firmware's modules (absolute imports: nothing here shadows them)
import st7701 as _firmware


def send_sequence(display, sequence):
    """Send an init sequence through display.set_params(command, parameters); a delay (ms) follows a row that has one."""
    size = 1
    for _cmd, data, _delay in sequence:
        if len(data) > size:
            size = len(data)
    buf = bytearray(size)
    view = memoryview(buf)
    for cmd, data, delay in sequence:
        n = len(data)
        if n:
            buf[:n] = data
            display.set_params(cmd, view[:n])
        else:
            display.set_params(cmd)
        if delay:
            time.sleep_ms(delay)    # NOQA


class ST7701(_firmware.ST7701):
    """The firmware's ST7701 with its init sequence given by the board.

    data_bus      the lcd_bus.RGBBus of the board
    spi_3wire     the spi3wire.Spi3Wire link for the panel's registers (its chip select may be handled by the board)
    width, height the panel's pixels
    sequence      the init rows: (command, bytes, delay_ms)
    Anything else (backlight_pin, color_space, frame_buffer1 ... ) goes to the firmware class unchanged."""

    def __init__(self, data_bus, spi_3wire, width, height, sequence, color_space=lv.COLOR_FORMAT.RGB565, **kwargs):
        self._sequence = sequence
        kwargs.setdefault("bus_shared_pins", False)
        super().__init__(data_bus=data_bus, spi_3wire=spi_3wire, display_width=width, display_height=height,
                         color_space=color_space, **kwargs)

    def _spi_3wire_init(self, type):  # NOQA  called by the firmware's init()
        send_sequence(self, self._sequence)

    def start(self, backlight=100):
        """Power on, send the init sequence, light the backlight (0..100)."""
        self.set_power(True)
        self.init(1)
        self.set_backlight(backlight)

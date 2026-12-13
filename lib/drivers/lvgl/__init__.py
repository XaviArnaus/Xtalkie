"""Chip drivers that need the lvgl_micropython firmware (the modules lvgl, lcd_bus, spi3wire ... are compiled into it).

They cannot be imported on the computer, and no unit with another firmware needs them. Like every driver here: one module per
chip, named after the chip, no application knowledge: the board package (lib/boards/<name>/) builds the buses and says
which sequence and which pins this board uses."""

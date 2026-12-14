# tools/lcd_cleanup_probe.py -- which calls does this firmware have to shut the screen down properly? It only LOOKS (it starts no screen,
# so it cannot crash the board): the names of the cleanup methods of the RGB bus, of the display driver and of LVGL itself.
#   bin/xtalkie run lcd_cleanup_probe
# Context: a soft reboot (mpremote, Thonny) leaves the RGB panel, LVGL and the driver's C state alive while MicroPython's memory is
# wiped, and the chip then crashes, once, at the next connection. A proper shutdown before the program ends should prevent it.
import sys

if "/lib" in sys.path:
    sys.path.remove("/lib")
sys.path.insert(0, "/lib")          # our libraries first

import display_driver_framework
import lcd_bus
import lvgl as lv
import st7701

WORDS = ("deinit", "del", "close", "free", "stop", "destroy", "delete", "shutdown", "reset", "remove", "release")


def names(obj):
    return sorted(n for n in dir(obj) if any(w in n.lower() for w in WORDS))


print("lcd_bus module:           ", [n for n in dir(lcd_bus) if not n.startswith("_")])
print("lcd_bus.RGBBus:           ", names(lcd_bus.RGBBus))
print("display_driver_framework: ", [n for n in dir(display_driver_framework) if not n.startswith("_")])
print("DisplayDriver:            ", names(display_driver_framework.DisplayDriver))
print("st7701.ST7701:            ", names(st7701.ST7701))
print("lvgl module:              ", names(lv))
print("lvgl.is_initialized:      ", hasattr(lv, "is_initialized"), " lvgl.deinit:", hasattr(lv, "deinit"))
try:
    import task_handler
    print("task_handler.TaskHandler: ", names(task_handler.TaskHandler))
except Exception as e:
    print("task_handler:", e)
print("done")

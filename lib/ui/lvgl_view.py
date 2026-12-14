# ui/lvgl_view.py -- the "gfx" of a board whose screen is driven by LVGL (boards with UI = "lvgl").
#
# What the HUD needs from a view: `screens` (the module that draws the screens, ui/lvgl_screens.py), `events` (what the
# person touched, as (intent, argument): the HUD applies them) and `poll(now)` (called from the HUD's tick). LVGL is driven
# from OUR loop, not from firmware's TaskHandler timer: that timer can swallow mpremote's Ctrl-C (and stops itself when
# it does), and it runs LVGL calls behind the program's back. poll() does what the TaskHandler does: tell LVGL how much
# time passed, then let it run its tasks (including reading the touch screen and drawing).
#
# A screen is a new LVGL screen object built by one of the draw_* functions and then loaded with load(); the previous one is
# deleted, so nothing piles up.
import time

import lvgl as lv

from ui import intents as I
from ui import lvgl_screens

POLL_MS = 5                                  # LVGL's tasks are not run more often than this


class LvglView:
    def __init__(self):
        self.screens = lvgl_screens
        self.events = []
        self._screen = None
        self._last = time.ticks_ms()
        self.stats = [0, 0, 0]                    # LVGL steps run, their total ms, the longest ms (see reset_stats)
        self.load(self.new_screen(0x000000))      # the first thing the panel can show is black, not LVGL's default screen
        self.refresh()

    def reset_stats(self):
        self.stats = [0, 0, 0]

    # ---- what the person did
    def post(self, intent, arg=None):
        self.events.append((intent, arg))

    # ---- LVGL's clock and tasks
    def poll(self, now):
        """Called from the HUD's tick: run LVGL's tasks (touch, animations, drawing) if a few ms have passed."""
        if time.ticks_diff(now, self._last) >= POLL_MS:
            self._run(now)

    def refresh(self):
        """Draw what was just loaded NOW: the caller is about to light the backlight (or to block for a while)."""
        self._run(time.ticks_ms())

    def _run(self, now):
        dt = max(1, time.ticks_diff(now, self._last))
        self._last = now
        lv.tick_inc(dt)
        t0 = time.ticks_ms()
        lv.task_handler()
        ms = time.ticks_diff(time.ticks_ms(), t0)
        st = self.stats                           # how long LVGL held the program (and the touch screen deaf): the UI's feel
        st[0] += 1
        st[1] += ms
        if ms > st[2]:
            st[2] = ms

    # ---- screens
    def new_screen(self, bg):
        """A fresh, empty, non-scrolling screen with this background colour (0xRRGGBB)."""
        scr = lv.obj()
        scr.set_style_bg_color(lv.color_hex(bg), 0)
        scr.set_style_bg_opa(255, 0)
        scr.set_style_pad_all(0, 0)
        scr.set_style_border_width(0, 0)
        scr.set_style_radius(0, 0)
        _no_scroll(scr)
        return scr

    def load(self, scr):
        """Show a screen built with new_screen() and delete the one it replaces."""
        old = self._screen
        self._screen = scr
        lv.screen_load(scr)
        if old is not None:
            old.delete()

    def dark(self):
        """The screen is going dark (backlight off): put up a blank screen that only wakes the unit when touched, so the
        first touch on a dark screen can never press a button that is no longer visible."""
        scr = self.new_screen(0x000000)
        scr.add_flag(lv.obj.FLAG.CLICKABLE)
        scr.add_event_cb(lambda e: self.post(I.WAKE), lv.EVENT.CLICKED, None)
        self.load(scr)


def _no_scroll(obj):
    try:
        obj.remove_flag(lv.obj.FLAG.SCROLLABLE)         # LVGL 9
    except AttributeError:
        obj.clear_flag(lv.obj.FLAG.SCROLLABLE)          # LVGL 8

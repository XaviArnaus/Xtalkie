"""The LVGL UI on a stand-in lvgl module: the font table, every screen draws, the touch targets post the right intents, and the
view runs LVGL from our loop. (How it LOOKS is for the board: tools/lcd_ui_demo.py.)"""
import sys
import types

from common import check, finish, patch_time

patch_time()
WIDGETS = []


class Noop:
    """Anything that is not modelled: a constant, a setter, a function."""
    def __call__(self, *a, **k):
        return Noop()

    def __getattr__(self, name):
        return Noop()


class Widget:
    def __init__(self, kind, parent=None):
        self.kind, self.parent, self.text, self.callbacks, self.deleted = kind, parent, None, [], False
        WIDGETS.append(self)

    def set_text(self, s):
        self.text = s

    def add_event_cb(self, cb, code, data):
        self.callbacks.append(cb)

    def delete(self):
        self.deleted = True

    def __getattr__(self, name):
        return Noop()


class ObjClass(Widget):
    FLAG = Noop()

    def __init__(self, parent=None):
        Widget.__init__(self, "obj", parent)


class FakeLv(types.ModuleType):
    def __getattr__(self, name):
        return Noop()


lv = FakeLv("lvgl")
lv.obj = ObjClass
lv.label = lambda parent: Widget("label", parent)
lv.button = lambda parent: Widget("button", parent)
lv.bar = lambda parent: Widget("bar", parent)
F12, F14, F16 = object(), object(), object()
lv.font_montserrat_12, lv.font_montserrat_14, lv.font_montserrat_16 = F12, F14, F16
ticks, runs = [], []
lv.tick_inc = lambda ms: ticks.append(ms)
lv.task_handler = lambda: runs.append(1)
sys.modules["lvgl"] = lv

from ui import intents as I
from ui import lvgl_fonts as F
from ui import lvgl_screens as S
from ui import lvgl_view

# ---------------------------------------------------------------- the font table
print("-- the font table")
check(F.sizes() == [12, 14, 16], "the firmware's Montserrat sizes are found: %s" % F.sizes())
check(F.pick(16) == (F16, 256, 16) and F.pick(10) == (F12, 256, 12) and F.pick(14) == (F14, 256, 14),
      "a size a real font has (or below the smallest) is that font, unscaled")
check(F.pick(48) == (F16, 768, 16) and F.pick(40) == (F16, 640, 16), "a larger text is the biggest font, zoomed")
check(F.pick(500)[1] == 768, "text is never zoomed beyond x3")
check(F.pick(140, max_zoom=2560)[1] == 2240, "an icon may be zoomed further when it asks")
F24, F32, F48 = object(), object(), object()
lv.font_montserrat_24, lv.font_montserrat_32, lv.font_montserrat_48 = F24, F32, F48
F._sizes = None
check(F.pick(48) == (F48, 256, 48) and F.pick(40) == (F32, 320, 32) and F.pick(20) == (F16, 320, 16),
      "after a firmware rebuild with bigger fonts the table uses them, with no screen changed")
del lv.font_montserrat_24, lv.font_montserrat_32, lv.font_montserrat_48
F._sizes = None


# ---------------------------------------------------------------- the screens and their touch targets
def buttons(first=0):
    """[(button widget, its text)] among the widgets created since index `first`."""
    out = []
    for w in WIDGETS[first:]:
        if w.kind == "button":
            out.append((w, [x.text for x in WIDGETS[first:] if x.parent is w and x.kind == "label"][0]))
    return out


def fire(w):
    for cb in w.callbacks:
        cb(None)


print("-- the screens")
view = lvgl_view.LvglView()
sizes_used = set()                           # every text size any screen asks for
_real_text = F.text


def _spy(parent, s, size, *a, **k):
    sizes_used.add(size)
    return _real_text(parent, s, size, *a, **k)


F.text = _spy
n0 = len(WIDGETS)
S.draw_status(view, "PARENT UNIT", True, (80, False), (76, False), "CHILD", "MENU", "0.12.0")
b = dict((text, w) for w, text in buttons(n0))
check(sorted(b) == ["MENU", "SOUND ON"], "status screen of the parent unit: a MENU and a SOUND button (%s)" % sorted(b))
fire(b["MENU"])
fire(b["SOUND ON"])
check(view.events == [(I.MENU, None), (I.SOUND, None)], "... that post MENU and SOUND (%s)" % view.events)
view.events.clear()
n0 = len(WIDGETS)
S.draw_status(view, "PARENT UNIT", False, (15, False), (None, True), "CHILD", "MENU", "0.12.0", "0.11.1", 3, None, True)
check(sorted(t for w, t in buttons(n0)) == ["MENU", "SOUND OFF"] and any(x.text == "SOUND OFF" for x in WIDGETS[n0:] if x.kind == "label"),
      "sound off: the button and a banner say so, and warnings are drawn")
check(any(x.text == "CHILD HAS 0.11.1" for x in WIDGETS[n0:]) and any(x.text == "CHILD RESTARTED X2" for x in WIDGETS[n0:]),
      "the version and restart warnings are drawn")
n0 = len(WIDGETS)
S.draw_status(view, "CHILD ROOM", True, (60, False), (84, False), "PARENT", "", "0.12.0", None, None, "RESTART: CRASH")
check(buttons(n0) == [], "the child unit's status screen has no buttons")
n0 = len(WIDGETS)
view.events.clear()
S.draw_status(view, "PARENT UNIT", True, (80, False), (76, False), "CHILD", "MENU", "0.12.0", None, None, None, False, False)
nb = dict((text, w) for w, text in buttons(n0))
check(sorted(nb) == ["MENU", "NO SOUND"], "a unit without sound: the SOUND button is replaced by a greyed-out NO SOUND (%s)" % sorted(nb))
fire(nb["NO SOUND"])
check(nb["NO SOUND"].callbacks == [] and view.events == [], "... that reacts to nothing")
fire(nb["MENU"])
check(view.events == [(I.MENU, None)], "... while MENU still works")
view.events.clear()
n0 = len(WIDGETS)
S.draw_menu(view, ["TEST LIVE", "TEST ALARM", "VOLUME -", "MIC 3"], 0, "MENU", [2])
mb = buttons(n0)
check([t for w, t in mb] == ["TEST LIVE", "TEST ALARM", "VOLUME -", "MIC 3"] and mb[2][0].callbacks == [] and all(w.callbacks for i, (w, t) in enumerate(mb) if i != 2),
      "the menu: a greyed-out item has no touch handler, the others do")

for name, draw, intent in (("bell", lambda: S.draw_alarm(view, 0), I.DISMISS), ("bell, second phase", lambda: S.draw_alarm(view, 1), I.DISMISS),
                           ("no-link", lambda: S.draw_linklost(view, 0), I.ACK), ("note", lambda: S.draw_message(view, "SOUND OFF", "", S.AMBER), I.WAKE),
                           ("start-up", lambda: S.draw_boot(view, "0.12.0", "parent", [("CONFIG", "OK"), ("READY", None)], "HOLD"), I.WAKE),
                           ("live test", lambda: S.draw_test(view, 14, 123, -45.0, None), I.BACK),
                           ("live test result", lambda: S.draw_test(view, 0, 296, -50.0, False), I.BACK)):
    view.events.clear()
    draw()
    scr = view._screen
    fire(scr)
    check(view.events == [(intent, None)], "%s: a touch anywhere posts %s (%s)" % (name, intent, view.events))

view.events.clear()
n0 = len(WIDGETS)
S.draw_menu(view, ["TEST LIVE", "TEST ALARM", "VOLUME 3", "MIC 3", "CLIPS OFF", "ROLE", "EXIT"], 2)
menu_buttons = buttons(n0)
check([t for w, t in menu_buttons] == ["TEST LIVE", "TEST ALARM", "VOLUME 3", "MIC 3", "CLIPS OFF", "ROLE", "EXIT"], "the menu: one button per item")
fire(menu_buttons[5][0])
check(view.events == [(I.PICK, 5)], "touching an item picks it by its index (%s)" % view.events)
view.events.clear()
n0 = len(WIDGETS)
S.draw_confirm(view, "play")
yn = dict((t, w) for w, t in buttons(n0))
fire(yn["YES"])
fire(yn["NO"])
check(view.events == [(I.SELECT, None), (I.NEXT, None)], "the role confirmation: YES selects, NO is next (%s)" % view.events)
S.draw_message(view, "NOT SAVED", None, None)
check(True, "a message with no colour and no detail draws")
F.text = _real_text
check(sizes_used and sizes_used <= set(S.FONT_SIZES),
      "every text size the screens use is one of the sizes the firmware must have a font for: %s" % sorted(sizes_used))

# ---------------------------------------------------------------- the view
print("-- the view")
first = view._screen
S.draw_message(view, "X", "", S.AMBER)
check(first.deleted is True and view._screen is not first, "loading a screen deletes the one it replaces: nothing piles up")
view.events.clear()
view.dark()
fire(view._screen)
check(view.events == [(I.WAKE, None)], "the dark screen only wakes the unit when touched")

v = lvgl_view.LvglView()
v._last = 1000
del ticks[:], runs[:]
v.poll(1002)
check(ticks == [] and runs == [], "poll(): LVGL is not run more often than every few ms")
v.poll(1010)
check(ticks == [10] and runs == [1], "poll(): LVGL is told how much time passed, then its tasks run")
v.refresh()
check(len(runs) == 2, "refresh(): draws now")
v.post(I.MENU)
v.post(I.PICK, 3)
check(v.events == [(I.MENU, None), (I.PICK, 3)], "post(): touches wait in events for the HUD")
finish()

"""Intents: what the BOOT button's gestures mean on each screen, the mute gesture, and every transition of the HUD from an
intent, including the touch-style ones (PICK, BACK, SOUND anywhere) that the one-button device cannot produce."""
import os
import tempfile
import time

from common import check, finish, patch_time

patch_time()
import machine
from boards import ws18_amoled as board
from helpers import config, log
from ui import boot as bootscr
from ui import inputs
from ui import intents as I
from ui import screens as pixel_screens
from ui import states as St
import ui.hud as ui

log.enabled = False
config.STATE = os.path.join(tempfile.mkdtemp(), "state.json")           # never touch a real /state.json

# ---------------------------------------------------------------- the BOOT button's gestures
print("-- the BOOT button: gesture -> intent")
T = inputs.button_intent
check(T("short", St.OFF, True) == I.WAKE and T("long", St.OFF, True) == I.MENU and T("long", St.OFF, False) == I.WAKE
      and T("short", St.BOOT, True) == I.WAKE and T("long", St.NOTE, True) == I.MENU,
      "dark / start-up / note: a tap wakes, a hold opens the menu (parent unit only)")
check(T("short", St.STATUS, True) == I.KEEP and T("long", St.STATUS, True) == I.MENU and T("long", St.STATUS, False) == I.SLEEP,
      "status: a tap keeps it, a hold opens the menu (parent) or puts it out (child)")
check(T("short", St.ALARM, True) == I.DISMISS and T("long", St.ALARM, True) == I.DISMISS
      and T("short", St.LINKLOST, True) == I.ACK and T("long", St.LINKLOST, True) == I.ACK, "bell and no-link screens: any gesture dismisses / acknowledges")
check(T("short", St.MENU, True) == I.NEXT and T("long", St.MENU, True) == I.SELECT and T("short", St.ROLE, True) == I.NEXT
      and T("long", St.ROLE, True) == I.SELECT, "menu and role list: tap = next, hold = select")
check(T("short", St.TEST, True) == I.BACK and T("long", St.PREVIEW, True) == I.BACK and T("short", 99, True) is None,
      "live test and preview: back; a screen it does not know: nothing")

print("-- the mute gesture")
g = inputs.ButtonGestures(1000)
t = 5000
check([g.intent("short", t + k * 300, St.STATUS, True) for k in range(3)] == [I.KEEP, I.KEEP, I.SOUND],
      "3 quick taps on the parent unit are SOUND")
check([g.intent("short", t + 5000 + k * 300, St.STATUS, True) for k in range(3)] == [I.KEEP, I.KEEP, I.SOUND],
      "... and the next 3 are SOUND again (the count starts over)")
check(I.SOUND not in [g.intent("short", t + 20000 + k * 1500, St.STATUS, True) for k in range(3)], "slow taps are not")
check(I.SOUND not in [g.intent(ev, t + 30000 + k * 100, St.STATUS, True) for k, ev in enumerate(("short", "long", "short", "short"))],
      "a hold in between breaks the sequence")
check([g.intent("short", t + 40000 + k * 100, St.MENU, True) for k in range(3)] == [I.NEXT] * 3, "taps in the menu are NEXT, never SOUND")
check(I.SOUND not in [inputs.ButtonGestures(1000).intent("short", t + k * 100, St.STATUS, False) for k in range(3)],
      "the child unit has no such gesture")
child = inputs.ButtonGestures(1000)
check(I.SOUND not in [child.intent("short", t + k * 100, St.STATUS, False) for k in range(5)], "... however many taps")

# ---------------------------------------------------------------- the transitions
print("-- the transitions, from intents")


def fresh(role="parent"):
    c = config.load("/nonexistent")
    d, gx = bootscr.open_screen(c, board.i2c())
    return ui.Hud(c, role, board.i2c(), (d, gx))


t = 1000
h = fresh()
check(h.apply(I.WAKE, t) is True and h.state == ui.STATUS, "WAKE lights the status screen")
check(h.apply(I.MENU, t) is True and h.state == ui.MENU and h.idx == 0, "MENU opens the menu")
check(h.apply(I.PICK, t, ui.MENU_ITEMS.index("EXIT")) is True and h.state == ui.OFF, "PICK of EXIT leaves the menu: dark")
h.state = ui.MENU
h.idx = 0
check(h.apply(I.PICK, t, 99) is False and h.apply(I.PICK, t, "x") is False and h.state == ui.MENU, "PICK of an item that is not there is ignored")
check(h.apply(I.NEXT, t) is True and h.idx == 1 and h.apply(I.BACK, t) is True and h.state == ui.OFF,
      "NEXT steps the cursor; BACK from the menu goes dark")

h = fresh()
h.apply(I.WAKE, t)
check(h.apply(I.KEEP, t + 500) is True and h.state == ui.STATUS, "KEEP stays on the status screen")
check(fresh("child").apply(I.MENU, t) is False, "the child unit has no menu: MENU is ignored")
c_h = fresh("child")
c_h.apply(I.WAKE, t)
check(c_h.apply(I.SLEEP, t) is True and c_h.state == ui.OFF, "SLEEP puts the child unit's status screen out")

h = fresh()
check(h.sound_off is False and h.apply(I.SOUND, t) is True and h.sound_off is True and h.state == ui.NOTE,
      "SOUND switches the sound off and says so")
check(h.apply(I.SOUND, t) is True and h.sound_off is False, "... and on again")
check(fresh("child").apply(I.SOUND, t) is False, "the child unit has no sound switch")

h = fresh()
h.state, h.alert_active = ui.ALARM, True
check(h.apply(I.DISMISS, t) is True and h.state == ui.OFF and h.alert_dismissed(), "DISMISS on the bell screen: dark, and the voice is stopped")
h = fresh()
h.state, h.link_ok = ui.LINKLOST, False
h._on_input(I.ACK, t)
check(h.state == ui.OFF and h.acked, "ACK on the no-link screen: dark, and the beeps are silenced")

h = fresh()
h.state, h.link_ok, h.acked = ui.OFF, False, False
h._on_input(I.WAKE, t)
check(h.acked is True, "any input while the link is down silences the beeps, whatever device it came from")
h.state = ui.OFF
check(h.apply(I.DISMISS, t) is False and h.apply(I.ACK, t) is False and h.apply(I.SELECT, t) is False and h.state == ui.OFF,
      "intents that mean nothing on this screen are ignored")

h = fresh()
h.state, h.test = ui.TEST, {"x": 1}
check(h.apply(I.BACK, t) is True and h.state == ui.MENU and h.test is None, "BACK from the live test: the menu")
h.state = ui.PREVIEW
check(h.apply(I.BACK, t) is True and h.state == ui.OFF, "BACK from the alarm preview: dark")

print("-- the role switch, with PICK")
saved = []
_save = config.save_role
config.save_role = lambda role, path=None: (saved.append(role), (True, "ok"))[1]
try:
    h = fresh()
    h.state = ui.MENU
    h.apply(I.PICK, t, ui.MENU_ITEMS.index("ROLE"))
    check(h.state == ui.ROLE and h.switch.state == "pick", "PICK of ROLE opens the role list")
    h.apply(I.PICK, t, 0)
    check(h.switch.state == "confirm" and h.switch.target == "child", "PICK of CHILD asks for the confirmation")
    h.apply(I.NEXT, t)
    check(h.switch.state == "pick" and not saved, "NEXT at the confirmation is NO: back to the list, nothing written")
    h.apply(I.BACK, t)
    check(h.state == ui.MENU and h.switch is None, "BACK from the role list: the menu")
    h.state = ui.MENU
    h.apply(I.PICK, t, ui.MENU_ITEMS.index("ROLE"))
    h.apply(I.PICK, t, 2)
    machine.RESETS.clear()
    h.apply(I.SELECT, t)
    check(saved == ["play"] and len(machine.RESETS) == 1, "SELECT at the confirmation is YES: the role is written and the board restarts")
finally:
    config.save_role = _save

# ---------------------------------------------------------------- a touch view
print("-- a view that brings its own screens and events")


class FakeView:
    """What ui/lvgl_view.py will be: it has its own screens module, events collected from touch, and a poll() to call."""
    def __init__(self):
        self.screens = object()
        self.events = []
        self.polls = []
        self.refreshes = 0
        self.dark_calls = 0

    def poll(self, now):
        self.polls.append(now)

    def refresh(self):
        self.refreshes += 1

    def dark(self):
        self.dark_calls += 1


h = fresh()
view = FakeView()
h.gfx = view
h._draw = lambda now: None
check(h._screens() is view.screens, "the HUD draws with the screens module the view brings")
check(fresh()._screens() is pixel_screens, "a view without one (the pixel Gfx) draws with ui/screens.py")
h.state = ui.STATUS
view.events.append((I.MENU, None))
h.tick(t)
check(h.state == ui.MENU and view.events == [] and view.polls == [t], "tick(): the view is polled and its touch events are applied")
view.events.append((I.PICK, ui.MENU_ITEMS.index("EXIT")))
h.tick(t + 10)
check(h.state == ui.OFF, "a PICK event from the view")
h.link_ok = False
h.acked = False
view.events.append((I.WAKE, None))
h.tick(t + 20)
check(h.state == ui.STATUS and h.acked, "a touch while the link is down also silences the beeps")

h2 = fresh()
v2 = FakeView()
h2.gfx = v2
h2._present(lambda g: None, 50)
check(v2.refreshes == 1, "a view that draws on demand is refreshed before the backlight shows the screen")
h2.state = ui.OFF
h2._draw(t)
check(v2.dark_calls == 1, "going dark puts up the view's wake-only screen")
config.state_save("sound_off", False)
finish()

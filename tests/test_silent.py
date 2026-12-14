"""A unit without sound (boards/<board>/__init__.py: HAS_SOUND = False): the HUD treats it as muted for good, the sound options are
greyed out, and the parent runs its real loop, with a real child over UDP, making no sound at all (about 12 s)."""
import os
import tempfile
import time
import types

from common import check, finish, patch_time

patch_time(real=True)
import machine
import boards
import ui.hud as ui
from boards import ws18_amoled as board
from app import child, parent
from helpers import config, log
from helpers.silentaudio import SilentAudio
from net.link import Net
from sim import Capture, ChildAudio, run_pair
from ui import intents as I

log.enabled = False
config.STATE = os.path.join(tempfile.mkdtemp(), "state.json")        # never touch a real /state.json

# ---------------------------------------------------------------- the stand-in audio
a = SilentAudio()
a.start(), a.open_tx(), a.open_rx(), a.set_pa(True), a.write_silence(), a.write_payload(b"\0" * 640, 2.0), a.close()
check(a.beep() is None and a.beep(n=1) is None and a.beep(abort=lambda: True) is None, "the silent audio accepts every call the roles make, and makes no sound")
a.set_level(3)
check(a.level == 3 and a.has_sound is False, "it keeps the volume level (the menu code reads and writes it) and says it has no sound")

# ---------------------------------------------------------------- the HUD on a board without sound
real_has = getattr(board, "HAS_SOUND", None)


def silent_board(on):
    if on:
        board.HAS_SOUND = False
    elif real_has is None:
        del board.HAS_SOUND
    else:
        board.HAS_SOUND = real_has


def fresh(role="parent"):
    c = config.load("/nonexistent")
    from ui import boot as bootscr
    d, g = bootscr.open_screen(c, board.i2c())
    return ui.Hud(c, role, board.i2c(), (d, g))


loud = fresh()
check(loud.has_sound and not loud.sound_muted() and not loud.muted(0) and loud._disabled_items() == (),
      "a board with sound: nothing changes (it has no HAS_SOUND at all, which means True)")
silent_board(True)
try:
    h = fresh()
    check(not h.has_sound and h.sound_muted() and h.muted(0) and h.sound_off is False,
          "no sound: the unit is muted for good (the voice is never opened, the no-link beeps never sound), and this is not the by-hand mute")
    check(h.apply(I.SOUND, 0) is False and h.sound_off is False, "the SOUND intent (the 3-tap gesture, the SOUND button) does nothing")
    check(h._disabled_items() == ("VOLUME",), "VOLUME is the sound option that does nothing without a speaker")
    t = 1000
    h.state = ui.MENU
    h.idx = ui.MENU_ITEMS.index("TEST ALARM")
    check(h.apply(I.NEXT, t) and ui.MENU_ITEMS[h.idx] == "MIC", "the menu cursor skips VOLUME (%s)" % ui.MENU_ITEMS[h.idx])
    h.idx = ui.MENU_ITEMS.index("VOLUME")
    check(h.apply(I.SELECT, t) is False and h.state == ui.MENU, "selecting VOLUME (it is greyed out) does nothing")
    check(h.apply(I.PICK, t, ui.MENU_ITEMS.index("VOLUME")) is False and h.state == ui.MENU and h.idx == ui.MENU_ITEMS.index("VOLUME"),
          "a touch on VOLUME is ignored too")
    check(h.apply(I.PICK, t, ui.MENU_ITEMS.index("TEST ALARM")) and h.state == ui.PREVIEW, "TEST ALARM still previews the bell screen")
    h.state, h.test = ui.MENU, None
    check(h.apply(I.PICK, t, ui.MENU_ITEMS.index("TEST LIVE")) and h.state == ui.TEST, "TEST LIVE stays: it tests the child's microphone and the link, on the level bar")

    # what the screens are told
    calls = {}

    class Screens:
        AMBER, GREEN = 1, 2

        @staticmethod
        def draw_status(g, *a):
            calls["status"] = a

        @staticmethod
        def draw_menu(g, items, idx, title="MENU", disabled=()):
            calls["menu"] = (list(items), idx, title, list(disabled))

    class View:
        screens = Screens
        events = []

    h.gfx = View()
    h._present = lambda draw, brightness: draw(h.gfx)
    h.state = ui.STATUS
    h._draw(0)
    check(calls["status"][-1] is False and calls["status"][-2] is False,
          "the status screen is told: no sound (and it is not the by-hand 'sound off': %s)" % (calls["status"][-2:],))
    h.state, h.idx = ui.MENU, 0
    h._draw(0)
    items, idx, title, disabled = calls["menu"]
    check(items[ui.MENU_ITEMS.index("VOLUME")] == "VOLUME -" and disabled == [ui.MENU_ITEMS.index("VOLUME")],
          "the menu is told which item to grey out, and VOLUME shows no level (%s)" % items[2])
finally:
    silent_board(False)
h = fresh()
check(h.has_sound and h.apply(I.SOUND, 0) is True, "with sound again, the SOUND intent toggles it: the capability is read when the HUD is built")
config.state_save("sound_off", False)

# ---------------------------------------------------------------- the real thing: a child and a silent parent over UDP
machine.BUTTON["fn"] = lambda: 1
T0 = time.monotonic()
NAMES = {0: "OFF", 1: "STATUS", 2: "ALARM", 3: "LINKLOST", 4: "MENU", 5: "TEST", 6: "PREVIEW"}
states = []
orig_go = ui.Hud._go


def go(self, state, nw, hold):
    if self.role == "parent":
        states.append(NAMES[state])
    return orig_go(self, state, nw, hold)


ui.Hud._go = go


def cfgfor(port):
    c = config.load("/nonexistent")
    c["port"] = port
    c["parent"]["alarm_period_ms"] = 2000
    c["parent"]["link_timeout_ms"] = 2500
    c["ui"].update(alert_hold_s=1, status_s=6)
    return c


class Spy(SilentAudio):
    """The silent audio, counting what the parent asked of it."""

    def __init__(self):
        self.calls = []

    def beep(self, n=3, abort=None, **kw):
        self.calls.append("beep")

    def open_tx(self):
        self.calls.append("open_tx")

    def write_payload(self, payload, gain=None):
        self.calls.append("write_payload")


mc, sc = cfgfor(47490), cfgfor(47500)
mnet, snet = Net(mc, "child"), Net(sc, "parent")
mnet.start(wifi=False)
snet.start(wifi=False)
snet.child_addr = ("127.0.0.1", 47490)
mhud = ui.Hud(mc, "child", board.i2c())                  # the child unit is a board WITH sound
silent_board(True)
try:
    shud = ui.Hud(sc, "parent", board.i2c())             # the parent unit is the board without
finally:
    silent_board(False)
maudio, spy = ChildAudio([(2.0, 3.0, -55.0, 45)], 6.0), Spy()
with Capture() as cap:
    run_pair(child, parent, mc, sc, maudio, spy, mhud, shud, mnet, snet, 12)
ui.Hud._go = orig_go

seq = [s for i, s in enumerate(states) if i == 0 or s != states[i - 1]]
check(seq[:3] == ["STATUS", "ALARM", "OFF"] and "LINKLOST" in seq, "the silent parent still shows its screens in order: %s" % seq)
check(cap.has("[parent] link up") and cap.has("[parent] playing") and cap.has("[parent] LINK LOST"),
      "it finds the child, takes the alert's stream and notices the link loss")
check("write_payload" not in spy.calls and "open_tx" not in spy.calls, "the voice never reaches the audio object: no speaker is opened, no frame is played (%s)" % sorted(set(spy.calls)))
check(spy.calls.count("beep") == 0, "the no-link alarm makes no beep (%d): the flashing cross is the alarm" % spy.calls.count("beep"))

# ---------------------------------------------------------------- TEST LIVE on a screen that is slow to draw
# The LVGL screen takes 100+ ms to redraw the test screen, four times a second. A parent with no speaker used to take one frame per
# 20 ms pass and so, with the draws in between, fell behind, overflowed its queue and counted too few packets: "NO AUDIO" although
# the level bar moved with the voice. Here the redraw is slowed to 150 ms and the child streams a 6 s test over real UDP.
seen = {}
orig_draw = ui.Hud._draw


def slow_draw(self, now):
    if self.role == "parent" and self.state == ui.TEST:
        time.sleep(0.15)
        t = self.test
        if t is not None and t["result"] is not None:
            seen["result"], seen["pkts"] = t["result"], t["pkts"]
    return orig_draw(self, now)


ui.Hud._draw = slow_draw
mc2, sc2 = cfgfor(47510), cfgfor(47520)
sc2["ui"]["test_s"] = 6
mnet2, snet2 = Net(mc2, "child"), Net(sc2, "parent")
mnet2.start(wifi=False)
snet2.start(wifi=False)
snet2.child_addr = ("127.0.0.1", 47510)
mhud2 = ui.Hud(mc2, "child", board.i2c())
silent_board(True)
try:
    shud2 = ui.Hud(sc2, "parent", board.i2c())
finally:
    silent_board(False)
shud2.gfx.events = []                                  # what a touch screen's view has: touches arrive as (intent, argument)


def touches():
    time.sleep(1.8)
    shud2.gfx.events.append((I.MENU, None))
    time.sleep(0.6)
    shud2.gfx.events.append((I.PICK, ui.MENU_ITEMS.index("TEST LIVE")))


with Capture() as cap2:
    run_pair(child, parent, mc2, sc2, ChildAudio([], 11.0), Spy(), mhud2, shud2, mnet2, snet2, 12, extra=(touches,))
ui.Hud._draw = orig_draw
need = 6 * 50 * 0.5
check(cap2.has("live test for 6 s") and cap2.has("playing LIVE TEST"), "the live test starts from a touch on the menu and the child's audio comes back")
check(seen.get("result") is True and seen.get("pkts", 0) >= need,
      "a slow screen does not starve the live test: it counts %s packets (it needs %d) and passes (%s)" % (seen.get("pkts"), need, seen.get("result")))
finish()

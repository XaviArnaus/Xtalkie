# ui/inputs.py -- input devices: they turn their own gestures into intents (ui/intents.py). No state of the HUD is
# changed here, and no hardware is touched: the HUD reads the BOOT pin (ui/menu.py Button) and asks this module what a
# tap or a hold means on the screen that is up.
#
# The BOOT button is a one-button device, so what a gesture means depends on the screen:
#     dark / start-up / note   tap: WAKE        hold: MENU (parent unit) or WAKE (child unit)
#     status                   tap: KEEP        hold: MENU (parent unit) or SLEEP (child unit)
#     bell                     any: DISMISS     no-link screen: any: ACK
#     menu / role list         tap: NEXT        hold: SELECT          (at the role confirmation: tap = NO, hold = YES)
#     live test / preview      any: BACK
# and three quick taps on the parent unit (outside the menus) are SOUND: it switches the sound off or on.
from ui import intents as I
from ui import states as St

MUTE_TAPS = 3                                     # this many quick BOOT taps on the parent unit switch its sound off / on


def button_intent(ev, state, is_parent):
    """The intent of one BOOT gesture ("short" = tap, "long" = hold) on the screen `state`; None: it means nothing there."""
    if state in (St.OFF, St.BOOT, St.NOTE):
        return I.MENU if (ev == "long" and is_parent) else I.WAKE
    if state == St.STATUS:
        if ev == "long":
            return I.MENU if is_parent else I.SLEEP
        return I.KEEP
    if state == St.ALARM:
        return I.DISMISS
    if state == St.LINKLOST:
        return I.ACK
    if state in (St.MENU, St.ROLE):
        return I.NEXT if ev == "short" else I.SELECT
    if state in (St.TEST, St.PREVIEW):
        return I.BACK
    return None


class ButtonGestures:
    """The BOOT button's gestures as intents, including the three-quick-taps mute gesture."""

    def __init__(self, gap_ms, count=MUTE_TAPS):
        self.gap_ms = gap_ms
        self.count = count
        self.n = 0                                # quick taps so far
        self.t = 0                                # when the last one was

    def reset(self):
        self.n = 0

    def intent(self, ev, now, state, is_parent):
        import time
        if is_parent and state not in (St.MENU, St.TEST, St.ROLE) and ev == "short":
            if self.n and time.ticks_diff(now, self.t) <= self.gap_ms:
                self.n += 1
            else:
                self.n = 1
            self.t = now
            if self.n >= self.count:              # quick taps: sound off / on (voice and beeps)
                self.n = 0
                return I.SOUND
        else:
            self.n = 0                            # a hold, or any other screen, breaks the sequence
        return button_intent(ev, state, is_parent)

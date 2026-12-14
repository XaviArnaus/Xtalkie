# helpers/silentaudio.py -- the audio object of a board that has no sound (boards/<board>/__init__.py: HAS_SOUND = False).
#
# The parent unit's code talks to its audio object in a few places (open / close the speaker, play a frame, beep, the volume level).
# On a unit without a speaker those calls must simply do nothing, so the same code runs unchanged: this class accepts them all and
# makes no sound. The HUD knows the unit is silent too (hud.sound_muted() is True), so the voice is never even opened: the alert
# is the bell screen, the no-link alarm is the flashing cross. Roles that need a microphone (child, loopback, play) cannot run
# on such a board: main.py says so instead of starting them.


class SilentAudio:
    has_sound = False
    level = 1                                   # the volume level (1..5): there is nothing to turn up

    def start(self):
        pass

    def close(self):
        pass

    def open_tx(self):
        pass

    def open_rx(self):
        pass

    def set_pa(self, on):
        pass

    def set_level(self, n):
        self.level = n

    def write_silence(self):
        pass

    def write_payload(self, payload, gain=None):
        pass

    def beep(self, n=3, abort=None, **kw):
        return None

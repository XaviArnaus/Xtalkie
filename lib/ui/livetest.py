# ui/livetest.py -- what the live test screen says, decided in ONE place, so that the AMOLED's pixel screen (ui/screens.py) and the 2.8B's
# LVGL screen (ui/lvgl_screens.py) say the same thing. No drawing here.
#
# peak   the loudest frame so far, in dB on the child's scale (-99 = nothing heard yet)
# thr    the level at which the child unit would raise an alert (its room floor + the threshold of its MIC level); None until known
# result None while the test runs; then True (enough packets arrived) or False (too few)

VERDICT = {"ok": "AUDIO OK", "quiet": "TOO QUIET", "none": "NO AUDIO"}


def db_text(level):
    """A level as text: "-48 dB", or "-- dB" while nothing has been heard."""
    return "-- dB" if level is None or level <= -90 else "%d dB" % round(level)


def target_text(thr):
    return "TARGET %d dB" % round(thr)


def reached(peak, thr):
    """The loudest level so far is at or above the target (False when either is not known)."""
    return thr is not None and peak is not None and peak >= thr


def outcome(result, peak, thr):
    """How a finished test is shown: "none" (too few packets: the link, not the microphone), "quiet" (packets arrived but the peak stayed
    below the target), "ok" (packets arrived and the target was reached, or no target is known to compare with)."""
    if not result:
        return "none"
    if thr is not None and not reached(peak, thr):
        return "quiet"
    return "ok"

"""The live test screen on the AMOLED's pixel drawing, and the decisions it shares with the touch screen (ui/livetest.py)."""
from common import check, finish, patch_time

patch_time()
from ui import livetest as L
from ui import screens as S
from ui.gfx import AMBER, GRAY, GREEN, RED, WHITE

print("-- what the live test says (ui/livetest.py)")
check(L.db_text(-47.6) == "-48 dB" and L.db_text(-0.2) == "0 dB", "a level is shown as a whole number of dB")
check(L.db_text(-99.0) == "-- dB" and L.db_text(None) == "-- dB", "nothing heard yet is '-- dB'")
check(L.target_text(-63.7) == "TARGET -64 dB", "the target is shown as a whole number")
check(L.reached(-50.0, -64.0) and L.reached(-64.0, -64.0), "the peak reaches the target when it is at or above it")
check(not L.reached(-70.0, -64.0) and not L.reached(None, -64.0) and not L.reached(-50.0, None), "below it, or with something unknown, it has not")
table = [
    ((True, -48.0, -64.0), "ok"),       # packets arrived, loud enough
    ((True, -70.0, -64.0), "quiet"),    # packets arrived, not loud enough
    ((True, -99.0, -64.0), "quiet"),    # nothing heard at all
    ((True, -60.0, None), "ok"),        # no target known: the packets decide
    ((False, -48.0, -64.0), "none"),    # too few packets, whatever the level
    ((False, -99.0, None), "none"),
]
for (res, peak, thr), want in table:
    check(L.outcome(res, peak, thr) == want, "outcome(result=%s, peak=%s, target=%s) is %s" % (res, peak, thr, want))
check([L.VERDICT[k] for k in ("ok", "quiet", "none")] == ["AUDIO OK", "TOO QUIET", "NO AUDIO"], "the three verdicts")

print("-- the pixel screen")


class G:
    """Records what is drawn."""
    def __init__(self):
        self.texts, self.shapes = [], []

    def clear(self, c): pass
    def text_c(self, s, y, scale, rgb): self.texts.append((s, y, scale, rgb))
    def text(self, *a): pass
    def circle(self, x, y, r, rgb): self.shapes.append(("circle", rgb))
    def check(self, *a): self.shapes.append(("check",))
    def cross(self, *a): self.shapes.append(("cross",))
    def rect(self, x, y, w, h, rgb): self.shapes.append(("rect", w, h, rgb))

    def color_of(self, text):
        return [t[3] for t in self.texts if t[0] == text]


def draw(*args):
    g = G()
    S.draw_test(g, *args)
    return g


g = draw(7, 120, -50.0, None, -48.0, -64.0)
check(g.color_of("-48 dB") == [GREEN], "running: the peak is GREEN once it is above the target")
check(g.color_of("TARGET -64 dB") == [GRAY] and g.color_of("7 S") == [WHITE] and g.color_of("PEAK") == [GRAY], "... with the target, the time left and the word PEAK")
check(not g.shapes, "... and no bar (nothing is drawn but text)")
check(draw(7, 120, -50.0, None, -70.0, -64.0).color_of("-70 dB") == [AMBER], "running: YELLOW while the peak is below the target")
g = draw(9, 0, -99.0, None, -99.0, None)
check(g.color_of("-- dB") == [AMBER] and not any(t[0].startswith("TARGET") for t in g.texts), "nothing heard yet: '-- dB' in yellow, and no target line when none is known")
check(draw(9, 0, -99.0, None).color_of("-- dB") == [AMBER], "the old calls without peak and target still draw")

g = draw(0, 300, -50.0, True, -48.0, -64.0)
check(g.color_of("AUDIO OK") == [GREEN] and ("circle", GREEN) in g.shapes and ("check",) in g.shapes and g.color_of("PEAK -48 dB") == [GREEN],
      "result, packets arrived and the target reached: AUDIO OK, green ring with a check")
g = draw(0, 300, -50.0, True, -70.0, -64.0)
check(g.color_of("TOO QUIET") == [AMBER] and ("circle", AMBER) in g.shapes and ("rect", 80, 12, WHITE) in g.shapes and ("check",) not in g.shapes
      and ("cross",) not in g.shapes and g.color_of("PEAK -70 dB") == [AMBER] and g.color_of("TARGET -64 dB") == [GRAY],
      "result, packets arrived but the peak under the target: TOO QUIET, amber ring with a dash, the numbers shown")
g = draw(0, 80, -50.0, False, -48.0, -64.0)
check(g.color_of("NO AUDIO") == [RED] and ("circle", RED) in g.shapes and ("cross",) in g.shapes, "result, too few packets: NO AUDIO, red ring with a cross")
g = draw(0, 300, -50.0, True, -60.0, None)
check(g.color_of("AUDIO OK") == [GREEN] and g.color_of("PEAK -60 dB") == [GRAY] and not any(t[0].startswith("TARGET") for t in g.texts),
      "result with no target known: AUDIO OK on the packets alone, the peak in gray, no target line")

# everything has to fit the 368 x 448 panel (a character is 6 dots wide and 7 high at scale 1)
cases = [(7, 120, -50.0, None, -48.0, -64.0), (10, 0, -99.0, None, -99.0, None), (3, 300, -50.0, None, -100.0, -100.0)]
cases += [(0, 300, -50.0, res, -48.0, thr) for res in (True, False) for thr in (-64.0, None)] + [(0, 300, -50.0, True, -70.0, -64.0)]
bad = []
for args in cases:
    for s, y, scale, _ in draw(*args).texts:
        if len(s) * 6 * scale > 368 or y + 7 * scale > 448:
            bad.append("%r at y=%d, scale %d" % (s, y, scale))
check(not bad, "every text fits the panel %s" % (bad or ""))
finish()

"""Does the firmware have the Montserrat fonts the LVGL screens use? Needs no screen: it only looks at what the firmware offers.

    bin/xtalkie run font_check

The screens (ui/lvgl_screens.py) use the sizes in FONT_SIZES. A size without a font is drawn by scaling a smaller one: slow
(25 to 55 ms per label, against about 3 ms) and blurry. Run this after flashing a firmware built with firmware/build-ws28b.sh."""
import sys

if "/lib" in sys.path:
    sys.path.remove("/lib")
sys.path.insert(0, "/lib")          # our libraries first

import lvgl as lv  # NOQA  (imported first: the firmware's lvgl, before our ui modules look at it)

from ui import lvgl_fonts as F
from ui import lvgl_screens as S

have = F.sizes()
missing = [s for s in S.FONT_SIZES if s not in have]
print("Montserrat sizes in this firmware:", " ".join(str(s) for s in have))
print("the screens use:                  ", " ".join(str(s) for s in S.FONT_SIZES))
if missing:
    print("MISSING:", " ".join(str(s) for s in missing), "-> those texts are scaled (slow, blurry): rebuild with firmware/build-ws28b.sh")
else:
    print("OK: every text size the screens use has a real font")

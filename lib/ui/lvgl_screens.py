# ui/lvgl_screens.py -- the screens of the monitor for an LVGL screen (480 x 640, portrait), with touch.
#
# The same functions, with the same arguments, as ui/screens.py (the 368 x 448 pixel-drawn set of the AMOLED boards): the HUD
# picks the set from the view (gfx.screens) and calls these without knowing which one it is. Each draw_* builds a new LVGL
# screen with g.new_screen(), fills it, and shows it with g.load(). What a touch means is posted as an intent
# (ui/intents.py) with g.post(): the HUD applies it.
#
# TEXT SIZES: the screens use only the named sizes below, because a text in a size the firmware has a font for costs ~3 ms to
# draw, and a scaled one 25 to 55 ms EACH (measured with tools/lcd_ui_bench.py). The firmware must be built with exactly these
# Montserrat fonts (README, "the lvgl_micropython firmware"); with fewer, ui/lvgl_fonts.py scales the nearest one (slow, blurry).
import lvgl as lv

from ui import intents as I
from ui import lvgl_fonts as F

W, H = 480, 640
BLACK, WHITE, RED, GREEN = 0x000000, 0xFFFFFF, 0xE02020, 0x1EA050
AMBER, ORANGE, GRAY, DGRAY, CYAN = 0xFFB000, 0xFF7000, 0x909090, 0x303030, 0x00AAFF
OFF_BG, OFF_FG = 0x1A1A1A, 0x5A5A5A                # a greyed-out control: dark, dim text

# the sizes of text (pixels): each needs the font lv_font_montserrat_<size> in the firmware (12 and 14 are not used here)
SZ_SMALL, SZ_BODY, SZ_LABEL, SZ_BUTTON, SZ_TITLE, SZ_BIG, SZ_HERO = 16, 20, 24, 28, 32, 40, 48
FONT_SIZES = (SZ_SMALL, SZ_BODY, SZ_LABEL, SZ_BUTTON, SZ_TITLE, SZ_BIG, SZ_HERO)

ROLE_NAMES = {"child": "CHILD ROOM", "parent": "PARENT UNIT", "play": "PLAY MODE", "loopback": "LOOPBACK TEST"}
_NO_ANIM = 0                                  # LVGL's "animation off" flag for set_value(): this build has no lv.ANIM enum


# ---------------------------------------------------------------- building blocks
def _no_scroll(obj):
    try:
        obj.remove_flag(lv.obj.FLAG.SCROLLABLE)
    except AttributeError:
        obj.clear_flag(lv.obj.FLAG.SCROLLABLE)


def _box(parent, w, h, bg, radius=0):
    """A plain rectangle (no border, no scrolling)."""
    o = lv.obj(parent)
    o.set_size(w, h)
    o.set_style_bg_color(lv.color_hex(bg), 0)
    o.set_style_bg_opa(255, 0)
    o.set_style_radius(radius, 0)
    o.set_style_border_width(0, 0)
    o.set_style_pad_all(0, 0)
    _no_scroll(o)
    return o


def _tap_anywhere(g, scr, intent, arg=None):
    """The whole screen is one big button."""
    scr.add_flag(lv.obj.FLAG.CLICKABLE)
    scr.add_event_cb(lambda e: g.post(intent, arg), lv.EVENT.CLICKED, None)


def _shape(parent, w, h, color, radius, x, y, angle10=0):
    """A rounded rectangle w x h centred at (x, y) from the centre of `parent`, turned by angle10 tenths of a degree."""
    o = _box(parent, w, h, color, radius)
    o.align(lv.ALIGN.CENTER, x, y)
    if angle10:
        o.set_style_transform_pivot_x(w // 2, 0)
        o.set_style_transform_pivot_y(h // 2, 0)
        try:
            o.set_style_transform_rotation(angle10, 0)       # LVGL 9
        except AttributeError:
            o.set_style_transform_angle(angle10, 0)          # LVGL 8
    return o


def _icon(parent, kind, d, color):
    """An icon d pixels wide and high, drawn from shapes (crisp at any size, unlike a scaled symbol font): "check", "cross"
    or "bell". Returns its (transparent) container: align it where it belongs."""
    box = _box(parent, d, d, BLACK)
    box.set_style_bg_opa(0, 0)
    t = max(4, d // 9)                                        # stroke thickness
    if kind == "cross":
        _shape(box, int(d * 0.82), t, color, t // 2, 0, 0, 450)
        _shape(box, int(d * 0.82), t, color, t // 2, 0, 0, -450)
    elif kind == "check":
        _shape(box, int(d * 0.36), t, color, t // 2, int(-d * 0.18), int(d * 0.06), 450)
        _shape(box, int(d * 0.66), t, color, t // 2, int(d * 0.12), int(-d * 0.06), -450)
    elif kind == "bell":
        _shape(box, int(d * 0.10), int(d * 0.10), color, d, 0, int(-d * 0.44))                 # the knob on top
        _shape(box, int(d * 0.54), int(d * 0.54), color, d, 0, int(-d * 0.18))                  # the dome
        _shape(box, int(d * 0.54), int(d * 0.36), color, 0, 0, int(d * 0.04))                   # the body
        _shape(box, int(d * 0.88), int(d * 0.13), color, int(d * 0.06), 0, int(d * 0.22))       # the flared rim
        _shape(box, int(d * 0.17), int(d * 0.17), color, d, 0, int(d * 0.36))                   # the clapper
    return box


def _no_click(obj):
    try:
        obj.remove_flag(lv.obj.FLAG.CLICKABLE)
    except AttributeError:
        obj.clear_flag(lv.obj.FLAG.CLICKABLE)


def _button(g, parent, text, size, bg, fg, w, h, align, x, y, intent, arg=None, enabled=True):
    """A touch button. enabled=False: greyed out, it does nothing and does not react to a touch (a sound option on a unit without sound)."""
    b = lv.button(parent)
    b.set_size(w, h)
    b.align(align, x, y)
    if not enabled:
        bg, fg = OFF_BG, OFF_FG
    b.set_style_bg_color(lv.color_hex(bg), 0)
    b.set_style_radius(16, 0)
    b.set_style_shadow_width(0, 0)
    F.text(b, text, size, fg, 0, 0, lv.ALIGN.CENTER)
    if enabled:
        b.add_event_cb(lambda e: g.post(intent, arg), lv.EVENT.CLICKED, None)
    else:
        _no_click(b)
    return b


def _battery_row(parent, name, info, y):
    pct, charging = info
    F.text(parent, name, SZ_BODY, WHITE, y, 24, lv.ALIGN.TOP_LEFT)
    bar = lv.bar(parent)
    bar.set_size(200, 26)
    bar.align(lv.ALIGN.TOP_LEFT, 150, y + 6)
    bar.set_range(0, 100)
    bar.set_value(pct if pct is not None else 0, _NO_ANIM)
    bar.set_style_bg_color(lv.color_hex(DGRAY), 0)
    bar.set_style_bg_color(lv.color_hex(RED if (pct is not None and pct <= 20) else GREEN), lv.PART.INDICATOR)
    if pct is None:
        F.text(parent, "USB" if charging else "--", SZ_LABEL, AMBER if charging else GRAY, y, -24, lv.ALIGN.TOP_RIGHT)
    else:
        F.text(parent, "%d%%" % pct, SZ_LABEL, WHITE, y, -24, lv.ALIGN.TOP_RIGHT)


# ---------------------------------------------------------------- the screens
def draw_status(g, title, link_ok, me, other, other_name, hint, ver=None, warn=None, restart=None, note=None, sound_off=False, sound=True):
    """The idle screen. hint is set on the parent unit (the unit with the menu): it gets the MENU and SOUND buttons.
    sound=False: this unit has no sound at all: the SOUND button is greyed out ("NO SOUND") and does nothing."""
    scr = g.new_screen(BLACK)
    if sound_off and sound:
        band = _box(scr, W, 56, AMBER)
        band.align(lv.ALIGN.TOP_MID, 0, 0)
        F.text(band, "SOUND OFF", SZ_BUTTON, BLACK, 0, 0, lv.ALIGN.CENTER)
    F.text(scr, title, SZ_LABEL, GRAY, 66)
    if ver:
        F.text(scr, ver, SZ_SMALL, GRAY, 104)
    ring = _box(scr, 170, 170, GREEN if link_ok else RED, lv.RADIUS_CIRCLE)
    ring.align(lv.ALIGN.TOP_MID, 0, 140)
    _icon(ring, "check" if link_ok else "cross", 100, WHITE).align(lv.ALIGN.CENTER, 0, 0)
    F.text(scr, "CONNECTED" if link_ok else "NO LINK", SZ_BIG, GREEN if link_ok else RED, 322)
    y = 380
    if restart:
        crashes = restart - 1
        F.text(scr, "%s RESTARTED%s" % (other_name, (" X%d" % crashes) if crashes > 1 else ""), SZ_BODY, AMBER, y)
        y += 26
    if warn:
        F.text(scr, "%s HAS %s" % (other_name, warn), SZ_BODY, AMBER, y)
    _battery_row(scr, "ME", me, 440)
    _battery_row(scr, other_name, other, 488)
    if hint:
        _button(g, scr, "MENU", SZ_BUTTON, DGRAY, WHITE, 210, 70, lv.ALIGN.BOTTOM_LEFT, 24, -10, I.MENU)
        if not sound:
            _button(g, scr, "NO SOUND", SZ_LABEL, DGRAY, WHITE, 210, 70, lv.ALIGN.BOTTOM_RIGHT, -24, -10, I.SOUND, enabled=False)
        elif sound_off:
            _button(g, scr, "SOUND OFF", SZ_LABEL, AMBER, BLACK, 210, 70, lv.ALIGN.BOTTOM_RIGHT, -24, -10, I.SOUND)
        else:
            _button(g, scr, "SOUND ON", SZ_LABEL, DGRAY, GREEN, 210, 70, lv.ALIGN.BOTTOM_RIGHT, -24, -10, I.SOUND)
    elif note:
        F.text(scr, str(note)[:28], SZ_SMALL, GRAY, 600)
    g.load(scr)


def draw_boot(g, version, role, steps, hint=None):
    """Start-up: name, version, role, and the steps. steps = [(label, status)]: None = not yet, "OK" = green,
    "-" = not used in this role (gray), anything else (e.g. "SEARCHING") = amber."""
    scr = g.new_screen(BLACK)
    F.text(scr, "XTALKIE", SZ_HERO, WHITE, 40)
    F.text(scr, version, SZ_BODY, GRAY, 110)
    F.text(scr, ROLE_NAMES.get(role, str(role).upper()), SZ_TITLE, WHITE, 150)
    for i, (label, status) in enumerate(steps):
        y = 240 + i * 60
        F.text(scr, label, SZ_BUTTON, WHITE if status else DGRAY, y, 40, lv.ALIGN.TOP_LEFT)
        if status:
            col = GREEN if status == "OK" else (GRAY if status == "-" else AMBER)
            F.text(scr, status, SZ_BUTTON, col, y, -40, lv.ALIGN.TOP_RIGHT)
    if hint:
        F.text(scr, hint, SZ_BODY, AMBER, 580)
    _tap_anywhere(g, scr, I.WAKE)
    g.load(scr)


def draw_alarm(g, phase):
    """The bell: flashes between red and black. A touch anywhere dismisses it."""
    scr = g.new_screen(RED if phase == 0 else BLACK)
    c = WHITE if phase == 0 else ORANGE
    _icon(scr, "bell", 240, c).align(lv.ALIGN.TOP_MID, 0, 100)
    F.text(scr, "ALERT", SZ_HERO, c, 380)
    F.text(scr, "TAP: DISMISS", SZ_BODY, WHITE if phase == 0 else GRAY, 560)
    _tap_anywhere(g, scr, I.DISMISS)
    g.load(scr)


def draw_linklost(g, phase):
    """No signal from the child unit: flashes. A touch anywhere silences the beeps."""
    scr = g.new_screen(RED if phase == 0 else BLACK)
    c = WHITE if phase == 0 else ORANGE
    _icon(scr, "cross", 220, c).align(lv.ALIGN.TOP_MID, 0, 110)
    F.text(scr, "NO LINK", SZ_HERO, c, 380)
    F.text(scr, "TAP: MUTE", SZ_BODY, WHITE if phase == 0 else GRAY, 560)
    _tap_anywhere(g, scr, I.ACK)
    g.load(scr)


def draw_menu(g, items, idx, title="MENU", disabled=()):
    """A list of big buttons; touching one picks it (the highlighted one is where the button cursor would be).
    disabled = indexes of items that do nothing on this unit (no sound): greyed out, and a touch on them is ignored."""
    scr = g.new_screen(BLACK)
    F.text(scr, title, SZ_BUTTON, GRAY, 14)
    pitch = min(84, (H - 90) // max(1, len(items)))
    box = pitch - 10
    for i, name in enumerate(items):
        sel = i == idx
        _button(g, scr, name, SZ_BUTTON, WHITE if sel else DGRAY, BLACK if sel else WHITE, W - 60, box,
                lv.ALIGN.TOP_MID, 0, 70 + i * pitch, I.PICK, i, enabled=i not in disabled)
    g.load(scr)


def draw_confirm(g, role):
    """Role switch: are you sure?"""
    scr = g.new_screen(BLACK)
    F.text(scr, "SWITCH TO", SZ_BUTTON, GRAY, 70)
    F.text(scr, ROLE_NAMES.get(role, str(role).upper()), SZ_HERO, WHITE, 130)
    F.text(scr, "THE UNIT RESTARTS", SZ_LABEL, AMBER, 230)
    _button(g, scr, "YES", SZ_BIG, GREEN, BLACK, W - 80, 100, lv.ALIGN.TOP_MID, 0, 330, I.SELECT)
    _button(g, scr, "NO", SZ_BIG, DGRAY, WHITE, W - 80, 100, lv.ALIGN.TOP_MID, 0, 460, I.NEXT)
    g.load(scr)


def draw_message(g, title, detail, color):
    scr = g.new_screen(BLACK)
    F.text(scr, title, SZ_HERO, color if color is not None else WHITE, 230)
    if detail:
        F.text(scr, str(detail)[:28], SZ_BODY, GRAY, 320)
    _tap_anywhere(g, scr, I.WAKE)
    g.load(scr)


def _db(level):
    return "-- dB" if level is None or level <= -90 else "%d dB" % round(level)


def draw_test(g, remaining, pkts, level_db, result, peak=None, thr=None):
    """The live test. No bar: it would have to be repainted many times a second and a repaint takes 100+ ms of the program's time here
    (the parent would drop packets of the very stream it is testing). Instead a NUMBER, redrawn about once a second: the loudest level
    so far (it only goes up), YELLOW while it is below the target and GREEN once it is above it, the target being the level at which
    the child unit would raise an alert (its room floor + the threshold of its MIC setting; thr is None until the parent knows it).
    Result: AUDIO OK (packets arrived and the target was reached), TOO QUIET (packets arrived, the peak stayed below the target) or
    NO AUDIO (too few packets: the link, not the microphone)."""
    scr = g.new_screen(BLACK)
    F.text(scr, "LIVE TEST", SZ_TITLE, GRAY, 24)
    reached = thr is not None and peak is not None and peak >= thr
    if result is None:
        F.text(scr, "%d S" % remaining, SZ_HERO, WHITE, 100)
        F.text(scr, "PEAK", SZ_LABEL, GRAY, 220)
        F.text(scr, _db(peak), SZ_HERO, GREEN if reached else AMBER, 260)
        if thr is not None:
            F.text(scr, "TARGET %d dB" % round(thr), SZ_LABEL, GRAY, 340)
        F.text(scr, "PKT %d" % pkts, SZ_BUTTON, GRAY, 450)
        F.text(scr, "TALK NEAR THE CHILD UNIT", SZ_BODY, GRAY, 560)
    else:
        quiet = bool(result) and thr is not None and not reached
        col = RED if not result else (AMBER if quiet else GREEN)
        ring = _box(scr, 190, 190, col, lv.RADIUS_CIRCLE)
        ring.align(lv.ALIGN.TOP_MID, 0, 100)
        if not result:
            _icon(ring, "cross", 110, WHITE).align(lv.ALIGN.CENTER, 0, 0)
        elif quiet:
            _shape(ring, 100, 16, WHITE, 8, 0, 0)                  # a dash: it worked, but not loudly enough
        else:
            _icon(ring, "check", 110, WHITE).align(lv.ALIGN.CENTER, 0, 0)
        F.text(scr, "NO AUDIO" if not result else ("TOO QUIET" if quiet else "AUDIO OK"), SZ_HERO, col, 320)
        F.text(scr, "PEAK %s" % _db(peak), SZ_BUTTON, GREEN if reached else (AMBER if thr is not None else GRAY), 400)
        if thr is not None:
            F.text(scr, "TARGET %d dB" % round(thr), SZ_LABEL, GRAY, 445)
        F.text(scr, "PKT %d" % pkts, SZ_BUTTON, GRAY, 490)
        F.text(scr, "TAP: BACK", SZ_BODY, GRAY, 560)
    _tap_anywhere(g, scr, I.BACK)
    g.load(scr)

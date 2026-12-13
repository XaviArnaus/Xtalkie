# helpers/config.py -- defaults plus an optional /config.json that overrides them (per board).
# The only thing that MUST differ between the two boards is "role".
import json

DEFAULTS = {
    "board": "ws18_amoled",     # the hardware of this unit: a folder in lib/boards/ (ws18_amoled | ws28b_lcd once added)
    "role": "loopback",          # child (unit in the child's room) | parent (unit with the parent) | loopback (test on one board) | play (voice game)
    "port": 4747,
    "cpu_mhz": 160,              # 80 / 160 / 240. Lower = less battery; 160 leaves plenty of headroom for the audio loop
    "auto_reboot": False,        # True for unattended use: restart after a crash AND on a hang (watchdog)
    "watchdog_ms": 15000,        # only used when auto_reboot is true
    "log": True,                 # keep /events.csv on the board (alerts, link events, per-minute summary)
    "wifi": {
        "mode": "auto",          # auto: the child unit = own access point, the parent unit = joins it; or "ap" / "sta"
        "ssid": "xtalkie",
        "password": "change-me-please",   # WPA2 needs at least 8 characters: CHANGE IT
        "channel": 6,
        "child_ip": "192.168.4.1",       # where the parent finds the child
        "power_save": "none",             # station side only: none | min | max  (battery vs. latency)
    },
    "audio": {"mic_gain": 4, "volume": 0.75, "playback_gain": 2.0,
              "agc": True,           # automatic playback gain (quiet sound lifted, loud held back)
              "agc_max_gain": 150,   # at most 150x (+43 dB); quiet room sound needs a lot
              "volume_level": 4},    # 1..5, the starting level; the menu changes it and remembers it
    "gate": {"act_db": 10.0},    # any Gate2 setting can go here, e.g. "zcr_cap": 60 (lower = more speech alerts)
    "ui": {
        "enabled": True,         # False: no screen at all (battery is still reported to the other unit)
        "manual_refresh": True,  # draw a whole screen, then refresh once (verified on the board with screen_probe.py)
        "brightness": 60,        # status / menu screens (0-100)
        "alarm_brightness": 100,
        "status_s": 10,          # how long a BOOT tap shows the status screen
        "alert_hold_s": 10,      # the bell stays this long after the voice stops
        "flash_ms": 0,           # bell / no-link flashing period in ms (0 = no flashing, a steady picture)
        "test_s": 10,            # length of the live test
        "boot_screen": "auto",   # start-up screen: auto (the child unit stays dark after an automatic restart) | always | never
        "boot_beep": True,       # one short beep when a person switches the unit on (never after an automatic restart)
        "mute_gap_ms": 1200,      # parent unit: 3 BOOT taps, each within this time of the one before, switch the sound off / on
        "ready_s": 4,           # how long the "ready" start-up screen stays
        "chooser_window_s": 3,   # the start-up screen waits this long for BOOT to be held (0 = no role chooser at start-up)
        "chooser_hold_s": 2,     # ... held this long
        "chooser_timeout_s": 120,  # the chooser starts the unit with its current role if nobody answers for this long
        "crash_limit": 3,        # after this many crashes in a row the chooser appears instead of the same role (0 = never)
    },
    "child": {"preroll_lead_ms": 200, "hb_ms": 1000, "verbose": True,
               "sens_level": 3,      # 1 (least sensitive) .. 5 (most); the parent unit's MIC menu changes it
               "max_open_s": 45,     # a stream longer than this is cut (feedback loop?), then a short pause
               "cooldown_s": 8},
    "play": {                    # the voice game (role "play"): speak, hear yourself, every clip is kept
        "trig_db": 12.0,         # a sound this far above the room floor starts a clip
        "end_db": 6.0,           # ... and a clip ends after hang_ms below floor + end_db
        "hang_ms": 800,
        "pre_ms": 240,           # kept from before the trigger, so no first syllable is cut
        "tail_ms": 300,          # kept after the last sound
        "min_ms": 300,           # shorter sounds (clicks) are ignored
        "max_s": 10,             # a longer sound is cut here
        "speed": 1.0,            # playback speed: 1.0 as spoken, 1.4 chipmunk, 0.75 deep
        "save": True,            # keep every clip as /clips/cNNNN_<seconds>s.wav
        "dir": "/clips",
        "max_total_kb": 6000,    # the oldest clips are deleted beyond this (6000 KB = about 3 minutes of audio)
        "min_free_kb": 2500,     # nothing is saved if the flash would drop below this
        "idle_off_s": 120,       # screen off after this long without a clip (0 = never)
    },
    "learning": {
        "persist": True,         # child unit: keep the learned snore patterns in /patterns.json and reload them at start
        "save_every_s": 300,     # ... saved at most this often (and at once when a new pattern is learned)
        "path": "/patterns.json",
    },
    "nightclips": {            # child unit: keep audio clips of the night for analysis (pc/deploy.py --clips); see helpers/nightclips.py
        "enabled": False,
        "budget": 6000000,       # bytes of clips at most
        "max_files": 60,         # the flash file system gets slow with many files
        "min_gap_s": 10,         # at most one event clip per this long
        "min_free": 4000000,     # bytes of flash always left free
        "window_s": 20,          # a continuous window, to see the rhythm of the snoring
        "window_every_s": 1200,  # at most one window per this long
    },
    "parent": {"jitter_frames": 5, "link_timeout_ms": 3000, "alarm_period_ms": 10000,
              "alarm_before_first_link": False, "verbose": True},
}


def _merge(base, over):
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _merge(base[k], v)
        else:
            base[k] = v


# Before 0.7.0 the roles were called master (now child) and slave (now parent). A config.json written then still works:
# the old role names, the old settings sections and wifi.master_ip are translated when the file is loaded.
OLD_NAMES = {"master": "child", "slave": "parent"}


def _migrate(raw):
    """Translate the old names in a loaded config.json (in place); anything already in the new names wins."""
    if not isinstance(raw, dict):
        return raw
    if raw.get("role") in OLD_NAMES:
        raw["role"] = OLD_NAMES[raw["role"]]
    for old, new in OLD_NAMES.items():
        if old in raw:
            v = raw.pop(old)
            raw.setdefault(new, v)
    w = raw.get("wifi")
    if isinstance(w, dict) and "master_ip" in w:
        w.setdefault("child_ip", w.pop("master_ip"))
    return raw


CONFIG = "/config.json"
SWITCHABLE = ("child", "parent", "play")        # roles the menu may switch to


def load(path=CONFIG):
    cfg = json.loads(json.dumps(DEFAULTS))       # deep copy
    for p in (path, path + ".new"):              # ".new" only matters if a role switch was cut off mid-way
        try:
            with open(p) as f:
                _merge(cfg, _migrate(json.load(f)))
            break
        except OSError:
            pass                                 # no file: try the next, then the defaults
    return cfg


def save_role(role, path=CONFIG):
    """Change ONLY the "role" key of config.json, safely. Returns (ok, message).
    Order: parse the old file (a file we cannot parse is never overwritten), copy it to .bak, write the new text to
    .new, read that back and check it, then rename .new over the file (littlefs: atomic; FAT cannot rename onto an
    existing file, so there the old file is removed first, and load() falls back to .new in that tiny window)."""
    import os
    if role not in SWITCHABLE:
        return False, "unknown role"
    new, bak = path + ".new", path + ".bak"
    try:
        try:
            with open(path) as f:
                old_text = f.read()
            old = json.loads(old_text)
            if not isinstance(old, dict):
                raise ValueError("config.json is not an object")
        except OSError:
            old_text, old = None, {}
        if old_text is not None:
            with open(bak, "w") as f:
                f.write(old_text)
        old["role"] = role
        with open(new, "w") as f:
            f.write(json.dumps(old))
        with open(new) as f:
            chk = json.loads(f.read())
        if chk != old:
            raise ValueError("check after writing failed")
        try:
            os.rename(new, path)
        except OSError:
            os.remove(path)
            os.rename(new, path)
        return True, "ok"
    except Exception as e:
        return False, str(e)[:30]


STATE = "/state.json"          # settings changed from the menu (kept apart from config.json)


def state_load():
    try:
        with open(STATE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def state_save(key, value):
    s = state_load()
    s[key] = value
    try:
        with open(STATE, "w") as f:
            json.dump(s, f)
    except OSError:
        pass

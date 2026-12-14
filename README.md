# Xtalkie -- Communication between 2 Waveshare ESP32-S3-Touch-AMOLED-1.8 devices, in MicroPython

Two boards: a **child** in the child's room (listens, decides with a snore-aware gate, streams when something
needs attention) and a **parent** with the parent (plays the audio, shows a bell, alarms if the link is lost).

## Layout (on the board and in this folder)

```
main.py              starts the role named in config.json
config.json          per unit: board (hardware), role, WiFi, settings (not in this folder: deploy.py / you create it)
config.example.json  an example to copy
README.md
CHANGELOG.md         what changed in each version (bump VERSION in lib/version.py for every change put on a board)
lib/version.py       the software version of this code (and the commit stamp written by deploy.py)
lib/                 everything else; each layer only uses the layers above it in this list
  drivers/           ONE MODULE PER CHIP, named after the chip, no application knowledge
    es8311.py          audio codec (I2C control)
    axp2101.py         power management: battery, charger, USB
    tca9554.py         I/O expander (panel power and reset lines)
    pcf85063.py        real-time clock chip (keeps the time while the board is off)
    sh8601.py          AMOLED panel, through the firmware's `amoled` module
    lvgl/              drivers for the lvgl_micropython firmware (they need its modules: not importable on the computer)
      st7701.py          ST7701 RGB panel: the firmware's class, with the board's own init sequence
  boards/            one package per board: wiring, and the peripherals built from the drivers
    __init__.py        picks the board named in config.json ("board"): boards.get(), boards.load("audio")
    ws18_amoled/       Waveshare ESP32-S3-Touch-AMOLED-1.8 (the default)
      __init__.py        pin map, constants, the shared I2C bus
      audio.py           I2S + ES8311: capture frames, play frames, beep, automatic gain
      display.py         TCA9554 + SH8601: panel power/reset, show / hide by brightness
      rtc.py             the clocks: makes the clock chip and the ESP32's own clock agree at boot, sets both
    ws28b_lcd/         Waveshare ESP32-S3-Touch-LCD-2.8B: 480x640 RGB panel, touch, no audio (work in progress: the display only)
      __init__.py        pin map, panel timing, expander pins, the shared (software) I2C bus
      panel_init.py      the panel's ST7701 init sequence, as data
      display.py         expander reset, RGB bus, 3-wire link, driver: Display.init() / show() / hide()
  helpers/           config.py (config.json + state.json), log.py (rotating log), clock.py (date and time stamp), watchdog.py, clips.py (WAV clips, capped)
  net/               link.py (WiFi access point / station + UDP), proto.py (wire protocol)
  dsp/               gate.py (the detection algorithm), clipper.py (level trigger for the play mode), effects.py (speed); no hardware access
  ui/                gfx.py (font + icons), screens.py (the screens), hud.py (the screens' state machine, battery, menu, test mode),
                     intents.py + states.py + inputs.py (what a person wants, and how the BOOT button says it), playui.py (play screen)
  app/               child.py (child room), parent.py (parent), play.py (voice game)
tools/               run by hand from Thonny (never at boot)
  ui_demo.py  screen_probe.py  battery_check.py  disk.py  record_raw.py  clock_probe.py  cleanup_old.py  lcd_color_test.py  lcd_touch_test.py  lcd_text_test.py  touch_probe.py  boot_state.py  lcd_ui_demo.py  lcd_ui_bench.py  font_check.py  lcd_steps.py
pc/                  runs on the computer, not on the board
  deploy.py          copies the project to a board and writes its config.json
  versions.py        lists the software version and role of every connected board (restarts them afterwards)
  settime.py         sets a board's clock (chip and ESP32) from this computer's time; deploy.py does it too
  ports.py  watch.py  lists the serial ports; a serial monitor that survives board restarts
  raw2wav.py         converts a raw recording into a WAV file
  requirements.txt   mpremote (for deploy.py)
tests/               host-side tests: Python 3 only, no hardware (see "Tests")
.gitignore           keeps config.json (WiFi password), state.json, logs and recordings out of Git
```

Rules: `drivers/` imports nothing of ours. `boards/` uses `drivers/`. `helpers/`, `net/`, `dsp/` need no hardware.
`ui/` may use `boards/`. `app/` may use everything. Modules are imported by package, e.g.
`from drivers.axp2101 import AXP2101`, `from dsp.gate import Gate`; the hardware of the selected board is reached through
`boards.get()` (constants such as `BOOT`) and `boards.load("audio")` (a module of that board).
`/lib` is searched first (main.py and the tools make sure of it), so an old file in `/` can never shadow a library.

### Using the hardware layer in another project

`drivers/` and `boards/` are the reusable part. A new project is a new `main.py` (+ its own packages next to `app/`):

```python
import boards
board = boards.get("ws18_amoled")              # or leave it out: the "board" key of config.json
Audio = boards.load("audio").Audio             # microphone / speaker
Display = boards.load("display").Display       # AMOLED, dark until show()
from drivers.axp2101 import AXP2101            # battery

print(AXP2101(board.i2c()).read())     # (percent, external power, usb, battery present)
```

## Names: child and parent

The two units are the **child** unit (in the child's room: listens, decides, streams) and the **parent** unit (with the
parent: plays, alarms, holds the menu). Until version 0.6.x they were called master and slave; a `config.json` written
with those names still works (see CHANGELOG 0.7.0).

## Firmware

The boards run the MicroPython build with the `amoled` display module from
<https://github.com/dobodu/Lilygo_Waveshare_Amoled_Micropython> (folder `firmware/`). This project was developed with
`firmware_2026_05_02.bin` (MicroPython 1.28 preview, ESP-IDF 5.5.2). The binary is not part of this repository.
Board: Waveshare ESP32-S3-Touch-AMOLED-1.8, original revision (SH8601 panel, FT3168 touch).

### Waveshare ESP32-S3-Touch-LCD-2.8B: the lvgl_micropython firmware

The recipe is a script, `firmware/build-ws28b.sh`, explained in `firmware/README.md` (it also switches on the fonts the UI needs and
puts the screen's interrupt handlers in IRAM). What follows is the plain build it starts from.

This board runs another firmware: MicroPython with LVGL and the RGB display driver compiled in, from
<https://github.com/lvgl-micropython/lvgl_micropython>. The unit used here runs MicroPython 1.27.0 (ESP-IDF 5.5), built
from commit `d2d2646` on a Mac with:

```
brew install cmake ninja python
git clone https://github.com/lvgl-micropython/lvgl_micropython
cd lvgl_micropython
git checkout d2d2646                  # the commit this project was developed with
python3 make.py esp32 BOARD=ESP32_GENERIC_S3 BOARD_VARIANT=SPIRAM_OCT --flash-size=16 DISPLAY=st7701 INDEV=gt911
```

`SPIRAM_OCT` switches on the board's 8 MB of PSRAM, which the screen needs. The build prints the `esptool` command to flash
it (the file is `build/lvgl_micropy_ESP32_GENERIC_S3-SPIRAM_OCT-16.bin`, written at offset 0; it erases the board). Read the
upstream README before cloning: it says not to run any submodule commands, and to clone again instead of updating. A build that has
been tried is hosted in `firmware/` by `firmware/host-ws28b.sh` (`firmware/README.md` has the flashing line). Keep a backup of a
board's flash before flashing it (`esptool read_flash 0 0x1000000 backup.bin`).

**No sound on this board.** It has no speaker and no microphone, so `boards/ws28b_lcd/__init__.py` says `HAS_SOUND = False`. The
parent role then runs as a visual monitor: `main.py` gives it `helpers/silentaudio.py` (every audio call does nothing), the start-up
screen shows AUDIO in gray, the alerts are the bell screen and the no-link alarm is the flashing cross (the parent's "bell only" path,
the same as muted by hand), the SOUND button reads NO SOUND and VOLUME is greyed out and skipped. TEST LIVE and TEST ALARM stay:
they test the child's microphone and the link on the level bar, and preview the bell screen. The roles that need a microphone
(child, loopback, play) say so and start nothing. With an amplifier added: write `boards/ws28b_lcd/audio.py` and set `HAS_SOUND = True`.

**A quirk of this board's screen:** after a *software* restart of the chip (`machine.reset()`: a deploy, a role switch from
the menu, a crash or watchdog restart) the RGB screen stays blank, while the RESET button, a power-up and a deep-sleep
wake-up all work. `boards/ws28b_lcd/__init__.py: clean_start()` therefore turns a software restart into a chip-level one
(a 150 ms deep sleep) before anything else starts; `main.py` calls it before `helpers/bootinfo.begin()`, so the extra
restart is not counted as a crash. The cause is not known (what a software restart leaves behind in the chip); the
measurements are in `clean_start()`'s docstring. Tools that start the screen call it themselves.

## The `xtalkie` command (everything you run on the computer)

`bin/xtalkie <command> [arguments]` wraps the tools in `pc/` and `tools/`; `bin/xtalkie help` lists the commands and
`bin/xtalkie help <command>` explains one. Put it on your PATH with a symlink if you like
(`ln -s "$PWD/bin/xtalkie" ~/bin/xtalkie`). First time: `bin/xtalkie install` (or `install --venv`, which keeps the
modules in a private `.venv`), then copy `.env.example` to `.env` and fill in the port, the WiFi name and password
(`.env` is ignored by git).

```
xtalkie ports                      the serial ports (the default from .env is marked)
xtalkie deploy parent              copy the code, write the config, set the clock (everything else comes from .env)
xtalkie deploy child --no-night    ... a deploy without the watchdog; --night is the default (NIGHT=1 in .env)
xtalkie watch [--log f] [--reset]  the serial output, across restarts
xtalkie events -o child.csv        the board's events.csv, after a night
xtalkie deploy child --clips       ... and keep night clips for analysis (off by default)
xtalkie patterns [-o FILE] [--clear] the snore patterns the child has learned (or forget them)
xtalkie clips --list               how many night clips the board holds (read-only)
xtalkie clips [-o DIR] [--clear]   copy the night clips from the board (or delete them)
xtalkie disarm | arm               watchdog off for a day of tests / on again for the night
xtalkie settime | reset | clock-probe | clip-probe | versions | test | install
```

The port is the first argument that looks like one (`/dev/cu.usbmodem2101`, `COM5`) or `-p PORT`; it wins over `.env`. With
no port anywhere, and exactly one board plugged in, that board is used. A port that is not there is an error that lists
the ports found.

## Preparing a board (once per board; Thonny holds only one board at a time)

1. Flash the firmware (Thonny: Tools > Options > Interpreter > Install or update MicroPython; if the board is not
   recognised hold BOOT, tap RESET, release BOOT).
2. Put the project on the board, either
   - **Thonny:** in the Files panel right-click `main.py`, `lib` and `tools` > *Upload to /* (do not upload a config.json
     over an existing one); then create `/config.json` on the board; or
   - **deploy.py** (Thonny closed, `pip install mpremote`):
     `python pc/deploy.py <port> <role> --ssid <name> --password <8+ chars> [--night] [--clean]`
3. *Coming from the first, flat layout?* Run `tools/cleanup_old.py` on the board once (or use `--clean`), then reset.
   `state.json`, `config.json` and the log files are kept.
4. Same `ssid` / `password` on both boards. `--night` (or `"auto_reboot": true`) restarts a board after a crash or hang.

### Start-up

At power-up a unit shows the start-up screen (name, version, role; steps CONFIG, AUDIO, NETWORK, READY), gives one short
beep, and after `ui.ready_s` seconds moves on (the parent unit shows its status screen). The same steps are printed
with their times (`[boot] +123 ms ...`). The parent does not wait for WiFi: NETWORK shows SEARCHING and the unit is
usable at once.

**The child unit never lights the room after an automatic restart** (crash, watchdog, reset button): it lights its
screen and beeps only when a person started it. The decision uses a marker in RTC memory plus `machine.reset_cause()`;
both raw values are printed and logged at every boot (`[boot] last run ended: ...; reset cause: ...`, and
`boot,...,prev=,cause=,manual=` in `events.csv`). `deploy.py` and `versions.py` mark their restarts as manual. If a
board behaves differently from this on the real hardware, `"ui": {"boot_screen": "always"}` (or `"never"`) in its
`config.json` forces the screen on (or off) and `"boot_beep": false` silences the beep.

**Role chooser.** While the start-up screen says `HOLD BUTTON 2 S: CHOOSE ROLE` (about 3 s, right after READY), hold the
BOOT button for 2 s: the list CHILD / PARENT / PLAY / BACK appears (tap = next, hold = select, then hold = yes, tap = no).
It works before any role code runs, so a role that crashes at start can still be switched. Do not hold BOOT while
the board is being reset: that enters the chip's download mode. If the parent unit crashes 3 times in a row (each run
shorter than a minute) the chooser appears by itself instead of starting the same role once more; it starts the unit
with its current role if nobody answers for 2 minutes. **The child unit never lights its screen or makes a sound on
its own, not even in a crash loop**: the parent unit's "no link" alarm is the signal, and a person power-cycles the
child unit (which then shows the start-up screen and the chooser). The child unit does not wait for the button after an
automatic restart. Settings: `ui.chooser_window_s`, `chooser_hold_s`,
`chooser_timeout_s`, `crash_limit`.

### Software version

Every board knows its version (`lib/version.py`): printed at boot, in the log (`boot,...,ver=`), and in small text under
the title of the status screen. `deploy.py` adds the git commit (`0.2.0 6f14f8d`; a `+` means tracked files differed
from the commit); a hand-flashed board shows just `0.2.0`. The two units send each other their version; when they
differ the status screen shows an amber `<OTHER> HAS <version>` line. Units from before versions existed report
nothing, so no warning appears for them. `python pc/versions.py` lists the connected boards.

A board starts by itself at power-up. A board that only needs power can run from a USB charger or power bank.
Role `idle` starts nothing: a clean board for the tools. Role `loopback` tests everything on one board.

## Using it

Every button press on every screen of every role is listed in [docs/BEHAVIOUR.md](docs/BEHAVIOUR.md); the first test on
real boards in [docs/HARDWARE_TEST.md](docs/HARDWARE_TEST.md). The summary:

The BOOT button, and the panel is dark unless something is shown.
- **tap**: status (link icon, battery of this unit and of the other unit), 10 s. On the child unit the bottom line says
  how it started (`STARTED BY A PERSON`, `RESTART: CRASH X2`, ...). On the parent unit an amber `CHILD RESTARTED` line
  means the child unit restarted by itself (it stays until a person restarts it); an amber `CHILD HAS <version>` line
  means the two units run different software.
- **hold 1 s** (parent unit): menu. Tap = next item, hold = select.
  TEST LIVE (stream the child's microphone for 10 s: AUDIO OK / NO AUDIO), TEST ALARM, VOLUME n (1..5, remembered),
  MIC n (1..5 = the child unit's sensitivity, set remotely and remembered there), ROLE, EXIT.
- **ROLE** (parent unit menu, and the play menu): CHILD / PARENT / PLAY / BACK. Choose one (hold), confirm with hold =
  YES (tap = NO), and the unit writes `config.json` (only the `role` key; the old file stays as `config.json.bak`) and
  restarts in the new role. The child unit has no menu on purpose: a toddler cannot switch its role. To change the
  child unit's role, edit `config.json` or run `pc/deploy.py`.
- **alert** (parent): the screen wakes with a bell while the audio plays; a tap dismisses it and stops the voice.
- **sound off / on** (parent): 3 quick taps. No voice and no beeps until switched on again (remembered across restarts); the status screen shows `SOUND OFF`.
- **no link** (parent): cross + beeps; a tap acknowledges: the beeps stop until the link has returned and been lost again.
- Battery bolt = external power. `USB` = no battery detected.
- A stream longer than 45 s is cut for 8 s (an acoustic feedback loop between the two units would otherwise howl).

## Play mode (the voice game, and a way to collect voice clips)

One board, no network. She speaks, the device plays it back to her, and every clip is kept as a WAV file for later
analysis. The clips use the same microphone chain (same mic gain) as the monitor, so they are directly comparable
with what the monitor hears at night.

**Switch a board to it** (either board; it replaces the monitor role on that board while it runs):
`python pc/deploy.py <port> play`, or in Thonny open `/config.json` on the board, set `"role": "play"` and reset.
**Switch back before the night:** hold the button while it is idle > ROLE > CHILD or PARENT > hold = YES (or edit
`config.json` / deploy again). The same menu has VOLUME and SPEED (0.75 deep / 1.0 as spoken / 1.4 chipmunk, remembered).
The menu opens only when no clip is being recorded, and the microphone is closed while it is open.

What she sees: a green ring and "SPEAK" while it listens, a blue disc and "LISTEN" while it plays her voice back,
and the number of clips kept. The screen switches itself off after `idle_off_s` without a sound. It is never drawn
while a clip is being recorded (a draw would punch a hole in the recording).

Clips: `/clips/c0001_2.4s.wav`, `c0002_0.9s.wav`, ... (16-bit mono 16 kHz, plays on any computer). At most
`max_total_kb` (6000 KB, about 3 minutes) are kept: the oldest clips are deleted first. If the flash is short
for any other reason, nothing is saved and no clip is deleted. Copy them to the computer with Thonny (View > Files,
right-click `/clips` > Download) or `mpremote connect <port> fs cp -r :clips .` (a recent mpremote), and delete them
from the board afterwards if you want room for more (`mpremote connect <port> fs rm -r :clips`).
The clips stay on the board's flash; nothing leaves it unless you copy it.

Tuning (`play` in config.json): `trig_db` (12) how far above the room a sound must be to start a clip, lower it
for whispers; `hang_ms` (800) the pause that ends a clip; `speed` 1.4 makes her voice a chipmunk, 0.75 a giant;
`"save": false` plays only, keeps nothing.

## The clock and the log

Every line of `events.csv` starts with the **date and time** (local time, as set from the computer), then the uptime in
seconds: `2026-11-27 01:06:12,19345,child,event,0.26,-59.7,...`. A line with `-` instead of a date was written while the
clock was not set. Lines written before version 0.8.0 have no date and time at all (their first field is the uptime).

The board has two clocks: the ESP32's own (survives a restart, lost when the power is cut) and a clock chip, PCF85063,
that keeps counting while the board is switched off. At every start `board/rtc.py` makes them agree: the chip wins when
it can be trusted; a chip that lost its time (flag set) is set from the ESP32's clock when that one is still right.
`python pc/deploy.py ...` sets both from the computer's time (`--no-clock` to skip), and `python pc/settime.py <port>`
does only that. If the log shows `-`, run `pc/settime.py`. The serial output at start says `[clock] ... (chip)`,
`(system->chip)`, `(system)` or `not set`. Local time only: no time zone and no daylight saving, so set it again after a
clock change if you want the logs to follow the wall clock.

## How the child learns snoring

The child does not alert on snoring it has learned. A learned **pattern** is a range of burst length and peak (a snore
can be 0.2 s or 0.8 s, softer or louder) plus its brightness and rhythm; a burst that fits a pattern is ignored while the
rhythm holds. Anything else alerts: louder, longer or brighter than every learned burst (`loud`, `long`, `voice`),
a bang (`impact`), too soon after the last snore (`early`), or simply a burst that fits no pattern (`odd`). When three
alike unmatched bursts arrive at a regular rhythm they become a new pattern (the snoring changed: the alerts stop by
themselves); a sound that does not repeat keeps alerting. Up to 8 patterns are kept, saved in `/patterns.json` and reloaded
at start (`bin/xtalkie patterns` shows them, `--clear` forgets them). The `events.csv` has a `pattern learned` line each time.
Limits to keep in mind: something regular and harmless that is not speech (a clock, a fan clicking) is learned too, which is
usually right; a baby that whimpers at a regular rhythm below the speech brightness would be learned as well.

## Night clips (analysis only)

The parent's menu has a CLIPS item (tap to go to it, hold to switch) that sets the child's clips on or off at any time; the child
remembers it until the next deploy.

Off by default. `bin/xtalkie deploy child --clips` (or `CLIPS=1` in `.env`) makes the child keep audio in `/night`:
`YYYYMMDD_HHMMSS_e.wav` (an alerted event, with 0.5 s before it) and `..._w.wav` (a 20 s window, at most one per 20 min,
to see the rhythm of the snoring), plus `index.csv`. Up to 6 MB and 60 files, 4 MB of flash stay free, at most one event clip per 10 s (the flash file system gets very slow with many files; the recorder switches itself off for the run if it does); when full the oldest event clip
of the busiest hour goes first. Next morning: `bin/xtalkie clips` copies them to `night_clips/<date>/` (they are plain
16 kHz WAV files). It stops the program and switches the watchdog off: `bin/xtalkie arm` (or a deploy) puts the unit back
in night mode. `bin/xtalkie clip-probe` measures flash writes with the microphone running (done once; see CHANGELOG 0.9.0).

## Checks and diagnostics (`tools/`, with config.json `{"role": "idle"}` and a reset)

`ui_demo.py` every screen and the battery; `screen_probe.py` which panel switch-on sequence works (found: do not use
disp_off/disp_on on this firmware); `battery_check.py` raw power-chip readings; `disk.py` free flash and file sizes
(free space is also printed at every boot); `record_raw.py` raw audio to a file, then `python pc/raw2wav.py file.raw`;
`clock_probe.py` what clocks the board has (`python -m mpremote connect <port> run tools/clock_probe.py`).

## Configuration (`config.json` overrides `lib/helpers/config.py`; only the keys you set are replaced)

`role`, `port`, `cpu_mhz` (80/160/240, default 160), `auto_reboot`, `watchdog_ms`, `log`; `wifi` {ssid, password, channel, mode, child_ip, power_save (station side: none/min/max)};
`audio` {mic_gain, volume, playback_gain, agc, agc_max_gain, volume_level}; `gate` {any `dsp/gate.py` setting}; `play` {trig_db, end_db, hang_ms, pre_ms, tail_ms, min_ms, max_s, speed, save, dir, max_total_kb, min_free_kb, idle_off_s};
`child` {sens_level, max_open_s, cooldown_s, preroll_lead_ms}; `parent` {jitter_frames, link_timeout_ms, ...};
`ui` {enabled, manual_refresh, brightness, alarm_brightness, status_s, alert_hold_s, flash_ms, test_s,
boot_screen, boot_beep, ready_s, chooser_window_s, chooser_hold_s, chooser_timeout_s, crash_limit}.
Settings changed from the menu live in `state.json`, not in config.json.

## Tests

```
python tests/run_all.py          # about a minute, no hardware, Python 3 only
```
They use stand-ins for `machine` and `amoled` (`tests/stubs/`). They check: imports and the layering rule, the chip
drivers on fake registers, the gate on synthetic snoring / speech / thump, the loopback path, the tools and
`deploy.py` (with its version stamp), the version exchange and `pc/versions.py`, and two threaded child + parent simulations over real UDP (alerts, menu, live test, link loss, mute,
the stream-length limit, the remote MIC level). Run them after every change; they do not replace a test on the boards.

## Battery

Measured on the child with the first version (240 MHz, child as WiFi access point, screens in use for demos):
100% to 62% in 40 minutes, so under 2 hours from full. The small battery is a backup, not a night supply: keep the
child on USB power. Already in this version: `cpu_mhz` (default 160) and a per-minute battery line in
`events.csv` (`batt=`, `ext=`) on both units, so the real drain per hour can be read after a night. The child's
status line prints `frame<=N ms`, the worst processing time per frame (limit: 20 ms).
Not done: making the battery unit the WiFi *client* with modem sleep and the plugged-in unit the access point; that
would cut the radio's consumption but changes who creates the network, so it needs the link tested again.

## Licence

Not chosen yet; add a LICENSE file before publishing. The `amoled` module and firmware belong to their own project.

## Not done yet

Push-to-talk, touch input, a pitch-based voice cue (needs real recordings), home-router WiFi mode, a nicer single-button UX.

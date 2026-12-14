# Changelog

Bump `VERSION` in `lib/version.py` for every change that goes onto a board, and add a line here.
`pc/deploy.py` adds the git commit to what the board reports (`+` = modified files), `pc/versions.py` lists the boards.

## 0.12.2
- The no-link alarm no longer beeps. When the parent loses the child, the full-screen flashing cross is the whole alarm (it stays until a
  tap or the link comes back); the periodic `audio.beep()` of `app/parent.py` is gone, with its `[parent] ALARM: no signal from the child`
  line. The `[parent] LINK LOST` line and its entry in `events.csv` stay. A parent switched on while the child is not there yet (the old
  `alarm_before_first_link` case) used to beep and is now silent: it never had a flashing screen, only the beeps.
- The NO LINK screens say "DISMISS" ("BUTTON: DISMISS" / "TAP: DISMISS") instead of "MUTE": there is nothing left to mute.
- Left in place, unused by the program for this alarm: the `alarm_period_ms` and `alarm_before_first_link` settings, `Hud.muted()`,
  `Hud.silence_requested()` and the HUD's `acked` flag (a tap still sets it). `test_link.py` now expects no beep at all.

## 0.12.1
- BOOT button, on every board and role: a hold is reported AS SOON AS it has lasted 1.2 s, while the button is still down, so a person
  knows when to let go; before, it was reported at the release, and a hold that was a little too short turned into a tap without
  telling. The release that follows a reported hold says nothing (it is not a tap). A tap is still reported when it ends, a press
  just under 1.2 s is still a tap, a contact under 40 ms is a bounce, and a very long hold reports one event, with no repeats. If the
  program was busy for the whole press, the duration still says it was a hold. The play mode keeps its rule that a long press while
  a clip is being recorded is not acted on: a hold that reaches 1.2 s during a recording is ignored (hold again once it is over).
- Live test, the same on the AMOLED units and on the 2.8B: the level bar is gone. The screen shows the time left and the loudest level
  so far as a number (yellow below the target, green above it), the target (the level at which the child would raise an alert: its
  room floor plus the threshold of its MIC level), and the packet count; it ends with AUDIO OK, TOO QUIET (packets arrived, the peak
  stayed under the target) or NO AUDIO (too few packets). `ui/livetest.py` decides what is shown, for both screen sets. The screen is
  redrawn once a second on every board (the AMOLED did it four times a second for its bar).
- Tests: the BOOT gestures (`test_chooser.py`), the live test screen (`test_livetest.py`, `test_lvgl_ui.py`, `test_intents.py`); the
  live-test bound in `test_link.py` is 250 packets of 300 instead of 280 (the product's own pass mark is 150; the test runs in real time
  over UDP and could fail on a busy machine with nothing wrong).

## 0.12.0
- A second board: the parent unit now runs on the Waveshare ESP32-S3-Touch-LCD-2.8B (`lib/boards/ws28b_lcd/`: 480x640 RGB
  ST7701 panel through LVGL, GT911 touch, TCA9554 expander, PCF85063 clock chip, battery on an ADC pin). The AMOLED units stay
  the production child and satellite units. The wire protocol is untouched: a 0.12.0 unit and a 0.11.x unit work together (the
  status screen shows the version difference until both are updated). `deploy parent --board ws28b_lcd` copies only that board.
- The parent has no sound on this board (`HAS_SOUND = False`): `SilentAudio` (all calls are no-ops), alerts and the no-link alarm are
  screens only, the sound items are greyed out ("NO SOUND", "VOLUME -"), and a role that needs sound (child, loopback, play) is
  refused at start-up. TEST LIVE and TEST ALARM stay available (they need only the child's microphone and the link).
- Touch UI (`ui/lvgl_view.py`, `ui/lvgl_screens.py`, `ui/lvgl_fonts.py`): the same screens as the pixel set, drawn with LVGL; a touch
  anywhere dismisses an alert, the menu is a list of big buttons. Only text sizes the firmware has a real font for are used (a scaled
  font costs 25-55 ms per label, a real one about 3 ms). The HUD now works on intents (`ui/states.py`, `ui/intents.py`,
  `ui/inputs.py`): buttons and touches both post intents, and `Hud.apply()` holds every transition. No change for the AMOLED units.
- Live test: on the touch screen the bar is replaced by the loudest level so far as a number (yellow below the target, green above),
  redrawn once a second. The target is the level at which the child would raise an alert: its room floor (from the heartbeat) plus
  the threshold of its MIC level (`helpers/sensitivity.py`, shared by child and parent; the table is unchanged). The verdict has
  three outcomes: AUDIO OK, TOO QUIET (packets arrived, peak under the target) and NO AUDIO (too few packets). The AMOLED keeps its bar.
- Fixed: a parent with no speaker took one frame per 20 ms pass, so a slow screen overflowed its queue and the live test counted
  too few packets ("NO AUDIO" with the bar moving). It now takes the frames as they arrive; `underruns` counts only with a speaker.
- Packet loss on the 2.8B, measured (5-11 % overall, 13-20 frames at the start of every alert): lwIP's UDP receive queue held 6
  packets, i.e. 30 ms of an alert's pre-roll burst, while a screen redraw takes about 100 ms. The firmware recipe sets it to 32
  (`CONFIG_LWIP_UDP_RECVMBOX_SIZE`); afterwards 0 frames lost in a Live Test and about 8 alert streams. The parent's 10 s status line
  now shows the longest pause of its loop (`loop<=`) and the WiFi signal (`Net.rssi()`).
- Battery and clock per board: `boards.load("battery")` (the AXP2101 on the AMOLED; an ADC divider on the 2.8B, which at the
  charger's float voltage with no battery reads "USB", percentage unknown) and a shared `helpers/clocksync.py` behind each board's
  `rtc.py`. The 2.8B's clock chip has no backup battery here: its time is lost when ALL power is lost (`bin/xtalkie settime`).
- Start-up on an LVGL board: the CPU clock is set before the screen starts (a change while the RGB panel scans shifted its picture;
  the 2.8B runs at 240 MHz), the panel starts dark, and a software restart no longer leaves the screen blank (`clean_start()`).
  The role chooser (BOOT held at start) and the crash-loop chooser draw with the pixel screens: on a touch screen they step aside
  with a log line until a touch chooser exists.
- Firmware (`firmware/`): `build-ws28b.sh` (fonts, UDP queue; the experimental IRAM option is off), `host-ws28b.sh`, and a README
  with the measurements and one known limit: after a screen program the first mpremote / Thonny connection restarts the chip once
  (the firmware's `RGBBus.deinit()` crashes); `bin/xtalkie run` and `pc/deploy.py` wait for the board and retry.
- Tools: `bin/xtalkie run <tool> [--boot [--watch]]`, the LCD tools (`tools/lcd_*.py`, `touch_probe.py`, `boot_state.py`,
  `font_check.py`); `battery_check.py` and `clock_probe.py` work on any board; `pc/settime.py` says when mpremote is missing.

## 0.11.1
- `drivers/tca9554.py`: the pin numbering is documented (pins 0..7, the bit number; Waveshare's EXIO1..EXIO8 are pins 0..7) and a
  pin outside 0..7 now raises `ValueError` instead of silently doing nothing. The AMOLED board uses pins 1 and 2: no change for it.
  Tests added for the level-before-output order (a buzzer on a pin never sounds) and the range check.

## 0.11.0
- The hardware layer is selected, not assumed. `lib/board/` became `lib/boards/ws18_amoled/` (the Waveshare
  ESP32-S3-Touch-AMOLED-1.8), and `lib/boards/__init__.py` picks the board named in `config.json` (`"board"`, default
  `ws18_amoled`, so existing units and config files need no change): `boards.get()` gives its constants and `i2c()`,
  `boards.load("audio")` one of its modules. This prepares other boards (the parent unit on the Waveshare
  ESP32-S3-Touch-LCD-2.8B is next). The behaviour of the units does not change, and the wire protocol is untouched, so a
  0.11.0 unit and a 0.10.2 unit still work together (the status screen shows the version difference until both are updated).
- `pc/deploy.py --board NAME`: only that board's folder is copied; the other boards' folders and the old `lib/board` are
  removed from the unit (needs a recent mpremote), and a name other than the default is written to `config.json`.
- `bin/xtalkie backup [port]` copies `config.json`, `state.json`, `events.csv`, `events.old.csv` and `patterns.json` (those the board
  has) to `backups/<date>/` (git-ignored), for use before a deploy: a deploy rewrites `config.json`, and the log keeps only two files.
  `bin/xtalkie deploy --board NAME` passes the new option on.
- `tools/screen_probe.py`, `battery_check.py` and `ui_demo.py` name the AMOLED board explicitly; the other tools use the
  selected board. Tests and README follow the new layout.

## 0.10.2
- A CLIPS item in the parent's menu (MENU: TEST LIVE, TEST ALARM, VOLUME, MIC, CLIPS, ROLE, EXIT) switches the child's night
  clips on or off, so a unit can be set up for the night without a computer. It shows `CLIPS ON`, `OFF`, `STOP` (the child
  switched itself off because the flash was too slow) or `?` (an older child). New command `CMD_CLIPS` and a clips byte after the
  restart byte of the heartbeat (older units ignore it). The child remembers the choice in `state.json`; it is only used
  while the deployed setting (`--clips` / `--no-clips`) is the one it was made under, so a new deploy always wins.
  `bin/xtalkie clips --list` says how many clips the board holds (events, windows, size, oldest, newest) without stopping
  the unit for good. Works whether or not the child was deployed with `--clips`. `events.csv`: `night clips on (menu)` / `off (menu)`.

## 0.10.1
- Night clips made safe after the first real run: with 150+ files in `/night` the flash file system took 1-13 s for a
  single operation (`clipw` in the minute line; the microphone loses audio meanwhile) and a `stat` of every file at
  start-up outlasted the 15 s watchdog, so the child crash-looped (`cause=3`, hang right after `patterns loaded`).
  Now: the recorder never stats files (one `listdir`; the length in 20 ms frames is part of the file name,
  `YYYYMMDD_HHMMSS_e_45.wav`), tracks the free space itself (no `statvfs` per clip), keeps at most 60 files
  (`max_files`) and 6 MB (`budget`), saves at most one event clip per 10 s (`min_gap_s`), switches itself off for the run
  after 3 flash operations slower than 400 ms (`nightclips off: slow flash` in the log), and is not started at all after
  2 crashes in a row. Clips written by 0.9.0 / 0.10.0 have the old names: copy them (`bin/xtalkie clips`) and `clips --clear`
  before running 0.10.1 with clips.

## 0.10.0
- Adaptive snore learning (`dsp/gate.py`). The old model needed bursts of 0.5-2.5 s at most 7 s apart, so the real snoring
  (bursts of 0.1-0.8 s, 7-8 s apart, peak only ~4 dB over the threshold) never counted as snoring and every event alerted.
  Now the gate keeps a BANK of learned snore patterns. A pattern is a range of burst length and peak that grows with each
  burst it matches (matching: length within max(0.3 s, 40 %) of the range, peak within 6 dB, brightness within 30), so
  variable bursts belong to the same pattern. Events that match nothing are candidates: 3 alike at a regular rhythm (1-20 s
  apart) become a NEW pattern, which is how it re-learns when the snoring gets louder or longer, while a deviation that
  does not repeat stays an alert (`ALERT: odd`, decided when the event ends). Louder/longer/brighter than every learned
  burst still alerts at once (`loud`, `long`, `voice`, `impact`). After a lost rhythm the patterns are kept and the regime
  returns after 2 matching bursts. At most 8 patterns (the one seen longest ago is dropped). An `early` burst that matches
  a pattern still teaches the rhythm (otherwise a wrongly learned interval kept alerting).
- The patterns are saved to `/patterns.json` (written to a temporary file first; at once when one is learned, else every
  5 min, and on exit) and reloaded at start (`helpers/patterns.py`). After a restart the regime waits for 2 matching bursts.
  `events.csv` gets `pattern learned,n=,dur=,peak=,mean=,zcr=,iv=` lines, `patterns loaded,n=` at start and `,patterns=N` in
  the minute line. Config section `learning` (`persist`, `save_every_s`, `path`).
- `bin/xtalkie patterns [-o FILE] [--clear]` reads or forgets the saved patterns.

## 0.9.0
- Night clips (for analysis only, OFF by default): `bin/xtalkie deploy child --clips` (or `CLIPS=1` in `.env`; child only)
  makes the child keep audio in `/night`: a short WAV per alerted event (0.5 s before + the event, at most 6 s) and a
  20 s window (the last 3 s + the next 17 s, at most one per 20 min) to see the rhythm of the snoring, plus
  `index.csv` (datetime, uptime, file, kind, seconds, peak, mean, zcr, verdict). `helpers/nightclips.py`.
  Budget 9 MB of clips and 4 MB of flash always free; when full, the oldest event clip of the busiest hour is deleted first.
  Written one 1920-byte chunk per microphone frame, one job at a time (measured with `tools/clip_probe.py`: the longest
  gap between mic frames stays about 100 ms, the mic buffer holds ~150 ms). Never raises; 3 write errors switch it off.
  The minute line in `events.csv` gets `,clips=N,clipskip=N,clipw=ms` (files, events missed while busy, slowest write).
- `bin/xtalkie clips [-o DIR] [--clear]` copies `/night` to `night_clips/<date>/` (or deletes it); `clip-probe` runs the probe.
- `bin/xtalkie disarm` / `arm`: switch the watchdog off for a day of tests / on again. `clip-probe`, `clock-probe` and
  `clips` disarm by themselves (a `--night` board resets 15 s after mpremote stops feeding the watchdog, which cut the first probe).

## 0.8.1
- `bin/xtalkie`: one bash command for the PC tools (install, ports, deploy, watch, reset, settime, clock-probe, events,
  versions, test, help), with settings in `.env` (`.env.example`; port, WiFi name and password, NIGHT), a check that
  mpremote is installed (offers to install it), and a check that the port exists. Works with macOS's bash 3.2.
- The boot line now says where the time came from and what the ESP32's own clock was before: serial
  `[clock] 2026-11-27 09:18:09 (source: chip; the ESP32's own clock had been lost)` and, in `events.csv`, `...,clock=chip,sysclock=lost`
  (`kept` after a restart, `lost` after a power cut). A switch-off test is read from the `boot` line in `events.csv`,
  so there is no race with the serial output: `chip` + `lost` = the chip kept the time while the power was off.

## 0.8.0
- Date and time in every log line: `events.csv` lines are now `YYYY-MM-DD HH:MM:SS,uptime_s,source,text` (`-` when the
  clock was never set). Older lines keep their format (first field = uptime), so a file can hold both.
- Clocks, from what the probe found on the boards (`tools/clock_probe.py`): the PCF85063 clock chip is there (I2C 0x51),
  keeps counting while the board is off, and was never set; the ESP32's own clock survives a restart but is lost when
  the power is cut. New: `drivers/pcf85063.py`, `board/rtc.py` (at boot the chip wins when its flag is clear; an
  untrusted chip is set from the ESP32 clock when that is valid; the result is printed as `[clock] ...`),
  `helpers/clock.py` (the stamp).
- `pc/settime.py` sets both clocks from the computer's local time (no time zone, no daylight saving). `pc/deploy.py`
  does it after copying the files (`--no-clock` skips it). The long `exec` text is shortened in deploy's output.
- `pc/deploy.py` first restarts a board that runs with `--night` WITHOUT its watchdog (it turns `auto_reboot` off in the
  board's config.json and waits for the restart). Before, the unfed watchdog reset the board about 15 s into the copy and
  the USB connection dropped. The final config.json, written last, turns it on again with `--night`. `--no-disarm` skips it.
- UNVERIFIED on the boards: setting the chip, and that a chip we have set keeps the time over a switch-off (the probe
  showed it counts on while the board is off; the flag should stay clear after a set).
- Next in this line (point 4, WiFi client mode): when the child joins a home WiFi, set the clock from the network.

## 0.7.0
- Rename: the roles `master` / `slave` are now `child` / `parent` (the unit in the child's room and the unit with the
  parent), because the parent unit has the control and the child unit only sends. No change in behaviour. Everywhere:
  the role in `config.json` and in the role menu / chooser, `app/child.py` and `app/parent.py` (were `master.py`,
  `slave.py`), the settings sections `child` and `parent`, `wifi.child_ip` (was `master_ip`), the serial and
  `events.csv` tags (`[child]`, `[parent]`, `child,...`, `parent,...`), `deploy.py <port> child|parent`, the docs and
  the tests. The wire protocol is unchanged, so a 0.6.x unit still talks to a 0.7.0 unit.
- A `config.json` written with the old names still works: the old role names, the sections `master` / `slave` and
  `wifi.master_ip` are translated when the file is loaded (tests/test_names.py). `deploy.py` also still accepts
  `master` / `slave` as the role and removes the old `lib/app/master.py` and `slave.py` from the board.
- Old lines in an existing `events.csv` keep the old tags. The history of this file below keeps the old names.

## 0.6.4
- Parent unit: after the child unit restarted, the two stayed at NO LINK for minutes (found while redeploying).
  Cause not proven (no serial output of that moment); likely a stale association or a driver stuck refusing
  connect(). Now: the parent counts how long it hears nothing from the child. After 20 s it restarts its WiFi
  interface from scratch (the way start-up does), whatever `isconnected()` says, and again every 30 s while the
  silence lasts. A healthy link is never touched. New serial lines: `[net] WiFi connection lost, reconnecting`,
  `[net] nothing heard from the other unit for N s: restarting the WiFi interface`.
- The 3-tap sound switch needed several tries on the board: every tap redrew the screen (about 200 ms, BOOT is not
  read meanwhile). A tap on the status screen now only restarts its timer, and the allowed gap between taps is
  1200 ms (`ui.mute_gap_ms`, was 800).
- UNVERIFIED on the boards. Expected time to find the child again after a restart: about 10 to 40 s.

## 0.6.3
- Parent unit: BOOT on the bell screen now also STOPS THE VOICE of that alert (before, only the screen went dark and
  the audio played to the end). The rest of that stream is dropped; the next alert plays normally.
- Parent unit: 3 quick BOOT taps (each within `ui.mute_gap_ms` = 800 ms of the one before) switch the sound OFF or ON.
  OFF = no voice and no beeps (no-link beeps, test alarm). The bell screen still shows. The state is remembered in
  `state.json` (`sound_off`), also after a restart. A short SOUND OFF / SOUND ON screen confirms it, ON gives one
  beep, and the status screen shows an amber `SOUND OFF` line at the top for as long as it is off. Not active in the
  menu screens, and not on the child unit.
- UNVERIFIED on the boards: the confirmation screen and the position of the SOUND OFF line; whether 800 ms feels right.

## 0.6.2
- No-link alarm (found in the first hardware test): a BOOT press now ACKNOWLEDGES it until the link changes. Before, it
  muted the beeps for 5 minutes and they came back in a loop; a press on the status screen did nothing. Now:
  any press while the link is down silences the beeps, a press during the beeps stops them at once (the beep loop checks
  the button), and the beeps return only after the link came back and was lost again (new full-screen alarm).
  The `ui.mute_s` setting is gone.
- UNVERIFIED on the boards.

## 0.6.1
- Fix (found in the first hardware test): the ready beep (a single beep) was inaudible, and the first beep of an alarm
  too: the speaker amplifier needs more than 160 ms to wake up. `Audio.beep()` now plays 300 ms of silence
  (`lead_frames=15`) after switching the amplifier on, before the first tone. Every beep starts 300 ms later.
- UNVERIFIED on the boards: that 300 ms is enough (raise `lead_frames` if the first beep is still weak).

## 0.6.0
- The child unit stays dark and silent after ANY automatic restart or crash loop (no chooser, no blink, no beep).
  To avoid "looks bricked":
  - a BOOT tap on the child unit's status screen now shows how this run started, at the bottom: `STARTED BY A PERSON`,
    `RESTART: CRASH X2`, `RESTART: NO CLEAN STOP`, `RESTART: OTHER`;
  - the child unit reports "I restarted by myself" (and the crashes in a row) in every heartbeat (appended after the
    version; older units ignore it). The parent's status screen then shows an amber `CHILD RESTARTED` (`X3`) line until
    a person restarts the child unit, and the parent logs/prints it once. The status screen is redrawn when this (or the
    other unit's version) arrives, so it is right even when it opened together with the link.
- Not covered: a crash loop before the app starts (or a watchdog / hardware reset that runs no code): then nothing can
  be shown. If a unit does not answer for a minute, connect it to the computer.
- UNVERIFIED on the boards: the amber and gray lines' position on the status screen.

## 0.5.0
- Boot chooser: hold BOOT for 2 s while the start-up screen says `HOLD BUTTON 2 S: CHOOSE ROLE` (a 3 s window after
  READY; nothing of the role has started yet, so it works whatever the role's code does) to pick MASTER / SLAVE / PLAY.
  Same list and confirmation as the ROLE menu; choosing the current role, BACK, or no answer for 2 minutes carries on
  with the role in `config.json`.
- Crash loop: after 3 crashes in a row the chooser appears instead of starting the same role once more, right after the
  CONFIG step. NOT on the child unit: it stays dark and silent in a crash loop too (the parent unit's "no link" alarm
  is the signal; a person power-cycles the child unit to get the start-up screen and the chooser).
  A run of one minute ends the loop.
  The count lives in the RTC marker (now 7 bytes; units that still have the old marker simply start from 0) and is
  printed and logged at every boot (`crashes=`).
- The watchdog now starts after the chooser window (the chooser may wait for minutes).
- Config (`ui`): `chooser_window_s` (3, 0 = no chooser at start-up), `chooser_hold_s` (2), `chooser_timeout_s` (120),
  `crash_limit` (3, 0 = never).
- UNVERIFIED on the boards: holding the button for 2 s right after power-up, the chooser screens, crash counting after
  real crashes and watchdog restarts.

## 0.4.0
- Role switching from the menu. Parent unit: MENU > ROLE (the menu now has 6 items). Play mode: hold the button
  while it is idle > VOLUME, SPEED, ROLE, EXIT. ROLE lists MASTER / SLAVE / PLAY / BACK, asks for confirmation
  (hold = yes, tap = no), writes `config.json`, and restarts the board (marked as started by a person, so the start-up
  screen shows).
- `config.json` is changed safely: only the `role` key, the old file kept as `config.json.bak`, the new text written to
  `config.json.new`, read back, then renamed over the old file. A file that cannot be parsed is never overwritten.
  `config.load()` falls back to `config.json.new` if a switch was cut off between removing and renaming.
- The child unit (master) still has no menu: a toddler cannot switch its role.
- Play mode: the button works (long press = menu, tap = wake the screen); the menu opens only when no clip is being
  recorded and the microphone is closed meanwhile. SPEED (0.75 / 1.0 / 1.4) is remembered in `state.json`.
- Shared pieces moved to `lib/ui/menu.py` (button, VOLUME action, role switch).
- UNVERIFIED on the boards: the menu and confirmation screens, the restart, the play menu.

## 0.3.0
- Start-up screen (name, version, role, steps CONFIG / AUDIO / NETWORK / READY), then the ready screen for `ui.ready_s`
  (4) seconds, then the status screen on the parent unit. Every step is also printed with its time (`[boot] +123 ms`).
- The panel is opened once in `main.py` and shared with the HUD / play screen (no double initialisation).
- Child unit (master): stays DARK after an automatic restart (crash, watchdog, reset button) so a 3 a.m. restart never
  lights the room. It lights only when a person started it. Decided from an RTC-memory marker plus
  `machine.reset_cause()`; both raw values are printed and logged at every boot (`boot,...,prev=,cause=,manual=`).
  `pc/deploy.py` and `pc/versions.py` mark their restarts as "manual".
- One short ready beep when a person switches a unit on (`ui.boot_beep`). Never after an automatic restart.
- `ui.boot_screen`: `auto` (default) | `always` | `never` overrides the decision.
- The slave no longer waits up to 15 s for WiFi at power-up: its screen and button work at once and the NETWORK step
  shows SEARCHING.
- UNVERIFIED on the boards: what each kind of reset reports, whether RTC memory survives them, the screen layout.

## 0.2.0
- Renamed to Xtalkie (code, docs, boot message). Default WiFi name is now `xtalkie` (was `babymon`):
  a board whose `config.json` still names `babymon` will not find one on the default.
- Software version: `lib/version.py`; shown at boot, in the log (`boot,...,ver=`), and on the status screen.
- The units tell each other their version (appended to HELLO and HB; older units ignore it). The status screen
  shows an amber `<OTHER> HAS <version>` line when the versions differ.
- `pc/deploy.py` stamps the commit on the board; `pc/versions.py` lists the version and role of connected boards.

## 0.1.0 (git tag `live-test-1`, shown as "unknown" by `pc/versions.py`)
- Baby monitor: master / slave, snore-aware gate, alerts, menu, live test, volume and MIC levels, link-loss alarm.
- WiFi start fix (`Wifi Internal State Error`).
- Play mode (one board, records and replays voice clips); not yet tried on a board.

#!/usr/bin/env bash
# firmware/build-ws28b.sh -- builds the lvgl_micropython firmware for the Waveshare ESP32-S3-Touch-LCD-2.8B.
#
#   firmware/build-ws28b.sh [DIR]
#
# DIR is the lvgl_micropython clone (cloned there when missing; default ~/Developer/lvgl_micropython). The recipe is the one the
# 2.8B has been developed with, plus the Montserrat fonts the UI uses (ui/lvgl_screens.py FONT_SIZES), so that no text has to be
# scaled up (slow and blurry: firmware/README.md has the measurements).
# Environment:  IRAM_SAFE=1   EXPERIMENTAL, off by default: also put the RGB screen's interrupt handlers in IRAM (so that a flash
#                             write cannot crash the chip while the screen runs). The first build with it crashed the chip when the
#                             screen started, so it stays off until that is understood.
#               BASELINE=1    rebuild the firmware this project was FIRST developed with: no extra fonts, no IRAM setting (and undo
#                             this script's edits to the clone). The way back if a build with the changes misbehaves.
#               PARTITION_SIZE=0x...   fix the application partition (see lvgl_micropython's README, --partition-size);
#                                      without it the build resizes the partition to fit, which moves the filesystem
# The first run of lvgl_micropython clones MicroPython (and ESP-IDF) into lib/: if they are not there yet, this builds once
# so that they exist, adds the settings, and builds again. It takes a while; later runs are faster.
# The firmware that was in build/ is kept as build/previous_ws28b_<date-time>.bin before the build overwrites its file.
set -eu

COMMIT="d2d2646"                                   # the lvgl_micropython commit this project was developed with
FONTS="20 24 28 32 40 48"                          # sizes in ui/lvgl_screens.py FONT_SIZES that the stock build lacks (12, 14, 16 it has)
IRAM_LINES="CONFIG_LCD_RGB_ISR_IRAM_SAFE=y
CONFIG_GDMA_ISR_IRAM_SAFE=y
CONFIG_GDMA_CTRL_FUNC_IN_IRAM=y"
BUILD_ARGS="esp32 BOARD=ESP32_GENERIC_S3 BOARD_VARIANT=SPIRAM_OCT --flash-size=16 DISPLAY=st7701 INDEV=gt911"
DIR="${1:-$HOME/Developer/lvgl_micropython}"
SDKCONFIG_BASE="lib/micropython/ports/esp32/boards/sdkconfig.base"
RESULT_SDKCONFIG="lib/micropython/ports/esp32/build-ESP32_GENERIC_S3-SPIRAM_OCT/sdkconfig"
WANT_IRAM="${IRAM_SAFE:-0}"
BASELINE="${BASELINE:-0}"
UDP_MBOX="${UDP_MBOX:-32}"                         # packets the UDP receive queue holds; ESP-IDF's default is 6 (see below)

say() { printf '\n== %s\n' "$*"; }
die() { printf 'build-ws28b: %s\n' "$*" >&2; exit 1; }

command -v git >/dev/null || die "git is needed"
command -v python3 >/dev/null || die "python3 is needed"
command -v perl >/dev/null || die "perl is needed"

if [ ! -d "$DIR" ]; then
  say "cloning lvgl_micropython into $DIR"
  git clone https://github.com/lvgl-micropython/lvgl_micropython "$DIR"
fi
cd "$DIR"

say "lvgl_micropython at $COMMIT"
if [ "$(git rev-parse --short HEAD)" != "$COMMIT" ]; then
  git checkout "$COMMIT" || die "could not check out $COMMIT (local changes in $DIR? this script's own edits are fine: commit or stash the rest)"
fi

if [ "$BASELINE" = "1" ]; then
  say "BASELINE: the firmware this project was first developed with (no extra fonts, no IRAM setting)"
  for s in $FONTS; do
    perl -pi -e "s/^(#define LV_FONT_MONTSERRAT_$s\\s+)1\\b/\${1}0/" lib/lv_conf.h
  done
  WANT_IRAM=0
  UDP_MBOX=6                                       # the stock value: the baseline is the firmware as it was first built
else
  say "fonts: Montserrat $FONTS"
  for s in $FONTS; do
    perl -pi -e "s/^(#define LV_FONT_MONTSERRAT_$s\\s+)0\\b/\${1}1/" lib/lv_conf.h
    grep -Eq "^#define LV_FONT_MONTSERRAT_$s[[:space:]]+1\b" lib/lv_conf.h || die "could not switch on LV_FONT_MONTSERRAT_$s in lib/lv_conf.h"
  done
fi

PARTITION_ARG=""
if [ -n "${PARTITION_SIZE:-}" ]; then
  PARTITION_ARG="--partition-size=$PARTITION_SIZE"
fi

# the IRAM lines are either in sdkconfig.base (IRAM_SAFE=1) or not (the default): earlier runs of this script may have added them
set_iram() {
  [ -f "$SDKCONFIG_BASE" ] || return 0
  if [ "$WANT_IRAM" = "1" ]; then
    say "sdkconfig: the RGB screen's interrupt handlers in IRAM (experimental)"
    printf '%s\n' "$IRAM_LINES" | while IFS= read -r line; do
      grep -qxF "$line" "$SDKCONFIG_BASE" || printf '%s\n' "$line" >> "$SDKCONFIG_BASE"
    done
  else
    printf '%s\n' "$IRAM_LINES" > "/tmp/xtalkie-iram-lines.$$"
    grep -vxFf "/tmp/xtalkie-iram-lines.$$" "$SDKCONFIG_BASE" > "$SDKCONFIG_BASE.tmp" || true
    mv "$SDKCONFIG_BASE.tmp" "$SDKCONFIG_BASE"
    rm -f "/tmp/xtalkie-iram-lines.$$"
  fi
}

# The queue lwIP keeps for a UDP socket while the program is busy: 6 packets by default = 120 ms of audio at 50 packets a second, and only
# 30 ms of an alert's pre-roll burst (up to 200 a second). A screen redraw takes 50 to 150 ms, so packets were lost whenever one fell
# in a stream (tools: the parent's 10 s status line, "loop<=" next to "lost"). 32 packets hold 160 ms of a burst and 640 ms of a stream.
set_udp() {
  [ -f "$SDKCONFIG_BASE" ] || return 0
  grep -v '^CONFIG_LWIP_UDP_RECVMBOX_SIZE=' "$SDKCONFIG_BASE" > "$SDKCONFIG_BASE.tmp" || true
  mv "$SDKCONFIG_BASE.tmp" "$SDKCONFIG_BASE"
  if [ "$UDP_MBOX" != "6" ]; then
    say "sdkconfig: the UDP receive queue holds $UDP_MBOX packets (the default is 6)"
    printf 'CONFIG_LWIP_UDP_RECVMBOX_SIZE=%s\n' "$UDP_MBOX" >> "$SDKCONFIG_BASE"
  fi
}

if [ ! -f "$SDKCONFIG_BASE" ]; then
  say "MicroPython is not in lib/ yet: building once so that it is (the sdkconfig lines need it); then again with them"
  python3 make.py $BUILD_ARGS $PARTITION_ARG || true
  [ -f "$SDKCONFIG_BASE" ] || die "lib/micropython is still missing after the first build: read its output above"
fi
set_iram
set_udp

# ESP-IDF keeps an sdkconfig it generated before and only adds NEW defaults to it: a setting taken out of the defaults (or put in)
# would not reach the build. When the generated file disagrees with what was asked for, remove it so that it is generated again.
if [ -f "$RESULT_SDKCONFIG" ]; then
  HAS_IRAM=0
  grep -q "^CONFIG_LCD_RGB_ISR_IRAM_SAFE=y" "$RESULT_SDKCONFIG" && HAS_IRAM=1
  HAS_UDP="$(grep -E '^CONFIG_LWIP_UDP_RECVMBOX_SIZE=' "$RESULT_SDKCONFIG" | head -n 1 | cut -d= -f2)"
  if [ "$HAS_IRAM" != "$WANT_IRAM" ] || [ "$HAS_UDP" != "$UDP_MBOX" ]; then
    say "the sdkconfig of the last build disagrees with IRAM_SAFE=$WANT_IRAM / UDP_MBOX=$UDP_MBOX: removing it, so that it is generated again"
    rm -f "$RESULT_SDKCONFIG"
  fi
fi

OLD_BIN="build/lvgl_micropy_ESP32_GENERIC_S3-SPIRAM_OCT-16.bin"
if [ -f "$OLD_BIN" ]; then
  # the build overwrites its file: keep the firmware that is known to work, under a name the hosting script does not pick up
  KEEP="build/previous_ws28b_$(date -r "$OLD_BIN" +%Y-%m-%d_%H%M).bin"
  if [ ! -e "$KEEP" ]; then
    cp -p "$OLD_BIN" "$KEEP"
    say "the firmware built before is kept as $DIR/$KEEP"
  fi
fi

say "building"
python3 make.py $BUILD_ARGS $PARTITION_ARG

if [ "$WANT_IRAM" = "1" ]; then
  if grep -q "^CONFIG_LCD_RGB_ISR_IRAM_SAFE=y" "$RESULT_SDKCONFIG" 2>/dev/null; then
    say "checked: the build has CONFIG_LCD_RGB_ISR_IRAM_SAFE=y"
  else
    printf 'build-ws28b: WARNING: %s does not say CONFIG_LCD_RGB_ISR_IRAM_SAFE=y: the setting did not get in (look at the file)\n' "$RESULT_SDKCONFIG" >&2
  fi
elif grep -q "^CONFIG_LCD_RGB_ISR_IRAM_SAFE=y" "$RESULT_SDKCONFIG" 2>/dev/null; then
  printf 'build-ws28b: WARNING: %s still says CONFIG_LCD_RGB_ISR_IRAM_SAFE=y although it was not asked for: the old setting survived in the build directory (delete lib/micropython/ports/esp32/build-ESP32_GENERIC_S3-SPIRAM_OCT/sdkconfig and build again)\n' "$RESULT_SDKCONFIG" >&2
fi

say "done"
GOT_UDP="$(grep -E '^CONFIG_LWIP_UDP_RECVMBOX_SIZE=' "$RESULT_SDKCONFIG" 2>/dev/null | head -n 1 | cut -d= -f2)"
echo "the UDP receive queue of this build: ${GOT_UDP:-unknown} packets (asked for $UDP_MBOX)"
ls -l build/*.bin 2>/dev/null || true
echo "Flash it with the esptool line the build printed (it ends with:  write_flash ... --erase-all 0x0 <file>.bin ),"
echo "after a 'bin/xtalkie backup' of the unit if its logs matter: erasing the flash erases the files, so deploy again after it."

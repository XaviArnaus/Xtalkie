#!/usr/bin/env bash
# firmware/host-ws28b.sh -- put the firmware built by build-ws28b.sh into this repository (firmware/), with a note of how it was made.
#
#   firmware/host-ws28b.sh [DIR] [BIN]   DIR: the lvgl_micropython clone it was built in (default ~/Developer/lvgl_micropython)
#                                         BIN: the file to host (default: the newest build/lvgl_micropy_ESP32_GENERIC_S3-SPIRAM_OCT-16*.bin,
#                                         so a copy you renamed with a date is found too)
#
# Run it AFTER the build has been tried on the board (flashed, font_check, the screen coming up the three ways): a binary in the
# repository is a promise that it works. It writes firmware/ws28b_lcd_<date>.bin (the whole flash image: bootloader, partition
# table and application, flashed at offset 0) and firmware/ws28b_lcd_<date>.txt (what it is, how it was built, its checksum).
# The binary is about 3 MB and stays in the git history for good: host the ones you mean to keep.
set -eu

HERE="$(cd "$(dirname "$0")" && pwd)"
DIR="${1:-$HOME/Developer/lvgl_micropython}"
SRC="${2:-}"
if [ -z "$SRC" ]; then
  SRC="$(ls -t "$DIR"/build/lvgl_micropy_ESP32_GENERIC_S3-SPIRAM_OCT-16*.bin 2>/dev/null | head -n 1 || true)"
fi
STAMP="$(date +%Y_%m_%d)"
OUT="$HERE/ws28b_lcd_$STAMP.bin"
INFO="$HERE/ws28b_lcd_$STAMP.txt"
SDKCONFIG="$DIR/lib/micropython/ports/esp32/build-ESP32_GENERIC_S3-SPIRAM_OCT/sdkconfig"

die() { printf 'host-ws28b: %s\n' "$*" >&2; exit 1; }

[ -n "$SRC" ] && [ -f "$SRC" ] || die "no firmware found in $DIR/build: build it first with firmware/build-ws28b.sh (or name the file as the second argument)"
echo "hosting: $SRC"
[ ! -e "$OUT" ] || die "$OUT exists already (one a day: remove it or rename it first)"

if command -v shasum >/dev/null 2>&1; then
  SHA="$(shasum -a 256 "$SRC" | cut -d' ' -f1)"
else
  SHA="$(sha256sum "$SRC" | cut -d' ' -f1)"
fi
SIZE="$(wc -c < "$SRC" | tr -d ' ')"
LVGL_MP="$(git -C "$DIR" rev-parse --short HEAD)"
MP="$(git -C "$DIR/lib/micropython" describe --tags --always 2>/dev/null || echo unknown)"
FONTS="$(grep -E '^#define LV_FONT_MONTSERRAT_[0-9]+[[:space:]]+1\b' "$DIR/lib/lv_conf.h" | sed -E 's/#define LV_FONT_MONTSERRAT_([0-9]+).*/\1/' | tr '\n' ' ')"
IRAM="$(grep -E '^CONFIG_(LCD_RGB_ISR_IRAM_SAFE|GDMA_ISR_IRAM_SAFE|GDMA_CTRL_FUNC_IN_IRAM)=y' "$SDKCONFIG" 2>/dev/null | tr '\n' ' ')"
UDP="$(grep -E '^CONFIG_LWIP_UDP_RECVMBOX_SIZE=' "$SDKCONFIG" 2>/dev/null | head -n 1 | cut -d= -f2)"

cp "$SRC" "$OUT"
cat > "$INFO" <<EOF
ws28b_lcd_$STAMP.bin -- firmware of the Waveshare ESP32-S3-Touch-LCD-2.8B (built by firmware/build-ws28b.sh)

what:         MicroPython with LVGL, the RGB display driver (st7701) and the GT911 touch driver, 16 MB flash, 8 MB octal PSRAM
flash image:  the whole flash (bootloader, partition table, application): write it at offset 0, with --erase-all
sha256:       $SHA
size:         $SIZE bytes
lvgl_micropython commit:  $LVGL_MP
MicroPython:  $MP
Montserrat fonts switched on (px):  $FONTS
IRAM-safe screen interrupt (sdkconfig):  ${IRAM:-NOT SET}
UDP receive queue (sdkconfig):  ${UDP:-unknown} packets (the stock value is 6)
built:        $(date +%Y-%m-%d)

flash:        esptool --chip esp32s3 -p <port> -b 460800 --before default_reset --after hard_reset write_flash \\
                --flash_mode dio --flash_size 16MB --flash_freq 80m --erase-all 0x0 firmware/ws28b_lcd_$STAMP.bin
then:         bin/xtalkie deploy idle --board ws28b_lcd     (the flash was erased: the files have to be deployed again)
check:        bin/xtalkie run font_check
EOF

echo "hosted: $OUT"
echo "        $INFO"
echo "Commit both. The binary is about $((SIZE / 1024)) KB and stays in the history; the README's flashing line can point at it."

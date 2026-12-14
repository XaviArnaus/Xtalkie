# Firmware for the Waveshare ESP32-S3-Touch-LCD-2.8B

The 2.8B runs [lvgl_micropython](https://github.com/lvgl-micropython/lvgl_micropython) (MicroPython with LVGL and the RGB display
driver compiled in), not the firmware of the AMOLED units. `build-ws28b.sh` builds it the way this project needs it. A build that has
been tried on the board can be hosted in this folder (see the end).

```
firmware/build-ws28b.sh [DIR]            # DIR: your lvgl_micropython clone (cloned if missing)
```

Prerequisites on a Mac: `brew install cmake ninja python`, plus git and perl (both there already). Read lvgl_micropython's own
README once before the first build: it says not to run submodule commands, and to clone again instead of updating.

## What it changes, and why

The script starts from the build this project was developed with (lvgl_micropython `d2d2646`, MicroPython 1.27.0, ESP-IDF 5.5:
`make.py esp32 BOARD=ESP32_GENERIC_S3 BOARD_VARIANT=SPIRAM_OCT --flash-size=16 DISPLAY=st7701 INDEV=gt911`) and adds:

1. **Montserrat 20, 24, 28, 32, 40 and 48** (the stock build has 12, 14 and 16). `ui/lvgl_screens.py` uses exactly the sizes in
   `FONT_SIZES` (16, 20, 24, 28, 32, 40, 48). Measured on the board (`tools/lcd_ui_bench.py`, 240 MHz):

   | | cost on top of an empty screen (~35 ms) |
   |---|---|
   | a label in a real font | about 3 ms |
   | a label scaled x1.5 (24 px from the 16 px font) | about 25 ms |
   | a label scaled x2.5 (40 px) | about 57 ms |
   | boxes, rounded boxes, buttons, progress bars, the circle, the check / cross / bell icons | 5 to 30 ms for the whole group |

   The status screen had about 8 scaled labels (270 ms to draw), the menu 7 (260 ms). With real fonts they took about a third
   (measured after this build, same tool, 240 MHz):

   | | scaled fonts (before) | real fonts (now) |
   |---|---|---|
   | 8 labels, 24 px | 230 to 270 ms | 58 to 78 ms |
   | 8 labels, 40 px | 490 to 520 ms | 75 to 109 ms |
   | the bell screen | 130 to 178 ms | 47 to 87 ms |
   | the parent's status screen | 270 to 292 ms | 103 to 138 ms |
   | the menu (7 buttons) | 258 to 290 ms | 99 to 118 ms |

   Scaled text is also blurry beyond x2. Flash cost: about 280 KB; the build resizes the application partition by itself.
2. **(Experimental, off by default: `IRAM_SAFE=1`)** the RGB screen's interrupt handlers in IRAM (`CONFIG_LCD_RGB_ISR_IRAM_SAFE`,
   `CONFIG_GDMA_ISR_IRAM_SAFE`, `CONFIG_GDMA_CTRL_FUNC_IN_IRAM`, appended to `lib/micropython/ports/esp32/boards/sdkconfig.base`).
   The idea was that a flash write (a deploy, a log line) disables the cache for a moment and an interrupt handler that lives in the
   flash would crash the chip; a deploy that dropped its connection halfway looked like that. **That suspicion was wrong**: the
   dropped deploy was the soft-reboot crash described below. And **the first build with the option crashed the chip every time the
   screen started**: `tools/lcd_steps.py` (which prints a line before each step of the screen's start-up) stopped at "the RGB panel
   is created and started" (`data_bus.init`, i.e. `esp_lcd_new_rgb_panel`), and the USB port vanished with the chip. The same build
   without the option passes every step. The default build leaves it out, and the script removes the lines (and the stale generated
   `sdkconfig`).
3. **The UDP receive queue holds 32 packets instead of 6** (`CONFIG_LWIP_UDP_RECVMBOX_SIZE`, in the same `sdkconfig.base`; `UDP_MBOX=<n>`
   changes it, and the build prints the value it really got). It is how many incoming packets lwIP keeps for a UDP socket while the
   program is busy elsewhere. The child's audio is 50 packets a second and the start of an alert is a burst of up to 200 a second (the
   pre-roll), so 6 packets are 120 ms of a stream but only 30 ms of a burst, while one redraw of the parent's screen takes 50 to
   150 ms. Measured on the parent (its 10 s status line shows `lost`, `loop<=` = the longest pause of its loop, and the WiFi signal):
   with 6, 5 to 11 % of the frames were lost, 13 to 20 of them at the start of every alert, always in the windows where `loop<=` was
   about 100 ms and with a good signal (-50 to -60 dBm), so not the radio; with 32, **0 frames lost** in a Live Test and about eight
   alert streams, `loop<=` unchanged. The cost is memory for the queued packets, roughly 25 KB at most while it is full. A changed
   setting needs a full rebuild, and the script removes a generated `sdkconfig` that disagrees with it.

Things that were measured and are NOT the problem, so they are not changed: the PSRAM already runs at 80 MHz (octal), and the
pixel clock (12, 8 or 6 MHz) makes no difference to how long a screen takes to draw.

The script also keeps the firmware that was in `build/` (as `build/previous_ws28b_<date-time>.bin`), and `BASELINE=1` rebuilds the
firmware the project started with (no extra fonts, no IRAM setting, a UDP queue of 6).

## A known limitation of this firmware: `RGBBus.deinit()` crashes the chip

Whatever is done in Python, calling `lcd_bus.RGBBus.deinit()` kills the chip (tested with LVGL's refresh timer stopped and with the
driver already deleted: it still did; the cause is in the firmware's C code, perhaps a frame buffer released twice). MicroPython's
soft reboot runs every object's `__del__`, including the bus's, which calls `deinit`. So **the first connection of mpremote or Thonny
after a screen program has run restarts the chip** (the USB port vanishes: `OSError: Device not configured`, or "could not enter raw
repl"), and the next connection works. That also explains a deploy that dropped halfway through the copy, and a screen that failed to
start on top of one that was still alive.

What copes with it: `bin/xtalkie run` waits and runs the tool once more; `bin/xtalkie deploy` waits for the board and goes on; the
app itself never soft-reboots (its restarts are chip-level: `machine.reset()` followed by `clean_start()`'s deep-sleep hop). A fix
would be a patch to `ext_mod/lcd_bus/esp32_src/rgb_bus.c` (its `deinit`) and a rebuild: not done, because only the development
workflow suffers.

## After building

1. `bin/xtalkie backup` for a unit whose logs matter. Flashing with `--erase-all` erases the files on the board.
2. Flash with the `esptool` line the build prints at the end (`... write_flash ... --erase-all 0x0 build/lvgl_micropy_ESP32_GENERIC_S3-SPIRAM_OCT-16.bin`).
   Keep the previous binary somewhere, in case: flash it the same way to go back. (`build-ws28b.sh` copies the firmware that was
   in `build/` before the build to `build/previous_ws28b_<date>.bin`; name the new one yourself if you want to keep it, as the build
   overwrites its file.)
3. `bin/xtalkie deploy idle --board ws28b_lcd`, then check:
   - `bin/xtalkie run font_check` says `OK: every text size the screens use has a real font`;
   - `bin/xtalkie run lcd_ui_bench` again: the lines with scaled text (24 and 40 px) should now cost about as much as the 16 px line,
     and `bin/xtalkie run lcd_ui_demo` should draw the status screen and the menu in about a third of the time;
   - the screen still comes up after a software restart, a RESET and a power-up (`clean_start()` is unaffected, but check);
   - the build's last lines say `the UDP receive queue of this build: 32 packets (asked for 32)`; on a deployed parent, the 10 s status
     lines keep `lost` near 0 through a Live Test and a few alerts.
4. To test the interrupt change: deploy while a screen tool runs as `main.py` (`bin/xtalkie run lcd_touch_test --boot`, then deploy
   again, a few times). Before the change a deploy dropped the connection now and then.

## Hosting the binary in the repository

The AMOLED units' firmware lives here as `firmware_2026_05_02.bin`. The 2.8B's can too, once it has been tried on the board:

```
firmware/host-ws28b.sh [DIR]
```

It copies the build to `firmware/ws28b_lcd_<date>.bin` (about 3 MB: the whole flash image) and writes `ws28b_lcd_<date>.txt` next to it
(what it is, the lvgl_micropython commit, the fonts, the IRAM setting and the UDP queue that are really in it, the checksum, the flashing line). Run
it only after `font_check` says OK and the screen comes up after a software restart, a RESET and a power-up. The file stays in the
git history for good, so host the builds you mean to keep. (If the repository grows too much, a GitHub release is the other place for it.)

Flashing from the repository, for a new unit or to go back (the flash is erased, so deploy again afterwards):

```
esptool --chip esp32s3 -p <port> -b 460800 --before default_reset --after hard_reset write_flash \
  --flash_mode dio --flash_size 16MB --flash_freq 80m --erase-all 0x0 firmware/ws28b_lcd_<date>.bin
bin/xtalkie deploy idle --board ws28b_lcd
```

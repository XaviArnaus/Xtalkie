# ui/states.py -- the screens (states) of the HUD. A module of its own so that the input side (ui/inputs.py) can name them
# without importing the HUD. ui/hud.py re-exports them (ui.hud.OFF, ...).
OFF, STATUS, ALARM, LINKLOST, MENU, TEST, PREVIEW, BOOT, ROLE, NOTE = 0, 1, 2, 3, 4, 5, 6, 7, 8, 9

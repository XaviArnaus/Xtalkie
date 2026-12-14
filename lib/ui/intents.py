# ui/intents.py -- what a person wants from the unit, whatever device they use to say it (the BOOT button, a touch screen).
#
# The HUD understands intents only (Hud.apply); input devices turn their own gestures into intents. What an intent does
# depends on the screen that is up, and an intent that makes no sense there is ignored.
WAKE = "wake"            # light the status screen (from dark, from the start-up screen, from a note)
MENU = "menu"            # open the menu (parent unit)
SLEEP = "sleep"          # put the status screen out (child unit)
KEEP = "keep"            # stay on the status screen a while longer
SOUND = "sound"          # switch the parent unit's sound off / on
DISMISS = "dismiss"      # the bell screen: stop the voice and go dark
ACK = "ack"              # the no-link screen: silence the beeps and go dark
NEXT = "next"            # menu / role list: the next item; at the confirmation: NO
SELECT = "select"        # menu / role list: the chosen item; at the confirmation: YES
BACK = "back"            # leave this screen (test and preview: back; menu: dark; role list: cancel)
PICK = "pick"            # menu / role list, with an index: choose that item directly (a touch screen has no cursor to step)

# helpers/sensitivity.py -- the child unit's sensitivity levels (MIC 1..5 in the parent's menu), shared by the child (its gate) and the
# parent (what a live test compares the microphone's level with).
#
# level -> (activity threshold above the room floor in dB, limit for sharp sounds such as claps in dB)
SENS = {1: (20.0, 55.0), 2: (15.0, 48.0), 3: (12.0, 42.0), 4: (10.0, 38.0), 5: (8.0, 34.0)}


def threshold_db(floor_db, level):
    """The level (dB, the child's own scale) a sound has to reach for the child to open its gate: the room floor plus the activity
    threshold of the sensitivity level. None when either is not known."""
    try:
        return float(floor_db) + SENS[int(level)][0]
    except (TypeError, ValueError, KeyError):
        return None

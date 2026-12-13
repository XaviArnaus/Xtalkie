# boards/__init__.py -- which hardware this unit runs on.
#
# One package per board in lib/boards/<name>/ (ws18_amoled, ws28b_lcd, ...). Every board package offers the same
# kind of things: constants for its pins and screen (BOOT, LCD_W, LCD_H, ...), i2c(), and sub-modules such as
# display, audio and rtc. A board that does not have one of them simply has no such module.
#
#   import boards
#   board = boards.get()                  # the package of the selected board
#   Audio = boards.load("audio").Audio    # a sub-module of that same board
#
# Nothing is chosen by magic: the name comes from config.json ("board", default in helpers/config.py), is resolved
# once, and asking later for a different board is an error. An unknown name raises ImportError.
_name = None
_board = None


def get(name=None):
    """The package of the selected board. name=None: the "board" key of config.json."""
    global _name, _board
    if _board is not None:
        if name is not None and name != _name:
            raise ValueError("board is already '%s', not '%s'" % (_name, name))
        return _board
    if name is None:
        from helpers import config
        name = config.load()["board"]
    _board = __import__("boards." + name, None, None, ("_",))
    _name = name
    return _board


def name():
    """Name of the selected board (loads it first when nothing was selected yet)."""
    get()
    return _name


def load(sub):
    """A sub-module of the selected board, e.g. load("display"). ImportError when this board has no such module."""
    get()
    return __import__("boards.%s.%s" % (_name, sub), None, None, ("_",))


def _reset():
    """For the host-side tests only: forget the selected board."""
    global _name, _board
    _name = None
    _board = None

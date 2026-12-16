"""One palette for every figure and chart in the visualizer.

Colour is assigned by the job it does and never reused for another job:

* ROLE_COLOR  - which KIND of thread a token is (identity)
* STATE_STYLE - what a philosopher is doing (state); always shown together
                with the word, so the colour never carries meaning alone
"""

# ink and chrome
INK = "#0f172a"         # primary text
INK2 = "#5b6677"        # secondary text, axis labels
GRID = "#e2e8f0"        # hairlines, card borders
AXIS = "#c3ccd9"        # baselines, dashed outlines
SURFACE = "#ffffff"     # figure background
PLANE = "#f3f6fb"       # quiet fill for lanes and the table top
BRAND = "#2563eb"       # buttons, selection, links (never used for data)

FONT = "system-ui, -apple-system, 'Segoe UI', sans-serif"
MONO = "ui-monospace, 'Cascadia Code', Consolas, 'Courier New', monospace"

BLUE, ORANGE, VIOLET = "#257de0", "#f47230", "#6a4ce2"

# thread tokens
ROLE_COLOR = {
    "producer": BLUE,
    "consumer": ORANGE,
    "t1": BLUE,
    "t2": ORANGE,
    "philosopher": VIOLET,
    "other": VIOLET,
}

# philosopher states: (fill, text colour on that fill, word)
STATE_STYLE = {
    "T": ("#aab4c0", "#0f172a", "thinking"),
    "H": ("#f2a600", "#0b0b0b", "hungry"),
    "E": ("#008a17", "#ffffff", "eating"),
    "X": ("#dc3c3d", "#ffffff", "deadlocked"),
}

GOOD, BAD = "#008a17", "#dc3c3d"     # outcome of a run; always shown with words

# accent used for each kind of step in the explanation banner: (colour, tag)
KIND_STYLE = {
    "start": (INK2, "START"),
    "act": (INK2, "STEP"),
    "enter": (VIOLET, "ENTER"),
    "exit": (VIOLET, "EXIT"),
    "block": (ORANGE, "BLOCKED"),
    "wait": ("#d28e05", "WAIT"),
    "signal": (BLUE, "SIGNAL"),
    "P": (VIOLET, "wait( )"),
    "V": (BLUE, "signal( )"),
    "done": (INK2, "THREAD DONE"),
    "finished": ("#008a17", "FINISHED"),
    "deadlock": ("#dc3c3d", "DEADLOCK"),
}

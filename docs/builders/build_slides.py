"""Build docs/Topic05_Slides.pptx with PowerPoint itself (COM automation).

    python docs/builders/build_slides.py [png_dir]

A visual deck: every slide has one picture (a diagram, a state of our
visualizer, an app screenshot or a chart) and a few words; the talk itself is
in the speaker notes.  The pictures come from docs/figures/
(tools/make_figures.py) and docs/screenshots/ (tools/make_screenshots.py).

The deck is built on the presentation's theme and layouts: colours come from
the theme colour scheme, titles are layout placeholders, the footer and slide
number are layout placeholders, and the two result charts are native charts.
If png_dir is given, every slide is also exported there as a PNG for checking.
"""
import json
import re
import sys
import tempfile
import time
from pathlib import Path

import win32com.client as w
from PIL import Image, ImageChops

DOCS = Path(__file__).resolve().parent.parent
FIG, SHOT = DOCS / "figures", DOCS / "screenshots"
OUT = DOCS / "Topic05_Slides.pptx"
R = json.loads((DOCS / "results.json").read_text(encoding="utf-8"))

# ---- theme -----------------------------------------------------------------
THEME = {
    "dk1": "16202E", "lt1": "FFFFFF", "dk2": "14213D", "lt2": "F1F4F9",
    "accent1": "257DE0", "accent2": "F47230", "accent3": "6A4CE2",
    "accent4": "008A17", "accent5": "F2A600", "accent6": "DC3C3D",
    "hlink": "257DE0", "folHlink": "6A4CE2",
}
FONT, MONO = "Calibri", "Consolas"
# theme colour indexes (MsoThemeColorIndex)
TEXT, BG, DARK, TINT = 13, 14, 3, 16
BLUE, ORANGE, VIOLET, GREEN, AMBER, RED = 5, 6, 7, 8, 9, 10
MUTED = "5B6675"            # secondary text on white
PALE = "C5D0E0"             # secondary text on the dark slides
EDGE = "D5DDE9"             # thin outline of a picture frame
NIGHT = "0F172A"            # code cards, as in the visualizer
SNOW = "E2E8F0"             # text on a code card
W, H, MX = 960, 540, 48     # slide size and side margin, in points
TOP = 112                   # where content starts under the title
FOOTER = "CS-330 Operating Systems  |  Topic 05: Monitors  |  Group 17"


def bgr(hex_):
    return int(hex_[4:6] + hex_[2:4] + hex_[0:2], 16)


def paint(colour_format, spec):
    """spec is a theme colour index (int) or a hex string."""
    if isinstance(spec, int):
        colour_format.ObjectThemeColor = spec
    else:
        colour_format.RGB = bgr(spec)


# ---- drawing helpers -------------------------------------------------------
def text(slide, s, x, y, w_, h_, size=14, bold=False, colour=TEXT, font=None, align=1,
         anchor=1, name=None, after=0, line=None):
    """A text box with no inner margin.  Paragraphs are separated by \\r."""
    shp = slide.Shapes.AddTextbox(1, x, y, w_, h_)
    tf = shp.TextFrame
    tf.AutoSize = 0
    tf.WordWrap = -1
    tf.MarginLeft = tf.MarginRight = tf.MarginTop = tf.MarginBottom = 0
    tf.VerticalAnchor = anchor
    tr = tf.TextRange
    tr.Text = s
    tr.Font.Size = size
    tr.Font.Bold = -1 if bold else 0
    paint(tr.Font.Color, colour)
    if font:
        tr.Font.Name = font
    tr.ParagraphFormat.Alignment = align
    tr.ParagraphFormat.SpaceAfter = after
    if line:
        tr.ParagraphFormat.SpaceWithin = line
    shp.Left, shp.Top, shp.Width, shp.Height = x, y, w_, h_
    if name:
        shp.Name = name
    return shp


def style(shp, needle, bold=None, font=None, colour=None, size=None, every=False):
    """Restyle one occurrence (or every occurrence) of `needle` inside a text box."""
    tr = shp.TextFrame.TextRange
    found = tr.Find(needle)
    while found is not None:
        if bold is not None:
            found.Font.Bold = -1 if bold else 0
        if font:
            found.Font.Name = font
        if colour is not None:
            paint(found.Font.Color, colour)
        if size:
            found.Font.Size = size
        if not every:
            break
        found = tr.Find(needle, found.Start + found.Length - 1)
    return shp


def card(slide, x, y, w_, h_, fill=TINT, radius=0.06, name=None, line=None):
    shp = slide.Shapes.AddShape(5, x, y, w_, h_)            # rounded rectangle
    try:
        shp.Adjustments.SetItem(1, radius)                  # corner radius
    except Exception:                                       # noqa: BLE001
        pass
    shp.Fill.Solid()
    paint(shp.Fill.ForeColor, fill)
    if line is None:
        shp.Line.Visible = 0
    else:
        shp.Line.Visible = -1
        paint(shp.Line.ForeColor, line)
        shp.Line.Weight = 1.5
    shp.Shadow.Visible = 0
    if name:
        shp.Name = name
    return shp


def token(slide, cx, cy, label, fill=BLUE, r=13, size=12, ink=BG, ring=None, name=None):
    """The deck's motif: a thread token, also used as a numbered bullet."""
    if ring is not None:
        o = slide.Shapes.AddShape(9, cx - r - 5, cy - r - 5, 2 * r + 10, 2 * r + 10)
        o.Fill.Visible = 0
        o.Line.Visible = -1
        paint(o.Line.ForeColor, ring)
        o.Line.Weight = 2
        o.Shadow.Visible = 0
    shp = slide.Shapes.AddShape(9, cx - r, cy - r, 2 * r, 2 * r)
    shp.Fill.Solid()
    paint(shp.Fill.ForeColor, fill)
    shp.Line.Visible = 0
    shp.Shadow.Visible = 0
    tf = shp.TextFrame
    tf.MarginLeft = tf.MarginRight = tf.MarginTop = tf.MarginBottom = 0
    tf.WordWrap = 0
    tf.VerticalAnchor = 3
    tr = tf.TextRange
    tr.Text = str(label)
    tr.Font.Size = size
    tr.Font.Bold = -1
    paint(tr.Font.Color, ink)
    tr.ParagraphFormat.Alignment = 2
    if name:
        shp.Name = name
    return shp


def picture(slide, path, x, y, w_=None, h_=None, alt="", name=None):
    """Insert a picture at a given width or height, keeping its aspect ratio."""
    pw, ph = Image.open(path).size
    if w_ is None:
        w_ = h_ * pw / ph
    else:
        h_ = w_ * ph / pw
    shp = slide.Shapes.AddPicture(str(path), 0, -1, x, y, w_, h_)
    shp.AlternativeText = alt
    if name:
        shp.Name = name
    return shp, w_, h_


def arrow(slide, x1, y1, x2, y2, colour=MUTED, weight=1.75, head=True):
    ln = slide.Shapes.AddLine(x1, y1, x2, y2)
    paint(ln.Line.ForeColor, colour)
    ln.Line.Weight = weight
    if head:
        ln.Line.EndArrowheadStyle = 2
    return ln


def code(slide, s, x, y, w_, h_, size=12.5, colour=TEXT, name=None):
    shp = text(slide, s, x, y, w_, h_, size=size, colour=colour, font=MONO, name=name)
    shp.TextFrame.TextRange.ParagraphFormat.SpaceWithin = 1.0
    return shp


def numbered(slide, items, x, y, w_, step, fill=BLUE, head_size=15, body_size=14,
             head_colour=TEXT, body_colour=TEXT):
    """Rows of: token with a number, bold heading, one or two lines of text."""
    for k, (head, body) in enumerate(items):
        yy = y + k * step
        token(slide, x + 13, yy + 12, k + 1, fill=fill)
        shp = text(slide, head + "\r" + body, x + 38, yy, w_ - 38, step - 8, size=body_size,
                   colour=body_colour)
        first = shp.TextFrame.TextRange.Paragraphs(1)
        first.Font.Bold = -1
        first.Font.Size = head_size
        paint(first.Font.Color, head_colour)
        first.ParagraphFormat.SpaceAfter = 2


def pill(slide, x, y, w_, h_, label, fill=TEXT, ink=BG, size=12, bold=True, line=None,
         font=None, radius=0.5, name=None):
    """A rounded label with centred text."""
    card(slide, x, y, w_, h_, fill=fill, radius=radius, line=line, name=name)
    return text(slide, label, x + 6, y, w_ - 12, h_, size=size, bold=bold, colour=ink,
                font=font, align=2, anchor=3)


def framed(slide, path, x, y, w_=None, h_=None, alt="", name=None, pad=8):
    """A picture on a white card with a thin outline.  (x, y) is the card's corner and
    w_ / h_ the size of the picture inside it."""
    pw, ph = Image.open(path).size
    if w_ is None:
        w_ = h_ * pw / ph
    else:
        h_ = w_ * ph / pw
    shp = card(slide, x, y, w_ + 2 * pad, h_ + 2 * pad, fill=BG, radius=0.03, line=EDGE)
    shp.Line.Weight = 1
    picture(slide, path, x + pad, y + pad, w_=w_, alt=alt, name=name)
    return w_ + 2 * pad, h_ + 2 * pad


def eyebrow(slide, s, x, y, w_, colour=MUTED):
    """A small heading in capitals."""
    return text(slide, s.upper(), x, y, w_, 14, size=10.5, bold=True, colour=colour)


def notes(slide, s):
    slide.NotesPage.Shapes.Placeholders(2).TextFrame.TextRange.Text = s


def caption(slide, s, x=MX, y=478, w_=W - 2 * MX, colour=MUTED):
    return text(slide, s, x, y, w_, 16, size=11, colour=colour)


# ---- start PowerPoint ------------------------------------------------------
t0 = time.time()
app = w.DispatchEx("PowerPoint.Application")
app.Visible = True                       # native charts need a window
pres = app.Presentations.Add(WithWindow=True)
app.WindowState = 2                      # minimised
pres.PageSetup.SlideWidth, pres.PageSetup.SlideHeight = W, H
master = pres.SlideMaster


def _shutdown(exc_type, exc, tb):
    """Close PowerPoint if the script stops with an error, then report it."""
    import traceback
    traceback.print_exception(exc_type, exc, tb)
    try:
        pres.Saved = True
        pres.Close()
        app.Quit()
    except Exception:                                       # noqa: BLE001
        pass


sys.excepthook = _shutdown

# theme colours and fonts
scheme = master.Theme.ThemeColorScheme
for idx, key in enumerate(["dk1", "lt1", "dk2", "lt2", "accent1", "accent2", "accent3",
                           "accent4", "accent5", "accent6", "hlink", "folHlink"], start=1):
    scheme.Colors(idx).RGB = bgr(THEME[key])
master.Theme.ThemeFontScheme.MajorFont(1).Name = FONT
master.Theme.ThemeFontScheme.MinorFont(1).Name = FONT


def placeholders(layout):
    """{placeholder type: shape} for a layout."""
    return {s.PlaceholderFormat.Type: s for s in layout.Shapes if s.Type == 14}


def style_footer(layout, colour):
    ph = placeholders(layout)
    if 16 in ph:                                   # date: not used
        ph[16].Delete()
    if 15 in ph:                                   # footer text
        f = ph[15]
        f.Left, f.Top, f.Width, f.Height = MX, 506, 600, 18
        f.TextFrame.MarginLeft = 0
        f.TextFrame.TextRange.ParagraphFormat.Alignment = 1
        f.TextFrame.TextRange.Font.Size = 10
        paint(f.TextFrame.TextRange.Font.Color, colour)
    if 13 in ph:                                   # slide number
        n = ph[13]
        n.Left, n.Top, n.Width, n.Height = W - MX - 60, 506, 60, 18
        n.TextFrame.MarginRight = 0
        n.TextFrame.TextRange.ParagraphFormat.Alignment = 3
        n.TextFrame.TextRange.Font.Size = 10
        paint(n.TextFrame.TextRange.Font.Color, colour)


def style_title(layout, colour):
    t = layout.Shapes.Title
    t.Left, t.Top, t.Width, t.Height = MX, 30, W - 2 * MX, 62
    t.TextFrame.VerticalAnchor = 3
    t.TextFrame.MarginLeft = 0
    tr = t.TextFrame.TextRange
    tr.Font.Size = 36
    tr.Font.Bold = -1
    tr.ParagraphFormat.Alignment = 1
    paint(tr.Font.Color, colour)


# layout 1: title slide (dark)
L_TITLE = master.CustomLayouts(1)
L_TITLE.FollowMasterBackground = 0
L_TITLE.Background.Fill.Solid()
L_TITLE.Background.Fill.ForeColor.ObjectThemeColor = DARK
t = L_TITLE.Shapes.Title
t.Left, t.Top, t.Width, t.Height = 60, 120, 520, 96
t.TextFrame.VerticalAnchor = 4
t.TextFrame.MarginLeft = 0
t.TextFrame.TextRange.Font.Size = 66
t.TextFrame.TextRange.Font.Bold = -1
t.TextFrame.TextRange.ParagraphFormat.Alignment = 1
paint(t.TextFrame.TextRange.Font.Color, BG)
sub = placeholders(L_TITLE)[4]                     # subtitle
sub.Left, sub.Top, sub.Width, sub.Height = 60, 226, 500, 84
sub.TextFrame.MarginLeft = 0
sub.TextFrame.VerticalAnchor = 1
sub.TextFrame.TextRange.Font.Size = 20
sub.TextFrame.TextRange.ParagraphFormat.Alignment = 1
paint(sub.TextFrame.TextRange.Font.Color, PALE)
style_footer(L_TITLE, PALE)

# layout 6: title only (light) - the frame of every content slide
L_BODY = master.CustomLayouts(6)
style_title(L_BODY, TEXT)
style_footer(L_BODY, MUTED)

# layout 3: section header, turned into a dark title-only frame for the demo
L_DARK = master.CustomLayouts(3)
L_DARK.Name = "Title Only Dark"
L_DARK.FollowMasterBackground = 0
L_DARK.Background.Fill.Solid()
L_DARK.Background.Fill.ForeColor.ObjectThemeColor = DARK
for shp in [s for s in L_DARK.Shapes if s.Type == 14 and s.PlaceholderFormat.Type == 2]:
    shp.Delete()                                   # its body placeholder is not used
style_title(L_DARK, BG)
style_footer(L_DARK, PALE)


def add_slide(layout, title, section=None, footer=True):
    slide = pres.Slides.AddSlide(pres.Slides.Count + 1, layout)
    slide.Shapes.Title.TextFrame.TextRange.Text = title
    if section:
        pres.SectionProperties.AddBeforeSlide(slide.SlideIndex, section)
    hf = slide.HeadersFooters
    hf.Footer.Visible = -1 if footer else 0
    if footer:
        hf.Footer.Text = FOOTER
    hf.SlideNumber.Visible = -1 if footer else 0
    return slide


# ===========================================================================
# 1. Title
# ===========================================================================
s = add_slide(L_TITLE, "Monitors", section="Concept", footer=False)
placeholders(s)[4].TextFrame.TextRange.Text = (
    "A monitor with condition variables, a monitor built from semaphores and a "
    "dining-philosophers monitor in C, with an interactive visualizer")
text(s, "Topic 05  |  Group 17", 60, 356, 520, 24, size=18, bold=True, colour=BG)
text(s, "Muhammad Abdul Rehman Nosherwani  (526615)\rAiman Aslam  (529792)", 60, 388, 520, 46,
     size=16, colour=BG)
text(s, "CS-330 Operating Systems  |  Dr. Sana Nasim  |  Lab Engineer: Mr. Muhammad Ali",
     60, 456, 560, 20, size=13, colour=PALE)

# the motif: threads queue at a monitor that lets one of them in
mx, my, mw, mh = 690, 132, 214, 250
card(s, mx, my, mw, mh, fill="1D2D50", radius=0.08, line=BG, name="Monitor")
text(s, "MONITOR", mx + 18, my + 14, 150, 14, size=10.5, bold=True, colour=PALE)
token(s, mx + 44, my + 70, "P1", fill=BLUE, r=19, size=13, ring=BG)
text(s, "one thread\rinside", mx + 78, my + 54, 120, 34, size=13, colour=BG)
text(s, "SHARED DATA", mx + 18, my + 112, 150, 14, size=10.5, bold=True, colour=PALE)
for k in range(4):
    card(s, mx + 18 + k * 34, my + 130, 28, 28, fill="2B3F6B" if k > 1 else BLUE, radius=0.2)
text(s, "CONDITION QUEUE", mx + 18, my + 176, 170, 14, size=10.5, bold=True, colour=PALE)
card(s, mx + 18, my + 194, mw - 36, 40, fill="2B3F6B", radius=0.5)
token(s, mx + 40, my + 214, "C2", fill=ORANGE, r=15, size=11)
text(s, "asleep", mx + 64, my + 206, 80, 16, size=12, colour=PALE)
text(s, "ENTRY QUEUE", 604, my - 22, 90, 14, size=10.5, bold=True, colour=PALE)
for k, (lab, col) in enumerate([("C1", ORANGE), ("P2", BLUE), ("C3", ORANGE)]):
    token(s, 634, my + 30 + k * 44, lab, fill=col, r=17, size=12)
arrow(s, 656, my + 30, mx - 4, my + 30, colour=BG, weight=2)
notes(s, "Suggested speaker: Abdul Rehman.\n"
         "We are Group 17 and our topic is number 5, monitors. In the next twelve minutes we "
         "show the problem monitors solve, how they work, how we built them in C in three "
         "ways, and then we run everything live.")

# ===========================================================================
# 2. The problem
# ===========================================================================
s = add_slide(L_BODY, "Two threads, one counter: an update is lost")
pw_ = 760
_, pw, ph = picture(s, FIG / "diagram_race.png", (W - pw_) / 2, TOP - 6, w_=pw_,
                    name="Race diagram",
                    alt="Two threads each add one to a shared counter. Both read 5 and both "
                        "write 6, so one update is lost.")
why = [("A kernel shares everything", "Ready queues, buffers, file tables, free lists."),
       ("Semaphores are fragile", "One misplaced wait() or signal() breaks them."),
       ("The bug hides", "Only some schedules fail, so tests miss it.")]
cy0 = TOP - 6 + ph + 14
cw3 = (W - 2 * MX - 2 * 14) / 3
for k, (head_, body) in enumerate(why):
    x = MX + k * (cw3 + 14)
    card(s, x, cy0, cw3, 476 - cy0, name=f"Why {k + 1}")
    token(s, x + 28, cy0 + 28, k + 1, r=14)
    text(s, head_, x + 52, cy0 + 14, cw3 - 64, 28, size=15.5, bold=True, anchor=3)
    text(s, body, x + 18, cy0 + 50, cw3 - 34, 40, size=13.5)
notes(s, "Suggested speaker: Abdul Rehman.\n"
         "Two threads run count = count + 1. Each one reads, adds and writes. If both read "
         "before either writes, both write 6 and one increment is lost. This is a race "
         "condition. An operating system is full of shared data, so it needs a reliable way "
         "to stop this. Semaphores can do it, but the programmer must place every wait and "
         "signal correctly, and a mistake only shows up on some runs. We will make this "
         "happen live on page 1 of our visualizer.")

# ===========================================================================
# 3. What a monitor is
# ===========================================================================
s = add_slide(L_BODY, "A monitor lets one thread in at a time")
fw = 596
cw_, ch_ = framed(s, FIG / "monitor_anatomy.png", MX, TOP - 2, w_=fw, name="Monitor anatomy",
                  alt="A monitor drawn as a box. One producer thread runs inside. Other "
                      "threads wait in an entry queue. A consumer sleeps on the condition "
                      "queue not_empty.")
k_ = fw / 760                                        # the figure is 760 units wide
for num, (ux, uy) in enumerate([(190, 292), (640, 100), (692, 224)], start=1):
    token(s, MX + 8 + ux * k_, TOP + 6 + uy * k_, num, fill=VIOLET, r=12, size=12)
rx = MX + cw_ + 22
rw = W - MX - rx
parts = [("Entry queue", "Callers wait here while one thread is inside."),
         ("Private data", "Reached only through the monitor's procedures."),
         ("Condition queues", "wait() sleeps and gives up the monitor. signal() wakes one "
                              "sleeper.")]
for k, (head_, body) in enumerate(parts):
    yy = TOP + 2 + k * 92
    token(s, rx + 13, yy + 12, k + 1, fill=VIOLET)
    shp = text(s, head_ + "\r" + body, rx + 38, yy, rw - 38, 84, size=13.5)
    first = shp.TextFrame.TextRange.Paragraphs(1)
    first.Font.Bold = -1
    first.Font.Size = 16
    first.ParagraphFormat.SpaceAfter = 2
sy = TOP - 2 + ch_ + 12
sh = 476 - sy
card(s, MX, sy, W - 2 * MX, sh, fill=TINT, name="Takeaway")
text(s, "The programmer writes no lock and unlock calls: mutual exclusion comes with the monitor.",
     MX + 20, sy, W - 2 * MX - 40, sh, size=15.5, bold=True, align=2, anchor=3)
caption(s, "Figure drawn by our visualizer (page 2).  Concept: Operating System Concepts, "
           "10th ed., Section 6.7.", y=484)
notes(s, "Suggested speaker: Abdul Rehman.\n"
         "A monitor puts the shared data and the procedures that use it in one unit. Only one "
         "thread can be active inside: here P1. Everyone else waits in the entry queue, "
         "number 1, so mutual exclusion needs no effort from the programmer. The data, number "
         "2, can only be reached through the monitor. If a thread inside cannot continue, for "
         "example a consumer that finds the buffer empty, it calls wait on a condition "
         "variable, number 3. That puts it to sleep and releases the monitor in one step. "
         "Signal wakes one sleeper. Unlike a semaphore, a signal with nobody waiting is "
         "simply lost.")

# ===========================================================================
# 4. Hoare vs Mesa
# ===========================================================================
s = add_slide(L_BODY, "After signal(), who runs? Hoare vs Mesa")
_, pw, ph = picture(s, FIG / "diagram_hoare_mesa.png", (W - 780) / 2, 98, w_=780,
                    name="Hoare and Mesa",
                    alt="Left: Hoare, signal-and-wait. The woken thread C1 runs at once and "
                        "the signaller P1 waits. Right: Mesa, signal-and-continue. P1 keeps "
                        "running and C1 moves to the entry queue.")
half = (W - 2 * MX - 16) / 2
yy = 98 + ph + 8
for k, (who, rule, ours, col) in enumerate([
        ("Hoare", "the condition still holds:  if  is enough", "our semaphore monitor", ORANGE),
        ("Mesa", "re-check in a  while  loop", "our pthread monitor, and every real system",
         BLUE)]):
    x = MX + k * (half + 16)
    card(s, x, yy, half, 476 - yy, fill=TINT, radius=0.3, name=f"Rule {who}")
    pill(s, x + 8, yy + 6, 66, 476 - yy - 12, who, fill=col, size=13)
    shp = text(s, rule + "\r" + ours, x + 86, yy, half - 96, 476 - yy, size=12.5, anchor=3)
    shp.TextFrame.TextRange.Paragraphs(1).Font.Bold = -1
    paint(shp.TextFrame.TextRange.Paragraphs(2).Font.Color, MUTED)
notes(s, "Suggested speaker: Abdul Rehman.\n"
         "After a signal two threads could run inside, and only one may. Hoare's rule, "
         "signal-and-wait: the woken thread runs immediately and the signaller steps aside. "
         "The condition is guaranteed to hold, so an if is enough. Mesa's rule, "
         "signal-and-continue: the signaller keeps going and the woken thread must get the "
         "monitor again. Something may change before it runs, so it must test again in a "
         "while loop. We built one monitor of each kind. (OSC Section 6.7.1; Hoare 1974; "
         "Lampson and Redell 1980.)")

# ===========================================================================
# 5. Real systems
# ===========================================================================
s = add_slide(L_BODY, "Real systems have the same three parts")
systems = [
    ("Our monitor.h", "what our programs call", TEXT,
     ["monitor_enter()", "cond_wait()", "cond_signal()"]),
    ("POSIX threads on Linux", "the mutex sleeps in the kernel (futex)", None,
     ["pthread_mutex_lock()", "pthread_cond_wait()", "pthread_cond_signal()"]),
    ("Windows", "lock and condition variable", None,
     ["AcquireSRWLockExclusive()", "SleepConditionVariableSRW()", "WakeConditionVariable()"]),
    ("Java", "every object is a monitor", None,
     ["synchronized", "wait()", "notify()"]),
]
lab_w, cell_w, g = 196, 214, 8
heads = [("ENTER", BLUE), ("WAIT", ORANGE), ("SIGNAL", VIOLET)]
for j, (h_, col) in enumerate(heads):
    pill(s, MX + lab_w + g + j * (cell_w + g), TOP - 6, cell_w, 24, h_, fill=col, size=12)
row_h = 60
for k, (name_, note_, tone, cells) in enumerate(systems):
    y = TOP + 28 + k * (row_h + 10)
    ours = tone is not None
    shp = text(s, name_ + "\r" + note_, MX, y, lab_w - 6, row_h, size=11.5, colour=MUTED,
               anchor=3)
    first = shp.TextFrame.TextRange.Paragraphs(1)
    first.Font.Bold = -1
    first.Font.Size = 14.5
    paint(first.Font.Color, TEXT)
    for j, (cell, (_, col)) in enumerate(zip(cells, heads)):
        x = MX + lab_w + g + j * (cell_w + g)
        card(s, x, y, cell_w, row_h, fill=col if ours else TINT, radius=0.18,
             name=f"{name_} {heads[j][0].lower()}")
        text(s, cell, x + 8, y, cell_w - 16, row_h, size=12.5, bold=ours, font=MONO,
             colour=BG if ours else TEXT, align=2, anchor=3)
yy = TOP + 28 + len(systems) * (row_h + 10) + 2
card(s, MX, yy, W - 2 * MX, 476 - yy, fill=DARK, radius=0.3, name="Mesa rule")
shp = text(s, "All three follow the Mesa rule, so the wait sits in a loop:   "
              "while (!ready) wait();", MX + 20, yy, W - 2 * MX - 40, 476 - yy, size=14.5,
           colour=BG, align=2, anchor=3)
style(shp, "while (!ready) wait();", font=MONO, bold=True)
caption(s, "Operating System Concepts, 10th ed., Sections 7.2 to 7.4.  Linux futex(7).  "
           "Microsoft Learn: Condition Variables.", y=484)
notes(s, "Suggested speaker: Abdul Rehman.\n"
         "Monitors are not only in the textbook. Every row is a system and every column is "
         "one part of a monitor: a way in, a wait and a signal. The top row is our own "
         "interface. In C on Linux the pattern is a pthread mutex with a condition variable; "
         "both are built on the futex system call, so a thread enters the kernel only when it "
         "must sleep. Windows has SRW locks with condition variables. In Java every object is "
         "a monitor: synchronized gives the mutual exclusion and wait and notify are the "
         "condition variable. All three follow the Mesa rule, which is why their "
         "documentation says to wait in a loop.")

# ===========================================================================
# 6. Deadlock and the fix
# ===========================================================================
s = add_slide(L_BODY, "Dining philosophers: deadlock, and the fix")
TMP = Path(tempfile.mkdtemp(prefix="topic05_"))


def trimmed(path, pad=30):
    """A copy of a picture without its white margin."""
    im = Image.open(path).convert("RGB")
    box = ImageChops.difference(im, Image.new("RGB", im.size, "white")).getbbox()
    box = (max(box[0] - pad, 0), max(box[1] - pad, 0),
           min(box[2] + pad, im.width), min(box[3] + pad, im.height))
    out = TMP / ("trim_" + Path(path).name)
    im.crop(box).save(out)
    return out


half = (W - 2 * MX - 24) / 2
sides = [("Semaphore per chopstick", RED, FIG / "frame_table_deadlock.png",
          "Everyone holds one chopstick" + "\r" + "and waits for the next one.",
          "Five philosophers each hold one chopstick and wait for the next one in a circle."),
         ("Dining-philosophers monitor", GREEN, FIG / "frame_table_monitor.png",
          "pickup() gives both chopsticks or none:" + "\r" + "nobody waits while holding one.",
          "With the monitor two philosophers eat and a hungry one sleeps, holding nothing.")]
for k, (head_, col, img, line_, alt) in enumerate(sides):
    x = MX + k * (half + 24)
    pill(s, x, TOP - 8, half, 26, head_, fill=col, size=13.5, radius=0.3)
    img = trimmed(img)
    iw, ih = Image.open(img).size
    th = 296
    tw = th * iw / ih
    picture(s, img, x + (half - tw) / 2, TOP + 24, h_=th, name=head_, alt=alt)
    text(s, line_, x + 10, TOP + 24 + th + 4, half - 20, 44, size=14.5, align=2, anchor=3)
caption(s, "Both tables are drawn by our visualizer (page 3).  "
           "OSC 10th ed., Sections 7.1.3 and 8.3.1.", y=484)
notes(s, "Suggested speaker: Aiman.\n"
         "Five philosophers, five chopsticks. With one semaphore per chopstick every "
         "philosopher takes the left one and waits for the right one. Nobody can move: that "
         "is the picture on the left, a circular wait. The monitor removes hold and wait, one "
         "of the four conditions a deadlock needs. A philosopher asks the monitor for both "
         "chopsticks in a single call and gets them only if neither neighbour is eating. "
         "While it waits it holds nothing, so a cycle cannot form: on the right P1 and P4 eat "
         "and P3 sleeps with empty hands. In the demo we try to deadlock both tables.")

# ===========================================================================
# 7. Design: structure
# ===========================================================================
s = add_slide(L_BODY, "One interface, two implementations", section="Design")
_, pw, ph = picture(s, FIG / "diagram_architecture.png", MX, TOP - 4, h_=364,
                    name="Architecture",
                    alt="Layers: demo programs, the monitor.h interface, two implementations "
                        "(pthread and semaphores), and the POSIX calls underneath.")
rx = MX + pw + 24
rw = W - MX - rx
numbered(s, [
    ("Written once", "Both demo programs call only monitor.h."),
    ("Linked twice", "Each one is built on both monitors."),
    ("Fair comparison", "Same workload, two signalling rules."),
], rx, TOP + 20, rw, 112)
notes(s, "Suggested speaker: Aiman.\n"
         "This is our main design decision. monitor.h declares enter, exit, wait, signal and "
         "broadcast. The bounded buffer and the dining philosophers are written only against "
         "that header. The Makefile links each of them twice: once with the pthread "
         "implementation and once with the semaphore implementation. So we get bb_cv, bb_sem, "
         "dp_cv and dp_sem from the same source, plus dp_deadlock, which uses no monitor.")

# ===========================================================================
# 8. Design: monitor from semaphores
# ===========================================================================
s = add_slide(L_BODY, "A monitor built from semaphores")
fw = 500
cw_, ch_ = framed(s, FIG / "diagram_sem_monitor.png", MX, TOP - 4, w_=fw,
                  name="Semaphore monitor",
                  alt="The monitor built from three semaphores. mutex is the door. x_sem "
                      "holds the threads that wait on condition x. next holds a thread that "
                      "has signalled.")
sy = TOP - 4 + ch_ + 10
card(s, MX, sy, cw_, 476 - sy, fill=TINT, name="The rule")
eyebrow(s, "The rule", MX + 18, sy + 14, 200, colour=VIOLET)
text(s, "A thread that gives up the monitor first lets a thread on next back in. "
        "It opens the door (mutex) only if nobody waits there.",
     MX + 18, sy + 30, cw_ - 36, 476 - sy - 40, size=15, anchor=3)
rx = MX + cw_ + 20
rw = W - MX - rx
eyebrow(s, "Main steps", rx, TOP - 4, rw)
card(s, rx, TOP + 14, rw, 476 - TOP - 14, fill=NIGHT, radius=0.05, name="Main steps code")
shp = code(s, "enter:\r"
              "  wait(mutex);\r"
              "\r"
              "leave:\r"
              "  if (next_count > 0) signal(next);\r"
              "  else                signal(mutex);\r"
              "\r"
              "x.wait():\r"
              "  x_count++;\r"
              "  leave;            // as above\r"
              "  wait(x_sem);\r"
              "  x_count--;\r"
              "\r"
              "x.signal():\r"
              "  if (x_count > 0) {\r"
              "    next_count++;\r"
              "    signal(x_sem);\r"
              "    wait(next);\r"
              "    next_count--;\r"
              "  }",
           rx + 16, TOP + 26, rw - 26, 476 - TOP - 34, size=11.5, colour=SNOW)
for word in ("enter:", "leave:", "x.wait():", "x.signal():"):
    style(shp, word, bold=True, colour="FBBF24")
caption(s, "Construction from Operating System Concepts, 10th ed., Section 6.7.2.  "
           "Our file: src/monitor_sem.c", y=484)
notes(s, "Suggested speaker: Aiman.\n"
         "The second monitor uses nothing but semaphores. It is the same picture as before, "
         "but every queue is now a semaphore. mutex is the door and starts at 1. Each "
         "condition x has its own semaphore x_sem, starting at 0, where waiters sleep, and a "
         "counter x_count. A thread that signals must step aside, so it waits on next, and "
         "next_count says how many are waiting there. The key rule: whoever gives up the "
         "monitor, by leaving or by waiting, first lets a waiting signaller back in, and "
         "opens the door to new threads only if there is none. That hands the monitor "
         "directly to the woken thread, which is the Hoare rule. Signal does nothing when "
         "x_count is zero.")

# ===========================================================================
# 9. Design: dining-philosophers monitor
# ===========================================================================
s = add_slide(L_BODY, "pickup() takes both chopsticks or none")
cy, rad = TOP + 40, 40
centres = {"THINKING": (MX + 110, "9AA6B4", TEXT), "HUNGRY": (W / 2, AMBER, TEXT),
           "EATING": (W - MX - 110, GREEN, BG)}
for lab_, (cx, fill, ink) in centres.items():
    token(s, cx, cy, lab_, fill=fill, r=rad, size=12, ink=ink, name=f"State {lab_}")
x1, x2, x3 = centres["THINKING"][0], centres["HUNGRY"][0], centres["EATING"][0]
arrow(s, x1 + rad + 8, cy, x2 - rad - 8, cy)
arrow(s, x2 + rad + 8, cy, x3 - rad - 8, cy)
text(s, "pickup(i)", x1 + rad, cy - 26, x2 - x1 - 2 * rad, 18, size=14, bold=True, font=MONO,
     align=2)
text(s, "test(i) succeeds", x2 + rad, cy - 26, x3 - x2 - 2 * rad, 18, size=14, bold=True,
     font=MONO, align=2)
text(s, "else self[i].wait()", x2 + rad, cy + 8, x3 - x2 - 2 * rad, 18, size=13, colour=MUTED,
     font=MONO, align=2)
yb = cy + rad + 18                                   # the return path under the circles
arrow(s, x3, cy + rad + 4, x3, yb, head=False)
arrow(s, x3, yb, x1, yb, head=False)
arrow(s, x1, yb, x1, cy + rad + 4)
text(s, "putdown(i): then test(left) and test(right)", x1, yb + 4, x3 - x1, 18, size=14,
     bold=True, font=MONO, align=2)
top2 = yb + 36
hh = 476 - top2
cw_ = 500
card(s, MX, top2, cw_, hh, fill=NIGHT, radius=0.05, name="Monitor code")
shp = code(s, "pickup(i):\r"
              "    state[i] = HUNGRY;  test(i);\r"
              "    while (state[i] != EATING)\r"
              "        self[i].wait();\r"
              "putdown(i):\r"
              "    state[i] = THINKING;\r"
              "    test(left(i));  test(right(i));\r"
              "test(i):\r"
              "    if (state[i] == HUNGRY &&\r"
              "        state[left(i)]  != EATING &&\r"
              "        state[right(i)] != EATING) {\r"
              "        state[i] = EATING;\r"
              "        self[i].signal();  }",
           MX + 18, top2 + 12, cw_ - 30, hh - 18, size=12.5, colour=SNOW)
for word in ("pickup(i):", "putdown(i):", "test(i):"):
    style(shp, word, bold=True, colour="FBBF24")
rx = MX + cw_ + 26
rw = W - MX - rx
numbered(s, [
    ("state[i]", "THINKING, HUNGRY or EATING."),
    ("self[i]", "One condition per philosopher: a hungry one sleeps on its own."),
    ("test(i)", "Lets i eat only if no neighbour is eating."),
], rx, top2 + 6, rw, 76, fill=VIOLET, head_size=15, body_size=13.5)
caption(s, "Monitor solution from Operating System Concepts, 10th ed., Section 7.1.3.  "
           "Our file: src/dining_monitor.c", y=484)
notes(s, "Suggested speaker: Aiman.\n"
         "Each philosopher has a state and its own condition variable self[i]. pickup sets "
         "the state to hungry and calls test. test changes the state to eating only if "
         "neither neighbour is eating. Otherwise the philosopher waits. putdown sets the "
         "state back to thinking and runs test for both neighbours, which may wake them. "
         "Because the check and the change happen inside the monitor, they are one "
         "indivisible step. The loop is a while because on the Mesa monitor a woken thread "
         "must test again.")

# ===========================================================================
# 10. Live demo
# ===========================================================================
s = add_slide(L_DARK, "Live demo: the terminal, then four pages", section="Demo")
def window(name):
    """The top 16:10 part of an app screenshot."""
    im = Image.open(SHOT / name)
    out = TMP / name
    im.crop((0, 0, im.width, min(im.height, round(im.width * 10 / 16)))).save(out)
    return out


tw_, th_ = 250, 156
gx = W - MX - 2 * tw_ - 18                           # left edge of the 2 x 2 grid of pages
y0 = TOP - 10
rows_h = 2 * (th_ + 28) + 6


def stop_label(num, head_, x, y, w_):
    token(s, x + 12, y + 14, num, fill=BLUE, r=11, size=11)
    text(s, head_, x + 30, y + 4, w_ - 30, 20, size=13.5, bold=True, colour=BG, anchor=3)


term_w = gx - 26 - MX
card(s, MX, y0, term_w, rows_h - 28, fill="0B1220", radius=0.04, line="2B3F6B", name="Terminal")
shp = code(s, "$ make\r"
              "$ make test\r"
              "  passed: 31   failed: 0\r"
              "\r"
              "$ ./build/dp_deadlock\r"
              "  DEADLOCK DETECTED\r"
              "\r"
              "$ streamlit run app.py",
           MX + 22, y0 + 10, term_w - 36, rows_h - 48, size=15, colour=SNOW)
shp.TextFrame.VerticalAnchor = 3                     # middle
shp.TextFrame.TextRange.ParagraphFormat.SpaceWithin = 1.25
style(shp, "passed: 31   failed: 0", colour="7DD3A8")
style(shp, "DEADLOCK DETECTED", colour="FCA5A5")
stop_label(1, "Build and test in the terminal", MX, y0 + rows_h - 28, term_w)
stops = [
    ("01_race_lost.png", "Lose an update, then fix it",
     "Page 1 of the visualizer: two threads add to a counter and one update is lost."),
    ("03_monitor_signal.png", "Watch wait() and signal()",
     "Page 2: a bounded-buffer monitor at the moment of a signal."),
    ("04_deadlock.png", "Deadlock the table, then fix it",
     "Page 3: five philosophers in a deadlock."),
    ("06_c_bounded_buffer.png", "Run the real C programs",
     "Page 4: the C bounded buffer has run and its trace is drawn as a chart."),
]
for k, (img, head_, alt) in enumerate(stops):
    x = gx + (k % 2) * (tw_ + 18)
    y = y0 + (k // 2) * (th_ + 28 + 6)
    shp, _, _ = picture(s, window(img), x, y, w_=tw_, name=f"Page {k + 1}", alt=alt)
    shp.Line.Visible = -1
    shp.Line.ForeColor.RGB = bgr("2B3F6B")
    shp.Line.Weight = 1
    stop_label(k + 2, head_, x, y + th_, tw_)
notes(s, "Both members. Suggested: Aiman drives, Abdul Rehman explains.\n"
         "1. Terminal: make, then make test: passed 31, failed 0. Run ./build/dp_deadlock "
         "(5 philosophers by default). It stops and prints who holds which chopstick. "
         "Then: streamlit run app.py.\n"
         "2. Page 1, The problem: click T1, T2, T1, T2, T1, T2. The counter ends at 1. "
         "Choose 'With monitor' and click T1, then T2: T2 has to wait at the door and its "
         "button is switched off. Click T1 until it leaves, then T2: the counter ends at 2.\n"
         "3. Page 2, Inside a monitor: press Next ten times, up to the first signal, and once "
         "more: under the Mesa rule the woken consumer C1 is still waiting and P2 gets in "
         "first. Choose 'Hoare rule' and press Next eleven times: now C1 runs at once.\n"
         "4. Page 3, Dining philosophers: press 'All get hungry', then 'Run to end': "
         "deadlock. Choose 'With monitor' and press the same two buttons: everybody eats.\n"
         "5. Page 4, Run the C programs: press Run for bb_cv. Choose dp_deadlock and run it. "
         "Open 'Run the tests' and run all 31.\n"
         "Record this demo beforehand as a backup in case the live run fails.")

# ===========================================================================
# 11. Results
# ===========================================================================
caps = sorted({r["capacity"] for r in R["bounded_buffer"]})


def series(prog, key):
    return [next(r[key] for r in R["bounded_buffer"]
                 if r["program"] == prog and r["capacity"] == c) for c in caps]


# run time of the semaphore (Hoare) monitor divided by that of the Mesa monitor, per capacity
ratio = dict(zip(caps, [b / a for a, b in zip(series("bb_cv", "ms"), series("bb_sem", "ms"))]))
mesa_wins = [c for c in caps if ratio[c] > 1]
hoare_wins = [c for c in caps if ratio[c] <= 1]
s = add_slide(L_BODY, f'{R["tests"]["passed"]} of {R["tests"]["total"]} tests pass; Mesa is '
              + ("usually faster" if hoare_wins else "faster"), section="Results")


ABOVE, BELOW, RIGHT = 0, 1, -4152          # XlDataLabelPosition


def line_chart(x, y, w_, h_, title, key, number_format, labels, major=None):
    """labels = {series index: {point number: label position}}"""
    shp = s.Shapes.AddChart2(-1, 65, x, y, w_, h_, True)             # line with markers
    shp.Name = f"Chart {title}"
    ch = shp.Chart
    data = ch.ChartData
    data.Activate()
    wb = data.Workbook
    wb.Application.Visible = False
    ws = wb.Worksheets(1)
    ws.Range("A1:F20").ClearContents()
    table = [["capacity", "Condition variables (Mesa)", "Semaphores (Hoare)"]]
    for c, a, b in zip(caps, series("bb_cv", key), series("bb_sem", key)):
        table.append([f"'{c}", round(a, 1), round(b, 1)])
    for r_, row in enumerate(table, start=1):
        for c_, v in enumerate(row, start=1):
            ws.Cells(r_, c_).Value = v
    last = len(table)
    try:                                   # the default sheet usually holds a table
        ws.ListObjects(1).Resize(ws.Range(f"A1:C{last}"))
    except Exception:                      # noqa: BLE001
        pass
    ch.SetSourceData(f"='{ws.Name}'!$A$1:$C${last}")
    wb.Close()
    while ch.SeriesCollection().Count > 2:
        ch.SeriesCollection(ch.SeriesCollection().Count).Delete()
    ch.HasTitle = True
    ch.ChartTitle.Text = title
    ch.ChartTitle.Format.TextFrame2.TextRange.Font.Size = 15
    ch.ChartTitle.Format.TextFrame2.TextRange.Font.Bold = -1
    ch.ChartTitle.Format.TextFrame2.TextRange.Font.Fill.ForeColor.RGB = bgr(THEME["dk1"])
    ch.HasLegend = True
    ch.Legend.Position = -4107                                       # bottom
    ch.Legend.Font.Size = 12
    ch.Legend.Font.Color = bgr(MUTED)
    for idx, hex_ in ((1, THEME["accent1"]), (2, THEME["accent2"])):
        ser = ch.SeriesCollection(idx)
        ser.Format.Line.ForeColor.RGB = bgr(hex_)
        ser.Format.Line.Weight = 2.5
        ser.MarkerStyle = 8                                          # circle
        ser.MarkerSize = 7
        ser.MarkerBackgroundColor = bgr(hex_)
        ser.MarkerForegroundColor = bgr("FFFFFF")
        for pt, where in labels.get(idx, {}).items():
            ser.Points(pt).HasDataLabel = True
            lab = ser.Points(pt).DataLabel
            lab.Position = where
            lab.NumberFormat = number_format
            lab.Font.Size = 12
            lab.Font.Color = bgr(THEME["dk1"])
    cat, val = ch.Axes(1), ch.Axes(2)
    cat.HasTitle = True
    cat.AxisTitle.Text = "buffer capacity (slots)"
    cat.AxisTitle.Font.Size = 12
    cat.AxisTitle.Font.Color = bgr(MUTED)
    cat.TickLabels.Font.Size = 12
    cat.TickLabels.Font.Color = bgr(MUTED)
    val.TickLabels.Font.Size = 12
    val.TickLabels.Font.Color = bgr(MUTED)
    val.TickLabels.NumberFormat = "#,##0"
    val.MinimumScale = 0
    if major:
        val.MajorUnit = major
    val.HasMajorGridlines = True
    val.MajorGridlines.Format.Line.ForeColor.RGB = bgr("E3E7ED")
    val.Format.Line.Visible = 0
    cat.Format.Line.ForeColor.RGB = bgr("C2C8D0")
    return shp


cw_ = 548
last = len(caps)
# run time: label both ends; where the two lines are close, keep the labels apart
cv_ms, sem_ms = series("bb_cv", "ms"), series("bb_sem", "ms")
line_chart(MX - 6, TOP - 6, cw_, 372, "Run time (ms)", "ms", "#,##0",
           {1: {1: ABOVE if cv_ms[0] >= sem_ms[0] else BELOW,
                last: RIGHT if cv_ms[-1] < sem_ms[-1] else ABOVE},
            2: {1: ABOVE if sem_ms[0] > cv_ms[0] else BELOW,
                last: ABOVE if sem_ms[-1] >= cv_ms[-1] else RIGHT}}, major=500)
mesa_re = series("bb_cv", "rechecks")
dead = [r for r in R["deadlock"] if r["solution"].startswith("semaphore") and r["hold_ms"]]
mon = [r for r in R["deadlock"] if not r["solution"].startswith("semaphore")]
stats = [
    (f'{R["tests"]["passed"]} / {R["tests"]["total"]}', "test cases pass, including the edge "
                                                         "cases and both stress runs", GREEN),
    ("0", f"re-checks under Hoare. Under Mesa: {min(mesa_re):,.0f} to {max(mesa_re):,.0f} "
          "per run", ORANGE),
    (f'{dead[0]["deadlocks"]} of {dead[0]["runs"]}',
     f'runs deadlock without a monitor. With the monitor: {sum(r["deadlocks"] for r in mon)} '
     f'of {sum(r["runs"] for r in mon)}', RED),
]
sx = MX + cw_ + 14
sw = W - MX - sx
for k, (big, label, col) in enumerate(stats):
    y = TOP + k * 122
    card(s, sx, y, sw, 110, name=f"Stat {k + 1}")
    text(s, big, sx + 18, y + 8, sw - 30, 46, size=36, bold=True, colour=col, anchor=3)
    text(s, label, sx + 18, y + 56, sw - 30, 48, size=14)
env = R["environment"]
os_name = re.search(r"Ubuntu \d+\.\d+", env.get("os", ""))
gcc_ver = re.search(r"(\d+\.\d+)(\.\d+)?\s*$", env["gcc"])
where = (f"gcc {gcc_ver.group(1)} on " if gcc_ver else "") + \
    (os_name.group(0) if os_name else env.get("os", env["system"])) + \
    (" (WSL 2)" if "WSL" in env["system"] else "")
caption(s, "Bounded buffer: 4 producers, 4 consumers, 80,000 items, mean of 5 runs per point.  "
           f"Measured with {where}.")
no_pause = next(r for r in R["deadlock"] if r["solution"].startswith("semaphore")
                and r["hold_ms"] == 0)
sw = [b / a - 1 for a, b in zip(series("bb_cv", "switches"), series("bb_sem", "switches"))] \
    if all(series("bb_cv", "switches")) else []
speed = (f"Mesa is {min(ratio[c] for c in mesa_wins):.1f} to "
         f"{max(ratio[c] for c in mesa_wins):.1f} times faster"
         + (f" from {mesa_wins[0]} slots up" if hoare_wins else " at every size")
         + ", because under Hoare the signaller parks on every signal and has to be resumed"
         + (f"; we counted {100 * min(sw):.0f} to {100 * max(sw):.0f} percent more context "
            "switches. " if sw else ". "))
exception = "".join(
    f"With {c} slot{'s' if c > 1 else ''} Hoare wins, by {100 * (1 - ratio[c]):.0f} percent: "
    "the buffer is nearly always full or empty, so a thread that keeps the monitor after "
    "its signal usually cannot use it. That explanation is our guess; we did not test it. "
    for c in hoare_wins)
notes(s, "Suggested speaker: Abdul Rehman.\n"
         f"All {R['tests']['total']} test cases pass on both monitors, on {where}. "
         "A re-check is a woken thread that finds its condition false again. The "
         "semaphore monitor has zero at every buffer size, exactly as signal-and-wait "
         "promises. The condition-variable monitor "
         f"has between {min(mesa_re):,.0f} and {max(mesa_re):,.0f} per run; each one would be "
         "a bug if we had written if instead of while. The chart is run time. "
         + speed + exception +
         "Semaphores are also heavier than a mutex, so the times do not measure the rule "
         "alone. Finally the deadlock: without a monitor it happened in "
         f"{dead[0]['deadlocks']} of {dead[0]['runs']} runs with a {dead[0]['hold_ms']} ms "
         f"pause, but in only {no_pause['deadlocks']} of {no_pause['runs']} without the "
         "pause, so testing alone could miss it. With the monitor: never.")

# ===========================================================================
# 12. Limitations, improvements, references
# ===========================================================================
s = add_slide(L_BODY, "Limits, next steps and references")
groups = [
    ("Limitations", RED, [
        "No deadlock, but a philosopher can still starve",
        "In C, enter and exit are called by hand",
        "Timings come from one machine, under WSL 2"]),
    ("What we would improve", BLUE, [
        "A dining-philosophers monitor without starvation",
        "Conditional wait with priorities (OSC Section 6.7.3)",
        "Repeat the timings on Linux without WSL 2"]),
]
half = (W - 2 * MX - 24) / 2
y = TOP - 8
gh = 204
for j, (head_, col, items) in enumerate(groups):
    x = MX + j * (half + 24)
    card(s, x, y, half, gh, name=head_)
    eyebrow(s, head_, x + 20, y + 16, half - 40, colour=col)
    for k, item in enumerate(items):
        yy = y + 46 + k * 50
        token(s, x + 32, yy + 14, k + 1, fill=col, r=12, size=11)
        text(s, item, x + 56, yy, half - 76, 30, size=14, anchor=3)
y += gh + 14
card(s, MX, y, W - 2 * MX, 476 - y, fill=BG, line=EDGE, radius=0.05, name="References")
eyebrow(s, "References", MX + 18, y + 12, 300, colour=VIOLET)
refs = ["Silberschatz, Galvin, Gagne. Operating System Concepts, 10th ed., 2018. "
        "Sections 6.7, 7.1.3, 7.2 to 7.4, 8.3",
        "Hoare. Monitors: An Operating System Structuring Concept. CACM 17(10), 1974",
        "Lampson, Redell. Experience with Processes and Monitors in Mesa. CACM 23(2), 1980",
        "Linux man pages: pthread_cond_wait(3), sem_wait(3), futex(7)",
        "Microsoft Learn: Condition Variables (Win32)"]
colw = (W - 2 * MX - 36 - 24) / 2
for j, chunk in enumerate((refs[:2], refs[2:])):
    shp = text(s, "\r".join(chunk), MX + 18 + j * (colw + 24), y + 34, colw, 476 - y - 40,
               size=13, after=6)
    pf = shp.TextFrame.TextRange.ParagraphFormat
    pf.Bullet.Visible = -1
    pf.Bullet.Character = 8226
    shp.TextFrame.Ruler.Levels(1).FirstMargin = 0
    shp.TextFrame.Ruler.Levels(1).LeftMargin = 12
notes(s, "Suggested speaker: Aiman.\n"
         "The monitor solution is free of deadlock but not of starvation: two neighbours can "
         "keep taking turns. C does not enforce the monitor, so we rely on calling enter and "
         "exit correctly. Our timing comparison was done on one machine, under WSL 2, and "
         "includes the cost of semaphores. In the visualizer the first three pages are a "
         "simulation; only the last page runs the real C threads. With more time we would "
         "add a fair version and conditional wait with priorities, and repeat the timings on "
         "native Linux. Thank you. We are happy to take questions.")

# ---- save ------------------------------------------------------------------
pres.SaveAs(str(OUT))
print("saved", OUT.name, "slides:", pres.Slides.Count)
if len(sys.argv) > 1:
    png = Path(sys.argv[1])
    png.mkdir(parents=True, exist_ok=True)
    for f in png.glob("slide*.png"):
        f.unlink()
    for sl in pres.Slides:
        sl.Export(str(png / f"slide{sl.SlideIndex:02d}.png"), "PNG", 1600, 900)
    print("exported PNGs to", png)
pres.Close()
app.Quit()
print("done in", round(time.time() - t0, 1), "s")

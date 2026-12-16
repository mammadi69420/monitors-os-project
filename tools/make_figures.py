"""Draw the figures used in the report and the slides into docs/figures/.

    python tools/make_figures.py

* charts are drawn with matplotlib from docs/results.json
  (run tools/collect_results.py first)
* diagrams are written as SVG and turned into PNG with Playwright + Chrome
* the pictures of the visualizer are drawn by its own code (monitorviz/svg.py)
  from fixed states of the simulator
"""
from __future__ import annotations

import json
import sys
from html import escape as esc
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from monitorviz.theme import (AXIS, BLUE, FONT, GRID, INK, INK2, MONO, ORANGE,  # noqa: E402
                              PLANE, STATE_STYLE, VIOLET)

OUT = ROOT / "docs" / "figures"
RED = STATE_STYLE["X"][0]
MESA, HOARE = "Condition variables (Mesa)", "Semaphores (Hoare)"

plt.rcParams.update({
    "font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 8.5,
    "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "text.color": INK,
    "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.7, "axes.axisbelow": True, "xtick.major.size": 0,
    "ytick.major.size": 0, "axes.titlesize": 9.5, "axes.titleweight": "bold",
    "axes.titlelocation": "left",
})


def short(v: float, _=None) -> str:
    """12 500 -> 12.5k"""
    if v >= 1000:
        return f"{v / 1000:.0f}k" if v % 1000 == 0 else f"{v / 1000:.1f}k"
    return f"{v:.0f}"


# ---------------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------------

def chart_bounded_buffer(data: dict) -> None:
    """Three small charts, one measure each, against buffer capacity."""
    rows = data["bounded_buffer"]
    caps = sorted({r["capacity"] for r in rows})
    series = {"bb_cv": (MESA, BLUE), "bb_sem": (HOARE, ORANGE)}
    panels = [("rechecks", "Re-checks after wake-up"), ("waits", "Calls to wait()"),
              ("ms", "Run time (ms)")]
    fig, axes = plt.subplots(1, 3, figsize=(7.4, 2.75), dpi=220)
    last = len(caps) - 1
    for ax, (key, title) in zip(axes, panels):
        ys = {prog: [next(r[key] for r in rows if r["program"] == prog and r["capacity"] == c)
                     for c in caps] for prog in series}
        top = max(max(v) for v in ys.values()) or 1
        for prog, (name, colour) in series.items():
            ax.plot(range(len(caps)), ys[prog], color=colour, lw=2, marker="o", ms=5.5,
                    mec="white", mew=1.2, label=name, clip_on=False, zorder=3)
        # Direct labels: both ends of each line, and its peak when that is in the middle.
        # Where the two lines are close, one label goes above and the other below (left
        # end) or they are spread apart (right end), so that labels never overlap.
        for prog, other in (("bb_cv", "bb_sem"), ("bb_sem", "bb_cv")):
            mine, theirs = ys[prog], ys[other]
            if max(mine) == 0:
                # a flat line of zeros: one label says it all
                ax.annotate("Hoare: 0 at every capacity", (0, 0), textcoords="offset points",
                            xytext=(-2, 6), ha="left", fontsize=7.5, color=INK)
                continue
            peak = mine.index(max(mine))
            if 0 < peak < last:
                ax.annotate(short(mine[peak]), (peak, mine[peak]), textcoords="offset points",
                            xytext=(0, 7), ha="center", fontsize=7.5, color=INK)
            lower = mine[0] < theirs[0] and theirs[0] - mine[0] < 0.2 * top
            ax.annotate(short(mine[0]), (0, mine[0]), textcoords="offset points",
                        xytext=(0, -14 if lower else 7), ha="center", fontsize=7.5, color=INK)
            close = max(theirs) > 0 and abs(mine[last] - theirs[last]) < 0.1 * top
            dy = (12 if mine[last] >= theirs[last] else 0) if close else 0
            ax.annotate(short(mine[last]), (last, mine[last]), textcoords="offset points",
                        xytext=(8, dy), ha="left", va="center", fontsize=7.5, color=INK)
        ax.set_title(title, pad=14)
        ax.set_xticks(range(len(caps)), [str(c) for c in caps])
        ax.set_xlabel("buffer capacity (slots)")
        ax.set_ylim(bottom=0)
        ax.margins(y=0.18)
        ax.set_xlim(-0.45, last + 1.05)          # room on the right for the end labels
        ax.yaxis.set_major_formatter(FuncFormatter(short))
        ax.grid(axis="x", visible=False)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper left", ncol=2, frameon=False,
               bbox_to_anchor=(0.045, 1.02), fontsize=8.5)
    fig.tight_layout(rect=(0, 0, 1, 0.92), w_pad=2.2)
    fig.savefig(OUT / "chart_bounded_buffer.png", facecolor="white")
    plt.close(fig)


def chart_deadlock(data: dict) -> None:
    """How many of 20 runs ended in deadlock."""
    names, values, runs = [], [], 20
    for r in data["deadlock"]:
        runs = r["runs"]
        if r["solution"].startswith("semaphore"):
            pause = "no pause" if r["hold_ms"] == 0 else f'{r["hold_ms"]} ms pause'
            names.append(f"Semaphore per chopstick, {pause}")
        else:
            names.append("Monitor on condition variables" if r["solution"] == "dp_cv"
                         else "Monitor built from semaphores")
        values.append(r["deadlocks"])
    fig, ax = plt.subplots(figsize=(7.4, 2.35), dpi=220)
    y = range(len(names))
    ax.barh(y, values, color=RED, height=0.56, zorder=3)
    for k, v in enumerate(values):
        ax.text(v + 0.35, k, f"{v} of {runs} runs deadlocked", va="center", fontsize=8, color=INK)
    ax.set_yticks(y, names)
    ax.invert_yaxis()
    ax.set_xlim(0, runs * 1.42)
    ax.set_xticks(range(0, runs + 1, 5))
    ax.set_xlabel(f"runs that ended in deadlock (out of {runs})")
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", labelcolor=INK)
    fig.tight_layout()
    fig.savefig(OUT / "chart_deadlock.png", facecolor="white")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Diagrams (SVG)
# ---------------------------------------------------------------------------

def svg(w: int, h: int, body: list[str]) -> str:
    defs = (
        '<defs>'
        f'<marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
        f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{INK2}"/></marker>'
        f'<marker id="ahr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
        f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{RED}"/></marker>'
        '</defs>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
            f'viewBox="0 0 {w} {h}" font-family="{FONT}">'
            f'<rect width="{w}" height="{h}" fill="#ffffff"/>{defs}{"".join(body)}</svg>')


def text(x, y, s, size=13, weight=400, fill=INK, anchor="start", mono=False) -> str:
    fam = f' font-family="{MONO}"' if mono else ""
    return (f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
            f'text-anchor="{anchor}"{fam}>{esc(s)}</text>')


def box(x, y, w, h, title, lines=(), fill=PLANE, stroke=AXIS, sw=1.2, mono_title=True,
        accent=None) -> str:
    o = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="{fill}" '
         f'stroke="{stroke}" stroke-width="{sw}"/>']
    if accent:
        o.append(f'<rect x="{x}" y="{y}" width="6" height="{h}" rx="3" fill="{accent}"/>')
    o.append(text(x + 16, y + 23, title, 13.5, 700, mono=mono_title))
    for k, ln in enumerate(lines):
        o.append(text(x + 16, y + 43 + 17 * k, ln, 12.2, 400, INK2))
    return "".join(o)


def arrow(x1, y1, x2, y2, colour=INK2, dash=False, red=False) -> str:
    d = ' stroke-dasharray="5 4"' if dash else ""
    head = "ahr" if red else "ah"
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{RED if red else colour}" '
            f'stroke-width="1.6"{d} marker-end="url(#{head})"/>')


def token(cx, cy, label, colour, r=17, ring=False) -> str:
    o = []
    if ring:
        o.append(f'<circle cx="{cx}" cy="{cy}" r="{r + 5}" fill="none" stroke="{INK}" stroke-width="2"/>')
    o.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{colour}" stroke="#fff" stroke-width="2"/>')
    o.append(text(cx, cy + 4.5, label, 12, 700, "#ffffff", "middle"))
    return "".join(o)


def diagram_architecture() -> str:
    W, H = 760, 446
    c1, c2, c3, w, w3 = 150, 352, 566, 190, 174      # column x positions and widths
    m1, m2, m3 = c1 + w // 2, c2 + w // 2, c3 + w3 // 2
    b = []

    def row_label(y, first, second=""):
        o = text(14, y, first, 11, 700, INK2)
        return o + (text(14, y + 16, second, 11.5, 400, INK2) if second else "")

    b.append(row_label(56, "DEMO PROGRAMS", "what the user runs"))
    b.append(box(c1, 16, w, 96, "bounded_buffer.c",
                 ["bounded-buffer monitor", "insert( ), remove( )"], accent=BLUE))
    b.append(box(c2, 16, w, 96, "dining_monitor.c",
                 ["dining-philosophers monitor", "pickup( ), putdown( ), test( )"],
                 accent=VIOLET))
    b.append(box(c3, 16, w3, 96, "dining_deadlock.c",
                 ["no monitor: one semaphore", "per chopstick (deadlocks)",
                  "builds dp_deadlock"], accent=RED))

    b.append(row_label(172, "ONE INTERFACE", "same calls for both"))
    b.append(box(c1, 140, c2 + w - c1, 78, "monitor.h",
                 ["monitor_enter, monitor_exit,", "cond_wait, cond_signal, cond_broadcast"],
                 fill="#ffffff", stroke=INK, sw=1.8))
    b.append(arrow(m1, 112, m1, 138))
    b.append(arrow(m2, 112, m2, 138))

    b.append(row_label(286, "IMPLEMENTATIONS", "chosen at link time"))
    b.append(box(c1, 246, w, 96, "monitor_pthread.c",
                 ["mutex + condition variables", "Mesa: signal-and-continue",
                  "builds bb_cv, dp_cv"], accent=BLUE))
    b.append(box(c2, 246, w, 96, "monitor_sem.c",
                 ["semaphores only (OSC 6.7.2)", "Hoare: signal-and-wait",
                  "builds bb_sem, dp_sem"], accent=ORANGE))
    b.append(arrow(m1, 218, m1, 244))
    b.append(arrow(m2, 218, m2, 244))

    b.append(row_label(396, "OPERATING SYSTEM", "POSIX calls used"))
    b.append(box(c1, 370, w, 60, "pthread_mutex_*", ["pthread_cond_*"]))
    b.append(box(c2, 370, c3 + w3 - c2, 60, "sem_wait, sem_post", ["POSIX semaphores"]))
    b.append(arrow(m1, 342, m1, 368))
    b.append(arrow(m2, 342, m2, 368))
    b.append(arrow(m3, 112, m3, 368))
    return svg(W, H, b)


def diagram_sem_monitor() -> str:
    """The semaphore monitor: every queue of the monitor is one semaphore."""
    W, H = 760, 330
    b = []

    def lane(x, y, w, h, tokens, vertical=False):
        o = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{min(w, h) / 2}" fill="{PLANE}" '
             f'stroke="{AXIS}"/>']
        for k, (name, colour) in enumerate(tokens):
            cx, cy = (x + w / 2, y + 34 + 44 * k) if vertical else (x + 32 + 44 * k, y + h / 2)
            o.append(token(cx, cy, name, colour))
        return "".join(o)

    # the door
    b.append(text(20, 30, "mutex", 15, 700, mono=True))
    b.append(text(20, 48, "semaphore, starts at 1", 11.5, 400, INK2))
    b.append(text(20, 64, "the door", 11.5, 700, INK2))
    b.append(lane(40, 78, 64, 228, [("P2", BLUE), ("C3", ORANGE)], vertical=True))
    b.append(arrow(108, 112, 176, 112))

    # the monitor
    b.append(f'<rect x="180" y="22" width="560" height="288" rx="14" fill="#ffffff" stroke="{INK}" '
             f'stroke-width="2"/>')
    b.append(text(200, 48, "INSIDE THE MONITOR (ONE THREAD)", 11, 700, INK2))
    b.append(token(226, 84, "C1", ORANGE, r=20, ring=True))
    b.append(text(262, 80, "C1 was asleep on x. P1 signalled it,", 12.5, 400))
    b.append(text(262, 97, "so C1 runs now and P1 waits on next.", 12.5, 400))
    b.append(f'<line x1="200" y1="126" x2="720" y2="126" stroke="{GRID}" stroke-width="1.5"/>')

    b.append(text(200, 160, "x_sem", 15, 700, mono=True))
    b.append(text(200, 178, "semaphore, starts at 0", 11.5, 400, INK2))
    b.append(text(200, 194, "x.wait( ) sleeps here", 11.5, 700, INK2))
    b.append(lane(400, 146, 320, 52, [("C2", ORANGE)]))

    b.append(text(200, 246, "next", 15, 700, mono=True))
    b.append(text(200, 264, "semaphore, starts at 0", 11.5, 400, INK2))
    b.append(text(200, 280, "after x.signal( ) the signaller waits here", 11.5, 700, INK2))
    b.append(lane(480, 232, 240, 52, [("P1", BLUE)]))
    return svg(W, H, b)


def diagram_race() -> str:
    W, H = 760, 262
    b = []
    cols = [228, 366, 504, 642]
    b.append(text(20, 62, "Thread A", 14, 700))
    b.append(text(20, 80, "count = count + 1", 11.5, 400, INK2, mono=True))
    b.append(text(20, 136, "shared count", 14, 700))
    b.append(text(20, 208, "Thread B", 14, 700))
    b.append(text(20, 226, "count = count + 1", 11.5, 400, INK2, mono=True))
    b.append(f'<line x1="176" y1="131" x2="{W - 20}" y2="131" stroke="{GRID}" stroke-width="26" '
             f'stroke-linecap="round"/>')
    steps = [("A", "reads 5", 5, False), ("B", "reads 5", 5, False),
             ("A", "writes 6", 6, False), ("B", "writes 6", 6, True)]
    for x, (who, label, value, bad) in zip(cols, steps):
        top = who == "A"
        y = 42 if top else 188
        colour = BLUE if top else ORANGE
        b.append(f'<rect x="{x - 52}" y="{y}" width="104" height="38" rx="8" fill="{colour}"/>')
        b.append(text(x, y + 24, label, 13, 700, "#ffffff", "middle"))
        if "reads" in label:
            b.append(arrow(x, 118 if top else 144, x, 84 if top else 184))
        else:
            b.append(arrow(x, 82 if top else 186, x, 116 if top else 146))
        b.append(f'<circle cx="{x}" cy="131" r="15" fill="#ffffff" stroke="{RED if bad else AXIS}" '
                 f'stroke-width="{2.4 if bad else 1.4}"/>')
        b.append(text(x, 136, str(value), 13.5, 700, RED if bad else INK, "middle"))
    b.append(text(cols[0] - 52, 254, "time", 11.5, 400, INK2))
    b.append(arrow(cols[0] - 20, 250, cols[0] + 60, 250))
    b.append(text(W - 20, 254, "two increments, but count is 6 and not 7: one update is lost",
                  12.5, 700, RED, "end"))
    return svg(W, H, b)


def diagram_hoare_mesa() -> str:
    W, H = 760, 318
    b = []

    def lane(x, y, w, label, tokens):
        o = [f'<rect x="{x}" y="{y}" width="{w}" height="46" rx="23" fill="{PLANE}" stroke="{AXIS}"/>',
             text(x + w / 2, y - 7, label, 11, 700, INK2, "middle")]
        for k, (name, colour, ring) in enumerate(tokens):
            o.append(token(x + 30 + 44 * k, y + 23, name, colour, ring=ring))
        return "".join(o)

    def panel(x, title, colour, after, code, note1, note2):
        o = [f'<rect x="{x}" y="14" width="356" height="290" rx="12" fill="#ffffff" stroke="{AXIS}"/>',
             f'<rect x="{x}" y="14" width="356" height="6" rx="3" fill="{colour}"/>',
             text(x + 18, 46, title, 15, 700),
             text(x + 18, 78, "before: P1 is inside and calls not_empty.signal()", 12, 400, INK2),
             lane(x + 18, 104, 150, "INSIDE THE MONITOR", [("P1", BLUE, True)]),
             lane(x + 188, 104, 150, "QUEUE OF not_empty", [("C1", ORANGE, False)]),
             text(x + 18, 180, "after the signal", 12, 400, INK2)]
        o.append(lane(x + 18, 206, 150, "INSIDE THE MONITOR", [after[0]]))
        o.append(lane(x + 188, 206, 150, after[2], [after[1]]))
        o.append(text(x + 18, 276, code, 12, 700, mono=True))
        o.append(text(x + 18, 294, note1 + " " + note2, 11.3, 400, INK2))
        return "".join(o)

    b.append(panel(14, "Hoare: signal-and-wait", ORANGE,
                   (("C1", ORANGE, True), ("P1", BLUE, False), "SIGNALLER QUEUE (next)"),
                   "if (count == 0) not_empty.wait();",
                   "The waiter runs at once,", "so the condition still holds."))
    b.append(panel(390, "Mesa: signal-and-continue", BLUE,
                   (("P1", BLUE, True), ("C1", ORANGE, False), "ENTRY QUEUE"),
                   "while (count == 0) not_empty.wait();",
                   "Others may run first,", "so the waiter must test again."))
    return svg(W, H, b)


def diagram_dp_states() -> str:
    W, H = 760, 256
    b = []
    xs = {"T": 120, "H": 380, "E": 640}
    y = 96
    for key, x in xs.items():
        fill, ink, word = STATE_STYLE[key]
        b.append(f'<circle cx="{x}" cy="{y}" r="50" fill="{fill}"/>')
        b.append(text(x, y + 5, word.upper(), 13.5, 700, ink, "middle"))
    b.append(arrow(174, y - 14, 326, y - 14))
    b.append(text(250, y - 26, "pickup(i)", 13, 700, anchor="middle", mono=True))
    b.append(arrow(434, y - 14, 586, y - 14))
    b.append(text(510, y - 26, "test(i) succeeds", 13, 700, anchor="middle", mono=True))
    b.append(f'<path d="M640,148 C640,210 120,210 120,150" fill="none" stroke="{INK2}" '
             f'stroke-width="1.6" marker-end="url(#ah)"/>')
    b.append(text(380, 216, "putdown(i): then test(left) and test(right)", 13, 700,
                  anchor="middle", mono=True))
    b.append(text(510, y + 8, "else self[i].wait( )", 12, 400, INK2, "middle"))
    b.append(text(380, 242, "test(i): if state[i] == HUNGRY and neither neighbour is EATING, "
                            "set state[i] = EATING and self[i].signal( )", 12, 400, INK2, "middle"))
    return svg(W, H, b)


def render(svgs: dict[str, str], pages: dict[str, str] | None = None) -> None:
    """svgs: stand-alone diagrams (also saved as .svg).  pages: HTML snippets."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        page = browser.new_context(viewport={"width": 1700, "height": 1000},
                                   device_scale_factor=3).new_page()
        for name, code in svgs.items():
            (OUT / f"{name}.svg").write_text(code, encoding="utf-8", newline="\n")
            page.set_content(f'<html><body style="margin:0;background:#fff">{code}</body></html>')
            page.locator("svg").screenshot(path=str(OUT / f"{name}.png"))
            print("drew", name)
        for name, code in (pages or {}).items():
            page.set_content('<html><body style="margin:0;background:#fff">'
                             f'<div id="fig" style="display:inline-block">{code}</div>'
                             '</body></html>')
            page.locator("#fig").screenshot(path=str(OUT / f"{name}.png"))
            print("drew", name)
        browser.close()


# ---------------------------------------------------------------------------
# Figures drawn by the visualizer's own code (no running app is needed)
# ---------------------------------------------------------------------------

def app_frames() -> dict[str, str]:
    """HTML for single states of the simulator, drawn by monitorviz/svg.py."""
    from monitorviz.scenarios import build_bb_monitor, build_dp_monitor, build_dp_naive
    from monitorviz.svg import monitor_svg
    from monitorviz.views.philosophers import monitor_table, naive_table

    def sized(code: str, width: int) -> str:
        return f'<div style="width:{width}px;line-height:0">{code}</div>'

    def titled(title: str, colour: str, code: str, width: int) -> str:
        return (f'<div style="width:{width}px"><div style="font:700 17px {FONT};color:{colour};'
                f'text-align:center;padding:2px 0 6px 0">{esc(title)}</div>'
                f'<div style="line-height:0">{code}</div></div>')

    out = {}

    # the parts of a monitor: P1 inside, P2 and C1 at the door, C2 asleep on not_empty
    snap = build_bb_monitor("mesa")["snaps"][10]
    assert snap["monitors"]["BoundedBuffer"]["owner"] == "P1"
    out["monitor_anatomy"] = sized(monitor_svg(
        snap["monitors"]["BoundedBuffer"], snap["threads"], snap["data"], actor=snap["actor"],
        hot={"not_empty"},
        lanes=[("not_full", "producers sleep here"), ("not_empty", "consumers sleep here")]), 900)

    # dining philosophers: everybody takes the left chopstick and reaches for the right one
    everyone = tuple(f"P{i}" for i in range(5))
    dead = build_dp_naive(everyone + everyone)["snaps"][-1]
    assert dead["kind"] == "deadlock"
    # the monitor: P1 and P4 eat, P3 is hungry and asleep
    mon = build_dp_monitor(("P1", "P4", "P3"))["snaps"][-1]
    assert "".join(mon["data"]["state"]) == "TETHE"
    out["frame_table_deadlock"] = sized(naive_table(dead), 620)
    out["frame_table_monitor"] = sized(monitor_table(mon), 620)
    out["side_by_side_tables"] = (
        '<div style="display:flex;gap:26px;padding:6px 4px 0 4px">'
        + titled("Semaphore per chopstick: deadlock", RED, naive_table(dead), 560)
        + titled("Monitor: no deadlock", "#008a17", monitor_table(mon), 560) + "</div>")
    return out


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    results = json.loads((ROOT / "docs" / "results.json").read_text(encoding="utf-8"))
    chart_bounded_buffer(results)
    chart_deadlock(results)
    print("charts drawn")
    render({"diagram_architecture": diagram_architecture(),
            "diagram_race": diagram_race(),
            "diagram_hoare_mesa": diagram_hoare_mesa(),
            "diagram_dp_states": diagram_dp_states(),
            "diagram_sem_monitor": diagram_sem_monitor()},
           app_frames())

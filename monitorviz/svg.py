"""SVG drawings used by the visualizer: the monitor diagram and the dining table.

Everything is drawn as a plain SVG string so that a figure is a pure function
of one simulator snapshot.  Colours follow one small palette (see theme.py).
"""
from __future__ import annotations

import html
import math

from .theme import (AXIS, BAD, FONT, GOOD, GRID, INK, INK2, MONO, PLANE, ROLE_COLOR,
                    STATE_STYLE, SURFACE)

esc = html.escape

# soft shadow under thread tokens and a gentle sheen for the table top
DEFS = ('<defs>'
        '<filter id="lift" x="-40%" y="-40%" width="180%" height="190%">'
        '<feDropShadow dx="0" dy="1.6" stdDeviation="1.7" flood-color="#0f172a" '
        'flood-opacity="0.24"/></filter>'
        '<filter id="soft" x="-10%" y="-10%" width="120%" height="130%">'
        '<feDropShadow dx="0" dy="3" stdDeviation="5" flood-color="#0f172a" '
        'flood-opacity="0.10"/></filter>'
        '<radialGradient id="top" cx="50%" cy="42%" r="62%">'
        '<stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#e9eef6"/>'
        '</radialGradient></defs>')


def _label(x, y, text, anchor="start"):
    """Small upper-case section label."""
    return (f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="11" font-weight="700" '
            f'letter-spacing="0.6" fill="{INK2}">{esc(text.upper())}</text>')


def _token(x, y, name, role, r=17, active=False, dim=False, tip=""):
    """A thread, drawn as a coloured disc with its name."""
    fill = ROLE_COLOR.get(role, ROLE_COLOR["other"])
    ring = (f'<circle cx="{x}" cy="{y}" r="{r + 5}" fill="none" stroke="{INK}" '
            f'stroke-width="2.5"/>') if active else ""
    return (f'<g opacity="{0.45 if dim else 1}">{ring}'
            f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" stroke="{SURFACE}" stroke-width="2" '
            f'filter="url(#lift)"/>'
            f'<text x="{x}" y="{y + 4.5}" text-anchor="middle" font-size="{12.5 if r < 20 else 14}" '
            f'font-weight="700" fill="#ffffff">{esc(name)}</text>'
            f'<title>{esc(tip or name)}</title></g>')


# ---------------------------------------------------------------------------
# Monitor diagram
# ---------------------------------------------------------------------------

def monitor_svg(mon: dict, threads: list[dict], data: dict, actor: str | None = None,
                title: str = "BoundedBuffer", lanes: list[tuple] | None = None,
                urgent: tuple | None = None, hot: set | None = None) -> str:
    """Draw a monitor: entry queue, the one running thread, shared data and
    the condition queues.

    mon     : {"owner", "entry", "urgent", "conds": {name: [threads]}, "semantics"}
    threads : [{"name", "role", "doing", "status"}, ...]
    data    : {"buffer": [...], "capacity": n}
    lanes   : [(condition name, caption), ...] in display order
    urgent  : (lane title, caption) to show the signaller queue, or None
    hot     : names of lanes to outline (the one involved in the current step)
    """
    hot = hot or set()
    by = {t["name"]: t for t in threads}
    lanes = lanes or [(c, "") for c in mon["conds"]]
    n_rows = len(lanes) + (1 if urgent else 0)
    # Height depends only on the scenario (number of lanes and threads), never
    # on the current step, so the figure does not jump while it is animated.
    bottom = max(192 + n_rows * 76, 58 + (len(threads) - 1) * 46 + 34)
    W, H = 760, bottom + 14

    placed = {mon["owner"], *mon["entry"], *mon["urgent"]}
    for q in mon["conds"].values():
        placed.update(q)
    outside = [t for t in threads if t["name"] not in placed]

    def tok(name, x, y, r=17):
        t = by[name]
        tip = f'{name} ({t["role"]})' + (f' - {t["doing"]}' if t["doing"] else "")
        return _token(x, y, name, t["role"], r, active=(name == actor), tip=tip)

    o = [f'<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img" '
         f'font-family="{FONT}" style="width:100%;height:auto;display:block">', DEFS,
         f'<rect width="{W}" height="{H}" fill="{SURFACE}"/>']

    # ---- threads that are outside the monitor ----
    o.append(_label(12, 24, "Outside"))
    for i, t in enumerate(outside[:9]):
        y = 60 + i * 46
        done = t["status"] == "done"
        o.append(_token(30, y, t["name"], t["role"], active=(t["name"] == actor), dim=done,
                        tip=f'{t["name"]} ({t["role"]})'))
        o.append(f'<text x="55" y="{y - 2}" font-size="12" font-weight="600" fill="{INK}">'
                 f'{esc(t["role"])}</text>')
        o.append(f'<text x="55" y="{y + 13}" font-size="11" fill="{INK2}">'
                 f'{esc(t["doing"] or "idle")}</text>')

    # ---- entry queue ----
    o.append(_label(152, 24, "Entry queue"))
    o.append(f'<rect x="152" y="40" width="76" height="{bottom - 40}" rx="14" fill="{PLANE}" '
             f'stroke="{AXIS}"/>')
    for i, name in enumerate(mon["entry"][:8]):
        o.append(tok(name, 190, 72 + i * 44))
    if not mon["entry"]:
        o.append(f'<text x="190" y="76" text-anchor="middle" font-size="11" fill="{INK2}">empty</text>')
    # the "door"
    o.append(f'<path d="M230 72 H244" stroke="{INK}" stroke-width="2"/>'
             f'<path d="M241 66 L251 72 L241 78 Z" fill="{INK}"/>')

    # ---- the monitor itself ----
    sem = mon.get("semantics", "mesa")
    sem_text = "Hoare: signal-and-wait" if sem == "hoare" else "Mesa: signal-and-continue"
    o.append(_label(252, 24, f"Monitor  {title}"))
    o.append(_label(748, 24, sem_text, anchor="end"))
    o.append(f'<rect x="252" y="40" width="496" height="{bottom - 40}" rx="16" fill="{SURFACE}" '
             f'stroke="{INK}" stroke-width="2" filter="url(#soft)"/>')

    # running slot
    o.append(_label(270, 66, "Running inside (max 1)"))
    o.append(f'<circle cx="300" cy="116" r="28" fill="{PLANE}" stroke="{AXIS}" '
             f'stroke-width="1.5" stroke-dasharray="5 4"/>')
    if mon["owner"]:
        owner = by[mon["owner"]]
        o.append(tok(mon["owner"], 300, 116, r=22))
        o.append(f'<text x="338" y="112" font-size="13.5" font-weight="700" fill="{INK}">'
                 f'{esc(owner["doing"] or mon["owner"])}</text>')
        o.append(f'<text x="338" y="129" font-size="11" fill="{INK2}">holds the monitor</text>')
    else:
        o.append(f'<text x="338" y="112" font-size="13.5" font-weight="700" fill="{INK2}">nobody</text>')
        o.append(f'<text x="338" y="129" font-size="11" fill="{INK2}">the monitor is free</text>')

    # shared data
    buf, cap = data.get("buffer", []), data.get("capacity", 0)
    o.append(_label(484, 66, "Shared data (private)"))
    for i in range(min(cap, 6)):
        x = 484 + i * 42
        if i < len(buf):
            o.append(f'<rect x="{x}" y="80" width="38" height="40" rx="7" fill="#dbeafc" '
                     f'stroke="#84b9f3"/>'
                     f'<text x="{x + 19}" y="105" text-anchor="middle" font-size="12.5" '
                     f'font-weight="700" fill="{INK}">#{buf[i]}</text>')
        else:
            o.append(f'<rect x="{x}" y="80" width="38" height="40" rx="7" fill="{SURFACE}" '
                     f'stroke="{AXIS}" stroke-dasharray="4 4"/>')
    o.append(f'<text x="484" y="143" font-size="12.5" fill="{INK}" font-family="{MONO}">'
             f'count = {len(buf)} / {cap}</text>')
    o.append(f'<path d="M268 162 H732" stroke="{GRID}"/>')

    # condition queues (+ optional signaller queue)
    o.append(_label(270, 186, "Condition queues (asleep, monitor released)"))
    rows = [(name, cap_, mon["conds"].get(name, []), False) for name, cap_ in lanes]
    if urgent:
        rows.append((urgent[0], urgent[1], mon["urgent"], True))
    for i, (name, caption, queue, is_urgent) in enumerate(rows):
        y0 = 198 + i * 76
        is_hot = name in hot
        o.append(f'<text x="270" y="{y0 + 23}" font-size="13.5" font-weight="700" fill="{INK}" '
                 f'font-family="{MONO}">{esc(name)}</text>')
        o.append(f'<text x="270" y="{y0 + 40}" font-size="10.5" fill="{INK2}">{esc(caption)}</text>')
        dash = 'stroke-dasharray="6 4"' if is_urgent and not is_hot else ""
        o.append(f'<rect x="440" y="{y0}" width="294" height="52" rx="26" fill="{PLANE}" '
                 f'stroke="{INK if is_hot else AXIS}" stroke-width="{2 if is_hot else 1}" {dash}/>')
        if not queue:
            o.append(f'<text x="462" y="{y0 + 30}" font-size="11" fill="{INK2}">empty</text>')
        for j, tname in enumerate(queue[:7]):
            o.append(tok(tname, 468 + j * 42, y0 + 26))

    o.append("</svg>")
    return "".join(o)


# ---------------------------------------------------------------------------
# Dining table
# ---------------------------------------------------------------------------

def table_svg(data: dict, actor: str | None = None, deadlock: bool = False,
              centre: list[str] | None = None, badges: dict | None = None) -> str:
    """Draw the round table.

    data   : {"n", "state": ["T"|"H"|"E"], "meals", "holder", "want"}
             holder[k] = philosopher holding chopstick k (or None)
             want[i]   = chopstick philosopher i is blocked on (or None)
    centre : lines of text for the middle of the table
    badges : {philosopher index: short note drawn beside it}
    """
    n = data["n"]
    W, H, cx, cy = 640, 600, 320, 306
    R_PHIL, R_TABLE, R_PLATE, R_FREE, R_HELD = 208, 150, 112, 104, 128
    badges = badges or {}

    def ang(i):                     # philosopher i, clockwise from the top
        return math.radians(-90 + i * 360 / n)

    def pt(r, a):
        return cx + r * math.cos(a), cy + r * math.sin(a)

    o = [f'<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img" '
         f'font-family="{FONT}" style="width:100%;height:auto;display:block">', DEFS,
         f'<rect width="{W}" height="{H}" rx="14" fill="{SURFACE}"/>',
         f'<circle cx="{cx}" cy="{cy}" r="{R_TABLE}" fill="url(#top)" stroke="{AXIS}" '
         f'stroke-width="1.5" filter="url(#soft)"/>']

    # plates
    for i in range(n):
        px, py = pt(R_PLATE, ang(i))
        o.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="19" fill="{SURFACE}" stroke="{AXIS}"/>')

    # chopsticks: chopstick k lies between philosopher k-1 and philosopher k
    half = math.pi / n
    for k in range(n):
        holder = data["holder"][k]
        if holder is None:
            a, r, colour, width = ang(k) - half, R_FREE, INK2, 4
        else:
            side = -1 if holder == k else 1         # which side of the holder's plate
            a, r, colour, width = ang(holder) + side * min(half * 0.55, 0.30), R_HELD, INK, 5.5
        x1, y1 = pt(r - 24, a)
        x2, y2 = pt(r + 24, a)
        o.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{colour}" '
                 f'stroke-width="{width}" stroke-linecap="round">'
                 f'<title>chopstick c{k}: '
                 f'{"on the table" if holder is None else f"held by P{holder}"}</title></line>')
        lx, ly = pt(r - 38, a)
        o.append(f'<text x="{lx:.1f}" y="{ly + 4:.1f}" text-anchor="middle" font-size="10.5" '
                 f'font-family="{MONO}" fill="{INK2}">c{k}</text>')

    # "waits for" arrows (only the semaphore version has them)
    for i in range(n):
        c = data["want"][i]
        if c is None or data["holder"][c] is None or data["holder"][c] == i:
            continue
        j = data["holder"][c]
        ax, ay = pt(R_PHIL, ang(i))
        bx, by = pt(R_PHIL, ang(j))
        dx, dy = bx - ax, by - ay
        d = math.hypot(dx, dy) or 1
        ux, uy = dx / d, dy / d
        nx, ny = -uy * 9, ux * 9                    # shift sideways so P0<->P1 do not overlap
        sx, sy = ax + ux * 42 + nx, ay + uy * 42 + ny
        ex, ey = bx - ux * 46 + nx, by - uy * 46 + ny
        colour = STATE_STYLE["X"][0] if deadlock else INK
        o.append(f'<line x1="{sx:.1f}" y1="{sy:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="{colour}" '
                 f'stroke-width="2.5" stroke-dasharray="{"0" if deadlock else "6 4"}"/>')
        hx, hy = ex + ux * 10, ey + uy * 10
        o.append(f'<path d="M{hx:.1f} {hy:.1f} L{ex - uy * 6:.1f} {ey + ux * 6:.1f} '
                 f'L{ex + uy * 6:.1f} {ey - ux * 6:.1f} Z" fill="{colour}">'
                 f'<title>P{i} waits for c{c}, which P{j} holds</title></path>')

    # philosophers
    for i in range(n):
        st = "X" if deadlock else data["state"][i]
        fill, ink, word = STATE_STYLE[st]
        x, y = pt(R_PHIL, ang(i))
        if f"P{i}" == actor:
            o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="42" fill="none" stroke="{INK}" stroke-width="2.5"/>')
        o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="35" fill="{fill}" stroke="{SURFACE}" '
                 f'stroke-width="2" filter="url(#lift)">'
                 f'<title>P{i}: {word}, meals eaten: {data["meals"][i]}</title></circle>')
        o.append(f'<text x="{x:.1f}" y="{y - 1:.1f}" text-anchor="middle" font-size="16" '
                 f'font-weight="700" fill="{ink}">P{i}</text>')
        o.append(f'<text x="{x:.1f}" y="{y + 14:.1f}" text-anchor="middle" font-size="10.5" '
                 f'fill="{ink}">{word}</text>')
        # caption beside the circle: meals eaten (+ optional badge).  It goes
        # above philosophers in the upper half of the table and below the
        # others, nudged outwards so it clears the "waits for" arrows.
        ca, sa = math.cos(ang(i)), math.sin(ang(i))
        tx = x + (14 if ca > 0.3 else -14 if ca < -0.3 else 0)
        tx = max(64, min(W - 64, tx))
        note = f'meals: {data["meals"][i]}'
        if sa < 0.2:                                    # above
            y_meals, y_badge = (y - 62, y - 47) if i in badges else (y - 47, None)
        else:                                           # below
            y_meals, y_badge = y + 54, y + 69
        o.append(f'<text x="{tx:.1f}" y="{y_meals:.1f}" text-anchor="middle" font-size="11.5" '
                 f'fill="{INK2}">{note}</text>')
        if i in badges:
            o.append(f'<text x="{tx:.1f}" y="{y_badge:.1f}" text-anchor="middle" font-size="11" '
                     f'font-weight="700" fill="{INK}">{esc(badges[i])}</text>')

    # centre text
    if deadlock:
        o.append(f'<text x="{cx}" y="{cy - 2}" text-anchor="middle" font-size="24" font-weight="800" '
                 f'fill="{STATE_STYLE["X"][0]}">DEADLOCK</text>')
        o.append(f'<text x="{cx}" y="{cy + 18}" text-anchor="middle" font-size="12" fill="{INK}">'
                 f'circular wait</text>')
    elif centre:
        y0 = cy - (len(centre) - 1) * 9
        for i, line in enumerate(centre):
            o.append(f'<text x="{cx}" y="{y0 + i * 18}" text-anchor="middle" '
                     f'font-size="{13 if i == 0 else 12}" font-weight="{700 if i == 0 else 400}" '
                     f'fill="{INK if i == 0 else INK2}" '
                     f'font-family="{FONT if i == 0 else MONO}">{esc(line)}</text>')

    o.append("</svg>")
    return "".join(o)


# ---------------------------------------------------------------------------
# The race: two threads and one shared counter
# ---------------------------------------------------------------------------

def race_svg(snap: dict) -> str:
    """Draw the two threads, their private registers and the shared counter.

    With the monitor the counter sits in a room that holds one thread at a
    time; the other thread queues at the door."""
    d = snap["data"]
    protected, lines = d["protected"], d["lines"]
    threads = snap["threads"]
    mon = snap["monitors"].get("Counter", {"owner": None, "entry": []})
    actor, code = snap["actor"], snap["code"]
    over = snap["kind"] == "finished"
    W, H = 760, 404
    CARD_W, TOP = 214, 20
    REG_Y, BOX_Y = TOP + 82, TOP + 70           # register tiles and the counter are level

    o = [f'<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img" '
         f'font-family="{FONT}" style="width:100%;height:auto;display:block">', DEFS,
         f'<rect width="{W}" height="{H}" fill="{SURFACE}"/>']

    reg_at = {}                                 # inner edge of each register tile, for the arrows
    for idx, t in enumerate(threads[:2]):
        name = t["name"]
        x0 = 16 if idx == 0 else W - 16 - CARD_W
        active = name == actor
        if t["status"] == "done":
            status = "finished"
        elif name == mon["owner"]:
            status = "inside the monitor"
        elif name in mon["entry"]:
            status = "waiting at the door"
        else:
            status = "ready"
        o.append(f'<rect x="{x0}" y="{TOP}" width="{CARD_W}" height="{H - 2 * TOP}" rx="14" '
                 f'fill="{SURFACE}" stroke="{INK if active else AXIS}" '
                 f'stroke-width="{2.5 if active else 1.2}"/>')
        o.append(_token(x0 + 32, TOP + 34, name, t["role"], r=19))
        o.append(f'<text x="{x0 + 62}" y="{TOP + 31}" font-size="15" font-weight="700" '
                 f'fill="{INK}">Thread {esc(name)}</text>')
        o.append(f'<text x="{x0 + 62}" y="{TOP + 48}" font-size="11.5" fill="{INK2}">{status}</text>')

        o.append(_label(x0 + 16, REG_Y - 8, "Private register"))
        o.append(f'<rect x="{x0 + 14}" y="{REG_Y}" width="{CARD_W - 28}" height="52" rx="10" '
                 f'fill="{PLANE}" stroke="{AXIS}"/>')
        value = "-" if d["reg"][name] is None else str(d["reg"][name])
        o.append(f'<text x="{x0 + CARD_W / 2}" y="{REG_Y + 35}" text-anchor="middle" font-size="23" '
                 f'font-weight="700" font-family="{MONO}" fill="{INK}">reg = {value}</text>')
        reg_at[name] = (x0 + CARD_W - 14 if idx == 0 else x0 + 14, REG_Y + 26, idx)

        o.append(_label(x0 + 16, REG_Y + 82, "Its program"))
        pc = d["pc"][name]
        y = REG_Y + 108
        for j, line in enumerate(lines):
            is_next = j == pc and t["status"] != "done"
            done = j < pc
            if is_next:
                o.append(f'<rect x="{x0 + 10}" y="{y - 17}" width="{CARD_W - 20}" height="25" rx="6" '
                         f'fill="#ffe9a8"/>'
                         f'<rect x="{x0 + 10}" y="{y - 17}" width="4" height="25" fill="#d28e05"/>')
            mark = "done" if done else ("next" if is_next else "")
            o.append(f'<text x="{x0 + 22}" y="{y}" font-size="12.5" font-family="{MONO}" '
                     f'font-weight="{700 if is_next else 400}" fill="{INK2 if done else INK}" '
                     f'text-decoration="{"line-through" if done else "none"}">{esc(line)}</text>')
            if mark:
                o.append(f'<text x="{x0 + CARD_W - 18}" y="{y}" text-anchor="end" font-size="10" '
                         f'font-weight="700" letter-spacing="0.5" '
                         f'fill="{INK2 if done else "#8a5a00"}">{mark.upper()}</text>')
            y += 29

    # ---- the shared counter in the middle ----
    cx = W / 2
    bx, bw = cx - 132, 264
    if protected:
        o.append(_label(bx, TOP + 14, "Monitor  Counter"))
        o.append(f'<rect x="{bx}" y="{TOP + 22}" width="{bw}" height="216" rx="16" fill="{SURFACE}" '
                 f'stroke="{INK}" stroke-width="2" filter="url(#soft)"/>')
        o.append(_label(bx + 16, TOP + 46, "Shared data (private)"))
        o.append(_label(bx + 16, TOP + 170, "Running inside (max 1)"))
        o.append(f'<circle cx="{bx + 42}" cy="{TOP + 204}" r="24" fill="{PLANE}" stroke="{AXIS}" '
                 f'stroke-width="1.5" stroke-dasharray="5 4"/>')
        if mon["owner"]:
            owner = next(t for t in threads if t["name"] == mon["owner"])
            o.append(_token(bx + 42, TOP + 204, owner["name"], owner["role"], r=19,
                            active=owner["name"] == actor))
            o.append(f'<text x="{bx + 80}" y="{TOP + 209}" font-size="12.5" font-weight="700" '
                     f'fill="{INK}">holds the monitor</text>')
        else:
            o.append(f'<text x="{bx + 80}" y="{TOP + 209}" font-size="12.5" fill="{INK2}">nobody</text>')
        # entry queue under the room
        o.append(_label(bx, TOP + 262, "Entry queue (the door)"))
        o.append(f'<rect x="{bx}" y="{TOP + 270}" width="{bw}" height="48" rx="24" fill="{PLANE}" '
                 f'stroke="{AXIS}"/>')
        if mon["entry"]:
            for j, name in enumerate(mon["entry"]):
                t = next(x for x in threads if x["name"] == name)
                o.append(_token(bx + 30 + j * 44, TOP + 294, name, t["role"], active=name == actor))
        else:
            o.append(f'<text x="{bx + 22}" y="{TOP + 298}" font-size="11.5" fill="{INK2}">empty</text>')
    else:
        o.append(_label(bx, TOP + 14, "Shared memory, no protection"))
        o.append(f'<rect x="{bx}" y="{TOP + 22}" width="{bw}" height="216" rx="16" fill="{SURFACE}" '
                 f'stroke="{AXIS}" stroke-width="1.5" stroke-dasharray="7 5"/>')
    o.append(f'<rect x="{bx + 32}" y="{BOX_Y}" width="{bw - 64}" height="74" rx="12" fill="#dbeafc" '
             f'stroke="#84b9f3"/>')
    o.append(f'<text x="{cx}" y="{BOX_Y + 49}" text-anchor="middle" font-size="32" font-weight="700" '
             f'font-family="{MONO}" fill="{INK}">count = {d["count"]}</text>')

    # ---- data flow of the instruction that just ran ----
    if actor in reg_at and code in ("load", "store"):
        rx, ry, idx = reg_at[actor]
        ex = bx + 32 if idx == 0 else bx + bw - 32      # edge of the counter on that side
        ey = BOX_Y + 37
        x1, y1, x2, y2 = (ex, ey, rx, ry) if code == "load" else (rx, ry, ex, ey)
        sign = 1 if x2 > x1 else -1
        o.append(f'<path d="M{x1:.0f} {y1:.0f} L{x2 - 9 * sign:.0f} {y2:.0f}" fill="none" '
                 f'stroke="{INK}" stroke-width="2.4"/>')
        o.append(f'<path d="M{x2:.0f} {y2:.0f} l{-11 * sign} -7 l0 14 Z" fill="{INK}"/>')
        mx = (x1 + x2) / 2
        word = "read" if code == "load" else "write"
        o.append(f'<rect x="{mx - 21:.0f}" y="{(y1 + y2) / 2 - 24:.0f}" width="42" height="17" rx="8" '
                 f'fill="{INK}"/>'
                 f'<text x="{mx:.0f}" y="{(y1 + y2) / 2 - 12:.0f}" text-anchor="middle" font-size="10.5" '
                 f'font-weight="700" fill="#ffffff">{word}</text>')

    # ---- verdict ----
    vy = H - TOP - 42
    if over:
        ok = d["count"] == d["expected"]
        text = (f'count = {d["count"]}: correct' if ok
                else f'count = {d["count"]}, expected {d["expected"]}: update lost')
        o.append(f'<rect x="{bx}" y="{vy}" width="{bw}" height="38" rx="19" '
                 f'fill="{GOOD if ok else BAD}"/>')
        o.append(f'<text x="{cx}" y="{vy + 24.5}" text-anchor="middle" font-size="14" '
                 f'font-weight="700" fill="#ffffff">{esc(text)}</text>')
    else:
        o.append(f'<text x="{cx}" y="{vy + 24}" text-anchor="middle" font-size="12.5" '
                 f'fill="{INK2}">two increments: count should end at {d["expected"]}</text>')

    o.append("</svg>")
    return "".join(o)

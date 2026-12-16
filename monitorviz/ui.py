"""Shared Streamlit building blocks: the look of the app (CSS), the page
header, the two kinds of controls (Back / Next, and one button per thread),
the sentence for the current step and the highlighted pseudo-code."""
from __future__ import annotations

import base64
import html
import re

import streamlit as st

from .theme import BRAND, GRID, INK, INK2, KIND_STYLE, MONO, PLANE

esc = html.escape

CSS = f"""
<style>
:root {{
  --ink: {INK}; --ink2: {INK2}; --line: {GRID}; --plane: {PLANE}; --brand: {BRAND};
  --canvas: #f3f5f9; --card-shadow: 0 1px 2px rgba(15,23,42,.04), 0 6px 20px rgba(15,23,42,.06);
}}

/* ---------- page frame ---------- */
.stApp {{ background: var(--canvas); }}
[data-testid="stHeader"] {{ background: transparent; }}
[data-testid="stMainBlockContainer"] {{ padding: 1.1rem 2.6rem 3rem 2.6rem; max-width: 1320px; }}
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] {{ gap: .7rem; }}
[data-testid="stWidgetLabel"] p {{ font-size: 12.5px; font-weight: 600; color: var(--ink2); }}
[data-testid="stCaptionContainer"] p {{ color: var(--ink2); }}

/* ---------- sidebar ---------- */
[data-testid="stSidebar"] {{ background: linear-gradient(180deg, #0a1120 0%, #101b33 55%, #172a55 100%);
                             border-right: 0; }}
[data-testid="stSidebar"] [data-testid="stSidebarHeader"] {{ padding-top: 1.1rem; height: auto; }}
[data-testid="stSidebar"] [data-testid="stSidebarHeader"] img {{ height: 44px; max-width: 100%; }}
[data-testid="stSidebar"] button svg, [data-testid="stSidebar"] button span {{ color: #94a3b8; }}
[data-testid="stSidebarNav"] {{ padding-top: .6rem; }}
[data-testid="stSidebarNavLink"] {{ border-radius: 10px; padding: 9px 12px; margin: 3px 0; }}
[data-testid="stSidebarNavLink"] span {{ color: #cbd5e1; font-weight: 500; font-size: 14.5px; }}
[data-testid="stSidebarNavLink"]:hover {{ background: rgba(255,255,255,.07); }}
[data-testid="stSidebarNavLink"][aria-current="page"] {{
    background: linear-gradient(90deg, rgba(59,130,246,.38), rgba(124,58,237,.22));
    box-shadow: inset 3px 0 0 #60a5fa; }}
[data-testid="stSidebarNavLink"][aria-current="page"] span {{ color: #ffffff; font-weight: 700; }}
[data-testid="stSidebarNavSeparator"] {{ display: none; }}
/* the button that closes the sidebar is always shown, not only on hover */
[data-testid="stSidebarCollapseButton"], [data-testid="stSidebarCollapseButton"] button {{
    visibility: visible; }}
/* the button that opens a closed sidebar again: a white button with a label, and the
   page starts below it (by default it is a dark icon on top of the dark page header) */
[data-testid="stExpandSidebarButton"] {{
    width: auto; height: 34px; padding: 0 12px 0 6px; gap: 2px; border-radius: 10px;
    background: #ffffff; border: 1px solid #cbd5e1; box-shadow: var(--card-shadow); }}
[data-testid="stExpandSidebarButton"]::after {{
    content: "Pages"; font-size: 13px; font-weight: 700; color: var(--ink); line-height: 1; }}
[data-testid="stExpandSidebarButton"] [data-testid="stIconMaterial"] {{ color: var(--brand); }}
[data-testid="stExpandSidebarButton"]:hover {{ background: #eff6ff; border-color: #93c5fd; }}
.stApp:has([data-testid="stExpandSidebarButton"]) [data-testid="stMainBlockContainer"] {{
    padding-top: 3.9rem; }}
.mv-side {{ margin-top: 10px; border-top: 1px solid rgba(255,255,255,.1); padding-top: 14px;
            font-size: 12.5px; line-height: 1.55; color: #94a3b8; }}
.mv-side b {{ color: #e2e8f0; font-weight: 700; }}
.mv-side .pill {{ display: inline-block; margin: 8px 6px 0 0; padding: 3px 9px; border-radius: 999px;
                  font-size: 11px; font-weight: 700; color: #bfdbfe; background: rgba(96,165,250,.14);
                  border: 1px solid rgba(96,165,250,.3); }}

/* ---------- page header ---------- */
.mv-hero {{ position: relative; overflow: hidden; display: flex; align-items: center;
            justify-content: space-between; gap: 24px; border-radius: 18px; padding: 14px 24px 15px 24px;
            margin-bottom: 2px; color: #fff;
            background: linear-gradient(118deg, #0a1120 0%, #13224a 52%, #1d4ed8 135%);
            box-shadow: 0 10px 28px rgba(15,23,42,.18); }}
.mv-hero::before {{ content: ""; position: absolute; right: -70px; top: -110px; width: 320px; height: 320px;
                    border-radius: 50%; background: radial-gradient(circle, rgba(96,165,250,.38),
                    rgba(96,165,250,0) 68%); }}
.mv-hero::after {{ content: ""; position: absolute; right: 150px; bottom: -150px; width: 260px; height: 260px;
                   border-radius: 50%; background: radial-gradient(circle, rgba(167,139,250,.28),
                   rgba(167,139,250,0) 68%); }}
.mv-hero > div {{ position: relative; z-index: 1; }}
.mv-hero > div:first-child {{ flex: 1 1 auto; min-width: 0; }}
.mv-hero .eyebrow {{ font-size: 11.5px; font-weight: 700; letter-spacing: .14em; text-transform: uppercase;
                     color: #93c5fd; }}
.mv-hero .title {{ font-size: 26px; line-height: 1.15; font-weight: 800; letter-spacing: -.02em;
                   margin: 2px 0 3px 0; }}
.mv-hero .sub {{ font-size: 14.5px; line-height: 1.4; color: #cbd5e1; max-width: 780px; }}

/* ---------- cards (containers created with key="card_...") ---------- */
[class*="st-key-card_"] {{ background: #fff; border: 1px solid var(--line); border-radius: 16px;
                           padding: 14px 18px 16px 18px; box-shadow: var(--card-shadow); }}
[class*="st-key-deck_"] {{ background: linear-gradient(180deg, #f2f6ff, #eaf1ff); border: 1px solid #cfdcf7;
                           border-radius: 16px; padding: 12px 16px 13px 16px; gap: .6rem; }}

/* ---------- buttons ---------- */
[data-testid="stMain"] [data-testid^="stBaseButton-"] p {{ white-space: nowrap; }}
[data-testid="stMain"] [data-testid^="stBaseButton-"] {{ border-radius: 10px; font-weight: 600;
    transition: transform .12s ease, box-shadow .12s ease, filter .12s ease, border-color .12s ease; }}
[data-testid="stMain"] [data-testid="stBaseButton-secondary"] {{ background: #fff; border: 1px solid #d3dae6;
    color: var(--ink); box-shadow: 0 1px 2px rgba(15,23,42,.05); }}
[data-testid="stMain"] [data-testid="stBaseButton-secondary"]:hover:not(:disabled) {{
    border-color: var(--brand); color: var(--brand); transform: translateY(-1px);
    box-shadow: 0 4px 12px rgba(37,99,235,.16); }}
[data-testid="stMain"] [data-testid="stBaseButton-primary"] {{
    background: linear-gradient(180deg, #3b82f6, #2563eb); border: 1px solid #1d4ed8; color: #fff;
    box-shadow: 0 2px 8px rgba(37,99,235,.32); }}
[data-testid="stMain"] [data-testid="stBaseButton-primary"]:hover:not(:disabled) {{
    filter: brightness(1.07); transform: translateY(-1px); box-shadow: 0 6px 14px rgba(37,99,235,.34); }}
[data-testid="stMain"] [data-testid^="stBaseButton-"]:disabled {{ opacity: .5; box-shadow: none; }}
/* thread buttons take the colour of the thread they run */
[class*="_run_T2"] [data-testid="stBaseButton-primary"] {{
    background: linear-gradient(180deg, #ea6a24, #d4520f); border-color: #b9460b;
    box-shadow: 0 2px 8px rgba(212,82,15,.32); }}
[class*="st-key-dp_run_P"] [data-testid="stBaseButton-primary"] {{
    background: linear-gradient(180deg, #7c5cf0, #6a4ce2); border-color: #5539c9;
    box-shadow: 0 2px 8px rgba(106,76,226,.32); }}
[data-testid="stBaseButton-segmented_control"], [data-testid="stBaseButton-segmented_controlActive"] {{
    font-weight: 600; }}
[data-testid="stBaseButton-segmented_controlActive"] {{ background: #e8f0ff; border-color: var(--brand);
    color: #1d4ed8; }}

/* ---------- figures ---------- */
.mv-card {{ border: 1px solid var(--line); border-radius: 16px; overflow: hidden; background: #fff;
            box-shadow: var(--card-shadow); }}
[data-testid="stPlotlyChart"] {{ border: 1px solid var(--line); border-radius: 16px;
                                 box-shadow: var(--card-shadow); overflow: hidden; }}

/* ---------- the sentence for the current step ---------- */
.mv-banner {{ display: flex; align-items: center; gap: 16px; border: 1px solid var(--line);
              border-left: 5px solid var(--c); background: #fff; border-radius: 12px;
              padding: 9px 16px 10px 14px; min-height: 66px; box-shadow: var(--card-shadow); }}
.mv-banner .meta {{ flex: none; width: 96px; text-align: center; }}
.mv-banner .tag {{ display: inline-block; font-size: 10.5px; font-weight: 800; letter-spacing: .08em;
                   color: #fff; background: var(--c); border-radius: 999px; padding: 3px 10px; }}
.mv-banner .step {{ display: block; font-size: 11.5px; color: var(--ink2); font-weight: 600;
                    margin-top: 3px; }}
.mv-banner .txt {{ font-size: 15.5px; line-height: 1.42; color: var(--ink); }}

/* ---------- pseudo-code ---------- */
.mv-code {{ font-family: {MONO}; font-size: 12.4px; line-height: 1.68; background: #0f172a; color: #d5deeb;
            border-radius: 14px; padding: 0 0 12px 0; overflow-x: auto; box-shadow: var(--card-shadow); }}
.mv-code .bar {{ display: flex; align-items: center; gap: 6px; padding: 9px 14px 8px 14px; margin-bottom: 6px;
                 border-bottom: 1px solid rgba(255,255,255,.08); font-family: system-ui, 'Segoe UI', sans-serif;
                 font-size: 11px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase;
                 color: #7f8ea3; }}
.mv-code .bar i {{ width: 9px; height: 9px; border-radius: 50%; background: #334155; display: inline-block; }}
.mv-code .bar span {{ margin-left: 8px; }}
.mv-code .ln {{ padding: 0 16px; white-space: pre; }}
.mv-code .ln.on {{ background: rgba(250,204,21,.17); box-shadow: inset 4px 0 0 #facc15; color: #fff;
                   font-weight: 700; }}
.mv-code .kw {{ color: #93c5fd; }}
.mv-code .op {{ color: #fcd34d; }}
.mv-code .cm {{ color: #7f8ea3; font-style: italic; }}
.mv-code .who {{ font-family: system-ui, 'Segoe UI', sans-serif; font-size: 11px; font-weight: 800;
                 background: #facc15; color: #0f172a; border-radius: 999px; padding: 1px 8px;
                 margin-left: 12px; }}

.mv-hint {{ text-align: right; font-size: 12.5px; font-weight: 600; color: var(--ink2); }}
</style>
"""


def inject_css() -> None:
    st.html(CSS)


PAGES = 4


def header(page: int, kicker: str, title: str, sub: str) -> None:
    """The banner at the top of every page."""
    st.html(
        f'<div class="mv-hero"><div>'
        f'<div class="eyebrow">Page {page} of {PAGES} &nbsp;&middot;&nbsp; {esc(kicker)}</div>'
        f'<div class="title" role="heading" aria-level="1">{esc(title)}</div>'
        f'<div class="sub">{esc(sub)}</div></div></div>')


def card(svg: str, alt: str = "diagram", max_width: int | None = None) -> None:
    """Show an SVG figure inside a card (centred if max_width is given).

    st.html() removes inline <svg> for safety, so the drawing is embedded as
    an image with a data: URI instead.
    """
    b64 = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    limit = f' style="max-width:{max_width}px;margin:0 auto"' if max_width else ""
    st.html(f'<div class="mv-card"{limit}><img alt="{esc(alt)}" style="width:100%;display:block" '
            f'src="data:image/svg+xml;base64,{b64}"></div>')


def choice(label: str, options: dict, key: str) -> str:
    """A two-way switch that always keeps exactly one option selected.

    options = {value: text shown on the button}.  The value lives in
    st.session_state[key]."""
    ss = st.session_state
    if ss.get(key) not in options:
        ss[key] = next(iter(options))
    ss[f"{key}__last"] = ss[key]

    def keep():                             # clicking the active option must not clear it
        if ss.get(key) is None:
            ss[key] = ss[f"{key}__last"]
    st.segmented_control(label, list(options), format_func=options.get, key=key, on_change=keep,
                         label_visibility="collapsed")
    return ss[key] if ss[key] in options else ss[f"{key}__last"]


def _deck_top(lead, hint: str) -> None:
    """First row of a control box: the switch on the left, a short hint on the right."""
    left, right = st.columns([1, 1], vertical_alignment="center")
    if lead:
        with left:
            lead()
    right.html(f'<div class="mv-hint">{esc(hint)}</div>')


# ---------------------------------------------------------------------------
# Controls 1: Back / Next through a run that is already complete
# ---------------------------------------------------------------------------

def stepper(key: str, n: int, sig: str, lead=None) -> int:
    """Draw Back / Next / Restart and return the index of the snapshot to show.

    n    : number of snapshots
    sig  : any string describing the scenario; when it changes, start again
    lead : optional function that draws one more widget at the start of the row
    """
    ss = st.session_state
    ik, sk = f"{key}_i", f"{key}_sig"
    if ss.get(sk) != sig:
        ss[sk], ss[ik] = sig, 0
    i = max(0, min(int(ss[ik]), n - 1))

    def go(to: int) -> None:
        ss[ik] = to

    with st.container(key=f"deck_{key}"):
        _deck_top(lead, f"Press Next to run one step  |  step {i} of {n - 1}")
        cols = st.columns([1.35, 1.35, 6.35, 1.35], vertical_alignment="center", gap="small")
        cols[0].button("Back", icon=":material/chevron_left:", key=f"{key}_back", width="stretch",
                       disabled=i == 0, on_click=go, args=(i - 1,))
        cols[1].button("Next", icon=":material/chevron_right:", key=f"{key}_next", width="stretch",
                       type="primary", disabled=i >= n - 1, on_click=go, args=(i + 1,))
        cols[3].button("Restart", icon=":material/restart_alt:", key=f"{key}_restart",
                       width="stretch", disabled=i == 0, on_click=go, args=(0,))
    return i


# ---------------------------------------------------------------------------
# Controls 2: the user is the scheduler (one button per thread)
# ---------------------------------------------------------------------------

def script(key: str, sig: str) -> tuple:
    """The threads the user has clicked so far, in order.  The list is cleared
    whenever `sig` (any string describing the scenario) changes."""
    ss = st.session_state
    if ss.get(f"{key}_sig") != sig:
        ss[f"{key}_sig"], ss[f"{key}_script"] = sig, []
    return tuple(ss[f"{key}_script"])


def director(key: str, run: dict, lead=None, preset: tuple | None = None, build=None) -> None:
    """One button per thread; a click runs that thread's next step.

    run    : the scenario built from the clicks so far (needs "snaps" and "ready")
    lead   : optional function that draws one more widget at the start of the row
    preset : (button label, list of thread names) - a ready-made start
    build  : function(script tuple) -> run.  When given, a "Run to end" button
             lets the threads take turns until nothing can run any more.
    """
    ss = st.session_state
    sk = f"{key}_script"
    threads = run["snaps"][-1]["threads"]
    names = [t["name"] for t in threads]
    ready = set(run["ready"])

    def push(name: str) -> None:
        ss[sk] = ss[sk] + [name]

    def restart(new=()) -> None:
        ss[sk] = list(new)

    def finish() -> None:                   # take turns until nothing can run
        chosen, r = list(ss[sk]), run
        last = chosen[-1] if chosen else names[-1]
        while r["ready"] and len(chosen) < 200:
            k = names.index(last)
            last = next(n for n in names[k + 1:] + names[:k + 1] if n in r["ready"])
            chosen.append(last)
            r = build(tuple(chosen))
        ss[sk] = chosen

    with st.container(key=f"deck_{key}"):
        _deck_top(lead, "You are the scheduler: click a thread to run its next step")
        widths = [1.3 if len(names) <= 2 else 0.95] * len(names)
        tail = ([1.95] if preset else []) + ([1.6] if build else []) + [1.35]
        gap = max(0.3, 10.4 - sum(widths) - sum(tail))
        cols = st.columns(widths + [gap] + tail, vertical_alignment="center", gap="small")
        for c, t in zip(cols, threads):
            name = t["name"]
            if name in ready:
                icon, tip = ":material/play_arrow:", f"Run the next step of {name}"
            elif t["status"] == "done":
                icon, tip = ":material/check:", f"{name} has finished"
            else:
                icon, tip = ":material/block:", f"{name} is blocked and cannot run"
            c.button(name, key=f"{key}_run_{name}", icon=icon, width="stretch",
                     disabled=name not in ready, help=tip, on_click=push, args=(name,),
                     type="primary" if name in ready else "secondary")
        rest = list(cols[len(names) + 1:])
        if preset:
            rest.pop(0).button(preset[0], key=f"{key}_preset", icon=":material/bolt:",
                               width="stretch", on_click=restart, args=(list(preset[1]),))
        if build:
            rest.pop(0).button("Run to end", key=f"{key}_finish", icon=":material/fast_forward:",
                               width="stretch", disabled=not ready, on_click=finish,
                               help="Let the threads take turns until nothing can run any more")
        rest.pop(0).button("Restart", key=f"{key}_restart", icon=":material/restart_alt:",
                           width="stretch", disabled=not ss[sk], on_click=restart)


# ---------------------------------------------------------------------------
# What happened, and where in the code
# ---------------------------------------------------------------------------

def banner(snap: dict) -> None:
    """The sentence saying what happened in the current step."""
    colour, tag = KIND_STYLE.get(snap["kind"], KIND_STYLE["act"])
    st.html(
        f'<div class="mv-banner" style="--c:{colour}">'
        f'<div class="meta"><span class="tag">{tag}</span>'
        f'<span class="step">step {snap["step"]}</span></div>'
        f'<div class="txt">{esc(snap["text"])}</div></div>')


_KEYWORDS = re.compile(r"\b(monitor|procedure|condition|semaphore|philosopher|while|if|else|"
                       r"enum|int|item)\b")
_OPS = re.compile(r"\b(wait|signal)\b")


def _paint(line: str) -> str:
    """Very small syntax colouring for the pseudo-code."""
    body, slash, comment = line.partition("//")
    out = _OPS.sub(r'<span class="op">\1</span>',
                   _KEYWORDS.sub(r'<span class="kw">\1</span>', esc(body)))
    if slash:
        out += f'<span class="cm">//{esc(comment)}</span>'
    return out


def code_panel(code: list[tuple], active: str | None, actor: str | None = None,
               title: str = "pseudo-code") -> None:
    """Pseudo-code with the line(s) just executed highlighted."""
    tags = set((active or "").split("|")) - {""}
    rows, badged = [], False
    for tag, line in code:
        on = tag is not None and tag in tags
        who = ""
        if on and actor and not badged:
            who, badged = f'<span class="who">{esc(actor)}</span>', True
        rows.append(f'<div class="ln{" on" if on else ""}">{_paint(line) or "&nbsp;"}{who}</div>')
    st.html(f'<div class="mv-code"><div class="bar"><i></i><i></i><i></i>'
            f'<span>{esc(title)}</span></div>{"".join(rows)}</div>')

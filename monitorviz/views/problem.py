"""Page 1 - The problem: two threads add 1 to the same counter."""
from __future__ import annotations

import streamlit as st

from .. import ui
from ..scenarios import build_race
from ..svg import race_svg

WHERE = {"bare": "Without monitor", "monitor": "With monitor"}


def render() -> None:
    ui.header(1, "The problem", "Two threads, one counter",
              "T1 and T2 each add 1 to count. Click a thread to run its next instruction, "
              "first without a monitor and then with one.")

    protected = st.session_state.get("race_where") == "monitor"
    clicks = ui.script("race", repr(protected))
    run = build_race(protected, clicks)
    snap = run["snaps"][-1]

    ui.director("race", run, lead=lambda: ui.choice("The counter is shared", WHERE, key="race_where"))
    ui.banner(snap)
    ui.card(race_svg(snap), alt="two threads and a shared counter", max_width=860)

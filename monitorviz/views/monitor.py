"""Page 2 - Inside a monitor: the bounded buffer, one step at a time."""
from __future__ import annotations

import streamlit as st

from .. import ui
from ..scenarios import build_bb_monitor
from ..svg import monitor_svg

RULES = {"mesa": "Mesa rule", "hoare": "Hoare rule"}


def render() -> None:
    ui.header(2, "How it works", "Inside a monitor",
              "Two consumers and two producers share a buffer with two slots. "
              "Only one thread can be inside the monitor at a time.")

    rule = st.session_state.get("mon_rule")
    if rule not in RULES:
        rule = "mesa"
    run = build_bb_monitor(rule)
    snaps = run["snaps"]
    i = ui.stepper("mon", len(snaps), rule,
                   lead=lambda: ui.choice("Signal rule", RULES, key="mon_rule"))
    snap = snaps[i]
    ui.banner(snap)

    left, right = st.columns([2.05, 1], vertical_alignment="top")
    with left:
        hot = set()                         # outline the queue used in this step
        if snap["kind"] in ("wait", "signal") and snap["code"]:
            hot.add("not_full" if snap["code"] in ("insert.wait", "remove.signal") else "not_empty")
        ui.card(monitor_svg(
            snap["monitors"]["BoundedBuffer"], snap["threads"], snap["data"],
            actor=snap["actor"], hot=hot,
            lanes=[("not_full", "producers sleep here"), ("not_empty", "consumers sleep here")],
            urgent=("signallers", "parked after a signal") if rule == "hoare" else None),
            alt="the monitor, its queues and the buffer")
    with right:
        ui.code_panel(run["code"], snap["code"], snap["actor"], title="monitor BoundedBuffer")

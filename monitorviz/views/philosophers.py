"""Page 3 - Dining philosophers: deadlock without a monitor, none with it."""
from __future__ import annotations

import streamlit as st

from .. import ui
from ..scenarios import build_dp_monitor, build_dp_naive
from ..svg import table_svg

HOW = {"naive": "Without monitor", "monitor": "With monitor"}
N = 5


def naive_table(snap: dict) -> str:
    """The table when every chopstick is a semaphore."""
    vals = " ".join(str(snap["sems"][f"chopstick[{k}]"]["value"]) for k in range(N))
    return table_svg(snap["data"], actor=snap["actor"], deadlock=snap["kind"] == "deadlock",
                     centre=["one semaphore per chopstick", f"chopstick[] = {vals}"])


def monitor_table(snap: dict) -> str:
    """The table when the philosophers use the monitor."""
    m = snap["monitors"]["DiningPhilosophers"]
    badges = {}
    for i in range(N):
        if m["owner"] == f"P{i}":
            badges[i] = "in the monitor"
        elif f"P{i}" in m["entry"]:
            badges[i] = "in entry queue"
        elif m["conds"][f"self[{i}]"]:
            badges[i] = f"asleep on self[{i}]"
    return table_svg(snap["data"], actor=snap["actor"], badges=badges,
                     centre=["monitor", "state[] = " + " ".join(snap["data"]["state"])])


def render() -> None:
    ui.header(3, "The classic test", "Dining philosophers",
              "Five philosophers, five chopsticks. Each needs the two beside them to eat. "
              "Try to deadlock the table.")

    naive = st.session_state.get("dp_how") != "monitor"
    build = build_dp_naive if naive else build_dp_monitor
    clicks = ui.script("dp", repr(naive))
    run = build(clicks)
    snap = run["snaps"][-1]

    ui.director("dp", run, build=build,
                preset=("All get hungry", [f"P{i}" for i in range(N)]),
                lead=lambda: ui.choice("Chopsticks are taken", HOW, key="dp_how"))
    ui.banner(snap)

    left, right = st.columns([1.25, 1], vertical_alignment="top")
    with left:
        ui.card(naive_table(snap) if naive else monitor_table(snap), alt="the table")
    with right:
        ui.code_panel(run["code"], snap["code"], snap["actor"],
                      title="semaphore per chopstick" if naive else "monitor DiningPhilosophers")

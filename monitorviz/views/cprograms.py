"""Page 4 - Build and run the real C programs."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from .. import charts
from .. import crunner as cr
from .. import ui

# the arguments each kind of program is run with
ARGS = {"bb": "-p 3 -c 2 -n 8 -b 4 -d 10 -s 1",
        "dp": "-n 5 -m 3 -t 30 -e 30 -s 1",
        "deadlock": "-n 5 -m 3 -h 50"}
PLOT = dict(width="stretch", config={"displayModeBar": False})


def _ensure_built() -> bool:
    """Compile on first use (or after a source change).  Returns True if runnable."""
    if not cr.needs_build():
        return True
    if cr.gcc() is None:
        st.error("The C programs are not compiled and **gcc was not found**. On Ubuntu run "
                 "`sudo apt install build-essential` and then `make` in the project folder. "
                 "The other three pages work without a compiler.")
        return False
    with st.spinner("Compiling the C programs with gcc..."):
        ok, log = cr.build()
    if not ok:
        st.error("Compilation failed.")
        st.code(log, language="text")
    return ok


def _run_tab() -> None:
    ss = st.session_state
    with st.container(key="card_c_run"):
        c = st.columns([5, 1.2], vertical_alignment="bottom")
        prog = c[0].selectbox("Program", list(cr.PROGRAMS), key="c_prog",
                              format_func=lambda k: f"{k}  -  {cr.PROGRAMS[k]['title']}")
        kind = cr.PROGRAMS[prog]["kind"]
        if c[1].button("Run", type="primary", icon=":material/play_arrow:", key="c_run",
                       width="stretch"):
            with st.spinner("Running..."):
                ss["c_result"] = cr.run(prog, ARGS[kind].split())

    res: cr.RunResult | None = ss.get("c_result")
    if res is None or res.program != prog:
        return

    st.code(f"./build/{res.program} " + " ".join(res.args), language="bash")
    if res.code == 0:
        st.success(f"Exit status 0: **{res.values.get('RESULT', 'PASS')}**")
    elif res.code == 2:
        st.error("Exit status 2: **deadlock detected**")
    else:
        st.error(f"Exit status {res.code}: {res.outcome}")

    if kind == "bb" and len(res.events):
        times, counts = cr.buffer_occupancy(res.events)
        capacity = int(res.args[res.args.index("-b") + 1])
        st.plotly_chart(charts.occupancy_fig(times, counts, capacity), **PLOT)
    elif len(res.events):
        segs, rows, _ = cr.philosopher_segments(res.events)
        st.plotly_chart(charts.timeline_fig(segs, rows, "time (ms)",
                                            "What each philosopher was doing"), **PLOT)
    st.markdown("**Printed by the program**")
    st.code("\n".join(res.summary), language="text")


def _tests_tab() -> None:
    ss = st.session_state
    if st.button(f"Run all {len(cr.TESTS)} tests", type="primary", icon=":material/checklist:",
                 key="c_tests"):
        rows = []
        bar = st.progress(0.0, text="Running tests...")
        for j, (name, prog, args, expect) in enumerate(cr.TESTS):
            res = cr.run(prog, args.split(), csv=False)
            rows.append({"test": name, "command": f"./build/{prog} {args}",
                         "expected": cr.EXIT_MEANING[expect], "got": res.outcome,
                         "verdict": "PASS" if res.code == expect else "FAIL"})
            bar.progress((j + 1) / len(cr.TESTS), text=name)
        bar.empty()
        ss["c_tests_df"] = pd.DataFrame(rows)

    df: pd.DataFrame | None = ss.get("c_tests_df")
    if df is None:
        st.caption("The same cases as tests/run_tests.sh. Takes about ten seconds.")
        return
    passed = int((df["verdict"] == "PASS").sum())
    if passed == len(df):
        st.success(f"All {passed} tests passed.")
    else:
        st.error(f"{passed} passed, {len(df) - passed} failed.")
    st.dataframe(df, hide_index=True, width="stretch", height=560)


def render() -> None:
    ui.header(4, "The real code", "Run the C programs",
              "These are the C programs in src/, running with real POSIX threads.")
    if not _ensure_built():
        return
    run_tab, tests_tab = st.tabs(["Run a program", "Run the tests"])
    with run_tab:
        _run_tab()
    with tests_tab:
        _tests_tab()

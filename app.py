"""Monitors - an interactive visualizer.

CS-330 Operating Systems, Semester Project, Topic 05 (Monitors), Group 17.

Run with:

    pip install -r requirements.txt
    streamlit run app.py

Four pages, one idea each.  Pages 1 to 3 run a small simulator so that the
threads can be stepped; page 4 builds and runs the real C code in src/,
which is the graded core of the project (see README.md).
"""
import streamlit as st

from monitorviz import ui
from monitorviz.views import cprograms, monitor, philosophers, problem

# The mark: a room with one door and one thread inside.
MARK = ('<rect x="2" y="2" width="40" height="40" rx="11" fill="url(#g)"/>'
        '<rect x="12" y="11" width="20" height="22" rx="4" fill="none" stroke="#fff" stroke-width="2.4"/>'
        '<circle cx="22" cy="22" r="4.2" fill="#fff"/>'
        '<path d="M4 22 H13" stroke="#fff" stroke-width="2.4" stroke-linecap="round"/>'
        '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#3b82f6"/><stop offset="1" stop-color="#7c3aed"/>'
        '</linearGradient></defs>')
LOGO = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 230 44" width="230" height="44">'
        + MARK +
        '<text x="54" y="20" font-family="Segoe UI, system-ui, sans-serif" font-size="18" '
        'font-weight="800" fill="#ffffff">Monitors</text>'
        '<text x="54" y="37" font-family="Segoe UI, system-ui, sans-serif" font-size="11.5" '
        'font-weight="600" fill="#93a4bd" letter-spacing="0.6">INTERACTIVE VISUALIZER</text></svg>')
ICON = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 44 44" width="44" height="44">'
        + MARK + '</svg>')

st.set_page_config(page_title="Monitors | OS Project Topic 05",
                   page_icon=":material/meeting_room:", layout="wide")
ui.inject_css()
st.logo(LOGO, size="large", icon_image=ICON)

pages = [
    st.Page(problem.render, title="The problem", icon=":material/warning:",
            url_path="problem", default=True),
    st.Page(monitor.render, title="Inside a monitor", icon=":material/meeting_room:",
            url_path="monitor"),
    st.Page(philosophers.render, title="Dining philosophers", icon=":material/restaurant:",
            url_path="philosophers"),
    st.Page(cprograms.render, title="Run the C programs", icon=":material/terminal:",
            url_path="c-programs"),
]
nav = st.navigation(pages)

with st.sidebar:
    st.html('<div class="mv-side"><b>CS-330 Operating Systems</b><br>'
            'Semester project &middot; Topic 05<br>Group 17<br>'
            '<span class="pill">Pages 1 to 3: simulator</span>'
            '<span class="pill">Page 4: real C code</span></div>')

nav.run()

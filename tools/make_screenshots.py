"""Capture screenshots of the running Streamlit app for the slides.

Usage (the app must already be running on port 8501):

    streamlit run app.py
    python tools/make_screenshots.py

Needs the `playwright` package and an installed Chrome (no browser download).
Images are written to docs/screenshots/.  Each picture is the whole window
(1440 x 900); the ones marked tall=True are as tall as the page.

    python tools/make_screenshots.py 1366 768 some/folder    # other size, other folder
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from monitorviz.scenarios import build_bb_monitor  # noqa: E402

BASE = "http://localhost:8501"
W, H = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (1440, 900)
OUT = Path(sys.argv[3]) if len(sys.argv) > 3 else ROOT / "docs" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)


def settle(page, ms=900):
    """Wait until Streamlit has finished running the script."""
    page.wait_for_selector('[data-testid="stMainBlockContainer"]', timeout=30000)
    page.wait_for_timeout(ms)
    page.wait_for_function(
        "() => !document.querySelector('[data-testid=\"stStatusWidget\"]')", timeout=180000)
    page.wait_for_timeout(400)


def button(page, text):
    return page.locator('[data-testid="stMainBlockContainer"] button').filter(
        has=page.get_by_text(text, exact=True)).first


def click(page, *names):
    """Press buttons of the page one after the other, by their label."""
    for n in names:
        button(page, n).click()
        settle(page, 450)
    page.mouse.move(5, 5)                   # do not leave a tooltip in the picture
    page.wait_for_timeout(300)


def shot(page, name, tall=False):
    if tall:
        h = page.evaluate("""() => Math.ceil(document.querySelector(
            '[data-testid="stMainBlockContainer"]').getBoundingClientRect().height)""")
        page.set_viewport_size({"width": W, "height": min(max(h, H), 2600)})
        page.wait_for_timeout(600)
    page.screenshot(path=str(OUT / f"{name}.png"))
    if tall:
        page.set_viewport_size({"width": W, "height": H})
        page.wait_for_timeout(300)
    print("saved", name)


with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    ctx = browser.new_context(viewport={"width": W, "height": H}, device_scale_factor=2)
    page = ctx.new_page()

    # 1. the race: both threads read 0, so one update is lost
    page.goto(f"{BASE}/")
    settle(page, 2000)
    click(page, "T1", "T2", "T1", "T2", "T1", "T2")
    shot(page, "01_race_lost", tall=True)

    # 2. the same counter inside a monitor: T2 has to wait at the door
    click(page, "With monitor")
    click(page, "T1", "T2", "T1")
    shot(page, "02_race_monitor", tall=True)

    # 3. inside a monitor: the first signal that wakes a sleeping thread
    page.goto(f"{BASE}/monitor")
    settle(page, 2000)
    wakes = next(s["step"] for s in build_bb_monitor("mesa")["snaps"]
                 if s["kind"] == "signal" and "entry queue" in s["text"])
    click(page, *["Next"] * wakes)
    shot(page, "03_monitor_signal")

    # 4. dining philosophers without a monitor: deadlock
    page.goto(f"{BASE}/philosophers")
    settle(page, 2000)
    click(page, "All get hungry", "Run to end")
    shot(page, "04_deadlock", tall=True)

    # 5. the same clicks with the monitor: two eat, nobody holds one chopstick
    click(page, "With monitor")
    click(page, "All get hungry")
    shot(page, "05_with_monitor", tall=True)

    # 6. the real C program: bounded buffer
    page.goto(f"{BASE}/c-programs")
    settle(page, 4000)
    click(page, "Run")
    settle(page, 2500)
    shot(page, "06_c_bounded_buffer", tall=True)

    # 7. the real C program without a monitor: it deadlocks
    page.locator('[data-testid="stSelectbox"]').first.click()
    page.get_by_text("dp_deadlock", exact=False).first.click()
    settle(page)
    click(page, "Run")
    settle(page, 2500)
    shot(page, "07_c_deadlock", tall=True)

    # 8. the test suite
    page.get_by_role("tab", name="Run the tests").click()
    page.wait_for_timeout(500)
    click(page, "Run all 31 tests")
    settle(page, 12000)
    shot(page, "08_tests", tall=True)

    browser.close()

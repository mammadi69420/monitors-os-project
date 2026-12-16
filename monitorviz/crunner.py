"""Build and run the real C programs from the visualizer, and parse their output.

The C programs print one event per line when started with ``-C``::

    time_ms,actor,event,detail
    13.594,P3,HUNGRY,state=[T T T H T]
    # RESULT                  : PASS

Lines beginning with ``#`` are the summary.  Nothing here is needed to use
the C programs on their own (see the README).
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

try:
    import pandas as pd
except ImportError:      # tools/collect_results.py runs without pandas: it never reads traces
    pd = None

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
BUILD = ROOT / "build"
EXE = ".exe" if os.name == "nt" else ""
CFLAGS = ["-std=c11", "-Wall", "-Wextra", "-O2", "-pthread",
          "-D_POSIX_C_SOURCE=200809L", f"-I{SRC}"]

CV, SEM = "Condition variables (Mesa)", "Semaphores (Hoare)"

PROGRAMS = {
    "bb_cv": {"title": "Bounded buffer - monitor with condition variables",
              "sources": ["bounded_buffer.c", "monitor_pthread.c", "util.c"],
              "kind": "bb", "impl": CV},
    "bb_sem": {"title": "Bounded buffer - monitor built from semaphores",
               "sources": ["bounded_buffer.c", "monitor_sem.c", "util.c"],
               "kind": "bb", "impl": SEM},
    "dp_cv": {"title": "Dining philosophers - monitor with condition variables",
              "sources": ["dining_monitor.c", "monitor_pthread.c", "util.c"],
              "kind": "dp", "impl": CV},
    "dp_sem": {"title": "Dining philosophers - monitor built from semaphores",
               "sources": ["dining_monitor.c", "monitor_sem.c", "util.c"],
               "kind": "dp", "impl": SEM},
    "dp_deadlock": {"title": "Dining philosophers - NO monitor (deadlocks)",
                    "sources": ["dining_deadlock.c", "util.c"],
                    "kind": "deadlock", "impl": None},
}

# The same cases as tests/run_tests.sh: (name, program, arguments, expected exit status)
TESTS = [
    *[(f"bb_{i}_{n}", f"bb_{i}", a, e) for i in ("cv", "sem") for n, a, e in [
        ("typical", "-p 3 -c 2 -n 8 -b 4 -d 5", 0),
        ("capacity1", "-p 4 -c 4 -n 25 -b 1 -d 1", 0),
        ("1prod_8cons", "-p 1 -c 8 -n 40 -b 3 -d 1", 0),
        ("8prod_1cons", "-p 8 -c 1 -n 10 -b 2 -d 1", 0),
        ("zero_items", "-p 2 -c 2 -n 0 -b 2", 0),
        ("stress", "-p 4 -c 4 -n 50000 -b 8 -d 0 -q", 0),
        ("bad_capacity", "-b 0", 64)]],
    *[(f"dp_{i}_{n}", f"dp_{i}", a, e) for i in ("cv", "sem") for n, a, e in [
        ("classic5", "-n 5 -m 3 -t 10 -e 10", 0),
        ("two", "-n 2 -m 5 -t 5 -e 5", 0),
        ("three", "-n 3 -m 5 -t 5 -e 5", 0),
        ("no_thinking", "-n 5 -m 20 -t 0 -e 2", 0),
        ("zero_meals", "-n 5 -m 0", 0),
        ("stress", "-n 50 -m 2000 -t 0 -e 0 -q", 0),
        ("one_phil", "-n 1", 64)]],
    ("dp_deadlock_five", "dp_deadlock", "-n 5 -m 3 -h 50", 2),
    ("dp_deadlock_two", "dp_deadlock", "-n 2 -m 3 -h 50", 2),
    ("dp_deadlock_bad_input", "dp_deadlock", "-n 1", 64),
]

EXIT_MEANING = {0: "PASS", 1: "FAIL", 2: "deadlock detected", 64: "invalid arguments"}


def gcc() -> str | None:
    return shutil.which("gcc")


def exe(name: str) -> Path:
    return BUILD / f"{name}{EXE}"


def needs_build() -> bool:
    """True if a program is missing or older than one of its source files."""
    newest = max((p.stat().st_mtime for p in SRC.glob("*.[ch]")), default=0)
    return any(not exe(n).exists() or exe(n).stat().st_mtime < newest for n in PROGRAMS)


def build() -> tuple[bool, str]:
    """Compile all five programs with gcc.  Returns (ok, compiler log)."""
    cc = gcc()
    if cc is None:
        return False, "gcc was not found on PATH."
    BUILD.mkdir(exist_ok=True)
    log, ok = [], True
    for name, info in PROGRAMS.items():
        cmd = [cc, *CFLAGS, "-o", str(exe(name)), *[str(SRC / s) for s in info["sources"]]]
        if os.name == "nt":
            cmd.append("-static")       # no dependency on MinGW DLLs at run time
        r = subprocess.run(cmd, capture_output=True, text=True)
        log.append("$ gcc ... -o build/" + exe(name).name + " " + " ".join(info["sources"]))
        if r.stdout or r.stderr:
            log.append((r.stdout + r.stderr).strip())
        ok = ok and r.returncode == 0
    return ok, "\n".join(log)


@dataclass
class RunResult:
    program: str
    args: list[str]
    code: int
    events: pd.DataFrame
    summary: list[str]
    raw: str
    values: dict = field(default_factory=dict)      # "key : value" pairs from the summary

    @property
    def outcome(self) -> str:
        return EXIT_MEANING.get(self.code, f"exit status {self.code}")


def run(name: str, args: list, csv: bool = True, timeout: int = 120) -> RunResult:
    """Run one program and parse what it printed."""
    argv = [str(exe(name)), *map(str, args)] + (["-C"] if csv else [])
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
        code, raw = r.returncode, r.stdout + r.stderr
    except subprocess.TimeoutExpired as e:
        code, raw = -1, (e.stdout or "") + "\n# timed out"
    rows, summary = [], []
    for line in raw.splitlines():
        if line.startswith("#"):
            summary.append(line[1:].strip())
        elif line and line[0].isdigit() and line.count(",") >= 3:
            t, actor, event, detail = line.split(",", 3)
            rows.append((float(t), actor, event, detail))
        elif line and not line.startswith("time_ms"):
            summary.append(line.strip())
    values = {}
    for s in summary:
        if " : " in s or ": " in s:
            k, v = re.split(r"\s*:\s+", s, maxsplit=1)
            values[k.strip()] = v.strip()
    events = pd.DataFrame(rows, columns=["time_ms", "actor", "event", "detail"]) if pd else rows
    return RunResult(name, [str(a) for a in args], code, events, summary, raw, values)


# ---------------------------------------------------------------------------
# Turning traces into chart data
# ---------------------------------------------------------------------------

def philosopher_segments(events: pd.DataFrame) -> tuple[list[dict], list[str], float]:
    """Convert a dining-philosophers trace into timeline segments.

    Returns (segments, row names, end time).  After a DEADLOCK event every
    philosopher is shown as deadlocked.
    """
    ph = events[events["actor"].str.match(r"^P\d+$")]
    rows = sorted(ph["actor"].unique(), key=lambda s: int(s[1:]))
    end = float(events["time_ms"].max()) if len(events) else 0.0
    dead = events[events["event"] == "DEADLOCK"]
    t_dead = float(dead["time_ms"].iloc[0]) if len(dead) else None
    state_of = {"HUNGRY": "H", "TAKE": "H", "EATING": "E", "THINKING": "T"}
    segs = []
    for row in rows:
        t0, cur = 0.0, "T"
        for _, e in ph[ph["actor"] == row].iterrows():
            new = state_of.get(e["event"])
            if new is None or new == cur:
                continue
            segs.append({"row": row, "state": cur, "start": t0, "end": float(e["time_ms"])})
            t0, cur = float(e["time_ms"]), new
        stop = t_dead if t_dead is not None else end
        segs.append({"row": row, "state": cur, "start": t0, "end": stop})
        if t_dead is not None:
            segs.append({"row": row, "state": "X", "start": t_dead, "end": t_dead * 1.25 + 5})
    if t_dead is not None:
        end = t_dead * 1.25 + 5
    return segs, rows, end


def buffer_occupancy(events: pd.DataFrame) -> tuple[list[float], list[int]]:
    """Extract (time, items in buffer) from a bounded-buffer trace."""
    times, counts = [0.0], [0]
    for _, e in events.iterrows():
        m = re.search(r"count=(\d+)/", e["detail"])
        if m and e["event"] in ("INSERT", "REMOVE", "STOP", "DONE"):
            times.append(float(e["time_ms"]))
            counts.append(int(m.group(1)))
    return times, counts

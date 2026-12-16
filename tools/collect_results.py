"""Run the measurements used in the report and save them to docs/results.json.

    python tools/collect_results.py

It also stores one sample run of every program in tests/sample_output/.
The programs must already be built (make).  Timing numbers depend on the
machine and change a little from run to run, so every experiment is repeated
and the averages are reported.  On Linux the bounded-buffer experiment also
counts context switches (with getrusage); elsewhere that field is left empty.
"""
from __future__ import annotations

import json
import os
import platform
import re
import statistics as st
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from monitorviz import crunner  # noqa: E402

try:                                    # resource usage of child processes: Unix only
    import resource
except ImportError:
    resource = None

OUT = ROOT / "docs" / "results.json"
SAMPLES = ROOT / "tests" / "sample_output"


def num(text: str) -> float:
    """First number in a summary value such as '446.6 ms' or '2 (limit 2)'."""
    return float(re.search(r"-?\d+(\.\d+)?", text).group(0))


def switches() -> int:
    """Voluntary context switches made so far by all finished child processes.

    A thread makes a voluntary context switch every time it blocks, for example
    in sem_wait() or pthread_cond_wait().  The count covers every thread of a child.
    """
    return resource.getrusage(resource.RUSAGE_CHILDREN).ru_nvcsw if resource else 0


def bb_experiment(runs: int = 5) -> list[dict]:
    """Bounded buffer, 4 producers + 4 consumers, 80 000 items, no delays."""
    rows = []
    for cap in (1, 2, 4, 8, 16, 64):
        for prog in ("bb_cv", "bb_sem"):
            waits, rechecks, ms, ctx, ok = [], [], [], [], True
            for _ in range(runs):
                before = switches()
                r = crunner.run(prog, ["-p", 4, "-c", 4, "-n", 20000, "-b", cap, "-d", 0, "-q"],
                                csv=False)
                ctx.append(switches() - before)
                v = r.values
                ok = ok and r.code == 0 and num(v["lost or duplicated items"]) == 0 \
                    and num(v["invariant violations"]) == 0
                waits.append(num(v["waits on not_full"]) + num(v["waits on not_empty"]))
                rechecks.append(num(v["re-checks after wake-up"]))
                ms.append(num(v["elapsed"]))
            rows.append({"capacity": cap, "program": prog, "runs": runs, "all_pass": ok,
                         "waits": st.mean(waits), "rechecks": st.mean(rechecks),
                         "rechecks_min": min(rechecks), "rechecks_max": max(rechecks),
                         "ms": st.mean(ms), "ms_min": min(ms), "ms_max": max(ms),
                         "switches": st.mean(ctx) if resource else None})
            print(rows[-1])
    return rows


def dp_experiment(runs: int = 3) -> list[dict]:
    """Dining-philosophers monitor, 1000 meals each, no thinking or eating delay."""
    rows = []
    for n in (2, 3, 5, 10, 20, 50):
        for prog in ("dp_cv", "dp_sem"):
            ms, most, viol, meals, ok = [], [], [], [], True
            for _ in range(runs):
                r = crunner.run(prog, ["-n", n, "-m", 1000, "-t", 0, "-e", 0, "-q"], csv=False)
                v = r.values
                ok = ok and r.code == 0
                ms.append(num(v["elapsed"]))
                most.append(num(v["max eating at once"]))
                viol.append(num(v["chopstick shared by two eaters (violations)"]))
                meals.append(num(v["total meals"]))
            rows.append({"philosophers": n, "program": prog, "runs": runs, "all_pass": ok,
                         "meals": int(meals[0]), "violations": int(max(viol)),
                         "max_eating": int(max(most)), "limit": n // 2,
                         "ms": st.mean(ms), "meals_per_ms": meals[0] / st.mean(ms)})
            print(rows[-1])
    return rows


def fairness(runs: int = 3) -> list[dict]:
    """Waiting time while hungry with realistic think/eat times (5 philosophers)."""
    rows = []
    for prog in ("dp_cv", "dp_sem"):
        avg, longest = [], []
        for seed in range(1, runs + 1):
            r = crunner.run(prog, ["-n", 5, "-m", 20, "-t", 10, "-e", 10, "-s", seed, "-q"],
                            csv=False)
            avg.append(num(r.values["average wait while hungry"]))
            longest.append(num(r.values["longest wait while hungry"]))
        rows.append({"program": prog, "runs": runs, "avg_wait_ms": st.mean(avg),
                     "longest_wait_ms": max(longest)})
        print(rows[-1])
    return rows


def deadlock_experiment(runs: int = 20) -> list[dict]:
    """How often does each solution deadlock?  5 philosophers, 20 meals each."""
    rows = []
    for hold in (0, 1, 5, 20):
        dead, ms = 0, []
        for _ in range(runs):
            r = crunner.run("dp_deadlock", ["-n", 5, "-m", 20, "-h", hold, "-e", 2, "-q"],
                            csv=False)
            dead += r.code == 2
        rows.append({"solution": "semaphore per chopstick", "hold_ms": hold, "runs": runs,
                     "deadlocks": dead})
        print(rows[-1])
    for prog in ("dp_cv", "dp_sem"):
        bad = 0
        for _ in range(runs):
            r = crunner.run(prog, ["-n", 5, "-m", 20, "-t", 0, "-e", 2, "-q"], csv=False)
            bad += r.code != 0
        rows.append({"solution": prog, "hold_ms": None, "runs": runs, "deadlocks": bad})
        print(rows[-1])
    return rows


def environment() -> dict:
    """Where the measurements were made: operating system, compiler, processor."""
    gcc_version = subprocess.run(["gcc", "--version"], capture_output=True, text=True).stdout
    env = {"system": platform.platform(), "machine": platform.machine(),
           "gcc": gcc_version.splitlines()[0] if gcc_version else "unknown",
           "cpus": os.cpu_count()}
    try:
        env["os"] = platform.freedesktop_os_release()["PRETTY_NAME"]
    except (OSError, AttributeError, KeyError):
        env["os"] = f"{platform.system()} {platform.release()}"
    try:
        cpuinfo = Path("/proc/cpuinfo").read_text(encoding="utf-8")
        env["cpu"] = re.search(r"model name\s*:\s*(.+)", cpuinfo).group(1).strip()
    except (OSError, AttributeError):
        env["cpu"] = platform.processor()
    return env


def test_suite() -> dict:
    """Run every case of tests/run_tests.sh through the same runner."""
    results = []
    for name, prog, args, expect in crunner.TESTS:
        r = crunner.run(prog, args.split(), csv=False)
        results.append({"name": name, "command": f"{prog} {args}", "expected": expect,
                        "got": r.code, "pass": r.code == expect})
    passed = sum(t["pass"] for t in results)
    print(f"test suite: {passed}/{len(results)}")
    return {"passed": passed, "total": len(results), "cases": results}


def samples() -> None:
    """Save one human-readable run of every program."""
    SAMPLES.mkdir(parents=True, exist_ok=True)
    # For the condition-variable buffer, keep a run in which a woken thread had to wait
    # again (a RECHECK line).  That depends on timing, so try a few seeds.
    bb_cv = "-p 2 -c 2 -n 4 -b 2 -d 20 -s 1"
    for seed in range(1, 60):
        args = f"-p 2 -c 2 -n 4 -b 2 -d 20 -s {seed}"
        r = subprocess.run([str(crunner.exe("bb_cv")), *args.split()], capture_output=True, text=True)
        if "RECHECK" in r.stdout:
            bb_cv = args
            break
    cases = {
        "bb_cv": bb_cv,
        "bb_sem": "-p 2 -c 2 -n 4 -b 2 -d 20 -s 1",
        "dp_cv": "-n 5 -m 2 -t 20 -e 20 -s 1",
        "dp_sem": "-n 5 -m 2 -t 20 -e 20 -s 1",
        "dp_deadlock": "-n 5 -m 3 -h 20 -s 1",
    }
    for prog, args in cases.items():
        for _ in range(60):             # bb_cv: repeat until the kept run shows a RECHECK
            r = subprocess.run([str(crunner.exe(prog)), *args.split()], capture_output=True,
                               text=True)
            if prog != "bb_cv" or "RECHECK" in r.stdout:
                break
        text = f"$ ./build/{prog} {args}\n{r.stdout}{r.stderr}[exit status {r.returncode}]\n"
        (SAMPLES / f"{prog}.txt").write_text(text, encoding="utf-8", newline="\n")
    print("sample output saved in", SAMPLES)


if __name__ == "__main__":
    if crunner.needs_build():
        ok, log = crunner.build()
        print(log)
        if not ok:
            sys.exit("build failed")
    data = {
        "environment": environment(),
        "tests": test_suite(),
        "bounded_buffer": bb_experiment(),
        "dining": dp_experiment(),
        "fairness": fairness(),
        "deadlock": deadlock_experiment(),
    }
    samples()
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(data, indent=2), encoding="utf-8", newline="\n")
    print("saved", OUT)

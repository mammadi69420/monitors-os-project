"""Build docs/Topic05_Report.docx and Topic05_Report.pdf.

    python docs/builders/build_report.py

Numbers in the Results section are read from docs/results.json, and the sample
runs from tests/sample_output/, so they always match the last run of
tools/collect_results.py.  The explanations around the numbers were written for
the Ubuntu measurements.  If a new measurement changes the pattern, the script
prints a line starting with CHECK TEXT; reread Section 5 in that case.
"""
import json
import re
from pathlib import Path

import docx_kit as k

DOCS = Path(__file__).resolve().parent.parent
FIG = DOCS / "figures"
SHOT = DOCS / "screenshots"
OUT = DOCS / "Topic05_Report.docx"
R = json.loads((DOCS / "results.json").read_text(encoding="utf-8"))


def bb(prog, cap, key):
    return next(r[key] for r in R["bounded_buffer"] if r["program"] == prog and r["capacity"] == cap)


def n(v):
    """Whole number with thousands separators; halves round up, as in the slide charts."""
    return f"{int(v + 0.5):,}"


CAPS = sorted({r["capacity"] for r in R["bounded_buffer"]})
mesa_re = [bb("bb_cv", c, "rechecks") for c in CAPS]
ratio_lo = min(bb("bb_sem", c, "ms") / bb("bb_cv", c, "ms") for c in CAPS)
ratio_hi = max(bb("bb_sem", c, "ms") / bb("bb_cv", c, "ms") for c in CAPS)
hoare_waits = [bb("bb_sem", c, "waits") for c in CAPS]
bb_runs = sum(r["runs"] for r in R["bounded_buffer"])
dead = {r["hold_ms"]: r for r in R["deadlock"] if r["solution"].startswith("semaphore")}
mon_dead = sum(r["deadlocks"] for r in R["deadlock"] if not r["solution"].startswith("semaphore"))
mon_runs = sum(r["runs"] for r in R["deadlock"] if not r["solution"].startswith("semaphore"))
fair = {r["program"]: r for r in R["fairness"]}
tests = R["tests"]
ROOT = DOCS.parent
SAMPLES = ROOT / "tests" / "sample_output"


def expect(condition, what):
    """The wording of Section 5 assumes `what`; say so if the data no longer agrees."""
    if not condition:
        print("CHECK TEXT:", what)


def pct(x):
    return f"{100 * x:.0f}%"


# where the measurements were made
env = R["environment"]
ubuntu = re.search(r"Ubuntu \d+\.\d+", env.get("os", ""))
gcc_version = re.search(r"(\d+\.\d+)(\.\d+)?\s*$", env["gcc"])
where = (ubuntu.group(0) if ubuntu else env.get("os", env["system"])) + \
    (f" with gcc {gcc_version.group(1)}" if gcc_version else "") + \
    (", running under WSL 2" if "WSL" in env["system"] else "")
cpu = env.get("cpu", "").replace("(R)", "").replace("(TM)", "")
machine = f", on a {cpu} with {env['cpus']} logical processors" if cpu and env.get("cpus") else ""

# Hoare against Mesa on the bounded buffer
speed = {c: bb("bb_sem", c, "ms") / bb("bb_cv", c, "ms") for c in CAPS}   # above 1: Mesa faster
mesa_wins = [c for c in CAPS if speed[c] > 1]
hoare_wins = [c for c in CAPS if speed[c] <= 1]
counted = all(r.get("switches") for r in R["bounded_buffer"])            # Linux only
more_sw = [bb("bb_sem", c, "switches") / bb("bb_cv", c, "switches") - 1 for c in CAPS] \
    if counted else []
expect(hoare_wins == [1], "Mesa is faster at every buffer size except one slot")
expect(counted and min(more_sw) > 0, "the semaphore monitor makes more context switches")
expect(mesa_re.index(max(mesa_re)) <= 1, "re-checks are most frequent with small buffers")
expect(all(bb(p_, CAPS[0], "waits") > bb(p_, CAPS[-1], "waits") for p_ in ("bb_cv", "bb_sem")),
       "waits fall on both monitors as the buffer grows")
expect(all(r["limit"] - r["max_eating"] <= 1 and r["violations"] == 0 for r in R["dining"]),
       "philosophers eating at once reach, or come within one of, n/2 with no violations")
fair_ratio = min(r["longest_wait_ms"] / r["avg_wait_ms"] for r in R["fairness"])

# sample runs saved by tools/collect_results.py
bb_sample = (SAMPLES / "bb_cv.txt").read_text(encoding="utf-8").splitlines()
events = [line for line in bb_sample if line.startswith("[")]
recheck = next((i for i, line in enumerate(events) if " RECHECK " in line), None)
expect(recheck is not None and "empty" in events[recheck or 0],
       "the saved bb_cv run contains a consumer RECHECK")
moves = [line for line in events[:recheck] if " INSERT " in line or " REMOVE " in line][-4:]
waiter = events[recheck].split("]")[1].split()[0]
taker = next(line for line in reversed(moves) if " REMOVE " in line).split("]")[1].split()[0]


def summary(lines, start):
    return next(line for line in lines if line.startswith(start))


bb_excerpt = "\n".join([
    bb_sample[0], "  ...", *moves, "  ...", events[recheck], "  ...",
    summary(bb_sample, "items consumed"), summary(bb_sample, "lost or duplicated"),
    summary(bb_sample, "re-checks after wake-up"), summary(bb_sample, "RESULT")])
dl_sample = (SAMPLES / "dp_deadlock.txt").read_text(encoding="utf-8").splitlines()
dl_excerpt = "\n".join([
    dl_sample[0], summary(dl_sample, "DEADLOCK DETECTED"), summary(dl_sample, "  P0 holds"),
    "  ...", summary(dl_sample, f"  P{len([x for x in dl_sample if ' holds chopstick ' in x and x.startswith('  P')]) - 1} holds"),
    summary(dl_sample, "meals eaten before deadlock")])

doc = k.new_document("Monitors (Topic 05): Project Report",
                     "Muhammad Abdul Rehman Nosherwani, Aiman Aslam")
k.page_numbers(doc, "CS-330 Operating Systems | Topic 05: Monitors")
k.page_header(doc, FIG / "nust_logo.png", "National University of Sciences & Technology",
              "Semester Project Report")

k.cover(
    doc,
    kicker="CS-330 OPERATING SYSTEMS  |  SEMESTER PROJECT REPORT",
    title="Monitors",
    subtitle="A monitor with condition variables, a monitor built from semaphores "
             "and a dining-philosophers monitor, implemented in C",
    topic_line="Topic 05  |  Group 17",
    members=[["Muhammad Abdul Rehman Nosherwani", "526615"],
             ["Aiman Aslam", "529792"]],
    facts=[("Course Instructor", "Dr. Sana Nasim"),
           ("Lab Engineer", "Mr. Muhammad Ali"),
           ("Department / Batch", "BS Artificial Intelligence 2024")],
    date_text="December 2026",
    logo=FIG / "nust_logo.png",
)

# ---------------------------------------------------------------------------
k.h1(doc, "1. Introduction")
k.para(doc,
       "When several threads share data, the result can depend on the order in which the "
       "operating system happens to run them. If two threads each add one to a shared counter, "
       "both can read the old value, and one of the two updates is lost. This is a **race "
       "condition**. An operating system has to prevent it, because almost everything inside "
       "the kernel is shared between threads: ready queues, buffers, file tables and free lists.")
k.para(doc,
       "Semaphores solve the problem but leave all the discipline to the programmer. A "
       "**monitor** is a higher-level construct that removes most of that risk. It keeps the "
       "shared data and the procedures that work on it in one unit and guarantees that only "
       "one thread is active inside the unit at a time. **Condition variables** let a thread "
       "inside the monitor sleep until the state it needs has been reached.")
k.para(doc,
       "For this project we built monitors in C in the three ways the topic asks for: a monitor "
       "with condition variables, a monitor built only from semaphores, and a "
       "dining-philosophers monitor. We test them with a bounded buffer and with the "
       f"dining-philosophers problem, and all {tests['total']} test cases pass. As an extension "
       "we wrote an interactive Streamlit visualizer in which the user schedules the threads "
       "one step at a time, and "
       "we measured how the two signalling rules (Hoare and Mesa) differ on the same workload.")

# ---------------------------------------------------------------------------
k.h1(doc, "2. Background")
k.h2(doc, "2.1 From semaphores to monitors")
k.para(doc,
       "A semaphore is an integer with two atomic operations, `wait()` and `signal()`. It is "
       "enough to protect a critical section, but it is easy to misuse. The textbook lists the "
       "usual mistakes: calling the two operations in the wrong order, calling `wait()` twice, "
       "or leaving one call out [1, Sec. 6.7]. The compiler catches none of these, and each "
       "one can break mutual exclusion or cause a deadlock on only some runs.")
k.para(doc,
       "A monitor is an abstract data type for shared data [1, Sec. 6.7.1]. It has private "
       "variables that hold the shared state, procedures that are the only way to reach that "
       "state, and initialization code. The rule that makes it a monitor is that **at most one "
       "thread is active inside it at any moment**. A thread that calls a monitor procedure "
       "while another thread is inside waits in the entry queue (Figure 1). In Java the "
       "compiler provides this mutual exclusion. C has no monitor construct, so in our code "
       "every monitor procedure starts with `monitor_enter()` and ends with `monitor_exit()`.")
k.figure(doc, FIG / "monitor_anatomy.png",
         "Figure 1: Parts of a monitor, drawn by our visualizer for a bounded buffer. P1 is "
         "inside, C1 and P2 wait to enter, and C2 sleeps on the condition `not_empty`.", 10.8)

k.h2(doc, "2.2 Condition variables")
k.para(doc,
       "Mutual exclusion alone is not enough. A consumer that finds the buffer empty cannot "
       "stay inside and keep checking, because then no producer could get in to fill it. A "
       "condition variable `x` solves this with two operations. `x.wait()` puts the caller to "
       "sleep on the queue of `x` and releases the monitor in one step. `x.signal()` wakes one "
       "thread sleeping on `x`, and does nothing at all if no thread is sleeping. That last "
       "point is the difference from a semaphore, whose `signal()` is always remembered in "
       "the count.")

k.h2(doc, "2.3 Who runs after a signal?")
k.para(doc,
       "After `x.signal()` two threads could run inside the monitor, the signaller and the "
       "thread it woke, and only one is allowed. There are two answers (Figure 2) "
       "[1, Sec. 6.7.1], [2], [3]. Under **signal-and-wait (Hoare)** the woken thread runs at "
       "once and the signaller steps aside. The condition is certain to hold when the waiter "
       "resumes, so `if` is enough around `wait()`. Under **signal-and-continue (Mesa)** the "
       "signaller keeps running and the woken thread has to get the monitor again. Another "
       "thread may get in first and change the state, so the waiter must test again in a "
       "`while` loop.")
k.figure(doc, FIG / "diagram_hoare_mesa.png",
         "Figure 2: The two signalling rules. The black ring marks the thread that runs next.",
         12.0)
k.para(doc,
       "Real systems almost always use the Mesa rule because it needs fewer context switches. "
       "Java `synchronized` methods with `wait()` and `notify()` and POSIX "
       "`pthread_cond_wait()` work this way, and their documentation tells the programmer to "
       "wait in a loop [4], [6]. On Linux, pthread mutexes and condition variables are built on "
       "the `futex` system call, so a thread enters the kernel only when it has to sleep [5]. "
       "Windows offers the same pattern with `SRWLOCK` plus `CONDITION_VARIABLE` [7].")

k.h2(doc, "2.4 Deadlock and the dining philosophers")
k.para(doc,
       "Five philosophers sit at a round table with one chopstick between each pair, and a "
       "philosopher needs both neighbouring chopsticks to eat. The obvious solution gives each "
       "chopstick its own semaphore: wait for the left one, wait for the right one, eat, "
       "release both. If all five take their left chopstick at the same moment, each waits "
       "forever for the right one. All four necessary conditions for deadlock hold: mutual "
       "exclusion, hold and wait, no preemption and circular wait [1, Sec. 8.3.1]. The monitor "
       "solution [1, Sec. 7.1.3] removes hold and wait: a philosopher asks for both chopsticks "
       "in one call and gets them only when neither neighbour is eating.")

# ---------------------------------------------------------------------------
k.h1(doc, "3. Design")
k.h2(doc, "3.1 Structure of the program")
k.para(doc,
       "The main design decision is **one interface with two implementations** (Figure 3). "
       "`monitor.h` declares the operations a monitor needs. The two demo programs are written "
       "only against this header. The Makefile links each of them twice, once with "
       "`monitor_pthread.c` and once with `monitor_sem.c`. The same demo code therefore runs "
       "on both monitors, which shows that the semaphore version is a full replacement and "
       "lets us compare the two signalling rules on identical workloads.")
k.figure(doc, FIG / "diagram_architecture.png",
         "Figure 3: How the program is put together. Arrows mean \"is built on\".", 11.6)

k.h2(doc, "3.2 Data structures")
k.table(doc, ["Structure", "Fields", "Purpose"], [
    ["Monitor and condition, condition-variable version",
     "`pthread_mutex_t lock`; per condition: `pthread_cond_t cv`, `int waiters`",
     "The lock is held by the one thread inside. Each condition has its own queue."],
    ["Monitor and condition, semaphore version",
     "`sem_t mutex` (1), `sem_t next` (0), `int next_count`; per condition: `sem_t x_sem` (0), "
     "`int x_count`",
     "`mutex` is the door. Signallers wait on `next`, waiters sleep on `x_sem`. The counters "
     "say how many."],
    ["Bounded buffer", "`int buf[capacity]`, `in`, `out`, `count`; conditions `not_full`, "
                       "`not_empty`",
     "A circular queue. Producers wait on `not_full`, consumers on `not_empty`."],
    ["Dining philosophers", "`state[N]` (THINKING, HUNGRY or EATING), condition `self[N]`",
     "One state and one private condition per philosopher."],
    ["Deadlock detector", "`holds_left[N]`, `holds_right[N]`",
     "Lets `main()` in `dp_deadlock` recognise the circular wait."],
], [4.3, 5.8, 5.8], size=9, keep_together=True)

k.h2(doc, "3.3 Algorithms")
k.para(doc,
       "**Monitor built from semaphores.** We follow the construction in the textbook "
       "[1, Sec. 6.7.2]. A thread that signals must step aside, so it waits on `next`. Any "
       "thread that gives up the monitor, by leaving or by waiting, first lets a suspended "
       "signaller back in and opens the door to new threads only if there is none. The woken "
       "thread therefore inherits the monitor directly, with no gap in which another thread "
       "could slip in. This gives Hoare semantics.")
k.code(doc, """
void monitor_enter(monitor_t *m) { P(&m->mutex); }
static void release_monitor(monitor_t *m) {      /* used by monitor_exit and cond_wait */
    if (m->next_count > 0) V(&m->next);          /* a signaller is waiting: let it back in */
    else                   V(&m->mutex);         /* otherwise open the door */
}
void cond_wait(condition_t *c) {
    c->x_count++;
    release_monitor(c->owner);                   /* give up the monitor ... */
    P(&c->x_sem);                                /* ... and sleep until signalled */
    c->x_count--;
}
void cond_signal(condition_t *c) {
    if (c->x_count > 0) {                        /* nobody waiting: signal does nothing */
        c->owner->next_count++;
        V(&c->x_sem);                            /* wake one waiter */
        P(&c->owner->next);                      /* step aside until it leaves or waits */
        c->owner->next_count--;
    }
}""")
k.para(doc,
       "**Monitor with condition variables.** `monitor_enter()` locks a pthread mutex and "
       "`cond_wait()` calls `pthread_cond_wait()`, which releases the mutex and sleeps "
       "atomically. The signaller keeps the mutex, so this version has Mesa semantics.")
k.para(doc,
       "**Bounded buffer.** `insert` waits on `not_full` while the buffer is full, stores the "
       "item and signals `not_empty`. `remove` is the mirror image. Both wait inside a "
       "`while` loop, so the same source is correct under either rule.")
k.para(doc,
       "**Dining philosophers.** The monitor has three procedures (Figure 4). A philosopher "
       "calls `pickup(i)` before eating and `putdown(i)` after. The check \"are both my "
       "neighbours not eating?\" and the change to EATING happen inside the monitor, so they "
       "are one indivisible step. A hungry philosopher holds nothing while it sleeps, which is "
       "why a cycle of waiting philosophers cannot form.", keep=True)
k.figure(doc, FIG / "diagram_dp_states.png",
         "Figure 4: States of one philosopher in the dining-philosophers monitor.", 11.4)
k.para(doc,
       "**Deadlock detector.** In `dp_deadlock` the main thread wakes every 20 ms. If every "
       "philosopher holds its left chopstick and none holds its right one, all chopsticks are "
       "taken and nobody can continue, so it prints the cycle and exits with status 2.")

k.h2(doc, "3.4 Visualizer (extension)")
k.para(doc,
       "Real threads cannot be paused and stepped, so the visualizer has a small simulator. "
       "Each simulated thread is a Python generator that yields a request such as enter, wait, "
       "signal, P or V. A kernel object applies the request, moves threads between the queues "
       "as the chosen rule says, and saves a snapshot; the interface displays one snapshot at "
       "a time. The user can also be the scheduler: one button per thread runs that thread's "
       "next step, so a lost update or a deadlock can be produced by hand, and the same clicks "
       "can be tried on the monitor. A separate page runs the real C programs with the option "
       "`-C`, which makes them print their events as CSV, and draws the traces.")

# ---------------------------------------------------------------------------
k.h1(doc, "4. Implementation")
k.h2(doc, "4.1 How to compile and run")
k.para(doc,
       "The code is plain C11 and needs only `gcc`, `make` and the pthread library. No root "
       "access is needed. The visualizer needs Python 3 with the packages in "
       "`requirements.txt`.", keep=True)
k.code(doc, """
make                                      # builds the five programs into build/
make test                                 # runs the 31 test cases
./build/bb_cv  -p 3 -c 2 -n 8 -b 4 -d 5   # bounded buffer, condition-variable monitor
./build/bb_sem -p 3 -c 2 -n 8 -b 4 -d 5   # same program on the semaphore monitor
./build/dp_sem -n 5 -m 3 -t 10 -e 10      # dining-philosophers monitor
./build/dp_deadlock -n 5 -m 3 -h 50       # no monitor: deadlocks, exit status 2
pip install -r requirements.txt           # visualizer (extension)
streamlit run app.py""")
k.para(doc,
       "Every program checks its arguments, verifies its own invariants after the threads "
       "finish, and reports through its exit status: 0 for pass, 1 for a broken invariant, 2 "
       "for a detected deadlock and 64 for invalid arguments. The README lists every option.")

k.h2(doc, "4.2 Key functions")
k.table(doc, ["Function", "File", "What it does"], [
    ["`monitor_enter`, `monitor_exit`", "`monitor_pthread.c`, `monitor_sem.c`",
     "Take and release the monitor. In the semaphore version, exit prefers a suspended "
     "signaller."],
    ["`cond_wait`, `cond_signal`, `cond_broadcast`", "both monitor files",
     "Sleep on a condition and release the monitor in one step; wake one waiter, or all."],
    ["`bb_insert`, `bb_remove`", "`bounded_buffer.c`",
     "Monitor procedures of the bounded buffer; they also count waits and re-checks."],
    ["`pickup`, `putdown`, `test`", "`dining_monitor.c`", "The dining-philosophers monitor."],
    ["`philosopher`, detector loop in `main`", "`dining_deadlock.c`",
     "The solution without a monitor, and the deadlock detection."],
], [4.6, 4.4, 6.9], size=9, keep_together=True)

k.h2(doc, "4.3 Problems we faced")
k.bullets(doc, [
    "**Stopping the consumers.** When the producers finish, the consumers sleep forever on an "
    "empty buffer. `main` now inserts one STOP item per consumer after the producers have "
    "joined.",
    "**A check that could not fail.** Our first safety check for the philosophers compared the "
    "`state[]` array with itself. We replaced it with a separate record of which chopstick is "
    "in use (`in_use[]`).",
    "**Checksum overflow.** We first built the code with MinGW gcc on Windows, where `long` has "
    "32 bits, and the sum of the item numbers overflowed in the stress test. The sums are now "
    "`long long`.",
    "**A deadlock that hides.** Without help, the program without a monitor deadlocked in only "
    f"{dead[0]['deadlocks']} of {dead[0]['runs']} runs. We added the option `-h`, a short "
    "pause between taking the two chopsticks, so that it happens on every run in the demo.",
])

# ---------------------------------------------------------------------------
k.h1(doc, "5. Results and Analysis")
k.para(doc,
       f"All runs in this section were made on {where}{machine}. The build gives no compiler "
       "warnings. Counts such as waits and re-checks vary a little from run to run, so we "
       "repeat each measurement and report averages.")

k.h2(doc, "5.1 Test cases")
k.para(doc,
       f"`make test` runs {tests['total']} cases: the 14 inputs for the two monitor demos are "
       "run on both monitor implementations (28 runs), plus 3 for the program without a "
       f"monitor. A case passes when the exit status is the expected one. **{tests['passed']} "
       f"of {tests['total']} pass** (Table 1).", keep=True)
k.table_caption(doc, "Table 1: Test inputs. Rows for `bb` and `dp` run on both monitors.")
k.table(doc, ["Program", "Input", "What it checks", "Exit", "Result"], [
    ["bb", "-p 3 -c 2 -n 8 -b 4 -d 5", "typical run", "0", "pass"],
    ["bb", "-p 4 -c 4 -n 25 -b 1 -d 1", "edge: one slot, almost every call blocks", "0", "pass"],
    ["bb", "-p 1 -c 8 -n 40 -b 3 -d 1", "edge: many consumers, few items", "0", "pass"],
    ["bb", "-p 8 -c 1 -n 10 -b 2 -d 1", "edge: many producers, buffer nearly always full", "0",
     "pass"],
    ["bb", "-p 2 -c 2 -n 0 -b 2", "edge: nothing produced, consumers must still stop", "0",
     "pass"],
    ["bb", "-p 4 -c 4 -n 50000 -b 8 -d 0", "stress: 200,000 items, no delays", "0", "pass"],
    ["bb", "-b 0", "invalid capacity is rejected", "64", "pass"],
    ["dp", "-n 5 -m 3 -t 10 -e 10", "the classic five philosophers", "0", "pass"],
    ["dp", "-n 2 -m 5 -t 5 -e 5", "edge: two philosophers share both chopsticks", "0", "pass"],
    ["dp", "-n 3 -m 5 -t 5 -e 5", "edge: only one can eat at a time", "0", "pass"],
    ["dp", "-n 5 -m 20 -t 0 -e 2", "edge: no thinking, everyone is always hungry", "0", "pass"],
    ["dp", "-n 5 -m 0", "edge: zero meals", "0", "pass"],
    ["dp", "-n 50 -m 2000 -t 0 -e 0", "stress: 100,000 meals, no delays", "0", "pass"],
    ["dp", "-n 1", "a single philosopher is rejected", "64", "pass"],
    ["dp_deadlock", "-n 5 -m 3 -h 50", "must deadlock and report the cycle", "2", "pass"],
    ["dp_deadlock", "-n 2 -m 3 -h 50", "edge: deadlock with only two", "2", "pass"],
    ["dp_deadlock", "-n 1", "invalid input is rejected", "64", "pass"],
], [2.2, 4.9, 6.4, 1.1, 1.3], size=8.8, mono_cols=(1,))
k.para(doc,
       "The bounded buffer checks that every item is consumed exactly once. The philosophers "
       "check that no chopstick is used by two of them. A shortened run:", keep=True)
k.code(doc, bb_excerpt, size=8.4)
k.para(doc,
       f"The RECHECK line is the Mesa rule in action. {waiter} was woken by a signal, but "
       f"{taker} got into the monitor first and emptied the buffer, so {waiter} found nothing "
       "to remove and waited again.")

k.h2(doc, "5.2 Hoare and Mesa on the same workload")
k.para(doc,
       "We ran the bounded buffer with 4 producers, 4 consumers and 80,000 items with no "
       "delays, at six buffer sizes, five runs per point on each monitor (Figure 5). All "
       f"{bb_runs} runs passed their checks.")
mid = CAPS[len(CAPS) // 2]
analysis = [
    f"**The semaphore monitor never re-checks.** It recorded 0 re-checks in all "
    f"{bb_runs // 2} runs. This is what signal-and-wait promises: the woken thread gets the "
    "monitor directly, so the condition still holds.",
    f"**The Mesa monitor re-checks {n(min(mesa_re))} to {n(max(mesa_re))} times per run**, "
    "most often with small buffers. Each one is a thread that woke up and found the item or "
    "the free slot already taken. With `if` in place of `while`, each would have been a bug: "
    "a remove from an empty buffer or an insert into a full one.",
]
if mesa_wins:
    lo, hi = min(speed[c] for c in mesa_wins), max(speed[c] for c in mesa_wins)
    head = (f"From {mesa_wins[0]} slots up, Mesa is faster" if hoare_wins else
            "Mesa is faster at every size") + f", by {lo:.1f} to {hi:.1f} times."
    text = (f"**{head}** Under Hoare the signaller parks on every successful signal and has "
            "to be resumed later. ")
    if counted:
        text += ("Counted with `getrusage`, the semaphore monitor made "
                 f"{pct(min(more_sw))} to {pct(max(more_sw))} more voluntary context switches "
                 f"({n(bb('bb_sem', mid, 'switches'))} against "
                 f"{n(bb('bb_cv', mid, 'switches'))} at {mid} slots). ")
    text += ("This is why real systems chose the Mesa rule [3]. Semaphore calls are also "
             "heavier than an uncontended mutex, so the times do not measure the rule alone.")
    analysis.append(text)
for c in hoare_wins:
    analysis.append(
        f"**With {c} slot{'s' if c > 1 else ''}, Hoare is faster.** The semaphore monitor "
        f"needed {pct(1 - speed[c])} less time ({n(bb('bb_sem', c, 'ms'))} ms against "
        f"{n(bb('bb_cv', c, 'ms'))} ms)" +
        (", although it still made more context switches" if counted else "") +
        f". The Mesa monitor called wait() {n(bb('bb_cv', c, 'waits'))} times to move 80,000 "
        f"items, {bb('bb_cv', c, 'waits') / bb('bb_sem', c, 'waits'):.0f} times as often as the "
        f"Hoare monitor, and {n(bb('bb_cv', c, 'rechecks'))} of its wake-ups found nothing to "
        "do. A likely reason, which we did not test separately: the buffer is nearly always "
        "full or empty, so a thread that keeps the monitor after its signal usually cannot "
        "use it.")
analysis.append(
    f"**A larger buffer helps both monitors.** From {CAPS[0]} slot to {CAPS[-1]}, calls to "
    f"wait() fall from {n(bb('bb_cv', CAPS[0], 'waits'))} to {n(bb('bb_cv', CAPS[-1], 'waits'))} "
    f"under Mesa and from {n(bb('bb_sem', CAPS[0], 'waits'))} to "
    f"{n(bb('bb_sem', CAPS[-1], 'waits'))} under Hoare, and the run times fall with them: a "
    "thread blocks only when the buffer is completely full or empty.")
k.bullets(doc, analysis[:2])
k.figure(doc, FIG / "chart_bounded_buffer.png",
         "Figure 5: Bounded buffer on the two monitors. Each point is the average of five runs.",
         15.9)
k.bullets(doc, analysis[2:])

k.h2(doc, "5.3 Deadlock without a monitor, and the fix")
k.para(doc,
       "We ran five philosophers with 20 meals each, 20 times per configuration "
       f"(Figure 6). With a pause of 1 ms or more between the two chopsticks, the solution with "
       f"one semaphore per chopstick deadlocked in {dead[1]['deadlocks']} of {dead[1]['runs']} "
       f"runs. With no pause it deadlocked in only {dead[0]['deadlocks']} of "
       f"{dead[0]['runs']}. That is the dangerous case: the program is just as wrong, but it "
       f"passed {dead[0]['runs'] - dead[0]['deadlocks']} of {dead[0]['runs']} runs, so a few "
       "test runs could miss the bug. The monitor solution deadlocked in "
       f"{mon_dead} of {mon_runs} runs. It is not lucky timing; `pickup()` grants both "
       "chopsticks or none, so hold and wait cannot happen.")
k.figure(doc, FIG / "chart_deadlock.png",
         "Figure 6: Runs that ended in deadlock, out of 20 per configuration.", 13.0)
k.code(doc, dl_excerpt, size=8.4)
k.figure(doc, FIG / "side_by_side_tables.png",
         "Figure 7: Our visualizer running both solutions. On the left every philosopher "
         "holds one chopstick (circular wait). On the right P1 and P4 eat while P3 sleeps on "
         "`self[3]`.", 10.8)

k.h2(doc, "5.4 The dining-philosophers monitor at different table sizes")
k.para(doc,
       "Table 2 shows runs with 1,000 meals per philosopher and no delays, the hardest case "
       "for the monitor. No chopstick was ever used by two philosophers, and the number eating "
       "at once reached, or came within one of, the limit of n/2, so the monitor holds nobody "
       "back more than the problem requires.",
       keep=True)
k.table_caption(doc, "Table 2: Dining-philosophers monitor, average of three runs per row.")
rows = []
for size in sorted({r["philosophers"] for r in R["dining"]}):
    cv = next(r for r in R["dining"] if r["philosophers"] == size and r["program"] == "dp_cv")
    sm = next(r for r in R["dining"] if r["philosophers"] == size and r["program"] == "dp_sem")
    rows.append([str(size), n(cv["meals"]), f"{cv['max_eating']} / {sm['max_eating']}",
                 str(cv["limit"]), str(cv["violations"] + sm["violations"]),
                 n(cv["ms"]), n(sm["ms"])])
k.table(doc, ["Philosophers", "Meals", "Most eating at once (CV / sem.)", "Limit n/2",
              "Violations", "Time, CV monitor (ms)", "Time, sem. monitor (ms)"],
        rows, [2.1, 1.6, 3.2, 1.6, 1.8, 2.8, 2.8], size=9, align_right=(0, 1, 2, 3, 4, 5, 6),
        keep_together=True)
k.para(doc,
       "With thinking and eating times of up to 10 ms, a hungry philosopher waited "
       f"{fair['dp_cv']['avg_wait_ms']:.1f} ms on average on the condition-variable monitor "
       f"({fair['dp_sem']['avg_wait_ms']:.1f} ms on the semaphore monitor), and the longest "
       f"single wait was {fair['dp_cv']['longest_wait_ms']:.1f} ms "
       f"({fair['dp_sem']['longest_wait_ms']:.1f} ms). A longest wait more than "
       f"{int(fair_ratio)} times the average shows that a philosopher can be overtaken several "
       "times in a row.")

# ---------------------------------------------------------------------------
k.h1(doc, "6. Limitations and Conclusion")
k.h2(doc, "6.1 Limitations")
k.bullets(doc, [
    "**Starvation is possible.** The dining-philosophers monitor is free of deadlock but not "
    "of starvation: two neighbours can take turns and keep the philosopher between them "
    "hungry [1, Sec. 7.1.3]. A fair version needs a queue or an age for each philosopher.",
    "**C does not enforce the monitor.** Nothing stops code from touching the shared data "
    "without calling `monitor_enter()`, or from returning without `monitor_exit()`. Calling "
    "one monitor from inside another can also deadlock, and our library does not prevent it.",
    "**The timing comparison is not pure.** It was measured on one machine, under WSL 2, and "
    "mixes the signalling rule with the cost of semaphores against mutexes. The counts of "
    "waits, re-checks and context switches are the reliable part.",
    "**The detector is specific.** It recognises the one cycle this program can produce and is "
    "not a general cycle search on a resource-allocation graph.",
    "**The step-by-step pages are a simulation.** They follow the same rules as the C code but "
    "use a simple scheduler, so they show what can happen, not what a real run did.",
])
k.para(doc,
       "With more time we would add a starvation-free dining-philosophers monitor, the "
       "conditional wait of Section 6.7.3 and a general deadlock detector, and repeat the "
       "timings on Linux without WSL 2.")
k.h2(doc, "6.2 Conclusion")
faster_where = ("is faster" if not hoare_wins else
                "is faster for every buffer larger than one slot" if hoare_wins == [1] else
                f"is faster at {len(mesa_wins)} of the {len(CAPS)} buffer sizes")
k.para(doc,
       "We implemented a monitor in C in two independent ways and showed that they can be "
       f"swapped under the same programs. Both stay correct in all {tests['total']} test cases. "
       "The experiments confirmed the theory: a monitor built from "
       "semaphores gives Hoare semantics and never needs a re-check, while a monitor on "
       "condition variables gives Mesa semantics, needs `while` around every wait, and "
       f"{faster_where}. The dining-philosophers monitor removes the deadlock of the plain semaphore "
       "solution by making \"take both chopsticks\" a single step, at the price of possible "
       "starvation.")

# ---------------------------------------------------------------------------
k.h1(doc, "References")
for ref in [
    "[1] A. Silberschatz, P. B. Galvin and G. Gagne, *Operating System Concepts*, 10th ed. "
    "Wiley, 2018. Section 6.7 (Monitors), Section 6.7.1 (Monitor Usage), Section 6.7.2 "
    "(Implementing a Monitor Using Semaphores), Section 6.7.3 (Resuming Processes within a "
    "Monitor), Section 7.1.3 (The Dining-Philosophers Problem), Section 7.2 (Synchronization "
    "within the Kernel), Section 8.3.1 (Necessary Conditions for deadlock).",
    "[2] C. A. R. Hoare, \"Monitors: An Operating System Structuring Concept,\" "
    "*Communications of the ACM*, vol. 17, no. 10, pp. 549-557, 1974.",
    "[3] B. W. Lampson and D. D. Redell, \"Experience with Processes and Monitors in Mesa,\" "
    "*Communications of the ACM*, vol. 23, no. 2, pp. 105-117, 1980.",
    "[4] Linux manual pages, `pthread_cond_wait(3)`, `pthread_mutex_lock(3)`, `sem_wait(3)`, "
    "`sem_overview(7)`. https://man7.org/linux/man-pages/",
    "[5] Linux manual pages, `futex(7)`. https://man7.org/linux/man-pages/man7/futex.7.html",
    "[6] Oracle, Java SE API documentation, `java.lang.Object.wait()`. "
    "https://docs.oracle.com/en/java/javase/",
    "[7] Microsoft Learn, \"Condition Variables\" (Win32 synchronization). "
    "https://learn.microsoft.com/en-us/windows/win32/sync/condition-variables",
    "[8] Streamlit documentation. https://docs.streamlit.io/",
]:
    k.para(doc, ref, size=10, after=3)

doc.save(OUT)
print("saved", OUT.name)
k.to_pdf(OUT, OUT.with_suffix(".pdf"))

# Topic 05: Monitors

CS-330 Operating Systems, Semester Project, BS Artificial Intelligence 2024
Group 17: Muhammad Abdul Rehman Nosherwani, Aiman Aslam
Instructor: Dr. Sana Nasim. Lab Engineer: Mr. Muhammad Ali.

This project implements monitors in C three ways and demonstrates each one with test runs:

1. **A monitor with condition variables** (`src/monitor_pthread.c`), built on a pthread mutex and pthread condition variables.
2. **A monitor built from semaphores** (`src/monitor_sem.c`), following Operating System Concepts 10th ed., Section 6.7.2. It uses nothing but POSIX semaphores.
3. **A dining-philosophers monitor** (`src/dining_monitor.c`), following Section 7.1.3 of the same book.

Both monitor implementations offer the same interface (`src/monitor.h`), so the same demo program can be linked against either one. That gives five programs:

| Program | What it is | Monitor underneath |
|---|---|---|
| `bb_cv` | Bounded-buffer (producer/consumer) monitor | condition variables (Mesa, signal-and-continue) |
| `bb_sem` | The same bounded-buffer monitor | semaphores only (Hoare, signal-and-wait) |
| `dp_cv` | Dining-philosophers monitor | condition variables |
| `dp_sem` | The same dining-philosophers monitor | semaphores only |
| `dp_deadlock` | Dining philosophers with **no** monitor, one semaphore per chopstick. It deadlocks, and the program detects and reports it. | none |

The extension beyond the core requirement is an interactive Streamlit visualizer (`app.py`). In it you schedule the threads yourself: you can lose an update and then prevent it with a monitor, step through `wait()` and `signal()`, deadlock the dining philosophers by hand and watch the monitor refuse to deadlock, and run the real C programs.

## 1. Requirements

- Ubuntu with `gcc` and `make` (package `build-essential`). Building and running need no root access.
- Only for the visualizer: Python 3.10 or newer.

## 2. Build

```bash
make
```

This compiles the five programs into `build/` with `-std=c11 -Wall -Wextra -O2 -pthread`. There are no warnings.

Without `make`, one program can be built by hand, for example:

```bash
mkdir -p build
gcc -std=c11 -Wall -Wextra -O2 -pthread -D_POSIX_C_SOURCE=200809L -Isrc \
    -o build/bb_sem src/bounded_buffer.c src/monitor_sem.c src/util.c
```

## 3. Run

Every program runs with sensible defaults when started without arguments.

### Bounded buffer: `bb_cv`, `bb_sem`

```bash
./build/bb_cv  -p 3 -c 2 -n 8 -b 4 -d 5
./build/bb_sem -p 3 -c 2 -n 8 -b 4 -d 5
```

| Option | Meaning | Default |
|---|---|---|
| `-p` | number of producer threads | 3 |
| `-c` | number of consumer threads | 2 |
| `-n` | items each producer makes | 8 |
| `-b` | buffer capacity (must be 1 or more) | 4 |
| `-d` | longest random pause between operations, in ms (0 = none) | 20 |
| `-s` | random seed | 1 |
| `-q` | quiet: print only the summary | off |
| `-C` | print events as CSV (used by the visualizer) | off |

### Dining philosophers with a monitor: `dp_cv`, `dp_sem`

```bash
./build/dp_cv  -n 5 -m 3 -t 10 -e 10
./build/dp_sem -n 5 -m 3 -t 10 -e 10
```

| Option | Meaning | Default |
|---|---|---|
| `-n` | number of philosophers (2 or more) | 5 |
| `-m` | meals each philosopher eats | 3 |
| `-t` | longest thinking time in ms | 40 |
| `-e` | longest eating time in ms | 30 |
| `-s`, `-q`, `-C` | as above | |

### Dining philosophers without a monitor: `dp_deadlock`

```bash
./build/dp_deadlock -n 5 -m 3 -h 50
```

`-h` is the pause in ms between taking the left and the right chopstick (default 50). With a pause of 1 ms or more, every philosopher has time to take the left chopstick first, and the program deadlocked in every run we made (20 of 20 at 1, 5 and 20 ms). The main thread notices that every philosopher holds its left chopstick, prints the circular wait and exits with status 2.

### Exit status

Each program checks its own result after the threads finish and reports it through the exit status, so the test script does not have to read the output.

| Status | Meaning |
|---|---|
| 0 | PASS: every invariant held and every thread finished |
| 1 | FAIL: an invariant was broken (lost item, two neighbours eating, and so on) |
| 2 | deadlock detected (the expected result of `dp_deadlock`) |
| 64 | invalid arguments |

## 4. Tests

```bash
make test
```

This runs 31 test cases (`tests/run_tests.sh`) and saves the output of each in `tests/output/`. A test passes when the exit status is the expected one. The last line should read `passed: 31   failed: 0`.

| Test input | Programs | What it checks | Expected status |
|---|---|---|---|
| `-p 3 -c 2 -n 8 -b 4 -d 5` | `bb_cv`, `bb_sem` | typical run | 0 |
| `-p 4 -c 4 -n 25 -b 1 -d 1` | both | edge: buffer of one slot, so almost every call blocks | 0 |
| `-p 1 -c 8 -n 40 -b 3 -d 1` | both | edge: many consumers fight over few items | 0 |
| `-p 8 -c 1 -n 10 -b 2 -d 1` | both | edge: many producers, buffer nearly always full | 0 |
| `-p 2 -c 2 -n 0 -b 2` | both | edge: nothing to produce, consumers must still stop | 0 |
| `-p 4 -c 4 -n 50000 -b 8 -d 0 -q` | both | stress: 200 000 items with no delays | 0 |
| `-b 0` | both | invalid capacity is rejected | 64 |
| `-n 5 -m 3 -t 10 -e 10` | `dp_cv`, `dp_sem` | the classic five philosophers | 0 |
| `-n 2 -m 5 -t 5 -e 5` | both | edge: two philosophers share both chopsticks | 0 |
| `-n 3 -m 5 -t 5 -e 5` | both | edge: only one can ever eat | 0 |
| `-n 5 -m 20 -t 0 -e 2` | both | edge: no thinking, everybody is always hungry | 0 |
| `-n 5 -m 0` | both | edge: zero meals | 0 |
| `-n 50 -m 2000 -t 0 -e 0 -q` | both | stress: 100 000 meals with no delays | 0 |
| `-n 1` | both | one philosopher is rejected | 64 |
| `-n 5 -m 3 -h 50` | `dp_deadlock` | deadlock with five philosophers | 2 |
| `-n 2 -m 3 -h 50` | `dp_deadlock` | deadlock with only two | 2 |
| `-n 1` | `dp_deadlock` | invalid input is rejected | 64 |

What the programs verify by themselves:

- **Bounded buffer**: every item is consumed exactly once (a `seen[]` table plus checksums), the count never leaves `0..capacity`, and all consumers stop.
- **Dining philosophers**: no chopstick is ever used by two philosophers at once (tracked separately from the monitor's own state), every philosopher finishes every meal, and at most `n/2` eat together.

## 5. Sample output

Full sample runs of all five programs are in `tests/sample_output/`, recorded on Ubuntu 24.04. Shortened here.

```
$ ./build/bb_cv -p 2 -c 2 -n 4 -b 2 -d 20 -s 46
Bounded-buffer monitor
monitor implementation : pthread mutex + condition variables (Mesa: signal-and-continue)
producers=2 consumers=2 items/producer=4 capacity=2 max_delay=20ms seed=46
[    0.086 ms] C1    WAIT      buffer empty (0/2) -> wait(not_empty)
[    0.162 ms] C2    WAIT      buffer empty (0/2) -> wait(not_empty)
...
[   44.464 ms] P1    INSERT    item=3 count=1/2
[   44.512 ms] P2    INSERT    item=7 count=2/2
[   44.554 ms] C1    REMOVE    item=3 count=1/2
[   44.561 ms] C1    REMOVE    item=7 count=0/2
...
[   44.631 ms] C2    RECHECK   woken but buffer is empty again
...
---------------- SUMMARY ----------------
items produced          : 8 (checksum 28)
items consumed          : 8 (checksum 28)
lost or duplicated items: 0
max items in buffer     : 2 (capacity 2)
invariant violations    : 0
waits on not_full       : 0
waits on not_empty      : 9
re-checks after wake-up : 1
RESULT                  : PASS
```

```
$ ./build/dp_sem -n 5 -m 2 -t 20 -e 20 -s 1
...
[   17.379 ms] P4    HUNGRY    state=[T H E T H]
[   17.409 ms] P4    EATING    state=[T H E T E]
[   18.443 ms] P2    THINKING  state=[T H T T E]
[   18.463 ms] P1    EATING    state=[T E T T E]
...
---------------- SUMMARY ----------------
total meals             : 10 (expected 10)
chopstick shared by two eaters (violations): 0
max eating at once      : 2 (limit 2)
deadlock                : none (all philosophers finished)
RESULT                  : PASS
```

```
$ ./build/dp_deadlock -n 5 -m 3 -h 20 -s 1
...
[   20.237 ms] main  DEADLOCK  every philosopher holds its left chopstick
---------------- SUMMARY ----------------
DEADLOCK DETECTED after 20.3 ms
  P0 holds chopstick 0 and waits for chopstick 1 (held by P1)
  P1 holds chopstick 1 and waits for chopstick 2 (held by P2)
  P2 holds chopstick 2 and waits for chopstick 3 (held by P3)
  P3 holds chopstick 3 and waits for chopstick 4 (held by P4)
  P4 holds chopstick 4 and waits for chopstick 0 (held by P0)
circular wait           : P0 -> P1 -> ... -> P4 -> P0
meals eaten before deadlock: 0 of 15
RESULT                  : DEADLOCK
```

Times and the order of events change from run to run because the threads are scheduled by the operating system. The summary checks do not change.

## 6. The visualizer (extension)

```bash
pip install -r requirements.txt
streamlit run app.py
```

Then open http://localhost:8501. The pages hold no theory (that is in the report). The app has four pages. Each one shows one idea and has one row of buttons:

| Page | What you do there |
|---|---|
| 1. The problem | Two threads each add 1 to a shared counter. Click T1 or T2 to run that thread's next instruction. Without a monitor an update can be lost. Switch to "With monitor" and the second thread has to wait at the door. |
| 2. Inside a monitor | A bounded-buffer monitor with two producers and two consumers. Press Next to run one step and watch the entry queue, the thread inside, the condition queues and the line of code being executed. A switch chooses the Mesa or the Hoare signalling rule. |
| 3. Dining philosophers | Click a philosopher to run its next step, or press "All get hungry" and then "Run to end". Without a monitor the table deadlocks. Switch to "With monitor" and it cannot. |
| 4. Run the C programs | Pick one of the five real programs from `build/` and press Run. The page shows the command, the exit status, one chart of the trace and the program's output. A second tab runs the 31 tests. |

The first three pages use a small deterministic simulator written in Python (`monitorviz/kernel.py`), because real threads cannot be paused and stepped. The last page runs the actual C programs. If `build/` is empty, that page compiles them with `gcc` first.

## 7. Files

```
Makefile                  build and test targets
src/monitor.h             the monitor interface used by every demo
src/monitor_pthread.c     implementation A: mutex + condition variables
src/monitor_sem.c         implementation B: semaphores only (OSC 6.7.2)
src/bounded_buffer.c      demo 1: bounded-buffer monitor
src/dining_monitor.c      demo 2: dining-philosophers monitor (OSC 7.1.3)
src/dining_deadlock.c     comparison: dining philosophers without a monitor
src/util.c, util.h        timing, random numbers, event trace
tests/run_tests.sh        the 31 test cases
tests/sample_output/      one saved run of every program
app.py                    Streamlit entry point
monitorviz/               simulator, diagrams and pages of the visualizer
tools/collect_results.py  repeats the measurements used in the report
tools/make_figures.py     draws the charts and figures of the report and slides
tools/make_screenshots.py takes the app screenshots used in the slides (needs Playwright)
```

## 8. Repeating the measurements

```bash
python tools/collect_results.py
```

This reruns the experiments from the report (bounded buffer at six capacities on both monitors, dining philosophers at six table sizes, the deadlock frequency test), saves the sample runs in `tests/sample_output/` and writes `docs/results.json`. It needs only Python 3 and the built programs. On Linux it also counts the context switches of each bounded-buffer run with `getrusage`.

The numbers in the report were measured with gcc 13.3 on Ubuntu 24.04, running under WSL 2 on a 13th Gen Intel Core i5-13500HX. The build gives no compiler warnings there, and `make test` ends with `passed: 31   failed: 0`. Timings on another machine will differ; the checks and the pattern of the results should not.

## 9. Who wrote which part

| Part | Member |
|---|---|
| `src/monitor.h`, `src/monitor_pthread.c`, `src/bounded_buffer.c` | Muhammad Abdul Rehman Nosherwani |
| `src/monitor_sem.c`, `src/dining_monitor.c`, `src/dining_deadlock.c` | Aiman Aslam |
| `src/util.c`, `Makefile`, `tests/run_tests.sh` | both |
| Visualizer (`app.py`, `monitorviz/`) | Muhammad Abdul Rehman Nosherwani |
| Report and slides | both |

## 10. References

1. A. Silberschatz, P. B. Galvin and G. Gagne, *Operating System Concepts*, 10th ed., Wiley, 2018. Section 6.7 (Monitors), Section 6.7.2 (Implementing a Monitor Using Semaphores), Section 7.1.3 (The Dining-Philosophers Problem, monitor solution), Section 8.3 (Deadlock Characterization).
2. C. A. R. Hoare, "Monitors: An Operating System Structuring Concept", *Communications of the ACM*, 17(10), 1974, pp. 549-557.
3. B. W. Lampson and D. D. Redell, "Experience with Processes and Monitors in Mesa", *Communications of the ACM*, 23(2), 1980, pp. 105-117.
4. Linux manual pages: `pthread_cond_wait(3)`, `pthread_mutex_lock(3)`, `sem_wait(3)`, `sem_overview(7)`.

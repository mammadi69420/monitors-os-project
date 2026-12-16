/*
 * util.h - small helpers shared by all demo programs:
 *            - timestamped, thread-safe event tracing (text or CSV)
 *            - millisecond sleep
 *            - a tiny re-entrant random number generator
 *
 * None of this is part of the monitor itself; it only makes the test runs
 * readable and lets the Streamlit visualizer parse them.
 */
#ifndef UTIL_H
#define UTIL_H

/* Call once at start-up.
 *   csv   != 0 : events are printed as  time_ms,actor,event,detail
 *                and summary lines are prefixed with "# "
 *   quiet != 0 : events are not printed at all (only the summary) */
void     trace_init(int csv, int quiet);

/* 1 if trace_event() will actually print something. */
int      trace_enabled(void);

/* Milliseconds since trace_init(). */
double   now_ms(void);

/* Print one event line.  Safe to call from any thread. */
void     trace_event(const char *actor, const char *event, const char *fmt, ...);

/* Print one summary line (always shown, even in quiet mode). */
void     report(const char *fmt, ...);

/* Sleep for `ms` milliseconds; ms <= 0 just yields the CPU. */
void     sleep_ms(int ms);

/* Re-entrant pseudo-random numbers: each thread owns its own seed, so the
 * generator needs no lock and a run can be repeated with the same seed. */
unsigned rand_next(unsigned *seed);
int      rand_upto(unsigned *seed, int max_inclusive);

#endif /* UTIL_H */

/*
 * monitor.h - the monitor interface used by every demo in this project.
 *
 * A monitor is a "room" that only one thread may be inside at a time.
 * Shared data lives inside the room and is only touched by code that has
 * entered it, so mutual exclusion is automatic.  Condition variables let a
 * thread that cannot continue (buffer full, chopsticks busy, ...) leave the
 * room temporarily and sleep until another thread signals it.
 *
 * C has no "monitor" keyword, so we write the entry/exit calls by hand:
 *
 *     monitor_enter(m);
 *     while (!can_continue) cond_wait(c);   // releases the monitor while asleep
 *     ... use the shared data ...
 *     cond_signal(other);
 *     monitor_exit(m);
 *
 * This header has TWO implementations, chosen at link time:
 *
 *   monitor_pthread.c  pthread mutex + pthread condition variables
 *                      (Mesa semantics: signal-and-continue)
 *   monitor_sem.c      built ONLY from counting semaphores, following
 *                      Operating System Concepts 10e, Section 6.7.2
 *                      (Hoare semantics: signal-and-wait)
 *
 * Because both files implement the same interface, the bounded buffer and
 * the dining-philosophers monitor are written once and built against both.
 */
#ifndef MONITOR_H
#define MONITOR_H

typedef struct monitor   monitor_t;    /* opaque: fields differ per implementation */
typedef struct condition condition_t;

/* Create / destroy a monitor.  A new monitor is empty (nobody inside). */
monitor_t   *monitor_create(void);
void         monitor_destroy(monitor_t *m);

/* Enter blocks until the monitor is free.  Exit lets the next thread in. */
void         monitor_enter(monitor_t *m);
void         monitor_exit(monitor_t *m);

/* A condition variable always belongs to exactly one monitor. */
condition_t *cond_create(monitor_t *m);
void         cond_destroy(condition_t *c);

/* All three must be called from INSIDE the monitor that owns `c`.
 *   cond_wait      - give up the monitor and sleep until signalled
 *   cond_signal    - wake ONE waiter (does nothing if nobody is waiting)
 *   cond_broadcast - wake ALL waiters
 */
void         cond_wait(condition_t *c);
void         cond_signal(condition_t *c);
void         cond_broadcast(condition_t *c);

/* Number of threads currently sleeping on `c` (call from inside the monitor). */
int          cond_waiters(const condition_t *c);

/* Human-readable name of the implementation that was linked in. */
const char  *monitor_impl_name(void);

#endif /* MONITOR_H */

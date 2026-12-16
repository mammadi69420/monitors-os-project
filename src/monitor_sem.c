/*
 * monitor_sem.c - Implementation B of monitor.h:
 *                 a monitor built ONLY from semaphores.
 *
 * This follows the construction in Operating System Concepts (10th ed.),
 * Section 6.7.2 "Implementing a Monitor Using Semaphores".  No mutex and no
 * pthread condition variable is used anywhere in this file.
 *
 * Per monitor:
 *   mutex       semaphore, starts at 1.  Guards the door: a thread does
 *               wait(mutex) to enter.
 *   next        semaphore, starts at 0.  A thread that signals a condition
 *               parks itself here so the thread it woke can run at once.
 *   next_count  how many threads are parked on `next`.
 *
 * Per condition variable x:
 *   x_sem       semaphore, starts at 0.  Waiters sleep here.
 *   x_count     how many threads are asleep on x_sem.
 *
 * The result has HOARE semantics (signal-and-wait): the signaller hands the
 * monitor directly to the waiter, so the waiter finds its condition still
 * true when it wakes.  Nobody can sneak in between.
 *
 * Whenever a thread gives up the monitor (exit or wait) it prefers a parked
 * signaller over a newcomer:
 *
 *     if (next_count > 0) signal(next);    // let a parked signaller resume
 *     else                signal(mutex);   // otherwise open the front door
 *
 * The plain ints (next_count, x_count) need no extra lock: they are only
 * touched by the single thread that is currently inside the monitor.
 */
#include "monitor.h"

#include <errno.h>
#include <semaphore.h>
#include <stdio.h>
#include <stdlib.h>

struct monitor {
    sem_t mutex;        /* 1 = monitor free, 0 = somebody inside          */
    sem_t next;         /* signallers wait here until the waiter is done  */
    int   next_count;   /* number of signallers parked on `next`          */
};

struct condition {
    sem_t      x_sem;   /* waiters on this condition sleep here           */
    int        x_count; /* number of waiters                              */
    monitor_t *owner;
};

/* sem_wait can return early with EINTR if a signal handler runs; retry. */
static void P(sem_t *s)
{
    while (sem_wait(s) == -1) {
        if (errno != EINTR) { perror("sem_wait"); exit(EXIT_FAILURE); }
    }
}

static void V(sem_t *s)
{
    if (sem_post(s) == -1) { perror("sem_post"); exit(EXIT_FAILURE); }
}

/* Pass the monitor on: to a parked signaller if there is one, otherwise
 * to whoever is waiting at the entrance. */
static void release_monitor(monitor_t *m)
{
    if (m->next_count > 0)
        V(&m->next);
    else
        V(&m->mutex);
}

monitor_t *monitor_create(void)
{
    monitor_t *m = malloc(sizeof *m);
    if (m == NULL) { perror("malloc"); exit(EXIT_FAILURE); }
    if (sem_init(&m->mutex, 0, 1) == -1 || sem_init(&m->next, 0, 0) == -1) {
        perror("sem_init");
        exit(EXIT_FAILURE);
    }
    m->next_count = 0;
    return m;
}

void monitor_destroy(monitor_t *m)
{
    sem_destroy(&m->mutex);
    sem_destroy(&m->next);
    free(m);
}

void monitor_enter(monitor_t *m)
{
    P(&m->mutex);
}

void monitor_exit(monitor_t *m)
{
    release_monitor(m);
}

condition_t *cond_create(monitor_t *m)
{
    condition_t *c = malloc(sizeof *c);
    if (c == NULL) { perror("malloc"); exit(EXIT_FAILURE); }
    if (sem_init(&c->x_sem, 0, 0) == -1) { perror("sem_init"); exit(EXIT_FAILURE); }
    c->x_count = 0;
    c->owner   = m;
    return c;
}

void cond_destroy(condition_t *c)
{
    sem_destroy(&c->x_sem);
    free(c);
}

/* x.wait():
 *   1. record that we are waiting,
 *   2. give the monitor away,
 *   3. sleep on x_sem.
 * When we wake up the signaller has already handed the monitor to us, so we
 * do NOT do wait(mutex) again. */
void cond_wait(condition_t *c)
{
    c->x_count++;
    release_monitor(c->owner);
    P(&c->x_sem);
    c->x_count--;
}

/* x.signal():
 *   If somebody is waiting, wake them and park ourselves on `next` until
 *   they leave the monitor (or wait again).  If nobody is waiting the
 *   signal has no effect - unlike a semaphore's signal, it is not saved. */
void cond_signal(condition_t *c)
{
    monitor_t *m = c->owner;

    if (c->x_count > 0) {
        m->next_count++;
        V(&c->x_sem);       /* the waiter now owns the monitor ...        */
        P(&m->next);        /* ... and we sleep until it gives it back    */
        m->next_count--;
    }
}

/* Wake every waiter, one at a time.  Each cond_signal returns only after
 * the woken thread has left the monitor, by which time it has decremented
 * x_count, so the loop ends. */
void cond_broadcast(condition_t *c)
{
    while (c->x_count > 0)
        cond_signal(c);
}

int cond_waiters(const condition_t *c)
{
    return c->x_count;
}

const char *monitor_impl_name(void)
{
    return "built from semaphores, OSC 6.7.2 (Hoare: signal-and-wait)";
}

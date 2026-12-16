/*
 * monitor_pthread.c - Implementation A of monitor.h:
 *                     a monitor with condition variables.
 *
 * The monitor lock is a pthread mutex and each condition is a pthread
 * condition variable.  This is how monitors are normally written in C on
 * Linux, and it gives MESA semantics (signal-and-continue):
 *
 *   - cond_signal() only marks a waiter as runnable.  The signaller keeps
 *     the monitor and carries on.
 *   - The woken thread has to win the mutex again before it runs, so other
 *     threads may get in first and change the shared data.
 *   - Therefore a waiter must ALWAYS re-check its condition in a loop:
 *
 *         while (!condition) cond_wait(c);
 *
 * Compare with monitor_sem.c, where the waiter runs immediately (Hoare).
 */
#include "monitor.h"

#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>

struct monitor {
    pthread_mutex_t lock;       /* held by the one thread that is inside */
};

struct condition {
    pthread_cond_t cv;
    monitor_t     *owner;       /* the monitor this condition belongs to */
    int            waiters;     /* how many threads are asleep on it     */
};

/* Any pthread call failing here means a programming error, so stop loudly. */
static void check(int rc, const char *what)
{
    if (rc != 0) {
        fprintf(stderr, "monitor_pthread: %s failed (error %d)\n", what, rc);
        exit(EXIT_FAILURE);
    }
}

monitor_t *monitor_create(void)
{
    monitor_t *m = malloc(sizeof *m);
    if (m == NULL) { perror("malloc"); exit(EXIT_FAILURE); }
    check(pthread_mutex_init(&m->lock, NULL), "pthread_mutex_init");
    return m;
}

void monitor_destroy(monitor_t *m)
{
    pthread_mutex_destroy(&m->lock);
    free(m);
}

/* Entering the monitor = taking its lock.  Threads that find it taken
 * queue up inside the mutex; that queue is the monitor's entry queue. */
void monitor_enter(monitor_t *m)
{
    check(pthread_mutex_lock(&m->lock), "pthread_mutex_lock");
}

void monitor_exit(monitor_t *m)
{
    check(pthread_mutex_unlock(&m->lock), "pthread_mutex_unlock");
}

condition_t *cond_create(monitor_t *m)
{
    condition_t *c = malloc(sizeof *c);
    if (c == NULL) { perror("malloc"); exit(EXIT_FAILURE); }
    check(pthread_cond_init(&c->cv, NULL), "pthread_cond_init");
    c->owner   = m;
    c->waiters = 0;
    return c;
}

void cond_destroy(condition_t *c)
{
    pthread_cond_destroy(&c->cv);
    free(c);
}

/* pthread_cond_wait atomically releases the monitor lock and sleeps, then
 * re-acquires the lock before returning.  The "atomically" matters: if the
 * unlock and the sleep were separate steps, a signal could arrive in
 * between and be lost. */
void cond_wait(condition_t *c)
{
    c->waiters++;
    check(pthread_cond_wait(&c->cv, &c->owner->lock), "pthread_cond_wait");
    c->waiters--;
}

void cond_signal(condition_t *c)
{
    check(pthread_cond_signal(&c->cv), "pthread_cond_signal");
}

void cond_broadcast(condition_t *c)
{
    check(pthread_cond_broadcast(&c->cv), "pthread_cond_broadcast");
}

int cond_waiters(const condition_t *c)
{
    return c->waiters;
}

const char *monitor_impl_name(void)
{
    return "pthread mutex + condition variables (Mesa: signal-and-continue)";
}

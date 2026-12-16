/*
 * util.c - tracing, sleeping and random numbers (see util.h).
 */
#include "util.h"

#include <pthread.h>
#include <sched.h>
#include <stdarg.h>
#include <stdio.h>
#include <time.h>

/* One lock so that lines from different threads never interleave.  The
 * timestamp is taken while holding it, so the printed order is also the
 * time order. */
static pthread_mutex_t print_lock = PTHREAD_MUTEX_INITIALIZER;
static struct timespec start_time;
static int csv_mode   = 0;
static int quiet_mode = 0;

void trace_init(int csv, int quiet)
{
    csv_mode   = csv;
    quiet_mode = quiet;
    clock_gettime(CLOCK_MONOTONIC, &start_time);
    if (csv_mode && !quiet_mode)
        printf("time_ms,actor,event,detail\n");
}

int trace_enabled(void)
{
    return !quiet_mode;
}

double now_ms(void)
{
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (double)(t.tv_sec - start_time.tv_sec) * 1000.0
         + (double)(t.tv_nsec - start_time.tv_nsec) / 1e6;
}

void trace_event(const char *actor, const char *event, const char *fmt, ...)
{
    char    detail[512];
    va_list ap;

    if (quiet_mode)
        return;

    va_start(ap, fmt);
    vsnprintf(detail, sizeof detail, fmt, ap);
    va_end(ap);

    pthread_mutex_lock(&print_lock);
    if (csv_mode)
        printf("%.3f,%s,%s,%s\n", now_ms(), actor, event, detail);
    else
        printf("[%9.3f ms] %-5s %-9s %s\n", now_ms(), actor, event, detail);
    fflush(stdout);     /* keep the order intact even when piped to a file */
    pthread_mutex_unlock(&print_lock);
}

void report(const char *fmt, ...)
{
    va_list ap;

    pthread_mutex_lock(&print_lock);
    if (csv_mode)
        printf("# ");
    va_start(ap, fmt);
    vprintf(fmt, ap);
    va_end(ap);
    printf("\n");
    fflush(stdout);
    pthread_mutex_unlock(&print_lock);
}

void sleep_ms(int ms)
{
    struct timespec t;

    if (ms <= 0) {
        sched_yield();  /* still give other threads a chance to interleave */
        return;
    }
    t.tv_sec  = ms / 1000;
    t.tv_nsec = (long)(ms % 1000) * 1000000L;
    nanosleep(&t, NULL);
}

/* Linear congruential generator (same constants as the C standard's
 * example rand()).  Good enough for choosing think/eat times. */
unsigned rand_next(unsigned *seed)
{
    *seed = *seed * 1103515245u + 12345u;
    return (*seed >> 16) & 0x7fffu;
}

int rand_upto(unsigned *seed, int max_inclusive)
{
    if (max_inclusive <= 0)
        return 0;
    return (int)(rand_next(seed) % (unsigned)(max_inclusive + 1));
}

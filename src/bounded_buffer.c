/*
 * bounded_buffer.c - Demo 1: a bounded-buffer monitor (producer-consumer).
 *
 * Shared data  : a circular buffer with `capacity` slots.
 * Procedures   : bb_insert() and bb_remove().
 * Conditions   : not_full  - producers wait here while the buffer is full
 *                not_empty - consumers wait here while the buffer is empty
 *
 * The file only uses the interface in monitor.h, so the same source is
 * built twice:
 *     build/bb_cv   linked with monitor_pthread.c  (condition variables)
 *     build/bb_sem  linked with monitor_sem.c      (semaphores only)
 *
 * The program checks itself.  After all threads finish it verifies that
 *   - every produced item was consumed exactly once,
 *   - the buffer never held fewer than 0 or more than `capacity` items,
 * and exits with status 0 (PASS) or 1 (FAIL).
 *
 * It also counts "re-checks": times a thread was woken from a condition
 * and found that the condition was false again.  With Hoare semantics
 * (bb_sem) this can never happen; with Mesa semantics (bb_cv) it can,
 * which is why the wait is written as a while loop.
 */
#include "monitor.h"
#include "util.h"

#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

#define STOP_ITEM   (-1)    /* "no more items" marker sent to each consumer */
#define EXIT_USAGE  64

/* ------------------------------------------------------------------ */
/* The monitor                                                         */
/* ------------------------------------------------------------------ */

typedef struct {
    monitor_t   *mon;
    condition_t *not_full;
    condition_t *not_empty;

    /* shared data: only touched between monitor_enter and monitor_exit */
    int *slot;
    int  capacity;
    int  count;         /* items currently in the buffer         */
    int  in;            /* next slot to write                    */
    int  out;           /* next slot to read                     */

    /* statistics, protected by the monitor as well */
    int  max_count;     /* highest value `count` ever reached    */
    long waits_full;    /* calls to cond_wait(not_full)          */
    long waits_empty;   /* calls to cond_wait(not_empty)         */
    long rechecks;      /* woke up but the condition was false   */
    long violations;    /* count < 0 or count > capacity (bug!)  */
} bounded_buffer_t;

static bounded_buffer_t bb;

static void bb_init(int capacity)
{
    bb.mon       = monitor_create();
    bb.not_full  = cond_create(bb.mon);
    bb.not_empty = cond_create(bb.mon);
    bb.slot      = malloc(sizeof(int) * (size_t)capacity);
    if (bb.slot == NULL) { perror("malloc"); exit(EXIT_FAILURE); }
    bb.capacity  = capacity;
    bb.count = bb.in = bb.out = 0;
    bb.max_count = 0;
    bb.waits_full = bb.waits_empty = bb.rechecks = bb.violations = 0;
}

static void bb_destroy(void)
{
    cond_destroy(bb.not_full);
    cond_destroy(bb.not_empty);
    monitor_destroy(bb.mon);
    free(bb.slot);
}

/* Monitor procedure: put one item in the buffer, waiting while it is full. */
static void bb_insert(int item, const char *who)
{
    monitor_enter(bb.mon);

    while (bb.count == bb.capacity) {
        bb.waits_full++;
        trace_event(who, "WAIT", "buffer full (%d/%d) -> wait(not_full)",
                    bb.count, bb.capacity);
        cond_wait(bb.not_full);
        if (bb.count == bb.capacity) {
            /* Someone else filled the slot before we got the monitor back. */
            bb.rechecks++;
            trace_event(who, "RECHECK", "woken but buffer is full again");
        }
    }

    bb.slot[bb.in] = item;
    bb.in = (bb.in + 1) % bb.capacity;
    bb.count++;
    if (bb.count > bb.max_count) bb.max_count = bb.count;
    if (bb.count > bb.capacity)  bb.violations++;

    if (item == STOP_ITEM)
        trace_event(who, "STOP", "count=%d/%d", bb.count, bb.capacity);
    else
        trace_event(who, "INSERT", "item=%d count=%d/%d",
                    item, bb.count, bb.capacity);

    cond_signal(bb.not_empty);      /* a consumer may now proceed */
    monitor_exit(bb.mon);
}

/* Monitor procedure: take one item out, waiting while the buffer is empty. */
static int bb_remove(const char *who)
{
    int item;

    monitor_enter(bb.mon);

    while (bb.count == 0) {
        bb.waits_empty++;
        trace_event(who, "WAIT", "buffer empty (0/%d) -> wait(not_empty)",
                    bb.capacity);
        cond_wait(bb.not_empty);
        if (bb.count == 0) {
            bb.rechecks++;
            trace_event(who, "RECHECK", "woken but buffer is empty again");
        }
    }

    item = bb.slot[bb.out];
    bb.out = (bb.out + 1) % bb.capacity;
    bb.count--;
    if (bb.count < 0) bb.violations++;

    if (item == STOP_ITEM)
        trace_event(who, "DONE", "count=%d/%d", bb.count, bb.capacity);
    else
        trace_event(who, "REMOVE", "item=%d count=%d/%d",
                    item, bb.count, bb.capacity);

    cond_signal(bb.not_full);       /* a producer may now proceed */
    monitor_exit(bb.mon);
    return item;
}

/* ------------------------------------------------------------------ */
/* Test driver                                                         */
/* ------------------------------------------------------------------ */

typedef struct {
    char     name[16];
    int      first_item;    /* producers: first item number to produce */
    int      n_items;       /* producers: how many items to produce    */
    int      max_delay_ms;
    unsigned seed;
    long      count;        /* items handled by this thread            */
    long long sum;          /* sum of those items (checksum)           */
} worker_t;

/* seen[i] = how many times item i was consumed.  Must end up as all 1s. */
static unsigned char *seen;

static void *producer(void *arg)
{
    worker_t *w = arg;

    for (int i = 0; i < w->n_items; i++) {
        int item = w->first_item + i;
        sleep_ms(rand_upto(&w->seed, w->max_delay_ms));    /* "produce" */
        bb_insert(item, w->name);
        w->count++;
        w->sum += item;
    }
    return NULL;
}

static void *consumer(void *arg)
{
    worker_t *w = arg;

    for (;;) {
        int item = bb_remove(w->name);
        if (item == STOP_ITEM)
            break;
        /* Consumers run in parallel here (outside the monitor), so the
         * shared `seen` table is updated with an atomic add. */
        __sync_fetch_and_add(&seen[item], 1);
        w->count++;
        w->sum += item;
        sleep_ms(rand_upto(&w->seed, w->max_delay_ms));    /* "consume" */
    }
    return NULL;
}

static void usage(const char *prog)
{
    fprintf(stderr,
        "usage: %s [-p producers] [-c consumers] [-n items_per_producer]\n"
        "          [-b buffer_capacity] [-d max_delay_ms] [-s seed] [-C] [-q]\n"
        "  -C  print events as CSV (for the visualizer)\n"
        "  -q  quiet: print only the summary\n", prog);
}

int main(int argc, char **argv)
{
    int producers = 3, consumers = 2, items = 8, capacity = 4;
    int delay = 20, csv = 0, quiet = 0, opt;
    unsigned seed = 1;

    while ((opt = getopt(argc, argv, "p:c:n:b:d:s:Cqh")) != -1) {
        switch (opt) {
        case 'p': producers = atoi(optarg); break;
        case 'c': consumers = atoi(optarg); break;
        case 'n': items     = atoi(optarg); break;
        case 'b': capacity  = atoi(optarg); break;
        case 'd': delay     = atoi(optarg); break;
        case 's': seed      = (unsigned)atoi(optarg); break;
        case 'C': csv   = 1; break;
        case 'q': quiet = 1; break;
        default:  usage(argv[0]); return EXIT_USAGE;
        }
    }
    if (producers < 1 || producers > 64 || consumers < 1 || consumers > 64 ||
        items < 0 || items > 1000000 || capacity < 1 || capacity > 100000 ||
        delay < 0) {
        fprintf(stderr, "error: argument out of range\n");
        usage(argv[0]);
        return EXIT_USAGE;
    }

    int total = producers * items;

    trace_init(csv, quiet);
    bb_init(capacity);
    seen = calloc((size_t)total + 1, 1);
    if (seen == NULL) { perror("calloc"); return EXIT_FAILURE; }

    report("Bounded-buffer monitor");
    report("monitor implementation : %s", monitor_impl_name());
    report("producers=%d consumers=%d items/producer=%d capacity=%d "
           "max_delay=%dms seed=%u",
           producers, consumers, items, capacity, delay, seed);

    pthread_t *pt = malloc(sizeof(pthread_t) * (size_t)producers);
    pthread_t *ct = malloc(sizeof(pthread_t) * (size_t)consumers);
    worker_t  *pw = calloc((size_t)producers, sizeof(worker_t));
    worker_t  *cw = calloc((size_t)consumers, sizeof(worker_t));
    if (!pt || !ct || !pw || !cw) { perror("malloc"); return EXIT_FAILURE; }

    for (int i = 0; i < consumers; i++) {
        snprintf(cw[i].name, sizeof cw[i].name, "C%d", i + 1);
        cw[i].max_delay_ms = delay;
        cw[i].seed = seed * 7919u + (unsigned)i + 100u;
        pthread_create(&ct[i], NULL, consumer, &cw[i]);
    }
    for (int i = 0; i < producers; i++) {
        snprintf(pw[i].name, sizeof pw[i].name, "P%d", i + 1);
        pw[i].first_item   = i * items;
        pw[i].n_items      = items;
        pw[i].max_delay_ms = delay;
        pw[i].seed = seed * 104729u + (unsigned)i;
        pthread_create(&pt[i], NULL, producer, &pw[i]);
    }

    /* Wait for all producers, then send one STOP marker per consumer so
     * that every consumer wakes up and terminates cleanly. */
    for (int i = 0; i < producers; i++)
        pthread_join(pt[i], NULL);
    for (int i = 0; i < consumers; i++)
        bb_insert(STOP_ITEM, "main");
    for (int i = 0; i < consumers; i++)
        pthread_join(ct[i], NULL);

    double elapsed = now_ms();

    /* ---------------- verification ---------------- */
    long      produced = 0, consumed = 0, bad_items = 0;
    long long psum = 0, csum = 0;
    for (int i = 0; i < producers; i++) { produced += pw[i].count; psum += pw[i].sum; }
    for (int i = 0; i < consumers; i++) { consumed += cw[i].count; csum += cw[i].sum; }
    for (int i = 0; i < total; i++)
        if (seen[i] != 1) bad_items++;      /* lost (0) or duplicated (>1) */

    int pass = produced == total && consumed == total && psum == csum &&
               bad_items == 0 && bb.violations == 0 && bb.count == 0 &&
               bb.max_count <= capacity;

    report("---------------- SUMMARY ----------------");
    report("items produced          : %ld (checksum %lld)", produced, psum);
    report("items consumed          : %ld (checksum %lld)", consumed, csum);
    report("lost or duplicated items: %ld", bad_items);
    report("max items in buffer     : %d (capacity %d)", bb.max_count, capacity);
    report("invariant violations    : %ld", bb.violations);
    report("waits on not_full       : %ld", bb.waits_full);
    report("waits on not_empty      : %ld", bb.waits_empty);
    report("re-checks after wake-up : %ld", bb.rechecks);
    for (int i = 0; i < consumers; i++)
        report("  %-4s consumed %ld items", cw[i].name, cw[i].count);
    report("elapsed                 : %.1f ms", elapsed);
    report("RESULT                  : %s", pass ? "PASS" : "FAIL");

    free(pt); free(ct); free(pw); free(cw); free(seen);
    bb_destroy();
    return pass ? EXIT_SUCCESS : EXIT_FAILURE;
}

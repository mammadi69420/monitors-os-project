/*
 * dining_monitor.c - Demo 2: the dining-philosophers monitor.
 *
 * N philosophers sit round a table with one chopstick between each pair.
 * A philosopher needs BOTH neighbouring chopsticks to eat.
 *
 * This is the monitor solution from Operating System Concepts (10th ed.),
 * Section 7.1.3.  The monitor does not model the chopsticks at all.  It
 * keeps one state per philosopher and lets philosopher i start eating only
 * when NEITHER neighbour is eating:
 *
 *     state[i]  : THINKING, HUNGRY or EATING
 *     self[i]   : condition on which philosopher i waits while hungry
 *
 *     pickup(i) : become HUNGRY, test(i), wait on self[i] if still not EATING
 *     putdown(i): become THINKING, then test both neighbours
 *     test(i)   : if i is HUNGRY and neither neighbour is EATING,
 *                 set state[i] = EATING and signal self[i]
 *
 * Why this cannot deadlock: a philosopher never holds one chopstick while
 * waiting for the other.  Inside the monitor the check "are both free?" and
 * the action "take both" happen as one step, so the hold-and-wait condition
 * needed for deadlock never arises.  (Compare dining_deadlock.c.)
 *
 * Built twice, like the bounded buffer:
 *     build/dp_cv   with monitor_pthread.c
 *     build/dp_sem  with monitor_sem.c
 *
 * Self-check: the program counts any moment where one chopstick is used by
 * two eating philosophers (must be 0) and confirms that every philosopher
 * finished all meals (no deadlock).  Exit status 0 = PASS, 1 = FAIL.
 */
#include "monitor.h"
#include "util.h"

#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

#define EXIT_USAGE 64

enum { THINKING, HUNGRY, EATING };

/* ------------------------------------------------------------------ */
/* The monitor                                                         */
/* ------------------------------------------------------------------ */

static int           N;             /* number of philosophers           */
static monitor_t    *mon;
static condition_t **self;          /* self[i]: where philosopher i waits */
static int          *state;         /* shared data                      */

/* statistics (all protected by the monitor) */
static long   *meals;               /* meals eaten by each philosopher  */
static double *hungry_since;        /* time philosopher became hungry   */
static double *wait_total;          /* total hungry time                */
static double *wait_max;            /* longest single hungry period     */
static int     eating_now;          /* philosophers eating at this moment */
static int     eating_max;          /* highest value of eating_now      */
static long    violations;          /* a chopstick used by two at once  */

/* Independent safety check.  The monitor logic never mentions chopsticks,
 * so we track them separately: chopstick k lies between philosopher k-1 and
 * philosopher k, and in_use[k] says whether somebody is eating with it.
 * If a philosopher ever starts eating with a chopstick that is already in
 * use, the monitor has failed and we count a violation. */
static int    *in_use;

static int left(int i)  { return (i + N - 1) % N; }
static int right(int i) { return (i + 1) % N; }

/* Log one event together with the whole state vector, e.g. "T H E T T". */
static void log_state(int i, const char *event)
{
    static const char letter[] = { 'T', 'H', 'E' };
    char actor[16], buf[160];
    int  shown = N < 64 ? N : 64, pos = 0;

    if (!trace_enabled())
        return;
    for (int k = 0; k < shown; k++) {
        buf[pos++] = letter[state[k]];
        buf[pos++] = ' ';
    }
    buf[pos > 0 ? pos - 1 : 0] = '\0';
    snprintf(actor, sizeof actor, "P%d", i);
    trace_event(actor, event, "state=[%s]", buf);
}

/* Let philosopher i eat if it is hungry and both neighbours are not eating.
 * Called by i itself (from pickup) or by a neighbour that just finished
 * (from putdown). */
static void test(int i)
{
    if (state[i] == HUNGRY &&
        state[left(i)] != EATING && state[right(i)] != EATING) {

        state[i] = EATING;

        /* --- bookkeeping for the self-check --- */
        double waited = now_ms() - hungry_since[i];
        wait_total[i] += waited;
        if (waited > wait_max[i]) wait_max[i] = waited;
        meals[i]++;
        eating_now++;
        if (eating_now > eating_max) eating_max = eating_now;
        if (in_use[i] || in_use[right(i)])
            violations++;       /* must stay 0 if the monitor is correct */
        in_use[i] = in_use[right(i)] = 1;

        log_state(i, "EATING");
        cond_signal(self[i]);   /* no effect if i is not waiting yet */
    }
}

/* Monitor procedure: philosopher i wants to eat. */
static void pickup(int i)
{
    monitor_enter(mon);
    state[i] = HUNGRY;
    hungry_since[i] = now_ms();
    log_state(i, "HUNGRY");
    test(i);
    /* `while`, not `if`: required for Mesa semantics, harmless for Hoare. */
    while (state[i] != EATING)
        cond_wait(self[i]);
    monitor_exit(mon);
}

/* Monitor procedure: philosopher i has finished eating. */
static void putdown(int i)
{
    monitor_enter(mon);
    state[i] = THINKING;
    eating_now--;
    in_use[i] = in_use[right(i)] = 0;   /* both chopsticks back on the table */
    log_state(i, "THINKING");
    test(left(i));      /* maybe a neighbour can eat now */
    test(right(i));
    monitor_exit(mon);
}

/* ------------------------------------------------------------------ */
/* Test driver                                                         */
/* ------------------------------------------------------------------ */

typedef struct {
    int      id;
    int      meals_wanted;
    int      max_think_ms;
    int      max_eat_ms;
    unsigned seed;
} philosopher_t;

static void *philosopher(void *arg)
{
    philosopher_t *p = arg;

    for (int m = 0; m < p->meals_wanted; m++) {
        sleep_ms(rand_upto(&p->seed, p->max_think_ms));     /* think */
        pickup(p->id);
        sleep_ms(rand_upto(&p->seed, p->max_eat_ms));       /* eat   */
        putdown(p->id);
    }
    return NULL;
}

static void usage(const char *prog)
{
    fprintf(stderr,
        "usage: %s [-n philosophers] [-m meals_each] [-t max_think_ms]\n"
        "          [-e max_eat_ms] [-s seed] [-C] [-q]\n"
        "  -C  print events as CSV (for the visualizer)\n"
        "  -q  quiet: print only the summary\n", prog);
}

int main(int argc, char **argv)
{
    int n = 5, meals_each = 3, think = 40, eat = 30, csv = 0, quiet = 0, opt;
    unsigned seed = 1;

    while ((opt = getopt(argc, argv, "n:m:t:e:s:Cqh")) != -1) {
        switch (opt) {
        case 'n': n          = atoi(optarg); break;
        case 'm': meals_each = atoi(optarg); break;
        case 't': think      = atoi(optarg); break;
        case 'e': eat        = atoi(optarg); break;
        case 's': seed       = (unsigned)atoi(optarg); break;
        case 'C': csv   = 1; break;
        case 'q': quiet = 1; break;
        default:  usage(argv[0]); return EXIT_USAGE;
        }
    }
    if (n < 2 || n > 1000 || meals_each < 0 || meals_each > 1000000 ||
        think < 0 || eat < 0) {
        fprintf(stderr, "error: argument out of range "
                        "(need at least 2 philosophers)\n");
        usage(argv[0]);
        return EXIT_USAGE;
    }

    N = n;
    trace_init(csv, quiet);

    mon          = monitor_create();
    self         = malloc(sizeof(condition_t *) * (size_t)N);
    state        = calloc((size_t)N, sizeof(int));      /* all THINKING */
    meals        = calloc((size_t)N, sizeof(long));
    hungry_since = calloc((size_t)N, sizeof(double));
    wait_total   = calloc((size_t)N, sizeof(double));
    wait_max     = calloc((size_t)N, sizeof(double));
    in_use       = calloc((size_t)N, sizeof(int));
    pthread_t     *tid = malloc(sizeof(pthread_t) * (size_t)N);
    philosopher_t *ph  = calloc((size_t)N, sizeof(philosopher_t));
    if (!self || !state || !meals || !hungry_since || !wait_total ||
        !wait_max || !in_use || !tid || !ph) {
        perror("malloc");
        return EXIT_FAILURE;
    }
    for (int i = 0; i < N; i++)
        self[i] = cond_create(mon);

    report("Dining-philosophers monitor");
    report("monitor implementation : %s", monitor_impl_name());
    report("philosophers=%d meals_each=%d max_think=%dms max_eat=%dms seed=%u",
           N, meals_each, think, eat, seed);

    for (int i = 0; i < N; i++) {
        ph[i].id           = i;
        ph[i].meals_wanted = meals_each;
        ph[i].max_think_ms = think;
        ph[i].max_eat_ms   = eat;
        ph[i].seed         = seed * 2654435761u + (unsigned)i * 97u;
        pthread_create(&tid[i], NULL, philosopher, &ph[i]);
    }
    for (int i = 0; i < N; i++)
        pthread_join(tid[i], NULL);

    double elapsed = now_ms();

    /* ---------------- verification ---------------- */
    long   total_meals = 0, min_meals = meals_each, unfinished = 0;
    double sum_wait = 0.0, worst_wait = 0.0;
    for (int i = 0; i < N; i++) {
        total_meals += meals[i];
        if (meals[i] < min_meals) min_meals = meals[i];
        if (meals[i] != meals_each) unfinished++;
        sum_wait += wait_total[i];
        if (wait_max[i] > worst_wait) worst_wait = wait_max[i];
    }
    int pass = unfinished == 0 && violations == 0 && eating_max <= N / 2;

    report("---------------- SUMMARY ----------------");
    if (N <= 12) {
        for (int i = 0; i < N; i++)
            report("  P%-3d meals=%ld  avg_wait=%.2f ms  max_wait=%.2f ms",
                   i, meals[i],
                   meals[i] ? wait_total[i] / (double)meals[i] : 0.0,
                   wait_max[i]);
    }
    report("total meals             : %ld (expected %ld)",
           total_meals, (long)N * meals_each);
    report("philosophers unfinished : %ld", unfinished);
    report("chopstick shared by two eaters (violations): %ld", violations);
    report("max eating at once      : %d (limit %d)", eating_max, N / 2);
    report("average wait while hungry: %.2f ms",
           total_meals ? sum_wait / (double)total_meals : 0.0);
    report("longest wait while hungry: %.2f ms", worst_wait);
    report("elapsed                 : %.1f ms", elapsed);
    report("deadlock                : none (all philosophers finished)");
    report("RESULT                  : %s", pass ? "PASS" : "FAIL");

    for (int i = 0; i < N; i++)
        cond_destroy(self[i]);
    monitor_destroy(mon);
    free(self); free(state); free(meals); free(hungry_since);
    free(wait_total); free(wait_max); free(in_use); free(tid); free(ph);
    return pass ? EXIT_SUCCESS : EXIT_FAILURE;
}

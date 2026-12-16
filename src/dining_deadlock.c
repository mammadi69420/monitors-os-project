/*
 * dining_deadlock.c - the "before" picture: dining philosophers WITHOUT a
 *                     monitor, using one binary semaphore per chopstick.
 *
 * Each philosopher does:
 *
 *     wait(chopstick[i]);            // take the left chopstick
 *     wait(chopstick[(i+1) % N]);    // take the right chopstick
 *     eat
 *     signal both
 *
 * Every single chopstick is protected correctly, yet the program as a whole
 * is broken: if all philosophers take their left chopstick at the same
 * time, each one waits forever for a right chopstick that its neighbour
 * holds.  All four deadlock conditions hold (mutual exclusion, hold and
 * wait, no pre-emption, circular wait).
 *
 * To make the bad interleaving show up on every run, each philosopher
 * pauses for a moment (-h ms) between the two wait() calls.
 *
 * The main thread acts as a deadlock detector.  If every philosopher holds
 * its left chopstick, then every chopstick is taken and nobody can ever get
 * a right one - that is a deadlock, and main reports the circular wait.
 *
 * Exit status: 2 = deadlock detected (the expected outcome),
 *              0 = all meals finished without deadlock.
 */
#include "util.h"

#include <errno.h>
#include <pthread.h>
#include <semaphore.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

#define EXIT_USAGE    64
#define EXIT_DEADLOCK 2

static int    N;
static sem_t *chopstick;            /* chopstick[i] sits between P(i-1) and P(i) */

/* What each philosopher currently holds.  Written by the philosophers and
 * read by the detector, so it has its own small lock. */
static pthread_mutex_t status_lock = PTHREAD_MUTEX_INITIALIZER;
static int  *holds_left;
static int  *holds_right;
static long *meals;
static int   finished;              /* philosophers that completed all meals */

typedef struct {
    int      id;
    int      meals_wanted;
    int      hold_ms;       /* pause between taking left and right */
    int      max_eat_ms;
    unsigned seed;
} philosopher_t;

static void sem_wait_retry(sem_t *s)
{
    while (sem_wait(s) == -1) {
        if (errno != EINTR) { perror("sem_wait"); exit(EXIT_FAILURE); }
    }
}

static void set_status(int i, int l, int r)
{
    pthread_mutex_lock(&status_lock);
    holds_left[i]  = l;
    holds_right[i] = r;
    pthread_mutex_unlock(&status_lock);
}

static void *philosopher(void *arg)
{
    philosopher_t *p = arg;
    int  i = p->id, l = i, r = (i + 1) % N;
    char name[16];

    snprintf(name, sizeof name, "P%d", i);

    for (int m = 0; m < p->meals_wanted; m++) {
        trace_event(name, "HUNGRY", "wants chopstick %d (left)", l);
        sem_wait_retry(&chopstick[l]);
        set_status(i, 1, 0);
        trace_event(name, "TAKE", "holds chopstick %d and now wants chopstick %d (right)", l, r);

        sleep_ms(p->hold_ms);       /* the window in which things go wrong */

        sem_wait_retry(&chopstick[r]);
        set_status(i, 1, 1);
        trace_event(name, "EATING", "holds chopsticks %d and %d", l, r);
        sleep_ms(rand_upto(&p->seed, p->max_eat_ms));

        /* Clear the flags BEFORE releasing, so a set flag always means the
         * chopstick really is held (the detector relies on this). */
        pthread_mutex_lock(&status_lock);
        holds_left[i] = holds_right[i] = 0;
        meals[i]++;
        pthread_mutex_unlock(&status_lock);
        sem_post(&chopstick[r]);
        sem_post(&chopstick[l]);
        trace_event(name, "THINKING", "released chopsticks %d and %d", l, r);
    }

    pthread_mutex_lock(&status_lock);
    finished++;
    pthread_mutex_unlock(&status_lock);
    return NULL;
}

static void usage(const char *prog)
{
    fprintf(stderr,
        "usage: %s [-n philosophers] [-m meals_each] [-h hold_ms]\n"
        "          [-e max_eat_ms] [-s seed] [-C] [-q]\n"
        "  -h  pause between taking the left and the right chopstick\n"
        "  -C  print events as CSV (for the visualizer)\n", prog);
}

int main(int argc, char **argv)
{
    int n = 5, meals_each = 3, hold = 50, eat = 30, csv = 0, quiet = 0, opt;
    unsigned seed = 1;

    while ((opt = getopt(argc, argv, "n:m:h:e:s:Cq")) != -1) {
        switch (opt) {
        case 'n': n          = atoi(optarg); break;
        case 'm': meals_each = atoi(optarg); break;
        case 'h': hold       = atoi(optarg); break;
        case 'e': eat        = atoi(optarg); break;
        case 's': seed       = (unsigned)atoi(optarg); break;
        case 'C': csv   = 1; break;
        case 'q': quiet = 1; break;
        default:  usage(argv[0]); return EXIT_USAGE;
        }
    }
    if (n < 2 || n > 1000 || meals_each < 0 || hold < 0 || eat < 0) {
        fprintf(stderr, "error: argument out of range "
                        "(need at least 2 philosophers)\n");
        usage(argv[0]);
        return EXIT_USAGE;
    }

    N = n;
    trace_init(csv, quiet);

    chopstick   = malloc(sizeof(sem_t) * (size_t)N);
    holds_left  = calloc((size_t)N, sizeof(int));
    holds_right = calloc((size_t)N, sizeof(int));
    meals       = calloc((size_t)N, sizeof(long));
    pthread_t     *tid = malloc(sizeof(pthread_t) * (size_t)N);
    philosopher_t *ph  = calloc((size_t)N, sizeof(philosopher_t));
    if (!chopstick || !holds_left || !holds_right || !meals || !tid || !ph) {
        perror("malloc");
        return EXIT_FAILURE;
    }
    for (int i = 0; i < N; i++)
        sem_init(&chopstick[i], 0, 1);      /* 1 = chopstick is on the table */

    report("Dining philosophers WITHOUT a monitor (one semaphore per chopstick)");
    report("philosophers=%d meals_each=%d hold=%dms max_eat=%dms seed=%u",
           N, meals_each, hold, eat, seed);

    for (int i = 0; i < N; i++) {
        ph[i].id           = i;
        ph[i].meals_wanted = meals_each;
        ph[i].hold_ms      = hold;
        ph[i].max_eat_ms   = eat;
        ph[i].seed         = seed * 2654435761u + (unsigned)i * 97u;
        pthread_create(&tid[i], NULL, philosopher, &ph[i]);
    }

    /* ---------------- deadlock detector ---------------- */
    int deadlock = 0;
    for (;;) {
        sleep_ms(20);
        pthread_mutex_lock(&status_lock);
        int done = (finished == N);
        int stuck = 0;
        for (int i = 0; i < N; i++)
            if (holds_left[i] && !holds_right[i]) stuck++;
        pthread_mutex_unlock(&status_lock);

        if (done)
            break;
        if (stuck == N) {       /* every chopstick is held as a "left" one */
            deadlock = 1;
            break;
        }
    }

    long total = 0;
    for (int i = 0; i < N; i++) total += meals[i];

    if (deadlock)
        trace_event("main", "DEADLOCK", "every philosopher holds its left chopstick");

    report("---------------- SUMMARY ----------------");
    if (deadlock) {
        report("DEADLOCK DETECTED after %.1f ms", now_ms());
        for (int i = 0; i < N; i++)
            report("  P%d holds chopstick %d and waits for chopstick %d (held by P%d)",
                   i, i, (i + 1) % N, (i + 1) % N);
        report("circular wait           : P0 -> P1 -> ... -> P%d -> P0", N - 1);
        report("meals eaten before deadlock: %ld of %ld", total, (long)N * meals_each);
        report("RESULT                  : DEADLOCK");
        /* The philosopher threads are blocked forever; exiting the process
         * is the only way out, which is exactly the point of the demo. */
        exit(EXIT_DEADLOCK);
    }

    for (int i = 0; i < N; i++)
        pthread_join(tid[i], NULL);
    report("total meals             : %ld of %ld", total, (long)N * meals_each);
    report("RESULT                  : NO DEADLOCK THIS RUN (it depends on timing)");

    for (int i = 0; i < N; i++)
        sem_destroy(&chopstick[i]);
    free(chopstick); free(holds_left); free(holds_right); free(meals);
    free(tid); free(ph);
    return EXIT_SUCCESS;
}

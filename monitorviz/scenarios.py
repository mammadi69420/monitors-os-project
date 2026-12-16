"""The three things the visualizer can play, written as simulated threads.

1. ``build_race``       - two threads add 1 to a counter (page 1)
2. ``build_bb_monitor`` - a bounded buffer inside a monitor (page 2)
3. ``build_dp_naive`` and ``build_dp_monitor`` - the dining philosophers
   without and with a monitor (page 3)

Each ``build_*`` function creates a :class:`Kernel`, starts some threads, runs
them and returns ``{"snaps": [...], "ready": [...], "over": bool, ...}``:

* ``snaps`` is the list of snapshots, one per step;
* ``ready`` names the threads that could run next;
* ``code``  (where present) is the pseudo-code shown beside the picture, as
  ``(tag, line)`` pairs.  A snapshot's ``code`` field names the tag(s) of the
  line that was just executed.

The thread bodies mirror the C code in ``src/``.
"""
from __future__ import annotations

from .kernel import Kernel, Monitor, Req, Semaphore

# ---------------------------------------------------------------------------
# 1. The lost update: two threads doing  count = count + 1
# ---------------------------------------------------------------------------

RACE_LINES = ["reg = count", "reg = reg + 1", "count = reg"]


def build_race(protected=False, script=()):
    """Threads T1 and T2 each add 1 to a shared counter, one instruction per
    click.  `script` names the threads the user clicked, in order.

    protected = False : the three instructions can interleave freely
    protected = True  : the counter lives in a monitor with one procedure
    """
    names = ["T1", "T2"]
    count = [0]
    reg: dict = {name: None for name in names}
    pc = {name: 0 for name in names}        # index of the next line of each thread
    lines = (["enter the monitor"] + RACE_LINES + ["leave the monitor"]
             if protected else list(RACE_LINES))

    k = Kernel("manual", script=script,
               view=lambda: {"count": count[0], "reg": dict(reg), "pc": dict(pc),
                             "expected": len(names), "protected": protected, "lines": lines})
    mon = Monitor(k, "Counter", []) if protected else None

    def finale():
        if count[0] == len(names):
            return f"Both threads are done and count = {count[0]}. Every update was kept."
        return (f"Both threads are done, but count = {count[0]} instead of {len(names)}: "
                f"one update was lost.")
    k.finale = finale

    def body(me):
        name = me.name

        def step():
            pc[name] += 1
        if mon:
            yield Req("enter", mon, then=step, code="enter",
                      text=f"{name} calls increment().")
        reg[name] = count[0]
        step()
        yield Req("act", code="load",
                  text=f"{name} copies count ({count[0]}) into its register.")
        reg[name] += 1
        step()
        yield Req("act", code="add",
                  text=f"{name} adds 1 in its register: reg = {reg[name]}.")
        count[0] = reg[name]
        step()
        yield Req("act", last=not mon, code="store",
                  text=f"{name} writes its register back: count = {count[0]}.")
        if mon:
            step()
            yield Req("exit", mon, last=True, code="exit")

    for i, name in enumerate(names):
        k.spawn(name, f"t{i + 1}", body)
    k.run()
    return k.outcome()


# ---------------------------------------------------------------------------
# 2. Bounded buffer inside a monitor (Mesa or Hoare signalling)
# ---------------------------------------------------------------------------

def bb_code(semantics: str) -> list[tuple]:
    loop = "while" if semantics == "mesa" else "if"
    return [
        (None, "monitor BoundedBuffer {"),
        (None, "  item buffer[N];   int count = 0;"),
        (None, "  condition not_full, not_empty;"),
        (None, ""),
        ("insert.enter", "  procedure insert(item) {"),
        ("insert.wait", f"    {loop} (count == N) not_full.wait();"),
        ("insert.put", "    buffer[in] = item;   count++;"),
        ("insert.signal", "    not_empty.signal();"),
        ("insert.exit", "  }"),
        (None, ""),
        ("remove.enter", "  procedure remove() {"),
        ("remove.wait", f"    {loop} (count == 0) not_empty.wait();"),
        ("remove.take", "    item = buffer[out];   count--;"),
        ("remove.signal", "    not_full.signal();"),
        ("remove.exit", "  }"),
        (None, "}"),
    ]


def build_bb_monitor(semantics="mesa", producers=2, consumers=2, items=2, capacity=2):
    """Producers and consumers share a bounded-buffer monitor.  The consumers
    start first, so they find the buffer empty and have to wait.  The threads
    take turns until every item has been produced and consumed."""
    buf: list[int] = []
    k = Kernel("rr", view=lambda: {"buffer": list(buf), "capacity": capacity})
    mon = Monitor(k, "BoundedBuffer", ["not_full", "not_empty"], semantics)
    total = producers * items
    next_item = iter(range(1, total + 1))
    claimed = [0]                       # removals that some consumer has taken on

    def producer(me):
        for _ in range(items):
            item = next(next_item)
            yield Req("act", doing=f"producing #{item}",
                      text=f"{me.name} produces item #{item}, outside the monitor.")
            yield Req("enter", mon, code="insert.enter", doing=f"insert(#{item})",
                      text=f"{me.name} calls insert(#{item}).")
            woken = False
            while len(buf) == capacity:
                why = (f"{me.name} has the monitor back and checks again: the buffer is "
                       f"full AGAIN, another producer got in first." if woken else
                       f"The buffer is full ({capacity}/{capacity}), so {me.name} cannot insert.")
                woken = True
                yield Req("wait", mon, cond="not_full", code="insert.wait", text=why)
            buf.append(item)
            back = f"{me.name} is inside again and there is room now. " if woken else ""
            yield Req("act", code="insert.put",
                      text=f"{back}{me.name} puts item #{item} into the buffer "
                           f"(count = {len(buf)}/{capacity}).")
            yield Req("signal", mon, cond="not_empty", code="insert.signal")
            yield Req("exit", mon, code="insert.exit", doing="")

    def consumer(me):
        while claimed[0] < total:
            claimed[0] += 1
            yield Req("enter", mon, code="remove.enter", doing="remove()",
                      text=f"{me.name} calls remove().")
            woken = False
            while len(buf) == 0:
                why = (f"{me.name} has the monitor back and checks again: the buffer is "
                       f"empty AGAIN, another consumer took the item first." if woken else
                       f"The buffer is empty (0/{capacity}), so {me.name} has nothing to take.")
                woken = True
                yield Req("wait", mon, cond="not_empty", code="remove.wait", text=why)
            item = buf.pop(0)
            back = f"{me.name} is inside again and an item is available. " if woken else ""
            yield Req("act", code="remove.take",
                      text=f"{back}{me.name} takes item #{item} out of the buffer "
                           f"(count = {len(buf)}/{capacity}).")
            yield Req("signal", mon, cond="not_full", code="remove.signal")
            yield Req("exit", mon, code="remove.exit", doing=f"consuming #{item}")
            yield Req("act", doing="",
                      text=f"{me.name} consumes item #{item} outside the monitor.")

    for i in range(consumers):
        k.spawn(f"C{i + 1}", "consumer", consumer)
    for i in range(producers):
        k.spawn(f"P{i + 1}", "producer", producer)
    k.run()
    return k.outcome(code=bb_code(semantics))


# ---------------------------------------------------------------------------
# 3a. Dining philosophers WITHOUT a monitor: one semaphore per chopstick
# ---------------------------------------------------------------------------

DP_NAIVE_CODE = [
    (None, "semaphore chopstick[N] = {1, 1, ..., 1};"),
    (None, ""),
    (None, "philosopher(i) {"),
    ("think", "  think();"),
    ("left", "  wait(chopstick[i]);          // left"),
    ("right", "  wait(chopstick[(i+1) % N]);  // right"),
    ("eat", "  eat();"),
    ("putr", "  signal(chopstick[(i+1) % N]);"),
    ("putl", "  signal(chopstick[i]);"),
    (None, "}"),
]


def build_dp_naive(script=(), n=5, meals=1):
    """One click runs a philosopher up to its next visible action: take the
    left chopstick, take the right one and eat, put both down."""
    state = ["T"] * n
    eaten = [0] * n
    want: list = [None] * n             # chopstick each philosopher is waiting for

    def view():
        holder = [int(s.holder.name[1:]) if s.holder else None for s in chop]
        return {"state": list(state), "meals": list(eaten), "holder": holder,
                "want": list(want), "n": n}

    k = Kernel("manual", view=view, script=script, stride=True)
    chop = [Semaphore(k, f"chopstick[{i}]", 1) for i in range(n)]

    def phil(i):
        def body(me):
            left, right = i, (i + 1) % n

            def got():
                want[i] = None
            for meal in range(meals):
                yield Req("act", code="think", doing="thinking",
                          text=f"P{i} is thinking.")
                state[i], want[i] = "H", left
                yield Req("P", chop[left], code="left", doing="wants left", then=got,
                          pause=True,
                          text=f"P{i} is hungry and reaches for its left chopstick (c{left}).")
                want[i] = right
                yield Req("P", chop[right], code="right", doing="wants right", then=got,
                          text=f"P{i} is holding c{left} and reaches for its right "
                               f"chopstick (c{right}).")
                state[i] = "E"
                eaten[i] += 1
                yield Req("act", code="eat", doing="eating", pause=True,
                          text=f"P{i} has both chopsticks (c{left} and c{right}) and eats.")
                yield Req("V", chop[right], code="putr",
                          text=f"P{i} has finished eating and puts down c{right}.")
                state[i] = "T"
                yield Req("V", chop[left], code="putl", doing="thinking",
                          pause=meal < meals - 1,
                          text=f"P{i} puts down c{left}.")
        return body

    for i in range(n):
        k.spawn(f"P{i}", "philosopher", phil(i))
    k.run()
    return k.outcome(code=DP_NAIVE_CODE)


# ---------------------------------------------------------------------------
# 3b. Dining philosophers WITH the monitor (OSC 10e, Section 7.1.3)
# ---------------------------------------------------------------------------

DP_MONITOR_CODE = [
    (None, "monitor DiningPhilosophers {"),
    (None, "  enum {THINKING, HUNGRY, EATING} state[N];"),
    (None, "  condition self[N];"),
    (None, ""),
    ("pickup.enter", "  procedure pickup(i) {"),
    ("pickup.hungry", "    state[i] = HUNGRY;"),
    ("pickup.test", "    test(i);"),
    ("pickup.wait", "    while (state[i] != EATING) self[i].wait();"),
    ("pickup.exit", "  }"),
    (None, ""),
    ("putdown.enter", "  procedure putdown(i) {"),
    ("putdown.think", "    state[i] = THINKING;"),
    ("putdown.test", "    test(left(i));   test(right(i));"),
    ("putdown.exit", "  }"),
    (None, ""),
    (None, "  procedure test(i) {"),
    ("test.if", "    if (state[left(i)]  != EATING && state[i] == HUNGRY &&"),
    ("test.if", "        state[right(i)] != EATING) {"),
    ("test.eat", "      state[i] = EATING;   self[i].signal();"),
    (None, "    }"),
    (None, "  }"),
    (None, "}"),
]


def build_dp_monitor(script=(), n=5, meals=1):
    """One click runs a philosopher through one whole monitor call: pickup
    (until it eats or has to wait) or putdown."""
    state = ["T"] * n
    eaten = [0] * n

    def view():
        holder: list = [None] * n       # the monitor has no chopstick variables;
        for i in range(n):              # this is derived only to draw the table
            if state[i] == "E":
                holder[i] = holder[(i + 1) % n] = i
        return {"state": list(state), "meals": list(eaten), "holder": holder,
                "want": [None] * n, "n": n}

    k = Kernel("manual", view=view, script=script, stride=True)
    mon = Monitor(k, "DiningPhilosophers", [f"self[{i}]" for i in range(n)])

    def can_eat(j):
        return (state[j] == "H" and state[(j - 1) % n] != "E"
                and state[(j + 1) % n] != "E")

    def phil(i):
        def body(me):
            left, right = (i - 1) % n, (i + 1) % n
            neighbours = list(dict.fromkeys((left, right)))     # one entry if N = 2
            for meal in range(meals):
                yield Req("act", code="think", doing="thinking",
                          text=f"P{i} is thinking.")
                yield Req("enter", mon, code="pickup.enter", doing=f"pickup({i})",
                          text=f"P{i} is hungry and calls pickup({i}).")
                state[i] = "H"
                yield Req("act", code="pickup.hungry",
                          text=f"Inside the monitor, P{i} sets state[{i}] = HUNGRY.")
                if can_eat(i):
                    state[i] = "E"
                    eaten[i] += 1
                    yield Req("act", code="pickup.test|test.if|test.eat",
                              text=f"test({i}): neither neighbour is eating, so "
                                   f"state[{i}] = EATING. P{i} gets BOTH chopsticks in one "
                                   f"indivisible step.")
                else:
                    busy = [f"P{j}" for j in neighbours if state[j] == "E"]
                    yield Req("act", code="pickup.test|test.if",
                              text=f"test({i}): {' and '.join(busy)} "
                                   f"{'is' if len(busy) == 1 else 'are'} eating, so P{i} "
                                   f"may not eat yet. It picks up NO chopstick.")
                while state[i] != "E":
                    yield Req("wait", mon, cond=f"self[{i}]", code="pickup.wait",
                              text=f"P{i} cannot eat yet.")
                yield Req("exit", mon, code="pickup.exit", doing="eating",
                          text=f"pickup({i}) returns, so P{i} starts eating.")
                yield Req("act", code="eat", doing="eating", pause=True,
                          text=f"P{i} is eating, outside the monitor.")
                yield Req("enter", mon, code="putdown.enter", doing=f"putdown({i})",
                          text=f"P{i} has finished eating and calls putdown({i}).")
                state[i] = "T"
                yield Req("act", code="putdown.think",
                          text=f"P{i} sets state[{i}] = THINKING. Both chopsticks are free again.")
                for j in neighbours:
                    if can_eat(j):
                        state[j] = "E"
                        eaten[j] += 1
                        yield Req("signal", mon, cond=f"self[{j}]",
                                  code="putdown.test|test.if|test.eat",
                                  text=f"test({j}): P{j} is hungry and neither of its "
                                       f"neighbours is eating, so state[{j}] = EATING.")
                    else:
                        why = ("is not hungry" if state[j] != "H"
                               else "is hungry, but its other neighbour is still eating")
                        yield Req("act", code="putdown.test|test.if",
                                  text=f"test({j}): P{j} {why}, so nothing changes.")
                yield Req("exit", mon, code="putdown.exit", doing="thinking",
                          pause=meal < meals - 1)
        return body

    for i in range(n):
        k.spawn(f"P{i}", "philosopher", phil(i))
    k.run()
    return k.outcome(code=DP_MONITOR_CODE)

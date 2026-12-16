"""A tiny "operating system" used by the visualizer.

Real threads cannot be paused and looked at one step at a time, so pages 1
to 3 run this small simulator instead.  (The real, concurrent implementation
is the C code in ``src/``; page 4 runs that.)

How it works
------------
* Every simulated thread is a Python generator.  Whenever the thread wants
  to do something the scheduler can see - enter a monitor, wait on a
  condition, do wait/signal on a semaphore - it ``yield``s a :class:`Req`.
* :meth:`Kernel.step` picks one ready thread, lets it run up to its next
  request, carries the request out and stores a snapshot of the whole
  system.  A page simply draws one snapshot.
* Two synchronisation objects are provided:
    - :class:`Monitor`   - entry queue, condition queues and (for the Hoare
      rule) a queue for signallers;
    - :class:`Semaphore` - a counting semaphore with a FIFO queue.
* Who runs next is decided in one of two ways:
    - ``policy="rr"``     - the threads take turns until all are finished;
    - ``policy="manual"`` - only the threads named in ``script`` run, in that
      order.  The pages build the script from the user's clicks.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Callable, Optional


@dataclass
class Req:
    """One request a simulated thread hands to the kernel."""
    kind: str                       # act | enter | exit | wait | signal | P | V
    target: object = None           # the Monitor or Semaphore involved
    cond: Optional[str] = None      # condition name for wait / signal
    text: Optional[str] = None      # sentence shown to the user
    code: Optional[str] = None      # tag of the pseudo-code line to highlight
    doing: Optional[str] = None     # short label of what the thread is doing
    pause: bool = False             # with stride: stop here and wait for the next click
    last: bool = False              # the thread has nothing to do after this request
    then: Optional[Callable] = None  # called once the request has completed


@dataclass
class SimThread:
    name: str
    role: str
    status: str = "ready"           # ready | blocked | done
    where: str = "outside"          # outside | entry | inside | cond:x | urgent | sem:x | done
    doing: str = ""
    gen: object = None
    on_resume: Optional[Callable] = None


class Semaphore:
    """Counting semaphore.  P = wait, V = signal."""

    def __init__(self, kernel: "Kernel", name: str, value: int):
        self.kernel, self.name, self.value = kernel, name, value
        self.queue: list[SimThread] = []
        self.holder: Optional[SimThread] = None     # last thread that got through P
        kernel.sems.append(self)

    def P(self, t: SimThread):
        if self.value > 0:
            self.value -= 1
            self.holder = t
            return True, (f"{t.name} does wait({self.name}): the value was "
                          f"{self.value + 1}, so it becomes {self.value} and {t.name} carries on.")
        self.queue.append(t)
        t.status, t.where = "blocked", f"sem:{self.name}"
        return False, (f"{t.name} does wait({self.name}): the value is 0, "
                       f"so {t.name} blocks in the queue of {self.name}.")

    def V(self, t: SimThread):
        if self.queue:
            w = self.queue.pop(0)
            self.holder = w
            self.kernel.wake(w)
            return True, (f"{t.name} does signal({self.name}): {w.name} was "
                          f"blocked there and is woken up.")
        self.value += 1
        self.holder = None
        return True, (f"{t.name} does signal({self.name}): nobody is waiting, "
                      f"so the value becomes {self.value}.")


class Monitor:
    """A monitor with condition variables.

    semantics = "mesa"  : signal-and-continue (what pthreads and Java do)
    semantics = "hoare" : signal-and-wait     (the textbook's default)
    """

    def __init__(self, kernel: "Kernel", name: str, conds: list[str], semantics: str = "mesa"):
        self.kernel, self.name, self.semantics = kernel, name, semantics
        self.owner: Optional[SimThread] = None
        self.entry: list[SimThread] = []
        self.urgent: list[SimThread] = []           # signallers (Hoare only)
        self.conds: dict[str, list[SimThread]] = {c: [] for c in conds}
        kernel.monitors.append(self)

    # -- internal: pass the monitor on to whoever is next ------------------
    def _handoff(self) -> str:
        if self.urgent:
            nxt = self.urgent.pop()
            how = "resumes from the signaller queue"
        elif self.entry:
            nxt = self.entry.pop(0)
            how = "comes in from the entry queue"
        else:
            self.owner = None
            return "The monitor is now free."
        self.owner = nxt
        nxt.where = "inside"
        self.kernel.wake(nxt)
        return f"{nxt.name} {how} and is now the thread inside the monitor."

    # -- the four operations ----------------------------------------------
    def enter(self, t: SimThread):
        if self.owner is None:
            self.owner, t.where = t, "inside"
            return True, f"{t.name} finds the monitor free and enters."
        self.entry.append(t)
        t.status, t.where = "blocked", "entry"
        return False, (f"{t.name} wants to enter, but {self.owner.name} is inside. "
                       f"{t.name} waits in the entry queue.")

    def exit(self, t: SimThread):
        t.where = "outside"
        return True, f"{t.name} leaves the monitor. " + self._handoff()

    def wait(self, t: SimThread, cond: str):
        self.conds[cond].append(t)
        t.status, t.where = "blocked", f"cond:{cond}"
        return False, (f"{t.name} calls {cond}.wait(): it gives up the monitor and "
                       f"sleeps in the {cond} queue. " + self._handoff())

    def signal(self, t: SimThread, cond: str):
        q = self.conds[cond]
        if not q:
            return True, (f"{t.name} calls {cond}.signal(), but nobody is waiting on "
                          f"{cond}, so nothing happens.")
        w = q.pop(0)
        if self.semantics == "hoare":
            self.urgent.append(t)
            t.status, t.where = "blocked", "urgent"
            self.owner, w.where = w, "inside"
            self.kernel.wake(w)
            return False, (f"{t.name} calls {cond}.signal(). Hoare rule (signal-and-wait): "
                           f"{w.name} wakes up and takes over the monitor at once, while "
                           f"{t.name} steps aside into the signaller queue.")
        self.entry.append(w)
        w.where = "entry"                       # still blocked: must re-enter
        return True, (f"{t.name} calls {cond}.signal(). Mesa rule (signal-and-continue): "
                      f"{w.name} is moved to the entry queue and has to get the monitor "
                      f"again later; {t.name} keeps running.")


class Kernel:
    """Scheduler + snapshot recorder."""

    def __init__(self, policy: str = "rr", view: Optional[Callable] = None,
                 script: tuple = (), stride: bool = False):
        self.policy = policy                # "rr" (take turns) or "manual" (follow the script)
        self.view = view                    # returns scenario data for snapshots
        self.script = list(script)          # manual: names of the threads to run, in order
        # With `stride`, a chosen thread keeps running until it blocks, finishes
        # or reaches a request marked `pause`, so one click is one whole action.
        self.stride = stride
        self.finale: Optional[Callable] = None   # sentence for the last snapshot
        self._pos = 0                       # how much of the script has been used
        self.threads: list[SimThread] = []
        self.monitors: list[Monitor] = []
        self.sems: list[Semaphore] = []
        self.snaps: list[dict] = []
        self._last = -1                     # index of the thread that ran last
        self._keep: Optional[SimThread] = None   # thread that goes on without a new choice

    # -- set-up -------------------------------------------------------------
    def spawn(self, name: str, role: str, body: Callable) -> SimThread:
        t = SimThread(name=name, role=role)
        t.gen = body(t)
        self.threads.append(t)
        return t

    def wake(self, t: SimThread) -> None:
        t.status = "ready"
        cb, t.on_resume = t.on_resume, None
        if cb:
            cb()

    # -- running ------------------------------------------------------------
    def _kept(self) -> bool:
        return self._keep is not None and self._keep.status == "ready"

    def _script_next(self) -> bool:
        """Move to the next scripted thread that can run now.  Names of threads
        that are blocked or finished are skipped."""
        ready = {t.name for t in self.threads if t.status == "ready"}
        while self._pos < len(self.script):
            if self.script[self._pos] in ready:
                return True
            self._pos += 1
        return False

    def _pick(self, ready: list[SimThread]) -> SimThread:
        if self._kept():
            return self._keep
        if self._script_next():
            name = self.script[self._pos]
            self._pos += 1
            return next(x for x in ready if x.name == name)
        n = len(self.threads)               # take turns: next ready thread after the last one
        for k in range(1, n + 1):
            cand = self.threads[(self._last + k) % n]
            if cand.status == "ready":
                return cand
        return ready[0]

    def step(self) -> bool:
        """Run one request.  Returns False when nothing can run any more."""
        ready = [t for t in self.threads if t.status == "ready"]
        if not ready:
            if all(t.status == "done" for t in self.threads):
                self.record(None, "finished", self.finale() if self.finale else
                            "All threads have finished. Nothing was lost, nothing is stuck.")
            else:
                stuck = ", ".join(t.name for t in self.threads if t.status == "blocked")
                self.record(None, "deadlock",
                            f"DEADLOCK. No thread can run: {stuck} are all blocked, each "
                            f"waiting for something only another blocked thread can release.")
            return False

        t = self._pick(ready)
        self._keep = None
        self._last = self.threads.index(t)
        try:
            req: Req = next(t.gen)
        except StopIteration:
            t.status, t.where, t.doing = "done", "done", "finished"
            self.record(t, "done", f"{t.name} has finished all its work.")
            return True

        if req.doing is not None:
            t.doing = req.doing
        if req.kind == "act":
            done, text = True, ""
        elif req.kind == "enter":
            done, text = req.target.enter(t)
        elif req.kind == "exit":
            done, text = req.target.exit(t)
        elif req.kind == "wait":
            done, text = req.target.wait(t, req.cond)
        elif req.kind == "signal":
            done, text = req.target.signal(t, req.cond)
        elif req.kind == "P":
            done, text = req.target.P(t)
        elif req.kind == "V":
            done, text = req.target.V(t)
        else:
            raise ValueError(f"unknown request kind {req.kind!r}")

        if done:
            if req.then:
                req.then()
        else:
            t.on_resume = req.then          # runs when the thread is woken

        if done and req.last and self.policy == "manual":
            # do not make the user click once more just to see the thread end
            t.status, t.where, t.doing = "done", "done", "finished"
            text = f"{text} {t.name} has finished.".strip()

        full = " ".join(s for s in (req.text, text) if s)
        kind = req.kind if done or req.kind in ("wait", "signal") else "block"
        self.record(t, kind, full, req.code)
        if self.stride and done and not req.pause:
            self._keep = t
        return True

    def run(self, max_steps: int = 600) -> list[dict]:
        manual = self.policy == "manual"
        self.record(None, "start",
                    "Initial state. Click a thread to run its next step." if manual
                    else "Initial state. Press Next to run the first step.")
        while len(self.snaps) < max_steps:
            if manual and not self._kept():
                # With stride, nobody stops inside a monitor of their own accord,
                # so a runnable thread that owns one has just been handed it:
                # let it go on to its next stopping place by itself.
                handed = next((m.owner for m in self.monitors if self.stride
                               and m.owner is not None and m.owner.status == "ready"), None)
                if handed is not None:
                    self._keep = handed
                elif not self._script_next() and any(t.status == "ready" for t in self.threads):
                    break                   # the user decides who runs next
            if not self.step():
                break
        return self.snaps

    def outcome(self, **extra) -> dict:
        """What a scenario returns to the pages."""
        return {"snaps": self.snaps,
                "ready": [t.name for t in self.threads if t.status == "ready"],
                "over": self.snaps[-1]["kind"] in ("finished", "deadlock"), **extra}

    # -- snapshots ------------------------------------------------------------
    def record(self, t: Optional[SimThread], kind: str, text: str, code: Optional[str] = None) -> None:
        names = lambda q: [x.name for x in q]
        self.snaps.append({
            "step": len(self.snaps),
            "actor": t.name if t else None,
            "kind": kind,
            "text": text,
            "code": code,
            "threads": [
                {"name": x.name, "role": x.role, "status": x.status, "where": x.where,
                 "doing": x.doing}
                for x in self.threads
            ],
            "monitors": {
                m.name: {"owner": m.owner.name if m.owner else None,
                         "entry": names(m.entry), "urgent": names(m.urgent),
                         "conds": {c: names(q) for c, q in m.conds.items()},
                         "semantics": m.semantics}
                for m in self.monitors
            },
            "sems": {
                s.name: {"value": s.value, "queue": names(s.queue),
                         "holder": s.holder.name if s.holder else None}
                for s in self.sems
            },
            "data": copy.deepcopy(self.view()) if self.view else {},
        })

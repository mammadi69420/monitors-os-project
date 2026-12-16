"""Build docs/Topic05_Study_Guide.docx and Topic05_Study_Guide.pdf.

    python docs/builders/build_guide.py

A tutorial for the two group members: the ideas, the C code file by file, the
visualizer, the results, the demo and the questions to expect.  It is not one
of the graded documents.

Code boxes are cut out of the real source files by line number, and every cut
is checked against the text its first line must contain, so a box can never
show code that is not in the project.  Numbers come from docs/results.json.
"""
import json
import re
import tempfile
from pathlib import Path

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from PIL import Image, ImageChops

import docx_kit as k

DOCS = Path(__file__).resolve().parent.parent
ROOT = DOCS.parent
FIG = DOCS / "figures"
SHOT = DOCS / "screenshots"
OUT = DOCS / "Topic05_Study_Guide.docx"
TMP = Path(tempfile.mkdtemp(prefix="topic05_guide_"))
TAB = chr(9)
R = json.loads((DOCS / "results.json").read_text(encoding="utf-8"))

doc = k.new_document("Monitors (Topic 05): Study Guide",
                     "Muhammad Abdul Rehman Nosherwani, Aiman Aslam")
k.page_numbers(doc, "Monitors: study guide  |  Group 17")


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def lines_of(path):
    return (ROOT / path).read_text(encoding="utf-8").splitlines()


def count(path):
    return len(lines_of(path))


def cut(path, first, last, has, dedent=0):
    """Lines first..last of a source file, with their line numbers."""
    chunk = lines_of(path)[first - 1:last]
    assert has in chunk[0], f"{path}:{first} is {chunk[0]!r}, expected {has!r}"
    out = []
    for n, line in enumerate(chunk, start=first):
        line = line.replace("\t", "    ")
        if line[:dedent].strip() == "":
            line = line[dedent:]
        out.append(f"{n:>3}  {line}".rstrip())
    return "\n".join(out)


def listing(title, text, size=8.6):
    """A code box with a small label above it."""
    p = k.para(doc, title, size=9.5, colour=k.GREY, after=0, keep=True)
    p.paragraph_format.space_before = Pt(4)
    return k.code(doc, text, size=size)


def source(path, first, last, has, dedent=0, size=8.6, what=None):
    where = f"`{path}`, lines {first} to {last}" if last > first else f"`{path}`, line {first}"
    return listing(where + (f": {what}" if what else ""), cut(path, first, last, has, dedent), size)


def part(tag, title, text):
    h = doc.add_heading(f"{tag}:  {title}", level=1)
    h.paragraph_format.page_break_before = True
    h.paragraph_format.space_after = Pt(0)
    for r in h.runs:
        r.font.size = Pt(24)
    k.rule(doc)
    k.para(doc, text, size=11.5, colour=k.GREY, after=10)


def sec(title):
    h = doc.add_heading(title, level=2)
    h.paragraph_format.space_before = Pt(15)
    h.paragraph_format.space_after = Pt(4)
    for r in h.runs:
        r.font.size = Pt(14)
    return h


def sub(title):
    p = k.para(doc, f"**{title}**", size=11.5, colour=k.NAVY, after=3, keep=True)
    p.paragraph_format.space_before = Pt(8)
    return p


def box(label, text, fill="EAF2FD", bar="257DE0"):
    """A shaded note with a coloured bar on the left."""
    p = doc.add_paragraph()
    ppr = p._p.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    left = OxmlElement("w:left")
    for attr, val in (("w:val", "single"), ("w:sz", "24"), ("w:space", "7"), ("w:color", bar)):
        left.set(qn(attr), val)
    pbdr.append(left)
    ppr.append(pbdr)
    k._shade(ppr, fill)
    p.paragraph_format.left_indent = Cm(0.35)
    p.paragraph_format.right_indent = Cm(0.2)
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(10)
    p.paragraph_format.keep_together = True
    k.add_inline(p, f"**{label}**  {text}", size=10.5)
    return p


def remember(text):
    return box("Remember.", text)


def try_it(text):
    return box("Try it.", text, fill="FFF6E5", bar="E08A00")


def steps(items):
    """A numbered list that starts at 1 every time."""
    for i, item in enumerate(items, start=1):
        p = k.para(doc, f"{i}.{TAB}{item}", after=2)
        p.paragraph_format.left_indent = Cm(0.95)
        p.paragraph_format.first_line_indent = Cm(-0.6)
        p.paragraph_format.tab_stops.add_tab_stop(Cm(0.95))
    doc.paragraphs[-1].paragraph_format.space_after = Pt(6)


def qa(question, answer):
    p = k.para(doc, f"**{question}**", size=11, colour=k.NAVY, after=1, keep=True)
    p.paragraph_format.space_before = Pt(7)
    k.para(doc, answer, after=3)


def shot(name, left=640, right=40, keep=1.0):
    """An app screenshot without the sidebar and without the empty space below.
    keep < 1 keeps only that share of the height, from the top."""
    im = Image.open(SHOT / name).convert("RGB")
    im = im.crop((left, 0, im.width - right, int(im.height * keep)))
    bg = Image.new("RGB", im.size, im.getpixel((6, im.height - 6)))
    mask = ImageChops.difference(im, bg).convert("L").point(lambda v: 255 if v > 14 else 0)
    bottom = min(im.height, mask.getbbox()[3] + (36 if keep == 1.0 else 0))
    out = TMP / name
    im.crop((0, 0, im.width, bottom)).save(out)
    return out


def contents():
    """A table of contents that Word fills in when the PDF is made."""
    p = doc.add_paragraph()
    for kind, text in (("begin", None), (None, 'TOC \\o "1-2" \\h \\z \\u'), ("separate", None)):
        r = p.add_run()
        if kind:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), kind)
        else:
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = text
        r._element.append(el)
    p.add_run("The contents are filled in when the PDF is built.")
    r = p.add_run()
    el = OxmlElement("w:fldChar")
    el.set(qn("w:fldCharType"), "end")
    r._element.append(el)


def to_pdf(docx_path, pdf_path):
    import win32com.client
    word = win32com.client.DispatchEx("Word.Application")
    word.Visible = False
    try:
        d = word.Documents.Open(str(docx_path))
        for i in range(1, d.TablesOfContents.Count + 1):
            d.TablesOfContents(i).Update()
        d.Fields.Update()
        d.Save()
        d.ExportAsFixedFormat(OutputFileName=str(pdf_path), ExportFormat=17, CreateBookmarks=1)
        pages = d.ComputeStatistics(2)
        d.Close(False)
        print(f"{pdf_path.name}: {pages} pages")
    finally:
        word.Quit()


def n(v):
    return f"{int(v + 0.5):,}"


def bb(prog, cap, key):
    return next(r[key] for r in R["bounded_buffer"] if r["program"] == prog and r["capacity"] == cap)


CAPS = sorted({r["capacity"] for r in R["bounded_buffer"]})
C_FILES = ["src/monitor.h", "src/monitor_pthread.c", "src/monitor_sem.c", "src/bounded_buffer.c",
           "src/dining_monitor.c", "src/dining_deadlock.c", "src/util.h", "src/util.c"]
C_LINES = sum(count(f) for f in C_FILES)
PY_FILES = ["app.py"] + sorted(str(p.relative_to(ROOT)).replace("\\", "/")
                               for p in (ROOT / "monitorviz").rglob("*.py"))
PY_LINES = sum(count(f) for f in PY_FILES)
TESTS = R["tests"]
assert TESTS["passed"] == TESTS["total"] == 31

# ---------------------------------------------------------------------------
# cover and contents
# ---------------------------------------------------------------------------
k.cover(
    doc,
    kicker="CS-330 OPERATING SYSTEMS  |  SEMESTER PROJECT  |  STUDY GUIDE",
    title="Monitors",
    subtitle="Our own project explained step by step: the ideas, the C code, "
             "the visualizer, the results and the demo",
    topic_line="Topic 05  |  Group 17",
    members=[["Muhammad Abdul Rehman Nosherwani", "526615"],
             ["Aiman Aslam", "529792"]],
    facts=[("What this is", "a tutorial for the two of us, to prepare for the presentation "
                            "and the questions after it. It is not a document to hand in."),
           ("Goes with", "`Topic05_Report.pdf`, `Topic05_Slides.pptx` and `Topic05_Code.zip`")],
    date_text="December 2026",
)

p = k.para(doc, "**Contents**", size=15, colour=k.NAVY, after=6)
contents()

sec("How to use this guide")
k.bullets(doc, [
    "**Part A** has the ideas, with pictures and no code. Read it first.",
    "**Part B** goes through the C code file by file. Keep the files open while you read. Every "
    "code box says which file and which lines it shows, and the numbers at the left are the real "
    "line numbers.",
    "**Part C** explains the visualizer. Open the app and click along.",
    "**Part D** has the results, the demo click by click, and questions you may be asked.",
    "Sections end with a blue box marked **Remember**. If you can say every blue box in your own "
    "words, you are ready. Orange boxes marked **Try it** tell you what to click in the app to "
    "see the idea happen.",
])

sec("The whole project in one minute")
k.para(doc, "This is the answer to *what did you build?* Learn the idea, not the words.")
box("In short.",
    "A monitor is a room that only one thread can be in at a time. The shared data is kept in "
    "the room, so two threads can never change it together. If a thread in the room cannot "
    "continue, it waits on a condition variable: it leaves the room, sleeps, and comes back "
    "when another thread signals it. We built this room in C in two ways: once with a pthread "
    "mutex and condition variables, and once with nothing but semaphores. On top of it we wrote "
    "two classic problems, the bounded buffer and the dining philosophers. Each is written once "
    "and linked with both monitors. A fifth program runs the dining philosophers without a "
    f"monitor, and it deadlocks. All {TESTS['total']} tests pass. As an extension we made a "
    "visualizer that shows every step.", fill="F3F5F8", bar="1B2A41")
k.table_caption(doc, "What the topic asks for, and where it is in our project.")
k.table(doc, ["The topic asks for", "Our file", "Programs built from it"], [
    ["A monitor with condition variables", "`src/monitor_pthread.c`", "`bb_cv`, `dp_cv`"],
    ["A monitor implemented using semaphores", "`src/monitor_sem.c`", "`bb_sem`, `dp_sem`"],
    ["A dining-philosophers monitor", "`src/dining_monitor.c`", "`dp_cv`, `dp_sem`"],
    ["Ours: a second problem, to test both monitors", "`src/bounded_buffer.c`",
     "`bb_cv`, `bb_sem`"],
    ["Ours: the same philosophers with no monitor", "`src/dining_deadlock.c`", "`dp_deadlock`"],
    ["Ours: the extension, a visualizer", "`app.py`, `monitorviz/`", "`streamlit run app.py`"],
], [6.6, 4.6, 4.7])

# ===========================================================================
part("Part A", "The ideas",
     "Seven ideas, each with one picture. Everything in Parts B and C is one of these ideas "
     "written down in code.")

sec("A1  The problem: two threads, one counter")
k.para(doc, "Two threads run the same line: `count = count + 1`. It looks like one step. For "
            "the processor it is three:")
k.code(doc, """
reg = count          read the shared value into a private register
reg = reg + 1        add one, privately
count = reg          write the result back""", size=9.5)
k.para(doc, "The operating system can switch from one thread to the other between any two of "
            "these steps. Figure 1 shows the bad case. Both threads read 5. Both add one. Both "
            "write 6. Two additions happened, but the counter went up by only one. One update "
            "is **lost**.")
k.figure(doc, FIG / "diagram_race.png",
         "Figure 1: A lost update. Time runs from left to right.", width_cm=14.5)
k.para(doc, "Three words go with this picture:")
k.bullets(doc, [
    "**Race condition:** the result depends on the order in which the threads happen to run.",
    "**Critical section:** the lines of code that touch shared data. Here: the three steps.",
    "**Mutual exclusion:** only one thread at a time is allowed in its critical section. This "
    "is the cure.",
])
k.para(doc, "Why does an operating system care? Almost everything inside a kernel is shared "
            "between threads: the ready queue, buffers, the table of open files, the lists of "
            "free memory. A lost update there corrupts the whole system. And the bug hides: "
            "most orders of execution are fine and only some go wrong, so a test can pass "
            "while the bug is still there.")
try_it("Page 1 of the app. Click T1, T2, T1, T2, T1, T2. Both threads read 0 and both write 1, "
       "so the counter ends at 1 instead of 2.")
remember("A race condition is a wrong result that appears only for some orders of execution. "
         "The cure is mutual exclusion: one thread at a time.")

sec("A2  Semaphores, and why they are not enough")
k.para(doc, "A **semaphore** is an integer with a queue of sleeping threads. It has two "
            "operations. Each one is atomic, which means it cannot be interrupted half-way.")
k.table(doc, ["Operation", "Other names", "What it does"], [
    ["`wait(S)`", "P, down, `sem_wait`",
     "If the value is above 0: subtract 1 and carry on. If the value is 0: sleep in the queue "
     "of S."],
    ["`signal(S)`", "V, up, `sem_post`",
     "If a thread sleeps in the queue of S: wake one. Otherwise: add 1 to the value."],
], [2.6, 3.6, 9.7])
k.para(doc, "A semaphore that starts at 1 gives mutual exclusion:")
k.code(doc, """
wait(mutex);            the value goes 1 -> 0 and I am in; the others sleep here
    ... critical section ...
signal(mutex);          wake one sleeper, or put the value back to 1""", size=9.5)
k.para(doc, "This works. But all the discipline is left to the programmer, and the compiler "
            "checks none of it:")
k.bullets(doc, [
    "Forget the `signal` and the value stays 0: every other thread sleeps forever.",
    "Call `wait` twice and the thread blocks on itself.",
    "Write `signal` first and `wait` second and there is no protection at all.",
    "Touch the shared data without calling `wait`, and nothing stops you.",
])
k.para(doc, "A monitor takes these decisions away from the programmer.")
box("Careful with the word signal.",
    "A semaphore has a signal, and a condition variable (section A4) also has a signal. They "
    "are two different operations. To keep them apart, our C code calls the semaphore "
    "operations `P()` and `V()`.", fill="F3F5F8", bar="555F6B")
remember("A semaphore is a counter you can sleep on. It solves the problem, but one misplaced "
         "call breaks it and nothing warns you.")

sec("A3  A monitor: a room with one door")
k.para(doc, "A **monitor** puts three things into one unit:")
steps([
    "the **shared data**, which is private to the monitor;",
    "the **procedures** that work on the data. They are the only code allowed to touch it;",
    "a rule: **only one thread is active inside at a time.** A thread that arrives while "
    "another one is inside waits in the **entry queue**.",
])
k.figure(doc, FIG / "monitor_anatomy.png",
         "Figure 2: A monitor, drawn by our visualizer. P1 is inside. P2 and C1 wait in the "
         "entry queue. C2 is asleep on the condition `not_empty`.", width_cm=14.8)
k.para(doc, "Think of a room with one door. The data is in the room. To touch the data you "
            "must go in, and only one person fits. Mutual exclusion is no longer something the "
            "programmer has to remember. It comes with the room.")
k.para(doc, "Some languages have monitors built in. In Java every object is one, and the word "
            "`synchronized` is the door. C has no such thing. So in our code every monitor "
            "procedure starts with `monitor_enter(m)` and ends with `monitor_exit(m)`, written "
            "by hand. That is the price of using C, and it is one of the limitations we state.")
remember("Monitor = shared data + the procedures that use it + one thread inside at a time.")

sec("A4  Condition variables: waiting inside the room")
k.para(doc, "Mutual exclusion alone is not enough. Sometimes a thread gets into the monitor "
            "and finds that it cannot do its work. Example: a consumer enters to take an item, "
            "and the buffer is empty.")
k.para(doc, "It cannot stay inside and keep checking. It holds the monitor, so no producer "
            "could ever get in to add an item. It has to **step out and sleep**. That is what "
            "a **condition variable** is for.")
k.table(doc, ["Operation", "What it does"], [
    ["`x.wait()`", "The caller gives up the monitor and goes to sleep in the queue of x. Both "
                   "happen together, as one step."],
    ["`x.signal()`", "Wakes one thread that sleeps on x. If nobody sleeps on x, nothing happens "
                     "at all."],
], [2.8, 13.1])
k.para(doc, "A condition variable is named after what its sleepers are waiting for. Our "
            "bounded buffer has two: `not_full` (producers sleep here while the buffer is "
            "full) and `not_empty` (consumers sleep here while it is empty). In Figure 2, C2 "
            "sleeps on `not_empty`.")
k.table_caption(doc, "A condition variable is not a semaphore.")
k.table(doc, ["", "Semaphore", "Condition variable"], [
    ["Has a value", "yes, a counter", "no, only a queue of sleepers"],
    ["wait", "sleeps only when the value is 0", "always sleeps"],
    ["signal when nobody is waiting", "is remembered: the value goes up by 1",
     "is lost: nothing happens"],
    ["Where it can be used", "anywhere", "only inside its own monitor"],
], [4.6, 5.6, 5.7])
remember("wait = leave the monitor and sleep, in one step. signal = wake one sleeper, and it is "
         "forgotten if nobody is sleeping.")

sec("A5  After signal(), who runs? Hoare and Mesa")
k.para(doc, "When a thread inside the monitor calls signal, a sleeper wakes up. Now two "
            "threads want to be inside: the signaller and the thread it woke. Only one may be. "
            "There are two ways to decide, named after C. A. R. Hoare and after the Mesa "
            "language.")
k.figure(doc, FIG / "diagram_hoare_mesa.png",
         "Figure 3: The same signal under the two rules. P1 signals `not_empty`, on which C1 "
         "sleeps.", width_cm=15.2)
k.table(doc, ["", "Hoare: signal-and-wait", "Mesa: signal-and-continue"], [
    ["Who runs right after the signal", "the woken thread", "the signaller"],
    ["What the other one does", "the signaller waits until the woken thread leaves",
     "the woken thread joins the entry queue"],
    ["Is the condition still true when the woken thread runs?", "yes, always",
     "maybe not: another thread may get in first"],
    ["So the wait is written with", "`if` is enough", "`while`: test again after waking"],
    ["In our project", "`monitor_sem.c`", "`monitor_pthread.c`"],
    ["In real systems", "rare", "pthreads, Java, Windows"],
], [5.1, 5.2, 5.6])
k.para(doc, "A thread that wakes up and finds its condition false again has to wait a second "
            "time. Our programs count this and call it a **re-check**. Under Hoare it can "
            "never happen. Under Mesa it happens all the time: thousands of times in our "
            "stress runs. Every one of them would be a bug if the code said `if` instead of "
            "`while`.")
k.para(doc, "Our two demo programs always use `while`. It is required for Mesa and harmless "
            "for Hoare, so the same source file works on both monitors.")
try_it("Page 2 of the app. Press Next ten times: P1 signals. Press Next once more. With the "
       "Mesa rule C1 is still waiting and P2 gets in first. Choose Hoare rule and do the same: "
       "now C1 runs at once and P1 steps aside.")
remember("Hoare: the woken thread runs at once, so its condition is guaranteed. Mesa: the "
         "signaller carries on, so the woken thread must test again in a while loop. Real "
         "systems use Mesa.")

sec("A6  Deadlock and the dining philosophers")
k.para(doc, "A **deadlock** is a group of threads in which each one waits for something that "
            "only another thread of the group can release. Nobody can move, forever. A "
            "deadlock needs four conditions at the same time. Take any one away and it cannot "
            "happen.")
k.table(doc, ["Condition", "Meaning", "At the dinner table"], [
    ["Mutual exclusion", "a resource is used by one thread at a time",
     "a chopstick is held by one philosopher"],
    ["Hold and wait", "a thread keeps what it has while it waits for more",
     "hold the left chopstick, wait for the right one"],
    ["No preemption", "nothing can be taken away by force",
     "nobody can grab a chopstick from a neighbour"],
    ["Circular wait", "the waiting forms a circle",
     "P0 waits for P1, P1 for P2, and so on, P4 for P0"],
], [3.3, 6.2, 6.4], keep_together=True)
k.para(doc, "The **dining philosophers**: five philosophers sit round a table, with one "
            "chopstick between each pair. A philosopher thinks, gets hungry, eats and thinks "
            "again. To eat, a philosopher needs both chopsticks beside them.")
k.figure(doc, FIG / "side_by_side_tables.png",
         "Figure 4: Left, one semaphore per chopstick: every philosopher holds one chopstick "
         "and waits for the next. Right, the monitor: P1 and P4 eat, and P3 is hungry but "
         "holds nothing.", width_cm=15.6)
k.para(doc, "**Without a monitor** each chopstick is a semaphore. A philosopher takes the left "
            "one, then the right one. If all five take their left chopstick at the same "
            "moment, each holds one and waits for the next. All four conditions hold. That is "
            "the left picture.")
k.para(doc, "**With the monitor** a philosopher does not pick up chopsticks one by one. It "
            "asks the monitor: may I eat? The monitor says yes only if neither neighbour is "
            "eating, and then the philosopher has both chopsticks at once. If the answer is "
            "no, the philosopher sleeps and holds nothing. Hold-and-wait is gone, so a "
            "deadlock is impossible.")
k.para(doc, "The monitor does not prevent **starvation**. Two neighbours can take turns "
            "eating, so that the philosopher between them never finds both of them thinking. "
            "It is unlikely, but possible, and we state it as a limitation.")
try_it("Page 3 of the app. Press All get hungry, then Run to end: deadlock. Choose With "
       "monitor and press the same two buttons: everybody eats.")
remember("The monitor removes hold-and-wait: a philosopher gets both chopsticks or none. No "
         "deadlock. Starvation is still possible.")

sec("A7  Where real systems use this")
k.para(doc, "Monitors are not only in the textbook. The same three parts (a way in, a wait, a "
            "signal) are in every system you use:")
k.table(doc, ["System", "Enter", "Wait", "Signal"], [
    ["Our `monitor.h`", "monitor_enter", "cond_wait", "cond_signal"],
    ["POSIX threads (Linux)", "pthread_mutex_lock", "pthread_cond_wait",
     "pthread_cond_signal"],
    ["Windows", "AcquireSRWLockExclusive", "SleepConditionVariableSRW",
     "WakeConditionVariable"],
    ["Java", "synchronized", "wait", "notify"],
], [3.4, 4.15, 4.5, 3.85], mono_cols=(1, 2, 3), size=9, keep_together=True)
k.para(doc, "All three real systems follow the Mesa rule, which is why their documentation "
            "says to wait in a loop. On Linux the mutex and the condition variable are built "
            "on a system call named futex: a thread enters the kernel only when it really has "
            "to sleep, so taking a free lock is cheap.")

# ===========================================================================
part("Part B", "The C code",
     f"About {round(C_LINES, -2):,} lines of C in eight files. Read this part with the files "
     "open beside it. The numbers at the left of each code box are the real line numbers.")

sec("B1  How the files fit together")
k.figure(doc, FIG / "diagram_architecture.png",
         "Figure 5: The layers of the C code. The two demo programs call only `monitor.h`.",
         width_cm=13.2)
k.table(doc, ["File", "Lines", "What it is"], [
    ["`src/monitor.h`", count("src/monitor.h"),
     "The interface: what a monitor can do. No code, only declarations."],
    ["`src/monitor_pthread.c`", count("src/monitor_pthread.c"),
     "Implementation A: mutex + condition variables. Mesa."],
    ["`src/monitor_sem.c`", count("src/monitor_sem.c"),
     "Implementation B: semaphores only. Hoare."],
    ["`src/bounded_buffer.c`", count("src/bounded_buffer.c"),
     "Demo 1: producers and consumers share a buffer."],
    ["`src/dining_monitor.c`", count("src/dining_monitor.c"),
     "Demo 2: the dining-philosophers monitor."],
    ["`src/dining_deadlock.c`", count("src/dining_deadlock.c"),
     "The comparison: philosophers with no monitor. It deadlocks."],
    ["`src/util.c`, `util.h`", count("src/util.c") + count("src/util.h"),
     "Helpers: printing events, sleeping, random numbers."],
    ["`Makefile`", count("Makefile"), "Builds the five programs and runs the tests."],
    ["`tests/run_tests.sh`", count("tests/run_tests.sh"), f"The {TESTS['total']} test cases."],
], [4.4, 1.3, 10.2], align_right=(1,))
sub("The main design decision: one interface, two implementations")
k.para(doc, "`monitor.h` says what a monitor can do, without saying how. Two different files "
            "implement it. The bounded buffer and the dining philosophers only ever call the "
            "functions in `monitor.h`. So each demo is written **once** and linked **twice**. "
            "That is how the Makefile gets four programs out of two demo files:")
source("Makefile", 29, 33, "$(BUILD)/bb_cv", size=7.8)
k.para(doc, "`bb_cv` and `bb_sem` come from the same `bounded_buffer.c`. The only difference "
            "is which monitor file is linked in. So when the two programs behave differently, "
            "the cause is the monitor and not the demo. That makes the comparison of Hoare and "
            "Mesa fair.")
k.para(doc, "How can one header have two implementations? The header only says that a type "
            "exists (line 32: `typedef struct monitor monitor_t;`). It does not say what is "
            "inside. Each `.c` file defines its own `struct monitor`. The demo code only holds "
            "a pointer to it, so it does not need to know. This is called an **opaque type**.")
remember("The demos are written once against monitor.h and linked twice. Same workload, two "
         "monitors: a fair comparison.")

sec("B2  monitor.h: the interface")
k.table(doc, ["Function", "What it does"], [
    ["`monitor_create()`, `monitor_destroy(m)`", "Make a new, empty monitor. Free it again."],
    ["`monitor_enter(m)`", "Wait until the monitor is free, then go in."],
    ["`monitor_exit(m)`", "Leave. The next thread may come in."],
    ["`cond_create(m)`, `cond_destroy(c)`",
     "Make a condition variable that belongs to monitor m. Free it again."],
    ["`cond_wait(c)`", "Give up the monitor and sleep until signalled."],
    ["`cond_signal(c)`", "Wake one sleeper. Does nothing if nobody sleeps."],
    ["`cond_broadcast(c)`", "Wake all sleepers."],
    ["`cond_waiters(c)`", "How many threads sleep on c."],
    ["`monitor_impl_name()`", "A text that names the implementation. The programs print it."],
], [6.4, 9.5])
k.para(doc, "Every monitor procedure in the project has the same shape:")
k.code(doc, """
monitor_enter(m);
while (!can_continue)
    cond_wait(c);              /* gives up the monitor while asleep */
... use the shared data ...
cond_signal(other);
monitor_exit(m);""", size=9.5)
k.para(doc, "`cond_wait`, `cond_signal` and `cond_broadcast` must be called from inside the "
            "monitor. `cond_broadcast` and `cond_waiters` are part of the interface and both "
            "files implement them, but our two demos do not need them.")

sec("B3  monitor_pthread.c: the monitor with condition variables")
k.para(doc, "This is the usual way to write a monitor in C on Linux. It is short, because the "
            "pthread library does the hard part. It gives the **Mesa** rule.")
source("src/monitor_pthread.c", 25, 33, "struct monitor {")
k.para(doc, "The whole monitor is one mutex. The thread that holds the mutex is the thread "
            "inside the monitor. A condition is a pthread condition variable, a pointer to the "
            "monitor it belongs to, and a counter of sleepers.")
source("src/monitor_pthread.c", 60, 68, "void monitor_enter")
k.para(doc, "Entering is locking. Leaving is unlocking. There is no entry queue in our code: "
            "threads that find the mutex taken sleep inside `pthread_mutex_lock`, and that "
            "group of sleepers *is* the entry queue.")
source("src/monitor_pthread.c", 90, 100, "void cond_wait")
k.para(doc, "`pthread_cond_wait(&cv, &lock)` does three things. It unlocks the mutex. It puts "
            "the caller to sleep. And when the caller is woken, it locks the mutex again "
            "before it returns. The first two happen as one atomic step. This matters: if a "
            "signal could arrive after the unlock and before the sleep, it would find nobody "
            "asleep and be lost, and the thread would then sleep forever.")
k.para(doc, "**Why is this Mesa?** `pthread_cond_signal` only makes the sleeper runnable. The "
            "signaller still holds the mutex and keeps going until it calls `monitor_exit`. "
            "The woken thread then has to win the mutex against every other thread that wants "
            "it. If another thread gets in first, the condition may be false again. That is "
            "why the wait is in a `while` loop.")
k.para(doc, "One more detail: `check()` at line 36 stops the program with a message if a "
            "pthread call fails. A failure there means a programming error, so it is better to "
            "stop loudly than to continue.")
remember("Mutex = the door. pthread_cond_wait = unlock + sleep in one step, then lock again. "
         "The signaller keeps the mutex, so this monitor is Mesa.")

sec("B4  monitor_sem.c: the monitor built only from semaphores")
k.para(doc, "This file uses no mutex and no pthread condition variable. Everything is made "
            "from POSIX semaphores (`sem_t`), following Section 6.7.2 of the textbook. It "
            "gives the **Hoare** rule. Keep Figure 6 in your head: every queue of the monitor "
            "is one semaphore.")
k.figure(doc, FIG / "diagram_sem_monitor.png",
         "Figure 6: The semaphore monitor. Threads sleep on `mutex` to get in, on `x_sem` "
         "while they wait for condition x, and on `next` after they have signalled.",
         width_cm=13.4)
source("src/monitor_sem.c", 40, 50, "struct monitor {")
k.table(doc, ["Variable", "Starts at", "Its job"], [
    ["`mutex`", "1", "The door. A thread does `P(mutex)` to enter."],
    ["`next`", "0", "A thread that has just signalled sleeps here, so that the thread it woke "
                    "can run at once."],
    ["`next_count`", "0", "How many threads sleep on `next`."],
    ["`x_sem` (one per condition)", "0", "Threads that wait on condition x sleep here."],
    ["`x_count` (one per condition)", "0", "How many threads sleep on `x_sem`."],
], [4.9, 1.8, 9.2])
k.para(doc, "`P` and `V` (lines 53 to 63) are thin wrappers around `sem_wait` and `sem_post`. "
            "`P` tries again if the call is interrupted (error `EINTR`).")
sub("Giving the monitor away")
k.para(doc, "One small function decides who gets the monitor next. Every thread that gives up "
            "the monitor, by leaving or by waiting, goes through it:")
source("src/monitor_sem.c", 67, 73, "static void release_monitor")
k.para(doc, "If a signaller is asleep on `next`, it goes first. Only if there is none is the "
            "front door opened for a newcomer. This one rule is what makes the monitor "
            "Hoare-style.")
source("src/monitor_sem.c", 94, 102, "void monitor_enter")
sub("wait")
source("src/monitor_sem.c", 126, 132, "void cond_wait")
k.para(doc, "Three steps: count myself as a waiter (128), give the monitor away (129), sleep "
            "on the condition's semaphore (130). Notice what is missing after line 130: the "
            "thread does **not** do `P(mutex)` again when it wakes. The signaller handed the "
            "monitor straight to it.")
sub("signal")
source("src/monitor_sem.c", 138, 148, "void cond_signal")
k.para(doc, "If nobody waits (`x_count` is 0), nothing happens: the signal is lost, exactly as "
            "a condition variable requires. Otherwise: count myself as parked (143), wake the "
            "waiter (144), and sleep on `next` (145) until the waiter leaves the monitor or "
            "waits again.")
sub("One full round, step by step")
k.para(doc, "A consumer C1 finds the buffer empty and waits on `not_empty`. Then a producer P1 "
            "inserts an item and signals. Follow the three semaphores.", keep=True)
k.table(doc, ["", "Thread and call", "What happens", "mutex", "Inside"], [
    ["", "start", "", "1", "nobody"],
    ["1", "C1: `monitor_enter`", "`P(mutex)`: the value goes from 1 to 0.", "0", "C1"],
    ["2", "C1: `cond_wait`",
     "`x_count` becomes 1. Nobody is on `next`, so `V(mutex)`. Then `P(x_sem)`: C1 sleeps.",
     "1", "nobody"],
    ["3", "P1: `monitor_enter`", "`P(mutex)`: 1 to 0. P1 puts the item in.", "0", "P1"],
    ["4", "P1: `cond_signal`",
     "`next_count` becomes 1. `V(x_sem)` wakes C1. Then `P(next)`: P1 sleeps.", "0", "C1"],
    ["5", "C1: back from `cond_wait`",
     "`x_count` becomes 0. C1 takes the item. Nobody could change the buffer in between.",
     "0", "C1"],
    ["6", "C1: `monitor_exit`",
     "`next_count` is 1, so `V(next)` wakes P1. The door stays shut.", "0", "P1"],
    ["7", "P1: back from `cond_signal`", "`next_count` becomes 0. P1 carries on.", "0", "P1"],
    ["8", "P1: `monitor_exit`", "Nobody is on `next`, so `V(mutex)`: 0 to 1.", "1", "nobody"],
], [0.7, 4.3, 7.9, 1.3, 1.7], size=9, keep_together=True)
k.para(doc, "Look at the `mutex` column from step 3 to step 7: it stays at 0. From the moment "
            "P1 enters until P1 itself leaves, no newcomer can get in. The monitor goes from "
            "P1 to C1 and back to P1 by direct hand-over. That is signal-and-wait.")
k.bullets(doc, [
    "**Why the two counters need no lock.** `next_count` and `x_count` are plain integers. "
    "They are only read or changed by the thread that is inside the monitor, and there is only "
    "ever one such thread.",
    "**Broadcast** (line 153) simply calls `cond_signal` again and again until `x_count` is 0.",
])
remember("mutex is the door, x_sem is where waiters sleep, next is where a signaller sleeps. "
         "Whoever gives up the monitor lets a thread on next in before a newcomer. That is "
         "what makes it Hoare.")

sec("B5  bounded_buffer.c: producers and consumers")
k.para(doc, "Producers put items into a buffer with a fixed number of slots. Consumers take "
            "them out. A producer has to wait when the buffer is full, a consumer when it is "
            "empty. This is the standard test for a monitor, because it needs both mutual "
            "exclusion and two conditions.")
source("src/bounded_buffer.c", 39, 57, "typedef struct {")
k.para(doc, "The buffer is **circular**. `in` is the slot the next item goes into, `out` is "
            "the slot the next item comes from, and both go back to 0 after the last slot "
            "(`% capacity`). `count` is the number of items inside. The last five fields are "
            "statistics for the self-check.")
source("src/bounded_buffer.c", 83, 113, "static void bb_insert")
k.table(doc, ["Lines", "What happens"], [
    ["85", "Enter the monitor. From here to line 112 no other thread can touch `bb`."],
    ["87", "Is the buffer full? Then the producer cannot continue. Note: `while`, not `if`."],
    ["91", "Sleep on `not_full`. The monitor is given up while the thread sleeps."],
    ["92 to 96", "Awake again. If the buffer is full again, another producer was faster. "
                 "Count one re-check. The `while` sends the thread back to sleep."],
    ["99 to 101", "Put the item into slot `in`, move `in` one slot forward, count one more item."],
    ["102 to 103", "Statistics: the highest count seen. A count above the capacity would be a bug."],
    ["111", "Tell one sleeping consumer that the buffer is not empty any more."],
    ["112", "Leave the monitor."],
], [2.2, 13.7])
k.para(doc, "`bb_remove` (lines 116 to 147) is the mirror image: wait on `not_empty` while "
            "`count` is 0, take the item from slot `out`, signal `not_full`.")
sub("The threads")
source("src/bounded_buffer.c", 166, 196, "static void *producer")
k.bullets(doc, [
    "Each producer makes its own range of numbers (`first_item + i`), so every item of the "
    "whole run has a different number. That is what lets the program check that nothing was "
    "lost.",
    "The work of producing and consuming is a short random sleep, done **outside** the "
    "monitor. A thread should be inside only for as long as it touches the shared data.",
    "How do consumers know when to stop? When all producers have finished, `main` inserts one "
    "special item per consumer, `STOP_ITEM` (the value -1, lines 270 to 275). A consumer that "
    "takes a STOP item leaves its loop (lines 186 to 187).",
    "`seen[item]` counts how often each item was consumed. Consumers update it outside the "
    "monitor, several at once, so line 190 uses an atomic add.",
])
sub("How the program checks itself")
source("src/bounded_buffer.c", 284, 289, "for (int i = 0; i < total; i++)")
k.para(doc, "The result is PASS only if all of these are true: every item was produced, every "
            "item was consumed, the two checksums are equal, no item was lost or consumed "
            "twice (`seen[i]` is 1 for every item), `count` never went below 0 or above the "
            "capacity, and the buffer is empty at the end. The program then exits with status "
            "0 for PASS or 1 for FAIL. The test script looks only at that number.")
remember("insert waits on not_full and signals not_empty. remove waits on not_empty and "
         "signals not_full. Always in a while loop. The program proves by itself that no item "
         "was lost or duplicated.")

sec("B6  dining_monitor.c: the dining-philosophers monitor")
k.para(doc, "This is the monitor from Section 7.1.3 of the textbook. Notice what is *not* in "
            "it: there are no chopstick variables. The monitor only keeps one state per "
            "philosopher.")
k.figure(doc, FIG / "diagram_dp_states.png",
         "Figure 7: The three states of a philosopher and what moves it from one to the next.",
         width_cm=13.6)
k.bullets(doc, [
    "`state[i]` is THINKING, HUNGRY or EATING.",
    "`self[i]` is a condition variable of philosopher i alone. A hungry philosopher that may "
    "not eat sleeps on its own condition.",
    "`left(i)` and `right(i)` (lines 70 and 71) give the two neighbours, going round the table.",
])
source("src/dining_monitor.c", 94, 115, "static void test(int i)")
k.para(doc, "`test(i)` is the heart of the solution. It asks: is philosopher i hungry, and is "
            "neither neighbour eating? If yes, i becomes EATING, which means it now has both "
            "chopsticks, and `self[i]` is signalled in case i is asleep. Lines 101 to 110 are "
            "bookkeeping for the self-check. They are not part of the algorithm.")
source("src/dining_monitor.c", 118, 142, "static void pickup(int i)")
k.bullets(doc, [
    "`pickup(i)`: become HUNGRY and try `test(i)`. If the test worked, the state is EATING and "
    "the loop at line 126 is skipped. If not, sleep on `self[i]`.",
    "`putdown(i)`: become THINKING, then run `test` for the left and the right neighbour. This "
    "is the moment a sleeping neighbour gets its chance.",
])
sub("A small story")
steps([
    "All five think. P1 calls `pickup(1)`. Neither neighbour is eating, so `test(1)` sets "
    "`state[1]` to EATING. P1 eats.",
    "P2 calls `pickup(2)`. `test(2)` fails, because its neighbour P1 is eating. P2 sleeps on "
    "`self[2]`. It holds no chopstick.",
    "P1 finishes and calls `putdown(1)`. It sets `state[1]` to THINKING and calls `test(0)` "
    "and `test(2)`.",
    "`test(0)`: P0 is not hungry, so nothing happens. `test(2)`: P2 is hungry and neither P1 "
    "nor P3 is eating, so `state[2]` becomes EATING and `self[2]` is signalled.",
    "P2 wakes up inside `pickup`, sees that `state[2]` is EATING, leaves the loop and eats.",
])
k.para(doc, "Notice who changed P2's state to EATING: not P2 itself, but P1 on its way out. A "
            "philosopher that wakes up already has both chopsticks.")
k.para(doc, "Why is there a signal at line 113 even when a philosopher tests itself from "
            "`pickup`? In that case nobody sleeps on `self[i]` yet, and a signal with no "
            "sleeper does nothing. So one function can serve both callers.")
sub("The philosopher thread and the self-check")
source("src/dining_monitor.c", 156, 167, "static void *philosopher")
k.para(doc, "The check does not trust the monitor. A separate array `in_use[]` records which "
            "chopsticks are being used, although the algorithm never needs it. If a "
            "philosopher ever started to eat with a chopstick that was already in use, "
            "`violations` would go up (lines 108 to 110). The result is PASS when three things "
            "hold (line 252): every philosopher finished all its meals, so there was no "
            "deadlock; `violations` is 0; and never more than N/2 philosophers ate at once.")
remember("A philosopher is THINKING, HUNGRY or EATING. test(i) lets i eat only if no neighbour "
         "is eating. pickup waits on self[i]. putdown tests both neighbours. No chopstick is "
         "ever held alone.")

sec("B7  dining_deadlock.c: the same problem with no monitor")
k.para(doc, "The same problem written the obvious way, with one semaphore per chopstick. It "
            "exists to show the problem that the monitor solves.")
source("src/dining_deadlock.c", 82, 104, "for (int m = 0;", dedent=4, size=7.9)
k.para(doc, "Each chopstick is protected correctly, and still the program as a whole is "
            "broken. Line 88 is a short pause between taking the left and the right chopstick "
            "(option `-h`, 50 ms if you do not give it). It gives every philosopher time to "
            "take its left chopstick, so the bad order happens on every run and not only "
            "sometimes.")
source("src/dining_deadlock.c", 175, 191, "int deadlock = 0;", dedent=4)
k.para(doc, "The philosophers are stuck, so somebody else has to notice. The main thread wakes "
            "up every 20 ms and counts the philosophers that hold their left chopstick but not "
            "their right one. If that is all N of them, every chopstick is taken and nobody "
            "can ever get a second one. The program prints who holds what and exits with "
            "status 2.")
k.bullets(doc, [
    "The detector recognises only this one deadlock. It is not a general deadlock detector, "
    "and the report says so.",
    "Lines 95 to 100: the flags are cleared *before* the chopsticks are released, so a flag "
    "that is set always means that the chopstick really is held.",
])
remember("Every chopstick is locked correctly, and the whole still deadlocks. Being correct "
         "piece by piece is not enough.")

sec("B8  util.c: the helpers")
k.table(doc, ["Function", "What it does"], [
    ["`trace_init(csv, quiet)`", "Remembers the start time and how to print."],
    ["`now_ms()`", "Milliseconds since `trace_init`."],
    ["`trace_event(actor, event, ...)`", "Prints one event line with its time."],
    ["`report(...)`", "Prints one summary line. Shown even with `-q`."],
    ["`sleep_ms(ms)`", "Sleeps. With 0 it only lets another thread run."],
    ["`rand_upto(&seed, max)`", "A random number from 0 to max. Each thread has its own seed, "
                                "so no lock is needed and a run can be repeated with the same "
                                "`-s`."],
], [5.6, 10.3])
k.para(doc, "All printing goes through one mutex, `print_lock`, so that lines from different "
            "threads never mix. The time is read while that lock is held, so the printed order "
            "is the time order. None of this is part of the monitor. It makes the runs "
            "readable, and the CSV mode (`-C`) lets the visualizer read them.")

sec("B9  Building, running and reading the output")
k.code(doc, """
make                   build the five programs into build/
make test              run the 31 tests; must end with:  passed: 31   failed: 0
./build/bb_cv          bounded buffer on the condition-variable monitor
./build/bb_sem         the same on the semaphore monitor
./build/dp_cv          dining philosophers on the condition-variable monitor
./build/dp_sem         the same on the semaphore monitor
./build/dp_deadlock    no monitor: deadlocks, and exits with status 2
echo $?                show the exit status of the program that just ran""", size=9)
k.table(doc, ["Option", "Programs", "Meaning", "If not given"], [
    ["`-p`, `-c`", "bb", "number of producers, number of consumers", "3, 2"],
    ["`-n`", "bb", "items each producer makes", "8"],
    ["`-b`", "bb", "buffer capacity", "4"],
    ["`-d`", "bb", "longest random pause between operations, in ms", "20"],
    ["`-n`", "dp", "number of philosophers (2 or more)", "5"],
    ["`-m`", "dp", "meals each philosopher eats", "3"],
    ["`-t`, `-e`", "dp", "longest thinking and eating time, in ms", "40, 30"],
    ["`-h`", "dp_deadlock", "pause between left and right chopstick, in ms", "50"],
    ["`-s`", "all", "random seed: the same seed gives the same pauses", "1"],
    ["`-q`", "all", "quiet: print only the summary", "off"],
    ["`-C`", "all", "print events as CSV, for the visualizer", "off"],
], [2.2, 2.6, 8.6, 2.5], size=9)
k.table(doc, ["Exit status", "Meaning"], [
    ["0", "PASS: every check held and every thread finished."],
    ["1", "FAIL: a check was broken (an item lost, two neighbours eating, and so on)."],
    ["2", "A deadlock was detected. This is the expected result of `dp_deadlock`."],
    ["64", "The arguments were not valid."],
], [2.6, 13.3])

sub("Reading a run")
sample = lines_of("tests/sample_output/bb_cv.txt")
events = [line for line in sample if line.startswith("[")]
recheck = next(i for i, line in enumerate(events) if " RECHECK " in line)
tail_from = max(i for i, line in enumerate(events[:recheck])
                if " WAIT " in line and i < recheck - 5) - 1
summary = sample[sample.index(next(s for s in sample if "SUMMARY" in s)):]
assert "C2    RECHECK   woken but buffer is empty again" in events[recheck]
assert "P1    INSERT    item=3" in events[tail_from + 2] and "P2    INSERT    item=7" in events[tail_from + 3]
listing("`tests/sample_output/bb_cv.txt` (a saved run, shortened)", "\n".join(
    sample[:4] + events[:2] + ["  ..."] + events[tail_from:recheck + 4] + summary[:9]
    + [line for line in summary if line.startswith("RESULT")]), size=7.9)
k.para(doc, "Every event line has four parts: the time since the start, the thread, the "
            "event, and details. `count=1/2` means one item in a buffer of two slots.")
k.para(doc, "Now look at the end of this run. It shows a re-check happening in real code:")
steps([
    "Both consumers are asleep on `not_empty` (the two WAIT lines).",
    "P1 inserts item 3 and P2 inserts item 7. Each insert sends one signal, so both consumers "
    "are woken.",
    "C1 gets the monitor first, and it is fast: it removes item 3 and then also item 7. It "
    "even takes its STOP item and finishes (the line `C1 DONE`).",
    "When C2 finally gets the monitor, the buffer is empty again. That is the line `RECHECK "
    "woken but buffer is empty again`. C2 goes back to sleep.",
    "The summary counts it: `re-checks after wake-up : 1`. With `if` instead of `while`, C2 "
    "would have read from an empty buffer here.",
])
k.para(doc, "The same run on the semaphore monitor (`bb_sem.txt`) ends with `re-checks after "
            "wake-up : 0`.")

sec(f"B10  The {TESTS['total']} tests")
k.para(doc, "`tests/run_tests.sh` runs every program with normal inputs and with edge cases. "
            "Each program checks its own result and reports it through its exit status, so the "
            "script only compares numbers:")
source("tests/run_tests.sh", 22, 34, "run_test() {", size=7.9)
k.para(doc, "`timeout 60` stops a run that hangs. Its status then does not match, so a hang "
            "counts as a failure.")
k.table(doc, ["Test", "On", "What it checks", "Expected"], [
    ["typical: 3 producers, 2 consumers", "bb", "a normal run", "0"],
    ["capacity 1", "bb", "the smallest buffer: full or empty all the time", "0"],
    ["1 producer, 8 consumers", "bb", "many consumers asleep at once", "0"],
    ["8 producers, 1 consumer", "bb", "many producers asleep at once", "0"],
    ["zero items", "bb", "only the STOP items: the run must still end", "0"],
    ["stress: 200,000 items, no pauses", "bb", "a very large number of fast operations", "0"],
    ["capacity 0", "bb", "invalid input must be refused", "64"],
    ["classic: 5 philosophers", "dp", "a normal run", "0"],
    ["2 philosophers", "dp", "the smallest table: both share both chopsticks", "0"],
    ["3 philosophers", "dp", "only one can eat at a time", "0"],
    ["no thinking time", "dp", "everybody is hungry all the time", "0"],
    ["zero meals", "dp", "nothing to do", "0"],
    ["stress: 50 philosophers", "dp", "100,000 meals with no pauses", "0"],
    ["1 philosopher", "dp", "invalid input must be refused", "64"],
    ["5 philosophers, then 2", "dp_deadlock", "must deadlock, and must notice it", "2"],
    ["1 philosopher", "dp_deadlock", "invalid input must be refused", "64"],
], [5.6, 2.2, 6.5, 1.6], size=9)
k.para(doc, "The bb and dp cases run on both monitors: 2 x 7 + 2 x 7 + 3 = "
            f"{TESTS['total']} tests.")
remember("A test passes when the exit status is the expected one. The cases cover normal runs, "
         "edge cases (capacity 1, zero items, 2 philosophers), stress runs and bad input.")

# ===========================================================================
part("Part C", "The visualizer",
     f"The extension: about {round(PY_LINES, -2):,} lines of Python. Four pages, one idea on "
     "each. Open the app and click along while you read.")

sec("C1  What it is and how to start it")
k.code(doc, """
pip install -r requirements.txt        once: installs streamlit, plotly and pandas
streamlit run app.py                   then open http://localhost:8501""", size=9.5)
k.table(doc, ["Page", "What you do", "The idea it shows"], [
    ["1. The problem", "Click T1 or T2 to run one instruction of that thread. Switch between "
                       "Without monitor and With monitor.", "the lost update (A1), the room (A3)"],
    ["2. Inside a monitor", "Press Next to run one step of a bounded buffer. Switch between "
                            "Mesa rule and Hoare rule.", "wait and signal (A4), Hoare and Mesa (A5)"],
    ["3. Dining philosophers", "Click a philosopher, or press All get hungry and Run to end. "
                               "Switch between Without monitor and With monitor.",
     "deadlock and its cure (A6)"],
    ["4. Run the C programs", "Pick one of the five real programs and press Run. A second tab "
                              "runs the 31 tests.", "the real code of Part B"],
], [3.6, 7.6, 4.7])
k.figure(doc, shot("03_monitor_signal.png"),
         "Figure 8: Page 2 at step 10. The sentence says what just happened, the picture shows "
         "every queue, and the line of code that ran is highlighted.", width_cm=15.4)
k.para(doc, "If you close the sidebar, a white button named Pages at the top left opens it "
            "again.")

sec("C2  Why a simulator?")
k.para(doc, "A real thread cannot be stopped between two instructions and looked at, and it "
            "is the operating system, not we, who decides which thread runs next. For "
            "explaining we want the opposite: one step per click, and the user decides who "
            "runs. So pages 1 to 3 do not run real threads. They run **simulated** threads "
            "that follow the same rules as the C code.")
k.para(doc, "Be clear about this when asked: pages 1 to 3 show what *can* happen. Only page 4 "
            "shows what a real run *did*.")

sec("C3  kernel.py: a tiny operating system")
k.para(doc, "**A simulated thread is a Python generator.** A generator is a function that can "
            "stop at a `yield` and later go on from the same place. Each simulated thread runs "
            "until it wants to do something the scheduler should see, and then it yields a "
            "request:")
source("monitorviz/kernel.py", 31, 42, "@dataclass", size=8.2)
k.para(doc, "The scheduler is `Kernel.step()` (line 222). One step does four things:")
steps([
    "pick one thread that is ready;",
    "let it run to its next `yield` (line 240: `next(t.gen)`);",
    "carry out the request on the `Monitor` or `Semaphore` object. This may block the thread "
    "or wake another one;",
    "save a **snapshot** of everything: where every thread is, who is inside each monitor, "
    "every queue, and the data.",
])
k.para(doc, "A page never looks at the live objects. It only draws one snapshot. That is why "
            "the Back button works: it simply shows the snapshot before.")
k.para(doc, "The `Monitor` class (line 89) has exactly the parts of Figure 2: `owner` (the "
            "thread inside), `entry` (the entry queue), `conds` (one queue per condition) and "
            "`urgent` (signallers that stepped aside, used only by the Hoare rule). Its "
            "`signal` method is the place where the two rules differ:")
listing("`monitorviz/kernel.py`, `Monitor.signal`, lines 140 to 158 (shortened: the sentences "
        "shown on screen are left out)", """
def signal(self, t, cond):
    q = self.conds[cond]
    if not q:
        return True, "... nobody is waiting, so nothing happens"
    w = q.pop(0)                               # the first sleeper on this condition
    if self.semantics == "hoare":
        self.urgent.append(t)                  # the signaller steps aside
        t.status, t.where = "blocked", "urgent"
        self.owner, w.where = w, "inside"      # the sleeper takes over the monitor at once
        self.kernel.wake(w)
        return False, "..."
    self.entry.append(w)                       # Mesa: the sleeper joins the entry queue
    w.where = "entry"
    return True, "..."                         # and the signaller keeps running""", size=8.6)
k.para(doc, "Compare with Part B. The Hoare branch does what `cond_signal` in `monitor_sem.c` "
            "does. The Mesa branch is what a pthread condition variable does.")
k.table(doc, ["Who runs next?", "Used by", "Meaning"], [
    ["`policy=\"rr\"`", "page 2", "The threads take turns until all have finished. The whole "
                                  "run is computed at once, and Next walks through the snapshots."],
    ["`policy=\"manual\"`", "pages 1 and 3", "Only the threads named in `script` run, in that "
                                             "order. The script is the list of buttons the "
                                             "user has clicked so far."],
], [3.6, 2.7, 9.6])
k.bullets(doc, [
    "With `stride=True` (page 3) one click runs a philosopher up to its next visible action "
    "instead of one tiny request. So a click means *take the left chopstick* or *do a whole "
    "pickup*.",
    "If no thread is ready and not all have finished, `step()` saves a snapshot of kind "
    "`deadlock` (line 231). The simulator does not search for a cycle. It simply notices that "
    "nobody can run.",
])

sec("C4  scenarios.py: the three stories")
k.table(doc, ["Function", "Page", "Threads", "It mirrors"], [
    ["`build_race(protected, script)`", "1", "T1, T2", "the lost update of A1"],
    ["`build_bb_monitor(semantics)`", "2", "C1, C2, P1, P2", "`bounded_buffer.c`"],
    ["`build_dp_naive(script)`", "3", "P0 to P4", "`dining_deadlock.c`"],
    ["`build_dp_monitor(script)`", "3", "P0 to P4", "`dining_monitor.c`"],
], [6.0, 1.4, 3.4, 5.1])
k.para(doc, "Each function creates a `Kernel`, starts the threads, runs them and returns the "
            "snapshots. Here is the producer of page 2. Read it next to `bb_insert` in section "
            "B5: it is the same procedure, with a `yield` wherever the C code calls the "
            "monitor.")
listing("`monitorviz/scenarios.py`, `producer`, lines 123 to 143 (shortened in the same way)", """
def producer(me):
    for _ in range(items):
        item = next(next_item)
        yield Req("act", ...)                           # produce, outside the monitor
        yield Req("enter", mon, ...)                    # monitor_enter(bb.mon)
        while len(buf) == capacity:                     # while (bb.count == bb.capacity)
            yield Req("wait", mon, cond="not_full")     #     cond_wait(bb.not_full)
        buf.append(item)                                # put the item in
        yield Req("act", ...)
        yield Req("signal", mon, cond="not_empty")      # cond_signal(bb.not_empty)
        yield Req("exit", mon, ...)                     # monitor_exit(bb.mon)""", size=8.6)
sub("What a click does")
k.para(doc, "Streamlit runs the page script again from the top on every click. The page keeps "
            "one thing in memory: the list of thread names clicked so far. On every run it "
            "calls the build function with that list. The function plays the whole story "
            "again from the beginning, and the page draws the last snapshot. The simulator "
            "uses no random numbers, so the same clicks always give the same picture. Page 1 "
            "is the shortest example:")
listing("`monitorviz/views/problem.py`, `render`, lines 13 to 25 (shortened)", """
def render():
    ui.header(1, "The problem", "Two threads, one counter", "...")
    protected = st.session_state.get("race_where") == "monitor"    # which way is the switch?
    clicks = ui.script("race", repr(protected))                    # the buttons clicked so far
    run = build_race(protected, clicks)                            # play the story again
    snap = run["snaps"][-1]                                        # the newest snapshot
    ui.director("race", run, ...)                                  # the switch and the buttons
    ui.banner(snap)                                                # the sentence
    ui.card(race_svg(snap), ...)                                   # the picture""", size=8.2)

sec("C5  The other files")
k.table(doc, ["File", "Lines", "What it does"], [
    ["`app.py`", count("app.py"), "Sets up the four pages and the sidebar."],
    ["`monitorviz/kernel.py`", count("monitorviz/kernel.py"),
     "The simulator: threads, `Monitor`, `Semaphore`, the scheduler, the snapshots."],
    ["`monitorviz/scenarios.py`", count("monitorviz/scenarios.py"),
     "The three stories as simulated threads, and the pseudo-code shown beside them."],
    ["`monitorviz/svg.py`", count("monitorviz/svg.py"),
     "Turns a snapshot into a picture: `race_svg`, `monitor_svg`, `table_svg`."],
    ["`monitorviz/ui.py`", count("monitorviz/ui.py"),
     "The look of the app, and the shared controls: Back, Next, Restart (`stepper`); one "
     "button per thread (`director`); the sentence (`banner`); the code box (`code_panel`)."],
    ["`monitorviz/views/`", sum(count(f) for f in PY_FILES if "/views/" in f),
     "One small file per page."],
    ["`monitorviz/crunner.py`", count("monitorviz/crunner.py"),
     "Compiles and runs the C programs and reads what they print."],
    ["`monitorviz/charts.py`", count("monitorviz/charts.py"), "The two charts of page 4."],
    ["`monitorviz/theme.py`", count("monitorviz/theme.py"), "Colours and fonts."],
], [4.6, 1.3, 10.0], align_right=(1,))

sec("C6  Page 4: the bridge to the real code")
k.para(doc, "`crunner.py` starts a C program with one extra option, `-C`. The program then "
            "prints its events as CSV (`time_ms,actor,event,detail`) and its summary lines "
            "with a `#` in front. The function `run()` separates the two. The page shows the "
            "command, the exit status, one chart drawn from the events, and the summary "
            "exactly as the program printed it. If `build/` is empty, or older than the "
            "sources, the page compiles the programs with gcc first.")
k.figure(doc, shot("06_c_bounded_buffer.png", keep=0.62),
         "Figure 9: Page 4 after running `bb_cv`: the command, the exit status, and the number "
         "of items in the buffer over time, taken from the real run. Below the chart the page "
         "shows the summary that the program printed.", width_cm=12.2)
remember("Pages 1 to 3: generators that yield requests, a scheduler that applies them, and "
         "snapshots that the pages draw. Page 4: the real C programs, read through the -C "
         "option.")

# ===========================================================================
part("Part D", "Results, demo and questions",
     "What we measured and what it means, the demo click by click, and the questions you are "
     "most likely to get.")

env = R["environment"]
ubuntu = re.search(r"Ubuntu \d+\.\d+", env.get("os", ""))
gcc_v = re.search(r"(\d+\.\d+)(\.\d+)?\s*$", env["gcc"])
where = (ubuntu.group(0) if ubuntu else env["system"]) + \
    (f" with gcc {gcc_v.group(1)}" if gcc_v else "") + \
    (", running under WSL 2" if "WSL" in env["system"] else "")
speed = {c: bb("bb_sem", c, "ms") / bb("bb_cv", c, "ms") for c in CAPS}
mesa_wins = [c for c in CAPS if speed[c] > 1]
hoare_wins = [c for c in CAPS if speed[c] <= 1]
more_sw = [bb("bb_sem", c, "switches") / bb("bb_cv", c, "switches") - 1 for c in CAPS]
mesa_re = [bb("bb_cv", c, "rechecks") for c in CAPS]
assert hoare_wins == [1] and all(bb("bb_sem", c, "rechecks") == 0 for c in CAPS)
dead = {r["hold_ms"]: r for r in R["deadlock"] if r["solution"].startswith("semaphore")}
mon = [r for r in R["deadlock"] if not r["solution"].startswith("semaphore")]
fair = {r["program"]: r for r in R["fairness"]}

sec("D1  What we measured and what it means")
k.para(doc, f"All numbers were measured on {where}. All {TESTS['total']} tests pass there, and "
            "the build gives no compiler warnings.")
sub("Hoare against Mesa on the bounded buffer")
k.para(doc, "Workload: 4 producers, 4 consumers, 80,000 items, no pauses. Each point is the "
            "mean of 5 runs. The only thing that changes between the two lines is the monitor "
            "that was linked in.")
k.figure(doc, FIG / "chart_bounded_buffer.png",
         "Figure 10: The same workload on the two monitors, for six buffer sizes.",
         width_cm=15.6)
k.table(doc, ["Buffer slots", "Re-checks, Mesa", "Re-checks, Hoare", "Time, Mesa (ms)",
              "Time, Hoare (ms)"],
        [[c, n(bb("bb_cv", c, "rechecks")), n(bb("bb_sem", c, "rechecks")),
          n(bb("bb_cv", c, "ms")), n(bb("bb_sem", c, "ms"))] for c in CAPS],
        [2.6, 3.3, 3.3, 3.3, 3.4], align_right=(0, 1, 2, 3, 4))
k.bullets(doc, [
    "**Re-checks.** The semaphore monitor has 0 at every size. That is the promise of "
    f"signal-and-wait, confirmed. The condition-variable monitor has between {n(min(mesa_re))} "
    f"and {n(max(mesa_re))} per run. Each of them would be a bug with `if` instead of `while`.",
    f"**Run time.** From {mesa_wins[0]} slots up, Mesa is "
    f"{min(speed[c] for c in mesa_wins):.1f} to {max(speed[c] for c in mesa_wins):.1f} times "
    "faster. The reason: under Hoare every signal that wakes somebody also puts the signaller "
    "to sleep, and it has to be woken again later. We counted "
    f"{100 * min(more_sw):.0f} to {100 * max(more_sw):.0f} percent more context switches.",
    f"**The exception.** With 1 slot Hoare is faster, by {100 * (1 - speed[1]):.0f} percent. "
    "Our guess is that the buffer is then always full or empty, so a signaller that keeps the "
    "monitor usually cannot use it. We did not test this explanation, and we say so.",
    "**A warning.** Semaphores are heavier than a mutex. So the times compare two whole "
    "implementations, not the two rules alone. The counts (re-checks, waits, context "
    "switches) are the reliable part.",
])
sub("Deadlock without a monitor")
k.table(doc, ["Solution", "Pause between left and right", "Runs", "Deadlocks"],
        [["semaphore per chopstick", f"{h} ms", dead[h]["runs"], dead[h]["deadlocks"]]
         for h in sorted(dead)]
        + [["with the monitor (`dp_cv` and `dp_sem`)", "none needed",
            sum(r["runs"] for r in mon), sum(r["deadlocks"] for r in mon)]],
        [6.2, 5.0, 2.2, 2.5], align_right=(2, 3))
k.para(doc, f"Without the pause the deadlock showed up in only {dead[0]['deadlocks']} of "
            f"{dead[0]['runs']} runs. That is the dangerous part: a test could pass and the "
            "bug would still be there. With a pause of 1 ms or more it happened every time. "
            "With the monitor it never happened.")
sub("The dining-philosophers monitor")
k.para(doc, "In runs with 2 to 50 philosophers, 1,000 meals each and no pauses, no chopstick "
            "was ever used by two philosophers, and the number eating at once reached, or "
            "came within one of, the limit of N/2. With thinking and eating times of up to "
            f"10 ms, a hungry philosopher waited {fair['dp_cv']['avg_wait_ms']:.1f} ms on "
            f"average, and the longest single wait was {fair['dp_cv']['longest_wait_ms']:.1f} "
            "ms. A longest wait several times the average shows that a philosopher can be "
            "overtaken a few times in a row: starvation is possible, though we did not see it "
            "last.")

sec("D2  The demo, click by click")
k.table(doc, ["Stop", "Do this", "Say this"], [
    ["1. Terminal",
     "`make`, then `make test`. Then `./build/dp_deadlock` and `echo $?`. Then `streamlit run "
     "app.py`.",
     "It builds with no warnings and 31 of 31 tests pass. Without a monitor the philosophers "
     "deadlock. The program notices and exits with status 2."],
    ["2. Page 1",
     "Click T1, T2, T1, T2, T1, T2. Then choose With monitor, click T1, then T2, then T1 until "
     "it leaves, then T2.",
     "Both read 0 and both write 1: one update is lost. With the monitor T2 has to wait at "
     "the door, and the counter ends at 2."],
    ["3. Page 2",
     "Press Next 11 times. Then choose Hoare rule and press Next 11 times again.",
     "At step 10 P1 signals. Under Mesa, C1 only moves to the entry queue and P2 gets in "
     "first. Under Hoare, C1 runs at once and P1 steps aside."],
    ["4. Page 3",
     "Press All get hungry, then Run to end. Then choose With monitor and press the same two "
     "buttons.",
     "Everyone holds a left chopstick: deadlock. With the monitor a philosopher gets both or "
     "none, so everybody eats."],
    ["5. Page 4",
     "Press Run for `bb_cv`. Choose `dp_deadlock` and press Run. Open Run the tests and press "
     "Run all 31 tests.",
     "These are the real C programs with real threads, not the simulator."],
], [2.2, 6.6, 7.1], size=9.5)
k.bullets(doc, [
    "Record the demo once beforehand, in case something fails on the day.",
    "Run `make` before you start the app. Page 4 needs the programs in `build/`. If they are "
    "missing it compiles them itself, but only if gcc is installed.",
    "On page 1 with the monitor, the button of a thread that waits at the door is switched "
    "off. That is correct: a blocked thread cannot run.",
])

sec("D3  Who says what")
k.para(doc, "This is the split suggested in the speaker notes of the slides. Change it if you "
            "like, but both of you should be able to explain every slide.")
k.table(doc, ["Slide", "Speaker", "The one thing to get across"], [
    ["1  Title", "Abdul Rehman", "The plan: the problem, how monitors work, how we built them, "
                                 "the live demo."],
    ["2  Two threads, one counter", "Abdul Rehman", "`count = count + 1` is three steps. If two "
                                                    "threads mix them, an update is lost."],
    ["3  A monitor", "Abdul Rehman", "One thread inside. The others wait in the entry queue. "
                                     "wait sleeps and gives up the monitor."],
    ["4  Hoare and Mesa", "Abdul Rehman", "Who runs after a signal. `if` against `while`."],
    ["5  Real systems", "Abdul Rehman", "pthreads, Windows and Java have the same three parts, "
                                        "and all use Mesa."],
    ["6  Dining philosophers", "Aiman", "One semaphore per chopstick deadlocks. The monitor "
                                        "removes hold-and-wait."],
    ["7  One interface", "Aiman", "The demos are written once and linked with both monitors."],
    ["8  Built from semaphores", "Aiman", "`mutex`, `next`, `x_sem`, and the rule for giving "
                                          "the monitor away."],
    ["9  pickup and putdown", "Aiman", "THINKING, HUNGRY, EATING, and `test(i)`."],
    ["10  Live demo", "both", "Aiman drives, Abdul Rehman explains."],
    ["11  Results", "Abdul Rehman", "31 of 31 tests. 0 re-checks under Hoare. Mesa is usually "
                                    "faster."],
    ["12  Limits and next steps", "Aiman", "No deadlock, but starvation is possible. C does not "
                                           "enforce the monitor."],
], [4.6, 2.7, 8.6], size=9.5)

sec("D4  Questions you may be asked")
qa("What is a monitor?",
   "A unit that keeps shared data together with the procedures that use it, and lets only one "
   "thread be active inside at a time. A thread that cannot continue waits on a condition "
   "variable.")
qa("How is a monitor different from a semaphore?",
   "A semaphore is a low-level tool: a counter that threads can sleep on. The programmer has "
   "to place every wait and signal correctly. A monitor is a structure: everything inside it "
   "gets mutual exclusion automatically. Our second implementation shows the relation: a "
   "monitor can be built out of semaphores.")
qa("How is a condition variable different from a semaphore?",
   "It has no value. A wait on it always sleeps. A signal with nobody waiting is lost, while a "
   "semaphore remembers it. And it can only be used inside its monitor.")
qa("Why is the wait inside a while loop and not an if?",
   "Because our pthread monitor follows the Mesa rule. A woken thread does not run at once. "
   "It has to get the monitor again, and another thread can get in first and make the "
   "condition false again. The loop tests the condition again after every wake-up. Our "
   f"measurements show this happening {n(min(mesa_re))} to {n(max(mesa_re))} times per run.")
qa("What is the difference between Hoare and Mesa? Which do real systems use?",
   "After a signal, under Hoare the woken thread runs immediately and the signaller waits. "
   "Under Mesa the signaller continues and the woken thread queues up again. Real systems "
   "(pthreads, Java, Windows) use Mesa: it is simpler to implement and needs fewer context "
   "switches. The price is the re-check.")
qa("Which of your monitors is which, and how do you know?",
   "`monitor_sem.c` is Hoare: the signaller sleeps on `next` and hands the monitor to the "
   "thread it woke. `monitor_pthread.c` is Mesa: `pthread_cond_signal` only makes the sleeper "
   "runnable. The evidence is the re-check counter: always 0 on the semaphore monitor, "
   "thousands on the other.")
qa("How do you build a monitor from semaphores?",
   "One semaphore `mutex`, starting at 1, is the door. One semaphore `next`, starting at 0, is "
   "where a thread sleeps after it has signalled. Each condition has its own semaphore "
   "`x_sem`, starting at 0, where waiters sleep. Two counters say how many sleep on `next` and "
   "on `x_sem`. The rule: whoever gives up the monitor first wakes a thread on `next`, and "
   "opens `mutex` only if there is none.")
qa("What is the semaphore next for?",
   "A thread that signals has to step aside so that the thread it woke can run at once. It "
   "sleeps on `next`. When the woken thread leaves the monitor, or waits again, it wakes the "
   "thread on `next` instead of opening the door.")
qa("Why do next_count and x_count not need a lock?",
   "They are only read and changed by the thread that is inside the monitor, and only one "
   "thread is ever inside.")
qa("What happens if a thread signals and nobody is waiting?",
   "Nothing. In `monitor_sem.c` the test `if (c->x_count > 0)` skips everything. This is the "
   "difference from a semaphore, which would remember the signal.")
qa("Why can the dining-philosophers monitor not deadlock?",
   "It removes hold-and-wait, one of the four conditions a deadlock needs. A philosopher "
   "becomes EATING only when neither neighbour is eating, and that check and the change "
   "happen as one step inside the monitor. A philosopher that has to wait holds nothing, so "
   "a circle of waiting cannot form.")
qa("Can a philosopher starve?",
   "Yes. The two neighbours can take turns eating so that the one between them never finds "
   "both of them thinking. Our monitor does not prevent this. A fair version would need a "
   "queue, or would refuse to let a philosopher eat again while a neighbour has been hungry "
   "for longer.")
qa("How does dp_deadlock detect the deadlock? Is it a general detector?",
   "The main thread checks every 20 ms whether every philosopher holds its left chopstick and "
   "not its right one. Then all chopsticks are taken and nobody can get a second one. It "
   "recognises only this one deadlock. A general detector would search for a cycle in a "
   "resource-allocation graph.")
qa("Why is there a pause between the two chopsticks?",
   "To make the bad order of events happen on every run. Without the pause the deadlock "
   f"appeared in only {dead[0]['deadlocks']} of {dead[0]['runs']} runs, which also shows why "
   "such a bug is easy to miss in testing.")
qa("How do you know your programs are correct?",
   "Each program checks its own result. The bounded buffer counts every item and fails if one "
   "is lost or consumed twice. The philosophers program fails if two neighbours ever eat "
   f"together or if somebody does not finish. On top of that there are {TESTS['total']} tests: "
   "normal runs, edge cases such as a buffer of one slot or two philosophers, bad input, and "
   "stress runs with 200,000 items and 100,000 meals.")
qa("Why is Mesa faster in your results, and why not with one slot?",
   "Under Hoare every signal that wakes a thread also puts the signaller to sleep and wakes "
   "it later, so there are more context switches. With one slot the buffer is always full or "
   "empty, so a Mesa signaller that keeps the monitor can rarely use it. That second part is "
   "our guess. Also, semaphores cost more than a mutex, so the times do not measure the rule "
   "alone.")
qa("Does C enforce your monitor?",
   "No. Nothing stops code from touching the shared data without calling `monitor_enter`, or "
   "from forgetting `monitor_exit`. In a language with built-in monitors the compiler does "
   "this. It is a limitation we state.")
qa("Is the visualizer running your C code?",
   "Only page 4 is. Pages 1 to 3 run a small simulator written in Python, because real "
   "threads cannot be stopped and stepped. The simulator follows the same rules, but it shows "
   "what can happen, not what a real run did.")
qa("What does pthread_cond_wait do exactly?",
   "It unlocks the mutex and puts the thread to sleep as one atomic step, and locks the mutex "
   "again before it returns. If the unlock and the sleep were separate, a signal could fall "
   "between them and be lost.")
qa("What would you improve with more time?",
   "A dining-philosophers monitor without starvation, the conditional wait with priorities "
   "from Section 6.7.3 of the textbook, a general deadlock detector, and the timings repeated "
   "on Linux without WSL 2.")
qa("Who wrote which part?",
   "Abdul Rehman: `monitor.h`, `monitor_pthread.c`, `bounded_buffer.c` and the visualizer. "
   "Aiman: `monitor_sem.c`, `dining_monitor.c` and `dining_deadlock.c`. Both: `util.c`, the "
   "Makefile, the tests, the report and the slides.")

sec("D5  Words to know")
k.table(doc, ["Word", "Meaning"], [
    ["Race condition", "The result depends on the order in which threads happen to run."],
    ["Critical section", "The code that touches shared data."],
    ["Mutual exclusion", "Only one thread at a time in its critical section."],
    ["Atomic", "Done as one step that cannot be interrupted half-way."],
    ["Semaphore", "A counter with a queue. wait (P) takes one or sleeps. signal (V) wakes one "
                  "or adds one."],
    ["Monitor", "Shared data plus the procedures that use it, with one thread inside at a time."],
    ["Entry queue", "Where threads wait to get into the monitor."],
    ["Condition variable", "A queue inside a monitor. wait sleeps and gives up the monitor. "
                           "signal wakes one sleeper."],
    ["Hoare rule", "Signal-and-wait: the woken thread runs at once."],
    ["Mesa rule", "Signal-and-continue: the signaller carries on and the woken thread queues "
                  "up again."],
    ["Re-check", "A woken thread finds its condition false again and waits a second time."],
    ["Bounded buffer", "A buffer with a fixed number of slots, shared by producers and consumers."],
    ["Deadlock", "Threads that each wait for something only another of them can release."],
    ["Starvation", "A thread that could run in principle, but is overtaken again and again."],
    ["Context switch", "The processor stops running one thread and starts running another."],
    ["Opaque type", "A type whose contents are hidden behind a pointer, as `monitor_t` is."],
], [3.6, 12.3])

doc.save(OUT)
print("saved", OUT.name)
to_pdf(OUT, OUT.with_suffix(".pdf"))

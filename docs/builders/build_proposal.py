"""Build docs/Topic05_Proposal.docx and its PDF.

    python docs/builders/build_proposal.py
"""
from pathlib import Path

import docx_kit as k

DOCS = Path(__file__).resolve().parent.parent
FIG = DOCS / "figures"
OUT = DOCS / "Topic05_Proposal.docx"

doc = k.new_document("Project Proposal: Monitors (Topic 05)",
                     "Muhammad Abdul Rehman Nosherwani, Aiman Aslam")
k.page_numbers(doc, "CS-330 Operating Systems | Topic 05: Monitors | Project Proposal")

k.cover(
    doc,
    kicker="CS-330 OPERATING SYSTEMS  |  SEMESTER PROJECT  |  PROJECT PROPOSAL",
    title="Monitors",
    subtitle="A monitor with condition variables, a monitor built from semaphores "
             "and a dining-philosophers monitor, implemented in C",
    topic_line="Topic 05  |  Group 17",
    members=[["Muhammad Abdul Rehman Nosherwani", "526615"],
             ["Aiman Aslam", "529792"]],
    facts=[("Course Instructor", "Dr. Sana Nasim"),
           ("Lab Engineer", "Mr. Muhammad Ali"),
           ("Department / Batch", "BS Artificial Intelligence 2024")],
    date_text="December 2026",
)

# ---------------------------------------------------------------------------
k.h1(doc, "1. Introduction")
k.para(doc,
       "Threads that share data can corrupt it when their steps interleave. The low-level tools "
       "for this problem, mutex locks and semaphores, work, but they depend on the programmer "
       "calling `wait()` and `signal()` in exactly the right places. One slip causes a race "
       "condition or a deadlock that appears only on some runs, which makes it hard to find.")
k.para(doc,
       "A **monitor** is a higher-level synchronization construct, described in Section 6.7 of "
       "the course textbook [1]. It packages shared data together with the procedures that use "
       "it and allows only one thread to be active inside at a time. **Condition variables** let "
       "a thread inside the monitor sleep until the state it needs is reached. Monitors are not "
       "covered in our lectures or labs, so in this project we will study them from the "
       "textbook, build them in C and demonstrate them to the class.")

k.h1(doc, "2. Problem Statement")
k.para(doc,
       "The project allocation list gives this core requirement for Topic 5: *\"Implement a "
       "monitor with condition variables, a dining-philosophers monitor and a monitor built "
       "from semaphores. Demonstrate each with test runs.\"*")
k.para(doc,
       "C has no monitor keyword, so the monitor has to be built from what the operating system "
       "provides. It also has to be shown correct under real concurrency, where a wrong program "
       "can still pass most of its runs. Our testing therefore cannot rely on reading the "
       "output by eye.")

k.h1(doc, "3. Objectives")
k.bullets(doc, [
    "Explain monitors, condition variables and the two signalling rules: signal-and-wait "
    "(Hoare) and signal-and-continue (Mesa).",
    "Implement a monitor with condition variables in C on POSIX threads.",
    "Implement a second monitor using only semaphores, following Section 6.7.2 of the textbook.",
    "Implement the dining-philosophers monitor of Section 7.1.3 and show that it prevents the "
    "deadlock of the plain semaphore solution.",
    "Test every program with normal and edge-case inputs, and make each program check its own "
    "result.",
    "As an extension, build an interactive visualizer that shows a monitor working one step at "
    "a time.",
], numbered=True)

k.h1(doc, "4. Scope")
k.table(doc, ["Part", "What it includes"], [
    ["Core requirement",
     "A monitor with condition variables; a monitor built from semaphores; a "
     "dining-philosophers monitor; a bounded-buffer monitor used as the test workload; test "
     "runs for each."],
    ["Extension",
     "A Streamlit visualizer with a step-by-step simulation of a monitor and of the "
     "dining-philosophers deadlock and its fix. A measured comparison of the two signalling "
     "rules on the same workload."],
    ["Outside the scope",
     "A starvation-free dining-philosophers solution (the textbook monitor is deadlock-free "
     "but a philosopher can still starve; we will report this as a limitation). "
     "Priority-ordered conditional wait (Section 6.7.3). Any kernel-level code."],
], [3.6, 12.3])

k.h1(doc, "5. Proposed Design")
k.para(doc,
       "The main idea is **one interface with two implementations**. A header file, "
       "`monitor.h`, will declare the operations a monitor needs: enter, exit, wait, signal "
       "and broadcast. One source file will implement them with a pthread mutex and pthread "
       "condition variables. A second will implement them with semaphores only, using the "
       "textbook's `mutex`, `next` and `x_sem` construction. The demo programs will be written "
       "once against the header and linked with either implementation, so the same test code "
       "exercises both monitors.")
k.figure(doc, FIG / "diagram_architecture.png",
         "Figure 1: Planned structure of the code. Arrows mean \"is built on\".", 13.6)
k.para(doc,
       "A fifth program will solve the dining-philosophers problem with one semaphore per "
       "chopstick and no monitor. It is expected to deadlock. Its main thread will act as a "
       "deadlock detector and print the circular wait, so the class can see the problem that "
       "the monitor removes.")

k.h1(doc, "6. Tools and Environment")
k.bullets(doc, [
    "**Language:** C (C11), compiled with `gcc` through a Makefile.",
    "**Libraries:** POSIX threads and POSIX semaphores only. Nothing else has to be installed.",
    "**Platform:** Ubuntu, with no root access needed to build or run.",
    "**Visualizer (extension only):** Python 3 with Streamlit and Plotly.",
])

k.h1(doc, "7. Testing Plan")
k.para(doc,
       "Every program will check its own invariants after its threads finish and report the "
       "result through its exit status (pass, fail, deadlock detected, invalid arguments). A "
       "shell script will run all cases and compare each exit status with the expected one.")
k.table(doc, ["Program", "Planned test cases", "Checked automatically"], [
    ["Bounded buffer (both monitors)",
     "typical run; buffer of one slot; one producer with many consumers; many producers with "
     "one consumer; zero items; stress run with no delays; invalid capacity",
     "every item consumed exactly once; count never outside 0..capacity; all threads stop"],
    ["Dining philosophers (both monitors)",
     "5 philosophers; 2 and 3 philosophers; no thinking time; zero meals; stress run with 50 "
     "philosophers; invalid input",
     "no chopstick used by two philosophers; all meals eaten; at most n/2 eating together"],
    ["Dining philosophers without a monitor",
     "5 philosophers; 2 philosophers; invalid input",
     "the deadlock is detected and the cycle printed"],
], [4.0, 6.6, 5.3])

k.h1(doc, "8. Deliverables")
k.table(doc, ["File", "Contents"], [
    ["`Topic05_Code.zip`", "C source, Makefile, test script, sample output, README, visualizer"],
    ["`Topic05_Report.pdf`", "Report of 6 to 10 pages in the required section order"],
    ["`Topic05_Slides.pptx`", "10 to 12 slides for a 15-minute presentation with a live demo"],
], [4.6, 11.3])

k.h1(doc, "9. Work Plan and Division of Work")
k.table(doc, ["Week", "Activity", "Responsible"], [
    ["1", "Study textbook Sections 6.7, 7.1.3 and 8.3. Agree on the interface in `monitor.h`. "
          "Write this proposal.", "Both"],
    ["2", "Monitor with condition variables and the bounded-buffer demo.",
     "Abdul Rehman"],
    ["2", "Monitor built from semaphores, dining-philosophers monitor and the deadlock demo.",
     "Aiman"],
    ["3", "Test script, edge cases and README.", "Both"],
    ["3", "Streamlit visualizer.", "Abdul Rehman"],
    ["4", "Measurements, report, slides, demo rehearsal and a backup screen recording.", "Both"],
], [1.5, 10.9, 3.5])
k.para(doc,
       "Both members will review each other's code, because either of us can be asked to "
       "explain or change any part of it during the presentation.")

k.h1(doc, "10. Expected Outcomes")
k.bullets(doc, [
    "Five small C programs that build with one `make` command and demonstrate each part of "
    "the core requirement.",
    "A test log showing that both monitors keep their invariants under normal, edge-case and "
    "stress inputs, and that the solution without a monitor deadlocks.",
    "Measurements that show the practical difference between the Hoare and Mesa signalling "
    "rules.",
    "A visual, step-by-step explanation of monitors that we can use in the live demo.",
])

k.h1(doc, "References")
for ref in [
    "[1] A. Silberschatz, P. B. Galvin and G. Gagne, *Operating System Concepts*, 10th ed. "
    "Wiley, 2018. Section 6.7 (Monitors), Section 6.7.2 (Implementing a Monitor Using "
    "Semaphores), Section 7.1.3 (The Dining-Philosophers Problem), Section 8.3 (Deadlock "
    "Characterization).",
    "[2] C. A. R. Hoare, \"Monitors: An Operating System Structuring Concept,\" "
    "*Communications of the ACM*, vol. 17, no. 10, pp. 549-557, 1974.",
    "[3] B. W. Lampson and D. D. Redell, \"Experience with Processes and Monitors in Mesa,\" "
    "*Communications of the ACM*, vol. 23, no. 2, pp. 105-117, 1980.",
    "[4] Linux manual pages: `pthread_cond_wait(3)`, `sem_wait(3)`, `sem_overview(7)`.",
]:
    k.para(doc, ref, size=10, after=3)

doc.save(OUT)
print("saved", OUT.name)
k.to_pdf(OUT, OUT.with_suffix(".pdf"))

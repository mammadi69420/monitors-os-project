# CS-330 Operating Systems - Semester Project - Topic 05: Monitors
#
#   make          build all five programs into ./build
#   make test     build, then run the whole test suite
#   make clean    remove ./build and test output
#
# Needs only gcc and the standard pthread library (Ubuntu: build-essential).

CC       = gcc
CFLAGS  ?= -std=c11 -Wall -Wextra -O2
CFLAGS  += -pthread -D_POSIX_C_SOURCE=200809L -Isrc

BUILD   = build
COMMON  = src/util.c
HEADERS = src/monitor.h src/util.h

PROGRAMS = $(BUILD)/bb_cv $(BUILD)/bb_sem \
           $(BUILD)/dp_cv $(BUILD)/dp_sem \
           $(BUILD)/dp_deadlock

.PHONY: all test clean

all: $(PROGRAMS)

$(BUILD):
	mkdir -p $(BUILD)

# Demo 1: bounded-buffer monitor, on each monitor implementation
$(BUILD)/bb_cv: src/bounded_buffer.c src/monitor_pthread.c $(COMMON) $(HEADERS) | $(BUILD)
	$(CC) $(CFLAGS) -o $@ src/bounded_buffer.c src/monitor_pthread.c $(COMMON)

$(BUILD)/bb_sem: src/bounded_buffer.c src/monitor_sem.c $(COMMON) $(HEADERS) | $(BUILD)
	$(CC) $(CFLAGS) -o $@ src/bounded_buffer.c src/monitor_sem.c $(COMMON)

# Demo 2: dining-philosophers monitor, on each monitor implementation
$(BUILD)/dp_cv: src/dining_monitor.c src/monitor_pthread.c $(COMMON) $(HEADERS) | $(BUILD)
	$(CC) $(CFLAGS) -o $@ src/dining_monitor.c src/monitor_pthread.c $(COMMON)

$(BUILD)/dp_sem: src/dining_monitor.c src/monitor_sem.c $(COMMON) $(HEADERS) | $(BUILD)
	$(CC) $(CFLAGS) -o $@ src/dining_monitor.c src/monitor_sem.c $(COMMON)

# Comparison: dining philosophers without a monitor (deadlocks)
$(BUILD)/dp_deadlock: src/dining_deadlock.c $(COMMON) src/util.h | $(BUILD)
	$(CC) $(CFLAGS) -o $@ src/dining_deadlock.c $(COMMON)

test: all
	bash tests/run_tests.sh

clean:
	rm -rf $(BUILD) tests/output

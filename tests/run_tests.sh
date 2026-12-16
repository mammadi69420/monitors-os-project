#!/usr/bin/env bash
# run_tests.sh - run every program with normal and edge-case inputs.
#
# Each program verifies its own result and reports it through its exit
# status, so a test passes when the status matches what we expect:
#     0  = PASS (invariants held, every thread finished)
#     2  = deadlock detected        (expected for dp_deadlock)
#     64 = invalid arguments        (expected for the bad-input tests)
#
# Usage:  bash tests/run_tests.sh        (or: make test)
# Output of every run is saved in tests/output/<test name>.txt

BIN="${BIN:-build}"
OUT="tests/output"
LIMIT=60            # seconds before a run is declared hung
mkdir -p "$OUT"

pass=0
fail=0

# run_test <name> <expected exit status> <command...>
run_test() {
    local name="$1" expect="$2"
    shift 2
    timeout "$LIMIT" "$@" > "$OUT/$name.txt" 2>&1
    local got=$?
    if [ "$got" -eq "$expect" ]; then
        printf '  PASS  %-28s %s\n' "$name" "$*"
        pass=$((pass + 1))
    else
        printf '  FAIL  %-28s %s   (exit %d, expected %d)\n' "$name" "$*" "$got" "$expect"
        fail=$((fail + 1))
    fi
}

for impl in cv sem; do
    echo "== Bounded-buffer monitor (bb_$impl) =="
    run_test "bb_${impl}_typical"       0 "$BIN/bb_$impl" -p 3 -c 2 -n 8  -b 4 -d 5
    run_test "bb_${impl}_capacity1"     0 "$BIN/bb_$impl" -p 4 -c 4 -n 25 -b 1 -d 1
    run_test "bb_${impl}_1prod_8cons"   0 "$BIN/bb_$impl" -p 1 -c 8 -n 40 -b 3 -d 1
    run_test "bb_${impl}_8prod_1cons"   0 "$BIN/bb_$impl" -p 8 -c 1 -n 10 -b 2 -d 1
    run_test "bb_${impl}_zero_items"    0 "$BIN/bb_$impl" -p 2 -c 2 -n 0  -b 2
    run_test "bb_${impl}_stress"        0 "$BIN/bb_$impl" -p 4 -c 4 -n 50000 -b 8 -d 0 -q
    run_test "bb_${impl}_bad_capacity" 64 "$BIN/bb_$impl" -b 0
done

for impl in cv sem; do
    echo "== Dining-philosophers monitor (dp_$impl) =="
    run_test "dp_${impl}_classic5"      0 "$BIN/dp_$impl" -n 5  -m 3   -t 10 -e 10
    run_test "dp_${impl}_two"           0 "$BIN/dp_$impl" -n 2  -m 5   -t 5  -e 5
    run_test "dp_${impl}_three"         0 "$BIN/dp_$impl" -n 3  -m 5   -t 5  -e 5
    run_test "dp_${impl}_no_thinking"   0 "$BIN/dp_$impl" -n 5  -m 20  -t 0  -e 2
    run_test "dp_${impl}_zero_meals"    0 "$BIN/dp_$impl" -n 5  -m 0
    run_test "dp_${impl}_stress"        0 "$BIN/dp_$impl" -n 50 -m 2000 -t 0 -e 0 -q
    run_test "dp_${impl}_one_phil"     64 "$BIN/dp_$impl" -n 1
done

echo "== Dining philosophers without a monitor (dp_deadlock) =="
run_test "dp_deadlock_five"             2 "$BIN/dp_deadlock" -n 5 -m 3 -h 50
run_test "dp_deadlock_two"              2 "$BIN/dp_deadlock" -n 2 -m 3 -h 50
run_test "dp_deadlock_bad_input"       64 "$BIN/dp_deadlock" -n 1

echo
echo "passed: $pass   failed: $fail"
[ "$fail" -eq 0 ]

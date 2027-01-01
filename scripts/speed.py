# Copyright (C) 2026 Faltiy
# SPDX-License-Identifier: GPL-3.0-only

"""Compares the speed of two engines that search the same tree.

    python scripts/speed.py NEW.exe OLD.exe [--depth 9] [--runs 15] [--core N]

Both run `bench` in turn, after one discarded run each, and every run of NEW is compared with the
run of OLD next to it. Trust the CPU cost over the wall time: waiting for a busy computer does not
count towards it. It is counted in cycles on Windows, which also cancels out most changes in clock
speed, and in seconds elsewhere. Other programs still slow the engines down through shared caches
and cores, so an idle computer gives the narrowest range.

Exits with 1 if the node counts differ, because then the speeds cannot be compared this way.
"""

import argparse
import ctypes
import os
import re
import subprocess
import sys
from math import comb
from statistics import median

WINDOWS = os.name == "nt"
BUSY_PERCENT = 20


def run(exe, depth):
    """Node count, milliseconds searched, CPU cost and peak memory in MB of one `bench`."""
    p = subprocess.Popen([exe, "bench", str(depth)], stdout=subprocess.PIPE, text=True)
    out = p.stdout.read()
    if WINDOWS:
        p.wait()
        cost, peak = windows_usage(int(p._handle))
    else:
        _, status, usage = os.wait4(p.pid, 0)
        p.returncode = os.waitstatus_to_exitcode(status)
        cost = usage.ru_utime + usage.ru_stime
        peak = usage.ru_maxrss / (1024 * 1024 if sys.platform == "darwin" else 1024)
    found = re.match(r"Nodes searched\s*: (\d+)\s+Total time \(ms\)\s*: (\d+)", out)
    if p.returncode != 0 or not found:
        raise SystemExit(f"{exe} bench {depth} failed with status {p.returncode}: {out[:200]!r}")
    return int(found[1]), max(int(found[2]), 1), cost, peak


def windows_usage(handle):
    class Memory(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_ulong), ("faults", ctypes.c_ulong)] + [
            (name, ctypes.c_size_t)
            for name in ("peak", "now", "a", "b", "c", "d", "pagefile", "peak_pagefile")
        ]

    kernel = ctypes.windll.kernel32
    cycles = ctypes.c_ulonglong()
    memory = Memory(cb=ctypes.sizeof(Memory))
    h = ctypes.c_void_p(handle)
    if not kernel.QueryProcessCycleTime(h, ctypes.byref(cycles)):
        raise SystemExit("could not read the cycle count")
    if not kernel.K32GetProcessMemoryInfo(h, ctypes.byref(memory), memory.cb):
        raise SystemExit("could not read the peak memory")
    return cycles.value, memory.peak / 1024 / 1024


def cpu_times():
    """Idle and total processor time so far, over all cores, or None if the system does not say."""
    if WINDOWS:
        idle, kernel, user = (ctypes.c_ulonglong() for _ in range(3))
        ctypes.windll.kernel32.GetSystemTimes(*(ctypes.byref(t) for t in (idle, kernel, user)))
        return idle.value, kernel.value + user.value  # Kernel time includes idle time.
    try:
        with open("/proc/stat") as f:
            t = [int(x) for x in f.readline().split()[1:9]]
        return t[3] + t[4], sum(t)
    except OSError:
        return None


def others_percent(before, after):
    """How busy the computer was, in percent, leaving out the one core that the engine uses."""
    busy = 1 - (after[0] - before[0]) / max(after[1] - before[1], 1)
    cores = os.cpu_count() or 1
    return max(0.0, 100 * (busy * cores - 1) / max(cores - 1, 1))


def pin(core):
    """Keeps this process, and so the engines it starts, on one logical processor."""
    if WINDOWS:
        kernel = ctypes.windll.kernel32
        kernel.GetCurrentProcess.restype = ctypes.c_void_p
        ok = kernel.SetProcessAffinityMask(
            ctypes.c_void_p(kernel.GetCurrentProcess()), ctypes.c_size_t(1 << core)
        )
        if not ok:
            raise SystemExit(f"cannot run on core {core}")
    elif hasattr(os, "sched_setaffinity"):
        os.sched_setaffinity(0, {core})
    else:
        raise SystemExit("--core is not supported on this system")


def median_range(values):
    """Bounds that hold the true median at least 95% of the time, whatever the distribution.

    With fewer than 6 values nothing reaches 95%, and this is the whole range.
    """
    v = sorted(values)
    n, k, tail = len(v), 0, 0.0
    while k < n // 2:
        tail += comb(n, k) / 2**n
        if tail > 0.025:
            break
        k += 1
    k = max(k, 1)
    return v[k - 1], v[n - k]


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("new")
    parser.add_argument("old")
    parser.add_argument("--depth", type=int, default=9)
    parser.add_argument("--runs", type=int, default=15, help="pairs of runs that count")
    parser.add_argument("--core", type=int, help="pin the engines to this logical processor")
    args = parser.parse_args()
    if args.runs < 1 or args.depth < 1:
        parser.error("--runs and --depth must be at least 1")
    if args.core is not None:
        pin(args.core)

    exes = {"new": os.path.abspath(args.new), "old": os.path.abspath(args.old)}
    nodes = {name: run(exe, args.depth)[0] for name, exe in exes.items()}
    if nodes["new"] != nodes["old"]:
        print(f"The node counts differ: new {nodes['new']}, old {nodes['old']}.")
        print("They search different trees, so compare them with scripts/match.py instead.")
        return 1

    rows = {"new": [], "old": []}
    before = cpu_times()
    for i in range(args.runs):
        for name in ("new", "old") if i % 2 else ("old", "new"):
            rows[name].append(run(exes[name], args.depth))
    after = cpu_times()

    unit = "M cycles" if WINDOWS else "CPU ms"
    scale = 1e-6 if WINDOWS else 1e3
    print(f"{nodes['new']} nodes at depth {args.depth}, {args.runs} runs each")
    for name in ("new", "old"):
        _, ms, cost, peak = zip(*rows[name])
        print(
            f"{name}: {nodes[name] / min(ms) / 1000:.2f} M nodes/s best, "
            f"{nodes[name] / median(ms) / 1000:.2f} median; "
            f"{median(cost) * scale:.0f} {unit} median; peak {max(peak):.0f} MB"
        )
    for label, column in (("CPU cost", 2), ("wall time", 1)):
        ratios = [o[column] / max(n[column], 1e-9) for n, o in zip(rows["new"], rows["old"])]
        low, high = median_range(ratios)
        print(f"new is {median(ratios):.3f}x as fast by {label} (95%: {low:.3f} to {high:.3f})")
    if before and after:
        busy = others_percent(before, after)
        print(f"Other programs used {busy:.0f}% of the other cores.")
        if busy > BUSY_PERCENT:
            print("WARNING: the computer was busy. Repeat on an idle one before claiming a small gain.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

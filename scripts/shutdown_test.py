# Copyright (C) 2026 Faltiy
# SPDX-License-Identifier: GPL-3.0-only

"""Checks that the built engine ends quickly and cleanly however it is told to stop.

Usage: python scripts/shutdown_test.py [path to the engine]

Each case runs with one thread and with two. It starts a search with no limit and then stops the engine in one way:
`quit`, end of input, a closed stdout, Ctrl+C, or a killed process.
"""

import os
import signal
import subprocess
import sys
import time

WINDOWS = os.name == "nt"
LIMIT_MS = 100
RUNS = 10
STATUS_CONTROL_C_EXIT = 0xC000013A


def start(engine, threads):
    """An engine that has begun an endless search."""
    p = subprocess.Popen([engine], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    p.stdin.write(b"setoption name Threads value %d\ngo infinite\n" % threads)
    p.stdin.flush()
    if not p.stdout.readline().startswith(b"info depth 1 "):
        raise SystemExit("the search did not start")
    return p


def by_quit(p):
    p.stdin.write(b"quit\n")
    p.stdin.flush()


def by_end_of_input(p):
    p.stdin.close()


def by_closed_stdout(p):
    # The engine notices when it next writes. `isready` makes that happen at once.
    p.stdout.close()
    p.stdin.write(b"isready\n")
    p.stdin.flush()


def by_ctrl_c(p):
    if WINDOWS:
        import ctypes

        # Sent to every process on this console, so `main` runs this file again on its own one.
        if not ctypes.windll.kernel32.GenerateConsoleCtrlEvent(0, 0):
            raise SystemExit("could not send Ctrl+C")
    else:
        p.send_signal(signal.SIGINT)


def by_kill(p):
    p.kill()


# Ctrl+C ends the process through the system's own handler, so its exit status is the system's.
CTRL_C_STATUS = STATUS_CONTROL_C_EXIT if WINDOWS else -signal.SIGINT
CASES = [
    ("quit", by_quit, 0),
    ("end of input", by_end_of_input, 0),
    ("closed stdout", by_closed_stdout, 0),
    ("Ctrl+C", by_ctrl_c, CTRL_C_STATUS),
    ("killed", by_kill, None),
]


def run_case(engine, threads, name, stop, want):
    name = f"{name}, {threads} thread{'s' if threads > 1 else ''}"
    slowest = 0.0
    for _ in range(RUNS):
        p = start(engine, threads)
        try:
            began = time.perf_counter()
            stop(p)
            try:
                code = p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                return f"FAILED {name}: still running after 5 s"
            slowest = max(slowest, (time.perf_counter() - began) * 1000)
            errors = p.stderr.read()
            if errors:
                return f"FAILED {name}: wrote to stderr: {errors!r}"
            if want is not None and code != want:
                return f"FAILED {name}: exit status {code:#x}, not {want:#x}"
        finally:
            p.kill()
            p.wait()
    if slowest >= LIMIT_MS:
        return f"FAILED {name}: took {slowest:.0f} ms"
    return f"ok {name}: at most {slowest:.0f} ms in {RUNS} runs"


def main():
    args = sys.argv[1:]
    own_console = "--own-console" in args
    args = [a for a in args if a != "--own-console"]
    default = "bloodchess.exe" if WINDOWS else "bloodchess"
    engine = args[0] if args else os.path.join(os.path.dirname(__file__), "..", default)
    engine = os.path.abspath(engine)
    if not os.path.isfile(engine):
        raise SystemExit(f"no engine at {engine}; build it first")

    if WINDOWS and not own_console:
        command = [sys.executable, os.path.abspath(__file__), "--own-console", engine]
        done = subprocess.run(command, creationflags=subprocess.CREATE_NO_WINDOW, capture_output=True, text=True)
        print(done.stdout + done.stderr, end="")
        return done.returncode

    if WINDOWS:
        import ctypes

        # A parent may have switched Ctrl+C off, which children inherit. Switch it back on, and
        # let this process itself live through it.
        ctypes.windll.kernel32.SetConsoleCtrlHandler(None, False)
        signal.signal(signal.SIGINT, lambda *_: None)

    results = [run_case(engine, threads, *case) for threads in (1, 2) for case in CASES]
    print("\n".join(results))
    return int(any(r.startswith("FAILED") for r in results))


if __name__ == "__main__":
    sys.exit(main())

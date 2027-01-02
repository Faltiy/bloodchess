# Copyright (C) 2026 Faltiy
# SPDX-License-Identifier: GPL-3.0-only

"""Sends the built engine random, hostile UCI input and checks that it copes.

Usage: python scripts/uci_fuzz.py [engine] [--scenarios 1000] [--seed 0] [--jobs 4] [--timeout 2]

Each scenario starts the engine, plays a random mix of the cases below and ends it in a random
way. It fails if the engine crashes, writes to stderr, stays silent for longer than --timeout,
answers a `go` with an illegal move or not at all, or ends up in the wrong position.

A scenario's commands depend only on its seed, so `--seed N --scenarios 1` sends them again.
The timing differs a little from run to run.

A quarter of the scenarios play Chess960 from shuffled first ranks.

Legal moves come from a second, calm process of the same engine (`go perft 1`), whose move
generator has its own tests. It gets only the `position` commands, one at a time.
"""

import argparse
import concurrent.futures
import os
import queue
import random
import subprocess
import sys
import threading
import time

from diff_fuzz import shuffled_start

LONG_GAME_PLIES = 1000
# Clearing a table of 1 GB can take over a second by itself.
BIG_HASH_TIMEOUT = 15
big_hash = threading.Lock()

FENS = [
    "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
    "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
    "n1n5/PPPk4/8/8/8/8/4Kppp/5N1N b - - 0 1",
    "4k3/8/8/8/8/2N5/1B6/4K3 w - - 99 120",
    "7k/5Q2/6K1/8/8/8/8/8 b - - 0 1",  # stalemate
    "R5k1/5ppp/8/8/8/8/8/4K3 b - - 1 1",  # checkmate
    "8/8/8/4k3/8/4K3/8/8 w - - 0 1",  # dead draw
]
BAD_POSITIONS = [
    b"position", b"position fen", b"position junk", b"position moves e2e4", b"position fen moves e2e4",
    b"position fen 8/8/8/8/8/8/8/8 w - - 0 1", b"position fen kkkkkkkk/8/8/8/8/8/8/KKKKKKKK w - - 0 1",
    b"position fen 9/9/9/9/9/9/9/9 w - - 0 1", b"position startpos moves e2e5", b"position startpos moves",
    b"position startpos moves e2e4 e2e4", b"position startpos moves \xff\xfe e2e4", b"position startpos junk",
    b"position fen rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 99999999999999999999 1",
    b"position fen 8/8/8/4k3/8/8/4P3/4K3 w - - 0 0", b"position fen 4k3/8/8/8/8/8/8/4K2R w KQkq - 0 1",
    b"position fen 4k3/8/8/8/8/4P3/8/4K3 b - e3 0 1",
]
CHESS960 = b"setoption name UCI_Chess960 value "
BAD_OPTIONS = [
    b"setoption name Threads value 0", b"setoption name Threads value 1", b"setoption name Threads value 2",
    b"setoption name Threads value x", b"setoption name Threads",
    b"setoption", b"setoption name", b"setoption name value", b"setoption value 3", b"setoption name Hash",
    b"setoption name Hash value", b"setoption name Hash value x", b"setoption name Hash value -5",
    b"setoption name Hash value 0", b"setoption name Hash value 1", b"setoption name Hash value 1 2",
    b"setoption name Nonsense value 1", b"setoption name Clear Hash", b"setoption name clear   hash value 9",
    b"setoption name Move Overhead value -1", b"setoption name Move Overhead value 99999999999999999999999",
    b"setoption name ContemptElo value -99999999999999999999999", b"setoption name ContemptElo value --1",
    b"setoption name ContemptElo value 150", b"setoption name ContemptElo value -", b"setoption name ContemptElo value 0",
    b"setoption name Personality value Aggressive", b"setoption name Personality value solid",
    b"setoption name Use MCTS value true", b"setoption name Use MCTS", b"setoption name Use MCTS value false",
    b"setoption name Personality value x", b"setoption name Personality", b"setoption name Personality value Standard",
    b"setoption name Move Overhead value 0", b"setoption name \xff\xc3 value \xff",
    b"setoption name EvalFile", b"setoption name EvalFile value", b"setoption name EvalFile value <empty>",
    b"setoption name EvalFile value no such file.net", b"setoption name EvalFile value .",
    b"setoption name EvalFile value \xff\x00", b"setoption name EvalFile value " + os.fsencode(os.path.abspath(__file__)),
    b"setoption name UCI_Chess960", b"setoption name UCI_Chess960 value x", b"setoption name UCI_Chess960 value false",
    b"setoption name MultiPV", b"setoption name MultiPV value x", b"setoption name Ponder value true",
    b"setoption name BookFile", b"setoption name BookFile value", b"setoption name BookFile value <empty>",
    b"setoption name BookFile value no such file.bin", b"setoption name BookFile value .",
    b"setoption name SyzygyPath", b"setoption name SyzygyPath value .;;no such folder", b"setoption name SyzygyPath value <empty>",
    b"setoption name BookFile value \xff\x00", b"setoption name BookFile value " + os.fsencode(os.path.abspath(__file__)),
]
GARBAGE = [
    b"", b"   ", b"\t", b"hello", b"UCI", b"stop", b"stop", b"ponderhit", b"uci uci", b"go perft x",
    b"go perft 0", b"go perft 99", b"perft -1", b"eval", b"d", b"\x00", b"\xff\xfe\x00\x80", b"\xc3", b"bestmove e2e4",
    b"register later", b"debug on", b"quit now",
]
# These end by themselves, so no `stop` is sent.
FINITE_GO = [
    b"go depth 1", b"go depth 0", b"go depth -3", b"go depth 2", b"go nodes 0", b"go nodes 1", b"go nodes 3000",
    b"go nodes -1", b"go mate 1", b"go movetime 0", b"go movetime -100", b"go movetime 15", b"go wtime 0 btime 0",
    b"go wtime -5000 btime -5000 winc -1 binc -1", b"go wtime 1 btime 1 movestogo 0",
    b"go wtime 400 btime 400 movestogo 0", b"go wtime 400 btime 400 winc 0 binc 0 movestogo 1",
    b"go depth 2 nodes 99999999999999999999999 wtime x", b"go junk 5 movetime 10 junk",
]
# These may run for as long as the engine likes, so `stop` always follows.
ENDLESS_GO = [
    b"go infinite", b"go", b"go ponder wtime 1000 btime 1000", b"go depth", b"go nodes x", b"go depth 99999999999999999999",
    b"go movetime 99999999999999999999999", b"go wtime 99999999999999999999999 btime 99999999999999999999999",
    b"go wtime 9223372036854775807 btime 9223372036854775807 winc 18446744073709551615 binc 18446744073709551615",
    b"go infinite depth 1", b"go movestogo 0", b"go winc 5 binc 5", b"go perft",
]


class Failure(Exception):
    pass


class Engine:
    """An engine process whose output is read as it comes, so that it never blocks on a full pipe."""

    def __init__(self, path, timeout):
        self.timeout = timeout
        self.p = subprocess.Popen([path], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.lines = queue.Queue()
        self.errors = b""
        self.hang_up = False
        self.readers = [threading.Thread(target=f, daemon=True) for f in (self.read_out, self.read_err)]
        for t in self.readers:
            t.start()

    def read_out(self):
        for line in self.p.stdout:
            if self.hang_up:
                self.p.stdout.close()
                return
            self.lines.put(line.decode("utf-8", "replace").strip())
        self.lines.put(None)

    def read_err(self):
        self.errors = self.p.stderr.read()

    def send(self, data):
        try:
            self.p.stdin.write(data)
            self.p.stdin.flush()
        except OSError:
            self.died()

    def died(self):
        try:
            code = self.p.wait(self.timeout)
        except subprocess.TimeoutExpired:
            raise Failure("closed a pipe but kept running") from None
        self.readers[1].join(self.timeout)
        raise Failure(f"ended unasked with status {code:#x}, stderr {self.errors!r}")

    def until(self, wanted, timeout=None):
        """The lines up to and including the first one that starts with `wanted`."""
        timeout = timeout or self.timeout
        end = time.monotonic() + timeout
        got = []
        while True:
            try:
                line = self.lines.get(timeout=max(end - time.monotonic(), 0))
            except queue.Empty:
                raise Failure(f"no {wanted!r} within {timeout:g} s") from None
            if line is None:
                self.died()
            got.append(line)
            if line.startswith(wanted):
                return got

    def close_stdout(self):
        """Windows cannot close a pipe while it is being read, so the reading thread does it."""
        self.hang_up = True
        self.send(b"isready\n")
        self.readers[0].join(self.timeout)
        if self.readers[0].is_alive():
            raise Failure(f"no answer to isready within {self.timeout:g} s")

    def close(self):
        self.p.kill()
        self.p.wait()
        for t in self.readers:
            t.join()
        for pipe in (self.p.stdin, self.p.stdout, self.p.stderr):
            try:
                pipe.close()
            except OSError:
                pass


class Judge:
    """Knows the position after each command, and its legal moves."""

    def __init__(self, path):
        self.engine = Engine(path, 10)
        self.refused = False

    def use_chess960(self, on):
        """Counts from the next position. Castling is then the king taking its own rook."""
        self.engine.send(CHESS960 + (b"true" if on else b"false") + b"\n")

    def position(self, line):
        """Sends a command that sets the position. Returns the FEN and the legal moves, none after a refused FEN."""
        self.engine.send(line + b"\nd\ngo perft 1\n")
        got = self.engine.until("Fen: ")
        fen = got[-1][5:]
        if any(x.startswith("info string position ignored") for x in got):
            self.refused = True
        elif line.split()[:1] == [b"ucinewgame"] or line.split()[1:2] in ([b"startpos"], [b"fen"]):
            self.refused = False
        moves = [x.split(":")[0] for x in self.engine.until("Nodes: ") if ": " in x and not x.startswith(("Key", "Nodes"))]
        return fen, [] if self.refused else moves

    def bad_line(self, fen, lines):
        """The first of these lines of moves that is not legal from `fen`, or None. Forgets the position."""
        start = b"position fen " + fen.encode()
        for line in lines:
            self.engine.send(start + b" moves " + line.encode() + b"\n")
        self.engine.send(start + b"\nisready\n")
        if any(x.startswith("info string") for x in self.engine.until("readyok")):
            return next((x for x in lines if len(lines) == 1 or self.bad_line(fen, [x])), None)
        return None


def pieces(fen):
    """The piece letter on every square that has one."""
    squares = {}
    for row, text in enumerate(fen.split()[0].split("/")):
        file = 0
        for c in text:
            if c.isdigit():
                file += int(c)
            else:
                squares["abcdefgh"[file] + str(8 - row)] = c
                file += 1
    return squares


def castling(fen, legal):
    """The moves that castle in Chess960, where the king takes its own rook."""
    on = pieces(fen)
    return [m for m in legal if on.get(m[:2]) in ("K", "k") and on.get(m[2:4]) == {"K": "R", "k": "r"}[on[m[:2]]]]


def random_game(judge, rng, plies, calm, start=b"position startpos"):
    """A `position` command with up to `plies` random moves. A calm game avoids captures, to last. In
    Chess960 a side that can castle often does."""
    fen, legal = judge.position(start)
    moves = []
    while legal and len(moves) < plies:
        if calm:
            full = pieces(fen)
            legal = [m for m in legal if m[2:4] not in full] or legal
        rooks = castling(fen, legal)
        moves.append(rng.choice(rooks if rooks and rng.random() < 0.5 else legal))
        fen, legal = judge.position(f"position fen {fen} moves {moves[-1]}".encode())
    return start + b" moves " + " ".join(moves).encode(), len(moves)


def long_game(judge, rng):
    while True:
        line, plies = random_game(judge, rng, LONG_GAME_PLIES + rng.randrange(200), True)
        if plies >= LONG_GAME_PLIES:
            return line


def damaged_fen(rng, fen):
    fen = bytearray(fen.encode())
    for _ in range(rng.randint(1, 3)):
        at = rng.randrange(len(fen))
        what = rng.randrange(3)
        if what == 0:
            fen[at] = rng.choice(b"pnbrqkPNBRQK12345678/ -wbKQkqe36\xff")
        elif what == 1:
            del fen[at]
        else:
            fen.insert(at, rng.choice(b"pnbrqkPNBRQK12345678/ -9"))
    return b"position fen " + bytes(fen)


class Scenario:
    """One engine run. `log` holds everything sent, to show if it fails."""

    def __init__(self, path, judge, long_games, seed, timeout):
        self.rng = random.Random(seed)
        self.judge = judge
        self.long_games = long_games
        self.log = []
        # What each unanswered `go` may be answered with.
        self.owed = []
        self.uses_big_hash = self.rng.random() < 0.01
        self.chess960 = self.rng.random() < 0.25
        judge.use_chess960(self.chess960)
        self.fen, self.legal = judge.position(b"ucinewgame")
        self.engine = Engine(path, timeout)

    def send(self, *lines):
        data = b"".join(line + self.rng.choice([b"\n", b"\n", b"\r\n"]) for line in lines)
        self.log.append(data)
        self.engine.send(data)

    def pause(self):
        ms = self.rng.randint(1, 20)
        self.log.append(ms)
        time.sleep(ms / 1000)

    def bad_option(self):
        # The calm process does not see options, so Chess960 stays on.
        return self.rng.choice([x for x in BAD_OPTIONS if not (self.chess960 and x == CHESS960 + b"false")])

    def some_fen(self):
        return shuffled_start(self.rng) if self.chess960 and self.rng.random() < 0.7 else self.rng.choice(FENS)

    def set_position(self, line):
        self.fen, self.legal = self.judge.position(line)
        return line

    def any_position(self):
        rng = self.rng
        kind = rng.randrange(8)
        if kind < 2:
            line = b"position startpos"
        elif kind < 4:
            line = b"position fen " + self.some_fen().encode()
        elif kind < 5:
            line = rng.choice(BAD_POSITIONS)
        elif kind < 6:
            line = damaged_fen(rng, self.some_fen())
        elif kind < 7:
            line = b"ucinewgame"
        else:
            start = b"position fen " + self.some_fen().encode() if self.chess960 else b"position startpos"
            line, _ = random_game(self.judge, rng, rng.randrange(30), False, start)
        return self.set_position(line)

    def go(self, line):
        self.owed.append((line, self.fen, self.legal))
        return line

    def settle(self, timeout=None):
        """Checks every answer still owed, then that the engine is ready and in the right position."""
        for line, fen, legal in self.owed:
            got = self.engine.until("bestmove", timeout)
            shown = {x.split(" pv ")[1]: None for x in got if x.startswith("info depth") and " pv " in x}
            bad = self.judge.bad_line(fen, list(shown)) if shown else None
            if bad:
                raise Failure(f"showed an illegal line after {line!r} in {fen}: {bad}")
            best = got[-1].split()
            if len(best) not in (2, 4) or best[1] not in (legal or ["0000"]):
                raise Failure(f"answered {line!r} with {' '.join(best)!r} in {fen}")
            if len(best) == 4 and (best[2] != "ponder" or self.judge.bad_line(fen, [f"{best[1]} {best[3]}"])):
                raise Failure(f"wants to ponder on an illegal move: {' '.join(best)!r} in {fen}")
        if self.owed:
            # The judge was used for other positions. Bad commands must leave it in this one.
            refused = self.judge.refused
            self.judge.position(b"position fen " + self.fen.encode())
            if refused:
                self.judge.position(b"position fen")
        self.owed.clear()
        self.send(b"d", b"isready")
        got = self.engine.until("readyok", timeout)
        extra = [x for x in got if x.startswith("bestmove")]
        if extra:
            raise Failure(f"answered without being asked: {extra}")
        fens = [x[5:] for x in got if x.startswith("Fen: ")]
        # Random input may have asked for the position too.
        if set(fens) != {self.fen}:
            raise Failure(f"is in {fens}, not {self.fen}")

    # The cases.

    def burst(self):
        for _ in range(self.rng.randint(2, 6)):
            self.send(self.go(b"go infinite"))
            self.pause()
            self.send(b"stop")

    def change_right_after_stop(self):
        for _ in range(self.rng.randint(1, 4)):
            self.send(self.go(self.rng.choice(ENDLESS_GO)))
            self.pause()
            self.send(b"stop", self.any_position(), self.bad_option())

    def change_during_search(self):
        """What arrives during a search must wait, and must not be lost."""
        self.send(self.go(b"go infinite"))
        self.send(self.any_position(), self.bad_option(), b"stop")

    def ready_during_search(self):
        self.send(self.go(b"go infinite"), b"isready", b"isready")
        self.engine.until("readyok")
        self.engine.until("readyok")
        self.pause()
        self.send(b"stop")

    def finite(self):
        self.send(self.any_position())
        for _ in range(self.rng.randint(1, 3)):
            self.send(self.go(self.rng.choice(FINITE_GO)))

    def endless(self):
        self.send(self.any_position(), self.go(self.rng.choice(ENDLESS_GO)))
        self.pause()
        # Only `stop` ends these for sure: some are not pondering, and some have a long clock.
        self.send(*self.rng.choice([[b"stop"], [b"stop"], [b"ponderhit", b"stop"], [b"stop", b"ponderhit"]]))

    def ponder(self):
        """No answer may come before `ponderhit` or `stop`, even if the search is over long before."""
        self.send(self.any_position())
        for _ in range(self.rng.randint(1, 3)):
            limit = self.rng.choice([x for x in FINITE_GO if b"junk" not in x])[3:]
            self.send(self.go(b"go ponder " + limit))
            self.pause()
            self.send(b"isready")
            if any(x.startswith("bestmove") for x in self.engine.until("readyok")):
                raise Failure("answered while pondering")
            self.send(*self.rng.choice([[b"ponderhit"], [b"ponderhit"], [b"stop"], [b"ponderhit", b"stop"]]))
            self.settle()

    def several_lines(self):
        """`MultiPV` shows different moves, the best first, and no more than there are."""
        asked = self.rng.choice([2, 3, 256])
        self.send(self.any_position(), b"setoption name MultiPV value %d" % asked, b"go depth 2")
        got = self.engine.until("bestmove")
        for depth in ("1", "2"):
            shown = [x.split() for x in got if x.startswith(f"info depth {depth} ")]
            # A forced mate in every line can end the search at depth 1.
            if not shown and depth == "2":
                continue
            ranks = [int(x[x.index("multipv") + 1]) for x in shown]
            firsts = {x[x.index("pv") + 1] for x in shown}
            scores = [x[x.index("score") + 1 : x.index("score") + 3] for x in shown]
            # Mates are worth more than any centipawns, the quicker the better.
            worth = [int(n) if kind == "cp" else (1 if int(n) > 0 else -1) * (10**6 - abs(int(n))) for kind, n in scores]
            want = min(asked, len(self.legal))
            if ranks != list(range(1, want + 1)) or len(firsts) != want or worth != sorted(worth, reverse=True):
                raise Failure(f"showed wrong lines for MultiPV {asked} in {self.fen}: {got}")
        self.send(b"setoption name MultiPV value 1")

    def searchmoves(self):
        self.send(self.any_position())
        some = self.rng.sample(self.legal, min(len(self.legal), self.rng.randint(0, 3)))
        words = [m.encode() for m in some] + [b"a1a1", b"e9e4", b"\xff"][: self.rng.randint(1, 3)]
        self.rng.shuffle(words)
        line = b"go depth 2 searchmoves " + b" ".join(words)
        self.owed.append((line, self.fen, some))
        self.send(line)

    def options(self):
        self.send(*(self.bad_option() for _ in range(self.rng.randint(1, 8))))

    def garbage(self):
        for _ in range(self.rng.randint(1, 8)):
            if self.rng.random() < 0.7:
                self.send(self.rng.choice(GARBAGE))
            else:
                # The first byte keeps this from being a command.
                noise = self.rng.randbytes(self.rng.choice([1, 20, 5000]))
                self.send(b"~" + noise.replace(b"\n", b"").replace(b"\r", b""))

    def handshakes(self):
        n = self.rng.randint(2, 5)
        self.send(*[b"uci", b"isready"] * n)
        for _ in range(n):
            self.engine.until("uciok")
            self.engine.until("readyok")

    def play_long_game(self):
        self.send(self.set_position(self.rng.choice(self.long_games)), self.go(b"go nodes 3000"))

    def resize_hash(self):
        """The largest table takes a lot of memory, so only one scenario at a time may have it."""
        with big_hash:
            for mb in (b"0", b"1", b"1024", b"1"):
                self.send(b"setoption name Hash value " + mb, self.go(b"go depth 2"))
                self.settle(BIG_HASH_TIMEOUT)

    CASES = [burst, change_right_after_stop, change_during_search, ready_during_search, finite, finite, endless,
             searchmoves, options, garbage, handshakes, play_long_game, ponder, several_lines]

    def write_until_exit(self):
        """The engine notices a closed stdout only when it writes, and one write is not enough: on
        Linux, a process being started by another scenario holds a copy of the pipe for a moment."""
        p = self.engine.p
        end = time.monotonic() + self.engine.timeout
        while p.poll() is None and time.monotonic() < end:
            try:
                p.stdin.write(b"isready\n")
                p.stdin.flush()
            except OSError:
                return
            time.sleep(0.02)

    def finish(self):
        """Ends the engine, half of the time during a search."""
        if self.rng.random() < 0.5:
            self.send(b"go infinite")
            self.pause()
        way = self.rng.choice(["quit", "end of input", "closed stdout", "both pipes closed"])
        self.log.append(way)
        p = self.engine.p
        if way == "quit":
            self.engine.send(b"quit\n")
        elif way == "end of input":
            p.stdin.close()
        else:
            self.engine.close_stdout()
            if way == "closed stdout":
                self.write_until_exit()
            else:
                p.stdin.close()
        try:
            code = p.wait(self.engine.timeout)
        except subprocess.TimeoutExpired:
            raise Failure(f"still running {self.engine.timeout:g} s after: {way}") from None
        self.engine.readers[1].join(self.engine.timeout)
        if code != 0 or self.engine.errors:
            raise Failure(f"ended with status {code:#x}, stderr {self.engine.errors!r} after: {way}")

    def run(self):
        try:
            if self.chess960:
                self.send(CHESS960 + b"true", b"ucinewgame")
            # Half of the runs start with two threads. More would only slow a small machine down.
            if self.rng.random() < 0.5:
                self.send(b"setoption name Threads value 2")
            for _ in range(self.rng.randint(2, 5)):
                self.rng.choice(self.CASES)(self)
                self.settle()
            if self.uses_big_hash:
                self.resize_hash()
            self.finish()
        finally:
            self.engine.close()


def show(log):
    out = []
    for item in log:
        if isinstance(item, int):
            out.append(f"  (wait {item} ms)")
        elif isinstance(item, str):
            out.append(f"  (end: {item})")
        else:
            text = repr(item)
            out.append("  " + (text if len(text) < 400 else f"{text[:400]}... ({len(item)} bytes)"))
    return "\n".join(out)


def main():
    windows = os.name == "nt"
    default = os.path.join(os.path.dirname(__file__), "..", "bloodchess.exe" if windows else "bloodchess")
    parser = argparse.ArgumentParser(description="Sends the engine random, hostile UCI input.")
    parser.add_argument("engine", nargs="?", default=default)
    parser.add_argument("--scenarios", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=0, help="seed of the first scenario; the others count up from it")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--timeout", type=float, default=2, help="seconds the engine may stay silent")
    args = parser.parse_args()
    path = os.path.abspath(args.engine)
    if not os.path.isfile(path):
        raise SystemExit(f"no engine at {path}; build it first")
    if args.scenarios < 1 or args.jobs < 1:
        parser.error("--scenarios and --jobs must be at least 1")

    began = time.monotonic()
    judge = Judge(path)
    long_games = [long_game(judge, random.Random(i)) for i in range(3)]
    judge.engine.close()

    local = threading.local()
    judges = []
    failures = []
    commands = 0
    chess960 = 0
    lock = threading.Lock()

    def play(seed):
        nonlocal commands, chess960
        scenario = None
        try:
            if getattr(local, "judge", None) is None:
                local.judge = Judge(path)
                judges.append(local.judge)
            scenario = Scenario(path, local.judge, long_games, seed, args.timeout)
            scenario.run()
        except Failure as e:
            # The calm process may be the one that failed.
            if local.judge:
                local.judge.engine.close()
                local.judge = None
            with lock:
                failures.append(seed)
                print(f"FAILED seed {seed}: {e}\n{show(scenario.log) if scenario else ''}", flush=True)
        with lock:
            commands += sum(x.count(b"\n") for x in scenario.log if isinstance(x, bytes)) if scenario else 0
            chess960 += bool(scenario and scenario.chess960)

    seeds = range(args.seed, args.seed + args.scenarios)
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        list(pool.map(play, seeds))
    for j in judges:
        j.engine.close()

    took = time.monotonic() - began
    print(f"{'FAILED' if failures else 'ok'}: {args.scenarios - len(failures)} of {args.scenarios} scenarios passed, "
          f"{chess960} played Chess960, {commands} commands, {took:.0f} s")
    if failures:
        print("Failed seeds:", *sorted(failures))
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())

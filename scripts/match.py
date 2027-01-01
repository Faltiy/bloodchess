# Copyright (C) 2026 Faltiy
# SPDX-License-Identifier: GPL-3.0-only

"""Plays two engine builds against each other and says whether the new one is stronger.

    python scripts/match.py NEW.exe OLD.exe --nodes 20000
    python scripts/match.py NEW.exe OLD.exe --nodes 10000 --old-nodes 11500
    python scripts/match.py NEW.exe OLD.exe --tc 8+0.08 --elo1 10

Needs only Python. Every opening is a few random legal moves from the starting position that
the old build scores as roughly level, and is played twice with the colors swapped. The match
stops as soon as a sequential probability ratio test (SPRT) decides between `--elo0` and
`--elo1`, or after `--games` or `--minutes`.

`--nodes` gives the same games on a busy machine as on an idle one, but does not notice a change
in speed. If the new build searches fewer nodes per second, give the old one as many more with
`--old-nodes`, as it would have had in the same time. `--tc` (seconds + increment) does, and needs an idle machine.
Only engines with the debug commands `d` and `perft` work, because they supply the chess rules.
Exits with 0 if the new build is accepted, 1 if it is rejected, 2 if undecided, 3 if the match broke.
"""

import argparse
import math
import queue
import random
import subprocess
import sys
import threading
import time

REPLY_TIMEOUT = 60
KNIGHT = [(1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2)]
STRAIGHT = [(1, 0), (-1, 0), (0, 1), (0, -1)]
DIAGONAL = [(1, 1), (1, -1), (-1, 1), (-1, -1)]


class EngineError(Exception):
    pass


class Engine:
    def __init__(self, path, hash_mb):
        self.path = path
        self.proc = subprocess.Popen([path], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     text=True, bufsize=1)
        self.lines = queue.Queue()
        threading.Thread(target=self._pump, daemon=True).start()
        self.send("uci")
        self.until("uciok")
        self.send(f"setoption name Hash value {hash_mb}")
        self.new_game()

    def _pump(self):
        for line in self.proc.stdout:
            self.lines.put(line.strip())
        self.lines.put(None)

    def send(self, text):
        try:
            self.proc.stdin.write(text + "\n")
            self.proc.stdin.flush()
        except OSError as e:
            raise EngineError(f"{self.path} is gone: {e}") from e

    def until(self, prefix):
        """All lines up to and including the first that starts with `prefix`."""
        got = []
        while True:
            try:
                line = self.lines.get(timeout=REPLY_TIMEOUT)
            except queue.Empty:
                raise EngineError(f"{self.path} did not answer with '{prefix}'") from None
            if line is None:
                raise EngineError(f"{self.path} exited while '{prefix}' was expected")
            got.append(line)
            if line.startswith(prefix):
                return got

    def new_game(self):
        self.send("ucinewgame")
        self.send("isready")
        self.until("readyok")

    def position(self, moves):
        self.send("position startpos" + (" moves " + " ".join(moves) if moves else ""))

    def describe(self):
        """The FEN and the hash key of the current position."""
        self.send("d")
        got = self.until("Key:")
        fen = next(x for x in got if x.startswith("Fen:"))
        return fen[5:], got[-1][5:]

    def legal(self):
        self.send("perft 1")
        return [x.split(":")[0] for x in self.until("Time:") if x.endswith(": 1") and x[0] in "abcdefgh"]

    def go(self, limit):
        self.send("go " + limit)
        got = self.until("bestmove")
        score = None
        for line in got:
            words = line.split()
            # A bound is not the score, only what is known before the depth is searched again.
            if "score" in words and "lowerbound" not in words and "upperbound" not in words:
                i = words.index("score")
                score = (words[i + 1], int(words[i + 2]))
        return got[-1].split()[1], score

    def close(self):
        try:
            self.send("quit")
            self.proc.wait(timeout=5)
        except (EngineError, subprocess.TimeoutExpired):
            self.proc.kill()


def in_check(fen):
    """Whether the king of the side to move is attacked."""
    placement, side = fen.split()[:2]
    at = {}
    for row, rank in enumerate(placement.split("/")):
        file = 0
        for c in rank:
            if c.isdigit():
                file += int(c)
            else:
                at[file, 7 - row] = c
                file += 1
    king = "K" if side == "w" else "k"
    enemy = str.lower if side == "w" else str.upper
    x, y = next(s for s, p in at.items() if p == king)
    ahead = 1 if side == "w" else -1
    if any(at.get((x + dx, y + ahead)) == enemy("p") for dx in (-1, 1)):
        return True
    if any(at.get((x + dx, y + dy)) == enemy("n") for dx, dy in KNIGHT):
        return True
    for steps, sliders in ((STRAIGHT, "rq"), (DIAGONAL, "bq")):
        for dx, dy in steps:
            for n in range(1, 8):
                p = at.get((x + n * dx, y + n * dy))
                if p:
                    if p in [enemy(c) for c in sliders]:
                        return True
                    break
    return False


def bare(fen):
    """Too little material left for either side to mate."""
    pieces = sorted(c for c in fen.split()[0].lower() if c.isalpha() and c != "k")
    return pieces in ([], ["b"], ["n"])


def random_opening(rng, judge, plies):
    while True:
        moves = []
        for _ in range(plies):
            judge.position(moves)
            legal = judge.legal()
            if not legal:
                break
            moves.append(rng.choice(legal))
        if len(moves) < plies:
            continue
        judge.position(moves)
        if not judge.legal():
            continue
        _, score = judge.go("nodes 20000")
        if score and score[0] == "cp" and abs(score[1]) <= 100:
            return moves


def play(white, black, opening, args):
    """Returns White's points (0, 0.5 or 1) and why the game ended."""
    moves = list(opening)
    players = [white, black]
    clocks = [args.tc[0], args.tc[0]] if args.tc else None
    seen = {}
    for e in players:
        e.new_game()
    while True:
        side = len(moves) % 2
        me = players[side]
        me.position(moves)
        fen, key = me.describe()
        seen[key] = seen.get(key, 0) + 1
        legal = me.legal()
        if not legal:
            return (float(side), "mate") if in_check(fen) else (0.5, "stalemate")
        if seen[key] >= 3:
            return 0.5, "repetition"
        if int(fen.split()[4]) >= 100:
            return 0.5, "fifty moves"
        if bare(fen):
            return 0.5, "material"
        if len(moves) >= args.max_plies:
            return 0.5, "too long"
        if clocks:
            w, b = (max(1, int(c * 1000)) for c in clocks)
            inc = int(args.tc[1] * 1000)
            start = time.perf_counter()
            move, _ = me.go(f"wtime {w} btime {b} winc {inc} binc {inc}")
            clocks[side] -= time.perf_counter() - start
            if clocks[side] < 0:
                return float(side), "time forfeit"
            clocks[side] += args.tc[1]
        else:
            move, _ = me.go(f"nodes {me.nodes}")
        if move not in legal:
            raise EngineError(f"{me.path} played {move} in {fen}")
        moves.append(move)


def expected(elo):
    return 1 / (1 + 10 ** (-elo / 400))


def elo_of(score):
    score = min(max(score, 1e-6), 1 - 1e-6)
    return -400 * math.log10(1 / score - 1)


def summary(pairs, elo0, elo1):
    """Elo, its 95% margin and the log-likelihood ratio, from the average score of each pair.

    Counting pairs and not games allows for both games of an opening tending to go the same way.
    Each possible pair result starts with a small count, so that the variance is never zero.
    """
    counts = {v / 4: 1e-3 for v in range(5)}
    for p in pairs:
        counts[p] += 1
    n = sum(counts.values())
    mean = sum(v * c for v, c in counts.items()) / n
    var = sum(c * (v - mean) ** 2 for v, c in counts.items()) / n
    s0, s1 = expected(elo0), expected(elo1)
    llr = n * (s1 - s0) * (2 * mean - s0 - s1) / (2 * var)
    margin = 1.96 * math.sqrt(var / n)
    return elo_of(mean), (elo_of(mean + margin) - elo_of(mean - margin)) / 2, llr


def time_control(text):
    base, _, inc = text.partition("+")
    return float(base), float(inc or 0)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("new")
    p.add_argument("old")
    limit = p.add_mutually_exclusive_group(required=True)
    limit.add_argument("--nodes", type=int, help="positions per move")
    p.add_argument("--old-nodes", type=int, help="positions per move for OLD, if not the same")
    limit.add_argument("--tc", type=time_control, help="seconds+increment, such as 8+0.08")
    p.add_argument("--games", type=int, default=20000, help="give up after this many")
    p.add_argument("--minutes", type=float, default=math.inf, help="give up after this long")
    p.add_argument("--elo0", type=float, default=0)
    p.add_argument("--elo1", type=float, default=10)
    p.add_argument("--alpha", type=float, default=0.05, help="chance of accepting a change worth elo0")
    p.add_argument("--beta", type=float, default=0.05, help="chance of rejecting a change worth elo1")
    p.add_argument("--concurrency", type=int, default=4, help="games at once")
    p.add_argument("--hash", type=int, default=16, help="megabytes per engine")
    p.add_argument("--opening-plies", type=int, default=8)
    p.add_argument("--max-plies", type=int, default=600, help="then it is a draw")
    p.add_argument("--seed", type=int, default=1, help="picks the openings")
    args = p.parse_args()
    if args.old_nodes and not args.nodes:
        p.error("--old-nodes needs --nodes")

    lower = math.log(args.beta / (1 - args.alpha))
    upper = math.log((1 - args.beta) / args.alpha)
    pairs, results, reasons, errors = [], {1: 0, 0.5: 0, 0: 0}, {}, []
    lock = threading.Lock()
    done = threading.Event()
    numbers = iter(range((args.games + 1) // 2))
    start = time.monotonic()

    def report():
        elo, margin, llr = summary(pairs, args.elo0, args.elo1)
        print(f"{2 * len(pairs)} games: +{results[1]} ={results[0.5]} -{results[0]}  "
              f"Elo {elo:+.0f} +/- {margin:.0f}  LLR {llr:.2f} [{lower:.2f}, {upper:.2f}]", flush=True)
        return llr

    def worker():
        engines = []
        try:
            engines += [Engine(args.new, args.hash), Engine(args.old, args.hash)]
            new, old = engines
            new.nodes, old.nodes = args.nodes, args.old_nodes or args.nodes
            while not done.is_set():
                with lock:
                    number = next(numbers, None)
                if number is None or time.monotonic() - start > args.minutes * 60:
                    return
                old.new_game()
                opening = random_opening(random.Random(f"{args.seed}/{number}"), old, args.opening_plies)
                first, why_first = play(new, old, opening, args)
                second, why_second = play(old, new, opening, args)
                with lock:
                    if done.is_set():
                        return
                    for points, why in ((first, why_first), (1 - second, why_second)):
                        results[points] += 1
                        reasons[why] = reasons.get(why, 0) + 1
                    pairs.append((first + 1 - second) / 2)
                    llr = summary(pairs, args.elo0, args.elo1)[2]
                    if len(pairs) % 25 == 0:
                        report()
                    # Few pairs say too little about the variance to stop on.
                    if len(pairs) >= 50 and not lower < llr < upper:
                        done.set()
        except Exception as e:  # a crash must fail the match, not quietly shrink it
            with lock:
                errors.append(e)
            done.set()
        finally:
            for e in engines:
                e.close()

    threads = [threading.Thread(target=worker) for _ in range(args.concurrency)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    if pairs:
        llr = report()
        print("ended by: " + ", ".join(f"{k} {v}" for k, v in sorted(reasons.items())))
    if errors:
        print(f"FAILED: {errors[0]}")
        return 3
    if not pairs:
        print("FAILED: no games were played")
        return 3
    if done.is_set() and llr >= upper:
        print("ACCEPTED: the new build is stronger")
        return 0
    if done.is_set() and llr <= lower:
        print("REJECTED: the new build is not stronger enough")
        return 1
    print("UNDECIDED")
    return 2


if __name__ == "__main__":
    sys.exit(main())

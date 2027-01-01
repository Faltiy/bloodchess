# Copyright (C) 2026 Faltiy
# SPDX-License-Identifier: GPL-3.0-only

"""Plays two engine builds, or two nets, against each other and says whether the new one is stronger.

    python scripts/match.py NEW.exe OLD.exe --nodes 20000
    python scripts/match.py NEW.exe OLD.exe --nodes 10000 --old-nodes 11500
    python scripts/match.py NEW.exe OLD.exe --tc 8+0.08 --elo1 10
    python scripts/match.py NEW.exe OLD.exe --nodes 100000 --save games.jsonl
    python scripts/match.py ENGINE.exe --new-net NEW.net --old-net OLD.net --nodes 10000 --tc 8+0.08

Needs only Python. Every opening is a few random legal moves from the starting position that
the old build scores as roughly level, and is played twice with the colors swapped. The match
stops as soon as a sequential probability ratio test (SPRT) decides between `--elo0` and
`--elo1`, or after `--games` or `--minutes`.

`--nodes` gives the same games on a busy machine as on an idle one, but does not notice a change
in speed. If the new build searches fewer nodes per second, give the old one as many more with
`--old-nodes`, as it would have had in the same time. `--tc` (seconds + increment) does, and needs an idle machine.
With both, it plays one match of each kind, and only the timed one decides.

`--new-net` and `--old-net` are loaded through `EvalFile`. A side without one uses the classical
evaluation. If OLD is left out, both sides run the same exe. The match breaks if a net does not
load, because the engine would go on without it.

`--save` keeps every finished pair of games in a file, one JSON object per line after a first line
that defines the match. The same command again goes on where the match stopped, whether by Ctrl+C,
a crash or `--minutes`, with one test over all pairs, old and new. Only `--games`, `--minutes` and
`--concurrency` may change. Anything else, even another build of an engine, is refused.

Only engines with the debug commands `d` and `perft` work, because they supply the chess rules.
Exits with 0 if the new build is accepted, 1 if it is rejected, 2 if undecided, 3 if the match broke.
"""

import argparse
import hashlib
import json
import math
import os
import queue
import random
import signal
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
    def __init__(self, path, hash_mb, net=None, options=()):
        self.path = path
        # Of all searches so far, without the last depth of each if it was not finished.
        self.searched, self.ms = 0, 0
        # Away from our Ctrl+C, which would end the engines before we can stop the match.
        apart = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt"
                 else {"start_new_session": True})
        self.proc = subprocess.Popen([path], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     encoding="utf-8", errors="replace", bufsize=1, **apart)
        self.lines = queue.Queue()
        threading.Thread(target=self._pump, daemon=True).start()
        self.send("uci")
        offered = [x.split(" type ")[0] for x in self.until("uciok")]
        self.send(f"setoption name Hash value {hash_mb}")
        for name, value in options:
            if f"option name {name}" not in offered:
                raise EngineError(f"{self.path} has no option {name}")
            self.send(f"setoption name {name} value {value}")
        if net:
            self.load(net)
        self.new_game()

    def load(self, net):
        self.send(f"setoption name EvalFile value {net}")
        self.send("isready")
        said = [x for x in self.until("readyok") if x.startswith("info string EvalFile: ")]
        if not said or not said[-1].startswith("info string EvalFile: using "):
            raise EngineError(f"{self.path} did not load {net}: {said[-1][12:] if said else 'no answer'}")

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
        score, searched, ms = None, 0, 0
        for line in got:
            words = line.split()
            if "nodes" in words and "time" in words:
                searched, ms = (int(words[words.index(x) + 1]) for x in ("nodes", "time"))
            # A bound is not the score, only what is known before the depth is searched again.
            if "score" in words and "lowerbound" not in words and "upperbound" not in words:
                i = words.index("score")
                score = (words[i + 1], int(words[i + 2]))
        self.searched += searched
        self.ms += ms
        return got[-1].split()[1], score

    def close(self):
        try:
            self.send("quit")
            self.proc.wait(timeout=5)
        except (EngineError, subprocess.TimeoutExpired):
            self.proc.kill()
        try:
            self.proc.stdin.close()
        except OSError:
            pass  # what could not be sent to an engine that is gone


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


def play(white, black, opening, args, tc):
    """Returns White's points (0, 0.5 or 1), why the game ended, and all moves."""
    moves = list(opening)
    players = [white, black]
    clocks = [tc[0], tc[0]] if tc else None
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
            return (float(side), "mate", moves) if in_check(fen) else (0.5, "stalemate", moves)
        if seen[key] >= 3:
            return 0.5, "repetition", moves
        if int(fen.split()[4]) >= 100:
            return 0.5, "fifty moves", moves
        if bare(fen):
            return 0.5, "material", moves
        if len(moves) >= args.max_plies:
            return 0.5, "too long", moves
        if clocks:
            w, b = (max(1, int(c * 1000)) for c in clocks)
            inc = int(tc[1] * 1000)
            start = time.perf_counter()
            move, _ = me.go(f"wtime {w} btime {b} winc {inc} binc {inc}")
            clocks[side] -= time.perf_counter() - start
            if clocks[side] < 0:
                return float(side), "time forfeit", moves
            clocks[side] += tc[1]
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


def net_path(text):
    if not os.path.isfile(text):
        raise argparse.ArgumentTypeError(f"there is no file {text}")
    return os.path.abspath(text)


def option(text):
    name, equals, value = text.partition("=")
    if not name or not equals or not value:
        raise argparse.ArgumentTypeError(f"{text} is not NAME=VALUE")
    return name, value


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def describe_net(net):
    return f"{net}, SHA-256 {sha256(net)}" if net else "classical evaluation"


class SaveError(Exception):
    pass


class Saved:
    """The file behind `--save`. Without a path it keeps nothing."""

    def __init__(self, path, args):
        # By kind of match ("nodes" or "tc"), in the order they were played.
        self.pairs = {"nodes": [], "tc": []}
        self.file = None
        if not path:
            return
        rules = {
            "new": sha256(args.new), "old": sha256(args.old),
            "new_net": args.new_net and sha256(args.new_net), "old_net": args.old_net and sha256(args.old_net),
            "nodes": args.nodes, "old_nodes": args.nodes and (args.old_nodes or args.nodes),
            "tc": args.tc and list(args.tc), "hash": args.hash, "seed": args.seed,
            "elo0": args.elo0, "elo1": args.elo1, "alpha": args.alpha, "beta": args.beta,
            "opening_plies": args.opening_plies, "max_plies": args.max_plies,
        }
        # Only if given, so that matches saved before there were options can go on.
        if args.new_option or args.old_option:
            rules["new_option"], rules["old_option"] = ([list(x) for x in o] for o in (args.new_option, args.old_option))
        first = json.dumps(rules).encode() + b"\n"
        try:
            self.file = open(path, "a+b")
            self.file.seek(0)
            data = self.file.read()
            whole = data[:data.rfind(b"\n") + 1]
            if not whole and not first.startswith(data):
                raise SaveError(f"{path} is not a saved match")
            if whole:
                self.load(path, whole.splitlines(), rules)
            # A line that was cut off is played again.
            self.file.truncate(len(whole))
            if not whole:
                self.file.write(first)
            self.file.flush()
        except OSError as e:
            raise SaveError(f"{path} cannot be used: {e}") from e

    def load(self, path, lines, rules):
        try:
            old = json.loads(lines[0])
            known = old.keys() == rules.keys()
        except (ValueError, AttributeError):
            known = False
        if not known:
            raise SaveError(f"{path} is not a saved match")
        other = [f"{k} was {old[k]}, not {rules[k]}" for k in rules if old[k] != rules[k]]
        if other:
            raise SaveError(f"{path} belongs to another match: " + "; ".join(other))
        for number, line in enumerate(lines[1:], 2):
            try:
                pair = json.loads(line)
                good = (pair["pair"] >= 0 and all(p in (0, 0.5, 1) for p in pair["points"])
                        and len(pair["points"]) == len(pair["reasons"]) == 2)
                self.pairs[pair["match"]].append(pair)
            except (ValueError, KeyError, TypeError):
                good = False
            if not good:
                raise SaveError(f"{path} is damaged in line {number}")
        for pairs in self.pairs.values():
            if len({p["pair"] for p in pairs}) < len(pairs):
                raise SaveError(f"{path} has the same pair twice")

    def add(self, pair):
        if self.file:
            self.file.write(json.dumps(pair).encode() + b"\n")
            self.file.flush()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("new", type=os.path.abspath)
    p.add_argument("old", nargs="?", type=os.path.abspath, help="may be left out to compare nets or options")
    p.add_argument("--new-net", type=net_path, help="net file for NEW")
    p.add_argument("--old-net", type=net_path, help="net file for OLD")
    p.add_argument("--new-option", type=option, action="append", default=[], metavar="NAME=VALUE",
                   help="UCI option for NEW, such as one of a tuning build; may be repeated")
    p.add_argument("--old-option", type=option, action="append", default=[], metavar="NAME=VALUE",
                   help="UCI option for OLD")
    p.add_argument("--nodes", type=int, help="positions per move")
    p.add_argument("--old-nodes", type=int, help="positions per move for OLD, if not the same")
    p.add_argument("--tc", type=time_control, help="seconds+increment, such as 8+0.08")
    p.add_argument("--games", type=int, default=20000, help="give up a match after this many")
    p.add_argument("--minutes", type=float, default=math.inf, help="give up a match after this long")
    p.add_argument("--elo0", type=float, default=0)
    p.add_argument("--elo1", type=float, default=10)
    p.add_argument("--alpha", type=float, default=0.05, help="chance of accepting a change worth elo0")
    p.add_argument("--beta", type=float, default=0.05, help="chance of rejecting a change worth elo1")
    p.add_argument("--concurrency", type=int, default=4, help="games at once")
    p.add_argument("--hash", type=int, default=16, help="megabytes per engine")
    p.add_argument("--opening-plies", type=int, default=8)
    p.add_argument("--max-plies", type=int, default=600, help="then it is a draw")
    p.add_argument("--seed", type=int, default=1, help="picks the openings")
    p.add_argument("--save", type=os.path.abspath, metavar="FILE",
                   help="keep the games here, and go on with the match if the file exists")
    args = p.parse_args()
    if not args.nodes and not args.tc:
        p.error("give --nodes, --tc or both")
    if args.old_nodes and not args.nodes:
        p.error("--old-nodes needs --nodes")
    if not args.old:
        if not (args.new_net or args.old_net or args.new_option or args.old_option):
            p.error("give OLD, or a net or option to compare")
        args.old = args.new

    if args.new_net or args.old_net:
        print(f"new: {describe_net(args.new_net)}\nold: {describe_net(args.old_net)}", flush=True)
    try:
        saved = Saved(args.save, args)
    except (SaveError, OSError) as e:  # an engine may be missing
        print(f"FAILED: {e}")
        return 3
    code = 3
    args.stopped = False
    if args.nodes:
        if args.tc:
            print("== fixed nodes", flush=True)
        code = match(args, None, saved)
    if args.tc and not args.stopped and not (args.nodes and code == 3):
        if args.nodes:
            print("== on the clock, which decides", flush=True)
        code = match(args, args.tc, saved)
    return code


def match(args, tc, saved):
    """Plays one match, or the rest of it, on the clock if `tc` is given. Returns the exit code.

    Ctrl+C ends it early and sets `args.stopped`."""
    kind = "tc" if tc else "nodes"
    lower = math.log(args.beta / (1 - args.alpha))
    upper = math.log((1 - args.beta) / args.alpha)
    pairs, results, reasons, errors = [], {1: 0, 0.5: 0, 0: 0}, {}, []
    speed = {"new": [0, 0], "old": [0, 0]}
    lock = threading.Lock()
    done = threading.Event()
    running = []
    start = time.monotonic()

    def count(points, why):
        """Adds one pair, given NEW's points and the reasons, and returns the new ratio."""
        for p, w in zip(points, why):
            results[p] += 1
            reasons[w] = reasons.get(w, 0) + 1
        pairs.append(sum(points) / 2)
        return summary(pairs, args.elo0, args.elo1)[2]

    def decided(llr):
        # Few pairs say too little about the variance to stop on.
        return len(pairs) >= 50 and not lower < llr < upper

    for old_pair in saved.pairs[kind]:
        if decided(count(old_pair["points"], old_pair["reasons"])):
            done.set()
    played = {p["pair"] for p in saved.pairs[kind]}
    numbers = iter([n for n in range((args.games + 1) // 2) if n not in played])
    if played:
        print(f"going on after {2 * len(played)} saved games", flush=True)

    def report():
        elo, margin, llr = summary(pairs, args.elo0, args.elo1)
        print(f"{2 * len(pairs)} games: +{results[1]} ={results[0.5]} -{results[0]}  "
              f"Elo {elo:+.0f} +/- {margin:.0f}  LLR {llr:.2f} [{lower:.2f}, {upper:.2f}]", flush=True)
        return llr

    def worker():
        engines = []
        try:
            engines += [Engine(args.new, args.hash, args.new_net, args.new_option)]
            engines += [Engine(args.old, args.hash, args.old_net, args.old_option)]
            new, old = engines
            with lock:
                running.extend(engines)
            new.nodes, old.nodes = args.nodes, args.old_nodes or args.nodes
            while not done.is_set():
                with lock:
                    number = next(numbers, None)
                if number is None or time.monotonic() - start > args.minutes * 60:
                    return
                old.new_game()
                opening = random_opening(random.Random(f"{args.seed}/{number}"), old, args.opening_plies)
                new.searched = new.ms = old.searched = old.ms = 0
                first, why_first, moves_first = play(new, old, opening, args, tc)
                second, why_second, moves_second = play(old, new, opening, args, tc)
                points, why = [first, 1 - second], [why_first, why_second]
                with lock:
                    if done.is_set():
                        return
                    # NEW is White in the first game and Black in the second.
                    saved.add({"match": kind, "pair": number, "points": points, "reasons": why, "opening": opening,
                               "moves": [moves_first[len(opening):], moves_second[len(opening):]]})
                    for name, e in (("new", new), ("old", old)):
                        speed[name][0] += e.searched
                        speed[name][1] += e.ms
                    llr = count(points, why)
                    if len(pairs) % 25 == 0:
                        report()
                    if decided(llr):
                        done.set()
        except Exception as e:  # a crash must fail the match, not quietly shrink it
            with lock:
                if not args.stopped:
                    errors.append(e)
                    done.set()
        finally:
            for e in engines:
                e.close()

    # Ctrl+C only leaves a note. As an exception, a second one could break off the cleanup after the
    # first, and `timeout -s INT` sends two at once.
    interrupted = threading.Event()
    before = signal.signal(signal.SIGINT, lambda *_: interrupted.set())
    threads = [threading.Thread(target=worker) for _ in range(args.concurrency)]
    for t in threads:
        t.start()
    while any(t.is_alive() for t in threads):
        for t in threads:
            # On Windows, Ctrl+C is only noticed between waits.
            t.join(0.2)
        if interrupted.is_set():
            with lock:
                if not done.is_set():
                    args.stopped = True
                    done.set()
                    for e in running:
                        e.proc.kill()
    if not args.stopped:
        signal.signal(signal.SIGINT, before)

    if pairs:
        llr = report()
        print("ended by: " + ", ".join(f"{k} {v}" for k, v in sorted(reasons.items())))
        # With few nodes per move, times in whole milliseconds are too coarse.
        if tc and speed["new"][1] and speed["old"][1]:
            print("speed: " + ", ".join(f"{k} {n / ms / 1000:.2f}" for k, (n, ms) in speed.items())
                  + " million nodes per second")
    if errors:
        print(f"FAILED: {errors[0]}")
        return 3
    if args.stopped:
        print("UNDECIDED: stopped" + (", the same command goes on" if args.save else ""))
        return 2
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

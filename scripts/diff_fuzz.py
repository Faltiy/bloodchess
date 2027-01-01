# Copyright (C) 2026 Faltiy
# SPDX-License-Identifier: GPL-3.0-only

"""Compares our move generator with Stockfish's on thousands of random positions.

    python scripts/diff_fuzz.py path/to/stockfish [engine] [--positions 10000] [--seed 0] [--chess960]

Needs only Python and any Stockfish build. Random games start from the positions below and
prefer castling, promotions, en passant and checks. After every move both engines must agree on:

- the position: pieces, side to move, castling rights and both move counters
- every legal move, and the number of positions 1 to --depth moves after it
- the en passant square, whenever a pawn can really capture there
- the end of the game: `bestmove 0000` for checkmate and stalemate

With --chess960 the games start from shuffled first ranks, another one for each side.

Half of the positions are sent as a FEN, the rest as the game's whole move list. On a mismatch
the script prints the shortest position it can find that still shows it, and stops that game.
A game depends only on its seed, so `--seed N --games 1` plays it again.
Exits with 0 if the engines agree, 1 if they differ, 2 if an engine broke.
"""

import argparse
import collections
import concurrent.futures
import os
import queue
import random
import subprocess
import sys
import threading
import time

REPLY_TIMEOUT = 60
MAX_PLIES = 40
STARTPOS = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
STARTS = [
    STARTPOS,
    "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
    "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
    "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
    "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
    # Castling with open lines all around.
    "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1",
    "r3k2r/1b4bq/8/8/8/8/7B/R3K2R b KQkq - 0 1",
    "1r2k2r/8/3b4/8/8/3B4/8/R3K1R1 w Qk - 0 1",
    # Promotions.
    "n1n5/PPPk4/8/8/8/8/4Kppp/5N1N b - - 0 1",
    "r3k2r/1P4P1/8/8/8/8/1p4p1/R3K2R w KQkq - 0 1",
    "8/PPP4k/8/8/8/8/4Kppp/8 w - - 0 1",
    # En passant, including pawns pinned along the rank, a file and a diagonal.
    "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
    "8/8/8/8/k2p3R/8/2P1P3/4K3 w - - 0 1",
    "4k3/2p1p1p1/8/1P1P1P2/1p1p1p2/8/2P1P1P1/4K3 w - - 0 1",
    "4r1k1/3p1p2/8/4P3/8/8/6B1/4K3 b - - 0 1",
    "6k1/2p1p3/7b/3P4/8/4p3/3P4/2K5 b - - 0 1",
    # Discovered and double checks.
    "4k3/8/4n3/8/1b2N2b/8/4R3/4K3 w - - 0 1",
    "3k4/3r4/8/3n4/1n6/8/2PK1P2/3R2B1 b - - 0 1",
    "k3r2b/8/8/4n3/8/8/1P3P2/K1R1Q3 b - - 0 1",
    # Endgames.
    "8/8/4k3/8/8/3QK3/8/8 w - - 0 1",
    "8/5k2/8/8/2R5/4K3/8/8 w - - 0 1",
    "8/8/4k3/8/3BN3/3K4/8/8 w - - 0 1",
    "8/3k4/3p4/3P4/3K4/8/8/8 w - - 0 1",
    "7k/5Q2/8/6K1/8/8/8/8 w - - 0 1",
    "8/1p3k2/p7/P7/1P6/5K2/8/8 w - - 96 90",
    "2k5/1q6/8/8/8/8/5RR1/6K1 w - - 0 1",
]


def shuffled_start(rng):
    """A Chess960 start position with the two sides shuffled apart, as training games have it."""
    def rank():
        squares = [None] * 8
        squares[rng.randrange(0, 8, 2)] = "b"
        squares[rng.randrange(1, 8, 2)] = "b"
        for piece in "qnn":
            squares[rng.choice([i for i in range(8) if squares[i] is None])] = piece
        for piece in "rkr":
            squares[squares.index(None)] = piece
        return "".join(squares)

    # Without some of the pieces, castling comes up much more often.
    def thinned(text, keep):
        return "".join(c if c in "rk" or rng.random() < keep else "1" for c in text)

    keep = rng.choice([1, 0.5, 0.2])
    black, white = thinned(rank(), keep), thinned(rank(), keep)
    # The pawns around each king stay, so that it does not start in check.
    def pawns(back):
        king = back.index("k")
        return "".join("p" if abs(i - king) < 2 or rng.random() < keep else "1" for i in range(8))

    fen = "/".join([black, pawns(black), "8", "8", "8", "8", pawns(white).upper(), white.upper()])
    for n in range(8, 1, -1):
        fen = fen.replace("1" * n, str(n))
    return fen + " w KQkq - 0 1"


class EngineError(Exception):
    pass


class Engine:
    """An engine process whose output is read as it comes, so that it never blocks on a full pipe."""

    def __init__(self, path, chess960=False):
        self.path = path
        self.setup = "starting"
        self.p = subprocess.Popen([path], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.lines = queue.Queue()
        threading.Thread(target=self.read_out, daemon=True).start()
        self.send("uci")
        self.until("uciok")
        if chess960:
            self.send("setoption name UCI_Chess960 value true")

    def read_out(self):
        for line in self.p.stdout:
            self.lines.put(line.strip())
        self.lines.put(None)

    def send(self, text):
        try:
            self.p.stdin.write(text + "\n")
            self.p.stdin.flush()
        except OSError:
            raise EngineError(f"{self.path} is gone after: {self.setup}") from None

    def until(self, prefix):
        """The lines up to and including the first one that starts with `prefix`."""
        got = []
        while True:
            try:
                line = self.lines.get(timeout=REPLY_TIMEOUT)
            except queue.Empty:
                line = None
            if line is None:
                raise EngineError(f"{self.path} did not answer with {prefix!r} after: {self.setup}")
            got.append(line)
            if line.startswith(prefix):
                return got

    def position(self, fen, moves=()):
        self.setup = f"position fen {fen}" + (" moves " + " ".join(moves) if moves else "")
        self.send(self.setup)

    def describe(self):
        """The FEN, and what gives check if the engine says so."""
        self.send("d\nisready")
        fen, checkers = None, []
        for line in self.until("readyok"):
            if line.startswith("Fen: "):
                fen = line[5:]
            elif line.startswith("Checkers:"):
                checkers = line[9:].split()
        if fen is None:
            raise EngineError(f"{self.path} printed no FEN for `d` after: {self.setup}")
        return fen, checkers

    def divide(self, depth):
        """The number of positions after each legal move, by move."""
        self.send(f"go perft {depth}")
        counts = {}
        for line in self.until("Nodes")[:-1]:
            move, colon, count = line.partition(": ")
            if colon and 4 <= len(move) <= 5 and count.isdigit():
                if move in counts:
                    raise EngineError(f"{self.path} listed {move} twice after: {self.setup}")
                counts[move] = int(count)
        return counts

    def best_move(self):
        self.send("go depth 1")
        return self.until("bestmove")[-1].split()[1]

    def close(self):
        self.p.kill()
        self.p.wait()


def pieces(fen):
    board = {}
    for row, text in enumerate(fen.split()[0].split("/")):
        file = 0
        for c in text:
            if c.isdigit():
                file += int(c)
            else:
                board["abcdefgh"[file] + str(8 - row)] = c
                file += 1
    return board


def kind(board, move):
    """What a move does, as far as the choice of moves cares."""
    piece = board[move[:2]].lower()
    if len(move) == 5:
        return "promotion"
    # In Chess960 the king takes its own rook.
    if piece == "k" and (abs(ord(move[0]) - ord(move[2])) == 2 or board.get(move[2:4]) == ("R" if board[move[:2]] == "K" else "r")):
        return "castling"
    if piece == "p" and move[0] != move[2] and move[2:4] not in board:
        return "en passant"
    if piece == "p" and abs(int(move[1]) - int(move[3])) == 2:
        enemy = "p" if board[move[:2]] == "P" else "P"
        beside = (chr(ord(move[2]) + d) + move[3] for d in (-1, 1))
        return "bait" if any(board.get(s) == enemy for s in beside) else "double push"
    return "capture" if move[2:4] in board else "other"


# Captures are rare, so that games keep enough pieces for something to happen.
# A bait is a double push that may be taken en passant.
WEIGHTS = {"promotion": 4, "castling": 15, "en passant": 30, "bait": 40, "double push": 4, "capture": 1, "other": 2}
# How often to try several moves and play the one that gives the most checks.
CHECK_CHANCE = 0.3
CHECK_TRIES = 8


def comparable(fen, moves):
    """A FEN without its en passant square unless a pawn can really capture there. Programs differ
    on when to name the square, and all are allowed to."""
    fields = fen.split()
    board = pieces(fen)
    if not any(kind(board, m) == "en passant" for m in moves):
        fields[3] = "-"
    return " ".join(fields)


class Pair:
    def __init__(self, ours, reference, chess960):
        self.ours = Engine(ours, chess960)
        try:
            self.reference = Engine(reference, chess960)
        except EngineError:
            self.ours.close()
            raise

    def close(self):
        self.ours.close()
        self.reference.close()

    def compare(self, fen, moves, depth):
        """What the engines disagree on, or None. Also the reference's FEN, checkers and moves."""
        self.ours.position(fen, moves)
        self.reference.position(fen, moves)
        truth, checkers = self.reference.describe()
        legal = self.reference.divide(1)
        found = (truth, checkers, sorted(legal))
        got, _ = self.ours.describe()
        ours = self.ours.divide(1)
        if ours.keys() != legal.keys():
            missing, extra = sorted(legal.keys() - ours.keys()), sorted(ours.keys() - legal.keys())
            return f"legal moves: missing {missing}, not legal {extra}", found
        if comparable(got, legal) != comparable(truth, legal):
            return f"position: ours is {got}, should be {truth}", found
        for d in range(2, depth + 1):
            ours, theirs = self.ours.divide(d), self.reference.divide(d)
            if ours != theirs:
                wrong = [f"{m}: {ours.get(m)}, should be {n}" for m, n in theirs.items() if ours.get(m) != n]
                return f"perft {d}: " + "; ".join(wrong), found
        if not legal:
            best = self.ours.best_move()
            if best != "0000":
                return f"the game is over, but the answer is bestmove {best}", found
        return None, found

    def shrink(self, fen, moves, depth):
        """Walks towards the position where the move lists themselves differ, then drops the
        earlier moves that are not needed to show it."""
        moves = list(moves)
        problem, _ = self.compare(fen, moves, depth)
        while problem and problem.startswith("perft"):
            words = problem.split()
            depth = int(words[1].rstrip(":"))
            deeper = moves + [words[2].rstrip(":")]
            next_problem, _ = self.compare(fen, deeper, depth - 1)
            if not next_problem:
                break
            moves, problem = deeper, next_problem
        if problem and not problem.startswith("perft"):
            depth = 1
        for start in range(len(moves), 0, -1):
            self.reference.position(fen, moves[:start])
            later_fen, _ = self.reference.describe()
            later_problem, _ = self.compare(later_fen, moves[start:], depth)
            if later_problem:
                return later_fen, moves[start:], later_problem
        return fen, moves, problem


class Totals:
    def __init__(self, wanted):
        self.wanted = wanted
        self.lock = threading.Lock()
        self.seen = set()
        self.features = collections.Counter()
        self.games = 0
        self.failed = []
        self.broken = []

    def add(self, fen, features):
        """Counts a position once, however often it comes up. True once there are enough."""
        with self.lock:
            key = " ".join(fen.split()[:4])
            if key not in self.seen:
                self.seen.add(key)
                self.features.update(features)
            return self.enough()

    def enough(self):
        return self.wanted is not None and len(self.seen) >= self.wanted


def play(pair, seed, depth, totals, chess960):
    """Plays one random game, comparing after every move. Returns False on a mismatch."""
    rng = random.Random(seed)
    start = shuffled_start(rng) if chess960 else STARTS[seed % len(STARTS)]
    moves = []
    fen = start
    while True:
        base, played = (fen, []) if rng.random() < 0.5 else (start, moves)
        problem, (fen, checkers, legal) = pair.compare(base, played, depth)
        if problem:
            small_fen, small_moves, small_problem = pair.shrink(base, played, depth)
            with totals.lock:
                totals.failed.append(seed)
                print(f"MISMATCH in game {seed}: {small_problem}\n  position fen {small_fen}"
                      + (f" moves {' '.join(small_moves)}" if small_moves else ""), flush=True)
            return False
        board = pieces(fen)
        kinds = [kind(board, m) for m in legal]
        features = set(kinds) & {"castling", "promotion", "en passant"}
        if checkers:
            features.add("check" if len(checkers) == 1 else "double check")
        if not legal:
            features.add("checkmate" if checkers else "stalemate")
        if len(board) <= 7:
            features.add("up to 7 pieces")
        if totals.add(fen, features) or not legal or len(moves) >= MAX_PLIES:
            return True
        tries = CHECK_TRIES if rng.random() < CHECK_CHANCE else 1
        options = []
        for move in rng.choices(legal, [WEIGHTS[k] for k in kinds], k=tries):
            pair.reference.position(fen, [move])
            after, checks = pair.reference.describe()
            options.append((len(checks), move, after))
        _, move, fen = max(options, key=lambda option: option[0])
        moves.append(move)


def main():
    windows = os.name == "nt"
    default = os.path.join(os.path.dirname(__file__), "..", "bloodchess.exe" if windows else "bloodchess")
    parser = argparse.ArgumentParser(description="Compares our move generator with Stockfish's.")
    parser.add_argument("stockfish")
    parser.add_argument("engine", nargs="?", default=default)
    parser.add_argument("--positions", type=int, default=10000, help="stop after this many different positions")
    parser.add_argument("--games", type=int, help="play this many games instead")
    parser.add_argument("--seed", type=int, default=0, help="seed of the first game; the others count up from it")
    parser.add_argument("--depth", type=int, default=3)
    parser.add_argument("--chess960", action="store_true", help="play Chess960 from shuffled starts")
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    if min(args.positions, args.depth, args.jobs) < 1 or (args.games is not None and args.games < 1):
        parser.error("--positions, --games, --depth and --jobs must be at least 1")
    paths = [os.path.abspath(args.engine), os.path.abspath(args.stockfish)]
    for path in paths:
        if not os.path.isfile(path):
            parser.error(f"no engine at {path}")

    began = time.monotonic()
    totals = Totals(None if args.games else args.positions)

    def work():
        pair = None
        try:
            while True:
                with totals.lock:
                    if totals.enough() or totals.games == args.games or totals.broken or len(totals.failed) >= 10:
                        return
                    seed = args.seed + totals.games
                    totals.games += 1
                if pair is None:
                    pair = Pair(*paths, args.chess960)
                play(pair, seed, args.depth, totals, args.chess960)
        except EngineError as e:
            with totals.lock:
                totals.broken.append(str(e))
                print(f"BROKEN: {e}", flush=True)
        finally:
            if pair:
                pair.close()

    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        for job in [pool.submit(work) for _ in range(args.jobs)]:
            job.result()

    bad = totals.broken or totals.failed
    print(f"{'FAILED' if bad else 'ok'}: {len(totals.seen)} different positions from {totals.games} games, "
          f"perft 1 to {args.depth}, {len(totals.failed)} mismatches, {time.monotonic() - began:.0f} s")
    if totals.features:
        print("Positions with " + ", ".join(f"{k}: {n}" for k, n in totals.features.most_common()))
    if totals.failed:
        print("Failed games:", *sorted(totals.failed))
    return 2 if totals.broken else int(bool(totals.failed))


if __name__ == "__main__":
    sys.exit(main())

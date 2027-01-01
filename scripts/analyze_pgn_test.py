# Copyright (C) 2026 Faltiy
# SPDX-License-Identifier: GPL-3.0-only

"""Tests scripts/analyze_pgn.py on awkward PGN and on random games.

    python scripts/analyze_pgn_test.py [ENGINE]

Takes a few seconds. Exits with 0 if everything passes.
"""

import os
import random
import subprocess
import sys
import tempfile

from analyze_pgn import Analyst, BadGame, from_san, grade, read_games, read_moves, to_san

AWKWARD = r'''[Event "Comments (and \"quotes\")"]
[White "A"]
[Black "B"]
[Result "0-1"]

% an escaped line with e4 in it
1. f3?! {weak [%clk 0:01] (really)} e5 $6 2. g4?? (2. e4 Nc6 (2... d5 3. exd5) 3. Nh3) ; d4 is fine
2... Qh4# 0-1
[Event "No result, tight numbers"]

1.e4 e5 2.Nf3 Nc6 3.Bb5 a6 4.Ba4 Nf6 5.0-0 Be7

[Event "From a position"]
[SetUp "1"]
[FEN "4k3/P6P/8/8/8/8/8/R3K2R w KQ - 0 40"]

40. a8Q+ Kd7 41. O-O-O+ Ke6 42. h8=N Kf5 *

[Event "Illegal"]

1. e4 e5 2. Ke3 Nc6 1/2-1/2

[Event "Not chess as we know it"]
[Variant "Atomic"]

1. e4 *
'''
UCI = [
    "f2f3 e7e5 g2g4 d8h4",
    "e2e4 e7e5 g1f3 b8c6 f1b5 a7a6 b5a4 g8f6 e1g1 f8e7",
    "a7a8q e8d7 e1c1 d7e6 h7h8n e6f5",
    "e2e4 e7e5",
]


def check(what, got, want):
    if got != want:
        raise SystemExit(f"FAILED: {what}\n  got  {got}\n  want {want}")


def awkward(engine):
    games = read_games(AWKWARD)
    check("number of games", len(games), 5)
    check("results", [g.result for g in games], ["0-1", None, "*", "1/2-1/2", "*"])
    check("quoted tag", games[0].tags["Event"], 'Comments (and "quotes")')
    for game, want in zip(games, UCI):
        moves, _, problem = read_moves(engine, game)
        check(f"moves of {game.tags['Event']}", " ".join(moves), want)
        check(f"problem in {game.tags['Event']}", problem is not None, game.tags["Event"] == "Illegal")
    try:
        read_moves(engine, games[4])
        raise SystemExit("FAILED: a variant was accepted")
    except BadGame:
        pass


def notation(engine):
    for fen, pairs in [
        # Three queens that can all reach e1: only the whole square tells them apart.
        ("1k6/8/8/8/4Q2Q/8/8/K6Q w - - 0 1", {"h4e1": "Qh4e1", "e4e8": "Qe8"}),
        ("6k1/8/8/8/8/8/K7/R6R w - - 0 1", {"a1d1": "Rad1", "h1h5": "Rh5"}),
        ("7k/R7/8/8/8/8/1K6/R7 w - - 0 1", {"a1a4": "R1a4", "a7a4": "R7a4"}),
        # A pinned knight is no rival.
        ("4r2k/8/8/8/8/4N3/8/N3K3 w - - 0 1", {"a1c2": "Nc2"}),
        ("7k/8/8/3pP3/8/8/8/K7 w - d6 0 1", {"e5d6": "exd6"}),
    ]:
        engine.start = fen
        engine.position([])
        legal = engine.legal()
        for move, san in pairs.items():
            check(f"{move} in {fen}", to_san(move, fen, legal), san)
            check(f"{san} in {fen}", from_san(san, fen, legal), move)
    check("grades", [grade(0, -d) for d in (0, 30, 40, 80, 150)], ["", "", "?!", "?", "??"])


def random_games(engine, rng, count):
    """Writes random games as PGN and reads them back. Returns the text."""
    text, want = "", []
    for n in range(count):
        engine.start = None
        moves, words = [], []
        for ply in range(rng.randrange(20, 160)):
            engine.position(moves)
            legal = engine.legal()
            if not legal:
                break
            fen, _ = engine.describe()
            names = [to_san(m, fen, legal) for m in legal]
            check(f"distinct names in {fen}", len(set(names)), len(names))
            i = rng.randrange(len(legal))
            words += ([f"{ply // 2 + 1}."] if ply % 2 == 0 else []) + [names[i]]
            moves.append(legal[i])
        text += f'[Event "Random {n}"]\n\n{" ".join(words)} *\n\n'
        want.append(moves)
    games = read_games(text)
    check("number of random games", len(games), count)
    for game, moves in zip(games, want):
        check(game.tags["Event"], read_moves(engine, game)[::2], (moves, None))
    return text


def run(engine, text, *options):
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "games.pgn")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "analyze_pgn.py")
        done = subprocess.run([sys.executable, script, path, "--engine", engine, *options],
                              capture_output=True, encoding="utf-8", timeout=120)
        check("stderr", done.stderr, "")
        return done.returncode, done.stdout


def main():
    windows = os.name == "nt"
    default = os.path.join(os.path.dirname(__file__), "..", "bloodchess.exe" if windows else "bloodchess")
    path = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else default)
    engine = Analyst(path, 1)
    try:
        awkward(engine)
        notation(engine)
        text = random_games(engine, random.Random(1), 8)
    finally:
        engine.close()

    code, report = run(path, AWKWARD, "--nodes", "20000")
    check("exit code with an unreadable game", code, 1)
    for part in ("2. g4??", "1 blunder,", "#-1", "stopped at move 2.: Ke3 is not a legal move", "skipped: Atomic is not supported"):
        check(f"'{part}' in the report:\n{report}", part in report, True)
    code, report = run(path, text, "--nodes", "1000")
    check("exit code with random games", code, 0)
    check("number of reports", report.count("Game "), 8)
    check("the same report again", run(path, text, "--nodes", "1000", "--concurrency", "1"), (code, report))
    print("ok")


if __name__ == "__main__":
    main()

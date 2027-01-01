# Copyright (C) 2026 Faltiy
# SPDX-License-Identifier: GPL-3.0-only

"""Goes through the games in a PGN file and points out the bad moves.

    python scripts/analyze_pgn.py games.pgn
    python scripts/analyze_pgn.py games.pgn --movetime 500 --engine old.exe

Needs only Python and a built engine. Every position is searched once. A move's loss is how much
worse the position after it is for the player than the engine's own choice before it. For each
side it prints the average loss in centipawns (ACPL) and the flagged moves, by how much they
lower the expected score, where a win is 100% and a draw 50%:

    ?!  inaccuracy, from 5 points      ?  mistake, from 10      ??  blunder, from 20

The expected score is a plain Elo-style curve over the engine's score, not fitted to its games.
Scores are capped at 10 pawns, mates included, so that one missed mate does not drown the rest.
Variations and comments in the PGN are skipped. Chess variants are not supported.
Exits with 0, or 1 if a game could not be read or analyzed to the end, or 3 if the engine broke.
"""

import argparse
import concurrent.futures
import os
import re
import sys
import threading

from match import Engine, EngineError, in_check

CAP = 1000
GRADES = [(0.20, "??", "blunder"), (0.10, "?", "mistake"), (0.05, "?!", "inaccuracy")]
RESULTS = ("1-0", "0-1", "1/2-1/2", "*")
LINE_LENGTH = 5

TOKEN = re.compile(r"""
      (?P<tag>\[\s*(?P<name>\w+)\s*"(?P<value>(?:\\.|[^"\\])*)"\s*\])
    | (?P<comment>\{[^}]*(?:\}|\Z) | ;[^\n]* | (?:(?<=\n)|\A)%[^\n]*)
    | (?P<open>\() | (?P<close>\))
    | (?P<result>1-0|0-1|1/2-1/2|\*)(?![\w/-])
    | (?P<skip>\$\d+ | \d+\s*\.+ | \d+(?=\s) | [!?]+ | \.+ | e\.p\.)
    | (?P<move>[A-Za-z0][\w=+\#/-]*)
    | (?P<other>\S)
""", re.VERBOSE)
SAN = re.compile(r"([KQRBN]?)([a-h]?)([1-8]?)[x-]?([a-h][1-8])(?:[=/]?([QRBN]))?")


class BadGame(Exception):
    pass


class Game:
    def __init__(self):
        self.tags = {}
        self.moves = []
        self.result = None


def read_games(text):
    """The games of a PGN file, with their moves as written."""
    games, game, depth = [], Game(), 0
    for t in TOKEN.finditer(text.lstrip("\ufeff")):
        kind = t.lastgroup if t.lastgroup not in ("name", "value") else "tag"
        if kind == "tag":
            # A tag after moves starts the next game, even if this one has no result.
            if game.moves or game.result:
                games.append(game)
                game = Game()
            depth = 0
            game.tags[t["name"]] = re.sub(r"\\(.)", r"\1", t["value"])
        elif kind == "open":
            depth += 1
        elif kind == "close":
            depth = max(depth - 1, 0)
        elif depth == 0 and kind == "result":
            game.result = t["result"]
            games.append(game)
            game = Game()
        elif depth == 0 and kind in ("move", "other"):
            # Anything odd is kept, so that it is reported and not silently passed over.
            game.moves.append(t[0])
    if game.moves or game.tags:
        games.append(game)
    return games


def pieces(fen):
    """Maps each occupied square, such as `e1`, to its piece letter."""
    at = {}
    for row, rank in enumerate(fen.split()[0].split("/")):
        file = 0
        for c in rank:
            if c.isdigit():
                file += int(c)
            else:
                at["abcdefgh"[file] + str(8 - row)] = c
                file += 1
    return at


def is_castling(at, move):
    return at[move[:2]] in "Kk" and move[0] == "e" and move[2] in "cg"


def from_san(text, fen, legal):
    """The move that `text` means, as UCI writes it."""
    at = pieces(fen)
    plain = text.rstrip("+#")
    if plain.upper().replace("0", "O") in ("O-O", "O-O-O"):
        file = "g" if len(plain) == 3 else "c"
        found = [m for m in legal if is_castling(at, m) and m[2] == file]
    elif plain in legal:
        return plain
    else:
        parts = SAN.fullmatch(plain)
        if not parts:
            raise BadGame(f"cannot read the move {text}")
        piece, file, rank, to, promotion = parts.groups()
        found = [m for m in legal
                 if at[m[:2]].upper() == (piece or "P") and m[2:4] == to
                 and file in ("", m[0]) and rank in ("", m[1])
                 and m[4:] == (promotion or "").lower()
                 and not (piece == "K" and is_castling(at, m))]
    if len(found) != 1:
        raise BadGame(f"{text} is {'ambiguous' if found else 'not a legal move'}")
    return found[0]


def to_san(move, fen, legal):
    """Without the signs for check and mate."""
    at = pieces(fen)
    piece, start, to = at[move[:2]].upper(), move[:2], move[2:4]
    if is_castling(at, move):
        return "O-O" if to[0] == "g" else "O-O-O"
    if piece == "P":
        takes = start[0] + "x" if start[0] != to[0] else ""
        return takes + to + ("=" + move[4].upper() if move[4:] else "")
    rivals = [m for m in legal if m != move and m[2:4] == to and at[m[:2]].upper() == piece]
    which = ""
    if rivals:
        if all(m[0] != start[0] for m in rivals):
            which = start[0]
        elif all(m[1] != start[1] for m in rivals):
            which = start[1]
        else:
            which = start
    return piece + which + ("x" if to in at else "") + to


class Analyst(Engine):
    """An engine that also handles games from a given position and returns its best line."""

    start = None

    def position(self, moves):
        text = "position " + (f"fen {self.start}" if self.start else "startpos")
        self.send(text + (" moves " + " ".join(moves) if moves else ""))

    def search(self, limit):
        """The score for the side to move, as the engine writes it, and its best line."""
        self.send("go " + limit)
        score, line = None, []
        *infos, last = self.until("bestmove")
        for info in infos:
            words = info.split()
            # A bound is not a score; the exact one follows.
            if words[:1] != ["info"] or "score" not in words or "lowerbound" in words or "upperbound" in words:
                continue
            i = words.index("score")
            score = (words[i + 1], int(words[i + 2]))
            line = words[words.index("pv") + 1:] if "pv" in words else []
        best = last.split()[1]
        if score is None:
            # In a wild position, a small limit can end the search before the first depth does.
            if limit == "depth 1":
                raise EngineError(f"{self.path} gave no score")
            return self.search("depth 1")
        return score, line if line[:1] == [best] else [best]


def centipawns(score):
    kind, n = score
    if kind == "mate":
        return CAP if n > 0 else -CAP
    return max(-CAP, min(CAP, n))


def chance(cp):
    return 1 / (1 + 10 ** (-cp / 400))


def grade(before, after):
    """The sign for a move that took the player from one score to another, or an empty string."""
    lost = chance(before) - chance(after)
    return next((sign for least, sign, _ in GRADES if lost >= least), "")


def count(n, what):
    return f"{n} {what if n == 1 else what.replace('cy', 'cie') + 's'}"


def show(score, side):
    """A score for the side to move, from White's point of view."""
    kind, n = score
    n = -n if side else n
    return f"#{n}" if kind == "mate" else f"{n / 100:+.2f}"


def in_san(engine, moves, line):
    """`line`, played after `moves`, for people to read."""
    moves, out = list(moves), []
    for move in line[:LINE_LENGTH]:
        engine.position(moves)
        fen, _ = engine.describe()
        side, number = fen.split()[1], fen.split()[5]
        if side == "w" or not out:
            out.append(number + ("." if side == "w" else "..."))
        out.append(to_san(move, fen, engine.legal()))
        moves.append(move)
    return " ".join(out)


def read_moves(engine, game):
    """Returns the moves as UCI writes them, and the FEN before each one and at the end."""
    variant = game.tags.get("Variant", "Standard")
    if variant.lower() not in ("standard", "chess", "normal", "from position"):
        raise BadGame(f"{variant} is not supported")
    engine.start = game.tags.get("FEN")
    engine.new_game()
    engine.position([])
    fen, _ = engine.describe()
    # A bad FEN leaves the old position in place.
    if engine.start and fen.split()[:2] != engine.start.split()[:2]:
        raise BadGame("the engine does not accept the starting position")
    moves, fens, problem = [], [fen], None
    for text in game.moves:
        try:
            moves.append(from_san(text, fen, engine.legal()))
        except BadGame as e:
            dots = "." if fen.split()[1] == "w" else "..."
            problem = f"stopped at move {fen.split()[5]}{dots}: {e}"
            break
        engine.position(moves)
        fen, _ = engine.describe()
        fens.append(fen)
    return moves, fens, problem


def analyze(engine, game, number, limit):
    """Returns the report on one game, and whether all of it could be analyzed."""
    tags = game.tags
    out = [f"Game {number}: {tags.get('White', '?')} - {tags.get('Black', '?')}, {game.result or '*'}"]
    about = [tags[t] for t in ("Event", "Date") if tags.get(t, "?").strip("?.")]
    if about:
        out[0] += f" ({', '.join(about)})"
    try:
        moves, fens, problem = read_moves(engine, game)
    except BadGame as e:
        return out[0] + f"\n  skipped: {e}\n", False

    engine.new_game()
    found = []
    for i, fen in enumerate(fens):
        engine.position(moves[:i])
        if i == len(moves) and not engine.legal():
            found.append((("mate", 0) if in_check(fen) else ("cp", 0), []))
        else:
            found.append(engine.search(limit))

    losses, signs, flagged = ([], []), ([], []), []
    for i, move in enumerate(moves):
        side = int(fens[i].split()[1] == "b")
        (before, line), (after, _) = found[i], found[i + 1]
        best, got = centipawns(before), -centipawns(after)
        # The next search sees further, so the engine's own move can look like a loss too.
        own = move == line[0]
        losses[side].append(0 if own else max(best - got, 0))
        sign = "" if own else grade(best, got)
        signs[side].append(sign)
        if sign:
            engine.position(moves[:i])
            played = to_san(move, fens[i], engine.legal())
            dots = "..." if side else "."
            flagged.append(f"  {fens[i].split()[5]}{dots} {played}{sign}".ljust(18)
                           + f"{show(before, side)} -> {show(after, 1 - side)}".ljust(20)
                           + f"better: {in_san(engine, moves[:i], line)}")

    for side, name in enumerate(("White", "Black")):
        if losses[side]:
            counts = ", ".join(count(signs[side].count(sign), what) for _, sign, what in GRADES)
            out.append(f"  {name}: ACPL {sum(losses[side]) / len(losses[side]):.0f}, {counts}")
    if not moves:
        out.append("  no moves")
    out += flagged
    if problem:
        out.append("  " + problem)
    return "\n".join(out) + "\n", problem is None


def read_text(path):
    with open(path, "rb") as f:
        data = f.read()
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:  # the PGN standard says Latin-1
        text = data.decode("latin-1")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def main():
    windows = os.name == "nt"
    default = os.path.join(os.path.dirname(__file__), "..", "bloodchess.exe" if windows else "bloodchess")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("pgn")
    p.add_argument("--engine", default=default)
    limit = p.add_mutually_exclusive_group()
    limit.add_argument("--nodes", type=int, default=200000,
                       help="positions per move (default %(default)s); the same report every time")
    limit.add_argument("--movetime", type=int, help="milliseconds per move instead")
    p.add_argument("--hash", type=int, default=16, help="megabytes per engine")
    p.add_argument("--concurrency", type=int, default=4, help="games at once")
    args = p.parse_args()
    if args.nodes < 1000 or args.concurrency < 1:
        p.error("--nodes must be at least 1000 and --concurrency at least 1")
    if args.movetime is not None and not 10 <= args.movetime <= 30000:
        p.error("--movetime must be from 10 to 30000")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    try:
        games = read_games(read_text(args.pgn))
    except OSError as e:
        p.error(f"cannot read {args.pgn}: {e.strerror}")
    if not games:
        print("no games found")
        return 1
    limit = f"movetime {args.movetime}" if args.movetime else f"nodes {args.nodes}"

    local, engines, lock = threading.local(), [], threading.Lock()

    def work(job):
        if not hasattr(local, "engine"):
            local.engine = Analyst(args.engine, args.hash)
            with lock:
                engines.append(local.engine)
        return analyze(local.engine, job[1], job[0], limit)

    complete = True
    pool = concurrent.futures.ThreadPoolExecutor(min(args.concurrency, len(games)))
    try:
        for report, whole in pool.map(work, enumerate(games, 1)):
            print(report, flush=True)
            complete = complete and whole
    except (EngineError, OSError) as e:
        print(f"FAILED: {e}")
        return 3
    finally:
        pool.shutdown(cancel_futures=True)
        for e in engines:
            e.close()
    return 0 if complete else 1


if __name__ == "__main__":
    sys.exit(main())

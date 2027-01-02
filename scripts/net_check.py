# Copyright (C) 2026 Faltiy
# SPDX-License-Identifier: GPL-3.0-only

"""Checks that the engine scores positions exactly as bullet's own integer code does.

Usage: python scripts/net_check.py ENGINE REFERENCE [--net quantised.bin] [--write]

Run it on every new net. REFERENCE is trainer/target/release/reference.exe. Without --net, it uses
the made-up net that src/nnue_tests.blood also builds. The 1,000 positions are 500 from random
games, every time the same, and the same 500 with the colors swapped and the board turned over.

--write saves the positions and bullet's scores in src/nnue_reference_tests.blood. Needed only if
the made-up net or the positions change.
"""

import argparse
import os
import random
import struct
import subprocess
import sys
import tempfile

WIDTH = 128
# As many pieces as the rules allow, pieces of one side only, and bare kings.
SPECIAL = [
    "NNNNNNNN/NN6/K1BBRRQ1/8/8/1q1rrbb1/7k/nnnnnnnn w",
    "K5bQ/PPPPPPPP/8/8/8/8/pppppppp/k5Bq w",
    "8/k7/8/8/8/1NBQKBN1/PPPPPPPP/1R5R w",
    "8/k7/8/8/8/1NBQKBN1/PPPPPPPP/1R5R b",
    "8/8/8/4k3/8/4K3/8/8 w",
    "8/8/8/4k3/8/4K3/8/8 b",
]


def made_up_net():
    """`test_net` in src/nnue_tests.blood must give the same numbers."""
    numbers, x = [], 1
    for i in range(771 * WIDTH + 1):
        limit = 60 if i < 768 * WIDTH else 200 if i < 769 * WIDTH else 127 if i < 771 * WIDTH else 16000
        x = (x * 1103515245 + 12345) % 2**31
        numbers.append((x >> 8) % (2 * limit + 1) - limit)
    raw = struct.pack(f"<{len(numbers)}h", *numbers)
    return raw + (b"bullet" * 11)[: -len(raw) % 64]


def mirror(position):
    board, side = position.split()
    return "/".join(reversed(board.split("/"))).swapcase() + (" b" if side == "w" else " w")


def random_positions(engine, count):
    """Every third position of random games."""
    rng = random.Random(1)
    found = dict.fromkeys(SPECIAL)
    p = subprocess.Popen([engine], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    while len(found) < count:
        fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        p.stdin.write("position startpos\n")
        for ply in range(240):
            p.stdin.write("go perft 1\n")
            p.stdin.flush()
            moves = []
            for line in p.stdout:
                if line.startswith("Time: "):
                    break
                if ": " in line and not line.startswith("Nodes"):
                    moves.append(line.split(":")[0])
            if not moves:
                break
            p.stdin.write(f"position fen {fen} moves {rng.choice(moves)}\nd\n")
            p.stdin.flush()
            for line in p.stdout:
                if line.startswith("Fen: "):
                    fen = line[5:].strip()
                if line.startswith("Key: "):
                    break
            if ply % 3 == 0 and len(found) < count:
                found[" ".join(fen.split()[:2])] = None
    p.communicate("quit\n")
    return list(found)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("engine")
    parser.add_argument("reference")
    parser.add_argument("--net")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if args.write and args.net:
        parser.error("--write is for the made-up net only")
    engine = os.path.abspath(args.engine)

    positions = random_positions(engine, 500)
    positions += [mirror(x) for x in positions]
    with tempfile.TemporaryDirectory() as folder:
        raw = args.net or os.path.join(folder, "quantised.bin")
        if not args.net:
            with open(raw, "wb") as f:
                f.write(made_up_net())
        fens = "".join(f"{x} - - 0 1\n" for x in positions)
        want = subprocess.run([os.path.abspath(args.reference), raw], input=fens, capture_output=True, text=True, check=True)
        want = [int(x) for x in want.stdout.split()]

        packed = os.path.join(folder, "packed.net")
        subprocess.run([engine, "pack-net", raw, packed], check=True)
        commands = f"setoption name EvalFile value {packed}\n"
        commands += "".join(f"position fen {x} - - 0 1\neval\n" for x in positions)
        said = subprocess.run([engine], input=commands + "quit\n", capture_output=True, text=True, check=True)
        if "position ignored" in said.stdout:
            sys.exit("FAILED: the engine refused a position, so its scores cannot be compared")
        # Not "Net: ", which has our own rules for bare kings and blocked positions in it.
        got = [int(x[9:]) for x in said.stdout.splitlines() if x.startswith("Raw net: ")]

    if not len(want) == len(got) == len(positions):
        sys.exit(f"FAILED: {len(positions)} positions, {len(want)} scores from bullet, {len(got)} from the engine")
    wrong = [x for x in zip(positions, want, got) if x[1] != x[2]]
    for position, a, b in wrong[:10]:
        print(f"{position}: bullet says {a}, the engine {b}")
    if args.write:
        rows = "".join(f'        ("{x}", {n}{"i32" if i == 0 else ""}),\n' for i, (x, n) in enumerate(zip(positions, want)))
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "nnue_reference_tests.blood")
        with open(path, "w", newline="\n") as f:
            f.write(
                "// Copyright (C) 2026 Faltiy\n// SPDX-License-Identifier: GPL-3.0-only\n\n"
                "// Made by `scripts/net_check.py --write`. Do not edit.\n\nnamespace nnue\n\n"
                "/// Positions and what bullet's own code says about them with `test_net`.\n"
                "priv fn reference() -> Vec<(str, i32)> {\n    [\n" + rows + "    ]\n}\n"
            )
        print(f"wrote {os.path.normpath(path)}")
    if wrong:
        sys.exit(f"FAILED: {len(wrong)} of {len(positions)} scores differ")
    print(f"ok: {len(positions)} scores are the same, from {min(want)} to {max(want)}")


if __name__ == "__main__":
    main()

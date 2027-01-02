# Third-party notices

bloodchess is released under the GNU General Public License, version 3 only, see [LICENSE](LICENSE). This file lists everything in the repository that comes from somewhere else, and what its license asks for. Add an entry in the same commit as anything new.

## Code

### bullet: MIT License

`trainer/src/main.rs` and `trainer/src/bin/reference.rs` contain code adapted from `examples/simple.rs` of [bullet](https://github.com/jw1912/bullet), at commit `43e36092f8d659da15de82e9c7c2267bda48afdb`.

```text
MIT License

Copyright (c) 2023 Jamie Whiting

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### Stockfish: GPL-3.0-or-later

`src/syzygy.blood`, `src/syzygy_file.blood` and `src/syzygy_index.blood` read Syzygy endgame tables, a format by Ronald de Man. They are our own code, but the layout of the files, the order in which positions are numbered, the two file signatures and the way captures are handled follow `src/syzygy/tbprobe.cpp` of [Stockfish](https://github.com/official-stockfish/Stockfish), Copyright (C) The Stockfish developers (see its `AUTHORS` file). Its license, version 3 or later of the GPL, allows use under version 3.

## Data in the source

| What | Where | Source | Terms |
|---|---|---|---|
| PeSTO material values and piece-square tables | `src/eval.blood` | Ronald Friederich (RofChade), from the [Chess Programming Wiki](https://www.chessprogramming.org/PeSTO%27s_Evaluation_Function) | No license is stated for the tables. We use only the numbers, with credit, and none of the page's code. Since BC-063 they are only where the `tune` command started: ours are fitted to our own games. The wiki's own text is CC BY-SA 3.0 |
| Mobility weights and usual numbers of moves | `EvalParams` in `src/params.blood` | `eval.cpp` of Fruit 2.1, Copyright 2004-2005 Fabien Letouzey | GPL, version 2 or later, which allows use under version 3. We use only the numbers. Two of the weights were changed by `tune` (BC-063) |
| The 781 Polyglot keys | `src/polyglot_keys.blood` | The [description of the book format](http://hgm.nubati.net/book_format.html) | The page says that anyone may implement the format, including in closed source. The keys first appeared in Polyglot, which is GPL too; the page's author holds that a table of random numbers cannot be under copyright. Every program that reads these books needs the same numbers. We use no code from Polyglot |
| Perft positions and counts | `src/movegen_tests.blood`, other tests, `src/bench.blood` and `scripts/build_release.blood` | [Chess Programming Wiki](https://www.chessprogramming.org/Perft_Results) | Facts about chess positions. The wiki's text is CC BY-SA 3.0 |
| 300 puzzles | `suites/lichess.epd` | The [Lichess puzzle database](https://database.lichess.org/#puzzles), file of 2026-12-24. The top of the file says how they were chosen | CC0 1.0 |
| 1,325 puzzles, sorted by theme | `suites/themes.epd` | The same database, downloaded on 2027-01-01 (SHA-256 of `lichess_db_puzzle.csv.zst`: `5ca83388...`). `scripts/puzzles.blood` chose them, and the top of the file has the limits | CC0 1.0 |
| Three positions from "Win at Chess" (`WAC.001` to `WAC.003`) | `src/epd_tests.blood` | The WAC test suite, from Fred Reinfeld's book | No license is stated. Facts about chess positions |
| Four mates and zugzwangs | The first four in `src/hidden.blood` | [Stockfish pull request 7442](https://github.com/official-stockfish/Stockfish/pull/7442) and our #209 | No license is stated for the positions. Facts about chess positions |
| A mate in two by Paul Morphy | `src/hidden.blood` | Paul Morphy (1837-1884) | Too old for copyright |
| Draws with the wrong bishop | `src/rules_tests.blood` | [Stockfish issue 6481](https://github.com/official-stockfish/Stockfish/issues/6481) | No license is stated. Facts about chess positions |

Not confirmed: the other positions in `src/bench.blood` and the tests do not say where they come from.

These are our own work, although such things are often copied:

- **Magic numbers** in `src/attacks.blood`: `scripts/find_magics.blood` makes all 128 of them from a fixed seed.
- **Zobrist keys** in `src/zobrist.blood`: computed from our own seed with SplitMix64, a published algorithm.
- **Viriformat** in `src/viriformat.blood`: our own code for a [published file format](https://github.com/cosmobobak/viriformat).
- **Training data:** only games the engine plays against itself (#101). No outside games, scores or weights.
- **Misjudged positions** in `suites/misjudged.epd`: from our own games against Stockfish 18. `scripts/misjudged.blood` chose them, and the best moves and expected scores in the file are Stockfish's output, not its code. Only for testing, never for training. The same holds for `suites/misjudged-openings.epd` and `suites/conversion.epd`, from our games against Stockfish 17.1.
- **Test openings:** `scripts/match.py` and `scripts/rating.blood` make them from a seed, as 8 random legal moves that an engine scores as roughly level. `suites/openings.txt`, for `rating.blood --openings`, has 40 well-known lines written down for this project, not taken from a book file.

## Programs we use but do not include

- **Stockfish** (GPL-3.0): `scripts/diff_fuzz.py` runs a copy that you supply, as a separate program, and compares the output. `scripts/rating.blood` and `scripts/misjudged.blood` run one too. What `src/syzygy*.blood` owes to Stockfish is under [Code](#code).
- **Opening books and endgame tables:** none are included.

## If you share built programs

**The engine, `bloodchess.exe`.** It contains parts of the [Blood](https://github.com/anomalyco/blood) standard library (MIT, Copyright (c) 2026 Anomaly), some of which come from other projects. Put these files next to the program in every release. `scripts/build_release.blood` collects them, except for the source:

- our `LICENSE` and `THIRD_PARTY_NOTICES.md`
- the full source of that version, or a link to it on the same page, as the GPL requires
- `LICENSE`, `THIRD-PARTY-NOTICES.md` and `UNICODE-LICENSE.txt` from the folder of the Blood version that built it. Rename the first two, so that they do not replace ours.

**The trainer: do not share built copies.** Our source in `trainer/` is GPL-3.0-only, but bullet always builds in two crates with copyleft licenses of their own:

| Crate | License |
|---|---|
| `sfbinpack` 0.6.5 | GPL-3.0 |
| `montyformat` 0.9.2 | AGPL-3.0 |

Anyone who shares a built `trainer` or `reference` program must follow the GPL and AGPL for the whole of it, including offering the full source. Building and running it yourself is fine. The engine contains none of this code, and a net that the trainer makes is its output, not a copy of it.

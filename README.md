# bloodchess

A club-level UCI chess engine built from scratch in [Blood](https://github.com/anomalyco/blood) (`v0.0.28`).

> **Status:** Playable over UCI, and now being made stronger (Milestone 3). The search has a transposition table, null move pruning, futility pruning, late move pruning and late move reductions. The evaluation is classical. The engine can also run a neural net, but none is included yet.
>
> **Rating:** about 2647 ± 79 (95% margin), a rough estimate for commit `2f27faf`. It comes from 400 games at 2+0.02 (2 seconds plus 0.02 per move) on a 2.30 GHz Xeon cloud machine, and rests only on Stockfish 17.1 held to its own `UCI_Elo` levels from 2200 to 2800. No engines with CCRL ratings were played, and the margin does not cover how well those levels fit this fast clock. See the [rating log](docs/writeup.md#72-rating-log).

## Overview

`bloodchess` explores building a fast, correct, zero-allocation classical chess engine using Blood's compile-time ownership (no GC, no lifetimes), hardware bit-manipulation intrinsics (`std/bits.blood`), typed effects (`needs` / `provide`), and built-in profiling/budget tools.

See [`docs/writeup.md`](docs/writeup.md) for the full design document, architecture diagram, Blood-specific tradeoffs, testing strategy, and roadmap, and [`docs/issues.md`](docs/issues.md) for the engineering backlog, and [`docs/training.md`](docs/training.md) for how the evaluation will be trained.

## Features

What works today:

- **Board:** bitboards with plain magic bitboards (no `pdep`/`pext`, for broad AMD/Intel performance) and incremental Zobrist hashing
- **Move generation:** legal moves, tested with the standard `perft` positions
- **Search:** iterative deepening with aspiration windows, principal variation search, quiescence search and a transposition table
- **Pruning and reductions:** null move, reverse futility, futility and late move pruning, razoring, static exchange evaluation, late move reductions
- **Move ordering:** captures by value and history, killers, countermoves and quiet history
- **Evaluation:** material and piece-square tables, mobility, danger to the kings, passed and isolated pawns, rook files and king distance to passed pawns, tapered from middlegame to endgame, driving a bare king to where it can be mated, and exact results for king and pawn against king
- **Neural nets:** set the `EvalFile` option to a net made with the trainer in `trainer/`, see [`docs/training.md`](docs/training.md). Without one, the classical evaluation is used
- **UCI:** time management, `stop` during a search, pondering, `searchmoves`, and the options `Hash`, `Clear Hash`, `Threads`, `Move Overhead`, `MultiPV`, `UCI_ShowWDL`, `ContemptElo`, `Personality`, `Use MCTS` (experimental, much weaker), `UCI_Chess960`, `EvalFile`, `BookFile` and `SyzygyPath`
- **Browser:** one page with the engine and a board, which needs no server, see [Play in a browser](#play-in-a-browser)
- **Training games:** `bloodchess datagen` plays them and `bloodchess check-data` checks them
- **Tests:** the UCI loop runs against fake input, output and clock, and `@budget(max_heap_allocs: 0)` tests keep the hot paths free of heap allocations

Planned, among others:

- A first trained net ([#168](https://github.com/Faltiy/bloodchess/issues/168))

See the [open issues](https://github.com/Faltiy/bloodchess/issues) for the rest.

## Play in a Chess Program

`bloodchess` has no board of its own. Build it ([Release Build](#release-build)), then add it to a UCI program by its full path, `target/release/bloodchess-...`:

- **[CuteChess](https://github.com/cutechess/cutechess)** (window): **Tools > Settings > Engines > Add**, choose the file under **Command**, set **Protocol** to `uci` and press **OK**. Then **Game > New**.
- **CuteChess** (command line), two games against itself:

  ```
  cutechess-cli -engine name=a cmd=ENGINE -engine name=b cmd=ENGINE -each proto=uci tc=1+0.05 option.Hash=16 -games 2 -pgnout games.pgn
  ```

- **[FastChess](https://github.com/Disservin/fastchess)** (command line), the same:

  ```
  fastchess -engine name=a cmd=ENGINE -engine name=b cmd=ENGINE -each tc=1+0.05 option.Hash=16 -rounds 1 -repeat -pgnout file=games.pgn
  ```

- **[Arena](http://www.playwitharena.de)** (window): **Engines > Install New Engine**, choose the file, and `UCI` as its type.

Tried on Windows with this build: both command lines, with CuteChess 1.5.1 and FastChess 1.8.3-alpha. **Not tried:** the steps for the two windows. Those for CuteChess follow the labels in its source, those for Arena are from memory.

## Opening Book

The engine can play from a Polyglot opening book (`.bin`). None is included. Set the `BookFile` option in your chess program to the path of one, or send:

```
setoption name BookFile value C:\path\to\book.bin
```

Leave it unset when you test one version against another.

## Endgame Tables

With [Syzygy](https://syzygy-tables.info) files the engine plays endings with up to 5 men perfectly. None are included. Set the `SyzygyPath` option to the folder with the `.rtbw` and `.rtbz` files, or to several separated by `;`:

```
setoption name SyzygyPath value C:\path\to\syzygy
```

All `.rtbw` files are kept in memory. Files with 5 men are not tested yet, see section 4.30 of [`docs/writeup.md`](docs/writeup.md).

## Play in a Browser

```powershell
blood run scripts/build_web.blood -- target/board.html
```

Then open `target/board.html`. It needs LLVM's `wasm-ld` to build. See [section 4.20](docs/writeup.md#420-in-the-browser) of the writeup.

## Development

Requires Blood `v0.0.28` (Windows `x86_64-pc-windows-msvc` requires Clang 16+, `lld-link`, Visual Studio C++ Build Tools, and a Windows 10/11 SDK):

```powershell
blood test
blood check
blood lint
blood build main --opt 3 --lto full -o bloodchess.exe
```

Or run all four at once, with the MSVC libraries located for you:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/verify.ps1
```

For the fastest engine, which takes about three times as long to build and needs LLVM's `llvm-profdata`:

```powershell
blood run scripts/build_fast.blood -- bloodchess.exe "C:\Program Files\LLVM\bin\llvm-profdata.exe"
```

### Release Build

Needs Git, Clang and Blood `v0.0.28`: unpack its archive from the [release page](https://github.com/anomalyco/blood/releases/tag/v0.0.28) and put the folder with the `blood` program on the `PATH`. Windows also needs the tools listed above. Then, in a terminal:

```
git clone https://github.com/Faltiy/bloodchess
cd bloodchess
blood run scripts/build_release.blood
```

This builds the engine, checks it (`uci`, `perft 6` and `bench`) and fills `target/release` with the program, its SHA-256 and the license files to share with it. The program needs a processor with AVX2, if it is an x86-64 one. It publishes nothing.

If linking fails with `could not open 'msvcrt.lib'`, see [Windows setup notes](docs/writeup.md#51-windows-setup-notes).

To find the bad moves in your own games (needs Python):

```powershell
python scripts/analyze_pgn.py games.pgn
```

## Credits

Built with [Claude Code](https://claude.com/claude-code), Anthropic's coding agent, which wrote much of the code, tests and documentation under the direction of [Faltiy](https://github.com/Faltiy).

## License

Copyright (C) 2026 Faltiy. GNU General Public License, version 3 only (`GPL-3.0-only`), see [`LICENSE`](LICENSE). You may use, change and share `bloodchess`, but if you distribute it or a program based on it, you must do so under the same license and provide the source. It comes without any warranty.

Earlier versions, whose `LICENSE` file says MIT, stay under the MIT license.

Code and data from others, and what to include when you share a built program, are in [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).

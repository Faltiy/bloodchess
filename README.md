# bloodchess

A club-level UCI chess engine built from scratch in [Blood](https://github.com/anomalyco/blood) (`v0.0.27`).

> **Status:** Playable over UCI (Milestone 2). It has a transposition table but no pruning yet, so it is not strong.

## Overview

`bloodchess` explores building a fast, correct, zero-allocation classical chess engine using Blood's compile-time ownership (no GC, no lifetimes), hardware bit-manipulation intrinsics (`std/bits.blood`), typed effects (`needs` / `provide`), and built-in profiling/budget tools.

See [`docs/writeup.md`](docs/writeup.md) for the full design document, architecture diagram, Blood-specific tradeoffs, testing strategy, and roadmap, and [`docs/issues.md`](docs/issues.md) for the complete 154-issue engineering backlog (`BC-001`–`BC-154`), and [`docs/training.md`](docs/training.md) for how the evaluation will be trained.

## Planned Features

- Bitboards + plain magic bitboards (avoiding `pdep`/`pext` for broad AMD/Intel performance)
- Incremental Zobrist hashing with `@overflow(wrap)`
- Verified move generator passing standard `perft` suites
- Zero-allocation hot paths enforced with `@budget(max_heap_allocs: 0)`
- UCI protocol with effect-mocked unit tests (`needs { std.sys.Stdio, std.sys.Clock }`)
- Iterative deepening, Alpha-Beta/PVS, Quiescence search, Transposition Table, move ordering, NMP, LMR, and tapered PeSTO-style evaluation

## Opening Book

The engine can play from a Polyglot opening book (`.bin`). None is included. Set the `BookFile` option in your chess program to the path of one, or send:

```
setoption name BookFile value C:\path\to\book.bin
```

Leave it unset when you test one version against another.

## Development

Requires Blood `v0.0.27` (Windows `x86_64-pc-windows-msvc` requires Clang 16+, `lld-link`, Visual Studio C++ Build Tools, and a Windows 10/11 SDK):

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

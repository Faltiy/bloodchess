# bloodchess — Project Writeup

> **Status:** Plays whole games over UCI. Milestones 0 and 1 are done, 2 to 4 still have open issues (section 6). No release has been tagged  
> **Repository:** `Faltiy/bloodchess` (public)  
> **Target Language:** [Blood](https://github.com/anomalyco/blood) (`v0.0.28`, pre-alpha)  
> **Primary Target:** Native Windows `x86_64-pc-windows-msvc` (with WSL2 Linux as fallback)  
> **License:** GPL-3.0-only  
> **Last Updated:** 2027-01-01, checked against commit `7dac46b`

---

## 1. Overview & Motivation

Build a fast, correct, **club-level** UCI chess engine **from scratch** in **Blood** — Anomaly's memory-safe, GC-free systems programming language (`v0.0.28`, released December 30, 2026).

Why Blood makes an interesting host for a chess engine:
- **Zero-GC, lifetime-free ownership** with native LLVM compilation (`x86_64-pc-windows-msvc`, Linux, macOS, and WebAssembly).
- **Hardware bit-manipulation intrinsics** in `std/bits.blood` (`std.u64.trailing_zeros`, `leading_zeros`, `popcount`, `clear_lowest`, `mask_below`, `bit`, `prefix_xor`, `clmul`, `swap_bytes`, `reverse_bits`, `mul_hi`, `mul_wide`).
- **Built-in verification & profiling primitives** directly suited to engine correctness and NPS tuning:
  - `@overflow(wrap)` per function for Zobrist hashing and magic bitboards. Release builds keep overflow checks everywhere else.
  - `@budget(max_heap_allocs: 0)` to enforce **zero heap allocations** inside hot search/movegen paths, placed on private test wrappers because a budget stops inlining.
  - Typed effects (`needs { ... }`, `provide { ... }`) to test the UCI loop deterministically with fake stdin/stdout/clock.
  - Built-in property-based testing (with automatic shrinking) and `blood bench` / `blood profile` (`--asm`, `--alloc`, `--compare`).
- **Bonus target:** Blood compiles to compact WebAssembly, leaving the door open for a browser-playable version later.

> **Pre-alpha reality check:** Blood is early `0.x` pre-alpha with **no backward compatibility before 1.0**, and Windows `x86_64` is explicitly marked **experimental**. We pin `v0.0.28`, keep modules flat and small, and avoid relying on unstable third-party packages.

---

## 2. Goals & Non-Goals

### Goals
1. **100% legal, verified move generator** passing standard `perft` suites (starting position, Kiwipete, endgame/promotion/en-passant/castling edge cases).
2. **UCI protocol support** (`uci`, `isready`, `ucinewgame`, `position`, `go`, `stop`, `quit`, plus `perft` debug command) compatible with standard GUIs/harnesses (CuteChess, FastChess, Arena, Banksia).
3. **Club-level classical search & evaluation** implemented purely in Blood:
   - Bitboards + plain magic bitboards for sliding pieces (avoiding `pdep`/`pext`, which Blood's perf guide flags as slow on AMD Zen 1/2).
   - Incremental Zobrist hashing.
   - Iterative deepening Negamax with Alpha-Beta/PVS pruning, Quiescence search, Transposition Table, MVV-LVA / Killer / History move ordering, Null Move Pruning, and Late Move Reductions (LMR).
   - Tapered PeSTO-style Piece-Square Table evaluation (opening/endgame interpolation) with pawn/king basics.
4. **Zero-allocation inner loop** verified with `@budget(max_heap_allocs: 0)` and measured with `blood bench` and `scripts/speed.py`.
5. **Living engineering notes & reproducible benchmarks** (NPS, perft times, self-play/SPRT Elo progression across milestones).

### Non-Goals (for v1)
- NNUE / machine-learned evaluation. The engine can already run a net given with `EvalFile`, but none comes with it. It follows once the classical search is strong enough to teach it: see [`training.md`](training.md).
- Multi-threaded search was not a goal of the first version. It came later (section 4.29).
- An opening book or endgame tables that come with the engine. It can read those you supply: see `BookFile` in section 4.7 and `SyzygyPath` in section 4.30.
- Custom GUI (use standard UCI clients first; native `pkg/ui` or WebAssembly UI is an optional stretch goal).

---

## 3. High-Level Architecture

```mermaid
flowchart LR
    Main["main.blood\n(Entry, commands)"] --> UCI["uci.blood, link.blood\n(UCI, stdin on a second task)"]
    Main --> Tools["datagen, dataset, tuner, tactics, ...\n(Other commands)"]
    Tools --> Search
    UCI --> Search["search.blood\n(ID, PVS, QS, pruning, clock)"]
    UCI --> Book["polyglot.blood\n(Opening book)"]
    Search --> Picker["picker.blood, ordering.blood\n(Staged moves, history)"]
    Search --> TT["tt.blood\n(Transposition table)"]
    Search --> Eval["eval.blood, evals.blood\n(Tapered terms, recent scores)"]
    Search --> Net["nnue.blood, tracker.blood\n(Optional net)"]
    Search --> See["see.blood\n(Exchanges)"]
    Picker --> See
    Picker --> MoveGen["movegen.blood\n(Legal moves, perft)"]
    MoveGen --> Board["board.blood\n(Bitboards, make and unmake)"]
    Eval --> Board
    Net --> Board
    See --> Board
    Board --> Attacks["attacks.blood\n(Leaper and magic tables)"]
    Board --> Zobrist["zobrist.blood\n(Incremental hash)"]
    Board --> Types["types.blood\n(Square, Piece, Move, UndoInfo)"]
```

The diagram shows the main paths, not every use. `board.blood` also takes the piece-square values from `eval.blood`, to keep their sums up to date with each move.

### State on 2027-01-01

Commit `7dac46b` of `main`. The project is still changing, and this is not a release: `--version` says 0.0.1, and nothing was tagged.

| | |
|---|---|
| Size | 45 source files in `src/` with 10,551 lines, and 44 test files with 8,570 |
| Tests | 418, slow ones included, all passed on Linux |
| `bench` | 193,921 nodes at depth 9 |
| Search | One thread, or several that share the table (section 4.29). Iterative deepening with aspiration windows, principal variation search, a transposition table that quiescence search uses too, null moves, late move reductions, and the pruning listed in section 7.1 |
| Evaluation | The hand-written terms of section 4.5. A net only if the user gives one |
| Perft and search speed | 26.4 M, 25.7 M and 2.45 M nodes per second for `startpos` perft 6, Kiwipete perft 5 and `bench 12`, on a busy PC: row "State of `main`" in section 7 |
| Tactics, 100,000 nodes | 258 of 300 Lichess puzzles and 248 of 300 WAC positions (section 7.4) |
| Strength | Measured once against other engines: 2647 ± 79 for the older commit `2f27faf` (section 7.2). Gains of single changes are in section 7.1 |
| Work with Blood | Section 4.28 |

### Module Layout

| File | Responsibility | Key Blood Features Used |
|---|---|---|
| `package.blood` | Package manifest, entry point, capabilities (`.Stdio`, `.Clock`, `.Process`, `.Scheduler`, `.Env`, `.Fs`) | Data-in-Blood config |
| `src/types.blood` | `Square`, `Color`, `Piece`, packed `Move` (`u16`), `CastlingRights`, `UndoInfo` | `@derive(Copy, Eq)` value types |
| `src/attacks.blood` | Precomputed knight/king/pawn tables + plain magic bitboards for rook/bishop/queen | `@overflow(wrap)`, fixed arrays `[u64; 64]` |
| `src/bitboard.blood` | File and rank masks, shifts that never wrap, `pop_lsb` | `std.u64` helpers |
| `src/zobrist.blood` | SplitMix64 keys for pieces, side, castling and en passant file | `@overflow(wrap)`, compile-time `const` table |
| `src/board.blood` | 12 piece bitboards + 3 occupancy bitboards, mailbox, incremental hash, attack detection, `make_move` / `unmake_move`, invariant check | Fixed-size history, `priv` fields only `board` can write |
| `src/castling.blood` | Where castling starts, when it is allowed, and how its moves and rights are written, for normal chess and Chess960 | Normal chess is a compile-time `const` |
| `src/fen.blood` | FEN reading with typed errors, and writing | `fails { FenError }` |
| `src/movegen.blood` | Pseudo-legal & legal move generation, also in two halves (captures and queen promotions, and the rest), tests for remembered moves, UCI move parsing, `perft` | Fixed stack buffers (zero heap alloc) |
| `src/rules.blood` | Mate, stalemate and the draw rules | Exhaustive `match` |
| `src/score.blood` | Score limits, mate distances, UCI score text | Overflow checks stay on |
| `src/tt.blood` | Transposition table: 16 bytes per slot, one result in each, any size from 1 to 1024 MB. Threads can share it without locks (section 4.29) | `std.u64.mul_hi` indexing (no `%`), `std.sync.Atomic<u64>` |
| `src/eval.blood` | Material, piece-square bonuses, mobility, passed and isolated pawns, rook files and king distance to passed pawns, tapered from middlegame to endgame, and the drive against a bare king | Pure `Copy` arithmetic |
| `src/king_safety.blood` | What each side attacks, for mobility and for the danger to the kings (section 4.5) | Both are counted in one pass over the pieces |
| `src/blocked.blood` | Whether a position is blocked for good, so that extra pieces do not help (section 4.31) | Tested against a solver that tries every move |
| `src/kpk.blood` | Exact results of king and pawn against king, worked out at compile time (section 4.34) | Equal to a second solution by playing every legal move, for every position and both colors |
| `src/endings.blood` | Whether the weaker side holds a known ending although it is a rook, a queen, two knights or the last pawn down (section 4.34) | Tested with known studies; compared with exact results |
| `src/evals.blood` | A small table of evaluations of recent positions, classical or by a net | Tested to match `evaluate`, and a net search without it, exactly |
| `src/personality.blood` | What a `Personality` adds to the evaluation (section 4.32) | The normal engine skips it, so its weights stay constants |
| `src/eval_trace.blood` | The `eval` command: every evaluation term as a table, for both sides | Never called by the search; tested to match `evaluate` exactly |
| `src/eval_terms.blood` | The evaluation as a sum of weights times counts, for the tuner | Never called by the search; tested to match `evaluate` |
| `src/eval_report.blood` | The `eval-report` command: where the evaluation is most wrong, by our own search or by another engine (section 4.12) | Same report on every run |
| `src/tuner.blood` | The `tune` command: fits the evaluation weights to game results (`docs/training.md`) | Only suggests weights |
| `src/see.blood` | Whether a series of captures on one square wins enough | Stops once the answer is certain; tested against the full exchange |
| `src/ordering.blood` | Which moves to try first: MVV-LVA with capture history, killers, countermoves, history by whether the squares are attacked, losing captures | Scores bounded by construction, so no overflow |
| `src/picker.blood` | Hands out moves best first, in stages: hinted move, good captures, killers and countermove, the rest. Quiet moves are generated only if the earlier ones fail | Tested to hand out every legal move exactly once |
| `src/params.blood` | Every number of the search, move ordering, clock and evaluation terms that can be tuned (section 4.19) | One `Copy` struct, constant in normal builds |
| `src/spsa.blood` | The `spsa` command: tunes those numbers by playing games (section 4.21) | Pure steps, so the tests need no games |
| `src/corrections.blood` | Correction history: corrects the static value by what searches found with the same pawns or the same pieces of one color | Entries bounded by construction, like those of `ordering` |
| `src/stack.blood` | What the search remembers about each ply: move, killers, static value, check, counters | Empty frames on both sides, so looking back from the root needs no test and no bounds check |
| `src/checks.blood` | Which quiet moves give check, told without making them | Tested against making every move |
| `src/search.blood` | Iterative deepening, principal variation search with pruning and reductions, quiescence search | `needs { std.sys.Clock, Control }`, so tests can fake time and `stop` |
| `src/timing.blood` | How much of the planned time a move gets, by the share of the work that went into it | Plain counting, so the tests need no clock |
| `src/helpers.blood` | Threads that search along and share the tables (section 4.29) | `scope` / `fork`, `std.tasks.par_for_chunks_mut`, `std.sync.Mutex` |
| `src/mcts.blood` | The experimental option `Use MCTS`: a tree of positions, each judged by a shallow search (section 4.33) | Never used by the normal search |
| `src/hidden.blood` | The `hidden` command: short mates and zugzwangs that pruning can hide, and the nodes to find each | Same count on every run and machine |
| `src/bench.blood` | The `bench` command: 24 fixed positions and the node count that `bench.txt` records | Same count on every run and machine |
| `src/stats.blood` | Counts of what the search does, for a build made with `scripts/build_stats.blood` (section 4.8) | A `const` switch, off in normal builds |
| `src/san.blood` | Moves in algebraic notation (`Nxf7+`), written strictly and read forgivingly | Not on a hot path; no UCI command uses it |
| `src/epd.blood` | EPD test positions: `bm`, `am`, `id`, `ce`, and `c0` point lists | Parses text; reading the file is up to the caller |
| `src/viriformat.blood` | Training games to bytes and back, in the format the bullet trainer reads | `std.bytes`, typed read errors |
| `src/datagen.blood` | The `datagen` command: the engine plays itself and writes training games | A game depends only on seed, number, node limit, net and engine, so a killed run can continue |
| `src/dataset.blood` | The `check-data` command: accepts or rejects a file of training games and reports what is in it | `needs { std.sys.Fs }`, tested on an in-memory file system |
| `src/net_scale.blood` | The `scale-net` command: gives a net the factor that puts its scores on the scale of another | Tested with made-up nets on 1,000 fixed positions (`src/scale_positions.blood`) |
| `src/nnue.blood` | Neural nets: the `pack-net` command, the checks behind `EvalFile`, and the score of a position | `std.simd.i16x16`; tested to match the trainer's own code exactly |
| `src/sparse.blood` | An experiment the engine does not use: skipping zeros in the output layer of a net (section 4.17) | `std.simd` against plain code, equal bit for bit |
| `src/tracker.blood` | Follows the net's first layer from move to move during a search | One row per ply, allocated once; tested against a full rebuild |
| `src/polyglot.blood`, `src/polyglot_keys.blood` | Polyglot opening books behind `BookFile`: the format's own position hash, lookup and choice of move | Binary search over the file's bytes, tested on an in-memory file system |
| `src/syzygy.blood`, `src/syzygy_file.blood`, `src/syzygy_index.blood` | Syzygy endgame tables behind `SyzygyPath`: probing and the choice at the root, the file format, and the numbering of positions (section 4.30) | Every offset in a file is checked with typed errors; tests write their own small tables |
| `src/uci.blood` | UCI commands, options, output and time per move | `needs { std.sys.Stdio, std.sys.Clock, std.sys.Fs, std.tasks.Tasks }` |
| `src/wdl.blood` | Win, draw and loss chances from score and material, for `UCI_ShowWDL` and `ContemptElo` (section 4.25) | None |
| `src/wdl_fit.blood` | The command `fit-wdl`, which fits those chances to our own games | `needs { std.sys.Stdio, std.sys.Fs }` |
| `src/link.blood` | Reads stdin on a second task, so commands are heard during a search | `scope` / `fork`, `std.sync.Channel` |
| `src/benches.blood` | Small benchmarks for `blood bench` | `std.perf.Bencher` |
| `src/main.blood` | Entry point. `provide { std.sys.Host }` is allowed only in roots (`main` and tests) and is lazy | `pub fn main() -> u8` |
| `src/tactics.blood` | The `tactics` command: counts the test positions that any UCI engine solves (section 4.13) | `needs { std.sys.Stdio, std.sys.Process, std.sys.Fs }` |
| `src/uci_engine.blood` | Runs another UCI engine as a child process, for `tactics` and `eval-report` | `std.sys.IoChild`, with a time limit on every answer |
| `scripts/build_fast.blood` | Builds the fastest engine, with profile-guided optimization | A `std`-only script |
| `scripts/build_release.blood` | Builds, checks and hashes the engine to give to others (section 5) | A `std`-only script |
| `scripts/build_stats.blood` | Builds an engine that prints search statistics after `bench` | A `std`-only script |
| `scripts/build_tune.blood` | Builds an engine whose search numbers are UCI options (section 4.19) | A `std`-only script |
| `scripts/build_web.blood`, `web/` | Builds the engine and a board as one page for a browser (section 4.20) | WebAssembly in a Web Worker |
| `scripts/check_repo.blood` | Fails on new code that is not Blood and on missing license headers | A `std`-only script; reads the file list from stdin |
| `scripts/check_commits.blood` | Fails on commits that credit Claude as author, committer or co-author | A `std`-only script; reads `git log` from stdin |
| `scripts/find_magics.blood`, `scripts/depth.blood`, `scripts/rating.blood`, `scripts/puzzles.blood` | Find the magic numbers, compare search depth, estimate the rating, choose puzzles by theme | `std`-only scripts |
| `scripts/style.blood` | Draws, length and sacrifices in the games of a saved match (section 4.32) | A `std`-only script; `@derive(std.Json)` |
| `scripts/*.py`, `scripts/*.ps1` | The gate, matches, speed, fuzz and shutdown tests, from before the rule that new code is Blood | None, they are Python and PowerShell |
| `trainer/` | Trains the nets with bullet, in Rust. Not part of the engine, see `docs/training.md` | None, it is Rust |
| `src/*_tests.blood` | Perft suite, FEN round-trip tests, property tests, zero-alloc `@budget` tests, mocked UCI tests | `provide { ... }`, property shrinking |

---

## 4. Technical Design Choices

### 4.1 Board & Move Representation
- **Bitboards:** `12` piece-type bitboards (`u64` × 2 colors × 6 pieces) + `3` occupancy bitboards (White, Black, All).
- **Mailbox:** `[u8; 64]` piece array alongside bitboards for O(1) "what piece is on square `sq`?" lookups during captures and `make_move`.
- **Move encoding (`u16`):**
  - Bits `0..=5`: `from` square (0–63)
  - Bits `6..=11`: `to` square (0–63)
  - Bits `12..=15`: flags (quiet, double pawn push, king/queen castle, capture, en passant, 4 promotion types, 4 capture-promotion types)
  - Castling holds the king's two squares, also in Chess960, where they can be the same or the second can be the rook's. The flag tells it from a step of the king. Most engines write "king takes own rook" instead; this way the tables indexed by target square, and so `bench`, did not change
- **Undo stack:** Fixed-size history array storing `captured_piece`, `castling`, `ep_square`, `halfmove_clock`, `zobrist_hash`, the evaluation sums and the king threats — zero allocation, instant `unmake_move`.
- **Bitboard helpers:**
  - `pop_lsb`: `sq = bb.trailing_zeros()`, `bb = std.u64.clear_lowest(bb)`
  - Vertical flip (for Black PST indexing): `sq ^ 56` (or `bb.swap_bytes()` for whole bitboards)

### 4.2 Sliding Piece Attacks
- **Plain magic bitboards** using `@overflow(wrap)` multiplication and shift. The 128 magic numbers are embedded; `scripts/find_magics.blood` reproduces them from a fixed seed.
- **Threats to the king of the side to move are kept with the position.** `Board.king_threats` finds checkers, pinned pieces and pinners in one pass. Every move does this for the side that is next and saves the old answer in `UndoInfo`, so testing for check, generating moves and judging exchanges only look it up. For the other king they are worked out on request: keeping those too, or filling them in only when first needed, was not faster (BC-069 in section 7). Repetitions are still looked up in the history when the search asks: working them out with every move was not faster either.
- **Tables are computed `const`s.** Blood has no mutable globals, but it can run a function at compile time (`const T: [u64; 64] = build()`). All attack tables work this way, so there is no startup work, no table argument to pass through board, movegen and search, and no heap use. The rook table needs `@budget(max_steps: 400_000_000)` because the default limit is 50 million steps.
  - Measured on 2026-12-30: a build with an empty Blood database takes about 6 s, the exe grows to about 1 MB, and startup time does not measurably change. A 102,400-entry literal also compiles (about 4 s), but would need a very large source file.
  - `blood profile --alloc` cannot count run-time allocations on Windows, so a `@budget(max_heap_allocs: 0)` test covers that.
- Avoid `pdep`/`pext` initially per Blood's performance guide so binaries stay fast on AMD Zen 1/2 as well as Intel/newer AMD CPUs.
- Keep magic table sizing compact (~800 KB rook + ~40 KB bishop ≈ < 1 MB, fitting comfortably in L3 cache). Each square has its own offset and only the entries it needs (section 4.23).

### 4.3 Arithmetic & Safety Nuances in Blood
- **Checked arithmetic by default:** Blood traps integer overflow unless a function is annotated `@overflow(wrap)`.
  - Annotate Zobrist hashing, PRNG, and magic indexing explicitly with `@overflow(wrap)`.
  - Keep evaluation/search math checked (in release builds too) to catch accidental score overflows early (e.g., mate score ± ply edge cases).
  - A score stored in the transposition table is clamped (BC-133) to ±32,767, before and after the ply is added, so that a wrong score cannot stop the engine in the middle of a game.
  - The table of recent evaluations (`src/evals.blood`) uses -32,768 for "not known" and does not keep a score that is as low or does not fit in 16 bits.
- **No implicit integer casts (`as`):** Use explicit `.to_u64()`, `.to_u32()`, `.to_i32()`, etc.
- **No trailing semicolons; `let` is mutable by default** (use `let x: T = ...`, not `let mut`).
- **Explicit `pub` / `priv`** visibility on all items and struct fields.

### 4.4 Testing & Verification Strategy

| Engine Bug Class | How We Catch It in Blood |
|---|---|
| Subtle `make_move` / `unmake_move` corruption | **Property test:** generate random legal move sequences; assert FEN + Zobrist + occupancies match byte-for-byte after unmake |
| Illegal castling, pins, en passant discovery checks | Standard **Perft** suite (`startpos` d1–d6, Kiwipete d1–d5, Pos 3–6) |
| Move rules that our own tests also get wrong | `scripts/diff_fuzz.py`: compares positions, legal moves and perft 1 to 3 with Stockfish on 10,000 positions from random games, and shrinks any mismatch to a short example |
| Zobrist incremental update drift | Debug invariant comparing incremental hash vs. full recompute after every move |
| Hidden heap allocations slowing down search | `@budget(max_heap_allocs: 0)` wrapper test around `perft` and `search` |
| Brittle UCI parsing / clock timeout bugs | Effect-mocked unit tests using `provide { ... }` for fake `Stdio` and deterministic `Clock` |
| Mates announced that are not there | `src/mate_tests.blood`: 40 positions whose mate distances a separate brute-force solver confirms. No announced mate may be shorter, and each reported line must end in mate |
| Short mates and zugzwangs that pruning hides | `src/hidden_tests.blood`: 18 positions, each with a limit of nodes within which it must be solved (section 4.15) |
| Scores outside the window clamped to it, `-INF` leaking out, or stored as the wrong kind | `src/search_tests.blood`: with pruning off, results for narrow windows are compared with the full-window value, and each table entry with the result it came from |
| Performance regressions | `blood bench --save baseline` → `blood bench --compare baseline` + `blood profile --asm` |

### 4.5 Evaluation Rules

Fruit beat much larger engines with a few well-tuned evaluation terms, so `eval.blood` stays small. A new term is merged only if it:

1. **Measures something no other term does.** Say in the pull request which existing terms come closest.
2. **Never touches the heap**, checked by the `@budget(max_heap_allocs: 0)` test in `eval_tests.blood`.
3. **Is symmetric:** the test that compares positions with their mirror images passes, with a position that uses the term.
4. **Wins its own match:** `scripts/match.py` accepts it against the build without it. Test one term at a time.
5. **Has a row in `eval_trace.blood`**, which the `eval` command prints. A test compares that table with `evaluate` and fails when a term is missing. The same goes for `eval_terms.blood`, which the tuner uses (`docs/training.md`).

Add terms in this order, each measured before the next: tapered piece-square tables, mobility, basic pawn structure, then anything else. Mobility passed only once it was skipped where it cannot matter; counting it everywhere cost more than it gained (section 7.1).

| Term | Why it is there | Match |
|---|---|---|
| Material and piece-square bonuses | The largest part of any evaluation. The tables began as PeSTO's by Ronald Friederich, published on the [Chess Programming Wiki](https://www.chessprogramming.org/PeSTO%27s_Evaluation_Function), and were fitted to our own games with `tune` (BC-063, `docs/training.md`), like most weights below. | Baseline |
| Tapering by phase | A king should hide in the middlegame and walk to the center in the endgame; one table cannot say both. | +148 ± 50, see section 7.1 |
| Side to move, 10 centipawns | Having the move is an advantage the piece tables cannot see. | +40 ± 22, see section 7.1 |
| Mobility | The tables price a square, not whether the piece on it is shut in. Closest term: the piece-square bonuses, so a usual number of moves adds nothing. Limited to ±100, so that `evaluate_within` can skip it when it cannot bring the score back between alpha and beta. | +35 ± 20, see section 7.1 |
| Passed pawns, by rank | The tables pay every pawn for advancing, but not for having a free path. Closest term: the pawn piece-square bonuses. | +19 ± 14, see section 7.1 |
| Isolated pawns, 9 and 13 centipawns | Only pieces can defend them. Closest term: passed pawns, which looks at enemy pawns and not at friendly ones. | +15 ± 11, see section 7.1 |
| Rooks on open files, 25 and 8 centipawns, and half-open ones, 12 and 11 | A file without its own pawns is a rook's way into the enemy position. Closest term: mobility, which counts the squares but not that they stay free. | +27 ± 17, see section 7.1 |
| Distance of both kings to passed pawns, in the endgame | A pawn that its king escorts, and the enemy king cannot reach, wins games. Closest terms: passed pawns, which looks at the path and not at the kings, and the king's piece-square bonuses, which do not know where the pawns are. | +12 ± 10, see section 7.1 |
| Driving a bare king: 30 centipawns per step from the center, or 60 per step towards a corner of the bishop's color with bishop and knight, and 20 per step the kings are closer | Without it the score hardly moves while the engine shuffles, and won endings end as draws. Closest term: the king's piece-square bonuses, which do not know where the other king is or which corner is right. Counts only when one side has a bare king and the other can force mate. Not for strength, but to win such endings: see section 7.7. | Nothing lost: +7 ± 9, see section 7.1 |
| Danger to the enemy king, 0 to 150 centipawns in the middlegame, from the square of what is counted: pieces that attack squares near the king, squares beside it that only the king guards, and safe checks, less the pawns right in front. Only with a queen | Several attackers together win games, one alone does not. Closest terms: mobility, which counts squares wherever they are, and the king's piece-square bonuses, which do not know what attacks it. `evaluate_within` allows for it only while there is a queen, and less as pieces go. How it was fitted is in `docs/training.md`. | +18 ± 13, see section 7.1 |
| Blocked positions: 1/16 of the whole score, without mobility and king danger | Extra pieces are worth nothing if no pawn can ever move and nobody can get at one. Closest term: mobility, which counts a piece's squares but not whether they lead anywhere. Not for strength, but to know such draws: see section 4.31. | Nothing lost, because it never mattered in 1,000 games, see section 7.1 |
| Endings that are held: 1/16 of the whole score, without mobility and king danger | Two knights never mate, and a rook rarely beats a minor piece whose king is well placed. Closest terms: the piece values, which say the opposite, and blocked positions, which need pawns. Not for strength, but to know such draws: see section 4.34. | Nothing lost, and +6 ± 5 from endings that lead there, see section 7.1 |
| A pawn that wins against a bare king: 300 centipawns | Whether one tempo is enough takes a deep search to find out, and an exact table knows it. Closest term: king distance to passed pawns, which only guesses. Less than a new queen adds, so that promoting pays. Not for normal games, but to trade into the right ending: see section 4.34. | Nothing lost, and +6 ± 3 from endings that lead there, see section 7.1 |

### 4.6 Measuring Strength

```powershell
python scripts/match.py new.exe old.exe --nodes 10000        # works on a busy machine
python scripts/match.py new.exe old.exe --tc 8+0.08          # needs an idle one
python scripts/match.py one.exe --new-net a.net --old-net b.net --nodes 10000 --tc 8+0.08   # two nets
python scripts/match.py new.exe old.exe --nodes 100000 --save games.jsonl   # can be stopped and continued
```

- The match is a sequential probability ratio test: it stops when the result clearly fits "worth `--elo1`" (default 10) or "worth `--elo0`" (default 0), each with a 5% chance of error.
- The defaults are the standard protocol: `--elo0 0 --elo1 10 --alpha 0.05 --beta 0.05`, 16 MB of hash for each engine, one search thread, and no draw or win declared early by score. For the clock, use `--tc 8+0.08`. Section 4.10 says which changes need other limits.
- Openings are 8 random legal moves that the old build scores within a pawn of level, each played twice with the colors swapped. They come from a seed, so no opening file or license is needed. `THIRD_PARTY_NOTICES.md` lists them as our own work.
- `--nodes` does not notice a slower engine. For a change that costs speed, measure the CPU time per node of both builds and give the old one as many more nodes with `--old-nodes`, or use `--tc`.
- With both `--nodes` and `--tc` it plays two matches, and the timed one decides. The rules for accepting a net are in `docs/training.md`, and nets are logged there instead of in section 7.1.
- For a long match, add `--save FILE`. Ctrl+C, a crash or `--minutes` may then stop it, and the same command goes on with one test over all pairs. Another engine build, net, seed or limit is refused. The file holds the moves of every game, one pair per line.
- Log every other result in section 7.1, rejected changes included, so that nobody tries them again blindly.
- To play other engines instead of our own builds, use `scripts/rating.blood` (section 4.11). Together the two scripts are the pipeline that BC-057 asks for, without FastChess or CuteChess.

---

### 4.7 UCI Edge Cases

- **Bad moves:** `position ... moves` stops before the first move that is malformed or illegal, keeps the moves before it, ignores the rest, and says so in an `info string`. The message goes to stdout because GUIs log `info string` but often discard stderr.
- **Bad FENs:** `position` mends three details that leave the board clear, and says so in an `info string`: it drops castling rights without their king or rook, drops an en passant square that no pawn can have skipped, and takes move number 0 as 1. Test files and training data are read strictly, so that a mistake there is noticed. Any other bad FEN is refused. The old position stays on the board for `d`, `eval` and `perft`, but `go` answers `bestmove 0000` with the reason until a good `position` or `ucinewgame` arrives. A move for the old position would look like one for the new.
- **One `stop` per search:** a search reads no further than the first `stop`, so a later one still ends the search it was meant for. Before, quick `go infinite` / `stop` pairs could leave the engine thinking forever.
- **Commands during a search:** `isready` is answered at once. Everything else except `stop`, `ponderhit` and `quit` waits until the search has given its move, then is carried out in order. So a second `go` starts a second search, and a `setoption` never changes a running one. `stop` without a search does nothing.
- **Pondering and several lines:** see section 4.22.
- **Threads:** 1 to 64, 1 unless set (section 4.29). The browser version has only 1.
- **Chess960:** set `UCI_Chess960`, which counts from the next `position` or `ucinewgame`. Castling is then the king taking its own rook (`e1h1`), in both directions and only that, because `f1g1` may be a step of the king. FENs may name rooks by file (`HAha`, Shredder-FEN) or as the outermost one on a side (`KQkq`, X-FEN); `d` prints files. The two sides may start from different ranks. Not done yet: training games from shuffled starts (BC-179).
- **Chess960 without the option:** a FEN with castling rights by file (`HAha`), or with rights for a king or rook that is not on its usual square, is refused with an `info string`. A castling move written as the king taking its own rook (`e1h1`) counts as illegal, so it is never played as something else.
- **Hostile input:** `scripts/uci_fuzz.py` plays random scenarios with garbage, damaged FENs, impossible clocks, 1,000-ply games and broken pipes. A quarter of them play Chess960 from shuffled first ranks, where random games castle often. It checks for crashes, silence over 2 seconds, illegal moves and wrong positions. Setting `Hash` to 1024 MB may take longer than that, because the table is cleared first.
- **Shutting down:** `quit`, end of input, a closed stdout and Ctrl+C each end a running search, `perft` or `bench` in under 100 ms (`scripts/shutdown_test.py`). `stop` ends `perft` and `bench` too, and then they print no count, as a partial one could pass for a real one. At the end of input they finish first. A closed stdout is noticed at the next write. Ctrl+C is left to the operating system: the engine has no files to save, so it needs no handler.
- **Stopping mid-search:** the answer is always a legal move. It is the last whole depth's move, unless the unfinished depth has already shown another one to be better. From depth 3 on, a depth first looks only within 25 centipawns of the last score; if every move falls below that, nothing from that pass is played, because it says only that all moves are worse than hoped. Stopped before any move was judged, the engine plays the first legal one. `0000` is sent only if no legal move exists, or `searchmoves` allows none.
- **Net files:** `EvalFile` keeps the capitals and spaces of a path. Any file that is not a good net gives an `info string` with the reason and the classical evaluation, see `docs/training.md`.
- **Opening books:** `BookFile` takes the path of a Polyglot `.bin` book; none is included, and without one nothing changes. While the position is in the book, `go` answers at once with one of its moves, chosen at random in proportion to their weights, and says so in an `info string`. A move of weight 0 is never played, and neither is an illegal one. `go infinite`, `go ponder`, `go mate` and `searchmoves` always search, and `bench` never uses a book. The random choice comes from the clock, so leave the book off when comparing two builds. A file that is not a book gives an `info string` with the reason. Books are keyed by Polyglot's hash, not ours: besides the other numbers, it counts an en passant square even if the capture would be illegal.
- **Endgame tables:** `SyzygyPath` takes one or more folders with Syzygy files, separated by `;`. See section 4.30.
- **Bounds and lines:** when a depth must be searched again because its score fell outside the window, an `info` line says so with `lowerbound` or `upperbound`. A program that reads scores should skip those, as `scripts/match.py` does. After a drop the line shown is still the last depth's. Lines come only from the search's own line table, never from the hash table, whose entries can be overwritten or lead round in circles. The fuzz test replays every line shown to see that it is legal.
- **Forced mates:** once a depth goes past the end of a forced mate, no further depth is started, so the clock is not spent on a decided position. This holds for `go depth` too. `go mate n` stops at the first mate in `n` moves or fewer. `go infinite` keeps searching. `go ponder` stops searching, but holds its answer back (section 4.22).
- **Between moves of a game:** each `go` clears the killers, halves the history scores and keeps the countermoves and the hash table. `ucinewgame` clears them all, so the same game gives the same moves again.
- **Clocks:** each side reads only its own time and increment. `movestogo 0` means the same as leaving it out. A search stops with at least a fifth of the remaining time, plus `Move Overhead`, still on the clock, even on the last move before new time is added. The increment is never spent before it arrives. In 260 games at 1+0.01 and 10+0.1 (section 7.1, BC-056) neither side lost on time, and no clock fell below 63 ms.
- **Easy and hard choices:** the plan for a move is stretched or shrunk after each depth by the share of all positions so far that were searched after the best move. Refuting the other moves takes much work only if they come close. The plan is 180% of the usual time if that share is 0, and 60% if it is everything; in test games at 3+0.03 the share was 64% on average, so the time used overall hardly changes. The hard limit stays as it was. Only play by the clock does this: `movetime`, `nodes`, `depth` and analysis are exact, and so is a search for several lines. While pondering the count goes on, but the time starts at `ponderhit`.
- **End of input with a limited search:** the search finishes first, so commands can be piped in from a file.

**Looking at real games:** `python scripts/analyze_pgn.py games.pgn` searches every position of every game and prints each side's average loss, the inaccuracies, mistakes and blunders, and what the engine would have played. It is also a UCI test on real input. A move is flagged by how far it lowers the expected score, not by centipawns, since half a pawn matters less when a rook ahead. The curve from centipawns to expected score is a plain Elo one, not the one of section 4.25. CI runs `scripts/analyze_pgn_test.py` on awkward PGN and random games.

### 4.8 Bench Signature

`bloodchess bench [depth]`, also a UCI command, searches the 24 positions in `src/bench.blood` to a fixed depth (9 by default) and prints the total number of nodes. The count is the same on every run and machine, so it identifies how the search and evaluation behave:

- **Same number:** the change only made the code faster or cleaner. Compare the nodes per second.
- **Different number:** the engine plays differently. Test it with a match (section 4.6) and update `bench.txt` in the same commit.

Each position gets a new 16 MB table and new search state, whatever `Hash` is set to. The same count does not prove that nothing changed: a rare case may not come up in these positions. The time covers only the searches, not creating the tables. `bench` does not listen for `stop`.

To see what the search spends its nodes on, build an engine with statistics:

```powershell
blood run scripts/build_stats.blood -- stats.exe
./stats.exe bench
```

After the node count, it prints a table: how often the first move causes the cutoff, what the transposition table knows, the share of quiescence nodes, how many generated quiet moves are never played, and what null move pruning, late move reductions and each other kind of pruning or extension did. The node count is the same as in a normal build.

- The switch is the constant `ENABLED` in `src/stats.blood`, because Blood has no build flags. The script turns it on in a copy of the source. In normal builds it is off, and the compiler leaves every count out.
- **Counting something new:** add a field to `stats.Counts`, a line to `to_text`, and `if stats.ENABLED { s.stats.NAME += 1 }` where it happens. A new kind of pruning or extension should get a count.
- There are no lines for ProbCut, singular extensions and multi-cut, because the search has none of them.
- "Quiet moves not played" counts what generating moves in stages (`src/picker.blood`) still wastes. On `bench`, the stages cut the quiet moves generated from 1,056,138 to 322,826.

### 4.9 Comparing Speed

```powershell
python scripts/speed.py new.exe old.exe              # about 30 seconds
python scripts/speed.py new.exe old.exe --core 8     # both on one logical processor
```

For changes that keep the node count. Build both engines with the same flags. After one discarded run each, the script runs `bench` on both in turn, 15 times, and compares each run with the one beside it. It prints nodes per second, CPU cost, peak memory and two ratios with a 95% range for the median. It stops if the node counts differ.

- **Go by the CPU cost**, which is in cycles on Windows. Time spent waiting for a busy computer does not count. It covers the whole process, with startup and table creation, so it slightly understates a gain in the search. At depth 5 most of the cost is startup, so stay at depth 9 or more. Builds from before BC-166 also count table creation in their wall time.
- **A gain is real only if its whole range is above 1**, and a small one only if a second run agrees.
- **How repeatable it is:** on 2026-12-31, with 94% of the other cores busy, an engine against a copy of itself gave 0.994x (0.989 to 1.016) by CPU cost, and 1.000x (0.984 to 1.007) on one core. By wall time the ranges were 0.983 to 1.055 and 0.934 to 1.071. So do not claim less than about 2% from a busy computer. The script warns when other programs use more than 20% of the other cores.
- `--core` is the same as starting with `start /affinity`. It did not narrow the range on a busy computer, where other programs use that core too.

### 4.10 Two Classes of Change

Every change to the engine belongs to one of two classes, and the node count of `bench` (section 4.8) decides which:

| | Non-functional | Functional |
|---|---|---|
| What it is | A speedup, a cleanup, or anything else that plays the same | A change to the search, the evaluation or the use of the clock |
| `bench` | The number in `bench.txt`, unchanged | Usually a new number, put in `bench.txt` in the same commit |
| A speedup must show | A gain by CPU cost whose whole range is above 1 (section 4.9) | Does not apply |
| A cleanup must show | No loss by CPU cost: the range reaches 1 or more. Not needed if the compiled engine cannot have changed | Does not apply |
| A gain in strength must show | Does not apply | `ACCEPTED` with `--elo0 0 --elo1 10`, the defaults |
| A simplification or a bug fix must show | Does not apply | `ACCEPTED` with `--elo0 -10 --elo1 0`: nothing is lost |
| A large change must also show | Does not apply | No loss in a second match with longer searches |
| A large change that fails its first match | Does not apply | Is only "Rejected at 10,000 nodes" until a long match agrees (see below) |
| Log it in | Section 7, for a speedup | Section 7.1, accepted or not |

- **When in doubt, it is functional.** The same `bench` number is necessary but does not prove that nothing changed. `bench` never uses the clock, so time management is functional even though the number stays. So is a rule for rare positions that none of the 24 contain.
- **One idea per match.** Do not mix the classes in one commit: a speedup that hides in a functional change is never measured.
- **Large** means that the effect may depend on depth: pruning, reductions, extensions, the table, or a new net. Nets have rules of their own in `docs/training.md`.
- **A short match cannot reject a large change for good.** A real `8+0.08` game searches 700,000 to 1,000,000 nodes a move early on, about 90 times as many as the first match, and ideas that need depth or well-filled history tables may only pay off there. Late move reductions gained 57 Elo at 10,000 nodes and 101 at 100,000 (section 7.1). If a large change fails at 10,000 nodes, log it as "Rejected at 10,000 nodes" and keep its branch. "Rejected" needs a match with at least 100,000 nodes per move, or at `8+0.08` on an idle machine. Rows from before 2027-01-01 do not make this distinction, so read their limit.
- **Before blaming the idea, check the code:** does its table get filled, is it cleared only by `ucinewgame`, and does the share of cutoffs by the first move (`first_cutoffs / cutoffs` in `Searcher`) go up?
- **Correctness comes first.** A fix for a crash, an illegal move or a broken rule goes in even if its match is undecided. Say so in the log.
- **Undecided is not accepted.** If the match is stopped early, log it as undecided, and say why if the change is kept anyway.

First build the old engine from the commit the branch started at, in a folder beside this one, and the new one here:

```powershell
git worktree add --detach ../bloodchess-base (git merge-base origin/main HEAD)
powershell -ExecutionPolicy Bypass -File ../bloodchess-base/scripts/verify.ps1
powershell -ExecutionPolicy Bypass -File scripts/verify.ps1
```

`verify.ps1` builds each `bloodchess.exe` with the same flags. On Windows, `blood build` alone often fails to link, because it does not find the MSVC libraries.

Then compare them:

```powershell
# Both classes: is the node count the one in bench.txt?
./bloodchess.exe bench

# Non-functional: the speed
python scripts/speed.py bloodchess.exe ../bloodchess-base/bloodchess.exe

# Functional: the first match, on a busy machine or on an idle one
python scripts/match.py bloodchess.exe ../bloodchess-base/bloodchess.exe --nodes 10000
python scripts/match.py bloodchess.exe ../bloodchess-base/bloodchess.exe --tc 8+0.08

# A large change: the second match, with longer searches and another seed
python scripts/match.py bloodchess.exe ../bloodchess-base/bloodchess.exe --nodes 40000 --seed 2 --elo0 -10 --elo1 0
python scripts/match.py bloodchess.exe ../bloodchess-base/bloodchess.exe --tc 40+0.4 --seed 2 --elo0 -10 --elo1 0

# A large change that failed the first match: is it really no use? Takes ten times as long per game
python scripts/match.py bloodchess.exe ../bloodchess-base/bloodchess.exe --nodes 100000 --seed 3 --save long.jsonl
python scripts/match.py bloodchess.exe ../bloodchess-base/bloodchess.exe --tc 8+0.08 --seed 3 --save long.jsonl
```

Each match needs only one of its two lines. A change to the clock needs `--tc`. If a node of the new engine costs more CPU time, fixed nodes are unfair to the old one: see `--old-nodes` in section 4.6. Remove the folder with `git worktree remove ../bloodchess-base`.

---

### 4.11 Rating and Distance to Stockfish

`scripts/match.py` only compares our own builds. To see where the engine stands among others (BC-165):

```powershell
blood run --release scripts/rating.blood -- bloodchess.exe --stockfish stockfish.exe --lost lost.txt
```

It needs an idle machine and prints two numbers:

- **Rating:** from timed games against Stockfish held to its own `UCI_Elo` levels, and against any engine given with `--rated ELO:PATH`. All games are fitted together. Stockfish's developers set the levels on the CCRL scale, but with a clock of 120+1, and a weakened engine does not play like a naturally weaker one. So treat the rating as an estimate, and compare only numbers made with the same options and the same Stockfish.
- **Handicap:** the nodes per move with which full-strength Stockfish scores 50% against our fixed 100,000. This is the progress measure: the closer to ours, the better. It does not depend on the machine, and it does not notice speed.

**Engines with a known rating:** Ubuntu packages `fruit`, `toga2` and `glaurung`, which speak UCI and have CCRL ratings. Its `crafty` does not speak UCI. The script turns off their books and gives them one thread, so use ratings for one CPU. CCRL plays with a much longer clock, so this rating is an estimate too:

```bash
blood run --release scripts/rating.blood -- ./bloodchess --levels 0 --rated 2695:/usr/games/fruit --rated 2846:/usr/games/toga2 --rated 2779:/usr/games/glaurung --stockfish /usr/games/stockfish --seed 211
```

**Openings:** by default each game starts with 8 random moves, which few players would choose. `--openings suites/openings.txt` starts with 40 well-known lines instead, each played with both colors, the same for every opponent (BC-196). With `--games 80` every line is used once per level:

```bash
blood run --release scripts/rating.blood -- ./bloodchess --stockfish stockfish --levels 2400,2600,2800,3000,3190 --games 80 --tc 3+0.03 --handicap-games 0 --openings suites/openings.txt --lost lost.txt
```

**Winning won positions (BC-197):** a match between our own builds hardly shows whether we win what is won, because both sides miss the same things. This plays each position of `suites/conversion.epd` once, with us to move, against Stockfish at full strength with the same number of nodes:

```bash
blood run --release scripts/rating.blood -- ./bloodchess --stockfish stockfish --convert suites/conversion.epd --nodes 100000
```

It lists the positions not won and does not depend on the speed of the machine. Log it in section 7.7.

Run it after each large change and log both in section 7.2. The lost games are saved as `position` commands that any UCI engine can load.

### 4.12 Where the Evaluation Is Most Wrong

A match says whether a change helps, not what the evaluation misunderstands. This compares the evaluation of quiet positions with our own, much deeper search (BC-162):

```powershell
./bloodchess.exe datagen report.vf --seed 162 --games 1500 --nodes 1000
./bloodchess.exe eval-report report.vf
```

Searches stop at 50,000 nodes (`--nodes`) and start with an empty table, so the same engine, file, net and options always give the same report. It takes 2,000 positions (`--positions`) and 500 even trades (`--trades`), spread evenly over the file.

- **Quiet** means not in check, no promotion, and no capture that wins at least half a pawn. Positions before move 9, and those the game's own search scored beyond 600 centipawns, are left out. Both scores are limited to 1,000.
- **Error** is the average distance between the two scores, with a 95% margin that counts games, because positions of one game are alike. **Bias** is the average of evaluation minus search, seen from the side the evaluation prefers, or from the side with the exposed king or the exchange.
- **Too few to judge** marks groups with fewer than 100 positions or 30 games. They are never listed among the worst.
- **An exposed king** has at most one own pawn in the two ranks ahead of it, on its file or beside it, while the enemy has a queen. **An extra exchange** is a rook for a knight or bishop, with no other difference in pieces.
- **A net:** `--net net1.net` judges the positions with a net from `pack-net` instead of the classical evaluation. The report names the net and its SHA-256. If the net is missing or damaged, there is no report and the exit code is 2. The search uses the net too, so each report measures an evaluation against its own search, not both against one truth. Run `scale-net` on the net first (`docs/training.md`), or the errors are in other units.
- **A judge:** `--judge stockfish.exe` takes the deep scores from another UCI engine (BC-193), with one thread, 16 MB of hash and the same `--nodes`. The groups, sides and margins stay the same, and so does the report without the option. With `--net` too, a net is measured against that engine.
  - Engines do not mean the same by a centipawn, so a second table compares **expected points**, in percent of a game: the chance to win plus half of that to draw. The evaluation's come from our own curve (section 4.25), the judge's from `UCI_ShowWDL`. An engine without that option gives only the first table.
  - The two kinds of chances differ too: Stockfish's are for its own much stronger play, so it is surer of the result. Compare groups with "All positions" in the same table, not with 0.
  - Our engine as its own judge gives almost the report of our own search, not exactly: UCI shows only finished depths, and our search also uses the depth it was stopped in. Without that it is the same to the last digit.
  - If the judge does not start or stops answering, there is no report and the exit code is 2.
  - Only for measuring. Never train or tune on these scores (#101).
- **Jumps** compare how far the evaluation and the search move across a capture and a recapture of equal worth. Output buckets (BC-154) must not make these worse.

Use it to choose the next term. A smaller error is a hint, not a reason to accept a change: the search uses the same evaluation at its leaves, so both can be wrong together. `--judge` shows where. Compare two engines only on the same file. Log the result in section 7.3.

### 4.13 Tactical Suite

```powershell
./bloodchess.exe tactics ./bloodchess.exe suites/lichess.epd
./bloodchess.exe tactics ./bloodchess.exe WAC.epd --movetime 1000
```

Counts the positions of an EPD file in which the engine plays a best move, and lists the others. The default is 100,000 nodes per move, which gives the same score on every run and machine; `--nodes`, `--depth` and `--movetime` change that. `--hash` sets the size of the table in megabytes, and `--option NAME=VALUE`, as often as needed, any other UCI option. Each position is a new game. It runs any UCI engine, so old versions can be compared with new ones.

- **`suites/lichess.epd`** has 300 hard puzzles from Lichess, which are free to use (CC0). Only the first move of the solution counts.
- **`suites/themes.epd`** has 1,325 other Lichess puzzles, rated 2000 to 2600: 50 for each of 27 themes such as `fork`, `pin` and `quietMove`, but only 25 for `smotheredMate`, because no more pass the limits. For a file with themes, the command also prints the score of each, the worst first. Most puzzles have several themes and count only for the one they were chosen for, in the operation `theme`. With 50 puzzles, a theme's score can be off by 8 points or more, so small differences between themes mean nothing.
- **`suites/misjudged.epd`** has positions from our own lost games in which more nodes do not help: after 5,000,000 nodes the engine still chose a move that costs at least 10% of expected score, by Stockfish at 10,000,000 nodes (BC-194). The other suites test what the search can find; this one looks for mistakes that more nodes do not cure, which often means that the evaluation misunderstands something. The file names moves to avoid, and any other move counts as solved, even if it is bad too. The engine that made the suite fails every position at 5,000,000 nodes by construction, and almost any change, even another table size, solves some. So compare later engines with each other, or see section 7.4 for how much is chance. Run it with `--nodes 5000000` before and after a change to the evaluation.
- **`suites/misjudged-openings.epd`** has 49 more such positions, from games that began with normal openings and not with random moves (BC-195). They come from wins and draws too. Scores are not comparable with those of `misjudged.epd`; the rules for reading them are the same.
- **"Win at Chess" (WAC) is not in the repository.** The positions come from a book by Fred Reinfeld, and we found no license for the usual file. For the Strategic Test Suite we found no terms from its authors, only an MIT license on someone else's copy. Anyone who has such a file can run it.
- **A better score does not prove a stronger engine.** Use the suite to notice lost tactics, and a match (section 4.6) to accept a change.

Log the score after a large change in section 7.4.

To make the theme suite again, or another one with other limits (`--each`, `--min-rating` and so on), download the puzzle file from <https://database.lichess.org/#puzzles> and run:

```bash
zstd -dc lichess_db_puzzle.csv.zst | blood run --release scripts/puzzles.blood -- --skip suites/lichess.epd > suites/themes.epd
```

To make the suite of misjudged positions again from other games, play some against Stockfish and go through those we lost. It takes about an hour on four cores:

```bash
blood run --release scripts/rating.blood -- ./bloodchess --rated 3600:stockfish --games 200 --tc 2+0.02 --seed 387 --lost lost.txt
blood run --release scripts/misjudged.blood -- ./bloodchess stockfish lost.txt > suites/misjudged.epd
```

For the puzzles, the same file and options always give the same suite. A newer file gives another one, because ratings change, so scores before and after that cannot be compared.

### 4.14 Design Notes

Ideas worked out on paper before any code:

- [learning-file.md](learning-file.md): remembering positions from one game to the next, off by default (#114)
- [dag-search.md](dag-search.md): sharing positions in the MCTS mode of section 4.33, with the 50-move rule and repetitions (#105)

### 4.15 Mates That Pruning Can Hide

```powershell
bloodchess.exe hidden
```

Searches the 18 positions in `src/hidden.blood` and prints the nodes each needs. It takes about a second, the numbers are the same on every run of a build, and it exits with 1 if a position is not solved within its limit. `blood test` checks the same, so the gate and CI do too.

- **What counts as solved:** the shortest mate, for the side that has it. Two positions are judged more loosely. In `8/8/3B4/KN4R1/4k1B1/1P6/8/8 w` a mate in 7 will do instead of 6. In `8/8/p1p5/1p5p/1P5p/8/PPP2K1p/4R1rk w` it is enough to find `e1f1` and not think it loses: it mates in 10, but the search still calls it a draw after 10 million nodes. With any one of razoring, late move and futility pruning, reverse futility pruning or null moves turned off, it finds that mate.
- **The limits** are ten times the nodes needed on 2026-12-31, rounded, and at least 20,000. A change that only reorders moves shifts the numbers: for two earlier builds (`51f84ca`, `66d9f67`), each was between 0.5 and 1.5 times that day's. Mate distance pruning (#282) came later and left them the same or lower, so the limits were kept. One was raised since: from 29,000 to 50,000 for `7k/6p1/5pK1/5N2/3B4/8/6P1/8 w`, when correction history (BC-083) won its matches. The mate is found at the same depth as before, after about 32,000 nodes instead of 20,000, because corrected values let reverse futility pruning cut more.
- **The solutions are proven** by trying every move, without the search. A slow test does so up to mate in 4, and checks that the key is the only one and that the zugzwangs are real. The mates in 6 and 10 were proven once with a separate solver, which is too slow for a test. That every move but `e1f1` loses is only what a deep search without forward pruning says.
- **If one is missed,** first find out which pruning hides it, by turning the methods off one at a time. Raise a limit only if the change wins its match and the mate is still found, and say so in the pull request.

Faults made on purpose, before and after mate distance pruning (bench 210,069). It finds some mates so much sooner that the last two are no longer caught. They need at most 6 times the nodes on any position, so tighter limits would not safely catch them; other positions might:

| Fault | Missed before | Missed now |
|---|---|---|
| Late move pruning drops checks too | 6 | 2 |
| Passing is allowed with only king and pawns, and never confirmed | 5 | 4 |
| Razoring does not look for quiet checks | 3 | 2 |
| Root moves do not keep half their depth | 3 | 2 |
| Pruning of moves that lose material drops checks too | 1 | 0 |
| Quiescence search does not notice check | 1 | 0 |

### 4.16 Memory Layout, Prefetching and SIMD

Sizes and alignments in bytes, from `std.mem.size_of` and `align_of` on x86-64 Linux. `src/layout_tests.blood` checks them, except `Searcher`, which grows with every counter.

| Struct | Size | Align | Notes |
| --- | ---: | ---: | --- |
| `Board` | 57,728 | 8 | 57,344 of it is the undo history: 1,024 entries; 136 say where castling starts |
| `UndoInfo` | 56 | 8 | What other engines call `StateInfo`; 24 of it are the king threats |
| `Move` | 2 | 2 | |
| `MoveList` | 520 | 8 | 256 moves and a length |
| `MoveScores` | 1,024 | 4 | 256 scores |
| `stack.Frame` | 24 | 8 | One ply |
| `stack.SearchStack` | 3,264 | 8 | 136 frames, inside `Searcher` |
| A slot of `tt.Table` | 16 | 8 | Two `Atomic<u64>` (section 4.29). No `TTCluster`: a position has one slot, and four slots fill a line |
| `tt.Table` | 32 | 8 | The slots are on the heap |
| `ordering.Ordering` | 672 | 8 | 596 of it is a copy of `TuneParams`, which only a tuning build reads. Heap tables: counters 1,536, history 131,072, captures 18,432 |
| `search.Searcher` | 5,504 | 8 | One per search, with two copies of `TuneParams`. Correction history is on the heap: 196,608 |

- **Padding:** Blood orders fields itself, so sorting them by hand saves nothing: `{ u8, u64, u8 }` takes 16 bytes, not the 24 of C.
- **Alignment:** `@align(64)` works, also for the elements of a `Vec`. We do not use it.
- **Stack frames** of the release build (`blood profile main --static --release`): `negamax` 344 and 376 bytes (it is compiled twice), `quiesce` 184 and 216, `make_move` 104, `unmake_move` 72 (both on x86-64 Linux, BC-058), `movegen.legal` 104. None is a danger at 128 plies. The largest, `dataset.command` with 166,984, is not part of the search.
- **Prefetching:** Blood 0.0.27 has no documented way. The guides and `std` do not mention it, and an app may not declare an `@intrinsic`. Declaring LLVM's `llvm.prefetch.p0` as an `extern service` does compile to one `prefetcht0`. But that is undocumented, needs `@repr(C)` on the entry, and puts the service in the `needs` of every caller up to `main`.
- **SIMD:** `std.simd` has what a net needs in 256 bits: `i16x16` with `madd`, `u8x32` with `usdot`, `compress`, `select` and `bitmask`. The default target, `x86-64-v3`, turns them into AVX2. Older processors need a build with `BLOOD_CPU=generic`.

Three changes were tried against the same engine (commit `5c60359`), all with the same `bench`. Speed by CPU cost from `scripts/speed.py`, 41 pairs at depth 11, on a busy Ryzen 5 3500 under WSL:

| Change | Speed | 95% |
| --- | ---: | --- |
| None: a copy of the same engine | 0.989x | 0.957 to 1.022 |
| Prefetch the entry at the end of `Searcher.make` | 1.003x | 0.961 to 1.024 |
| `@align(64)` on `Board`, `MoveList` and `MoveScores` | 1.019x | 0.971 to 1.068 |
| 16-bit scores in `UndoInfo` | 1.000x | 0.975 to 1.015 |

None shows a gain beyond the noise, so the layout stays as it is. An effect of 1 or 2% could hide in these ranges. `bench` uses a 16 MB table; a prefetch may matter more with a larger one, which was not tried.

### 4.17 Skipping Zeros in the Output Layer

The output layer of a net multiplies `clamp(x, 0, 255)²` by a weight for each input `x` and adds it all up (`Net.output` in `src/nnue.blood`). Many inputs are 0. `src/sparse.blood` tests whether skipping them helps. The engine does not use it.

Four functions give the same number, bit for bit: the tests compare them on random inputs, at the limits, and with `Net.output`. Time for one position with a net of width 128 (256 inputs), relative to `dense`:

| Function | Active inputs | Time | Range |
| --- | --- | ---: | --- |
| `plain`: one at a time, no SIMD | 50% | 30.5x | 30.1 to 31.2 |
| `dense`: 16 at a time, as the engine does | any | 1 (17.5 ns) | |
| `skip_registers`: skips 16 zeros at once | 50% | 1.22x | 1.06 to 1.36 |
| | 10% | 1.10x | 0.95 to 1.34 |
| | 10%, side by side | 0.91x | 0.68 to 1.17 |
| `skip_chunks`: skips 4 zeros at once, then one at a time | 50% | 27.9x | 25.9 to 31.9 |
| | 10% | 10.9x | 9.5 to 11.2 |
| | 10%, side by side | 3.67x | 3.27 to 3.72 |

Below 1 is faster. These are the medians of 15 runs of `blood bench -k bench_output --samples 15 --min-ms 5`, each compared with `dense` in the same run, by the best sample of a run. The PC (Ryzen 5 3500, WSL) was busy.

- **SIMD is 30.5 times as fast as `plain`.** Part of that is the overflow checks, which `plain` keeps and which stop the compiler from using SIMD there by itself.
- **Skipping does not pay.** There is one output, so a skipped register saves only a few instructions, and the test costs about as much. Even the best case is not faster beyond the noise. So the engine keeps its kernel. Skipping could pay in a layer where each input feeds many outputs, which our nets do not have.
- **Not measured:** how many inputs of a trained net are 0, and how they are spread.
- **Assembly:** `blood profile main --release --fn sparse.dense --asm`, in a small program that calls it, shows AVX2: `vpmullw`, `vpmulhw` and `vpmaddwd` on `ymm` registers. With `BLOOD_CPU=generic` it uses only `xmm`. `plain` uses neither.
- **Without AVX2:** all four agree with `BLOOD_CPU=generic`, and on one input in a `wasm32-wasip1` build.

### 4.18 Low-Node Profile

How well the engine plays with few nodes and little memory, as in a browser or on a phone (BC-116). Speed does not count: every limit is a number of nodes.

| Profile | Nodes per move | `Hash` |
|---|---|---|
| Small | 10,000 | 1 MB |
| Large | 50,000 | 4 MB |

```powershell
# Tactics: the same score on every run and machine
./bloodchess.exe tactics ./bloodchess.exe suites/lichess.epd --nodes 10000 --hash 1
./bloodchess.exe tactics ./bloodchess.exe suites/lichess.epd --nodes 50000 --hash 4

# Self-play: 400 games against the reference build, commit 0aa64a2
python scripts/match.py bloodchess.exe reference.exe --nodes 10000 --hash 1 --games 400 --seed 116 --alpha 1e-9 --beta 1e-9
python scripts/match.py bloodchess.exe reference.exe --nodes 50000 --hash 4 --games 400 --seed 1160 --alpha 1e-9 --beta 1e-9
```

- **The reference** is always `0aa64a2` (BC-150), built with `--opt 3 --lto full`, so that later commits are measured against the same opponent. Both sides get the same nodes and the same table.
- **All 400 games are played.** The tiny `--alpha` and `--beta` keep the test from stopping early, which would overstate the gain. The script then ends with `UNDECIDED`, which means nothing here: read the Elo and its margin.
- **This is a measurement, not a test.** Two commits whose margins overlap may be equally strong. To accept a change, play it against the build without it, by the rules of section 4.10. Add the nodes and `--hash` of a profile to test it for that profile.

Log both parts in section 7.5.

### 4.19 Tuning Parameters

The numbers that decide how the search prunes, orders moves and uses the clock, and the weights of the evaluation terms, are all in `TuneParams` in `src/params.blood`. Change a number there, and nowhere else. The piece-square tables stay in `src/eval.blood`, because they are data, not single numbers.

A normal build reads the fixed `DEFAULT`, so the compiler still sees constants. A tuning build reads the numbers from the searcher and lists the search and clock numbers as UCI options:

```
blood run scripts/build_tune.blood -- tune.exe
```

- The command `knobs` in a tuning build prints one line per number: name, default, lowest, highest and a step that should change the strength a little.
- To make another number tunable, add a `Knob` for it in `knobs()`. The ranges keep the search safe, so test the lowest and highest value: `src/params_tests.blood` searches with both.
- Evaluation weights are not UCI options. The `tune` command fits those to game results (`docs/training.md`).
- With default values a tuning build prints the same `bench` as a normal one. It is slower, so never use it in a speed test or against a normal build.
- A new default is a functional change and must win a match (section 4.10).

### 4.20 In the Browser

`blood run scripts/build_web.blood -- target/board.html` builds the engine for WebAssembly and puts it into one page, with a board. Open the file in a browser: it needs no server and loads nothing else.

- **Parts:** `web/web.blood` exports the engine, `web/legal.blood` answers the page's questions about the rules, and `web/board.html` is the page. The engine's own source is used unchanged, so `bench` gives the number in `bench.txt` there too.
- **Messages:** the engine runs in a Web Worker. Each message to it is one UCI line, and each message back is one line of the answer. One command is not UCI: `legal startpos|fen <fen> [moves ...]` lists the legal moves and says whether the game is over. The page knows no rules itself, and plays only moves from this list, the engine's too.
- **Target:** `wasm32-unknown-unknown`. `wasm32-wasip1` does not link the whole engine: `wasm-ld` misses `__wasi_clock_time_get` and `close`, because Blood supports only `std.sys.Stdio` there. Without WASI, two layers in `web.blood` get the time and the output from the page.
- **`stop`:** Blood has no threads on WebAssembly, so the worker hears nothing during a search. "Move now" ends the worker, plays the first move of its last line and starts a new worker, which forgets the hash table. `go` without a limit and `go ponder` are refused, since nothing could end them.
- **Files:** there are none, so `EvalFile`, `BookFile` and `SyzygyPath` only report an error.
- **Memory:** 42 MiB with the default 16 MB hash table, after `bench` and a search of one second (Node.js 22).
- **JavaScript:** browsers can only start WebAssembly from it, so `web/board.html` is the one page that `scripts/check_repo.blood` allows.
- **Tested** in Edge 159 on Windows 11, without a window, opened from disk with the network off: whole games of the engine against itself, and of random legal moves by mouse against the engine. They ended in mate or, once, by repetition. Stockfish 19 agreed with every move and every ending. Castling, en passant, promotion, "Move now" and "Take back" were tried by mouse too. Other browsers and phones were not tested.

### 4.21 SPSA Tuning

`bloodchess spsa` looks for better values of the numbers in section 4.19 by playing games. In each iteration it moves every number up or down at random, plays that engine against the opposite one, and moves all numbers a little towards the winner.

```
blood run scripts/build_tune.blood -- tune.exe
bloodchess.exe spsa tune.exe --log spsa.csv --only RfpMargin,LmrBase,LmrScale --iterations 1000 --games 32 --nodes 10000
```

- **Run it** from the top folder, with both engines built from the same source. `scripts/match.py` plays the games. On Linux add `--python python3`. Without `--only` it tunes all numbers.
- **Settings:** an iteration plays at most 98 games, because `match.py` may end longer matches early. `--rate` (10) sets how fast it learns, `--seed` the directions and openings. Each number is first moved by its step, and by half of that after 1,000 iterations, but at least by 1.
- **The log** is a CSV file with the score of each iteration and the values after it, so a spreadsheet can plot them. The same command goes on after a stop, and refuses a log made with other settings, ranges or defaults. It cannot tell if the engine changed.
- **The result is only a suggestion.** At the end it prints a match of the new values against the defaults (`--new-option` of `match.py`). If that is accepted, put the values in `DEFAULT`, and follow section 4.10 as for any functional change.
- **Tested without games** in `src/spsa_tests.blood`: with a made-up strength whose best values are known, and drawn results, 1,000 iterations of 32 games bring four numbers from 154 Elo below the best to less than 3 below, with each of ten seeds. If the numbers do not matter, they end about one step from the start. Real numbers interact and matter less, so expect to need more games.

So far only a run of 6 iterations with 8 games of 1,000 nodes each was made, to test the command: it was stopped after 2 iterations and went on from its log. It says nothing about the values. So short a run learns in large jumps, here up to three steps at once, because the slow start is a tenth of the run. A real tuning run is still to be made.

### 4.22 Pondering and MultiPV

Both were tried in real clients: see section 7.6.

**Pondering** is thinking while the opponent does. The GUI sends the position after the move it expects, with `go ponder` and the clocks.

- **No early answer:** nothing may be played before `ponderhit` or `stop`. A search that ends by itself, for example at its last depth or with a mate, holds its `bestmove` back until one of them comes.
- **`ponderhit`:** the opponent played the expected move. The search goes on without a break, and its time limits count from this moment, because only now does our clock run. What was found while pondering is kept. If the search is already over, the answer comes at once.
- **`stop`:** the opponent played something else. The engine answers, and the GUI ignores the move.
- **Without a limit:** after `go ponder` with no clock or other limit, `ponderhit` turns the search into `go infinite`. During any other search `ponderhit` does nothing. It used to end every search.
- **The move to ponder on:** `bestmove e2e4 ponder e7e5` names the second move of the best line, if there is one and it is legal after the first. The option `Ponder` only tells the GUI that the engine can do this.

**`MultiPV`** (1 to 256) shows that many best moves, each with its line. At every depth the root is searched once per line, each time without the moves that already have one.

- The lines of a depth are shown together once all are done, best first, marked `multipv 1`, `multipv 2` and so on. There are no `lowerbound` or `upperbound` lines, since the place of a line is not known before the end.
- If fewer moves are legal, or allowed by `searchmoves`, there are fewer lines.
- If time runs out during a depth, the engine plays the best of the lines finished in it, or what the first one had found so far.
- Only the first search of a depth stores the root in the hash table. The others leave out the best move, so their result is not the position's value.
- It slows the search down, so leave it at 1 for games. With 1 nothing changes: the search visits the same positions, and the lines carry no `multipv`.
- Finding all lines in one pass over the root moves was tried and saves little: see section 4.26.

### 4.23 Packed Magic Tables

Our tables are already "fancy" magics, and have been since BC-015. Each square has its own shift and offset, and its slice is only as long as its blocker sets need: 1,024 to 4,096 entries for a rook, 32 to 512 for a bishop. The slices follow each other without gaps. BC-071 measured what that saves, and whether a smaller `Magic` entry is faster. The engine did not change.

| Tables | Entries | Attack tables | Engine file |
| --- | ---: | ---: | ---: |
| Packed, as in the engine | 102,400 + 5,248 | 861,184 bytes | 2,200,440 bytes |
| 4,096 entries for each rook square, 512 for each bishop square | 262,144 + 32,768 | 2,359,296 bytes | 3,698,552 bytes |

Three builds against the engine (commit `e897290`), all with the same `bench` and perft counts. Cost relative to the engine, so below 1 is better:

| Build | `bench 11` instructions | `bench 11` cycles | Perft instructions | Perft cycles |
| --- | ---: | --- | ---: | --- |
| A copy of the same engine | 1.0000 | 0.987 (0.967 to 0.997) | 1.0000 | 0.998 (0.997 to 1.000) |
| The large tables above | 1.0000 | 0.992 (0.969 to 1.010) | 1.0000 | 1.001 (0.999 to 1.002) |
| A `Magic` of 24 bytes, not 32 | 0.9972 | 0.981 (0.973 to 0.997) | 0.9998 | 0.995 (0.993 to 0.996) |
| The rook and bishop `Magic` of a square in one 64-byte line | 0.9986 | 0.984 (0.968 to 1.001) | 0.9997 | 1.001 (0.999 to 1.002) |

These are medians of 28 rounds with 95% ranges, from the processor's counters for user code. Each round ran all five engines in turn. Perft is depth 4 from the "Kiwipete" position. The PC (Ryzen 5 3500, WSL) was busy, with a load of 10 to 13 on 6 cores.

- **Packing saves 64% of the table memory and costs nothing.** `blood profile main --release --fn attacks.rook --asm` shows the same instructions for both sizes, except for the constant in the bounds check: the offset is read from the table either way.
- **Speed in the engine is the same.** The L1, L2 and TLB misses were too noisy to tell the two apart. In `bench_queen_attacks`, which looks up every square in turn, the packed tables took 9 to 15% fewer cycles in three pairs of `blood bench --hw --compare` runs. `bench_perft_startpos` showed no difference.
- **The smaller entries are not worth a change.** In `bench` their gain is no larger than that of the copy. In perft the 24-byte entry saves 0.5% of the cycles, and the shared line saves nothing.
- **Correctness:** `src/attacks_tests.blood` compares all 102,400 rook and 5,248 bishop blocker sets with a slow walk, also with pieces added on squares that cannot matter.
- **Not measured:** other processors, and Windows.

### 4.24 Where the time goes, and what the compiler leaves in

BC-058 profiled the engine, read the assembly of its hot functions and tried the compiler options that were not measured yet. All of it ran on Linux (WSL2) on an AMD Ryzen 5 3500, with `--opt 3 --lto full`. "Old" is main at `d218dcd`.

**Profile.** Share of the CPU cycles in our own code (`perf`), old build:

| Search (`bench 12`) | | Perft (`startpos` 5, Kiwipete 4) | |
|---|---|---|---|
| `negamax` | 22.2% | `make_move` | 30.4% |
| `generate` | 6.5% | `shift` | 18.5% |
| `mobility` | 5.6% | `unmake_move` | 17.3% |
| `best_proven` | 4.8% | `shift_back` | 10.3% |
| `evaluate_within` | 4.7% | `generate` | 7.8% |
| `see.at_least` | 4.0% | `ep_has_taker` | 3.2% |

An earlier profile, at `1a0d170`, had 62% of the samples of `negamax` on one instruction. That is probably the wait for the hash table in memory, which was not checked further.

**Checks left in the release build**, counted as jumps to a trap. "Other" is mostly `requires` contracts, which stay in a release build:

| Function | Bounds | Overflow | Other |
|---|---|---|---|
| `negamax` (main copy) | 12 | 17 | 1 |
| `quiesce` | 13 | 5 | 2 |
| `generate` | 5 | 0 | 2 |
| `see.at_least` | 5 | 4 | 3 |
| `make_move`, without its helpers | 2 | 2 | 1 |
| `unmake_move`, without its helpers | 2 | 3 | 1 |
| `shift` / `shift_back` | 3 / 2 | 2 / 0 | 4 / 3 |
| `is_attacked`, `attackers_to`, `attacks.rook` | 2 each | 0 | 0 |

- A throwaway build at `1a0d170` with `@overflow(wrap)` in all hot modules was 1.087x as fast as the old code in the search, against 1.044x for the change below alone. So the overflow checks that are left cost about 4%. We keep them: they find bugs.
- **Copies:** no `Board` and no table is copied. `rate_all` took its `MoveList` by value, and the compiler copied all 520 bytes at each call, because the caller lends `out` from the same `Searcher`. With `view MoveList` the copy is gone. `perft` only clears a new list.
- `blood profile main --alloc` does not show such a copy (`buf-copies 0`); look for `memcpy` in the assembly. `--prove main` says "0 proved, 0 checked": give it one function, such as `board.Board.make_move`.

**What changed.** `put`, `take`, `shift`, `shift_back`, `put_back` and `take_back` are `@inline(always)`, and `rate_all` borrows its list. Plain `@inline` did not change the instruction count of perft. `make_move` grows from 218 to 523 instructions and `unmake_move` from 152 to 200. No check was turned off: the compiler drops those it sees twice.

**Result.** Same node counts everywhere. Each round ran old, new and a second copy of old in random order, each from a fresh copy of its file. Ratios are old / new in user-mode cycles, with the 95% range of the median. The PC was busy.

| Run | Instructions, old -> new | Copy of old | New |
|---|---|---|---|
| `bench 11`, 31 rounds | 1254.8 M -> 1202.3 M (1.044x) | 1.013 (0.990 to 1.022) | 1.030x (1.017 to 1.052) |
| `bench 13`, 15 rounds | 3147.1 M -> 3017.3 M (1.043x) | 0.985 (0.958 to 1.006) | 1.026x (1.004 to 1.072) |
| `hidden`, 15 rounds | 2368.3 M -> 2258.4 M (1.049x) | 0.995 (0.979 to 1.017) | 1.010x (0.993 to 1.067) |
| Perft, 9 rounds | 3865.1 M -> 3169.4 M (1.220x) | 0.998 (0.992 to 1.001) | 1.288x (1.273 to 1.293) |

The gain in perft is clear. In the search it is about 3%: the instruction counts agree on all three runs, but the cycles overlap the copy's range, and on `hidden` they show no clear gain. `scripts/speed.py` at depth 12 gave 1.029x (1.015 to 1.051) by CPU cost, and a median of 3.00 M NPS after 2.91 M.

**Compiler options**, on the new code, as release build / option in cycles. All print the same `bench` number:

| Option | `bench 11` | `hidden` | Perft |
|---|---|---|---|
| Copy of the release build | 0.997 (0.981 to 1.020) | 1.026 (0.956 to 1.050) | 1.001 (0.997 to 1.003) |
| `BLOOD_CPU=native` | 1.033 (1.018 to 1.056) | 1.037 (1.012 to 1.070) | 0.996 (0.994 to 1.001) |
| `BLOOD_CPU=generic` | 0.976 (0.954 to 1.012) | 0.990 (0.938 to 1.033) | 1.039 (1.036 to 1.043) |
| Profile-guided, `scripts/build_fast.blood` | 1.143 (1.119 to 1.165) | 1.151 (1.118 to 1.190) | 1.032 (1.029 to 1.036) |

- `BLOOD_CPU=x86-64-v3` gives the same file as the default, byte for byte (checked at `1a0d170`).
- The profile comes from the `bench` positions. `hidden` uses others, and gains as much.
- **Advice:** keep the release flags. Use the profile-guided build for the engine you play with. `native` may give about 3%, but ties the exe to one kind of CPU. `generic` is only for old CPUs.

**Another look (BC-192).** A profile of `b104beb` in WSL2 (Blood 0.0.27, `bench 12`) puts 15% of the cycles in `negamax`, 14% in `quiesce` and about 5% each in picking the next move, `generate` and `make_move`. One instruction has 58% of the samples of `negamax`, and one has 76% of those of `quiesce`: both wait for the slot of the transposition table, together about 19% of all cycles. Ideas were tried one at a time, each measured twice with `scripts/speed.py` at depth 12 on a busy PC:

| Idea | CPU cost | Kept |
|---|---|---|
| Find the best-rated move without a branch for each score: put the score and the place in one number (`MoveScores.highest`) | 1.013x (1.006 to 1.016), 1.011x (1.006 to 1.013) | Yes |
| Look for a quiet check among the quiet moves only, not all legal moves (`has_quiet_check`) | 0.998x (0.995 to 1.002), 0.998x (0.994 to 1.000) | No |
| Delta pruning in `quiesce` before the captures are rated, not after | 1.005x (1.001 to 1.011), 1.005x (1.001 to 1.006) | No: same nodes at depths 9 and 12, but 3 more of 1,651,452 at depth 14, so it does not play exactly the same |
| Read the table slot of the next position before `make_move`, with a plain atomic load | 0.985x (0.982 to 0.990), 0.985x (0.979 to 0.986) | No |
| A real prefetch through `llvm.prefetch.p0` (section 4.16) | not measured | No: the table now holds atomic words, and Blood does not let a slice of those cross to an `extern service` |

The wait for the table looks unavoidable until Blood has a prefetch for atomic memory. The overflow checks stay, as said above.

**A pawn hash table (BC-055), not kept.** The evaluation needs four things that depend on the pawns alone: which are passed, how many are isolated, and the files with pawns of each color. A table can remember them, because most moves leave the pawns alone. Measured on 2027-01-02 against `3a5aa1d` with `scripts/speed.py --depth 13 --runs 31`, twice each, on different cores of a cloud machine with 4 cores, four runs at a time. All builds search the same nodes:

| Build | CPU cost |
|---|---|
| A copy of the old build, to see the noise | 0.999x (0.992 to 1.002), 0.994x (0.980 to 1.001) |
| Spread each pawn set over its files once and share the result, no table | 1.003x (0.996 to 1.008), 1.000x (0.995 to 1.006) |
| The same with a table of 1,024 pawn structures, found by the two pawn bitboards themselves | 0.995x (0.986 to 1.006), 0.992x (0.989 to 0.997) |
| The same with 8,192 | 0.997x (0.990 to 1.000), 0.992x (0.982 to 0.996) |
| No table, and the four things worked out once more for nothing, against the second row | 0.996x (0.990 to 1.006), 0.995x (0.992 to 1.005) |

The last row is the answer: all that such a table could save is about 0.5% of the time, before paying for the lookup. `evals.blood` already remembers whole evaluations, and a few shifts are as cheap as a lookup. Try again only if the pawn terms become much more expensive. The code is in commit `16da228`.

### 4.25 Win, draw and loss chances

With `UCI_ShowWDL` on (default off) every score is followed by three chances in thousandths, seen from the side to move: `score cp 10 wdl 312 417 271`. The option changes only this text, never the search.

`src/wdl.blood` gets them from the score and the material on the board when the search starts (a pawn counts 1, a knight or bishop 3, a rook 5, a queen 9, both sides together):

- The chance to win is `1 / (1 + e^((even - score) / width))`. The chance to lose is that of the opposite score, and the rest is a draw.
- `even` and `width` are fitted at 10, 30, 50 and 70 points of material, with straight lines between and the nearest value outside. With little material a draw is likelier at the same score.
- The numbers are whole and always add up to 1000. At the same material a higher score never lowers the chance to win or raises the chance to lose. `src/wdl_tests.blood` tests this over all scores. A mate is `1000 0 0` or `0 0 1000`.

**Fitting:** `bloodchess fit-wdl games.vf` fits the curve to self-play from `datagen` (`docs/training.md`) and compares it with the one in the engine. It holds back a fifth of the games, always whole ones. To use several files, join them with `cat`. Copy the printed numbers to `OWN_GAMES` in `src/wdl.blood`. Fit again after a change to the evaluation or the net, since the meaning of a score moves with it.

**Result (2027-01-01):** 1,793 games with the built-in evaluation and 5,000 nodes per move, 33.0% of them draws. 1,193 are new, from commit 1a0d170 with seeds 931 to 934. The other 600, with seed 170, existed already without a noted commit. The fit used 1,430 games with 194,196 positions; the table is about the other 363 games with 48,899 positions.

| Held-back games | Win | Draw | Loss |
| :--- | ---: | ---: | ---: |
| Happened, for White | 32.8% | 35.2% | 32.0% |
| Average calibration error | 3.0% | 4.6% | 3.4% |

The calibration error sorts the positions into ten groups by the given chance and compares it with what happened. On the games used for the fit it is 1.8%, 3.1% and 2.4%. Material helps: the average surprise (log loss) on the held-back games is 1.103 with the same chances everywhere, 0.807 with the score alone and 0.708 with score and material.

**Limits:**

- Positions of one game share its result, so 363 games are a small test. The held-back games had fewer draws than the others (35.2% against 40.0% of positions), which is part of the error.
- The chances are for the engine against itself at 5,000 nodes. At other speeds, against other opponents or with a net they will be off.
- `datagen` ends clear games early, so a few results are judged and not played out.
- Scores stay in plain centipawns: +1.00 does not mean a 50% chance to win.

**Draws against a stronger or weaker opponent:** `ContemptElo` (default 0) is how many Elo we expect to be better than the opponent, below 0 if worse. It makes a draw count less than level for the better side, and more for the worse one.

- Against an equal, some score `x` brings as many points as a level position brings against this opponent. So every position is worth `x` more than it seems, except a draw. The search takes `x` off the draw instead, which comes to the same and leaves the evaluation alone. `wdl.draw_value` gets `x` from the curves above: about 35 centipawns for 50 Elo and 70 for 100.
- It is never more than 100 centipawns, which about 150 Elo reach. Below 30 points of material the curve for 30 is used: further down it is so flat that `x` would be several pawns.
- It counts for repetitions, the 50-move rule, stalemate, too little material and drawn endgame tables. A static evaluation near 0 is not a draw and stays as it is.
- The side to move at the root is taken to be us. Scores in the hash table hold for one side only, so the table is emptied when the other side is asked to move, or when the option changes. With the option at 0 neither happens.
- `go infinite` and `go mate` ignore it, since an analysis wants the plain truth. In a game the shown score, and with it the odds of `UCI_ShowWDL`, includes it: a certain draw shows as `cp -70`.
- At 0 the engine plays exactly as without the option. With 100 against a weaker opponent there were fewer draws, but not measurably more points, and against an equal one it probably costs a little (section 7.1). So it is for those who want fewer draws, not for more strength. Only short searches and the better side were tested.

---

### 4.26 One Pass for Several Lines

A design note for #89: can `MultiPV` (section 4.22) find its `K` lines in one pass over the root moves, instead of one search of the root per line? It can, but it saves too little to be worth a second root search, so `MultiPV` stays as it is. The prototype is on the branch `bc-089-prototype`.

**How the two work:**

- **One search per line** (`deepen_all`, in the engine): each search leaves out the moves that already have a line. It is the normal search of the root in a loop, so it gets every improvement of that search for free. A move that is not among the best has to fail up to `K` times, against a lower score each time, but the hash table can answer part of that.
- **One pass** (`deepen_once`, in the prototype): the moves that had a line in the last depth go first and get exact scores, each with its own window around its last score. From then on, alpha is the score of the `K`-th best line so far. Every other move only has to show that it is no better. One that is better gets an exact score and pushes out the last line.

In both, `K` moves need an exact score with an open window. That is probably most of the work, and one pass does not avoid it.

**Nodes to reach a depth.** 200 quiet positions (every fifth of `src/scale_positions.blood`) and the 24 of `bench`, measured at `ca96d7b` with a new 16 MB table for each search. The ratio is one pass divided by one search per line, as the geometric mean over the positions with its 95% interval. Below 1, one pass needs fewer.

| Positions | Depth | `MultiPV` 3 | `MultiPV` 5 |
|---|---|---|---|
| quiet | 8 | 0.931 (0.900 to 0.963) | 0.907 (0.882 to 0.934) |
| quiet | 10 | 0.950 (0.915 to 0.987) | 0.938 (0.910 to 0.966) |
| quiet | 12 | 0.960 (0.926 to 0.996) | 0.928 (0.902 to 0.954) |
| `bench` | 8 | 0.917 (0.867 to 0.970) | 0.875 (0.822 to 0.932) |
| `bench` | 10 | 0.864 (0.804 to 0.928) | 0.910 (0.857 to 0.967) |
| `bench` | 12 | 0.832 (0.769 to 0.900) | 0.926 (0.861 to 0.996) |

It differs much from one position to the next: on the quiet ones, one pass needed fewer nodes in 121 to 140 of 200. At depth 12, one search per line visits 2.5 times the nodes of a single line for 3 lines and 3.8 times for 5, in total over the quiet positions. So the loop is already far from `K` times as slow.

**Time.** 50 quiet positions to depth 12, five runs on a busy PC, with the two ways taking turns to go first. One pass took 0.984 to 0.996 of the time for 3 lines and 0.927 to 0.975 for 5. On these 50 positions it visited 0.994 and 0.918 of the nodes. The speed differed more between runs (2.0 to 2.7 million nodes per second) than between the two ways.

**Accuracy.** As the truth we took a search of every legal move alone, 4 plies deeper. "Found" is the share of the lines whose move is among the true best `K`. "Lost" is how many centipawns worse a line's move is than the true move of that rank, and "off" how far its score is from the true one, both as averages per line, with scores limited to 1,000 centipawns. Each cell has one search per line first, then one pass.

| Positions | Depth, truth | `MultiPV` | Found | Lost | Off |
|---|---|---|---|---|---|
| quiet | 8, 12 | 3 | 60.8%, 61.2% | 14.9, 12.5 | 25.6, 24.4 |
| quiet | 8, 12 | 5 | 70.9%, 70.2% | 11.1, 11.7 | 25.8, 27.1 |
| quiet | 10, 14 | 3 | 64.5%, 63.7% | 11.0, 12.1 | 24.7, 26.4 |
| quiet | 10, 14 | 5 | 70.6%, 71.6% | 10.1, 9.1 | 25.4, 25.7 |
| `bench` | 8, 12 | 3 | 73.6%, 73.6% | 26.9, 25.6 | 52.6, 52.2 |
| `bench` | 8, 12 | 5 | 82.1%, 79.5% | 22.0, 21.1 | 56.2, 56.2 |
| `bench` | 10, 14 | 3 | 69.4%, 75.0% | 5.4, 3.6 | 64.3, 64.2 |
| `bench` | 10, 14 | 5 | 82.1%, 79.5% | 6.6, 6.0 | 66.5, 64.2 |

Neither is more accurate: every difference in "lost" and "off" is within its 95% interval, and the signs go both ways.

**Why it is not in the engine:** the saving is 4 to 9% of the nodes on quiet positions and 7 to 17% on those of `bench`, for analysis only, since games use one line. It costs about 100 lines: a second loop over the root moves, with its own copy of the reductions and of the rules for storing the root. Each later change to the root would have to be made twice. Putting it into `negamax` instead would add work to the search that games use.

**Worth another look if** `MultiPV` with many lines becomes important, or if the root gets a loop of its own for another reason.

**Limits:** only the built-in evaluation, one thread, a 16 MB table, and no depth above 12. The deeper search used as the truth is the same engine, so it shares its blind spots.

### 4.28 What Blood Was Like to Work With

A look back at Blood 0.0.27 after the engine was built, as of 2027-01-01. It uses only what this repository, its issues and its pull requests record; the numbers in brackets say where. It is about one project and one version.

**In short:** Blood was good enough to write a whole engine, and its tests and compile-time tables helped most. We found no record of the compiler producing wrong code. The friction was mostly at the edges: linking on Windows, reading input during a search, missing build switches, and behavior that one only learns by trying.

**What worked well**

- **`@overflow(wrap)`** marks the few places where wrapping is meant. Outside the tests there are five: the blocker subsets and the magic index in `attacks.blood`, the random keys in `zobrist.blood`, the table key in `search.blood`, and the age counter in `tt.blood`. Everything else stays checked.
- **Tables computed by the compiler.** Attack tables and Zobrist keys are `const`s, so nothing runs at startup and no table is passed around (#147, #148). The rook table needs a higher step limit, `@budget(max_steps: 400_000_000)`.
- **`@budget(max_heap_allocs: 0)`** turns "the hot path does not allocate" into a test. Seven test files use a heap budget, for attacks, move generation, evaluation, nets and search among others.
- **Typed effects.** A function says that it needs a clock or stdin, and a test hands it a fake one. So the tests feed the UCI code one byte at a time, close its output or set the clock, with no process and no waiting (#150, #277). In the browser the same mechanism gets time and output from the page, without a change in `src/` (#301).
- **Property tests in the language** shrink a failure to a small case. They check, for example, that random games undo exactly (#151) and that a hash table full of nonsense never leads to a wrong move (#157).
- **`std.u64`** had the bit operations we needed, such as `popcount`, `clear_lowest` and `mul_hi`, so we wrote none of our own.
- **`std.simd`** was enough for a net: the output layer runs 30.5 times as fast as plain code, though part of that is the overflow checks of the plain version (#297).
- **`blood profile --asm`** shows what the compiler really did. Reading it led to 1.288x in perft and about 3% in the search (#316, section 4.24). A later change gave the gain in perft back (row "State of `main`" in section 7).
- **The same result everywhere.** `bench` gives the same count on Windows, on Linux on x86-64 and Arm, and in WebAssembly. Two fresh clones on one PC build the same file, byte for byte (#317).

**What got in the way, and what we do about it**

| Friction | What we do | Source |
|---|---|---|
| Windows is experimental. Clang did not find the installed MSVC libraries, so nothing linked | `scripts/verify.ps1` sets `VCToolsInstallDir` | #142, section 5.1 |
| `blood rewrite --to` and `blood toolchain install` do not work on Windows, and only one version can be installed there | Migrate in WSL2 or on Linux, and pause other work | #215, section 5.2 |
| `blood profile --alloc` cannot count run-time allocations on Windows | A heap budget in a test | #148 |
| Reading stdin blocks, and we found no non-blocking read | A second task reads lines into a channel, and the search looks there every 1,024 nodes | #156 |
| That reader can still be waiting for input when stdout closes | The engine ends its own process, which needs the `.Process` capability | #156 |
| `write_out_or_broken_pipe` can still be killed by SIGPIPE on Linux and macOS | `write_out_no_sigpipe` | #143 |
| Overflow checks stay on in release builds. What is left of them costs about 4% in the search | We keep them, because they find bugs. Scores are clamped, and net sums use `i64` | #316, #133, section 4.3, `docs/training.md` |
| A budget on a hot function stops inlining | Put it on a private test wrapper | #144, `AGENTS.md` |
| Plain `@inline` did not change the instruction count of perft | `@inline(always)` on six helpers in `board.blood` | #316 |
| A `MoveList` passed by value was copied, 520 bytes per call, and `blood profile --alloc` reported no copy | Borrow it with `view`, and look for `memcpy` in the assembly | #316 |
| There are no build flags, so a build with statistics or tuning options needs other source | Scripts copy the source and turn on one constant | #276, section 4.19 |
| A `tests/` folder is ignored without a word, because the manifest says `src: "src"` | Tests sit beside the code | #144 |
| No documented prefetch | None. An undocumented way compiles, but gained nothing we could measure | #294, section 4.16 |
| WebAssembly has no threads, and `wasm32-wasip1` does not link the whole engine | The page ends the worker to stop a search, and we build for `wasm32-unknown-unknown` | #301, section 4.20 |

**Where the first expectations were wrong**

- The backlog said that Blood has no line reader. It has: `std.io.StdinLineReader`, which we use (#150). What is missing is a read that does not block.
- The overflow checks were feared as a large cost in release builds. The compiler drops many of them by itself, and about 4% is left.
- Blocking input did not make `stop` slow. Over Windows pipes it was answered in 0.2 ms, in the first version that could do it (#156).
- Profile-guided builds showed no gain in short trials on Windows (BC-167), but 1.14x to 1.15x on Linux with a profile from a full LTO build (section 5).

**Advice to the next project:** pin the version, keep a second platform in CI from the first day, trust the guides and `std.sig` of the installed version over memory, and read the assembly before guessing what is slow.

**Not covered:** no other Blood version was tried (section 5.2), macOS was not tested, and no engine in another language was written to compare with.

### 4.29 Several Threads

Work on #64, in steps. The shared table, the helper threads and the `Threads` option are done. On 4 cores, 4 threads search 3.9 times as many positions per second as one and are clearly stronger. 6 threads are not measured yet.

**What Blood allows.** Plain memory has one writer or many readers, and the compiler refuses anything else. `std.sync.Atomic<T>` is the way around that in safe code: `load` and `store` only borrow the value, so a `Vec<Atomic<u64>>` can be written by every thread of a `scope` or `all` at once. `Vec.zeroed_atomic_u64` makes one. There are atomics for integers and `bool`, not for structs, so a 16-byte entry cannot be read or written in one piece.

**The shared table.** A slot of `src/tt.blood` is two words. The first holds the whole result: move, score, depth, age, bound, and whether the 50-move rule had a part in it. The second is the position's hash XOR the first. Both are read and written with `Relaxed` order.

- **Torn entries:** a thread can read one word of one result and one word of another. Then the XOR of the two is not the hash, and the entry counts as not there. Two results for the same position are told apart too, because the second word depends on the result and not only on the position.
- **Lost results:** two threads that store in one slot at the same time may leave a torn entry, or the less useful of the two results. That costs time, never a wrong score.
- **Only between searches:** `new_search`, `clear` and `resize` need the table alone (`mut`), and the compiler checks that.

**Tests.** One test puts mixed words into a slot by hand. Another lets two threads store in the same slot and read from it, with results whose parts all follow from one number, so a mixed one shows. With the plain hash as the second word this test fails, so torn entries do happen in it. It also passes with `blood test --tsan`.

**Helper threads.** With `Threads` above 1, each further thread runs the same search from the same position, with its own move history, killers and evaluation. They share the transposition table, the correction history and the endgame tables (section 4.30), and a result that one stores saves the others work (Lazy SMP). `src/helpers.blood` has the code.

- **The main thread decides.** It alone looks at the clock, writes `info` lines and gives the move. When it is done it sets a flag, which each helper reads every 1,024 positions, and `bestmove` comes after the last helper has ended. `stop`, `quit` and a closed stdin reach the main thread as before.
- **Nodes:** `info nodes` and `go nodes` count all threads. Each helper counts in steps of 1,024, so the total can be up to 1,023 per helper too low.
- **Endgame tables:** every thread asks the same tables, which a search only reads. `SyzygyPath` and the DTZ file for the root are read from disk between searches, when no helper runs. `tbhits` counts the main thread only.
- **Not repeatable:** with two or more threads the node count and sometimes the move differ from run to run. `bench` always uses one.
- **Memory:** every helper has its own copy of a net loaded with `EvalFile`.
- **Blood:** a `fork` may only borrow what several tasks may use at once, and a searcher is not that. So the helpers go into one `std.sync.Mutex`, and a single task takes them out and starts the rest with `par_for_chunks_mut`. What the threads share is an argument of the search functions (`search.Shared`), not a field they reach through the searcher.
- **WebAssembly** has no threads. Blood runs a forked task there on the spot, and a helper would never end. So the maximum is 1, and the page calls `Session.handle_alone`, which cannot start any.

`scripts/shutdown_test.py` runs every case with one and with two threads, and `scripts/uci_fuzz.py` sets two in about half of its runs. The first such run found that `go perft` started a search when there were helpers.

**Shared correction history (#100).** All threads learn into one table of corrections (`src/corrections.blood`), which travels in `search.Shared` beside the transposition table. So an error of the static value that one thread finds helps the others at once, and a helper needs no table of its own.

- **Entries** are `Atomic<i16>`, read and written with `Relaxed` order. An entry is always whole. Two threads that change the same one at the same moment can lose one of the two steps. Each step is worked out from the value just read, so an entry cannot leave its limits either way. `blood test --tsan` passes.
- **No padding:** neighbouring entries share cache lines, and padding each to 128 bytes would turn 192 KB into 12 MB.
- **Cost with 4 threads:** about 1.08 times the CPU time per node (middle half of the runs 1.03 to 1.14; the old build against itself gave 1.02, 0.98 to 1.06). It depends on the position: 1.14 in Kiwipete, 0.97 in an endgame. Measured on 4 cores with 2,000,000 nodes, 12 runs of each of 4 positions. The likely reason is that all threads write to the same cache lines, which was not proved.
- **Strength with 4 threads:** +27 ± 17 Elo against a table for each thread, at 1+0.01 (section 7.1). The match was played on the clock, so it includes that cost. Other numbers of threads, longer games and a net were not tried.
- **One thread** plays as before, with the same `bench` number. `scripts/speed.py` at depth 13 gave 0.989x by CPU cost (0.871 to 1.034), so no difference shows.
- **Several processor sockets (NUMA):** not done. The table for the whole machine is made, and so first touched, by the main thread. With two sockets, half of the threads would reach the transposition table and the corrections through the other socket. Letting each thread clear its own part of the transposition table would spread it. We have no such machine to measure that on, so it stays a note.

**Speed and strength.** Measured on 2027-01-02 on an idle cloud machine with 4 cores (Xeon at 2.60 GHz, one thread per core), 64 MB table, commit `79d9057`:

| Threads | Nodes per second, against 1 thread | Lowest to highest run | Elo against 1 thread, at 3+0.03 |
|---:|---:|---|---:|
| 2 | 1.93x | 1.25 to 2.09 | +116 ± 41 |
| 4 | 3.94x | 2.43 to 4.33 | +246 ± 57 |

- **Speed:** the median of 16 comparisons, 4 rounds of 1.5 seconds on each of 4 positions. By position, the medians are 1.88x to 1.94x with 2 threads and 3.60x to 4.03x with 4.
- **Strength:** both matches stopped early, which overstates a gain (section 7.1). The time control is shorter than the 8+0.08 planned here, and longer games may gain less.
- **Not measured:** 6 threads, because this machine has only 4 cores, longer games, and a net.

For 6 threads, on an idle PC with at least 6 cores, with one build `E.exe`:

```
python scripts/match.py E.exe E.exe --new-option Threads=6 --tc 3+0.03 --hash 64 --concurrency 1
```

For the speed, send `setoption name Threads value N`, `position startpos` and `go movetime 10000` for each N, and compare the last `nps`. Do not use `--nodes` for these matches: it counts all threads, so it hides the gain.

**Cost with one thread.** With only the shared table, `bench` stays at 193,921 nodes. `bench 13` takes 3.076 billion instructions instead of 3.058 billion, 0.6% more (`perf stat`, 5 runs each, Linux). `scripts/speed.py` at depth 12 gave 1.034x by CPU cost (0.866 to 1.162) on a busy PC, which is too wide to show a difference this small. The helper threads cost one thread nothing: against `main` just before them, `bench` is the same, `bench 13` takes 2.917 instead of 2.918 billion instructions, and `scripts/speed.py` gave 1.004x by CPU cost (0.995 to 1.012).

**Three entries per 32 bytes (#77).** A slot of 10 bytes has no room for a second word, but the same idea fits. Of the four words in a cluster, each of the first three holds one result with 16 bits of its key, which makes 64 bits. The fourth holds 16 more key bits for each, XORed with the other parts of their result. A result is then never mixed in itself, and one that does not fit its part of the fourth word is not used. It was tried with 21 more bits for each, and is safe for threads, but it did not gain strength at 16 MB (section 7.1, BC-077).

### 4.30 Endgame Tables

`SyzygyPath` names one or more folders with Syzygy files, separated by `;` on every system. None are included, and without them nothing changes. WDL files (`.rtbw`) say who wins; DTZ files (`.rtbz`) say how many plies it takes to the next capture or pawn move. The code is our own and all Blood; the way the format works was learned from Stockfish (`THIRD_PARTY_NOTICES.md`).

- **Loading:** all WDL files are read and checked when the option is set, so a search never waits for a disk. At most 5 men and 1 GB. A DTZ file is read when its material is at the root. A file that is missing, cut off or damaged is named in an `info string` and left out; the others still work.
- **In the search:** a position is looked up only right after a capture or pawn move. The transposition table does not know the halfmove clock, and with a higher clock a win could be spoiled, so the answer is not stored there. Positions with castling rights are not looked up. Captures, en passant among them, are tried before the table is asked, because the tables leave both out.
- **Scores:** a win `n` plies away scores `TABLE_WIN - n` (27,500), below every mate and above every evaluation. It is printed as `cp`, since the distance to mate is not known. Wins and losses that the 50-move rule spoils score 0. In the transposition table these scores count plies like mate scores.
- **At the root:** with DTZ, only the moves that win fastest, or lose slowest, are left, and the search chooses among them without looking anything up, so that it finds mates as usual. The halfmove clock counts. With WDL only, the moves that keep the result are left. With `MultiPV` above 1 or `go mate` all moves stay.
- **`d`** prints the WDL and DTZ values of the position.

**Checked** on 2027-01-01 with the real files of all 35 materials with 3 and 4 men:

| Check | Result |
|---|---|
| WDL and DTZ of 63,000 random positions, 810 of them with en passant, against python-chess 1.0.0 | No difference |
| 1,200 endings played out at 1,000 nodes a move, the wins with a random halfmove clock that still allows the win | All 550 wins ended in mate, none of the 650 draws was lost |
| 2,358 files cut off, lengthened or with changed bytes | No crash or hang; the slowest run took 0.11 s |
| Speed without `SyzygyPath` (section 4.9), on a busy computer | 0.986x by CPU cost (0.969 to 1.005); `bench` unchanged |

**Not checked:** files with 5 men, which are supported but were not downloaded, and the gain in strength.

### 4.31 Blocked Positions

Engines are known to report a winning score in positions that can never be won (BC-164). `src/blocked.blood` recognizes the plainest kind, and the evaluation then keeps 1/16 of the score and no mobility, with or without a net. Not 0, so that the better side still has something to play for. A position is blocked if:

- every pawn has a pawn right in front of it, of either color, and no pawn can take anything, and
- neither king can walk to an enemy pawn that no pawn guards, and no other piece can reach any enemy pawn. Enemy pieces are ignored, so this errs towards "not blocked".

The king must avoid squares that pawns guard, but the other pieces need not: in `k7/6p1/5pP1/p3pP1p/Pp1pP2P/1PpP4/K1P5/4R3 w` the rook goes to g5, and Black must take it and open the position or lose a pawn. The first version missed that, and the solver below found it.

**Proof:** `src/blocked_tests.blood` has a solver of its own that uses neither the evaluation, the search nor the move generator. It tries every move of both sides and shows that each side can avoid mate forever without changing the pawns. It is careful too: if it finds no such defense, the position may still be a draw.

| 6,000 random positions with locked pawns and 0 to 2 pieces besides the kings | Positions | Above 1.5 pawns before | Above 1.5 pawns now |
|---|---:|---:|---:|
| Certain draws | 408 | 203 | 90 |
| Of these, recognized as blocked | 261 | 113 | 0 |
| No proof of a draw, or too much work | 5,592 | 3,957 | 3,957 |

- **No false alarm:** every position it calls blocked was proven to be a draw. A slow test repeats this with other positions.
- **Near misses:** six positions that look much like such draws, but are won, keep their score. A slow test checks that the search announces a mate in each.
- **Not recognized:** the other 147 certain draws. The rule gives up as soon as a king or piece could get through with the other side doing nothing, even if that side can stop it. Blocked positions in which a pawn can still move are not recognized either.
- **Not tried:** the second idea of BC-164, to notice that the score has not moved over many depths.

### 4.32 Personalities

The option `Personality` changes how the engine plays, for sparring (BC-108). It is not meant to make it stronger. `Standard`, the default, is the normal engine.

| | `Standard` | `Aggressive` | `Positional` | `Solid` |
|---|---:|---:|---:|---:|
| Centipawns for each square on or beside the enemy king that a piece attacks (queen) | 0 | 8 (10) | 0 | 0 |
| Passed and isolated pawns count | as usual | 50% less | 75% more | as usual |
| Mobility counts | as usual | as usual | 75% more | 50% less |
| Added to `ContemptElo` | 0 | 150 | 0 | -150 |

- **How it works:** the numbers are `PERSONALITIES` in `src/params.blood`. They are not put into `EvalParams`: the compiler turns those into constants, and reading them from memory would slow every engine down. Instead, `eval.style_score` works out the difference, at most 150 centipawns, and the search adds it to the static value. `Standard` skips this.
- **Both sides:** the difference counts for the opponent too, so `Aggressive` also takes care of its own king. That keeps a score true for whoever moves, and the hash table valid.
- **Draws:** the last row works as in section 4.25, so only in play and not with `go infinite` or `go mate`. The rest counts in analysis too.
- **With a net** the same difference is added to what the net says. Its size was chosen with the classical evaluation.
- **No difference** in blocked positions and against a bare king.
- **Changing it** empties the hash table and forgets what was learned, like a new game. `eval` prints what the personality adds.

**Measured** on 2027-01-02 with `scripts/match.py` and `scripts/style.blood`: each against `Standard`, 1,200 games at 3,000 nodes a move from openings that were not used to choose the numbers (seed 2108):

| | Draws | Moves per game | Sacrifices, itself / `Standard` | + = − | Elo |
|---|---:|---:|---:|---:|---:|
| `Standard` against itself | 22.0% | 69 | 21.0% / 21.0% | 468 / 264 / 468 | 0 |
| `Aggressive` | 16.9% | 74 | 22.0% / 21.8% | 478 / 203 / 519 | -12 ± 18 |
| `Positional` | 22.7% | 68 | 26.3% / 17.8% | 439 / 272 / 489 | -14 ± 16 |
| `Solid` | 30.1% | 63 | 19.6% / 25.9% | 433 / 361 / 406 | +8 ± 16 |

- **What it shows:** `Aggressive` draws less and plays on for longer, `Solid` draws more, in shorter games and with fewer sacrifices, and `Positional` gives up material for activity more often. No illegal move was played: the match script checks every one.
- **What it does not show:** `Aggressive` does not sacrifice more than `Standard`. Attacks that count half as much again, 12 centipawns a square, did not change that in a first test of 280 games. Longer searches, real time controls and nets were not tested, and the margins are too wide to rank the four by strength.
- **Speed:** `Standard` is as fast as without the option: 0.989x by CPU cost (0.978 to 1.027, section 4.9) and the same `bench`. The others search about 10% fewer nodes per second in one middlegame position, which the fixed nodes above do not count.

Sacrifices are the games in which that side was at least a pawn behind for 5 moves in a row and did not lose. To repeat it:

```powershell
python scripts/match.py bloodchess.exe --new-option Personality=Solid --nodes 3000 --games 1200 --seed 2108 --elo0 -500 --elo1 500 --alpha 1e-300 --beta 1e-300 --save solid.jsonl
blood run --release scripts/style.blood -- solid.jsonl
```

### 4.33 A Tree Instead of Alpha-Beta

The option `Use MCTS` (off by default, #109) replaces the search by a tree of positions that grows where it looks most promising, as in Komodo Dragon's MCTS mode. It is an experiment, and much weaker than the normal search. Nothing in it is random.

**How it works** (`src/mcts.blood`). Each playout:

1. **Walks down** from the root. At every position it takes the move with the best sum of its value so far and of a bonus for moves with few visits (PUCT).
2. **Judges** the position at the end with a normal alpha-beta search of 6 plies. It keeps the hash table, extensions, pruning, net, personality and endgame tables.
3. **Carries the result back up.** A position's value is the average of its own search and of all playouts below it, on a scale from -1 to 1, so that a large lead does not outweigh everything.

- **First guesses:** when a position gets its moves, quiescence search scores each. That decides their shares of the bonus. A quarter is split evenly, or a sacrifice would hardly ever be tried: without that and with searches of 3 plies, a mate in 2 that begins with one was not found in 200,000 nodes.
- **Certain results** are not averaged. A move that mates wins at once, a move that loses by force no longer counts, and a position whose moves are all settled is settled too. The mate shown may not be the shortest one.
- **The move played** is the one with the most visits. `MultiPV` shows the next ones from the same tree, at no extra cost.
- **Limits:** nodes, time, pondering and `stop` work as usual, but the time for a move does not adapt to how hard it is. `go depth` and `go mate` use the normal search. Only one thread is used, and every move starts a new tree.
- **Depth** in the output is the average length of a playout plus the 6 plies at its end.
- **Memory:** up to about 160 MB on top of `Hash`. After that the tree stops growing and its ends are searched deeper.
- **The numbers** are `mcts_*` in `src/params.blood`. They were chosen with `suites/lichess.epd` and about a dozen matches of 50 to 150 games, so only roughly. They are not options of the tuning build, because the normal search does not use them.

**Strength** against `main` at `832df4c`, on 2027-01-02, with `scripts/match.py`. The match script checks every move, and none was illegal:

| Limit for the tree | For the normal search | Games | + = − | Elo |
|---|---|---:|---:|---:|
| 20,000 nodes | 20,000 nodes | 144 | 10 / 16 / 118 | -338 ± 75 |
| 20,000 nodes | 4,000 nodes | 100 | 59 / 17 / 24 | +127 ± 65 |
| 20,000 nodes | 2,000 nodes | 100 | 85 / 12 / 3 | +402 ± 105 |
| 1+0.01 | 1+0.01 | 60 | 1 / 5 / 54 | -483 ± 181 |

No timed game was lost on time. At 20,000 nodes it plays about like the normal search with somewhere between 4,000 and 20,000. For a weaker opponent, fewer nodes do the same and are simpler. How it feels to play against was not tested with people.

**Tactics,** 100,000 nodes each (section 4.13). `lichess.epd` was used to choose the numbers, `themes.epd` was not:

| | `lichess.epd` | `themes.epd` |
|---|---:|---:|
| Normal search | 267 of 300 | 1,238 of 1,325 |
| Tree | 222 of 300 | 1,075 of 1,325 |

Its worst themes are `sacrifice` (25 of 50), `attraction` (27) and `clearance` (32): an average takes long to follow one good line among many bad ones.

**`MultiPV`,** on 200 quiet positions (every fifth of `src/scale_positions.blood`), 100,000 nodes for all lines together. "Found", "lost" and "off" are those of section 4.26, with every move searched alone to depth 12 as the truth. "Kept" is the share of lines whose move was also shown with half the nodes. Each cell has the normal search first, then the tree:

| `MultiPV` | Found | Lost | Off | Kept |
|---|---|---|---|---|
| 3 | 63.5%, 53.3% | 11.5, 25.5 | 22.2, 47.0 | 85.8%, 76.3% |
| 5 | 70.9%, 61.6% | 10.8, 22.7 | 24.4, 45.5 | 89.4%, 82.5% |
| 10 | 81.2%, 76.2% | 8.3, 20.2 | 28.0, 52.6 | 94.1%, 91.0% |

The tree is worse in every cell, and each difference is larger than its 95% interval. So the hope for steadier lines did not come true here. With 1,000,000 nodes on 40 of the positions it kept 77.5%, 88.5% and 89.5%, against 90.0%, 90.0% and 93.2%. Only the first of these differences is larger than its interval. The truth comes from the normal search, which favors it in "found", "lost" and "off", but not in "kept".

**Would a graph help?** [dag-search.md](dag-search.md) asks how many positions of the tree are the same as another one, with the same 50-move clock: 3.9% of those visited with 100,000 nodes, and 11.2% with 1,000,000.

**Cost for the normal search:** none in nodes, as `bench` is the same. By CPU cost it is 0.985x as fast (0.964 to 1.013) at depth 12 and 0.991x (0.987 to 0.996) at depth 9, too little to tell from chance differences between builds (section 4.9).

**Not tried:** keeping the tree from one move to the next, several threads, a net, and a value between the average and the best move.

### 4.34 Endings That Are Held

Without pawns, a rook against a bishop or a knight is usually a draw, and two knights cannot force mate at all. The sum of the pieces says 1.5 to 6 pawns, so the engine may trade a winning position for one of these (BC-115). `src/endings.blood` recognizes places where the weaker side is safe. The evaluation then keeps 1/16 of the score and nothing for mobility or king danger, as in a blocked position (section 4.31), with or without a net.

| Stronger side | Against | Held if |
|---|---|---|
| Two knights | bare king | always |
| Two knights | pawn | the pawn is at most two steps from promoting. Further back the knights often have time to mate, because the pawn saves the lone king from stalemate |
| Rook | bishop | the king is not in or right beside a corner of the bishop's color, where the bishop cannot shield it |
| Rook | knight | the king is at most two steps from its knight |
| Rook | pawn | the pawn is at most two steps from promoting with its king beside it, and the king with the rook needs at least two steps more than that to reach the promotion square, or three if it has the move |
| Queen | pawn | the pawn is on the a, c, f or h-file, one step from promoting, its king is beside the promotion square, and the king with the queen is at least five steps away. Stalemate saves the draw |

Each rule depends on where the kings are, not only on the pieces, so the stronger side still gains by driving the king from its knight or into the wrong corner.

**Compared with exact results:** 30,000 random positions of each ending, without check, capture or promotion for the side to move, with the colors swapped in half of them. The engine's own `eval` command gave the scores. Four men come from Syzygy tables. Two knights against a pawn has five men and comes from a solver written for this check, with the 50-move rule; python-chess agreed with it on 157,148 of 157,159 positions, and the differences we looked at come from the 50-move limit and from mates that capture the pawn.

| Stronger side | Against | Held | Of these, not won | Of all that are not won, held | Not won, but above 1.5 pawns before | Now |
|---|---|---:|---:|---:|---:|---:|
| Two knights | bare king | 30,000 | 100.0% | 100% | 29,998 | 0 |
| Two knights | pawn | 8,403 | 99.2% | 40% | 20,023 | 12,354 |
| Rook | bishop | 26,122 | 95.0% | 88% | 27,352 | 3,367 |
| Rook | knight | 8,578 | 97.9% | 34% | 24,182 | 15,883 |
| Rook | pawn | 763 | 99.2% | 19% | 3,826 | 3,191 |
| Queen | pawn | 37 | 100.0% | 13% | 290 | 253 |

- **Not won** means a draw, or a win for the weaker side: 7 of the 763 held positions with rook against pawn.
- **Much is left out on purpose:** a rook against a knight further than two steps from its king is often a draw too, but 41% of such positions with the rook to move are won, and the search has to find out which.
- **What it gains:** nothing that shows in normal games, which seldom get there. From random endings one trade away, such as rook and pawn against knight and pawn, it scored +5.5 Elo (+0.6 to +10.4) over 1,270 games. Most of that came from two knights and a pawn against knight and pawn: 17 pairs of games better, 2 worse. Rook and bishop against bishop and pawn looked worse in two such matches, 24 pairs better and 40 worse, so that one was played alone: 35 better, 32 worse, which is level.
- **The neighbors are not covered:** a bishop or knight against pawns, and rook and minor piece against rook. An earlier change with broad factors for such endings lost its match (BC-088, section 7.1).
- **Endgame tables** (section 4.30) know all of this exactly. The rules are for playing without them.

**King and pawn against king** is exact (BC-088). `src/kpk.blood` works out all 196,608 positions, with the pawn on files a to d and the rest by mirroring, when the engine is compiled, and keeps one bit for each: 24 KB.

- **In the search,** such a draw scores 0 at once, like too little material.
- **In the evaluation,** a won one gets 300 centipawns more, which is less than the new queen adds, so that promoting still pays. A drawn one keeps 1/16, which matters only at the root. Both hold with a net too.
- **What it gains:** from random endings one trade away, such as knight and pawn against knight, +6.4 ± 3.3 Elo over 1,364 games: 35 pairs of games better and 10 worse. In normal games it only has to lose nothing.
- **Checked** against a second solution that plays every legal move, for every position and both colors.

---

## 5. Development Environment & Toolchain

Primary target is **native Windows 10/11 x86-64** (`x86_64-pc-windows-msvc`, experimental in Blood `0.x`):
- Prebuilt Windows archive: **`blood-0.0.28-windows-x86_64.zip`** (via `install.ps1` into `%LOCALAPPDATA%\Programs\Blood\bin`).
- **Native build prerequisites:**
  - Clang 16+ and `lld-link.exe`
  - Visual Studio C++ Build Tools (desktop C++ workload)
  - Windows 10 or 11 SDK
  - CPU: `x86-64-v3` (AVX2) default; set `BLOOD_CPU=generic` or `x86-64` on older CPUs
- **Release flags:** build every exe with `--opt 3 --lto full`, as the gate and CI do. This includes the ones for matches and data generation. Never compare two builds with different flags. A build takes about 15 to 20 s instead of a few (see section 7), so leave the flags out when speed does not matter. `BLOOD_CPU=native` and `--lto thin` showed no gain over this in brief trials (BC-167). On a Ryzen 5 3500 `native` gave about 3% in the search (section 4.24).
- **Fastest build:** `blood run scripts/build_fast.blood -- bloodchess.exe "C:\Program Files\LLVM\bin\llvm-profdata.exe"` adds profile-guided optimization, with a profile from a full LTO build. On Linux arm64 it was about 1.15 times as fast as the release flags, with the same node count (section 7), and on x86-64 Linux 1.14 times (section 4.24). It takes three times as long and needs Clang's profiling runtime. Brief trials on Windows, without such a profile, had shown no gain (BC-167), and the script has not been run there yet. Use it for the engine you play with, not in the gate.
- **Release build:** `blood run scripts/build_release.blood` builds from a clean checkout with the release flags, checks the program (`uci`, `perft 6` against 119,060,324 and `bench` against `bench.txt`) and fills `target/release` with it, its SHA-256 and the license files. It refuses uncommitted changes, another Blood version and a set `BLOOD_CPU`.
- **Reproducible:** on 2027-01-01 two fresh clones in different folders, each with an empty Blood cache, gave the same file byte for byte. This held on Linux (Clang 21.1.8, WSL) and on Windows 11 (Clang 21.1.8, MSVC 14.44), each on one PC. Expect another Clang, linker or C library to give another file.
- **CI:** `.github/workflows/verify.yml` runs the gate on x86-64 with Blood pinned to 0.0.28 by SHA-256, for each pull request and each merge. On Linux it includes the slow tests and the scripts. On Windows it runs `scripts/verify.ps1` without the slow tests, the shutdown test and a short fuzz test.
- **Fallback:** WSL2 Linux x86-64 if experimental Windows quirks block progress (WSL2 also supports `blood rewrite`).

### 5.1 Windows setup notes

Verified 2026-12-30 with `scripts/verify.ps1` (check, lint, test and build all exit `0`):

| Tool | Version |
|---|---|
| Blood | `0.0.27` (`#7bcb4607`), on the user `PATH`. Since 2027-01-01 `0.0.28` (`#905363dd`), which passes `scripts/verify.ps1 -Slow` with LLVM 20.1.8 |
| Clang / `lld-link` | 23.1.7, `C:\Program Files\LLVM\bin` (not on `PATH`; Blood finds it) |
| MSVC libraries | 14.44.35207, Visual Studio Build Tools 2022 (17.14) |
| Windows SDK | 10.0.26100.0 |
| CPU target | `BLOOD_CPU` unset, so Blood's `x86-64-v3` default |

- **`could not open 'msvcrt.lib'` / `'vcruntime.lib'`:** Clang did not find the MSVC libraries even though they were installed. A leftover `Microsoft Visual Studio\18\BuildTools` folder without `VC\Tools` sat beside the 2022 install; whether it is the cause is unconfirmed. Setting `VCToolsInstallDir` to the `VC\Tools\MSVC\<version>\` folder fixes it, and `scripts/verify.ps1` does that for its own process.
- **Entry name:** `src: "src"` makes `src/main.blood` the module `main`, so the entry is `main`. `bloodchess.main` fails with `expected exactly one build entry`.
- **Cache and locks:** no lock or permission errors in `%LOCALAPPDATA%\blood\cache` in a normal user shell, including with four `blood` commands running at once. Restricted shells were not tested.

### 5.2 Upgrading Blood

Blood promises no backward compatibility before 1.0, and new versions can come out days apart. We stay on 0.0.28 until a newer version has something we need: a fix, a feature or a clear speedup. An upgrade is a pull request of its own, with no other change in it.

**Before starting**

1. `blood update --check` shows whether there is a newer version. It installs nothing. Exit code 1 means yes.
2. Read `UPGRADE.md` and `api-diff.txt` of every version after ours, not only the newest. They are files of each [release](https://github.com/anomalyco/blood/releases).
3. On Windows there is only one installed Blood, so installing a new one changes it for every worktree. Finish or pause other work first. Going back means installing the old version again.
4. On the old version, note what `scripts/verify.ps1 -Slow` and `bloodchess.exe bench` print, and keep the exe as `old.exe`.

**On a branch**

5. Install the new version. On Windows, `blood update` only prints the steps to follow; `blood toolchain install` does not work there.
6. Migrate the code. `blood rewrite --to` does not run on Windows, so use WSL2 or Linux, on a clean Git tree. `package.blood` has no `toolchain:` line, so `--from` is required:
   ```sh
   blood rewrite --to X.Y.Z --from 0.0.28            # shows the changes
   blood rewrite --to X.Y.Z --from 0.0.28 --apply    # makes them
   ```
   If it stops at a bridge release, upgrade to that one first.
7. Change the version everywhere: `git grep -n "0\.0\.27"` lists the places. The ones that decide something are `$bloodVersion` in `scripts/verify.ps1`, `BLOOD` in `scripts/build_release.blood`, and `BLOOD_VERSION` with both checksums in `.github/workflows/verify.yml`. They are the `linux-x86_64` and `windows-x86_64` lines of the release's `SHA256SUMS.txt`. Leave notes about what was measured on an old version, unless you measure again. `docs/issues.md` is history.

**Before merging**

8. `scripts/verify.ps1 -Slow` passes. **Do not touch `bench.txt`:** a compiler must not change which moves the engine looks at. A different count is a compiler bug, or a bug of ours that the old compiler hid. Find out which before going on.
9. `python scripts/uci_fuzz.py` and `python scripts/shutdown_test.py` pass on the new exe.
10. The new exe is not slower: run `bench` with `old.exe` and the new exe in turn, several times on an idle PC, and compare the nodes per second.
11. CI passes, which covers Linux.
12. Go through the workarounds in section 4.3, section 5.1 and `AGENTS.md`, and remove those the new version makes unnecessary.

If a step fails and you cannot find or fix the cause, close the pull request, write down why here, and stay on the old version.

| Version | Tried | Result |
|---|---|---|
| 0.0.27 | 2026-12-30 | In use until 2027-01-01 |
| 0.0.28 | 2027-01-01 | In use (#332). No code had to change: it removes only the OpenSSL packages, which we do not use. On Windows (LLVM 20.1.8) it builds the same `bloodchess.exe` as 0.0.27, byte for byte, so the speed is the same too |

---

## 6. Phased Roadmap

See [`docs/issues.md`](issues.md) for the full engineering backlog, including the overlap/consolidation audit matrix, Stockfish/Torch and top-engine specialty additions, missed-gap hardening items, dependencies, Blood `v0.0.27` pitfalls, acceptance criteria, and classic bug watchlist.

- [x] **Milestone 0 — Setup & Skeleton**
  - Rename `Faltiy/Chess_Engine` → `Faltiy/bloodchess`.
  - Install Blood `v0.0.27` + LLVM/Clang/lld-link + MSVC Build Tools / Windows SDK.
  - Verify `blood --version`, `blood test`, `blood check`, `blood build`.
- [x] **Milestone 1 — Board, FEN & Move Generator**
  - `types.blood`, `attacks.blood`, `zobrist.blood`, `board.blood`, `movegen.blood`.
  - Pass full `perft` suite (`startpos`, Kiwipete, Pos 3–6).
  - Verify Zobrist consistency and zero heap allocations via `@budget`.
  - Record baseline `perft` NPS.
- [ ] **Milestone 2 — Basic Playable Engine & UCI**
  - [x] `uci.blood` + `eval.blood` (material + PST) + basic Alpha-Beta + Quiescence search.
  - [x] Mocked UCI tests via Blood effects.
  - [x] Play first complete games in a UCI client. Complete games were played in FastChess on Linux and on Windows (section 7.6), and two in `cutechess-cli` on Windows (#317). The 80 games on Windows had no losses on time. On Linux there were two at 1+0.01, on an overloaded PC.
- [ ] **Milestone 3 — Search & Strength Upgrades**
  - [x] Transposition Table (Zobrist-keyed, `mul_hi` indexing).
  - [x] Move ordering (TT move, MVV-LVA, killers, history heuristic).
  - [x] Iterative deepening, aspiration windows, PVS, Null Move Pruning, LMR, check extensions.
  - [x] Time management + `stop` handling.
  - [x] Tapered PeSTO-style evaluation.
  - [x] Measure changes via SPRT self-play against the previous version.
  - [ ] The other issues of this milestone that are still open on GitHub.
- [ ] **Milestone 4 — Polish & Stretch Goals**
  - [x] Document the architecture (section 3), the work with Blood (section 4.28), and the speed and strength measured (section 7).
  - [x] Script that builds and checks a release (section 5).
  - [ ] Tag and publish a release. Open: #62, and the decision is Faltiy's.
  - [x] Opening book (section 4.7), pondering and `MultiPV` (section 4.22).
  - Stretch ideas, not started on `main`: Lazy SMP (Blood structured concurrency) or native `pkg/ui` board viewer.
  - [x] WebAssembly build with a board in the browser (section 4.20).

---

## 7. Benchmark & Progress Log

Record one row per measured change, on an idle machine, with the exact build flags. NPS is nodes per second. Write "not measured" in a cell without a number, and "does not apply" under SPRT Elo when the engine plays the same moves, so that a match has nothing to show.

| Milestone | Date | Commit | Build flags | CPU | `startpos` perft(6) NPS | Kiwipete perft(5) NPS | Search NPS | SPRT Elo | Notes |
|---|---|---|---|---|---|---|---|---|---|
| M1 move generator | 2026-12-30 | BC-026 | `blood test --release` (-O3) | Ryzen 5 5600X, 1 thread | 22.9 M | 19.5 M | does not apply, no search yet | does not apply | Pseudo-legal moves, each played and undone; no bulk counting. Median of 3; other programs were running. |
| Legal generation | 2026-12-30 | BC-070 | `blood build` | Ryzen 5 5600X, 1 thread | not measured | not measured | not measured | not measured | Only legal moves are generated, from the checkers and pinned pieces. Against a build of the commit before, alternating runs, best of 9: 1.35x as fast on `startpos` perft(5), 1.30x on Kiwipete perft(4), 1.47x on position 6 perft(4). Other programs were running, so only the ratios mean anything. |
| Honest `bench` time | 2026-12-31 | BC-166 | `blood build` | Ryzen 5 5600X, 1 thread | not measured | not measured | 2.40 M | does not apply | Same engine, new clock: `bench` no longer times the creation of its 24 tables. Best of 12 alternating runs, old against new: 0.68 M and 1.65 M at depth 5, 2.13 M and 2.40 M at depth 9, which is now the default. Other programs were running. Do not compare with numbers from before. |
| Full link-time optimization | 2026-12-31 | BC-167 | `--opt 3 --lto full` | Ryzen 5 5600X, 1 thread | not measured | not measured | 3.14 M | does not apply | Against `blood build` of the same commit, `bench` at depth 9, 20 alternating runs: 1.38x as fast by CPU cycles (median, from 1.19 to 1.58) and 1.45x by wall time (1.18 to 1.86). Best runs: 299 ms against 433 ms. With the CPU full, the cycles said 1.39x. Same node count at depths 5 and 9. Once the computer had warmed up, a build took 14 to 21 s instead of 3 to 5 s. Other programs used about half the CPU; the next row has the gain on an idle machine. |
| Full link-time optimization, idle | 2027-01-02 | BC-167, `e19b4be` | `--opt 3 --lto full` | Intel(R) Xeon(R) Processor @ 2.10GHz, cloud machine, 1 thread | not measured | not measured | 3.16 M | does not apply | Against `blood build` of the same commit, with `scripts/speed.py`, two runs each; other programs used 0 to 3% of the other cores. By CPU cost at depth 12: 1.650x (1.611 to 1.695) and 1.643x (1.630 to 1.711). At depth 9, where startup is a larger part: 1.478x (1.445 to 1.498) and 1.488x (1.464 to 1.502). NPS is the median at depth 12, from 1.86 M. Same node counts at depths 5, 9 and 12. A build with an empty cache took 21.8 s instead of 3.6 s (median of 3). |
| Evaluation sums kept in `Board` | 2027-01-01 | BC-168 | `--opt 3 --lto full` | Intel(R) Xeon(R) Processor @ 2.10GHz, cloud machine, 1 thread | not measured | not measured | 3.73 M | does not apply | Same node counts at depths 5 and 9. Each step against the one before, with `scripts/speed.py`, by CPU cost. Material, piece squares and phase updated by `put` and `take`: 1.059x (1.049 to 1.081). Passed pawns found once, not twice: 1.017x (1.004 to 1.025) at depth 13, after 1.014x (1.004 to 1.026) at depth 9 and 1.006x (1.000 to 1.014) at depth 11. Both together: 1.076x (1.055 to 1.144), from 3.32 M. Rejected: finding the files with pawns once for rooks and isolated pawns, 1.005x (0.985 to 1.017) and 0.994x (0.984 to 1.003). A build against its own copy: 1.003x (0.997 to 1.005). Not measured on Windows. |
| Cheaper legality tests, rejected | 2027-01-01 | BC-169 | `--opt 3 --lto full` | Intel(R) Xeon(R) Processor @ 2.10GHz, cloud machine, 1 thread | not measured | not measured | not measured | does not apply | No gain, so no code was kept. Same node counts at depths 5 and 9. By CPU cost at depths 9, 11 and 13: stopping at the first attacker of a square the king may step to, 1.000x (0.991 to 1.011), 0.998x (0.995 to 1.011) and 0.982x (0.966 to 1.004). On top of that, testing captures in quiescence search with `movegen.is_legal` before playing them, with the king's threats worked out at the first one worth trying: 0.988x (0.985 to 0.999), 0.997x (0.979 to 1.004) and 0.990x (0.968 to 1.058). First removing all squares guarded by pawns and the enemy king at once, with the first change, against the old engine: 0.992x (0.987 to 1.000) at depth 11 and 0.990x (0.972 to 1.028) at depth 13. The old engine against its own copy: 1.004x (0.994 to 1.007). Not measured on Windows. |
| Less work per position | 2026-12-31 | BC-168 to BC-170 | `--opt 3 --lto full` | Arm Cortex-A78 (cloud), 1 thread | not measured | not measured | 6.46 M at depth 13 | does not apply | Against main (`ec557f8`), same node counts at depths 9 and 13, by CPU cost: 1.168x (1.166 to 1.172) at depth 13, where main reaches 5.53 M, and 1.128x (1.125 to 1.134) at depth 9. Single steps at depth 9, measured before the last merge: moving a piece in one step, not undoing hash and sums, and skipping pawns with nothing to take; move rating and picking without looking up the list each time 1.041x (1.039 to 1.043); exchanges that stop once their outcome is certain 1.013x (1.011 to 1.016); check asked about once per move, and captures tested without playing them 1.011x (1.010 to 1.016); evaluations of recent positions kept 1.012x (1.009 to 1.015), and 1.035x (1.032 to 1.039) at depth 12. Tried and rejected: reading the transposition table earlier 1.001x, a two-pass maximum for picking moves 0.996x, stopping at the first attacker in king steps 0.996x, one multiplication per piece type in mobility 0.954x. Not measured on x86-64. |
| Profile-guided build | 2026-12-31 | BC-058 | `scripts/build_fast.blood` | Arm Cortex-A78 (cloud), 1 thread | not measured | not measured | 7.39 M at depth 13 | does not apply | The same engine against main (`ec557f8`) with release flags: 1.349x (1.344 to 1.354) at depth 13, 1.267x (1.255 to 1.274) at depth 9. Same node counts. Not tried on Windows. |
| Check and rare draws asked once | 2027-01-01 | BC-170 | `--opt 3 --lto full` | Intel(R) Xeon(R) Processor, cloud machine, 1 thread | not measured | not measured | 4.08 M | does not apply | Same node counts at depths 5 and 9. NPS is the median at depth 12, from 4.01 M. By CPU cost, with `scripts/speed.py`. Testing for check once after each move and passing the answer down: 1.012x (1.009 to 1.025) at depth 12 and 1.034x (1.019 to 1.043) at depth 14. Testing for rare draws only without pawns or with a lone king, on top of that: a very small gain, 1.001x (0.997 to 1.003), 1.004x (0.996 to 1.013), 1.003x (1.001 to 1.014) and 1.012x (1.004 to 1.021) at depths 11 to 14. Both together: 1.015x (1.009 to 1.019) at depth 12 and 1.037x (1.031 to 1.042) at depth 14. Not tried: telling `movegen.legal` too, because it finds the checkers in the same pass as the pinned pieces. A build against its own copy: 1.000x (0.995 to 1.002). Not measured on Windows. |
| King threats kept with the position | 2027-01-01 | BC-069 | `--opt 3 --lto full` | Ryzen 5 5600X, 1 thread | not measured | not measured | not measured | does not apply | No measurable gain; kept because it is simpler for the search and because pruning by check (#84) can build on it. Same node counts at depths 9 and 11. By CPU cost at depth 11, all engines run in turn in a shuffled order, 45 to 50 rounds. The version kept, threats to the side to move worked out by every move: 1.009x (1.002 to 1.019) as a prototype and 1.011x (0.991 to 1.036) as finished. Again after merging the staged move picker (#74), against that main: 1.025x (0.999 to 1.044) in 60 rounds, and after merging the inlined board helpers (BC-058), with `scripts/speed.py`, 1.005x (0.988 to 1.015). The old engine against its own copy beside these four: 1.003x (0.995 to 1.016), 1.003x (0.982 to 1.021), 1.010x (0.992 to 1.021) and 0.992x (0.976 to 1.011). Rejected: both kings on every move, 1.002x (0.995 to 1.011), with perft(4) on Kiwipete about 40% slower; both kings, but only when first needed, 0.969x (0.956 to 0.982); the side to move, only when first needed, 0.990x (0.980 to 1.009); also keeping the squares that check the enemy king, 0.971x (0.950 to 0.993) against the same engine without them. Perft(4) on Kiwipete is about 15% slower in the version kept, because its last moves pay for threats that nobody reads. Other programs were running. |
| Net evaluations kept | 2027-01-01 | BC-079 | `--opt 3 --lto full` | Intel(R) Xeon(R) Processor, cloud machine, 1 thread | not measured | not measured | not measured | does not apply | The small table of `src/evals.blood` now also keeps what a net said. Same node counts. By CPU cost, with made-up nets on four positions, median of 15 alternating runs and the full range: 1.105x (1.087 to 1.169) at width 512, to depth 15, and 1.033x (0.964 to 1.124) at width 128, to depth 16, so the gain at 128 is not certain. A build against itself: 0.989x (0.957 to 1.115). Random weights give other searches than a trained net, so measure again with one. BC-079 asked for the evaluation in the transposition table instead. That would not reach quiescence search, which does not use that table (BC-125), and its entries have no room left. Not measured on Windows. |
| Board helpers inlined | 2027-01-01 | BC-058 | `--opt 3 --lto full` | AMD Ryzen 5 3500 (WSL2), 1 thread | not measured | not measured | 3.00 M | does not apply | Against main (`d218dcd`), same node counts. NPS is the median at depth 12, from 2.91 M, on a busy PC. By CPU cost: 1.029x (1.015 to 1.051) in the search. By cycles, perft 1.288x (1.273 to 1.293). See section 4.24. |
| State of `main` | 2027-01-01 | `7dac46b` | `--opt 3 --lto full` | AMD Ryzen 5 3500 (WSL2), 1 thread | 26.4 M | 25.7 M | 2.45 M | does not apply | Not a change, only where `main` stands. Legal moves, each played and undone; no bulk counting. Medians of 7 runs; the search is `bench 12`. The commit before BC-069 was merged (`d782ae4`), run in turn with it, had 39.3 M, 39.4 M and 2.45 M: since every move finds the king threats, perft takes about 1.5 times as long, more than the 15% noted for BC-069, and the search is as fast as before. Matches were running (load 8 to 10 on 6 cores), so an idle PC should be faster. Do not compare with rows from another CPU. |
| Branchless move picking | 2027-01-01 | BC-192 | `--opt 3 --lto full` | AMD Ryzen 5 3500 6-Core Processor, 1 thread | not measured | not measured | not measured | does not apply | Same node counts at depths 9 and 12. By CPU cost at depth 12, in two runs on a busy PC: 1.013x (1.006 to 1.016) and 1.011x (1.006 to 1.013). Four other ideas were not kept: section 4.24. |
| Repetitions kept with the position, rejected | 2027-01-02 | BC-069 | `--opt 3 --lto full` | Intel(R) Xeon(R) Processor @ 2.10GHz, cloud machine, 1 thread | not measured | not measured | 3.08 M | does not apply | No gain, so no code was kept. Same node counts. NPS is the median of `main` (`e19b4be`) at depth 13. By CPU cost, in two runs each, at depth 13 and then after 80 quiet moves of a game, where the search looks back further than in `bench`. Every move working out how far back the position last stood, and keeping it in `Board` and `UndoInfo`: 0.989x (0.953 to 1.045) and 1.012x (0.986 to 1.037), then 1.050x (0.986 to 1.074) and 1.013x (0.996 to 1.033). The search asks only once per position, so this moves the work and saves none: `bench 9` runs 0.3% more instructions. Looking back as now, but through an array of hashes alone: 1.015x (1.000 to 1.042) and 1.009x (0.996 to 1.027), then 1.009x (0.985 to 1.079) and 1.000x (0.978 to 1.025). The old engine against its own copy: 0.999x (0.978 to 1.004) and 0.987x (0.975 to 1.024), then 0.995x (0.983 to 1.101) and 1.007x (0.976 to 1.049). **Do not judge a change to `Board` by perft:** two unused bytes before `hash`, which move the fields after it by 8 bytes, make perft(4) on Kiwipete 1.31x as fast here (median of 25), but the search only 1.005x (0.995 to 1.020). Why was not found. Not measured on Windows. |

### 7.1 Match Log

One row per tested change, rejected ones included. All matches use `scripts/match.py` with `--elo0 0 --elo1 10`, a 5% error rate each way and 16 MB of hash. The margin is 95%. Tests that stop early overstate the gain somewhat, so read Elo as a rough size.

| Date | Change | Against | Limit | Games | + = − | Elo | Result | Notes |
|---|---|---|---|---|---|---|---|---|
| 2026-12-30 | Tapered PeSTO tables (BC-054) | One middlegame table | 10,000 nodes | 206 | 136 / 17 / 53 | +148 ± 50 | Accepted | Seed 1. About 16% fewer nodes per second (2.60 M against 3.11 M, median of 12 alternating runs, other programs running), which a node limit does not count. |
| 2026-12-30 | 10 centipawns for the side to move (BC-054) | Tapered tables without it | 3,000 nodes | 856 | 425 / 104 / 327 | +40 ± 22 | Accepted | Seed 2. |
| 2026-12-30 | Killers, countermoves and history (BC-043) | Captures first, quiet moves as generated | 10,000 nodes | 140 | 89 / 18 / 33 | +147 ± 50 | Accepted | Default seed. About 5% fewer nodes per second in fixed-depth runs on a busy computer, which a node limit does not count. |
| 2026-12-30 | Mobility of knights, bishops, rooks and queens (BC-055) | Tapered tables and tempo | 5,000 nodes, 6,100 for the old build | 3,856 | 1603 / 621 / 1632 | -3 ± 10 | Rejected | Seed 3. Safe squares above a usual number, with the linear weights of Fruit 2.1. It needs about 22% more CPU time per node (median of 16 alternating runs from 0.93 to 1.68 times, other programs running), so the old build got 22% more nodes. The code is on branch `bc-055-mobility`. |
| 2026-12-31 | The same mobility, limited to ±100 and skipped when it cannot matter (BC-055) | Tapered tables and tempo | 5,000 nodes each | 936 | 448 / 135 / 353 | +35 ± 20 | Accepted | Seed 4. CPU time per node is 0.98 times the old build's (median of 16 alternating runs from 0.90 to 1.33, other programs running), so no extra nodes were given. |
| 2026-12-31 | Capture evaluation: skip losing captures in quiescence search, try them last elsewhere (BC-044) | The search with legal moves only | 10,000 nodes | 224 | 130 / 36 / 58 | +116 ± 41 | Accepted | Default seed. About 20% fewer nodes per second on a busy computer, which a node limit does not count, but 33% fewer nodes to the same depth. |
| 2026-12-31 | Only the second half of that: losing captures last | Skipping them in quiescence search alone | 10,000 nodes | 444 | 187 / 81 / 176 | +9 ± 24 | Undecided | Default seed. Stopped after 3.5 minutes. Kept, since it does no harm. |
| 2026-12-31 | Both halves again, allowing for speed | The search with legal moves only | 10,000 nodes, 12,500 for the old build | 654 | 313 / 113 / 228 | +45 ± 23 | Accepted | Default seed. |
| 2026-12-31 | Passed pawns, by rank and halved when blocked (BC-055) | Mobility, move ordering and capture evaluation | 5,000 nodes, 5,250 for the old build | 1,614 | 711 / 282 / 621 | +19 ± 14 | Accepted | Seed 5. About 5% more CPU time per node (median of 16 alternating runs from 0.86 to 1.25 times, other programs running). |
| 2026-12-31 | Shrinking the score evenly to half as the 50-move clock goes from 0 to 100 (BC-085) | The same build without it (BC-156) | 5,000 nodes each | 2,640 | 1042 / 528 / 1070 | -4 ± 11 | Rejected | Seed 5. 211 games ended by the 50-move rule. The code is on branch `bc-085-damping`. |
| 2026-12-31 | Principal variation search, first version (BC-046) | Full windows for every move | 10,000 nodes | 934 | 353 / 173 / 408 | -20 ± 18 | Rejected | Default seed. When the search was stopped while re-searching a root move that had just beaten the best one, it forgot that move. Fixed-depth tests cannot show this. |
| 2026-12-31 | The same, but such a move is played (BC-046) | Full windows for every move | 10,000 nodes | 1,202 | 538 / 212 / 452 | +25 ± 16 | Accepted | Default seed. Same scores at fixed depth, with 6% fewer nodes at depth 5 and 28% fewer at depth 8. No loss of speed seen: 1.05 times the nodes per second (median of 16 alternating runs from 0.82 to 1.31, other programs running). |
| 2026-12-31 | A penalty for isolated pawns: 8 centipawns in the middlegame, 12 in the endgame (BC-055) | Passed pawns | 5,000 nodes each | 2,626 | 1126 / 486 / 1014 | +15 ± 11 | Accepted | Seed 6. CPU time per node is the same (median of 16 alternating runs from 0.86 to 1.25 times, other programs running). |
| 2026-12-31 | A penalty for doubled pawns: 8 centipawns in the middlegame, 18 in the endgame (BC-055) | Isolated pawns | 5,000 nodes, 5,250 for the old build | 1,908 | 747 / 374 / 787 | -7 ± 13 | Rejected | Seed 7. For each pawn beyond the first on a file, whether or not it is isolated. About 5% more CPU time per node (median of 16 alternating runs from 0.81 to 1.33 times, other programs running). The code is on branch `bc-055-doubled-pawns`. |
| 2026-12-31 | Stop once a forced mate is certain (BC-128) | Principal variation search | 10,000 nodes | 100 | 44 / 12 / 44 | 0 | No difference | Default seed, stopped after a minute. A check that wins are still converted, not a search for Elo: with a node limit, the time saved does not count. |
| 2026-12-31 | Draws with the wrong bishop, part of BC-088 | The same build without it | 5,000 nodes each | 100 | 43 / 14 / 43 | 0 | No difference | Seed 88. Every pair of games ended level, because the ending hardly ever comes up. Kept because it is exact: six drawn positions from [Stockfish #6481](https://github.com/official-stockfish/Stockfish/issues/6481) all score 0, three of which were off by 5.9 to 7.7 pawns. CPU time per node is the same (median of 10 runs 1.03, from 0.83 to 1.26, other programs running). |
| 2026-12-31 | Rooks on open and half-open files (BC-055) | Isolated pawns and principal variation search | 5,000 nodes each | 1,034 | 465 / 184 / 385 | +27 ± 17 | Accepted | Seed 8. No slower per node (median of 16 alternating runs 0.92, from 0.78 to 1.32 times, other programs running). |
| 2026-12-31 | Reverse futility pruning, first version (BC-049) | Null move pruning | 10,000 nodes each | 382 | 192 / 74 / 116 | +70 ± 30 | Accepted | Seed 48. This row and the next two were played before the evaluation gained isolated pawns and rook files, with null move reducing one ply more. |
| 2026-12-31 | Late move reductions (BC-051) | Reverse futility pruning | 10,000 nodes each | 422 | 210 / 88 / 124 | +72 ± 31 | Accepted | Seed 48. |
| 2026-12-31 | Futility and late move pruning, first version (BC-050) | Late move reductions | 10,000 nodes each | 142 | 81 / 33 / 28 | +136 ± 47 | Accepted | Seed 48. Skipped moves were still played and undone to see if they check, and a node cost 1.84 times main's CPU time. |
| 2026-12-31 | Null move pruning (BC-048) | The same build without it | 10,000 nodes each | 750 | 282 / 185 / 283 | 0 ± 21 | Undecided | Seed 77, stopped by a restart. |
| 2026-12-31 | Null move pruning again, searching deeper (BC-048) | The same build without it | 40,000 nodes each | 652 | 256 / 191 / 205 | +27 ± 22 | Undecided | Seed 13, stopped after 9 minutes. Kept: it seems to pay off with depth, and real games search far more nodes. |
| 2026-12-31 | All four together, dropping skipped moves in one go but keeping checks (BC-048 to BC-051) | main (`ce60db4`) | 10,000 nodes, 14,900 for the old build | 100 | 81 / 10 / 9 | +315 ± 96 | Accepted | Seed 11. A node costs 1.49 times the CPU time (median of 14 runs from 1.30 to 1.62, other programs running). At 5,000 nodes the median depth on 180 random positions rises from 3 to 5. Dropping the checks as well was quicker, but missed Morphy's mate in two. |
| 2026-12-31 | Delta pruning: quiescence search skips captures that would stay 200 centipawns short of alpha (BC-129) | The same build without it (`6beac7f`, before null move and late move reductions) | 10,000 nodes, 10,400 for the old build | 2,852 | 1195 / 448 / 1209 | -2 ± 9 | Rejected | Seed 2. Off in check, for promotions, and when the opponent has fewer than two pieces besides pawns. 6% fewer nodes at bench depth 5, but about 4% more CPU time per node (median of 16 alternating runs from 0.83 to 1.12 times, other programs running). Losing captures were already skipped, which may be why so little was left to gain. The code is on branch `bc-129-delta-pruning`. |
| 2026-12-31 | Check extensions: a position in check is searched one ply deeper (BC-047) | The same build without it (`8e7d8df`, which searches like `157b1b9`) | 5,000 nodes each | 1,420 | 569 / 377 / 474 | +23 ± 16 | Accepted | Seed 911. An earlier 86 games at 10,000 nodes gave +41 ± 63. A node costs no more: 0.97 times the CPU time (median of 12 alternating runs from 0.92 to 1.02, other programs running). |
| 2026-12-31 | Aspiration windows: from depth 5 on, look first within 25 centipawns of the last score (BC-045) | The same build without them (`b712bd4`) | 40,000 nodes each | 546 | 220 / 167 / 159 | +39 ± 24 | Accepted | Seed 45, with `--elo0 -10 --elo1 0`: a test that nothing is lost, not that 10 Elo are gained. A node costs the same CPU time (median of 14 alternating runs 1.00, from 0.85 to 1.10, other programs running). On 96 self-play positions it needs 0.99 times the nodes to depth 8 (95% 0.92 to 1.07) and 0.91 times to depth 11 (0.83 to 1.00), so expect less at low node counts. |
| 2026-12-31 | Pawn cover: 12 centipawns in the middlegame for each file at or beside the king without a pawn of its own, twice that if the enemy has none there either (BC-107) | `157b1b9`, before check extensions | 5,000 nodes, 5,070 for the old build | 5,030 | 1939 / 1149 / 1942 | 0 ± 8 | Rejected | Seed 107. |
| 2026-12-31 | King attackers: squares around the enemy king reached by at least two pieces, a queen on the board, weights 2, 2, 3 and 5, sum squared over 8, at most 150 (BC-107) | `157b1b9`, before check extensions | 5,000 nodes, 5,130 for the old build | 5,102 | 2005 / 1169 / 1928 | +5 ± 8 | Undecided | Seed 108, stopped after 18 minutes. Not added. A first version that did not need a queen, over 6 instead of 8 and at most 300, had +1 ± 16 after 1,350 games. |
| 2026-12-31 | Rooks behind passed pawns of either color, 5 centipawns in the middlegame and 20 in the endgame (BC-055) | `157b1b9`, before check extensions | 5,000 nodes each | 5,130 | 1991 / 1243 / 1896 | +6 ± 7 | Undecided | Seed 110, stopped after 18 minutes. Not added. |
| 2026-12-31 | Distance of both kings to passed pawns, in the endgame (BC-055) | `157b1b9`, before check extensions | 5,000 nodes, 5,110 for the old build | 5,018 | 1957 / 1207 / 1854 | +7 ± 8 | Undecided | Seed 109, stopped after 18 minutes. |
| 2026-12-31 | The same king distance term (BC-055) | Check extensions (`b712bd4`) | 5,000 nodes, 5,040 for the old build | 3,012 | 1164 / 790 / 1058 | +12 ± 10 | Accepted | Seed 211. About 1% more CPU time per node (median of 14 alternating runs from 0.89 to 1.18 times, other programs running). |
| 2026-12-31 | Adapting the time per move to how settled the choice is, on branch `bc-056-time-management` (BC-056) | The same build without it (`b712bd4`) | 3+0.03 | 300 | 78 / 129 / 93 | -17 ± 29 | Undecided | On top of the full share below, without its limit of a quarter, 300 games gave +26 ± 28, against +48 ± 28 for the full share alone. Not added. |
| 2026-12-31 | Starting new depths until the whole share of the clock is used, not half of it, and never more than a quarter of the clock for one move (BC-056) | The same build without it (`f70146e`) | 3+0.03 | 800 | 287 / 295 / 218 | +30 ± 18 | Accepted | Checked every 100 games. Openings that Stockfish scores within 60 centipawns. The computer was busy, so the engines ran at raised priority and got 94% of a core while thinking. Lost 7 games on time, main none: in each, the last move had at most 31 ms of processor time but took 0.15 to 0.8 s. |
| 2026-12-31 | The same, with a longer clock (BC-056) | The same build without it (`f70146e`) | 10+0.1 | 120 | 39 / 56 / 25 | +41 ± 47 | Undecided | A check for losses on time, not a search for Elo: there were none, and the clock never fell below 0.31 s. |
| 2026-12-31 | None: a check for losses on time at 1+0.01 (BC-056) | Itself (`5c60359`) | 1+0.01 | 200 | 54 / 75 / 71 | see notes | No losses on time | Seed 56, default `Move Overhead`. 28,881 moves by both sides, and the least time left after one was 63 ms, by the match script's clock. With less than 500 ms left, no move took more than 64 ms. Ryzen 5 5600X, 5 games at once counting the next row, no other heavy programs. Both sides are the same build, so the score is chance. |
| 2026-12-31 | The same at 10+0.1 (BC-056) | Itself (`5c60359`) | 10+0.1 | 60 | 13 / 33 / 14 | see notes | No losses on time | Seed 57. 9,523 moves, and the least time left was 328 ms. With less than 500 ms left, no move took more than 118 ms. |
| 2026-12-31 | Single ideas for more depth at 5,000 nodes, each tried alone (BC-144) | `0aa64a2` (BC-150) | 5,000 nodes each | 1,506 to 1,752 each | not noted | see notes | Mixed | Seeds 145 to 147. Stronger late move reductions, `1 + ln(d) ln(n) / 1.75`: +17 ± 14. Only captures in check once one way out holds: +8 ± 14. Still stronger reductions: +7 ± 13. One ply less without a table move: +4 ± 14. Check extensions only near the leaves: +1 ± 13. Losing captures skipped near the leaves: +1 ± 14. Only recaptures after 4 plies of quiescence search: -1 ± 14. Razoring: -1 ± 13. All undecided. |
| 2026-12-31 | Deeper but weaker (BC-144) | `0aa64a2` (BC-150) | 5,000 nodes each | 558 to 1,494 each | not noted | see notes | Rejected | Seeds 146 to 148. No check extensions: -27 ± 20. Smaller margins when the position is improving, as first tried for BC-053: -37 ± 24. Reverse futility at 55 centipawns a ply: -11 ± 15. Only recaptures after 2 plies: -16 ± 17. Reducing into quiescence search: -15 ± 16. Piece-square gains, pawn attacks and continuation history in move ordering: -37 ± 24, and no deeper. |
| 2026-12-31 | The harmless ideas together, first version (BC-144) | `0aa64a2` (BC-150) | 5,000 nodes each | 1,024 | 397 / 311 / 316 | +28 ± 17 | Accepted | Seed 151, a fresh match after picking the best of four stacks. At 40,000 nodes (seed 152, 598 games): +38 ± 21. It hid quick mates, among them Morphy's mate in two, so it was changed once more. |
| 2026-12-31 | The same, but no razoring when there is a quiet check, and root moves keep half their depth (BC-144) | `0aa64a2` (BC-150) | 5,000 nodes each | 448 | 203 / 121 / 124 | +62 ± 28 | Accepted | Seed 161. CPU time per node is the same (median of 14 alternating runs 1.00, from 0.78 to 1.36, other programs running). Median depth 7 instead of 5. Of 28 known mates it finds 23 within 2,000 nodes and 27 within 10,000; before, 26 and 28. |
| 2026-12-31 | The same, with longer searches (BC-144) | `0aa64a2` (BC-150) | 40,000 nodes each | 1,266 | 463 / 422 / 381 | +23 ± 15 | Accepted | Seed 162. |
| 2026-12-31 | Quiescence search reads and writes the transposition table (BC-125) | The same build without it (`f70146e`) | 10,000 nodes, 10,800 for the old build | 4,950 | 1764 / 1519 / 1667 | +7 ± 8 | Undecided | Seed 125. Paused near the end, and the script then exited without a verdict. |
| 2026-12-31 | The same, with longer searches (BC-125) | The same build without it (`f70146e`) | 40,000 nodes, 43,200 for the old build | 1,406 | 518 / 459 / 429 | +22 ± 15 | Accepted | Seed 126. Played before BC-144 changed quiescence search. |
| 2026-12-31 | The same on top of BC-144, not storing results where only taking back was tried (BC-125) | The same build without it (`3756bc9`) | 40,000 nodes, 43,600 for the old build | 2,206 | 747 / 777 / 682 | +10 ± 11 | Undecided | Seed 127, stopped after 20 minutes. At 40,000 nodes a move it needs 1.09 times the CPU time (median of 10 alternating runs from 1.04 to 1.41, other programs running). Median depth with 5,000 nodes: 7 on random positions, as before, and 7 instead of 6 on positions from games. |
| 2026-12-31 | The same on a faster evaluation (BC-168), tested by the rules of section 4.10 (BC-125) | The same build without it (`428653d`) | 10,000 nodes, 11,000 for the old build | 1,544 | 519 / 461 / 564 | -10 ± 14 | Rejected | Seed 128. It needs 1.10 times the CPU time at the same number of nodes (median of 10 alternating runs from 1.06 to 1.28, other programs running). Merged before this match ended, then taken out again. The code is on branch `bc-125-qsearch-table`. |
| 2026-12-31 | The same, with longer searches (BC-125) | The same build without it (`428653d`) | 40,000 nodes, 44,000 for the old build | 2,442 | 776 / 831 / 835 | -8 ± 11 | Undecided | Seed 129, with `--elo0 -10 --elo1 0`, a test that nothing is lost. Stopped after 20 minutes. CPU time 1.10 times (from 1.08 to 1.14). |
| 2026-12-31 | Skipping moves that lose more than 60 centipawns per ply of depth, or 100 for captures, up to depth 6, unless they give check (BC-084) | The same build without it (`3756bc9`) | 10,000 nodes, 10,600 for the old build | 3,398 | 1224 / 1064 / 1110 | +12 ± 9 | Accepted | Seed 84. The CPU time per node is about 1.06 times the old build's. These matches ran in WSL on a Ryzen 5 3500, mostly two at a time. |
| 2026-12-31 | Ordering captures by how they did before, as well as by victim and attacker (BC-082) | Skipping moves that lose material | 10,000 nodes, 10,300 for the old build | 804 | 328 / 227 / 249 | +34 ± 20 | Accepted | Seed 821. The CPU time per node is the same (median of 8 alternating runs 1.00, from 0.82 to 1.27). |
| 2026-12-31 | Both together, on top of BC-125 | The same build without them (`2f27faf`) | 10,000 nodes, 10,600 for the old build | 456 | 192 / 146 / 118 | +57 ± 26 | Accepted | Seed 8482. The CPU time per node is 1.04 times the old build's (median of 8 alternating runs from 1.01 to 1.18). |
| 2026-12-31 | BC-084 and BC-082 together, with longer searches | The same build without them (`2f27faf`) | 40,000 nodes, 42,400 for the old build | 262 | 112 / 92 / 58 | +73 ± 33 | Accepted | Seed 8484. Tested for no loss, with limits of -10 and 0. |
| 2026-12-31 | Skipping more quiet moves and reducing late moves by one ply more where the static value is no better than two plies ago (BC-053) | The same build without it (`3756bc9`) | 10,000 nodes, 10,300 for the old build | 640 | 194 / 197 / 249 | -30 ± 21 | Rejected | Seed 53. Without an exception for positions in check it also missed Morphy's mate in two. |
| 2026-12-31 | Singular extensions from depth 7, with a margin of 2 centipawns per ply (BC-080) | The same build without it (`3756bc9`) | 40,000 nodes each | 816 | 243 / 274 / 299 | -24 ± 19 | Rejected | Seed 80. The search without the hinted move went without futility and late move pruning, so `bench` needed 52% more nodes. |
| 2026-12-31 | The same from depth 8, with 4 centipawns per ply and that pruning back (BC-080) | The same build without it (`3756bc9`) | 40,000 nodes each | 850 | 265 / 318 / 267 | -1 ± 18 | Undecided | Seed 801, stopped to free the computer. Not added. |
| 2026-12-31 | Reducing late moves by one ply more after more than 3 cutoffs one ply on (BC-087) | The same build without it (`3756bc9`) | 10,000 nodes each | 962 | 312 / 283 / 367 | -20 ± 18 | Rejected | Seed 87. |
| 2026-12-31 | Continuation history: quiet moves rated by what the last two moves were (BC-082) | `4d35c6e` with a first version of BC-125 | 10,000 nodes, 10,700 for the old build | 638 | 193 / 196 / 249 | -31 ± 22 | Rejected | Seed 82. Played before BC-144. |
| 2026-12-31 | Correction history for pawns and for each side's pieces, at most 128 centipawns (BC-083) | `4d35c6e` with a first version of BC-125 | 10,000 nodes, 11,100 for the old build | 1,134 | 362 / 361 / 411 | -15 ± 16 | Rejected | Seed 83. Played before BC-144. |
| 2026-12-31 | ProbCut: trying captures that reach well above beta with a shallow search first (BC-081) | The same build without it, with both of the changes above | 10,000 nodes, 10,500 for the old build | 2,518 | 856 / 779 / 883 | -4 ± 11 | Rejected | Seed 812. |
| 2026-12-31 | Killers, countermoves and history again (BC-043), to show the one-command test (BC-057) | `2962c6d`, the commit before the merge `522032f` | 10,000 nodes each | 268 | 159 / 33 / 76 | +111 ± 40 | Accepted | Seed 57. A repeat of an old match with other openings, not a new change. Under Linux (WSL), one minute, other programs running. |
| 2026-12-31 | Mate distance pruning: no search for mates longer than one already found (BC-176) | The same build without it (`4f961a2`) | 10,000 nodes each | 100 | 33 / 34 / 33 | 0 | Accepted | Seed 265, with `--elo0 -10 --elo1 0`, a test that nothing is lost. Every pair of games ended level, because the change hardly ever matters in a game, so the script stopped at once and its margin means nothing. To depth 14 on 39 positions of `src/mate_tests.blood` it needs 343,631 nodes instead of 411,190, with the same scores. |
| 2026-12-31 | The same, with longer searches (BC-176) | The same build without it (`4f961a2`) | 40,000 nodes each | 100 | 28 / 45 / 27 | +3 ± 7 | Accepted | Seed 2650, with `--elo0 -10 --elo1 0`. All but one pair ended level here too. |
| 2027-01-01 | The stored score in place of the static value for every kind of pruning, if it is exact or shows that the truth lies further up or down (BC-079) | The same build without it (`fbc80cb`) | 10,000 nodes each | 6,118 | 2217 / 1838 / 2063 | +9 ± 7 | Accepted | Seed 79. Not added all the same: it no longer found Morphy's mate in two, not even at depth 8. A shallow search took the sacrifice for a blunder, reverse futility pruning trusted that score, and as it searches nothing, no deeper search put it right. A node costs about 1.01 times the CPU time (median of 15 alternating runs from 0.93 to 1.12), which the match did not make up for. |
| 2027-01-01 | The same, but reverse futility pruning also needs the static value to agree (BC-079) | The same build without it (`def00b6`) | 10,000 nodes, 10,100 for the old build | 3,784 | 1289 / 1197 / 1298 | -1 ± 9 | Rejected at 10,000 nodes | Seed 791. No longer match was played. It finds the mate again, and needs 12% fewer nodes at bench depth 12. The code is in commit `37054dc`. |
| 2027-01-01 | Late quiet moves reduced one ply less in positions that are or once were on the best line, remembered in the table (BC-079) | The same build without it (`2aeb4b4`) | 10,000 nodes each | 1,720 | 565 / 546 / 609 | -9 ± 13 | Rejected at 10,000 nodes | Seed 793. No longer match was played. It finds as many of the known mates, a node costs the same, and the nodes to bench depth 12 and 13 are within 2%. The mark fits in the byte that says whether the 50-move rule shaped the score, so an entry still takes 16 bytes. |
| 2027-01-01 | Moves generated in stages, quiet ones only when their turn comes (BC-074) | `fbc80cb` | 10,000 nodes each | 3,936 | 1323 / 1299 / 1314 | +1 ± 9 | Accepted | Seed 74, with `--elo0 -10 --elo1 0`, a test that nothing is lost. Equal ratings fall in another order and quiet moves are rated later, so the games differ. Fixed nodes do not count the speed: by CPU time per node, `bench 11` on one core of a cloud machine, 70 alternating runs, 1.077x as fast (middle half 1.058 to 1.102). The trees differ, so that is an estimate. |
| 2027-01-01 | The same idea in a separate version, with longer searches (BC-074) | The same build without it (`3bf2b4f`) | 40,000 nodes each | 2,486 | 802 / 908 / 776 | +4 ± 11 | Accepted | Seed 75, with `--elo0 -10 --elo1 0`, a test that nothing is lost. Played with the picker of #309, not the one on `main` (#311). Both were written at the same time, so #309 was closed. At equal nodes, both take the same CPU time. |
| 2026-12-31 | From 50-move clock 80 on, each clock has its own table entries, and their scores are used (BC-175) | The same build without it (`4f961a2`) | 10,000 nodes each | 100 | 35 / 30 / 35 | 0 | Accepted | Seed 264, with `--elo0 -10 --elo1 0`, a test that nothing is lost. Every pair of games ended level, because such clocks are rare, so the script stopped at once and its margin means nothing. Nodes to depth 12 at clock 90: 153,747 instead of 11,014,243 with king and rook against king, 53,169 instead of 4,888,617 with bishop and knight. `bench 13` needs 1,304,653 instead of 16,767,084. After merging `main` (`3bf2b4f`), `bench` goes from 210,069 to 202,166. CPU time per node, 20 alternating runs on 4 positions to depth 18 where both builds search the same 1,270,770 nodes: 0.997 times (median, 95% 0.988 to 1.008), other programs running. |
| 2026-12-31 | The same, with longer searches (BC-175) | The same build without it (`4f961a2`) | 40,000 nodes each | 120 | 42 / 36 / 42 | 0 ± 8 | Accepted | Seed 2640, with `--elo0 -10 --elo1 0`. |
| 2027-01-01 | Endgame knowledge as one change: an exact table for king and pawn against king, also as a draw in the search, half the score with bishops on opposite colors and no other pieces, 4 or 14 64ths or nothing for an advantage without pawns of at most a minor piece, and a push to the right corner with bishop and knight (BC-088) | main (`4f961a2`) | 10,000 nodes, 10,400 for the old build | 1,822 | 599 / 583 / 640 | -8 ± 13 | Rejected at 10,000 nodes | Seed 881. About 1.04 times the CPU time per node (median of 16 alternating runs from 0.75 to 1.22, other programs running). The parts were not tested alone, so this does not say which one costs something. The table itself is right: it equals a second solution by playing every legal move, for every position and both colors. The code is on branch `bc-088-endgames`. |
| 2027-01-01 | The score multiplied by a factor that falls with the material left, from 1 with all pieces and pawns to 0.8 with bare kings (BC-158) | main (`4f961a2`) | 10,000 nodes, 10,200 for the old build | 1,148 | 360 / 378 / 410 | -15 ± 16 | Rejected at 10,000 nodes | Seed 1581. About 1.02 times the CPU time per node (median of 24 alternating runs from 0.87 to 1.73, other programs running). One range was tried, without tuning. Such a factor makes an advantage worth less after a trade, so the side ahead avoids trades, the opposite of what BC-158 expects. The code is on branch `bc-158-material-scale`. |
| 2027-01-01 | No delta pruning of sound captures that give check, and razoring only up to depth 2 instead of 3 (BC-183) | The same build without it (`57cdf3d`) | 10,000 nodes, 10,250 for the old build | 2,510 | 895 / 685 / 930 | -5 ± 11 | Rejected at 10,000 nodes | Seed 322, limits and seed chosen before the first game. 1.025 times the CPU time per node (median of 15 alternating runs, on a busy PC). `bench` goes from 180,273 to 181,609, and all 18 hidden mates are found. Tactics are in section 7.4. Played before correction history (BC-083) was merged. The next row is a longer match with the same seed, so the two share openings. The one after that had more nodes per move. Branch `bc-183-check-captures`. |
| 2027-01-01 | No delta pruning of sound captures that give check, and razoring only up to depth 2 instead of 3 (BC-183), a second and longer match | The same build without it (`37103c7`) | 10,000 nodes, 10,300 for the old build | 20,000 | 6990 / 5705 / 7305 | -5 ± 4 | Undecided | Seed 322, `--elo0 -10 --elo1 0`: does it lose nothing? Stopped at the limit of 20,000 games with LLR -1.19. Not added, since it is probably a small loss. `bench` goes from 189,549 to 191,080, and `suites/lichess.epd` from 258 to 262 solved with 100,000 nodes. 1.029 times the CPU time per node. Played on Windows with two `bloodchess.exe` builds and one command, five games at once, which is the run on Windows that BC-057 was missing. Branch `bc-322-check-captures`. |
| 2027-01-01 | The same on a newer `main` with correction history, with longer searches (BC-183) | The same build without it (`8cc1f7f`) | 100,000 nodes, 100,500 for the old build | 4,394 | 1361 / 1679 / 1354 | +1 ± 8 | Rejected | Seed 32210, limits and seed chosen before the first game, with the bounds 0 and 10. Anything from -7 to +9 Elo fits, less than the test asks for. Stopped once after 48 games and continued with `--save`, as one test. 1.005 times the CPU time per node (median of 21 alternating runs, the middle half from 0.988 to 1.039). `bench` would go from 182,348 to 189,294, and all 18 hidden mates are found. Tactics are in section 7.4. Not tried with a net. The code is in commit `5d340d0`. |
| 2027-01-02 | No delta pruning in the first ply of quiescence search (BC-183) | The same build without it (`aa2244d`) | 100,000 nodes each | 1,932 | 579 / 742 / 611 | -6 ± 12 | Rejected | Seed 32211, limits and seed chosen before the first game, with the bounds 0 and 10. The CPU time per node is about the same (0.99, median of 21 alternating runs, the middle half from 0.978 to 0.996). `bench` would go from 182,348 to 186,565, and all 18 hidden mates are found. Tactics are in section 7.4. Not tried with a net. The code is in commit `fdddf2d`. |
| 2027-01-01 | Late move reductions, on `main` as of `5c60359`, to check whether short matches undervalue ideas that need depth (BC-172) | The same build without them | 10,000 nodes each | 1,000 | 446 / 270 / 284 | +57 ± 18 | Fixed length | Seed 172. Exactly 1,000 games, with the test that stops a match early turned off, because stopping early overstates a gain. A node costs the same time (median of 7 alternating runs 0.98, from 0.94 to 1.00). |
| 2027-01-01 | The same, with longer searches (BC-172) | The same build without them | 100,000 nodes each | 1,000 | 493 / 298 / 209 | +101 ± 18 | Fixed length | Seed 172, so the same 500 openings. The gain is 45 Elo larger than at 10,000 nodes (95% range 20 to 69, from resampling the openings). So a short match can undervalue an idea that needs depth. This is one idea, already known to be good: it does not show that the rejected ones work. |
| 2027-01-01 | Quiescence search reads and writes the transposition table, moved to the current search (BC-125, retest for BC-172) | The same build without it (`4f961a2`) | 100,000 nodes, 105,000 for the old build | 2,228 | 723 / 868 / 637 | +13 ± 10 | Accepted | Seed 261, chosen before the first game. About 5% more CPU time per node (median of 10 alternating runs from 1.03 to 1.10 times, other programs running). Stopped once after 218 games and continued with `--save`, as one test. An earlier version was rejected at 10,000 nodes and undecided at 40,000. Not on `main`: adding it is a change of its own. |
| 2027-01-01 | The same, moved to a newer `main`, where positions with a high 50-move clock have table entries of their own (BC-125) | The same build without it (`1a0d170`) | 40,000 nodes, 41,600 for the old build | 598 | 211 / 225 / 162 | +29 ± 21 | Accepted | Seed 12540, with `--elo0 -10 --elo1 0`, a test that nothing is lost. CPU time per node is 1.04 times the old build's (median of 10 alternating runs from 1.01 to 1.08, other programs running). Merged with the staged move generation of BC-074 after this match. |
| 2027-01-01 | No delta pruning in quiescence search when the opponent has at most one piece besides pawns (BC-129) | main (`afefbec`) | 10,000 nodes each | 2,412 | 818 / 836 / 758 | -3 ± 5 | Accepted | Seed 129, with `--elo0 -10 --elo1 0`, a test that nothing is lost. It shows no gain. The change is a fix: taking the last pawn can force a draw, and delta pruning skipped that capture, because it counts only the pawn. A test in `src/search_tests.blood` fails without it. CPU time per node did not measurably change (0.993x as fast, 0.952 to 1.024, other programs running). Played before merging BC-125, which keeps results of quiescence search in the table. |
| 2027-01-01 | The same, with longer searches (BC-129) | main (`afefbec`) | 40,000 nodes each | 2,168 | 690 / 701 / 777 | -2 ± 6 | Accepted | Seed 1290, with `--elo0 -10 --elo1 0`. |
| 2027-01-01 | Trying half as many quiet moves, from depth 2 on, and reducing late moves by one ply more where the static value is no better than on the side's last turn (BC-053, retest for BC-172) | The same build without it (`3cbc7a8`) | 10,000 nodes, 10,300 for the old build | 1,804 | 588 / 591 / 625 | -7 ± 13 | Rejected at 10,000 nodes | Seed 53. The idea of the earlier BC-053 match, but every position not in check has a static value to compare, and after a check the turn before counts. 1.028 times the CPU time per node (median of 24 alternating runs from 1.001 to 1.047). Halving at depth 1 too hid Morphy's mate in two again, which was seen before any match. |
| 2027-01-01 | The same, moved to a newer `main`, with longer searches (BC-053, retest for BC-172) | The same build without it (`d218dcd`) | 100,000 nodes, 101,000 for the old build | 1,368 | 399 / 528 / 441 | -11 ± 14 | Rejected | Seed 1053, chosen before the first game. 1.012 times the CPU time per node (median of 24 alternating runs from 0.994 to 1.039). Longer searches did not help this idea. Only this pair of numbers was tried, the two parts were not tested alone, and the margin of reverse futility pruning was left as it is. Played before BC-125 was merged. The code is on branch `bc-053-improving`. |
| 2027-01-01 | Driving a bare king to the edge, or to the right corner with bishop and knight, and bringing the own king closer (BC-182) | `a491b74` | 10,000 nodes each | 100 | 34 / 34 / 32 | +7 ± 9 | Accepted | Seed 182, with `--elo0 -10 --elo1 0`, a test that nothing is lost. The term only counts against a bare king. What it is for is in section 7.7. |
| 2027-01-01 | Blocked positions keep 1/16 of their score and no mobility (BC-164) | The same build without it (`098cd70`) | 10,000 nodes each | 100 | 39 / 22 / 39 | 0 | Accepted | Seed 210, with `--elo0 -10 --elo1 0`, a test that nothing is lost. Every pair of games ended level, so the script stopped at once and its margin means nothing. |
| 2027-01-01 | The same, to see how often it matters (BC-164) | The same build without it (`098cd70`) | 10,000 nodes each | 1,000 | 363 / 274 / 363 | 0 | Fixed length | Seed 2100, with the test that stops a match early turned off. Again every pair ended level: such positions are too rare to change a game between our own builds. This shows that nothing is lost, and no gain either. `bench` stays at 189,549, because none of its positions is blocked. 0.994 times as fast by CPU cost (95% 0.986 to 1.009, 40 runs, idle cloud machine). What it is for is in section 4.31. |
| 2027-01-01 | Seeing a repetition one move early: where a draw is enough for a cutoff, a cuckoo hash table tells whether one move repeats a position, in the main and the quiescence search (BC-078) | The same build without it (`2ea3288`) | 10,000 nodes each | 19,916 | 6976 / 6187 / 6753 | +4 ± 4 | Rejected at 10,000 nodes | Seed 78, limits and seed chosen before the first game. Probably a small gain, but less than the test asks for. `bench` goes from 202,166 to 196,904. CPU time per node is the same (speed 1.001 times, 95% 0.981 to 1.023, other programs running), measured with a build that asks and ignores the answer. The detector agrees with trying every legal move in 600 random games. No longer match was played. The code is on branch `bc-078-cuckoo`. |
| 2027-01-01 | Singular extensions from depth 8, with 4 centipawns per ply, and a cutoff where the other moves reach beta too (BC-080, retest for BC-172) | The same build without it (`3cbc7a8`) | 10,000 nodes each | 2,000 | 701 / 620 / 679 | +4 ± 12 | Undecided | Seed 8010, stopped at the 2,000 games set before it began. Only a check for crashes and large losses: at 10,000 nodes few positions are searched deep enough to be extended. The CPU time per node is the same (median of 9 alternating runs 1.01, from 0.98 to 1.05, other programs running). |
| 2027-01-01 | The same with moves generated in stages (BC-074), and longer searches (BC-080, retest for BC-172) | The same build without it (`afefbec`) | 100,000 nodes each | 2,474 | 749 / 952 / 773 | -3 ± 10 | Rejected | Seed 80100, chosen before the first game. The CPU time per node is the same (0.99, from 0.98 to 1.01). At depth 13 on the `bench` positions, before BC-074, 35% of 4,182 tries extended the move and 18% cut off, for 23% more nodes. Solves 258 of 300 tactical positions at 100,000 nodes, against 264 without it. Double and negative extensions and other margins were not tried, and nothing was tried with a net. The code, with tests for BC-139, is in commit `7d11f36`. |
| 2027-01-01 | After a reduced late move beats alpha, searching it again one ply deeper if it beats the best move by more than 60 centipawns, and one ply less deep if by less than 8, except at the root (BC-087) | main (`098cd70`) | 10,000 nodes, 10,400 for the old build | 710 | 219 / 217 / 274 | -27 ± 21 | Rejected at 10,000 nodes | Seed 872. No longer match was played. About 1.04 times the CPU time per node (median of 9 alternating runs from 0.99 to 1.09). `bench` goes from 189,549 to 180,496, and it still finds all 18 hidden mates. Only this pair of margins was tried, and the two halves were not tested alone. The code is in commit `0c80a26`. |
| 2027-01-01 | Reducing late quiet moves by one ply more where one good move is expected to be enough, at cut nodes (BC-087) | main (`098cd70`) | 10,000 nodes, 10,200 for the old build | 3,084 | 1090 / 881 / 1113 | -3 ± 10 | Rejected at 10,000 nodes | Seed 871. About 1.02 times the CPU time per node (median of 9 alternating runs from 0.99 to 1.04). `bench` goes from 189,549 to 190,522, and 7% fewer nodes reach bench depth 11. It still finds all 18 hidden mates. Two plies were not tried. The code is in commit `360b948`. |
| 2027-01-01 | The same, with longer searches (BC-087) | main (`098cd70`) | 100,000 nodes, 102,000 for the old build | 1,818 | 544 / 700 / 574 | -6 ± 12 | Rejected | Seed 8710, chosen before the first game. The same two builds. Longer searches did not help this idea. Two plies were not tried, and nothing was tried with a net. |
| 2027-01-01 | Continuation history, rewritten: quiet moves also rated by what the last two moves were, for ordering and for reductions (BC-082, retest for BC-172) | The same build without it (`4f961a2`) | 100,000 nodes, 105,000 for the old build | 8,250 | 2554 / 3205 / 2491 | +3 ± 5 | Rejected | Seed 82261, chosen before the first game. Anything from -2 to +8 Elo fits, less than the test asks for. 1.05 times the CPU time per node (0.99 to 1.07). `bench` goes from 210,088 to 219,617. The first move tried causes as many of the cutoffs as before (91.76%, 91.75% without it), so the ordering did not get better where it matters most. Stopped three times and continued with `--save`, as one test. Played before BC-125 and BC-074 were merged. Only one weight for the new tables was tried. The code is on branch `bc-082-continuation-history`. |
| 2027-01-01 | Skipping quiet moves, except checks, once their history is more than 100 per ply of depth below zero, up to depth 6 (BC-084) | The same build without it (`d975155`) | 10,000 nodes, 10,250 for the old build | 3,954 | 1423 / 1094 / 1437 | -1 ± 9 | Rejected at 10,000 nodes | Seed 840, margin and seed chosen before the first game. 1.026 times the CPU time per node (median of 21 alternating runs from 0.973 to 1.105, other programs running). Searching the `bench` positions to depth 12 took 13% fewer nodes. With margins of 1,000 and more it took the same number to within 0.2%, so those were not played. The next row is the longer match. The code is on branch `bc-084-quiet-history`. |
| 2027-01-02 | The same on a newer `main` with correction history, with longer searches (BC-084) | The same build without it (`3052783`) | 100,000 nodes, 104,000 for the old build | 5,756 | 1813 / 2157 / 1786 | +2 ± 7 | Rejected | Seed 84100, limits and seed chosen before the first game, with the bounds 0 and 10. If there is a gain, it is too small for these bounds. Stopped once by a time limit after 5,550 games and continued from the saved games, as one test. 1.04 times the CPU time per node (median of 11 alternating runs of `bench 12` from 0.99 to 1.19). `bench` goes from 182,348 to 184,258, and `bench 12` takes 4% fewer nodes. All 18 hidden mates are found, but the slow test "the positions that only look blocked are won" fails: the mate in `4k3/8/1p1p1p2/pPpPpPp1/P1P1P1P1/8/8/3RK3 w - - 0 40` takes 34.4 million nodes instead of 7.7 million, and the limit is 30 million. Only the margin of 100 was played. Code: `2e87b6a`. |
| 2027-01-01 | Late move reductions added up in 1024ths of a ply and rounded once, instead of rounding the table and the history apart (BC-097) | The same build without it (`22269c4`) | 10,000 nodes each | 3,304 | 1158 / 969 / 1177 | -2 ± 9 | Rejected at 10,000 nodes | Seed 97. The longer match is in a later row. In places it takes off one ply more from moves with a bad history, and one less from those with a good one. Median depth at 5,000 nodes stays 7, all 18 hidden mates are found, and `bench` goes from 189,549 to 196,135. About 1.03 times the CPU time per node (median of 20 alternating runs from 0.94 to 1.11). The depth itself stays whole: carrying the fraction on to the next ply was not tried. The code is in commit `38b3ba6`. |
| 2027-01-01 | Quiet history kept apart by whether the enemy attacks the square a move starts on and the one it ends on (BC-098) | The same build without it (`098cd70`) | 10,000 nodes, 10,500 for the old build | 6,672 | 2386 / 1930 / 2356 | +2 ± 7 | Rejected at 10,000 nodes | Seed 98, limits and seed chosen before the first game. 1.045 times the CPU time per node (median of 30 alternating runs, the middle half from 1.032 to 1.066). `bench` goes from 189,549 to 180,273, and at depth 13 from 1,169,631 to 1,041,420, but the first move causes 92.2% of the cutoffs with and without it. Solves 262 of 300 tactical positions at 100,000 nodes, against 258. Only attacks by any piece were tried, not by less valuable ones, and not as a term added to the plain history. Accepted with longer searches, see the next row. |
| 2027-01-01 | The same, with longer searches (BC-098) | The same build without it (`098cd70`) | 100,000 nodes, 105,000 for the old build | 496 | 188 / 181 / 127 | +43 ± 23 | Accepted | Seed 9800, chosen before the first game. The same two builds as in the row above. The match stopped early, so it overstates the gain. At 10,000 nodes the scores, split four ways, may be learned too slowly to help; that was not tested. Merged for this result, which is nearer to a real game. |
| 2027-01-01 | `ContemptElo` 0 against a weaker opponent, to compare the next row with (BC-103) | main (`7a46538`) | 5,000 nodes, 3,000 for the old build | 3,000 | 1821 / 657 / 522 | +161 ± 12 | Fixed length | Seed 103, with the test that stops a match early turned off. |
| 2027-01-01 | The same with `ContemptElo` 100, so a draw counts as -70 centipawns (BC-103) | main (`7a46538`) | 5,000 nodes, 3,000 for the old build | 3,000 | 1912 / 501 / 587 | +165 ± 12 | Fixed length | Seed 103, so the same 1,500 openings. Draws fell from 21.9% to 16.7% (5.2 ± 1.6 points), but wins and losses both rose: 0.4 ± 1.4 points more in 100 games, so no gain is shown. Repetitions fell from 403 to 120, and draws by the 50-move rule rose from 88 to 261. |
| 2027-01-01 | `ContemptElo` 100 against an equal opponent, to see what a wrong setting costs (BC-103) | main (`7a46538`) | 5,000 nodes each | 3,000 | 1149 / 626 / 1225 | -9 ± 9 | Fixed length | Seed 103. The option stays at 0 by default, where the engine plays as without it. |
| 2027-01-01 | Optimism: the evaluation leans towards the side with the better average score at the root, by at most 30 centipawns and by 15 at an average of 100. The bonus falls with the pieces left, to a quarter without any (BC-160) | The same build without it (`7a46538`) | 10,000 nodes each | 6,392 | 2321 / 1772 / 2299 | +1 ± 7 | Rejected at 10,000 nodes | Seed 193. Both versions, seeds and limits were chosen before the first game. Played with one tuning build and its options. Stopped once after 1,254 games and continued with `--save`, as one test. `bench` goes from 189,549 to 183,890, and all 18 hidden mates are still found. The CPU time per node was not measured. Other sizes, longer searches and a net were not tried. The code is in commit `f1bc031`. |
| 2027-01-01 | The same, but the bonus does not depend on the pieces left (BC-160) | The same build without it (`7a46538`) | 10,000 nodes each | 1,218 | 416 / 333 / 469 | -15 ± 16 | Rejected at 10,000 nodes | Seed 1930. Such a bonus only changes how lines compare with draws and other scores that do not come from the evaluation. |
| 2027-01-01 | More time for a move if little of the work so far went into the best one, and less if most of it did (BC-086) | The same build without it (`098cd70`) | 3+0.03 | 1,560 | 480 / 674 / 406 | +16 ± 12 | Accepted | Seed 86. The numbers, 180% of the plan less 120% times the share, were set before the first game, so that the average time stays the same: in test games it was 1.34 times the plan against 1.40 without. No game was lost on time. Cloud machine, Xeon at 2.10 GHz, 3 games at once for the first 30 and then 4, with other work on the fourth core during those 30 and short status checks later. CPU time per node did not measurably change (0.993x as fast, 0.977 to 1.014). Not tested with a longer clock. Played before merging Blood 0.0.28, BC-098 and BC-164. |
| 2027-01-01 | Correction history, rewritten: the static value corrected by what earlier searches found with the same pawns and with the same pieces of each side, at most 128 centipawns (BC-083, retest for BC-172) | The same build without it (`fbc80cb`) | 100,000 nodes, 105,000 for the old build | 296 | 117 / 120 / 59 | +69 ± 30 | Accepted | Seed 83261, chosen before the first game. The match ended early, which overstates a gain, so the true one is probably smaller. 1.05 times the CPU time per node (1.01 to 1.10). `bench` goes from 210,088 to 205,233. An earlier version was rejected at 10,000 nodes (-15 ± 16), but both the code and the build it was played against have changed since, so this does not show that the longer search alone made the difference. Played before BC-125 and BC-074 were merged, and not tried with a net. Not on `main`: adding it is a change of its own. The code is on branch `bc-083-correction-history`. |
| 2027-01-01 | The same, moved to a newer `main` with BC-125 and BC-074, without learning from endgame tables, and with its numbers in `TuneParams` (BC-083) | The same build without it (`7a46538`) | 100,000 nodes, 107,000 for the old build | 276 | 120 / 97 / 59 | +78 ± 32 | Accepted | Seed 83262, chosen before the first game. This match ended early too, so the true gain is probably smaller. 1.07 times the CPU time per node (median of 10 alternating runs from 0.99 to 1.14). `bench` goes from 189,549 to 186,385. One of the 18 mates of section 4.15 takes more nodes: the mate in 2 in `7k/6p1/5pK1/5N2/3B4/8/6P1/8 w` is found at the same depth, after 31,177 nodes instead of 20,886, because corrected values let reverse futility pruning cut more. Without that pruning it takes 108. Not tried with a net. |
| 2027-01-01 | The same, merged with quiet history by attacked squares (BC-098) (BC-083) | The same build without it (`3246965`) | 40,000 nodes, 42,900 for the old build | 830 | 307 / 267 / 256 | +21 ± 18 | Accepted | Seed 83263, chosen before the first game, with `--elo0 -10 --elo1 0`, a test that nothing is lost. 1.07 times the CPU time per node (median of 10 alternating runs from 1.03 to 1.11). `bench` goes from 180,273 to 182,348. The gain is smaller than in the two matches above. Those had longer searches, were played without BC-098 and ended after fewer than 300 games, and nothing was tested to tell which of these matters. |
| 2027-01-01 | Reverse futility pruning asks for a bigger lead where correction history corrects the static value a lot: twice the size of the correction on top of the margin (BC-159) | The same build without it (`main` at `3246965` with BC-083, `bench` 182,348) | 100,000 nodes each | 2,788 | 874 / 1024 / 890 | -2 ± 10 | Rejected | Seed 19200. Corrections are small: in six positions searched for 100,000 nodes, 14% of those at nodes where pruning is considered were 16 centipawns or more, and 3% were 32 or more. About 1.02 times the CPU time per node (0.95 to 1.09), not made up for in the match. `bench` would go to 186,544. Other factors were not tried. The code of this row and the next is in commit `5beffe1`, where `LmrDoubt` 200 and `RfpDoubt` 0 each turn one part off. |
| 2027-01-01 | Late moves reduced by one ply less where the correction is 16 centipawns or more (BC-159) | The same build without it (`main` at `3246965` with BC-083, `bench` 182,348) | 100,000 nodes each | 4,136 | 1305 / 1528 / 1303 | +0 ± 8 | Rejected | Seed 19201. Stopped once by a time limit and continued from the saved games. About 0.99 times the CPU time per node (0.90 to 1.06). `bench` would go to 197,035. Other thresholds were not tried. |
| 2027-01-01 | ProbCut from depth 5, 200 centipawns above beta and 4 plies shallower, rewritten for moves generated in stages (BC-081) | The same build without it (`7a46538`) | 10,000 nodes each | 4,432 | 1579 / 1271 / 1582 | 0 ± 8 | Rejected at 10,000 nodes | Seed 81010. The CPU time per node is the same (0.99, medians of 5 alternating runs of `bench 15`). On `bench`, 22.5% of 1,062 tries cut off. The next row is the longer match. |
| 2027-01-01 | The same, at 100,000 nodes and on top of BC-098 (BC-081) | The same build without it (`main` at `3246965`) | 100,000 nodes each | 14,632 | 4576 / 5634 / 4422 | +4 ± 4 | Rejected | Seed 81100, chosen before the first game, with the bounds 0 and 10. If there is a gain, it is too small for these bounds. Played without correction history (BC-083). On `main` at `3f69073`, which has it, the change also misses a mate of `bloodchess hidden`: `6R1/7p/5K2/7p/7k/7p/7P/8 b - - 1 1` takes 2,690,924 nodes instead of 115,708, and its limit is 930,000. The cause was not looked for. Code: `7d6f1f4`. |
| 2027-01-01 | Shrinking the score evenly to half as the 50-move clock goes from 0 to 100, written again (BC-085, retest for section 4.10) | The same build without it (`57cdf3d`) | 10,000 nodes each | 7,636 | 2748 / 2248 / 2640 | +5 ± 6 | Undecided | Seed 8510, chosen before the first game. Stopped by hand when correction history (BC-083) was merged, which changes the same scores. It was mainly a check for crashes and large losses, and there were none. The CPU time per node is no higher (0.98, median of 16 alternating runs). |
| 2027-01-01 | The same on a newer `main`, with longer searches (BC-085, retest for section 4.10) | The same build without it (`3812840`) | 100,000 nodes, 107,000 for the old build | 1,696 | 501 / 662 / 533 | -7 ± 12 | Rejected | Seed 85100, chosen before the first game. Interrupted once after 620 games by a restart of the machine and continued with `--save`. 1.02 to 1.07 times the CPU time per node, depending on the depth. `bench` goes from 182,348 to 176,749, and at depth 13 from 1,086,496 to 924,872. The clock counts once, before the correction of BC-083 is added. Only an even fall to one half was tried, not a later or smaller one, and not with a net. The code is on branch `bc-085-damping-retest`. |
| 2027-01-01 | One correction history for all threads of a search, instead of one for each (BC-100), 4 threads on both sides | The same build without it (`8cc1f7f`) | 1+0.01 | 836 | 284 / 332 / 220 | +27 ± 17 | Accepted | Seed 100, `--hash 64`, one game at a time. Seed and limits were chosen before the first game. The match ended early, which overstates a gain. Cloud machine with 4 cores, Xeon at 2.10 GHz, all of them used by the side to move, with a few short commands beside it in the first minutes. With one thread nothing changes: `bench` stays at 182,348. 8 threads, longer games and a net were not tried. Section 4.29 has the cost per node. |
| 2027-01-01 | Less time for a move the longer it has been the best one: 145% of the time by node share, less 6% for each depth in a row, up to ten, that kept the best move (BC-086) | The same build without it (`6c0c3c4`) | 3+0.03 | 1,948 | 553 / 824 / 571 | -3 ± 10 | Rejected | Seed 861. Four games were lost on time, one by the new build and three by the old one. 2.37 million nodes per second against 2.39 million. The time by node share stays as it is: it already gives less time to a move that takes most of the work. The code is on branch `bc-086-move-stability`. |
| 2027-01-02 | One ply less from depth 3 on where the table has no move (BC-052), on `main` since BC-144 and here tested alone | The same build without it (`8279b8e` with `iir_depth` at 1,000) | 10,000 nodes each | 2,774 | 1016 / 774 / 984 | +4 ± 11 | Accepted | Seed 52, with `--elo0 -10 --elo1 0`, a test that nothing is lost; limits and seeds of both matches chosen before the first game. A node costs no more CPU time with it (median 0.987, from 0.892 to 1.059; at 40,000 nodes 0.953, from 0.946 to 0.969). `bench` is 182,348 with it and 249,458 without. Of the 18 hidden mates, 18 are found with it and 15 without. With 100,000 nodes the build without it solves as many of `suites/lichess.epd`, 267 of 300 (+7 −7), and 1,248 instead of 1,238 of 1,325 in `suites/themes.epd` (+26 −16). That is +10 net with p = 0.23 (sign test), so it may be chance, and less than in section 7.4. |
| 2027-01-02 | The same, with longer searches (BC-052) | The same build without it (`8279b8e` with `iir_depth` at 1,000) | 40,000 nodes each | 1,040 | 364 / 355 / 321 | +14 ± 16 | Accepted | Seed 520, with `--elo0 -10 --elo1 0`. It stays as it is. Only every position below the root was tested, not reducing in the main line or at expected cutoffs alone. |
| 2027-01-02 | 4 threads against 1 (BC-064) | The same build (`79d9057`) with `Threads` at 1 | 3+0.03 | 100 | 67 / 27 / 6 | +246 ± 57 | Accepted | Seed 64, `--hash 64`, one game at a time. Seeds and limits of both matches were chosen before the first game. 7.96 million nodes per second against 2.08. No game was lost on time. The match ended early, which overstates a gain. Idle cloud machine with 4 cores, Xeon at 2.60 GHz. Section 4.29 has the speed by position. |
| 2027-01-02 | 2 threads against 1 (BC-064) | The same build (`79d9057`) with `Threads` at 1 | 3+0.03 | 162 | 78 / 58 / 26 | +116 ± 41 | Accepted | Seed 642, `--hash 64`, two games at a time on the same 4 cores. 3.65 million nodes per second against 1.95. No game was lost on time. This match ended early too. |
| 2027-01-02 | The evaluation weights fitted to 10,262 of our own games with `tune` (BC-063, `docs/training.md`) | The same build with the old weights (`8a2f5e7`) | 10,000 nodes each | 732 | 303 / 207 / 222 | +39 ± 21 | Accepted | Seed 63. Seed and limits were chosen before the first game. The match ended early, which overstates a gain. `bench` goes from 182,348 to 194,091, and all 18 hidden mates are still found. Cloud machine with 4 cores, Xeon at 2.60 GHz. |
| 2027-01-02 | The same, with longer searches (BC-063) | The same build with the old weights (`8a2f5e7`) | 40,000 nodes each | 484 | 189 / 160 / 135 | +39 ± 24 | Accepted | Seed 630, with `--elo0 -10 --elo1 0`, a test that nothing is lost. It ended early too. A node costs about 1.08 times the CPU time at depth 13 (median of 15 alternating runs, 1.02 to 1.30, with another program on one core), which neither match makes up for; the next row does. |
| 2027-01-02 | The same, with the CPU time per node made up for (BC-063) | The same build with the old weights (`8a2f5e7`) | 10,000 nodes, 10,800 for the old build | 6,042 | 2302 / 1599 / 2141 | +9 ± 7 | Accepted | Seed 6300. The fairest and longest of the three, so this is the size of the gain to expect. Added after the other two, when the time per node was known, and stopped once after 3,944 games to go on with more games at once, as one test. Not tried on the clock. |
| 2027-01-02 | Knight outposts, 20 centipawns in the middlegame and 12 in the endgame (BC-136) | The same build without it (`b524748`) | 10,000 nodes, 10,300 for the old build | 1,426 | 493 / 392 / 541 | -12 ± 15 | Rejected | Seed 1361. For a knight on its ranks 4 to 6 that a pawn defends and no enemy pawn can ever attack. The weights of this and the next two rows were fitted with `tune`, all others fixed, to 10,400 new games of our own (`datagen` seeds 1361 to 1364). On the games held back from the fit this term lowered the error most, from 0.0854062 to 0.0853156, and it still lost the match. 1.03 times the CPU time per node (median of 15 alternating runs of `bench 15`, the middle half from 1.02 to 1.05). `bench` would go from 194,091 to 214,691. Seeds and limits of all three matches were chosen before the first game. The code of all three is in commit `fd6bf75`, with a switch for each. |
| 2027-01-02 | Bad bishops: 2 centipawns in the middlegame and 7 in the endgame for each own pawn on the bishop's color above or below four (BC-136) | The same build without it (`b524748`) | 10,000 nodes, 10,300 for the old build | 1,906 | 642 / 584 / 680 | -7 ± 12 | Rejected | Seed 1362. Error on the held-back games 0.0853394. Counting blocked pawns in the center twice did not fit better, so that was not played. 1.03 times the CPU time per node (the middle half from 1.00 to 1.04). `bench` would go to 190,024. |
| 2027-01-02 | Trapped pieces: a bishop on a7 or h7 behind a pawn on b6 or g6, 60 centipawns, and a rook shut in by its own king, 25 and 7 (BC-136) | The same build without it (`b524748`) | 10,000 nodes, 10,400 for the old build | 1,352 | 444 / 416 / 492 | -12 ± 15 | Rejected | Seed 1363. Error on the held-back games 0.0853987, hardly lower than without it. The bishop is too rare to fit: 237 of 748,000 positions, so its weight is a guess. 1.04 times the CPU time per node (the middle half from 1.01 to 1.07). `bench` would go to 192,120. |
| 2027-01-02 | Danger to the kings: near attackers, weak squares, safe checks and the pawns in front, summed and squared, at most 150 centipawns, fitted to our own games (BC-107) | The same build without it (`b524748`) | 10,000 nodes, 10,800 for the old build | 2,098 | 808 / 581 / 709 | +16 ± 12 | Accepted | Seed 1070. First version, which skipped the term only where 250 centipawns could not matter. It took about 1.095 times the CPU time per node, so the old build got slightly too few nodes. Cloud machine with 4 cores. |
| 2027-01-02 | The same, skipped more often: without a queen the limit stays at 100, and it falls with the phase (BC-107) | The same build without it (`b524748`) | 10,000 nodes, 10,900 for the old build | 1,968 | 765 / 539 / 664 | +18 ± 13 | Accepted | Seed 1071, the match that decides. 1.07 and 1.09 times the CPU time per node at depth 13 (two runs on one core each, medians of 21 alternating runs). `bench` goes from 194,091 to 195,873, and all 18 hidden mates are still found. The match ended early, which overstates a gain. Not tried on the clock or with the numbers tuned by games. Cloud machine with 4 cores. |
| 2027-01-02 | The same, with longer searches (BC-107) | The same build without it (`b524748`) | 40,000 nodes, 43,600 for the old build | 814 | 303 / 259 / 252 | +22 ± 19 | Accepted | Seed 2071, with `--elo0 -10 --elo1 0`, a test that nothing is lost. It ended early too. |
| 2027-01-02 | Bishop pair, 20 centipawns in the middlegame and 40 in the endgame (BC-106) | The same build without it (`14bca18`, before BC-107) | 10,000 nodes, 10,200 for the old build | 5,336 | 1921 / 1500 / 1915 | +0 ± 8 | Rejected | Seed 1061, seed and limits chosen before the first game. For a side with bishops on both colors of squares, all other weights unchanged. The values are the best of eight settings tried on 8,000 new games of our own (`datagen` seeds 1061 to 1064), one of them without the pair and six with a lower value for a single bishop. They lowered the error on the training games from 0.0812421 to 0.0811454, but not on the held-back ones, where it was 0.0812179 without the pair and 0.0812225 with it. 1.02 times the CPU time per node (median of 15 alternating runs of `bench 13`, from 0.95 to 1.09). `bench` would go from 194,091 to 185,659. The rest of the material table of BC-106 was not written or tried. The code is in commit `8eda4c2`. |
| 2027-01-02 | Connected pawns: 5, 6, 3 and 3 centipawns in the middlegame and 5, 5, 6 and 2 in the endgame for each pawn on its ranks 2 to 5 that another one defends or stands beside (BC-055) | The same build without it (`14bca18`, before king danger) | 10,000 nodes each | 3,720 | 1309 / 1084 / 1327 | -2 ± 9 | Rejected | Seed 5510, limits and seed chosen before the first game. The weights were fitted with `tune`, all others fixed, to 10,400 new games of our own (`datagen` seeds 551 to 554), and came out as 0 on ranks 6 and 7. The error on the games held back from the fit fell from 0.0836822 to 0.0835938, as little as for the knight outposts above. A node takes the same CPU time (two runs on one core each, medians of 15 alternating runs of `bench 15`: 0.990 and 1.002, the middle halves from 0.966 to 1.014). `bench` would have gone from 194,091 to 195,805, and all 18 hidden mates were still found. Cloud machine with 4 cores. The code is in commit `4d83a24`. |
| 2027-01-02 | Endings that are held keep 1/16 of their score: two knights, a rook against a minor piece or a far advanced pawn, and a queen against a pawn about to promote (BC-115) | The same build without it (`1a3b664`) | 10,000 nodes each | 186 | 68 / 49 / 69 | -2 ± 6 | Accepted | Seed 1150, with `--elo0 -10 --elo1 0`, a test that nothing is lost: it is there to know draws, as the blocked positions are. An earlier run without king danger (`14bca18`, seed 115) was accepted too, after 126 games. `bench` stays at 195,873, because none of its positions gets there. 1.002 times as fast by CPU cost (95% 0.989 to 1.010, 40 runs, idle cloud machine). |
| 2027-01-02 | The same, to see how often it matters (BC-115) | The same build without it (`1a3b664`) | 10,000 nodes each | 2,000 | 696 / 615 / 689 | +1 ± 2 | Fixed length | Seed 1151, with `--elo0 0 --elo1 0.0001`, which never stops early. Nearly every pair ended level. Nothing is lost, and a gain is too small to see in normal games. |
| 2027-01-02 | The same, from random endings one trade away (BC-115) | The same build without it (`1a3b664`) | 10,000 nodes each | 1,270 | 52 pairs better, 551 level, 32 worse | +5.5 ± 4.9 | Fixed time | Seed 116, 60 seconds, each start played twice with the colors swapped. Eight kinds of ending, from a script outside this repository. The first run, without king danger (`14bca18`, seed 115), gave +6.3 ± 4.8 over 1,662 games. |
| 2027-01-02 | An exact table for king and pawn against king: its draws are draws in the search, and a pawn that wins counts 300 centipawns more (BC-088, one part of the change rejected with seed 881) | The same build without it (`6ad32ba`) | 10,000 nodes each | 272 | 80 / 113 / 79 | +1 ± 9 | Accepted | Seed 882, with `--elo0 -10 --elo1 0`, a test that nothing is lost, chosen before the first game: it is there to know the ending, like the other held endings. `bench` 195,873 -> 191,423. 1.004 times the CPU time per node (median of 16 alternating runs from 0.976 to 1.031, one core, idle cloud machine). |
| 2027-01-02 | The same, from random endings one trade away (BC-088) | The same build without it (`6ad32ba`) | 10,000 nodes each | 1,364 | 35 pairs better, 637 level, 10 worse | +6.4 ± 3.3 | Fixed time | Seed 883, 60 seconds, each start played twice with the colors swapped. Nine kinds of ending, such as knight and pawn against knight, from a script outside this repository. |
| 2027-01-02 | Seeing a repetition one move early, moved to a newer `main`, with longer searches (BC-078) | The same build without it (`1a3b664`) | 100,000 nodes each | 1,982 | 585 / 784 / 613 | -5 ± 11 | Rejected | Seed 7800, limits and seed chosen before the first game, with the bounds 0 and 10. At 10,000 nodes it had +4 ± 4. 0.98 and 1.00 times the CPU time per node at depth 13 (two runs on one core each, medians of 25 alternating runs). `bench` goes from 195,873 to 197,110, and all 18 hidden mates are still found. In quiescence search the answer depends on the window, because quiet moves are not searched there, so the test that compares mirrored positions needs it off there. Cloud machine with 4 cores. The code and its tests are in commit `707519c`. |
| 2027-01-02 | The lead in pieces and pawns multiplied by a factor for the pawns of the side that has it: 32, 48, 60 and 68 64ths with none to three, 72 with more (BC-158) | The same build without it (`6ad32ba`) | 10,000 nodes each | 2,182 | 728 / 691 / 763 | -6 ± 12 | Rejected at 10,000 nodes | Seed 1911, seed and limits chosen before the first game. Meant to make the side ahead trade pieces and keep its pawns. Mobility, king danger and the drive against a bare king were not multiplied. The table was smoothed from a fit to 2,400 new games of our own, the first 600 of each of `datagen` seeds 1911 to 1914 at 5,000 nodes (SHA-256 `8feab5fb…2255`). It lowered the error a lot, and still lost: from 0.0776892 to 0.0747972 on the training games, and from 0.0769831 to 0.0730771 on the held-back ones, with `K` solved again. A factor for the phase alone gained at most a tenth of that, and was not played. 0.98 times the CPU time per node (median of 21 alternating runs of `bench 12`, from 0.96 to 1.01). `bench` would go from 195,873 to 188,737. One hidden mate, `k7/2K1RB2/8/2p5/1p6/3P2r1/8/8 w`, would need 42,619 nodes, above its limit of 24,000. One table was tried. The code is in commit `88dcb55`. Cloud machine with 4 cores. |
| 2027-01-02 | Rooks on the 7th rank, 13 centipawns in the middlegame and 16 in the endgame, with enemy pawns on that rank or the enemy king behind it (BC-055) | The same build without it (`1bb55f0`) | 10,000 nodes each | 704 | 228 / 199 / 277 | -24 ± 19 | Rejected | Seed 5570, limits and seed chosen before the first game. The match ended early, which overstates the loss. Fitted with `tune`, all others fixed, to the same 10,400 games as connected pawns. Started from 0, the fit stopped at 2 and 0, because `tune` charges for moving a weight; from a guess of 15 and 25 it gave 13 and 16, which then stayed, and a lower error on the held-back games (0.0828353 against 0.0828532). The connected pawns above, fitted again the same way, move by at most 1 centipawn. A node takes the same CPU time (medians of 25 alternating runs of `bench 14`: 1.005 and 1.001). `bench` would go from 191,423 to 190,134, and all 18 hidden mates are still found. Cloud machine with 4 cores. The code is in commit `c046b18`. |
| 2027-01-02 | The same, 15 centipawns in the middlegame and 25 in the endgame (BC-055) | The same build without it (`1bb55f0`) | 10,000 nodes, 10,100 for the old build | 1,068 | 365 / 289 / 414 | -16 ± 17 | Rejected | Seed 5571, chosen before the first game. Played by another session at the same time as the match above, without knowing of it, so it is an independent second look. The weights are those of the old branch `bc-055-rook-seventh`, not fitted: started from 0 on 10,400 other games of our own (`datagen` seeds 556 to 559), a fit with all other weights fixed stopped at -1 and -2. The error on the held-back games was 0.0751544 with 15 and 25 and 0.0750841 without the term, each with its own best `K`. 1.006 and 1.010 times the CPU time per node (two runs on one core, medians of 21 alternating runs of `bench 13`). `bench` would go from 191,423 to 191,218, and all 18 hidden mates are still found. The code is in commit `d80021b`. |
| 2027-01-02 | With only bishops on opposite colors, 60% of the classical score (BC-088, another part of the change rejected with seed 881) | The same build without it (`1bb55f0`) | 10,000 nodes each | 378 | 121 / 136 / 121 | -0 ± 8 | Rejected at 10,000 nodes | Seed 885. 0.999 times as fast by CPU cost (95% 0.982 to 1.012, idle cloud machine), and `bench` stays at 191,423. The idea behind it holds: when `main` played itself from 582 random endings with one bishop each, those on opposite colors were drawn in 52% and those on the same color in 20%, and a lead was worth about 0.6 times as much. The search seems to gain nothing from knowing it. The code is in commit 36f4c02. |
| 2027-01-02 | The same, from random endings with such bishops, a third each with nothing else, a rook each or a knight each (BC-088) | The same build without it (`1bb55f0`) | 10,000 nodes each | 414 | 23 pairs better, 163 level, 21 worse | -0 ± 12 | Fixed time | Seed 886, 50 seconds, each start played twice with the colors swapped, from a script outside this repository. |
| 2027-01-02 | Knights and rooks by the number of pawns: for each pawn on the board above ten, 9 centipawns in the endgame for a knight, and 3 and 4 for a rook, and as much less for each one below (BC-106) | The same build without it (`c877bf1`) | 10,000 nodes, 10,100 for the old build | 3,880 | 1345 / 1180 / 1355 | -1 ± 9 | Rejected | Seed 1066, seed and limits chosen before the first game. The values of knights and rooks were fitted together with it, and nothing else: knights from 356 and 280 to 353 and 291, rooks from 490 and 508 to 489 and 533. So the match tests both as one change. The best of four settings, tried on 10,000 new games of our own (`datagen` seeds 1065 to 1068, 5,000 nodes, SHA-256 of the four files joined in that order: `d68b416a…ab7e`): counting the pawns of both sides or only a side's own, each with the piece values free or fixed. It lowered the error from 0.0787339 to 0.0784539 on the training games, and from 0.0783352 to 0.0778795 on the held-back ones, and still gained nothing. Larry Kaufman's rule has rooks gain as pawns go; our games say the opposite. 1.005 times the CPU time per node (median of 21 alternating runs of `bench 13`, from 0.92 to 1.33). `bench` would go from 195,873 to 186,438, and all 18 hidden mates are still found. The code is in commit `cb27ad4`. |
| 2027-01-02 | A rook for one minor piece counts 20 centipawns more in the middlegame and 23 in the endgame than the piece values say, and for two minor pieces 21 and 5 less (BC-106) | The same build without it (`369cff9`) | 10,000 nodes, 10,200 for the old build | 1,770 | 603 / 523 / 644 | -8 ± 13 | Rejected | Seed 1069, chosen with the limits before the first game. The weights were fitted with `tune`, all others fixed, to 10,400 new games of our own (`datagen` seeds 1065 to 1068, played by `c877bf1`). The error on the games held back from the fit fell from 0.0781664 to 0.0780724, as little as for the knight outposts above. A queen for two rooks, for a rook and a minor piece, or for three minor pieces was fitted too, but came out at 0 to 3 centipawns and was left out before the match. 1.02 times the CPU time per node (two runs on one core each, medians of 21 alternating runs of `bench 13`, the middle halves from 1.01 to 1.03). `bench` would have gone from 191,423 to 199,602, and all 18 hidden mates were still found. Not tried: weights that depend on the number of pawns. Cloud machine with 4 cores. The code and its tests are in commit `83184e6`. |

#### Gains of the accepted changes

Each bar is one match from the table above: a change against the build without it. They are in the order of the log.

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#4477aa"}}}}%%
xychart-beta horizontal
    title "Elo of each change against the build without it (do not add up)"
    x-axis ["1 Tapered tables", "2 Side to move", "3 Killers, history", "4 Mobility", "5 Losing captures", "6 Passed pawns", "7 PVS", "8 Isolated pawns", "9 Rook files", "10 Four prunings", "11 Check extensions", "12 Aspiration", "13 King distance", "14 Use of the clock", "15 More depth", "16 SEE, captures", "17 Table in QS", "18 Attacked squares", "19 Time by work", "20 Corrections", "21 Shared corrections", "22 Fitted weights", "23 King danger"]
    y-axis "Elo" 0 --> 320
    bar [148, 40, 147, 35, 45, 19, 25, 15, 27, 315, 23, 39, 12, 30, 62, 57, 29, 43, 16, 21, 27, 9, 18]
```

| Bar | Change | Elo | Limit, new / old build |
|---:|---|---:|---|
| 1 | Tapered PeSTO tables (BC-054) | +148 ± 50 | 10,000 nodes |
| 2 | 10 centipawns for the side to move (BC-054) | +40 ± 22 | 3,000 nodes |
| 3 | Killers, countermoves and history (BC-043) | +147 ± 50 | 10,000 nodes |
| 4 | Mobility, limited and skipped when it cannot matter (BC-055) | +35 ± 20 | 5,000 nodes |
| 5 | Losing captures skipped or tried last (BC-044) | +45 ± 23 | 10,000 / 12,500 nodes |
| 6 | Passed pawns (BC-055) | +19 ± 14 | 5,000 / 5,250 nodes |
| 7 | Principal variation search (BC-046) | +25 ± 16 | 10,000 nodes |
| 8 | Isolated pawns (BC-055) | +15 ± 11 | 5,000 nodes |
| 9 | Rooks on open and half-open files (BC-055) | +27 ± 17 | 5,000 nodes |
| 10 | Null move, reverse futility, late move reductions, futility and late move pruning together (BC-048 to BC-051) | +315 ± 96 | 10,000 / 14,900 nodes |
| 11 | Check extensions (BC-047) | +23 ± 16 | 5,000 nodes |
| 12 | Aspiration windows (BC-045), tested for no loss | +39 ± 24 | 40,000 nodes |
| 13 | Distance of both kings to passed pawns (BC-055) | +12 ± 10 | 5,000 / 5,040 nodes |
| 14 | Using the whole share of the clock (BC-056) | +30 ± 18 | 3+0.03 |
| 15 | Several ideas for more depth (BC-144) | +62 ± 28 | 5,000 nodes |
| 16 | Skipping moves that lose material, and capture history (BC-084, BC-082) | +57 ± 26 | 10,000 / 10,600 nodes |
| 17 | Quiescence search uses the transposition table (BC-125), tested for no loss | +29 ± 21 | 40,000 / 41,600 nodes |
| 18 | Quiet history by whether the squares are attacked (BC-098); +2 ± 7 at 10,000 nodes | +43 ± 23 | 100,000 / 105,000 nodes |
| 19 | More time where the best move took little of the work, less where it took most (BC-086) | +16 ± 12 | 3+0.03 |
| 20 | Correction history (BC-083), tested for no loss; +78 ± 32 at 100,000 nodes, before bar 18 was merged | +21 ± 18 | 40,000 / 42,900 nodes |
| 21 | One correction history for all threads (BC-100), 4 threads on both sides | +27 ± 17 | 1+0.01 |
| 22 | Evaluation weights fitted to our own games (BC-063); +39 ± 21 and +39 ± 24 in two short matches with equal nodes | +9 ± 7 | 10,000 / 10,800 nodes |
| 23 | Danger to the kings (BC-107) | +18 ± 13 | 10,000 / 10,900 nodes |
| 2027-01-01 | Three results of 10 bytes in each 32-byte cluster of the table, where a position had one slot of 16 bytes (BC-077), first version, 1 MB table | The same build without it (`2c243fc`) | 40,000 nodes each | 10,002 | 3,335 / 3,537 / 3,130 | +7 ± 5 | Accepted, not added | Seed 77, `--hash 1`. Commit `41d9037`. Not safe once several threads share the table (#64), so it was written again. |
| 2027-01-01 | The same, 16 MB table | The same build without it (`2c243fc`) | 40,000 nodes each | 3,900 | 1,234 / 1,382 / 1,284 | -4 ± 8 | Undecided | Seed 770, with `--elo0 -10 --elo1 0`. Stopped because the code could no longer be merged. |
| 2027-01-01 | Three results in each 32-byte cluster of the table, where a position had one slot of 16 bytes (BC-077), safe for threads, 1 MB table | The same build without it (`c41e69b`) | 40,000 nodes, 40,600 for the old one | 4,084 | 1,392 / 1,417 / 1,275 | +10 ± 8 | Accepted | Seed 771, `--hash 1`. Commit `19abd26`. The old engine got 1.5% more nodes, because a node seemed to cost that much more (1.013 times, 95% 0.972 to 1.048). `bench` goes from 189,549 to 189,534. |
| 2027-01-01 | The same, 16 MB table | The same build without it (`c41e69b`) | 40,000 nodes, 40,600 for the old one | 4,730 | 1,462 / 1,677 / 1,591 | -9 ± 8 | Rejected at 40,000 nodes | Seed 7710, with `--elo0 -10 --elo1 0`. So the clusters help a table that is too small and seem to cost strength at the normal size. Why is not known. |
| 2027-01-01 | The same, 16 MB table, longer searches | The same build without it (`c41e69b`) | 100,000 nodes, 101,500 for the old one | 3,376 | 1,027 / 1,314 / 1,035 | -1 ± 9 | Rejected | Seed 7711. Not added: no gain at the normal size, whatever it does for a small one. The code is in commit `19abd26`. Its test runs showed that the slow test for high 50-move clocks was close to failing by chance: at depth 12 `main` (`c41e69b`) reached 9.7 times the nodes, with a limit of 10. It now uses depth 11 and more clocks, where that was 5 at most, and over 50 without BC-175. |
| 2027-01-01 | The same on a newer `main`, with longer searches (BC-097) | The same build without it (`3052783`) | 100,000 nodes each | 3,582 | 1129 / 1318 / 1135 | -1 ± 8 | Rejected | Seed 9700, chosen before the first game. The CPU time per node is the same (median of 15 alternating runs 0.999, from 0.967 to 1.029). All 18 hidden mates are found, and `bench` goes from 182,348 to 179,725. Carrying the rest of a ply on to the next position, on top of this, was written but not played, because it hardly does anything: in two middlegames searched to depth 13 it changed 27 of 66,158 reductions. Something was owed in 6,212 of them, but 3,917 of those were at depth 1 or 2, where nothing is reduced, and 2,008 were already at the largest reduction allowed. `bench` is 179,679 with it. The code is in commits `3b65ac4` and `d826ecb`. |

- **What it shows:** which changes won clearly, and by roughly how much, each in its own match.
- **What it does not show:** a rating, or a total. Every match had another opponent and often another limit, and a match that stops early overstates the gain, so the bars do not add up. The same change can also differ by limit: late move reductions alone gained 57 at 10,000 nodes and 101 at 100,000.
- **Left out:** rejected and undecided changes, which stay in the table above as they are, and accepted ones that were only meant to lose nothing and came out near 0. Where a change was tested several times, the bar is the match closest to what was merged, not the best one.
- **Against one fixed opponent** there is only the log of section 7.5: `e7e348a` beat `0aa64a2` by 104 ± 31 at 10,000 nodes and by 90 ± 29 at 50,000, with small tables. Against other engines there is one rating, in section 7.2, so no curve over time can be drawn.

### 7.2 Rating Log

One row per run of `scripts/rating.blood` (section 4.11). Margins are 95%, and do not cover how well the opponents' ratings fit our clock.

| Date | Commit | Opponents | Clock, machine | Rated games | Rating | Stockfish nodes for 50% against our 100,000 | Notes |
|---|---|---|---|---|---|---|---|
| 2027-01-01 | `2f27faf` | Stockfish 17.1, `UCI_Elo` 2200, 2400, 2600 and 2800 | 2+0.02, Xeon at 2.30 GHz, cloud machine, 3 games at once | 400 | 2647 ± 79 | 1,448 (1,206 to 1,738), 69 times fewer, 200 games | Seed 1. By level, + = −: 88 / 4 / 8, 77 / 4 / 19, 63 / 10 / 27 and 16 / 13 / 71. Alone they would mean 2582, 2630, 2731 and 2585. No losses on time. No other engines with CCRL ratings were played. |
| 2027-01-01 | `d782ae4` | Fruit 2.1 (2695), Toga II 3.0 (2846) and Glaurung 2.2 (2779), from Ubuntu 24.04 | 2+0.02, Xeon at 2.10 GHz, otherwise idle cloud machine, 3 games at once | 300 | 2922 ± 108 | 1,883 (1,465 to 2,420), 53 times fewer, 200 games, Stockfish 16 | Seed 211. By opponent, + = −: 75 / 18 / 7, 61 / 15 / 24 and 51 / 11 / 38. Alone they would mean 2983, 2981 and 2824: they disagree, so the margin is wide. No losses on time. The ratings are from CCRL 40/15, one CPU, read through a web search because the site could not be opened: two searches agree on Fruit, only one showed the other two. Not comparable with the row above: other opponents, and another Stockfish for the handicap. |
| 2027-01-02 | `2b04638` | Stockfish 17.1, `UCI_Elo` 1320, 1700, 2100, 2400, 2600, 2800, 3000 and 3190 | 3+0.03, Xeon cloud machine with 2 cores, 2 games at once | 400 | 2884 (2847 to 2925) | not measured | Lines of `suites/openings.txt`, not random ones, and a Python script outside the repository. By level, + = −: 30 / 0 / 0, 30 / 0 / 0, 39 / 1 / 0, 57 / 1 / 2, 50 / 4 / 6, 27 / 20 / 13, 11 / 15 / 34 and 6 / 4 / 50. Also 60 games against full strength, not in the rating: 0 / 1 / 59. No losses on time. Not comparable with the rows above: other openings, clock and levels. |

### 7.3 Evaluation Error Log

From `eval-report` (section 4.12), in centipawns. "±" is the 95% margin of the error.

**Baseline, 2026-12-31** (BC-162): `bench` 210,088, the file from the command in section 4.12 (SHA-256 `91d46c47…c59f6`), 50,000 nodes per position, median depth 13. 2,000 of 96,547 quiet positions and 500 of 5,146 even trades.

| Group | Positions | Games | Error | Bias |
|---|---|---|---|---|
| All | 2,000 | 1,301 | 63.5 ± 3.9 | -18.3 |
| Phase 17 to 24, middlegame | 676 | 659 | 53.4 ± 5.3 | 4.1 |
| Phase 8 to 16 | 510 | 487 | 67.0 ± 8.3 | -19.9 |
| Phase 0 to 7, endgame | 814 | 585 | 69.8 ± 6.8 | -35.9 |
| 25 to 32 pieces and pawns | 539 | 527 | 47.0 ± 4.6 | 4.5 |
| 17 to 24 | 496 | 486 | 65.1 ± 8.5 | -11.7 |
| **9 to 16 (third worst)** | 532 | 499 | 71.2 ± 7.8 | -32.0 |
| **Up to 8 (second worst)** | 433 | 319 | 72.9 ± 10.4 | -37.5 |
| Opposite-colored bishops alone | 50 | 26 | 32.3 ± 8.7, too few to judge | 3.2 |
| Opposite-colored bishops and more | 116 | 102 | 66.8 ± 19.4 | -19.8 |
| 0 or 1 blocked pawn pairs | 1,651 | 1,131 | 64.4 ± 4.4 | -18.6 |
| 2 or 3 blocked pawn pairs | 311 | 273 | 59.4 ± 8.4 | -15.7 |
| 4 or more blocked pawn pairs | 38 | 29 | 60.6 ± 35.1, too few to judge | -28.4 |
| One king exposed | 388 | 372 | 63.9 ± 10.4 | 5.5 |
| **Both kings exposed (worst)** | 161 | 154 | 85.4 ± 17.9 | 13.5 |
| Extra exchange | 220 | 180 | 68.2 ± 11.1 | -27.1 |

The margins of the three worst groups overlap with each other and with several others, so their order is not certain. In endgames the evaluation is too careful: the search gives the better side about 36 centipawns more. It also undervalues an extra exchange, by about 27.

| Even trade | Trades | Evaluation moves | Search moves | Error | Bias |
|---|---|---|---|---|---|
| All | 500 | 23.8 | 26.4 | 37.2 ± 3.8 | 6.6 |
| Pawns | 156 | 21.9 | 23.2 | 30.6 ± 5.0 | -6.0 |
| Knights and bishops | 216 | 24.1 | 25.9 | 37.6 ± 5.3 | 10.1 |
| Rooks | 72 | 22.7 | 22.5 | 36.1 ± 11.8, too few to judge | 14.0 |
| Queens | 56 | 29.6 | 42.6 | 55.8 ± 16.5, too few to judge | 18.5 |

**Judged by Stockfish 18, 2027-01-02** (BC-193): `bench` 194,091, the command in section 4.12 on commit `b524748` (SHA-256 `2ca81ca6…def0`), 50,000 nodes per position for both. 2,000 of 93,428 quiet positions and 500 of 5,210 even trades. Median depth 13 for our search and 15 for Stockfish. The points are in percent of a game; ours are from our engine as its own judge.

| Group | Error, our search | Error, Stockfish | Bias, our search | Bias, Stockfish | Points error, ours | Points error, Stockfish |
|---|---|---|---|---|---|---|
| All positions | 72.6 ± 4.0 | 119.1 ± 4.5 | -22.5 | -23.8 | 6.7 ± 0.3 | 19.3 ± 0.7 |
| Phase 17 to 24, middlegame | 59.1 ± 5.2 | 109.5 ± 7.0 | -4.7 | -32.0 | 8.1 ± 0.6 | 20.1 ± 1.1 |
| Phase 8 to 16 | 77.8 ± 9.2 | 118.3 ± 9.0 | -28.3 | -53.7 | 7.8 ± 0.8 | 17.0 ± 1.3 |
| Phase 0 to 7, endgame | 81.3 ± 7.1 | 128.3 ± 7.4 | -34.6 | 2.6 | 4.7 ± 0.4 | 20.1 ± 1.2 |
| 25 to 32 pieces and pawns | 50.1 ± 4.3 | 102.3 ± 7.1 | -0.2 | -33.3 | 7.8 ± 0.6 | 20.4 ± 1.2 |
| 17 to 24 pieces and pawns | 72.9 ± 8.3 | 121.8 ± 9.6 | -21.5 | -51.9 | 8.2 ± 0.8 | 18.4 ± 1.4 |
| 9 to 16 pieces and pawns | 82.6 ± 7.9 | 111.9 ± 7.4 | -36.0 | -37.8 | 5.9 ± 0.6 | 19.6 ± 1.3 |
| Up to 8 pieces and pawns | 88.7 ± 12.6 | 149.8 ± 12.6 | -34.5 | 45.9 | 4.4 ± 0.6 | 18.7 ± 1.7 |
| Opposite bishops alone, too few to judge | 44.8 ± 12.9 | 141.7 ± 28.9 | 8.1 | 124.5 | 2.0 ± 0.7 | 10.7 ± 4.1 |
| Opposite bishops and more | 63.1 ± 13.1 | 106.5 ± 16.9 | -29.6 | -19.7 | 6.0 ± 1.3 | 18.0 ± 2.8 |
| 0 or 1 blocked pawn pairs | 74.3 ± 4.6 | 121.0 ± 5.0 | -23.7 | -20.0 | 6.6 ± 0.4 | 19.3 ± 0.8 |
| 2 or 3 blocked pawn pairs | 67.4 ± 8.9 | 108.7 ± 9.5 | -18.9 | -45.2 | 7.1 ± 0.9 | 19.3 ± 1.6 |
| 4 or more blocked pairs, too few to judge | 33.8 ± 10.5 | 129.7 ± 37.6 | 7.3 | -0.6 | 5.2 ± 2.1 | 23.8 ± 8.7 |
| One king exposed | 72.3 ± 9.4 | 125.4 ± 10.5 | 15.6 | 13.1 | 8.5 ± 0.9 | 21.0 ± 1.6 |
| Both kings exposed | 93.6 ± 19.3 | 132.7 ± 17.4 | -30.6 | -28.8 | 9.1 ± 1.5 | 19.5 ± 2.5 |
| Extra exchange | 79.6 ± 12.9 | 136.3 ± 13.9 | -21.7 | -19.7 | 6.3 ± 1.1 | 21.6 ± 2.2 |

- **Fine to our own search, but not to Stockfish: the middlegame with most pieces on the board.** With 25 to 32 pieces and pawns our search finds the smallest error of all groups large enough to judge, 50.1 against 72.6 on average, and no bias. Stockfish finds twice that error, and that the side we prefer is better by another 33 centipawns. In expected points the group is no better than the average. Phase 17 to 24 shows the same. This fits #386, where most of our bad moves against Stockfish were in the middlegame.
- **Wrong by both:** both kings exposed, an extra exchange (undervalued by about 20) and up to 8 pieces and pawns. Our own search already pointed there.
- **Up to 8 pieces:** here the two disagree on the direction. Our search finds the evaluation too careful by 35 centipawns, Stockfish too generous by 46. In points Stockfish finds it too careful again, so part of this is only the scale of the scores.
- **No group is clearly the worst.** The margins of the largest errors overlap, in centipawns and in points, so no single issue gets priority from this.
- **Limits:** one file, and 50,000 nodes for Stockfish, which is not the truth either. Every error against Stockfish is larger partly because its scores and chances are on another scale, so only the order of the groups means something.

| Even trade | Error, our search | Error, Stockfish | Bias, our search | Bias, Stockfish |
|---|---|---|---|---|
| All even trades | 40.2 ± 3.6 | 48.1 ± 4.6 | 0.8 | 11.0 |
| Pawns | 39.1 ± 5.9 | 50.0 ± 8.1 | -8.6 | 1.0 |
| Knights and bishops | 38.9 ± 5.8 | 48.4 ± 7.0 | 14.0 | 25.3 |
| Rooks, too few to judge | 40.8 ± 10.2 | 34.7 ± 8.0 | -8.6 | -5.1 |
| Queens, too few to judge | 48.0 ± 11.5 | 59.6 ± 19.2 | -3.1 | 14.7 |

### 7.4 Tactical Log

Solved positions with 100,000 nodes each (section 4.13).

| Date | Commit | `suites/lichess.epd` | WAC | Notes |
|---|---|---|---|---|
| 2026-12-31 | `4f961a2` | 264 of 300 | 252 of 300 | The baseline. WAC is `tests/wacnew.epd` of Arasan, with corrected solutions, SHA-256 `9bfb7b42...` |
| 2027-01-01 | `7dac46b` | 258 of 300 | 248 of 300 | The same WAC file. Fewer than the baseline on both suites, mostly because of BC-144 (see below). A match, not this, says which engine is stronger. |
| 2027-01-01 | `8dcc509` | 262 of 300 | not measured | Quiet history by attacked squares (BC-098), against 258 for the build without it, `098cd70`. |
| 2027-01-01 | `8cc1f7f` | 267 of 300 | not measured | `main` with correction history (BC-083), as many as before BC-144. What raised the score was not tested. `suites/themes.epd`: 1,238 of 1,325. |

#### Misjudged positions (BC-194)

`suites/misjudged.epd`, 162 positions, the default table, by the engine that made the suite (`b524748`, 2027-01-02):

| Nodes | Baseline | With king danger (BC-107, `1a3b664`) |
|---|---|---|
| 100,000 | 32 of 162 (19.7%) | 54 (33.3%) |
| 1,000,000 | 28 of 162 (17.2%) | 60 (37.0%) |
| 5,000,000 | 0 of 162, as the suite was chosen | 61 (37.7%) |

- **Do not read the last row as 61 gained.** The positions were chosen because this one search failed them, so any difference solves some. The baseline engine itself solves 16 with 4,000,000 nodes, 19 with 6,000,000, and 44 with 5,000,000 and a table of 64 MB. King danger solves more than each of these, which fits the match it won, but how much of the 61 it caused is not known.
- **Compare with those numbers,** or compare two later engines, neither of which the suite was chosen with.

- **Where they come from:** 200 games at 2+0.02 against Stockfish 18, seed 387, of which we lost 195 and drew 5. In those 195, 620 of our moves cost about 8% or more of expected score by a quick search. 162 of these positions, from 115 games, passed every later check. The worst of the moves to avoid costs a median of 25% by Stockfish's odds.
- **Mostly early in the game:** half of them are at move 12 or before, after 8 random plies, so openings that nobody would choose weigh heavily. Positions of one game can be alike, and count separately.
- **Not every one is a fault of the evaluation alone.** In some, pruning may hide the answer even from 5,000,000 nodes. This was not looked into.
- **To run again** before and after net 1 (#168). It is a hint only: a change is still accepted by its match.

**From normal openings (BC-195):** `suites/misjudged-openings.epd`, 49 positions, the default table, by the engine that made the suite (`e188cdb`, which searches like `2b04638`):

| Nodes | Solved |
|---|---|
| 100,000 | 2 of 49 (4.0%) |
| 1,000,000 | 5 of 49 (10.2%) |
| 5,000,000 | 0 of 49, as the suite was chosen |

- **Where they come from:** the 460 games of 2027-01-02 in section 7.2. Full-strength Stockfish 17.1 scored the positions of 420 of them with 80,000 nodes each. A sample of the moves that cost 15% or more was searched again. In 58 positions every search from 100,000 to 5,000,000 nodes chose a bad move, and 49 of them passed the same checks as `misjudged.epd`, with 10,000,000 nodes for Stockfish.
- **The first two rows are low by construction too,** because positions solved at any of these numbers of nodes were mostly left out.
- **What the games showed:** of 164 losses, 133 first fell below 30% of expected score with most pieces still on the board, half of all by about move 14.

#### By theme (BC-185)

Commit `7a46538`, `suites/themes.epd`, 100,000 nodes, the default table. Solved 1,237 of 1,325 (93.4%):

| Solved | Themes |
|---|---|
| 37 of 50 | `sacrifice` |
| 39 of 50 | `quietMove` |
| 40 of 50 | `clearance` |
| 43 of 50 | `advancedPawn` |
| 44 of 50 | `attraction` |
| 45 of 50 | `enPassant` |
| 46 of 50 | `discoveredCheck`, `interference`, `backRankMate` |
| 47 of 50 | `defensiveMove`, `kingsideAttack` |
| 48 of 50 | `capturingDefender`, `xRayAttack`, `discoveredAttack`, `doubleCheck`, `pin`, `skewer` |
| 49 of 50 | `intermezzo`, `exposedKing`, `fork`, `deflection`, `trappedPiece`, `zugzwang` |
| 25 of 25 | `smotheredMate` |
| 50 of 50 | `hangingPiece`, `promotion`, `underPromotion` |

- **Three themes are clearly the weakest:** `sacrifice`, `quietMove` and `clearance`. The chance that a theme does this badly if it were as easy for the engine as all the others together is below 0.0001 for `sacrifice`, 0.00026 for `quietMove`, 0.0011 for `clearance` (Fisher's exact test, one-sided). With 27 themes, only values below 0.002 are clear on their own.
- **A second sample agrees:** in 1,306 puzzles rated 2200 to 2800, chosen in the same way, the same three are among the worst four, with 37, 38 and 42 of 50. The two samples share some puzzles, so this is support and not proof.
- **A likely cause, not tested:** the key move often gives something away or is quiet, and the parts of BC-144 below prune or reduce such moves. #322 has the follow-up.
- **The other themes cannot be told apart** with 50 puzzles each.

#### What each part of BC-144 costs (BC-183)

BC-144 made the search two plies deeper and lost the most positions of any change (#322). On `a491b74`, which also solves 258 and 248, each of its parts was turned off alone, with 100,000 nodes and 16 MB. "Fresh" is 1,101 other puzzles, from the first 20,000 lines of the Lichess file: rated 2200 or more, with a deviation of at most 100, a popularity of 75 or more, at least 100 plays and no mate in one. In brackets: positions won and lost against `a491b74`.

| Turned off | WAC, of 300 | `suites/lichess.epd`, of 300 | Fresh, of 1,101 | All, net | p |
|---|---|---|---|---|---|
| Nothing | 248 | 258 | 950 | | |
| Delta pruning | 258 (+12 −2) | 262 (+7 −3) | 959 (+22 −13) | +23 | 0.004 |
| Narrow window from depth 3, not 5 | 250 (+6 −4) | 260 (+3 −1) | 964 (+21 −7) | +18 | 0.008 |
| One ply less without a table move | 254 (+13 −7) | 261 (+12 −9) | 969 (+42 −23) | +28 | 0.008 |
| Check extensions only near the leaves | 257 (+14 −5) | 262 (+11 −7) | 963 (+37 −24) | +26 | 0.011 |
| Razoring | 255 (+9 −2) | 260 (+3 −1) | 959 (+20 −11) | +18 | 0.011 |
| One more ply off quiet moves where a capture is best | 252 (+9 −5) | 263 (+8 −3) | 962 (+28 −16) | +21 | 0.015 |
| Stronger late move reductions | 251 (+13 −10) | 261 (+7 −4) | 955 (+38 −33) | +11 | 0.33 |
| Root moves keep half their depth | 245 (+8 −11) | 258 (+7 −7) | 963 (+26 −13) | +10 | 0.29 |
| Only taking back after 4 plies of quiescence search | 251 (+7 −4) | 259 (+5 −4) | 951 (+15 −14) | +5 | 0.57 |
| Only captures in check once one way out holds | 247 (+4 −5) | 259 (+3 −2) | 949 (+13 −14) | −1 | 1.00 |
| All of them | 269 (+24 −3) | 267 (+16 −7) | 984 (+52 −18) | +64 | below 0.001 |

- **How large a difference means something:** p is the chance of a split at least this uneven if winning and losing a position were equally likely (sign test). Eight tiny changes, such as a margin of 81 instead of 80, moved up to 16 of the 600 suite positions and the total by at most 3. As a rule, the net must be above twice the square root of the positions that changed. With ten parts tested, only p below 0.005 is clear on its own: that is delta pruning. All rows share one baseline, so an unlucky one would make every part look costly.
- **No single part is to blame.** Six parts cost 18 to 28 of the 1,701 positions each, and four show no clear cost. Together they explain the loss: with all of them off, the suites are back at or above the 264 and 267 from before BC-144.
- **What is hidden:** razoring hides quiet keys such as `Qd2` in WAC.073 and `Bh6` in WAC.169. Extending every check finds sacrifices that give check, such as `Rxh7+` in WAC.213 and `Re8+` in WAC.250. Seven of the nine WAC positions that razoring hides are also solved without delta pruning. Razoring leaves captures to quiescence search, and so far behind alpha delta pruning skips many of them, even those that give check.

Exceptions tried, chosen by looking at the lost positions. The first two were played in matches and did not win them, so none is in the engine:

| Exception | WAC | `suites/lichess.epd` | Fresh | All, net | p |
|---|---|---|---|---|---|
| No delta pruning of captures that give check, and razoring only up to depth 2 | 253 (+8 −3) | 263 (+9 −4) | 963 (+25 −12) | +23 | 0.004 |
| No delta pruning in the first ply of quiescence search | 254 (+11 −5) | 262 (+6 −2) | 959 (+22 −13) | +19 | 0.018 |
| Delta margin of 300 instead of 120 | 255 (+10 −3) | 262 (+5 −1) | 955 (+22 −17) | +16 | 0.048 |
| No delta pruning of captures that give check | 252 (+7 −3) | 260 (+6 −4) | 959 (+18 −9) | +15 | 0.040 |
| The first ply and the checks together | 254 (+11 −5) | 259 (+4 −3) | 958 (+23 −15) | +15 | 0.072 |
| No delta pruning in a quiescence search that razoring started | 249 (+3 −2) | 263 (+7 −2) | 951 (+6 −5) | +7 | 0.23 |
| The same, only in its first ply | 250 (+4 −2) | 263 (+6 −1) | 950 (+5 −5) | +7 | 0.21 |

On the two suites alone, these gained at most 6 positions net: checks extended up to depth 4 or 6, in the main line, or with only one way out; razoring only up to depth 1 or 2. A delta margin of 200 did too. The first row above was then played in two matches at 10,000 nodes, with -5 ± 11 and -5 ± 4 Elo (section 7.1), so it is probably a small loss there. Its gain in tactics was also smaller on other puzzles: on `57cdf3d`, with captures that lose material still pruned, it solved 1,248 instead of 1,237 of 1,325 puzzles sorted by theme (#338; +22 −11), and 261 instead of 262 of `suites/lichess.epd` (+2 −3). That is +10 net, with p = 0.14. On `8cc1f7f`, which has correction history, even less is left: 265 instead of 267 of `suites/lichess.epd` (+3 −5) and 1,246 instead of 1,238 of the themes (+19 −11), which is +6 net, with p = 0.42. A match there at 100,000 nodes gave +1 ± 8 Elo and rejected it. The options are on the branch `bc-183-experiment`, for a tuning build (section 4.19).

Counted again on `aa2244d`, which has correction history, with 100,000 nodes and 16 MB. In brackets: positions won and lost against `aa2244d`. "Weakest" is how many of the 150 puzzles with the themes `sacrifice`, `quietMove` and `clearance` are solved.

| Setting | `suites/lichess.epd`, of 300 | `suites/themes.epd`, of 1,325 | Both, net | p | Weakest |
|---|---|---|---|---|---|
| Nothing changed | 267 | 1,238 | | | 121 |
| No delta pruning in the first ply of quiescence search | 264 (+4 −7) | 1,256 (+22 −4) | +15 | 0.020 | 125 |
| No delta pruning | 264 (+5 −8) | 1,254 (+24 −8) | +13 | 0.072 | 125 |
| Delta margin of 200 instead of 120 | 262 (+3 −8) | 1,253 (+22 −7) | +10 | 0.15 | 122 |
| Delta margin of 300 | 268 (+5 −4) | 1,239 (+16 −15) | +2 | 0.88 | 117 |
| No delta pruning in a quiescence search that razoring started | 267 (+2 −2) | 1,245 (+12 −5) | +7 | 0.19 | 122 |
| Razoring only up to depth 2 | 265 (+1 −3) | 1,243 (+10 −5) | +3 | 0.65 | 122 |
| Razoring margin of 200 instead of 150 | 267 (+4 −4) | 1,236 (+9 −11) | −2 | 0.85 | 120 |
| Checks extended up to depth 4 | 265 (+6 −8) | 1,242 (+19 −15) | +2 | 0.89 | 116 |
| Checks extended up to depth 6 | 265 (+5 −7) | 1,247 (+24 −15) | +7 | 0.40 | 121 |
| Every check extended | 267 (+8 −8) | 1,253 (+30 −15) | +15 | 0.072 | 120 |
| No ply less without a table move | 267 (+7 −7) | 1,248 (+26 −16) | +10 | 0.23 | 118 |
| No extra ply off quiet moves where a capture is best | 266 (+9 −10) | 1,234 (+13 −17) | −5 | 0.57 | 117 |

- **Nothing is clear any more.** With 12 settings tested, only p below 0.005 would be. No setting solves many more of the three weakest themes either.
- **The best one lost its match.** No delta pruning in the first ply was played although its p is not below 0.005, because no match had tested it: -6 ± 12 Elo at 100,000 nodes (section 7.1).

### 7.5 Low-Node Log

The profiles of section 4.18. Elo is against the reference build `0aa64a2`, with a 95% margin.

| Date | Commit | Profile | `suites/lichess.epd` | WAC | Games | + = − | Elo | Notes |
|---|---|---|---|---|---|---|---|---|
| 2027-01-01 | `0aa64a2` | 10,000 nodes, 1 MB | 228 of 300 | 227 of 300 | does not apply | does not apply | does not apply | The reference. |
| 2027-01-01 | `0aa64a2` | 50,000 nodes, 4 MB | 256 of 300 | 258 of 300 | does not apply | does not apply | does not apply | The reference. |
| 2027-01-01 | `e7e348a` | 10,000 nodes, 1 MB | 230 of 300 | 202 of 300 | 400 | 210 / 96 / 94 | +104 ± 31 | Seed 116. |
| 2027-01-01 | `e7e348a` | 50,000 nodes, 4 MB | 255 of 300 | 238 of 300 | 400 | 186 / 129 / 85 | +90 ± 29 | Seed 1160. |

WAC is the file of section 7.4. With both profiles, `e7e348a` solves about 20 fewer of its positions than the older reference, but about as many of the Lichess ones. With 100,000 nodes, most of the loss came with BC-144 (section 7.4).

The size of the table hardly matters for the suites, where each position is a new game. `e7e348a` solves:

| Nodes | Suite | 1 MB | 2 MB | 4 MB | 16 MB |
|---|---|---|---|---|---|
| 10,000 | Lichess | 230 | 229 | 229 | 229 |
| 10,000 | WAC | 202 | 203 | 203 | 203 |
| 50,000 | Lichess | 257 | 257 | 255 | 256 |
| 50,000 | WAC | 238 | 240 | 238 | 239 |

In a game the table also keeps what earlier moves found, so this does not show that a small table costs no strength there.

### 7.6 Client Log

Complete games in an outside UCI program (BC-039). `scripts/match.py` is not one: it gets the chess rules from our engine.

**Setup:** FastChess 1.8.3-alpha, the official Linux build, which checks every move with its own rules. Engine `5c60359` built with `--opt 3 --lto full`, under Linux (WSL) on a Ryzen 5 3500 with 6 threads. 16 MB of hash, default `Move Overhead`, two games at once. The weak opponent is Stockfish 19 with `UCI_Elo` 1320. The openings are 8 random legal moves from seed 39, 10 of them at 1+0.01 and the first 5 of those at 10+0.1, each played with both colors. No engine was restarted after a fault, no time margin was given and no game was decided early. Other programs kept the computer overloaded: the load was 8.6 to 13.7.

| Date | Opponent | Clock | Games | + = − | Our moves | Illegal moves | Crashes, hangs, missing answers | Our losses on time |
|---|---|---|---|---|---|---|---|---|
| 2026-12-31 | Itself | 1+0.01 | 20 | 5 / 7 / 8 | 3,108, both sides | 0 | 0 | **2** |
| 2026-12-31 | Stockfish at 1320 | 1+0.01 | 20 | 20 / 0 / 0 | 541 | 0 | 0 | 0 |
| 2026-12-31 | Itself | 10+0.1 | 10 | 1 / 2 / 7 | 1,832, both sides | 0 | 0 | 0 |
| 2026-12-31 | Stockfish at 1320 | 10+0.1 | 10 | 10 / 0 / 0 | 239 | 0 | 0 | 0 |

- **The two losses on time** were by 7 and 5 ms, with 60 and 54 ms on the clock before the move. The engine's last `info` came 4 and 2 ms into the search by its own clock, and `bestmove` 53 and 62 ms after that line. Its limit for the first of these moves was 7 ms, and it looks at the clock every 1,024 nodes.
- **The likely cause is the busy computer.** The first of the two searches was repeated 1,080 times at a load of 12. It never took more than 44 ms, and in the slowest six Linux counted 21 to 34 ms of waiting for a free core. `Move Overhead` covers 30 ms. A stall as long as the two in the games was not seen again. Stockfish lost one of its games at 10+0.1 on time as well, by 6 ms. The same games were not repeated on a quiet computer, so this is not proven.
- **On a busy computer**, raise `Move Overhead` or use a slower clock than 1+0.01.
- **A warning that is not a fault:** in 2% of our moves or less, FastChess noted that `bestmove` was not the first move of the last line shown. If time runs out during a depth that has already found a better move, the engine plays that move (section 4.7) without another `info` line.
- **`fastchess --compliance`** passes all 40 steps.
- **Not tested:** a client with a board on the screen.

**On Windows:** FastChess 1.8.3-alpha, the official Windows build, on the same PC. Engine `c41e69b`, built with Blood 0.0.28 and `--opt 3 --lto full`. 16 MB of hash, default `Move Overhead`, one game at a time, while a match with five games at once ran beside it. The weak opponent is the same engine with `nodes=100`. The openings are the positions of `suites/lichess.epd`, each played with both colours. These are tactical positions, so the games are short.

| Date | Opponent | Clock | Games | + = − | Plies, both sides | Illegal moves | Crashes, hangs, missing answers | Our losses on time |
|---|---|---|---|---|---|---|---|---|
| 2027-01-01 | Itself | 1+0.01 | 20 | 9 / 3 / 8 | 1,304 | 0 | 0 | 0 |
| 2027-01-01 | Itself, 100 nodes | 1+0.01 | 20 | 20 / 0 / 0 | 554 | 0 | 0 | 0 |
| 2027-01-01 | Itself | 10+0.1 | 20 | 10 / 0 / 10 | 1,296 | 0 | 0 | 0 |
| 2027-01-01 | Itself, 100 nodes | 10+0.1 | 20 | 20 / 0 / 0 | 542 | 0 | 0 | 0 |

`fastchess --compliance` passes all 40 steps on Windows too.

The games are not in the repository. To play such a set, with any EPD file of openings:

```bash
fastchess -engine cmd=./bloodchess name=a -engine cmd=./bloodchess name=b -each tc=1+0.01 option.Hash=16 \
  -rounds 10 -repeat -concurrency 2 -openings file=openings.epd format=epd \
  -pgnout file=games.pgn -log file=games.log level=trace engine=true
```

**Pondering and analysis on Linux** (BC-068, section 4.22): engine `c877bf1`, built with Blood 0.0.28 and `--opt 3 --lto full`, on a cloud machine with 4 cores.

*Pondering:* `cutechess-cli` 1.5.1, built from its source at `5e84232`, which checks every move with its own rules. 16 MB of hash, default `Move Overhead`, two games at a time, with a package install or a starting Scid beside some of them. The openings are the first positions of `suites/lichess.epd`, each played with both colors. Results are for the engine named first.

| Date | Opponent | Who ponders | Clock | Games | + = − | Moves, both sides | `ponderhit` | `stop` while pondering | Early, missing or illegal answers | Losses on time |
|---|---|---|---|---|---|---|---|---|---|---|
| 2027-01-02 | Itself | Both | 1+0.01 | 20 | 10 / 3 / 7 | 1,721 | 886 | 365 | 0 | 0 |
| 2027-01-02 | Itself | Only the first | 1+0.01 | 20 | 8 / 5 / 7 | 1,869 | 533 | 234 | 0 | 0 |
| 2027-01-02 | Itself | Both | 10+0.1 | 6 | 3 / 0 / 3 | 407 | 228 | 71 | 0 | 0 |

- **After `stop`** the answer came within 15 ms, and in half of the cases within 1 ms.
- **This says nothing about strength:** 20 games are far too few to show what pondering gains.

*Analysis with `MultiPV`:* Scid 4.7.4, the Ubuntu package, which has a board and analyzes with `go infinite`. It ran on a virtual screen, operated by a script and checked on screenshots.

- With `MultiPV` 4 and 6 it lists that many lines, best first for the side to move, also for Black. With one legal move there is one line.
- Stepping through the game and changing the number of lines during the analysis, from 4 to 6 and down to 1, both work. Scid writes the option as `MultiPv`.
- **The record of one session**, checked with python-chess: 18 searches, each answered after `stop`, and 1,346 lines without an illegal move, a move listed twice at a depth, a missing line or a wrong order.

To repeat the first set:

```bash
grep -v '^#' suites/lichess.epd > openings.epd
cutechess-cli -engine name=a cmd=./bloodchess -engine name=b cmd=./bloodchess -each proto=uci tc=1+0.01 option.Hash=16 ponder \
  -rounds 10 -games 2 -repeat -concurrency 2 -openings file=openings.epd format=epd order=sequential \
  -pgnout games.pgn -debug all > games.log
```

**Not tested:** pondering in a client with a board, and either of these on Windows.

### 7.7 Mating Log

Won endings against a bare king, played out (BC-182). White has the pieces named, moves first and is our engine.

**Setup:** 50 random positions per ending, seed 321, the same for every row. White always has a move after which nothing can be taken. 20,000 nodes per move for both sides, 16 MB of hash, under Linux (WSL). Only a mate counts as won. A game is a draw after 50 moves, at the third repetition or when a piece is lost. The term's numbers were chosen with seed 1, before this seed was played with them. The script is not in the repository.

**Before** is `a491b74`, **after** is the same with the bonus for driving the bare king (section 4.5).

| Black is | White is sent | Build | Queen | Rook | Two bishops | Bishop and knight |
|---|---|---|---:|---:|---:|---:|
| Stockfish 19 | The whole game | Before | 50 | 45 | 49 | 2 |
| | | After | **50** | **50** | **50** | **50** |
| `a491b74` | The whole game | Before | 50 | 33 | 49 | 20 |
| | | After | **50** | **50** | **50** | **50** |
| Stockfish 19 | Only the position | Before | 41 | 38 | 41 | 1 |
| | | After | **50** | **50** | **50** | 46 |
| Stockfish 19, and White has a made-up net | The whole game | Before | 6 | 7 | 6 | 0 |
| | | After | **50** | **50** | **50** | **50** |

- **Only the position** means no `moves` after the FEN, so the engine cannot see that it repeats. All its draws with queen, rook or two bishops were repetitions. With the whole game, as GUIs send it, most draws were by the 50-move rule.
- **With a net** these endings are left to the classical evaluation, plus 2,000 centipawns so that reaching one stays attractive. Adding only the bonus to the net's score was tried first and won 9, 10, 11 and 0 of 50, because the noise of that net hid it. The net has random weights and knows no chess. Sent only the position, the engine with this net won 50, 50, 49 and 47. No trained net was tested.

**Won positions from real games** (BC-197): `suites/conversion.epd`, 52 positions from 34 games, 100,000 nodes per move for both sides, against Stockfish 17.1 at full strength.

| Date | Side that is winning | Won | Drawn | Lost |
|---|---|---:|---:|---:|
| 2027-01-02 | `e188cdb` | 3 | 31 | 18 |
| 2027-01-02 | Stockfish 17.1, as a check of the suite | 44 | 8 | 0 |

- **Chosen because we failed:** each position is from a game we did not win, so our number is low by construction, and Stockfish judged which positions are won. Compare later engines with each other, not with 52.
- **Many are not simple endings:** they need a plan or one exact move, and several are won only by that move.

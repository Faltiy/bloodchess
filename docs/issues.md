# bloodchess — Comprehensive Issues & Engineering Backlog

> **Status:** Living backlog v0.4 (full overlap audit + missed gaps added)  
> **Repository:** `Faltiy/bloodchess` (public)  
> **Language:** Blood `v0.0.28` (pre-alpha; Windows `x86_64-pc-windows-msvc` is experimental)  
> **Last Updated:** 2027-01-01

This document captures the engineering issues that take `bloodchess` from its first scaffold to a verified, rock-solid, club-level UCI chess engine — plus polish and v2 stretch goals. Each one has a GitHub Issue on `Faltiy/bloodchess`, which shows whether it is still open.

---

## Legend

### Priorities
| Priority | Meaning |
|---|---|
| `P0` | **Blocker / Core Correctness** — required for a working, legal, crash-free milestone |
| `P1` | **Essential** — required for club-level play, clean UCI behavior, or reliable verification |
| `P2` | **Strength & Optimization** — measurable Elo, NPS, or DX improvements |
| `P3` | **Polish & Docs** — retrospective, packaging, release readiness |
| `P4` | **Stretch / v2** — optional post-v1 ambitions |

### Suggested Labels (maps to GitHub labels)
`toolchain`, `bug`, `enhancement`, `documentation`, `testing`, `perf`, `architecture`, `uci`, `movegen`, `search`, `eval`, `tt`, `blood-dx`, `good first issue`

---

## Critical Path

```mermaid
flowchart LR
    M0["M0: Toolchain & Scaffold\n(BC-001..BC-008)"] --> Types["Types, Bitboards & Attacks\n(BC-009..BC-016)"]
    Types --> Board["Zobrist, Board & FEN\n(BC-017..BC-022)"]
    Board --> Movegen["MoveGen & Perft Suite\n(BC-023..BC-026)"]
    Movegen --> Rules["Draw Rules & UCI Move Parse\n(BC-027..BC-028)"]
    Rules --> BasicSearch["Basic Eval, AB, QS\n(BC-029..BC-032)"]
    BasicSearch --> UCI["UCI Loop, Async Stop & Tests\n(BC-033..BC-040)"]
    UCI --> TT["TT, Ordering & SEE\n(BC-041..BC-044)"]
    TT --> AdvSearch["PVS, NMP, LMR & TM\n(BC-045..BC-056)"]
    AdvSearch --> Tuning["SPRT, Profiling & Polish\n(BC-057..BC-062)"]
    Tuning --> Stretch["v2 Stretch\n(BC-063..BC-068)"]
```

---

## At-a-Glance Summary

| Milestone | ID Range | Count | Focus |
|---|---|---|---|
| **M0 — Toolchain, Scaffold & Docs** | `BC-001` – `BC-008` | 8 | Native build gate, stub fixes, doc/stdlib drift, CI & bench scaffold |
| **M1 — Board, Attacks & Move Generator** | `BC-009` – `BC-026` | 18 | Core types, plain magics, Zobrist, FEN, make/unmake, legal movegen, perft |
| **M2 — Playable Engine & UCI Protocol** | `BC-027` – `BC-040` | 14 | Draws, eval stub, AB/QS, byte-safe UCI loop, async `stop`, mocked tests, GUI check |
| **M3 — Strength, TT, Eval & Tuning** | `BC-041` – `BC-060` | 20 | TT, move ordering, SEE, PVS, NMP, LMR, PeSTO, positional terms, TM, SPRT, profiling |
| **M4 — Polish & Stretch Goals** | `BC-061` – `BC-068` | 8 | Retrospective, packaging, Texel, Lazy SMP, Wasm, NNUE, Syzygy/book/ponder/MultiPV |
| **Stockfish & Torch Study Additions** | `BC-069` – `BC-095` | 27 | `StateInfo`, pin-aware gen, fancy magics, `bench` signature, `MovePicker`, clustered TT, cuckoo, singular/ProbCut, continuation/capture/correction histories, datagen/SPSA, cache/oracle tooling |
| **Top-Engine Specialty Study** | `BC-096` – `BC-119` | 24 | `Reckless`/`PlentyChess`/`Viridithas`/`Caissa`, `lc0`, `Komodo Dragon`, `Fruit`/`Texel`/`Crafty`, `Shredder`/`HIARCS`/`Fritz` — fail-soft, fractional depth, threat history, WDL contempt, Kaufman imbalances, eval trace, Texel holdout, endgame rules, low-node bench, search stats, UCI fuzz |
| **Missed-Gap Audit Additions** | `BC-120` – `BC-141` | 22 | Legal EP Zobrist, Windows 1 MB stack guard, `searchmoves`, `setoption` compliance, abort safety, `qsearch` TT, PV safety/bounds, halfmove/castling, mate stop, delta pruning, history aging, EPD/SAN, `i16` clamping, signals, versioning, outposts/trapped pieces, TC rollover, bench hygiene, `excluded_move` TT guard, Blood upgrade policy, licensing |
| **Neural Net Training** | `BC-142` – `BC-154` | 13 | Soft node limit, viriformat files, label quality, data generation runs, dataset checks, bullet trainer, weight loading, exactness tests, accumulators, net 1, net testing rules, score scale, later nets |
| **Evaluation Research Gaps** | `BC-155` – `BC-162` | 8 | 50-move scores in the table, one adjusted evaluation, color-symmetric search, material scaling, evaluation doubt, optimism, false mates, evaluation error report |
| **Where Stockfish Is Weak** | `BC-163` – `BC-165` | 3 | Mates and zugzwangs hidden by pruning, blocked positions and fortresses, real rating and distance to Stockfish |
| **Same Search, Less Time** | `BC-166` – `BC-170` | 5 | Honest `bench` timing, full link-time optimization, cheaper evaluation, legality and check tests, all with the same node count |
| **Attribution** | `BC-171` | 1 | Credit Claude Code in the README, not as a contributor |
| **Top-Engine Study, December 2026** | `BC-172` – `BC-181` | 10 | Longer test matches, matches that can be continued, training games with a net, hash table near the 50-move limit, mate distance, four search ideas, larger nets, Chess960, documents, overview |
| **Measured Weaknesses, January 2027** | `BC-182` – `BC-185` | 4 | Winning simple endgames in fast games, tactics lost since BC-144, caution in endgames, puzzles sorted by theme |
| **Full Review, January 2027** | `BC-186` – `BC-191` | 6 | Correction keys in Chess960, fuzzing Chess960, slow tests and Windows in CI, interrupting `perft`, refused FENs, endgame tables with 5 men |
| **More Nodes per Second** | `BC-192` | 1 | Less avoidable work in the search, with the same node count |
| **Judged by Stockfish, January 2027** | `BC-193` | 1 | The evaluation error report with another engine's scores |
| **Gauntlet Against Stockfish, January 2027** | `BC-195` – `BC-197` | 3 | Misjudged positions from normal openings, rating games from normal openings, winning won positions |

---

## History: Findings in the First Scaffold (`daa84e7`)

> **History:** this describes the repository before BC-001 was started, not the current code. BC-002, BC-003, BC-004, BC-006, BC-007 and BC-035 dealt with these findings.

Inspecting the repository against the locally installed Blood `v0.0.27` toolchain (`%LOCALAPPDATA%\Programs\Blood\bin\blood.exe` and `share\blood\`) turned up concrete discrepancies immediately:

1. **Doc/stdlib drift:** `AGENTS.md` and `docs/writeup.md` do not mention that `std.u64.clear_lowest` already exists in `std.sig`, that `blood bench` rejects functions with `needs`/`fails`/`requires`, that **release builds keep overflow checks** by default, or that `str.push_byte` is ASCII-only (trapping with `requires_violation` on non-ASCII bytes).
2. **`src/main.blood` stub issues:**
   - Prints `uci_banner()` unconditionally on startup and exits `0` instead of reading `uci` from stdin.
   - `pub fn main() -> u8 fails { std.sys.IoError }` leaves I/O errors uncaught (exiting `1` with `blood failure:` instead of handling broken pipes cleanly).
3. **No non-blocking stdin poll in `std.sys.Stdio`:** `std.sys.Stdio.read_in(mut into: std.bytes.Bytes)` is byte-buffer based and blocking, with no built-in non-blocking poll/peek API. Async `stop` / `quit` during search must be designed explicitly (`BC-035`).
4. **No `tests/` directory, CI workflow, or `bench_*` functions yet.**

---

## Milestone 0 — Toolchain, Scaffold & Repo Health

### BC-001 — Verify Blood `v0.0.27` native Windows build & prerequisite toolchain
- **Priority:** `P0` | **Labels:** `toolchain`, `blood-dx` | **Depends on:** None
- **Scope:**
  - Verify `blood --version` reports `0.0.27` on PATH (currently installed at `%LOCALAPPDATA%\Programs\Blood\bin\blood.exe`, not yet verified on PATH in all shells).
  - Verify Clang 16+, `lld-link.exe`, Visual Studio C++ Build Tools (desktop C++ workload), and Windows 10/11 SDK are installed and discoverable.
  - Record exact tool versions and CPU target (`BLOOD_CPU`: `x86-64-v3` default vs `native` vs `generic`).
  - Run the full verification gate inside the repo: `blood test`, `blood check`, `blood lint`, `blood build main -o bloodchess.exe`.
  - Document any Blood `v0.0.27` cache/lock path issues (e.g., `%LOCALAPPDATA%\blood\cache\v1\locks` permissions in restricted shells).
- **Acceptance Criteria:**
  - All 4 commands exit `0` and produce a runnable `bloodchess.exe`.
  - Tool versions and setup notes recorded in `README.md` or `docs/writeup.md`.

### BC-002 — Fix `src/main.blood` unconditional banner output
- **Priority:** `P0` | **Labels:** `bug`, `uci` | **Depends on:** `BC-001`
- **Scope:**
  - Currently `src/main.blood` immediately prints `id name bloodchess 0.0.1\nid author Faltiy\nuciok\n` and exits `0` without reading stdin.
  - UCI engines must stay silent until receiving `uci` (or a debug command) on stdin; GUIs choke or desync on unsolicited startup output.
  - Temporarily move the banner behind `uci` parsing (or clearly mark the stub until `BC-034` wires the real loop).
- **Acceptance Criteria:**
  - Launching `bloodchess.exe` with no input does not emit `uciok` prematurely; sending `uci\n` yields the banner.

### BC-003 — Handle `IoError` and broken pipe cleanly in `main()`
- **Priority:** `P1` | **Labels:** `bug`, `uci`, `blood-dx` | **Depends on:** `BC-001`
- **Scope:**
  - `src/main.blood` declares `pub fn main() -> u8 fails { std.sys.IoError }`. Per Blood's `effects.md`, uncaught failures print `blood failure:` and exit `1`.
  - Wrap root execution in `try { ... } catch { e => ... }` using `std.sys.Stdio.eprintln(...)` for unexpected errors, and handle stdout broken pipe via `std.sys.Stdio.write_out_or_broken_pipe(bytes)` so GUI disconnects exit cleanly (`0`).
- **Acceptance Criteria:**
  - Closing stdout pipe while engine writes output exits cleanly without printing a `blood failure:` stack message.
  - `main()` signature no longer leaks raw `fails { std.sys.IoError }`.

### BC-004 — Reconcile `AGENTS.md` and `docs/writeup.md` with actual Blood `v0.0.27` contracts
- **Priority:** `P1` | **Labels:** `documentation`, `blood-dx` | **Depends on:** None
- **Scope:**
  - Fix/clarify the following verified details from Blood `v0.0.27` (`std.sig` and `guide/*.md`):
    - `std.u64.clear_lowest`, `mask_below`, `bit`, `prefix_xor`, `clmul`, `swap_bytes`, `mul_hi`, `mul_wide` already exist in `std.sig`.
    - `blood bench` requires `pub fn bench_*(mut b: std.perf.Bencher) -> u64` and **forbids** `needs`, `fails`, `requires`, and type params (`unsupported_service_needs`).
    - Release builds **keep overflow checks** by default unless a function has `@overflow(wrap)`.
    - `@budget(...)` stops inlining; always place `@budget(max_heap_allocs: 0)` on a private test wrapper, never on a hot leaf.
    - `std.sys.Stdio.read_in(mut into: std.bytes.Bytes)` reads raw byte chunks (not lines); `str.push_byte` is ASCII-only (traps `requires_violation` on bytes ≥ 128), so collect external input in `std.bytes.Bytes` and convert with `to_str()?`.
    - Exact mock layer names: `std.sys.Stdio.Capture` / `CaptureControl` and `std.sys.Clock.Test` / `TestControl` (plus stateless `Clock.Fixed`, `Stdio.Null`, `Stdio.BrokenPipe`).
    - Signature ordering: `fn f(x: T) -> U needs { S } fails { E }` (return type before `needs`/`fails`).
    - Point `AGENTS.md` to the local offline guide path (`%LOCALAPPDATA%\Programs\Blood\share\blood\`) in addition to GitHub.
    - Fix `src/main.blood` line in `docs/writeup.md` noting `provide { std.sys.Host }` is roots-only/lazy.
- **Acceptance Criteria:**
  - Every API name and rule in `AGENTS.md` and `docs/writeup.md` matches Blood `v0.0.27`'s shipped `std.sig` and guides.

### BC-005 — Validate WSL2 Linux fallback build & compiler optimization flags
- **Priority:** `P1` | **Labels:** `toolchain`, `perf` | **Depends on:** `BC-001`
- **Scope:**
  - Blood's Windows `x86_64-pc-windows-msvc` target is explicitly marked experimental (and `blood rewrite` is Linux/WSL2-oriented).
  - Verify whether `blood build --opt 3`, `--lto thin`, and `--pgo generate` work on Windows or require WSL2 Linux (`ld.lld`, `llvm-profdata`).
  - Document the exact fallback workflow if a Windows compiler/linker bug hits later.
- **Acceptance Criteria:**
  - Known working release build flags documented for Windows (and WSL2 if tested).

### BC-006 — Add automated verification / CI pipeline
- **Priority:** `P1` | **Labels:** `toolchain`, `testing` | **Depends on:** `BC-001`
- **Scope:**
  - Create a local verification script (e.g., `scripts/verify.ps1`) and/or GitHub Actions workflow running `blood check`, `blood lint`, `blood test --skip-tag slow`, and `blood build main`.
  - Pin Blood version `v0.0.27` explicitly so upstream pre-alpha breaking changes never silently break CI.
  - Ensure slow perft/tactical tests run on demand or nightly via `--tag slow`.
- **Acceptance Criteria:**
  - Single command runs the full check/lint/test/build gate and fails on any regression.

### BC-007 — Set up `tests/` layout, `bench_*` scaffold, and `verify` test dependency decision
- **Priority:** `P2` | **Labels:** `testing`, `architecture` | **Depends on:** `BC-001`
- **Scope:**
  - Confirm Blood `v0.0.27` test discovery rules for `tests/` vs sibling `*_tests.blood` files (`testing.md` notes sibling `*_tests.blood` allows `provide` and `?`).
  - Decide whether to add `pkg/verify` (`blood pkg add verify --test`) for property shrinking (`verify.property`, `verify.compare`, `verify.ReachTracker`) or use built-in `(seed: u64, mut t: std.Tape)` + `--fuzz`.
  - Add `@tag("slow")` convention and a baseline `bench_smoke` function compatible with `blood bench`.
- **Acceptance Criteria:**
  - `blood test`, `blood test --skip-tag slow`, and `blood bench` execute cleanly with discovered items.

### BC-008 — Establish GitHub labels, milestones, and benchmark tracking template
- **Priority:** `P2` | **Labels:** `documentation`, `good first issue` | **Depends on:** None
- **Scope:**
  - Create missing repository labels (`toolchain`, `testing`, `perf`, `architecture`, `uci`, `movegen`, `search`, `eval`, `tt`, `blood-dx`) and milestones (`M0`–`M4`) on `Faltiy/bloodchess` once approved.
  - Standardize the benchmark table in `docs/writeup.md` to record commit, compiler flags, CPU, `startpos` perft(6) NPS, Kiwipete perft(5) NPS, search NPS, and SPRT Elo delta.
- **Acceptance Criteria:**
  - Issue tracker mirrors this backlog cleanly (if user chooses to promote issues to GitHub).

---

## Milestone 1 — Core Types, Attacks, Zobrist, Board & Verified Move Generator

### BC-009 — Implement core value types and square/piece indexing (`src/types.blood`)
- **Priority:** `P0` | **Labels:** `architecture`, `movegen` | **Depends on:** `BC-001`
- **Scope:**
  - Define `@derive(Copy, Eq)` value types: `Color` (`White = 0`, `Black = 1`), `PieceType` (`Pawn..King` + `None`), `Piece` (0..11 encoding `color * 6 + piece_type` + `NO_PIECE`), `Square` (0..63), `CastlingRights` (4-bit mask: `WK=1`, `WQ=2`, `BK=4`, `BQ=8`).
  - Lock and explicitly document square mapping: **little-endian rank-file** (`A1=0, H1=7, A8=56, H8=63`).
  - Helpers: `sq_file`, `sq_rank`, `make_sq(file, rank)`, `flip_rank(sq)` (`sq ^ 56`), `flip_color`, `sq_from_str`/`sq_to_str`, `piece_from_char`/`piece_to_char`.
  - No `as` casts; use explicit `.to_u64()` / `.to_u8()` / `.to_i32()`.
  - Decide `repr`/width (e.g., `u8` wrappers vs enums) so arrays stay compact and bounds checks are minimal.
- **Acceptance Criteria:**
  - Unit tests cover all 64 squares, all 12 piece types, file/rank round-trips, `flip_rank`, and invalid algebraic square strings.

### BC-010 — Implement packed `u16` `Move` encoding and flags (`src/types.blood`)
- **Priority:** `P0` | **Labels:** `architecture`, `movegen` | **Depends on:** `BC-009`
- **Scope:**
  - Pack moves into `u16`: bits `0..=5` `from`, bits `6..=11` `to`, bits `12..=15` `flags` (quiet `0`, double pawn push `1`, king castle `2`, queen castle `3`, capture `4`, en passant `5`, 4 quiet promotions `8..=11`, 4 capture-promotions `12..=15`).
  - Define `MOVE_NONE: u16 = 0` (since `a1->a1` quiet is never legal).
  - Accessors: `move_from`, `move_to`, `move_flags`, `is_capture`, `is_promotion`, `is_ep`, `is_castle`, `is_double_push`, `promotion_piece`, `is_quiet_non_promo`, `move_to_uci`.
  - Note: careful with `Move` equality (`MOVE_NONE` vs `0`) and promoting piece mapping (`N, B, R, Q`).
- **Acceptance Criteria:**
  - Exhaustive unit test round-trips every flag value across corner squares (`a1`, `h1`, `a8`, `h8`) and formats UCI strings (`e2e4`, `e7e8q`, `a2a1n`, `e1g1`).

### BC-011 — Implement `UndoInfo` and zero-allocation fixed `MoveList` (`src/types.blood`)
- **Priority:** `P0` | **Labels:** `architecture`, `movegen`, `perf` | **Depends on:** `BC-010`
- **Scope:**
  - Define `@derive(Copy)` `UndoInfo`: `captured_piece`, `castling_rights`, `ep_square`, `halfmove_clock`, `zobrist_hash`, (reserve slot for `pawn_hash` if added in M3).
  - Define fixed-size `MoveList` backed by `[Move; 256]` + `len: u64` (highest known legal move count in chess is 218; 256 prevents overflow and avoids heap allocation).
  - Also prepare `ScoredMove` (`mv: Move`, `score: i32`) list `[ScoredMove; 256]` or parallel `[i32; 256]` array for M3 move ordering.
  - Check whether passing/returning a `[Move; 256]` (512 bytes) by value causes copies in Blood; prefer `mut out: MoveList` out-params and verify with `blood profile --static` / `buffer_copies()`.
- **Acceptance Criteria:**
  - `MoveList` push/clear/len/swap/index operations tested; zero heap allocations verified under `@budget(max_heap_allocs: 0)`.

### BC-012 — Implement bitboard primitives and shift/mask helpers (`src/types.blood` or `src/bitboard.blood`)
- **Priority:** `P0` | **Labels:** `movegen`, `perf` | **Depends on:** `BC-009`
- **Scope:**
  - Wrap `std.u64.trailing_zeros`, `leading_zeros`, `popcount`, `clear_lowest`, `swap_bytes`, `bit` with clean chess-domain helpers.
  - Annotate any custom `bb & (bb - 1)` or wrap arithmetic with `@overflow(wrap)` (prefer `std.u64.clear_lowest` where optimal).
  - Define file/rank masks (`FILE_A..FILE_H`, `RANK_1..RANK_8`, `NOT_FILE_A`, `NOT_FILE_H`, `NOT_FILE_AB`, `NOT_FILE_GH`, `DARK_SQUARES`, `LIGHT_SQUARES`).
  - Directional shift helpers (`north`, `south`, `east`, `west`, `ne`, `nw`, `se`, `sw`) masking wrap-around files explicitly so pawns/knights/kings never bleed across A↔H!
  - Debug pretty-printer `bb_to_str(bb)` for inspecting boards and masks in failed tests.
- **Acceptance Criteria:**
  - Tests verify zero wrap-around bleed for all 8 shift directions on edges/corners, `pop_lsb` draining order, and `bb == 0` edge cases (do NOT call `pop_lsb` on empty bitboard without guarding or defining semantics).

### BC-013 — Precompute leaper, pawn, and ray-geometry attack tables (`src/attacks.blood`)
- **Priority:** `P0` | **Labels:** `movegen` | **Depends on:** `BC-012`
- **Scope:**
  - Compute knight attacks `[u64; 64]`, king attacks `[u64; 64]`, white pawn attacks `[u64; 64]`, black pawn attacks `[u64; 64]`.
  - Compute `between_bb[64][64]` (squares strictly between aligned `sq1` and `sq2`) and `line_bb[64][64]` (full rank/file/diagonal through aligned `sq1` and `sq2`) for pin detection, check evasion, and passed/battery logic.
  - Verify knight jumps near A/B/G/H files (`NOT_FILE_AB`, `NOT_FILE_GH`) and rank-1/8 pawns (even if unreachable legally).
- **Acceptance Criteria:**
  - Exhaustive tests verify attack counts for center/edge/corner squares (e.g., knight: 8/6/4/3/2; king: 8/5/3) and symmetry (`sq2 in atk[sq1] <=> sq1 in atk[sq2]`) for knights/kings.

### BC-014 — Implement sliding occupancy masks and blocker enumeration (`src/attacks.blood`)
- **Priority:** `P0` | **Labels:** `movegen` | **Depends on:** `BC-012`
- **Scope:**
  - Implement `rook_mask(sq)` and `bishop_mask(sq)` excluding outer edge squares (except squares along the same edge as `sq` — classic subtle bug: only exclude endpoints NOT occupied by `sq`'s own rank/file!).
  - Implement slow, provably-correct ray-casting reference functions `rook_attacks_slow(sq, occ)` and `bishop_attacks_slow(sq, occ)`.
  - Implement blocker subset enumeration using carry-rippler (`subset = (subset - mask) & mask` with `@overflow(wrap)`) or index-to-occupancy helper.
- **Acceptance Criteria:**
  - Mask popcounts match known totals (rook: corners=12, non-corner edges=11, interior=10; bishop: corners=6, edges and b/g/2/7 ring=5, c/f/3/6 ring=7, center `d4/e4/d5/e5`=9; total rook table entries=`102,400`, bishop=`5,248`). Verify exact counts in unit tests!

### BC-015 — Implement plain magic bitboards (no `pdep`/`pext`) and verify against slow rays (`src/attacks.blood`)
- **Priority:** `P0` | **Labels:** `movegen`, `perf` | **Depends on:** `BC-014`
- **Scope:**
  - Implement plain magic bitboards using `@overflow(wrap)` multiplication + right shift: `((occ & mask) * magic) >> shift`.
  - Explicitly avoid `pdep`/`pext` (Blood's `perf.md` warns they are slow on AMD Zen 1/2).
  - Compact flat storage: rook table (`102,400 * 8 ≈ 800 KB`) + bishop table (`5,248 * 8 ≈ 41 KB`) with per-square offset + mask + magic + shift.
  - Decide between embedding pre-found deterministic magic constants (instant startup!) vs searching at startup (with deterministic SplitMix64 seed). Embedding pre-verified constants is strongly preferred for instant UCI `isready`!
  - Guard all shift counts (`shift` in `0..=63`) so Blood never traps `shift_out_of_bounds`.
- **Acceptance Criteria:**
  - Test iterates **every square `0..64` and every blocker subset** (all 102,400 rook + 5,248 bishop entries) asserting `magic_attack == slow_attack` with zero collisions/mismatches.

### BC-016 — Solve Blood `v0.0.27` table initialization & ownership architecture (no mutable globals)
- **Priority:** `P0` | **Labels:** `architecture`, `blood-dx` | **Depends on:** `BC-013`, `BC-015`
- **Scope:**
  - Verify whether Blood `v0.0.27` allows large `const` arrays (`[u64; 102400]`) or requires heap-allocated `Vec<u64>` / `Box<AttackTables>` constructed once in `main()` / test setup and passed by read-only view (`view AttackTables`).
  - Ensure passing `AttackTables` by view compiles cleanly with zero copying and zero heap allocations during `movegen`/`perft`/`search`.
  - Measure compile time impact if huge array literals are placed in source (pre-alpha compilers can blow up compile time or LLVM IR size on 100k-element literals!).
- **Acceptance Criteria:**
  - Startup time under 10 ms (or 1 ms if `const`), compile time reasonable, and `blood profile --alloc` confirms zero allocations per lookup.

### BC-017 — Implement deterministic PRNG and Zobrist hash keys (`src/zobrist.blood`)
- **Priority:** `P0` | **Labels:** `architecture`, `tt` | **Depends on:** `BC-009`
- **Scope:**
  - Implement SplitMix64 PRNG with `@overflow(wrap)` and a fixed documented seed.
  - Generate keys for: `pieces[12][64]`, `side_to_move`, `castling[16]`, `ep_file[8]` (or `ep_square[65]` with index 64 = none — indexing by file 0..7 is cleaner and handles invalid-ep hashing edge cases carefully; clarify whether hash only XORs ep key when an ep square is set vs when an enemy pawn can actually capture!).
  - Reserve `pawn_keys` / `compute_pawn_hash` hook for M3 pawn hash table.
  - Implement `compute_full_hash(board, keys) -> u64` as the ground-truth oracle for incremental drift tests.
- **Acceptance Criteria:**
  - All generated keys are non-zero, pairwise distinct across the entire key set, and 100% deterministic across runs.

### BC-018 — Design and implement `Board` state representation (`src/board.blood`)
- **Priority:** `P0` | **Labels:** `architecture`, `movegen` | **Depends on:** `BC-009`, `BC-011`, `BC-017`
- **Scope:**
  - Fields:
    - `pieces: [u64; 12]` (6 White + 6 Black piece bitboards)
    - `occ: [u64; 3]` (`White`, `Black`, `All`)
    - `mailbox: [u8; 64]` (`Piece` per square for O(1) lookup)
    - `side: Color`, `castling: u8`, `ep_sq: u8` (`NO_SQ = 64`), `halfmove: u16`, `fullmove: u16`, `ply: u16`
    - `king_sq: [u8; 2]` (cached king squares — check if faster than `trailing_zeros`)
    - `hash: u64` (incremental Zobrist)
    - Fixed-size undo/repetition history stack — **size generously (e.g., 1024 entries)** so long `position startpos moves ...` games (400+ plies) plus `MAX_PLY` (128) search NEVER trap `bounds_check`! Define explicit policy if history approaches capacity.
- **Acceptance Criteria:**
  - Initializer produces a clean empty board; `reset_startpos` loads standard starting position passing `check_invariants`.

### BC-019 — Implement strict FEN parser with typed errors (`src/board.blood`)
- **Priority:** `P0` | **Labels:** `movegen`, `bug` | **Depends on:** `BC-018`
- **Scope:**
  - Parse all 6 FEN fields (`placement`, `side`, `castling`, `ep`, `halfmove`, `fullmove`); optionally tolerate omitted `halfmove`/`fullmove` (common in EPD/perft test strings like Position 3!).
  - Validate strictly and return a typed `FenError` enum (never trap/panic on untrusted GUI strings!):
    - Exactly 8 ranks separated by `/`, each summing to 8 squares
    - No invalid characters or consecutive digits
    - Exactly 1 White king and 1 Black king
    - No pawns on rank 1 or rank 8
    - Valid side (`w`/`b`)
    - Valid castling string (`-` or subset of `KQkq`, reject duplicates; decide whether to reject or silently strip impossible castling flags when king/rook is absent from home square — rejecting or flagging is safer for tests)
    - Valid ep square (`-`, or rank 3 when Black to move / rank 6 when White to move; verify destination square empty)
    - Valid non-negative integer `halfmove` and `fullmove >= 1` (reject overflow!).
  - Compute initial `zobrist_hash` and seed history entry 0.
- **Acceptance Criteria:**
  - Tests cover valid standard/Kiwipete/EPD FENs and ≥15 malformed FENs confirming clean typed `FenError` returns with zero traps.

### BC-020 — Implement FEN serializer and round-trip tests (`src/board.blood`)
- **Priority:** `P0` | **Labels:** `movegen`, `testing` | **Depends on:** `BC-019`
- **Scope:**
  - Serialize `Board` back to canonical 6-field FEN using `std.bytes.Bytes` (reusable buffer or owned `str`).
  - Test round-trip `parse_fen(s) -> to_fen() == s` on startpos, Kiwipete, Pos 3–6, promotions, ep squares, zero/partial castling rights, and large move clocks.
- **Acceptance Criteria:**
  - Byte-for-byte round-trip equality holds across all fixture FENs.

### BC-021 — Implement `make_move`, `unmake_move`, `make_null_move`, and `unmake_null_move` (`src/board.blood`)
- **Priority:** `P0` | **Labels:** `movegen`, `bug`, `perf` | **Depends on:** `BC-018`, `BC-010`, `BC-017`
- **Scope:**
  - Save `UndoInfo` into history stack before mutating state.
  - Handle every move type cleanly:
    - Quiet & double pawn push (set `ep_sq` to skipped square — decide whether always or only when enemy pawn can capture; keep **consistent** with Zobrist!)
    - Normal capture (remove captured piece from `to` mailbox & bitboards)
    - **En passant capture:** remove enemy pawn on `to - 8` (White) or `to + 8` (Black), **NOT** `to`!
    - **Castling:** move both king and rook (`h1->f1`, `a1->d1`, `h8->f8`, `a8->d8`) and update `king_sq` + Zobrist for both!
    - **Promotions & capture-promotions:** remove pawn at `from`, (remove captured piece at `to`), place promoted piece at `to`!
  - **Castling rights update:** apply `castling &= CASTLING_MASK[from] & CASTLING_MASK[to]` so **capturing an opponent's unmoved rook** clears their castling right!
  - Update `halfmove` (reset on pawn move or capture; else `+ 1`), `fullmove` (increment after Black moves), `side`, `ply`, and incremental `zobrist_hash`.
  - Implement `make_null_move` / `unmake_null_move` (clears `ep_sq`, flips side + ep Zobrist, increments `halfmove` or resets policy, saves `UndoInfo`).
- **Acceptance Criteria:**
  - `unmake_move` restores **every single field** (bitboards, occupancies, mailbox, king_sq, castling, ep_sq, halfmove, fullmove, ply, Zobrist hash) identically!

### BC-022 — Implement `check_invariants(board, keys)` debug oracle (`src/board.blood`)
- **Priority:** `P0` | **Labels:** `testing`, `movegen` | **Depends on:** `BC-021`
- **Scope:**
  - Assert all structural invariants:
    - All 12 piece bitboards are pairwise disjoint.
    - `occ[White]`, `occ[Black]`, `occ[All]` equal exact unions of piece bitboards.
    - `mailbox[sq]` matches bitboards for every `sq in 0..64`.
    - `popcount(White King) == 1` and `popcount(Black King) == 1`, matching `king_sq[0/1]`.
    - Zero pawns on ranks 1 and 8.
    - `board.hash == compute_full_hash(board, keys)`.
    - Castling flags consistent with king/rook positions.
    - `ep_sq` is `NO_SQ` or valid target rank for side to move.
- **Acceptance Criteria:**
  - Used across unit tests, property tests, and low-depth perft verification without running in release hot paths.

### BC-023 — Implement `is_square_attacked` and `is_in_check` (`src/movegen.blood`)
- **Priority:** `P0` | **Labels:** `movegen` | **Depends on:** `BC-013`, `BC-015`, `BC-018`
- **Scope:**
  - Reverse lookup from `sq`:
    - Check pawn attack table for **opposite** color (`pawn_attacks[by_color ^ 1][sq] & enemy_pawns`). (Classic easy-to-invert bug!)
    - Knight, king, bishop/queen magic, rook/queen magic intersections.
  - Implement `is_in_check(board, color, attacks)` using `king_sq[color]`.
  - Add helper `attackers_to(board, sq, occ, attacks) -> u64` (reused later by SEE in `BC-044`!).
- **Acceptance Criteria:**
  - Tests cover all piece types, pinned/blocked rays, edge squares, and pawn attack polarity for both White and Black.

### BC-024 — Implement pseudo-legal move generator with `captures_only` mode (`src/movegen.blood`)
- **Priority:** `P0` | **Labels:** `movegen`, `perf` | **Depends on:** `BC-023`, `BC-011`
- **Scope:**
  - Generate moves for pawns (single push, double push from rank 2/7 checking BOTH intermediate & destination squares empty, captures, en passant, 4-piece promotions, 4-piece capture-promotions), knights, bishops, rooks, queens, king, and castling.
  - Castling preconditions: castling bit set, path squares empty (`f1/g1`, `b1/c1/d1`, `f8/g8`, `b8/c8/d8`), king NOT in check, king does NOT pass through attacked square (`e1/f1/g1`, `e1/d1/c1`, etc.). Note: `b1`/`b8` MUST be empty, **MAY be attacked**!
  - Support `captures_only` flag (or separate `generate_captures`) for Quiescence Search: include captures, en passant, and **promotions** (at minimum queen promotions; document whether underpromotions are included in QS).
  - Double-check White vs Black promotion ranks (`rank 7 -> 8` vs `rank 2 -> 1`) and double-push ranks (`rank 2 -> 4` vs `rank 7 -> 5`).
- **Acceptance Criteria:**
  - Zero heap allocation; all edge cases covered by targeted position unit tests.

### BC-025 — Implement legal move filtering and edge-case verification (`src/movegen.blood`)
- **Priority:** `P0` | **Labels:** `movegen`, `bug` | **Depends on:** `BC-024`, `BC-021`
- **Scope:**
  - Milestone 1: clean pseudo-legal → `make_move` → `!is_in_check(us)` → `unmake_move` (rock-solid reference; also easy to compare against later staged/pin-optimized generator!).
  - Explicitly unit-test every notorious chess legality trap:
    - Horizontal **en passant discovered check** (king, own pawn, enemy pawn, enemy rook/queen all on rank 4/5!)
    - Vertical/diagonal pin along file/rank/diagonal
    - Double check (only king moves legal; blocking/capturing one checker is illegal!)
    - Castling out of check, through check, into check, queenside castle when `b1`/`b8` attacked (must be **LEGAL**!)
    - Promotion capturing a rook that held castling rights
    - King capturing a defended piece / defended by a pinned enemy piece (still illegal — pinned pieces still give check!)
    - Pinned pawn capturing en passant along the pin ray (legal) vs off the ray (illegal).
- **Acceptance Criteria:**
  - 100% pass on all targeted legality unit tests.

### BC-026 — Implement `perft`, `perft_divide`, property tests, `@budget` guard & `bench_perft_*` (`src/movegen.blood` + `tests/`)
- **Priority:** `P0` | **Labels:** `movegen`, `testing`, `perf` | **Depends on:** `BC-025`, `BC-022`
- **Scope:**
  - Implement recursive `perft` (with bulk-counting optimization at depth 1 option) and `perft_divide` (prints node counts per root move for debugging).
  - Verify standard suite (tag deep depths `@tag("slow")`):
    - **Pos 1 (`startpos`):** d1=`20`, d2=`400`, d3=`8,902`, d4=`197,281`, d5=`4,865,609`, d6=`119,060,324`
    - **Pos 2 (Kiwipete):** d1=`48`, d2=`2,039`, d3=`97,862`, d4=`4,085,603`, d5=`193,690,690`
    - **Pos 3 (`8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - -`):** d1=`14`, d2=`191`, d3=`2,812`, d4=`43,238`, d5=`674,624`, d6=`11,030,083`
    - **Pos 4 (`r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1`):** d1=`6`, d2=`264`, d3=`9,467`, d4=`422,333`, d5=`15,833,292` (plus **color-mirrored** Black version!)
    - **Pos 5 (`rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8`):** d1=`44`, d2=`1,486`, d3=`62,379`, d4=`2,103,487`, d5=`89,941,194`
    - **Pos 6 (`r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10`):** d1=`46`, d2=`2,079`, d3=`89,890`, d4=`3,894,594`, d5=`164,075,551`
  - Add randomized `make_move`/`unmake_move` property test using Blood's `(seed: u64, mut t: std.Tape)` (or `pkg/verify`) verifying `check_invariants` after every move and exact FEN + Zobrist restoration after every unmake.
  - Add `@budget(max_heap_allocs: 0)` **wrapper test** around `perft(startpos, 4)` (not on the hot leaf!).
  - Add `pub fn bench_perft_startpos(mut b: std.perf.Bencher) -> u64` (pure, no `needs`/`fails`/`requires`!) and record baseline NPS in `docs/writeup.md`.
- **Acceptance Criteria:**
  - All 6 positions (+ mirrored Pos 4) match canonical perft counts exactly; zero heap allocations; baseline NPS recorded.

---

## Milestone 2 — Rules, Basic Eval, Search, UCI Protocol & First Playable Engine

### BC-027 — Implement checkmate, stalemate, 50-move, repetition & insufficient material draws (`src/board.blood`)
- **Priority:** `P0` | **Labels:** `search`, `bug` | **Depends on:** `BC-025`
- **Scope:**
  - Checkmate vs stalemate when legal move count is 0.
  - **50-move rule:** draw when `halfmove >= 100` — **except** checkmate on halfmove 100 takes precedence over the draw!
  - **Repetition detection:**
    - Walk history backwards by 2 plies (`ply - 2, ply - 4, ...`) stopping strictly at `ply - halfmove` (never cross an irreversible pawn move/capture!).
    - Inside search tree: **twofold repetition** counts as draw (prevents infinite loops and saves nodes); guard against drawing at root when only one prior occurrence exists (`ply > root_ply`).
    - Be careful of `ep_sq` mismatch in repetition (handled automatically if Zobrist includes ep correctly!).
  - **Insufficient material:** K vs K, K+B vs K, K+N vs K, and optionally K+B vs K+B same-color squares (note: K+N+N vs K is technically mateable, don't auto-draw!).
- **Acceptance Criteria:**
  - Unit tests verify halfmove-99 vs halfmove-100 vs mate-on-100, twofold-vs-threefold, irreversible-move cutoff, and every insufficient material case.

### BC-028 — Implement UCI move string parser (`src/board.blood`)
- **Priority:** `P0` | **Labels:** `uci`, `bug` | **Depends on:** `BC-025`
- **Scope:**
  - Parse 4- or 5-char UCI move strings (`e2e4`, `e7e8q`, `e1g1`).
  - Match against generated legal moves on the current position (rejects illegal moves, wrong promotion pieces, or ambiguous missing promotion chars cleanly!).
  - Handle uppercase promotion chars defensively (`Q`/`q`).
  - Explicitly return typed error instead of trapping on short/malformed strings.
- **Acceptance Criteria:**
  - Unit tests cover quiet, capture, castling, en passant, all 4 promotions, illegal moves, missing promotion char, and garbage strings.

### BC-029 — Implement baseline material + PST evaluation (`src/eval.blood`)
- **Priority:** `P0` | **Labels:** `eval` | **Depends on:** `BC-018`
- **Scope:**
  - Classic centipawn material values (P=100, N=320, B=330, R=500, Q=900) + opening Piece-Square Tables.
  - Mirror Black squares vertically with `sq ^ 56` (verify table orientation matches `A1=0` vs `A8=0`! Double-check rank 7/8 pawn PSTs!).
  - **Sign convention:** return score **relative to side to move** (positive = good for side to move) so Negamax requires no side flip. (Classic bug #2!)
  - Keep evaluation pure, branch-minimal, and zero-allocation.
- **Acceptance Criteria:**
  - Symmetry test: any position mirrored (colors swapped, ranks flipped, side flipped) evaluates to the **exact same score**!

### BC-030 — Audit score constants & mate-distance arithmetic against Blood overflow checks (`src/search.blood`)
- **Priority:** `P0` | **Labels:** `search`, `bug`, `blood-dx` | **Depends on:** `BC-029`
- **Scope:**
  - Remember: Blood **keeps overflow checks in release builds**!
  - Define safe `i32` bounds: e.g., `INF = 30_000`, `MATE_SCORE = 29_000`, `MATE_BOUND = 28_000`, `DRAW_SCORE = 0` (leaves massive headroom so `-INF`, `alpha - 1`, `beta + 1`, `MATE_SCORE + MAX_PLY`, or `score + margin` can NEVER overflow `i32` or collide with `i32::MIN`!).
  - Verify score fits in `i16` if stored directly in TT (`-32767..=32767` — `30_000` fits cleanly!).
  - Helper functions: `is_mate_score(s)`, `score_to_uci_mate(s)` (distinguish positive `mate +N` vs negative `mate -N` in **full moves**, rounded up: `(MATE - |s| + 1) / 2`!).
- **Acceptance Criteria:**
  - Unit tests cover mate-in-1 (even/odd plies), `-INF` negation, and `score_to_uci_mate` sign/rounding.

### BC-031 — Implement baseline Negamax Alpha-Beta search & PV table (`src/search.blood`)
- **Priority:** `P0` | **Labels:** `search` | **Depends on:** `BC-027`, `BC-029`, `BC-030`
- **Scope:**
  - Fixed-depth Negamax with `alpha`/`beta` pruning, `nodes` counter, `seldepth` tracking (reset per `go`!), and triangular PV table (`pv_table[MAX_PLY][MAX_PLY]`, `pv_len[MAX_PLY]`).
  - Enforce `MAX_PLY = 128` safety cap (return static eval if exceeded, never trap array bounds!).
  - Terminal scoring: `if in_check { -MATE_SCORE + ply } else { DRAW_SCORE }` (prefers shorter mates and delays getting mated!).
  - Track `best_move` safely at root even when searching depth 1.
- **Acceptance Criteria:**
  - Finds forced mates in 1–3 plies; PV contains only legal moves from root; zero panics at `MAX_PLY`.

### BC-032 — Implement Quiescence Search (`qsearch`) (`src/search.blood`)
- **Priority:** `P0` | **Labels:** `search`, `bug` | **Depends on:** `BC-031`, `BC-024`
- **Scope:**
  - At `depth <= 0`, enter `qsearch(alpha, beta, ply)`.
  - **CRITICAL IN-CHECK RULE:** if `is_in_check`, do **NOT** stand pat — generate ALL legal moves (evasions); if 0 legal moves, return `-MATE_SCORE + ply`!
  - When not in check: compute stand-pat `eval`; return `beta` on `>= beta`, raise `alpha` on `> alpha`.
  - Generate captures + promotions (order by MVV-LVA even in M2 to cut explosions!).
  - Add max qsearch ply cap (bounded by `MAX_PLY`) and optional simple delta pruning later (guard when promoting/in check!).
  - Also check draw/repetition inside qsearch? (50-move and `MAX_PLY` guard at minimum.)
- **Acceptance Criteria:**
  - Eliminates horizon-effect queen blunders on tactical test FENs; handles mate while in check at depth 0 without returning bogus stand-pat score.

### BC-033 — Implement byte-safe streaming UCI line reader & unbuffered writer (`src/uci.blood`)
- **Priority:** `P0` | **Labels:** `uci`, `blood-dx` | **Depends on:** `BC-003`, `BC-004`
- **Scope:**
  - Build buffered reader around `std.sys.Stdio.read_in(mut buf: std.bytes.Bytes)` because `Stdio` has no `read_line()`.
  - Handle:
    - Partial reads split across chunks
    - Multiple commands delivered in one `read_in` chunk
    - Both `\r\n` (Windows GUIs!) and `\n` line endings
    - EOF returning `0` bytes (terminate cleanly!)
    - Very long lines (`position startpos moves ...` with 500+ moves = 3 KB+) without fixed small buffer truncation!
    - Non-ASCII / malformed bytes via `std.bytes.Bytes` (`into_str_lossy` or `to_str()?`) — never `str.push_byte`!
  - Reusable output `std.bytes.Bytes` writer emitting via `std.sys.Stdio.write_out_or_broken_pipe(...)`. Verify output is immediately visible when piped (no stdio buffering hang inside GUIs!).
- **Acceptance Criteria:**
  - Unit tests feed fragmented 1-byte chunks, CRLF lines, multi-line chunks, 600-move `position` lines, non-ASCII garbage bytes, and EOF.

### BC-034 — Implement UCI command parser, state machine & debug commands (`src/uci.blood`)
- **Priority:** `P0` | **Labels:** `uci` | **Depends on:** `BC-033`, `BC-028`, `BC-032`
- **Scope:**
  - Required commands:
    - `uci` → `id name bloodchess <ver>`, `id author Faltiy`, declared `option` lines, `uciok`
    - `isready` → `readyok`
    - `ucinewgame` → clear state, reset board to startpos
    - `position [startpos | fen <6 fields>] [moves <m1> <m2> ...]` (handle extra whitespace, stop on unrecognized token or report cleanly without crashing; guard against >undo capacity!)
    - `setoption name <N> value <V>` (parse multi-word names, clamp out-of-range values, ignore unknown options cleanly)
    - `go` tokens: `depth`, `nodes`, `movetime`, `wtime`, `btime`, `winc`, `binc`, `movestogo`, `infinite`, `mate`, `ponder`, `searchmoves` (safe defaults if bare `go` is sent!)
    - `stop`, `quit`, `ponderhit`
  - Non-UCI helper commands (for human & script debugging):
    - `d` (print ASCII board, FEN, Zobrist, side, castling, ep, halfmove)
    - `perft <depth>` (print divide counts, total nodes, elapsed ms, NPS)
    - `eval` (print static eval score from side-to-move perspective)
  - Output formatting:
    - `info depth <d> seldepth <sd> score [cp <c> | mate <m>] nodes <n> nps <nps> time <ms> [hashfull <h>] pv <moves...>`
    - `bestmove <m>` — **invariant: MUST be a legal move** on the current position (`0000` ONLY when 0 legal moves exist!).
- **Acceptance Criteria:**
  - Handles full UCI transcript including unknown commands (per UCI spec: ignore gracefully), out-of-order commands, and checkmate/stalemate positions.

### BC-035 — Design & implement async `stop` / `quit` handling during search (`src/uci.blood` + `src/search.blood`)
- **Priority:** `P0` | **Labels:** `uci`, `architecture`, `blood-dx` | **Depends on:** `BC-033`, `BC-034`
- **Scope:**
  - **Architectural problem:** `std.sys.Stdio.read_in` is blocking with no built-in non-blocking poll API in `std.sys.Stdio`. Without async handling, `stop` and `quit` freeze during `go infinite` or long searches!
  - Evaluate and choose between:
    - **Option A (preferred, portable):** Dedicated stdin reader thread using Blood concurrency primitives + shared command queue + `AtomicBool` `stop_flag` polled inside search every `1024`/`2048` nodes.
    - **Option B (minimal):** OS-specific non-blocking stdin check via FFI (`PeekNamedPipe` on Windows / `poll` on POSIX) every `1024`/`2048` nodes.
  - Ensure clean unwind on `stop`: never corrupt board/TT/PV state, and always emit `bestmove` from the **last completed iterative deepening depth** (or first legal move if stopped before depth 1 completes).
  - Verify `quit` stops an active search promptly and exits cleanly without dangling threads or hanging pipes.
- **Acceptance Criteria:**
  - Sending `go infinite`, waiting 200 ms, then sending `stop` returns a legal `bestmove` within <50 ms. Sending `quit` exits within <50 ms.

### BC-036 — Build deterministic effect-mocked UCI test suite (`tests/uci_tests.blood`)
- **Priority:** `P1` | **Labels:** `uci`, `testing`, `blood-dx` | **Depends on:** `BC-034`
- **Scope:**
  - Use Blood's `provide { std.sys.Stdio.Capture, std.sys.Clock.Test }` (`CaptureControl` / `TestControl`) — zero real subprocesses needed!
  - Test scenarios:
    - Handshake (`uci` → `isready` → `quit`)
    - Malformed/unknown commands ignored without crash
    - Windows `\r\n` and split-chunk lines
    - `position startpos moves ...` (including castling, ep, promotions, and 300+ move game)
    - `position fen ...` invalid FEN handling
    - `go depth 1..4` emits legal `bestmove` and valid `info` format
    - `go movetime` stops cleanly under deterministic fake clock
    - `ucinewgame` resets state
    - EOF without `quit` exits cleanly
    - Checkmate / stalemate position emits `bestmove 0000`
- **Acceptance Criteria:**
  - Entire UCI test suite runs deterministically in <1 second via `blood test`.

### BC-037 — Implement iterative deepening, clock/node limits & NPS telemetry (`src/search.blood`)
- **Priority:** `P1` | **Labels:** `search`, `uci` | **Depends on:** `BC-031`, `BC-034`
- **Scope:**
  - Verify exact unit & monotonicity of `std.sys.Clock.now()` vs `std.perf.now_ns()` in Blood `v0.0.27` (do NOT confuse wall clock jumps with monotonic time!). Keep `needs { std.sys.Clock }` so tests remain mockable.
  - Check `nodes` limit inside both main search and `qsearch` (checked cleanly without returning garbage on abort).
  - Avoid division-by-zero when computing `nps = nodes * 1000 / elapsed_ms` when `elapsed_ms == 0`!
  - Handle `go movetime 0` or `go wtime 1` safely (still complete depth 1 or return immediate legal move without hanging or forfeiting).
  - Reset `seldepth`, `nodes`, `pv`, `stop_flag` at the start of every `go`.
- **Acceptance Criteria:**
  - `go nodes N` stops near `N` nodes; `go movetime M` finishes promptly; `nps` never traps `division_by_zero`.

### BC-038 — Build tactical & game-rule sanity test suite (`tests/search_tests.blood`)
- **Priority:** `P1` | **Labels:** `search`, `testing` | **Depends on:** `BC-032`, `BC-037`
- **Scope:**
  - Curated positions asserting engine finds exact tactical/rule-correct moves:
    - Mate in 1, 2, 3 (white & black to move)
    - Avoid stalemate trap when winning by a queen
    - Capture hanging queen / avoid blundering queen into fork
    - Forced underpromotion (e.g., knight mate instead of queen stalemate)
    - Repetition draw when losing / avoid repetition when winning
    - 50-move rule checkmate precedence
    - Back-rank mate defense.
- **Acceptance Criteria:**
  - All tactical assertions pass at reasonable depth (`<= 6` for M2 engine).

### BC-039 — First live UCI GUI & CuteChess/FastChess integration test
- **Priority:** `P1` | **Labels:** `uci`, `testing` | **Depends on:** `BC-035`, `BC-037`
- **Scope:**
  - Load `bloodchess.exe` in a real UCI client (FastChess / CuteChess / Banksia / Arena).
  - Play at least 20 complete games (self-play and vs a weak opponent) at `10+0.1` and `1+0.01`.
  - Confirm: **0 illegal moves, 0 crashes, 0 hangs, 0 stdout buffering stalls, 0 time forfeits**.
- **Acceptance Criteria:**
  - Games complete cleanly and PGN/log notes saved to milestone log in `docs/writeup.md`.

### BC-040 — Verify zero heap allocations in hot loops via `@budget`
- **Priority:** `P1` | **Labels:** `perf`, `testing`, `blood-dx` | **Depends on:** `BC-037`
- **Scope:**
  - Write private test wrapper functions annotated `@budget(max_heap_allocs: 0)` covering:
    - `movegen` / `perft`
    - `eval`
    - `qsearch`
    - `search` inner recursion (with `info` callback/printing excluded or pre-allocated buffer)
  - Also assert `std.perf.buffer_copies()` stays flat inside inner loops after warmup (`perf.md`).
- **Acceptance Criteria:**
  - All `@budget` tests pass under `blood test`; any hidden clone/alloc is eliminated and noted.

---

## Milestone 3 — Transposition Table, Search Upgrades, Evaluation & Strength Tuning

### BC-041 — Implement Transposition Table with `mul_hi` indexing & UCI `Hash` (`src/tt.blood`)
- **Priority:** `P1` | **Labels:** `tt`, `perf` | **Depends on:** `BC-037`
- **Scope:**
  - Size table by MB (default 16 or 64 MB, UCI option `Hash` range `1..=1024`, clamp safely on invalid values) with **Lemire indexing** `std.u64.mul_hi(hash, len)` (no `%`!).
  - Compact entry layout (verify exact byte size & alignment in Blood!): `key: u64` (or truncated/XOR lockless verification), `best_move: u16`, `score: i16`, `depth: i8`, `flag: u8` (`NONE`, `EXACT`, `LOWER`, `UPPER`), `age: u8` (plus optional `static_eval: i16`).
  - Replacement policy: replace if empty, different generation/age, exact flag, or `new_depth >= old_depth - k` (document choice; consider 2- or 4-slot buckets in a follow-up).
  - **CRITICAL MATE SCORE NORMALIZATION:** adjust mate scores by `+/- ply` on store and inverse on probe so mate-in-3 discovered at ply 4 isn't misread as mate-in-3 at ply 1!
  - Implement `new_search()` (increment `age` wrap-safely), `clear()` (`ucinewgame` & `Clear Hash`), `resize(mb)` (verify zero leaks / no `use_after_free` on resize!), and `hashfull()` (permille of first 1,000 entries).
  - **Note:** Never use a TT cutoff on a PV node if doing so suppresses PV/repetition safety unless carefully guarded!
- **Acceptance Criteria:**
  - Noticeable node reduction on benchmark positions vs TT-disabled; `info` emits accurate `hashfull`.

### BC-042 — TT correctness, collision safety & mate-normalization tests (`tests/tt_tests.blood`)
- **Priority:** `P1` | **Labels:** `tt`, `testing`, `bug` | **Depends on:** `BC-041`
- **Scope:**
  - **Validate TT `best_move` legality/pseudo-legality** on the current position before playing (guards against 64-bit or truncated-key hash collisions causing illegal moves or crashes!).
  - Unit tests for:
    - Mate-score adjustment across differing plies (both `+MATE` and `-MATE`)
    - Flag bounds (`EXACT` vs `LOWER` fail-high vs `UPPER` fail-low)
    - `Hash` resize to min (1 MB), max, and repeated resizes
    - `mul_hi` index always `< len` (even for `u64::MAX`)
    - `@overflow(wrap)` on any XOR/mixing helper.
- **Acceptance Criteria:**
  - Zero illegal moves or traps even when forcing deliberate hash collisions in a test.

### BC-043 — Implement move ordering pipeline & partial selection sort (`src/search.blood`)
- **Priority:** `P1` | **Labels:** `search`, `perf` | **Depends on:** `BC-041`
- **Scope:**
  - Score hierarchy:
    1. TT / hash move
    2. Winning/equal captures via **MVV-LVA** (`victim * 16 - attacker`) + queen promotions
    3. Killer moves (2 quiet slots per ply, deduplicated, never store captures/promotions)
    4. Countermove heuristic (`[prev_piece][prev_to]`)
    5. History heuristic (`[color][from][to]` — use **gravity clamping** `bonus - h * |bonus| / MAX_HIST` so scores NEVER overflow `i32`!)
    6. Underpromotions & losing captures (after `BC-044` adds SEE)
  - Use **partial selection sort** (`pick_next_move`) inside the move loop instead of sorting all moves upfront — saves substantial work on beta cutoffs!
  - Reset/age killers, countermoves, and history on `ucinewgame`.
- **Acceptance Criteria:**
  - Measure first-move beta-cutoff rate (target ≥85–90% in middlegame) and NPS/node reduction on benchmark positions.

### BC-044 — Implement Static Exchange Evaluation (SEE) (`src/search.blood`)
- **Priority:** `P1` | **Labels:** `search`, `eval` | **Depends on:** `BC-023`
- **Scope:**
  - Bitboard-based iterative swap/gain evaluator reusing `attackers_to`.
  - Handle:
    - X-ray attackers uncovered when front pieces move (batteries: Q behind R/B, R behind R, B behind Q)
    - En passant captures (special origin/victim removal)
    - Promotions on target square
    - Least-valuable-attacker selection order (P → N → B → R → Q → K)
    - King capture legality (if opponent still has attacker, king cannot capture!).
  - Wire into: (a) splitting good vs bad captures in move ordering, (b) pruning negative-SEE captures in `qsearch`, (c) optional pruning in main search (test via SPRT!).
- **Acceptance Criteria:**
  - Comprehensive SEE test suite (classic pins, batteries, ep, promo, defended/undefended pieces, `see_ge(move, threshold)` boolean fast path).

### BC-045 — Implement Aspiration Windows at root (`src/search.blood`)
- **Priority:** `P1` | **Labels:** `search` | **Depends on:** `BC-041`, `BC-043`
- **Scope:**
  - From depth ≥ 4–5 onward, search `[prev_score - delta, prev_score + delta]` (e.g., `delta = 15..25`).
  - On fail-low: widen `alpha` (`beta = (alpha + beta) / 2` or simple symmetric widen); on fail-high: widen `beta`. Grow `delta` exponentially; fall back to `(-INF, INF)` past threshold.
  - Guard mate scores (immediately widen to full window if `prev_score` is near `MATE_BOUND`).
- **Acceptance Criteria:**
  - Verified positive or neutral SPRT; zero infinite re-search loops on oscillating tactical scores.

### BC-046 — Implement Principal Variation Search (PVS / NegaScout) (`src/search.blood`)
- **Priority:** `P1` | **Labels:** `search` | **Depends on:** `BC-043`
- **Scope:**
  - First move searched with full window `(-beta, -alpha)` on PV nodes.
  - Subsequent moves searched with zero window `(-alpha - 1, -alpha)`.
  - If score falls inside `(alpha, beta)` on a PV node, re-search with full window `(-beta, -alpha)`.
  - Pass explicit `is_pv: bool` cleanly through search so pruning heuristics (NMP, RFP, LMP, LMR) know whether they are on a PV line.
- **Acceptance Criteria:**
  - Measurable node reduction at depth 8–10; SPRT-verified.

### BC-047 — Implement Check Extensions (`src/search.blood`)
- **Priority:** `P1` | **Labels:** `search` | **Depends on:** `BC-046`
- **Scope:**
  - Extend depth by `+1` when `is_in_check` (before entering move loop or on checking moves).
  - Cap total extensions / respect `MAX_PLY` so perpetual-check branches cannot blow the stack or hang search time!
- **Acceptance Criteria:**
  - Tactical mate-depth benchmark improves; SPRT-verified.

### BC-048 — Implement Null Move Pruning (NMP) with Zugzwang guards (`src/search.blood`)
- **Priority:** `P1` | **Labels:** `search` | **Depends on:** `BC-046`, `BC-021`
- **Scope:**
  - Guards: `!is_pv`, `!in_check`, `depth >= 3`, `static_eval >= beta`, previous move was NOT a null move (no double-null!), **non-pawn material > 0** (basic Zugzwang protection!).
  - Dynamic reduction `R = 2 + depth / 4` (optionally `+ min(3, (eval - beta) / 200)`).
  - Make null move (`ep_sq` cleared, Zobrist updated properly!), zero-window search `(-beta, -beta + 1)` at `depth - 1 - R`, unmake null move.
  - Clamp mate return scores (do NOT return false `>= MATE_BOUND` from a null-move cutoff!).
  - Consider verification search at high depth (e.g., `depth >= 12`) to prevent zugzwang blunders in tricky endgames.
- **Acceptance Criteria:**
  - Passes known zugzwang regression test FENs; strong positive SPRT.

### BC-049 — Implement Reverse Futility Pruning (Static Null Move Pruning) (`src/search.blood`)
- **Priority:** `P2` | **Labels:** `search` | **Depends on:** `BC-048`
- **Scope:**
  - On non-PV, non-check nodes with shallow depth (e.g., `depth <= 6..8`), if `static_eval - margin * depth >= beta` (guard mate scores!), return `static_eval`.
  - Tune margin via SPRT (optionally factor `improving` flag once `BC-053` lands).
- **Acceptance Criteria:**
  - SPRT-verified Elo gain.

### BC-050 — Implement Futility Pruning & Late Move Pruning (LMP) (`src/search.blood`)
- **Priority:** `P2` | **Labels:** `search` | **Depends on:** `BC-046`
- **Scope:**
  - Skip quiet, non-checking, non-promoting moves at shallow depths when `!is_pv`, `!in_check`, and `alpha`/`beta` are non-mate:
    - **Futility pruning:** `static_eval + futility_margin(depth) <= alpha`
    - **LMP:** `quiet_moves_searched >= lmp_threshold(depth)`
  - Ensure you still record/avoid false checkmate (don't prune the *first* legal move if needed — `moves_searched > 0`!).
- **Acceptance Criteria:**
  - SPRT-verified Elo gain with zero missed-mate regressions on stalemate/checkmate edge cases.

### BC-051 — Implement Late Move Reductions (LMR) with precomputed lookup table (`src/search.blood`)
- **Priority:** `P2` | **Labels:** `search`, `perf` | **Depends on:** `BC-046`, `BC-043`
- **Scope:**
  - Precompute `LMR_TABLE[MAX_DEPTH][MAX_MOVES]` using `log(d) * log(m)` once at startup (zero `f64` math in hot loop!).
  - Reduce quiet moves after the first few moves (`moves_searched >= 2..3`, `depth >= 3`) when `!in_check`, `!gives_check`, `!is_promotion`.
  - Adjust reduction less aggressively (or zero) for PV nodes, killers/countermoves, and good history moves; adjust deeper when `!improving`.
  - Re-search sequence: reduced zero-window → if beats `alpha`, full-depth zero-window → if `is_pv` and inside `(alpha, beta)`, full-depth full-window!
  - Clamp reduced depth to `>= 1` (don't drop directly into `qsearch` accidentally!).
- **Acceptance Criteria:**
  - Reaches significantly higher depths in same time; strong positive SPRT.

### BC-052 — Implement Internal Iterative Reduction (IIR) (`src/search.blood`)
- **Priority:** `P2` | **Labels:** `search` | **Depends on:** `BC-041`, `BC-046`
- **Scope:**
  - When `depth >= 4` and no TT move is found (on PV or cut nodes depending on SPRT), reduce `depth -= 1`.
- **Acceptance Criteria:**
  - SPRT-verified neutral/positive.

### BC-053 — Implement `improving` heuristic (`src/search.blood`)
- **Priority:** `P2` | **Labels:** `search` | **Depends on:** `BC-049`, `BC-050`, `BC-051`
- **Scope:**
  - Store `eval_stack[MAX_PLY]` (unset sentinel when in check).
  - Compute `improving = !in_check && ply >= 2 && static_eval > eval_stack[ply - 2]`.
  - Tighten RFP, LMP, and LMR when `!improving`; relax when `improving`.
- **Acceptance Criteria:**
  - SPRT-verified Elo gain.

### BC-054 — Upgrade eval to tapered PeSTO-style Midgame/Endgame PSTs (`src/eval.blood`)
- **Priority:** `P1` | **Labels:** `eval` | **Depends on:** `BC-029`
- **Scope:**
  - Maintain separate MG and EG piece values and PSTs (standard PeSTO tables — credit properly in docs!).
  - Compute game phase (`N=1, B=1, R=2, Q=4`, capped at `MAX_PHASE = 24`).
  - Taper cleanly with integer math: `(mg * phase + eg * (24 - phase)) / 24` (verify no overflow and check rounding behavior for negative scores!).
  - Add small side-to-move tempo bonus (test via SPRT).
  - Keep mirroring symmetry test (`eval(pos) == eval(mirror(pos))`) passing!
- **Acceptance Criteria:**
  - Strong SPRT gain over flat material+PST baseline; symmetry test passes.

### BC-055 — Add classical positional evaluation terms (each SPRT-gated!) (`src/eval.blood`)
- **Priority:** `P2` | **Labels:** `eval` | **Depends on:** `BC-054`
- **Scope:**
  - Implement and **individually SPRT-test** each term (keep only winners!):
    - Pawn structure (bitboard masks): passed pawns (rank-scaled, free/blocked), isolated pawns, doubled pawns, connected/phalanx pawns
    - Optional small Pawn Hash Table (`pawn_hash` incremental in `board.blood`)
    - Piece mobility (N/B/R/Q safe squares excluding friendly pieces & enemy pawn attacks)
    - Rooks on open / semi-open files & 7th rank
    - *(Canonical owners for overlapping terms: bishop pair → `BC-106`, king safety → `BC-107`, opposite-colored bishops → `BC-088`.)*
- **Acceptance Criteria:**
  - Every retained term has a recorded positive SPRT result; symmetry test still passes.

### BC-056 — Implement tournament Time Management + `Move Overhead` (`src/search.blood` + `src/uci.blood`)
- **Priority:** `P1` | **Labels:** `search`, `uci` | **Depends on:** `BC-037`, `BC-045`
- **Scope:**
  - Expose UCI option `Move Overhead` (default `30`–`50` ms, range `0..=5000`) subtracted from available clock to prevent GUI IPC time forfeits.
  - Separate **soft limit** (don't start next iterative deepening depth) and **hard limit** (abort mid-search inside node check).
  - Handle `wtime`/`btime`/`winc`/`binc`/`movestogo` cleanly (including `movestogo = 1`, `time <= overhead`, and sudden death).
  - Add dynamic time scaling: spend slightly more on root score drop / PV instability, slightly less on obvious single/forced moves (test via SPRT!).
  - Write unit tests using Blood's `std.sys.Clock.Test` + `TestControl`.
- **Acceptance Criteria:**
  - Zero time forfeits in 200+ fast blitz/bullet games (`1+0.01`, `10+0.1`).

### BC-057 — Set up SPRT & gauntlet Elo measurement pipeline (`scripts/` + `docs/writeup.md`)
- **Priority:** `P2` | **Labels:** `testing`, `perf` | **Depends on:** `BC-039`
- **Scope:**
  - Add reproducible FastChess / CuteChess CLI scripts (`scripts/sprt.blood`, `scripts/gauntlet.blood`) with an unbiased opening suite (e.g., UHO/8moves_v3 EPD, documenting license/source).
  - Document standard test protocol (`elo0=0, elo1=5` or `10`, `alpha=0.05, beta=0.05`, TC `8+0.08` or `10+0.1`, fixed hash).
  - Enforce discipline: record every accepted AND rejected patch in `docs/writeup.md`.
- **Acceptance Criteria:**
  - One-command A/B SPRT run works between two compiled `bloodchess.exe` binaries (e.g., `base` vs `candidate`).

### BC-058 — Blood `v0.0.27` profiling, assembly audit & compiler optimization pass
- **Priority:** `P2` | **Labels:** `perf`, `blood-dx` | **Depends on:** `BC-051`, `BC-054`
- **Scope:**
  - Run `blood profile --lines`, `--asm`, `--alloc`, `--static`, and `--prove` on `perft` and fixed-depth `search`.
  - Inspect generated assembly for:
    - Residual `bounds_check` / `integer_overflow` traps left inside `pop_lsb`, magic indexing, `is_square_attacked`, `make_move` (Blood keeps overflow checks in release!).
    - Any unintended `buffer_copies()` or large-struct copies (e.g., `MoveList`, `Board`, `AttackTables`).
  - Experiment with:
    - `blood build --opt 3 --lto thin`
    - PGO (`--pgo generate` → `llvm-profdata` → `--pgo use=merged.profdata`)
    - `BLOOD_CPU=native` vs `x86-64-v3` vs `generic`
    - Staged move generation (canonical owner: **`BC-074`**)
    - Incremental MG/EG/phase evaluation updates inside `make_move` if `eval` dominates profile.
  - Guard every change with `blood bench --compare baseline` and verify Elo/NPS gain.
- **Acceptance Criteria:**
  - Before/after NPS, instruction count, and assembly findings documented in `docs/writeup.md`.

### BC-059 — Build tactical benchmark suite (WAC / STS) & determinism test
- **Priority:** `P2` | **Labels:** `testing`, `search` | **Depends on:** `BC-054`, `BC-056`
- **Scope:**
  - Scripted UCI runner testing Win At Chess (WAC 300) or STS positions at fixed depth/nodes/time and tracking solved count across versions.
  - Add fixed-node determinism test confirming repeated `go nodes 100000` calls on the same position produce identical depth, score, and PV (after `ucinewgame`).
- **Acceptance Criteria:**
  - Baseline WAC score recorded; determinism test passes reliably.

### BC-060 — Complete UCI option surface & edge-case hardening (`src/uci.blood`)
- **Priority:** `P2` | **Labels:** `uci` | **Depends on:** `BC-041`, `BC-056`
- **Scope:**
  - Finalize options: `Hash`, `Clear Hash`, `Move Overhead`, `Threads` (fixed `1..=1` in v1).
  - Explicitly document `UCI_Chess960` as unsupported in v1 (do NOT advertise it or silently misplay FRC castling!).
  - Audit edge cases: duplicate `go`, `stop` when idle, `go mate`, `go searchmoves`, `position` immediately after `stop`, `setoption` during/before `isready`, huge `wtime`/`btime` (`u64`), negative clock values sent by buggy GUIs (clamp to `0` safely without `(-x).to_u64()` wrap trap!).
- **Acceptance Criteria:**
  - All listed edge cases covered in `tests/uci_tests.blood`.

---

## Milestone 4 — Polish, Retrospective & v2 Stretch Goals

### BC-061 — Complete `docs/writeup.md` engineering retrospective
- **Priority:** `P3` | **Labels:** `documentation`, `blood-dx` | **Depends on:** `BC-058`, `BC-059`
- **Scope:**
  - Document final architecture, module map, perft/search NPS numbers, WAC scores, and SPRT Elo progression chart.
  - Write candid Blood `v0.0.27` DX retrospective: wins (`@overflow(wrap)`, `@budget`, typed effects/mocked UCI, `std.u64.*`, `blood profile`), friction (experimental Windows target, blocking `Stdio`, release overflow checks, pre-alpha compiler quirks, missing non-blocking stdin), and workarounds.
- **Acceptance Criteria:**
  - `docs/writeup.md` reflects final v1 state accurately with no `—` placeholder cells left.

### BC-062 — Release packaging, reproducible build script & README polish
- **Priority:** `P3` | **Labels:** `documentation`, `toolchain` | **Depends on:** `BC-061`
- **Scope:**
  - Clean versioned release build script, binary verification (`uci` / `perft 6`), README setup guide for CuteChess/FastChess/Arena, and proper credits/licenses (e.g., PeSTO tables, EPD suites, opening books).
  - Tag `v1.0.0` (or `v0.1.0`) when all M0–M3 P0/P1 issues are closed.
- **Acceptance Criteria:**
  - Clean checkout can reproduce the release binary and pass verification from README instructions alone.

### BC-063 — Stretch: Texel Tuning for eval parameters
- **Priority:** `P4` | **Labels:** `eval`, `enhancement` | **Depends on:** `BC-055`
- **Scope:**
  - Build offline Texel tuner (coordinate descent / Adam over sigmoid MSE against quiet labeled game results) to optimize MG/EG piece values, PSTs, and positional term weights.
- **Acceptance Criteria:**
  - Tuned parameters pass SPRT against hand-tuned v1 eval.

### BC-064 — Multi-threaded Lazy SMP search
- **Priority:** `P2` (was `P4`: it is the largest gain in speed that is left) | **Labels:** `search`, `perf`, `enhancement` | **Depends on:** `BC-060`
- **Scope:** in steps, one pull request each. One thread must stay as fast as now and keep the `bench` number.
  1. **Shared table:** several threads read and write the transposition table without locks. A torn entry must be noticed, for example with an XOR key, and never used. Find out first what Blood allows here (`std.tasks`, `std.sync`).
  2. **Helper threads:** each has its own board, history and accumulators, and searches the same position. The main thread alone decides the move and the time. `stop` and `quit` must end all of them, see `scripts/shutdown_test.py`.
  3. **`Threads` option:** it is always 1 today and any value is ignored. Count the nodes of all threads, with counters that do not share a cache line (`std.sync.CachePadded<T>`).
  4. **Measure:** nodes per second and strength with 1, 2, 4 and 6 threads.
- BC-100 (#100) is for later, once this works.
- **Acceptance Criteria:**
  - More nodes per second with each added thread up to the number of cores, logged in section 7.
  - 4 threads beat 1 thread in a timed match on an idle PC.
  - No crash, hang or illegal move in the fuzz and shutdown tests with several threads.

### BC-065 — Stretch: WebAssembly build & browser-playable board
- **Priority:** `P4` | **Labels:** `enhancement`, `toolchain`, `blood-dx` | **Depends on:** `BC-060`
- **Scope:**
  - Compile engine core to Blood's WebAssembly target.
  - Replace/adapt `std.sys.Stdio` / `Clock` layer and check TT + magic table memory footprint under Wasm limits.
  - Build lightweight browser UI talking UCI-style messages to the Wasm worker.
- **Acceptance Criteria:**
  - Engine plays a complete legal game directly inside a browser tab with no server backend.

### BC-066 — Stretch: NNUE evaluation (`std.simd`)
- **Priority:** `P4` | **Labels:** `eval`, `perf`, `enhancement` | **Depends on:** `BC-060`
- **Scope:**
  - Implement simple quantized NNUE architecture (e.g., `768 -> N -> 1` or `768x2 -> N -> 1` SCReLU), incremental accumulator updates in `make_move` / `unmake_move`, and SIMD acceleration via `std.simd` on `x86-64-v3`.
  - Document training data pipeline and quantized net embedding/loading.
- **Acceptance Criteria:**
  - Beats classical v1 eval decisively in SPRT.

### BC-067 — Stretch: Polyglot opening book & Syzygy endgame tablebases
- **Priority:** `P4` | **Labels:** `enhancement`, `search` | **Depends on:** `BC-060`
- **Scope:**
  - Optional Polyglot book probing (big-endian binary parsing via `std.bytes`, own RNG seed) and/or Syzygy WDL/DTZ probing (pure Blood vs C FFI to Fathom via `blood guide ffi`).
- **Acceptance Criteria:**
  - Controlled via standard UCI options (`BookFile`, `SyzygyPath`), zero regressions when disabled.

### BC-068 — Stretch: Pondering & root-exclusion `MultiPV`
- **Priority:** `P4` | **Labels:** `uci`, `search`, `enhancement` | **Depends on:** `BC-035`, `BC-060`
- **Scope:**
  - `go ponder` + `ponderhit` state transitions (never emit `bestmove` before `stop`/`ponderhit`!; validate `ponder` move legality!).
  - Root-exclusion `MultiPV` (`1..=N`) excluding previously found best moves in root search (single-pass alternative researched in `BC-089`).
  - *(Note: `UCI_ShowWDL` canonical owner is `BC-103`.)*
- **Acceptance Criteria:**
  - Verified in CuteChess/FastChess with ponder enabled and MultiPV GUI analysis.

---

## Stockfish (Glaurung) & Torch Design Study Additions (`BC-069`–`BC-095`)

### Why These Issues Were Added (Key Lessons)
- **Stockfish (forked from Tord Romstad's Glaurung 2.1 in Nov 2008 by Marco Costalba, joined by Romstad, Joona Kiiski & Gary Linscott):**
  - Clean modular split (`bitboard`, `position`/`StateInfo`, `movegen`, `movepick`, `search`, `tt`, `evaluate`, `uci`) with **precomputed attack/pin/check metadata** (`checkers`, `blockersForKing`, `pinners`, `checkSquares`) so legality and `gives_check` checks are O(1) instead of trial `make_move`/`unmake_move`.
  - **Tord Romstad's Fancy Magic Bitboards** to keep sliding tables compact in cache.
  - **Lazy staged `MovePicker`** so cutoffs avoid generating/sorting quiet moves altogether.
  - **32-byte TT clusters** (3 entries + padding aligned to half a 64-byte cache line), **cuckoo hashing** for early repetition detection, **singular/double extensions + Multi-Cut**, **ProbCut**, **evaluation correction history**, and **exact `bench` node-count signatures** separating non-functional refactors from Elo-tested patches (Fishtest).
- **Torch (Chess.com, greenfield rewrite released July 2023 by Andrew Grant [`Ethereal`/`OpenBench`], Finn Eggers & Kim Kåhre [`Koivisto`], Jay Honnold [`Berserk`], Michael Whiteley & Dietrich Kappe [`Dragon`]):**
  - Proved that a **from-scratch greenfield codebase** with clean memory layouts, disciplined **OpenBench** verification (`bench` + SPRT + **SPSA** tuning), and **zero legacy technical debt** can challenge Stockfish almost immediately.
  - Heavy reliance on the **history suite** (butterfly, 1-/2-/4-ply continuation history, capture history, gravity malus, history-informed LMR), **self-play `datagen`**, **external NNUE training (`PyTorch-NNUE`/Bullet-style quantized trainers)**, **aggressive CPU/SIMD/cache optimization**, and **platform-oriented features** (e.g., efficient single-pass `MultiPV` analysis and calibrated human-play modes).

*These issues slot into M1–M4 alongside `BC-001`–`BC-068` without renumbering existing IDs.*

---

### A. Early Foundations & Greenfield Architecture

#### BC-069 — Split `StateInfo` stack & precompute `checkers`, `blockers_for_king`, `pinners`, `check_squares` (`src/board.blood`)
- **Priority:** `P1` | **Labels:** `architecture`, `movegen`, `perf` | **Depends on:** `BC-021`, `BC-023`
- **Inspired by:** Stockfish's `Position` + `StateInfo` singly-linked stack (adapted to Blood's fixed array index — zero raw pointers, zero heap allocation).
- **Scope:**
  - Extend `UndoInfo` into a richer `StateInfo` entry stored in the fixed history array (`st = history[ply]`, previous state = `history[ply - 1]`):
    - `captured_piece`, `castling`, `ep_sq`, `halfmove`, `zobrist_hash`, `pawn_hash`, `non_pawn_hash[2]` (for `BC-083`!)
    - `checkers: u64` (all enemy pieces directly checking our king)
    - `blockers_for_king[2]: u64` (friendly & enemy pieces blocking sliding attacks to each king)
    - `pinners[2]: u64` (enemy sliders pinning against each king)
    - `check_squares[6]: u64` (squares from which piece type `pt` delivers direct check to enemy king)
    - `repetition: i32` (ply distance to prior repeat, or flag)
  - Update lazily or incrementally in `make_move` / `make_null_move` (`update_king_threats`).
- **Acceptance Criteria:**
  - `check_invariants` asserts every `StateInfo` bitboard equals a fresh brute-force recomputation across random move sequences; zero heap allocation.

#### BC-070 — Specialized `GenType` move generation & pin-aware fast `is_legal(move)` (`src/movegen.blood`)
- **Priority:** `P1` | **Labels:** `movegen`, `perf` | **Depends on:** `BC-069`, `BC-025`
- **Inspired by:** Stockfish `GenType` (`EVASIONS`, `NON_EVASIONS`, `CAPTURES`, `QUIETS`, `QUIET_CHECKS`, `LEGAL`) + fast `legal(m)`.
- **Scope:**
  - Replace blind `make_move → is_in_check → unmake_move` filtering for every pseudo-legal move with:
    - **Double check (`popcount(checkers) > 1`):** generate **only king moves**.
    - **Single check:** generate king moves + pieces capturing `checker` or landing on `between_bb[king_sq][checker_sq]` (plus special en passant check if checker is double-pushed pawn!).
    - **Fast `is_legal(move)`:** only check full legality when (a) moving the king, (b) capturing en passant (horizontal discovered check!), or (c) `from` is in `blockers_for_king[us]` (verify `from`, `to`, and `king_sq` are collinear via `line_bb`!).
  - Keep the old brute-force generator in tests as a **differential oracle**!
- **Acceptance Criteria:**
  - Exact same legal move sets & perft counts as `BC-026` across all 6 positions; measurable `perft` NPS speedup recorded in `docs/writeup.md`.

#### BC-071 — Upgrade plain magics to Fancy Magic Bitboards (`src/attacks.blood`)
- **Priority:** `P2` | **Labels:** `movegen`, `perf` | **Depends on:** `BC-015`, `BC-016`
- **Inspired by:** Tord Romstad's Glaurung/Stockfish fancy magic bitboards.
- **Scope:**
  - Shrink sliding attack table memory using per-square offset + variable-size slices packed tightly into a single contiguous array (avoiding worst-case 4096-entry stride per rook square and 512-entry stride per bishop square).
  - Still avoid `pdep`/`pext` (AMD Zen 1/2 penalty per Blood `perf.md`).
  - Benchmark L1/L2 cache impact vs plain magics (`BC-015`) via `blood bench --compare` and `blood profile --asm`.
- **Acceptance Criteria:**
  - Matches slow ray-casting oracle on every square & every blocker config; smaller table footprint and equal-or-better perft NPS.

#### BC-072 — Add Stockfish/OpenBench-style `bench` node-count signature command (`src/uci.blood` + `src/search.blood`)
- **Priority:** `P1` | **Labels:** `testing`, `uci`, `architecture` | **Depends on:** `BC-037`
- **Inspired by:** Stockfish Fishtest `bench` & Andrew Grant's OpenBench signature verification.
- **Scope:**
  - Add UCI + CLI command `bench [depth]` (default fixed depth, e.g., `10`–`12`, fixed `Hash`, fixed `Threads=1`) searching a curated suite of 15–50 diverse positions (opening, sharp tactics, quiet positional, endgame, pawn promo, castling, zugzwang, check).
  - Clear TT/histories between positions (or match a documented convention) and print total `nodes`, `elapsed_ms`, and `nps`:
    ```text
    Nodes searched  : <exact_signature>
    Nodes/second    : <nps>
    ```
  - Enforce invariant: **non-functional** refactors, Blood syntax cleanups, and pure speed optimizations **must** preserve the exact node-count signature bit-for-bit!
- **Acceptance Criteria:**
  - Running `bloodchess.exe bench` twice produces the exact same node signature; CI/script checks signature stability on refactor commits.

#### BC-073 — Introduce unified `SearchStack` frame & `NodeType`/`cut_node` tracking (`src/search.blood`)
- **Priority:** `P1` | **Labels:** `search`, `architecture` | **Depends on:** `BC-046`
- **Inspired by:** Stockfish's `Stack* ss` & Ethereal's clean per-ply frame.
- **Scope:**
  - Consolidate scattered per-ply arrays into a single fixed `SearchStack` array (`[SearchStack; MAX_PLY + 8]` with safe padding offset so `ply - 2` / `ply - 4` never bounds-trap!):
    - `static_eval: i32`, `excluded_move: Move`, `current_move: Move`, `killers: [Move; 2]`, `in_check: bool`, `tt_pv: bool`, `tt_hit: bool`, `move_count: u16`, `cutoff_cnt: u8`, `cont_hist_idx: u16` (or piece/to pair), `double_extensions: u8`.
  - Pass explicit `NodeType` (`Root`, `PV`, `NonPV`) and `cut_node: bool` down the recursion.
- **Acceptance Criteria:**
  - Preserves exact `bench` signature (`BC-072`) during refactor; zero bounds checks on `ply - 2` / `ply - 4` lookups.

#### BC-074 — Implement lazy staged `MovePicker` state machine (`src/search.blood`)
- **Priority:** `P1` | **Labels:** `search`, `perf`, `architecture` | **Depends on:** `BC-043`, `BC-044`, `BC-070`, `BC-073`
- **Inspired by:** Stockfish's `MovePicker` & Ethereal's staged move picker.
- **Scope:**
  - Yield moves lazily one at a time across explicit stages:
    1. `TT_MOVE` (skip generation entirely on TT-move cutoff!)
    2. `GEN_CAPTURES` → score captures by MVV-LVA + capture history (`BC-082`)
    3. `GOOD_CAPTURES` (filter via `SEE >= threshold`; defer losing captures to stage 7!)
    4. `REFUTATIONS` (killer 1, killer 2, countermove — validated pseudo-legal!)
    5. `GEN_QUIETS` → score quiets by butterfly + continuation histories (`BC-082`)
    6. `QUIETS` (partial selection sort; allow `skip_quiets` flag from LMP/futility!)
    7. `BAD_CAPTURES`
  - Dedicated lightweight pipelines for `EVASIONS` (when in check) and `QSEARCH` (captures + queen promos + optional checks).
  - Strictly deduplicate `tt_move`, killers, and countermove so no move is **ever** searched twice!
- **Acceptance Criteria:**
  - Unit test confirms `MovePicker` yields the exact same set of legal moves as `generate_legal` (no duplicates, no missing moves) across perft/tactical FENs; `bench` shows dramatic reduction in generated quiet moves on cut nodes.

#### BC-075 — Centralize search/eval constants into `TuneParams` for SPSA (`src/search.blood` + `src/uci.blood`)
- **Priority:** `P2` | **Labels:** `architecture`, `search`, `eval` | **Depends on:** `BC-051`, `BC-054`
- **Inspired by:** Ethereal/OpenBench & Fishtest tunable-parameter workflow.
- **Scope:**
  - Pull all magic numbers (RFP slope/offset, NMP base/div/eval-scale, LMP table coefficients, LMR base/div, aspiration delta, ProbCut margin, singular margin, history bonus/malus/caps, TM soft/hard factors, 50-move damping) into a single `TuneParams` struct.
  - Optionally gate UCI `option` exposure behind a debug/tune flag so release binaries stay clean while tuning runs can override parameters at runtime without recompiling!
- **Acceptance Criteria:**
  - Zero magic search/eval tuning constants scattered outside `TuneParams`; exact `bench` signature unchanged.

#### BC-076 — Establish Fishtest/OpenBench patch taxonomy & verification template (`docs/` + `scripts/`)
- **Priority:** `P1` | **Labels:** `testing`, `documentation` | **Depends on:** `BC-057`, `BC-072`
- **Inspired by:** Stockfish Fishtest & Andrew Grant's OpenBench engineering discipline.
- **Scope:**
  - Define two strict commit/PR classes:
    - **Non-functional (speed/cleanup):** MUST print identical `bench` signature + show NPS gain (or cleaner code with zero regression).
    - **Functional (strength/search/eval):** MUST pass STC SPRT (e.g., `8+0.08` or `10+0.1`, `elo0=0, elo1=5`) and, for large changes, LTC SPRT (`40+0.4` or `60+0.6`).
  - Record every tested patch (accepted **and** rejected) in a concise log so failed ideas aren't re-tried blindly (single shared log with `BC-057`).
- **Acceptance Criteria:**
  - Documented in `AGENTS.md` / `docs/writeup.md` with copy-pasteable `bench` + `sprt` commands.

---

### B. Stockfish & Torch High-Impact Search & Memory Primitives

#### BC-077 — Upgrade TT to 32-byte clusters (3 entries × 10 bytes + 2-byte pad) with static eval caching (`src/tt.blood`)
- **Priority:** `P2` | **Labels:** `tt`, `perf` | **Depends on:** `BC-041`
- **Inspired by:** Stockfish's iconic 3-entry / 32-byte cluster (two clusters fit exactly inside one 64-byte CPU cache line!).
- **Scope:**
  - Pack each entry tightly into 10 bytes: `key16: u16`, `best_move: u16`, `score: i16`, `static_eval: i16`, `depth: u8`, `gen_bound8: u8` (`5-bit age | 1-bit tt_pv | 2-bit bound`).
  - Group 3 entries + 2-byte padding = 32 bytes per cluster; verify exact struct size/alignment in Blood `v0.0.27`!
  - Replacement policy within cluster: match `key16` first; otherwise replace entry minimizing `depth - 8 * age_distance` (protecting recent/deep entries!).
  - Test collision resilience carefully because `key16` has higher collision rate than full `key64` — pseudo-legality validation (`BC-042`) becomes **mandatory**!
- **Acceptance Criteria:**
  - Verified struct size `<= 32` bytes per cluster; passes collision-safety tests and SPRT vs single-slot TT.

#### BC-078 — Implement Cuckoo Hashing early repetition detection (`src/board.blood` + `src/search.blood`)
- **Priority:** `P2` | **Labels:** `search`, `perf` | **Depends on:** `BC-027`, `BC-069`
- **Inspired by:** Marcel van Kervinck's algorithm adopted in Stockfish (`has_game_cycle`).
- **Scope:**
  - Build a fixed-size `8192`-slot cuckoo hash table at startup mapping XORed reversible piece-move deltas (`hash ^ next_hash`) to their encoded `Move` (`from`, `to`).
  - In search, when `halfmove >= 3` and `alpha < DRAW_SCORE`, probe whether *any* single legal reversible move from the current position reaches a previously seen hash in the current branch — return `DRAW_SCORE` immediately without descending an extra ply!
  - Guard against castling/en-passant/pawn moves (only reversible non-pawn, non-capture, non-castling moves belong in the cuckoo table) and verify pseudo-legality + empty path (`between_bb`).
- **Acceptance Criteria:**
  - Unit tests confirm instant cycle detection on knight/rook/queen shuffles and zero false positives across random FENs; SPRT-verified.

#### BC-079 — Reuse TT `static_eval`, refine eval with TT bounds & propagate `tt_pv` (`src/search.blood`)
- **Priority:** `P1` | **Labels:** `search`, `tt`, `eval` | **Depends on:** `BC-041`, `BC-073`
- **Inspired by:** Stockfish, Ethereal, and Berserk.
- **Scope:**
  - Store unadjusted `raw_eval` inside TT entries so transposed positions skip calling `evaluate()` entirely (noticeable NPS gain, huge once eval gets heavier!).
  - Refine `eval` from TT hit: if `tt_bound == EXACT`, or (`LOWER` and `tt_score > eval`), or (`UPPER` and `tt_score < eval`) — and `!is_mate_score(tt_score)` — use `tt_score` as the node's adjusted `eval` for RFP/NMP/FP decisions!
  - Propagate `ss.tt_pv = is_pv || tt_entry.pv` so former PV nodes keep conservative pruning/LMR even after dropping off the current window.
- **Acceptance Criteria:**
  - Positive SPRT and fewer `evaluate()` calls per million nodes.

#### BC-080 — Implement Singular Extensions, Double Extensions & Multi-Cut (`src/search.blood`)
- **Priority:** `P2` | **Labels:** `search` | **Depends on:** `BC-073`, `BC-074`, `BC-047`
- **Inspired by:** Stockfish, Ethereal, and Berserk.
- **Scope:**
  - When `!is_root`, `depth >= 6..8`, `excluded_move == MOVE_NONE`, TT move exists with `tt_depth >= depth - 3`, `!is_mate_score(tt_score)`, and bound is `LOWER`/`EXACT`:
    - Compute `singular_beta = tt_score - k * depth`.
    - Run excluded-move search at `(depth - 1) / 2` with window `[singular_beta - 1, singular_beta]`.
    - **Multi-Cut:** if `score >= singular_beta && singular_beta >= beta`, return `singular_beta` immediately (massive cutoff!).
    - **Negative extension:** if `tt_score >= beta` (already beating beta even without TT move), reduce `ext = -1` (or `-2`).
    - **Singular extension:** if `score < singular_beta`, extend `ext = +1` (and **Double Extension** `ext = +2` when `!is_pv && score < singular_beta - double_margin && ss.double_extensions <= 6`!).
  - Guard against re-entering singular search recursively via `ss.excluded_move`!
- **Acceptance Criteria:**
  - Strong improvement on sharp forced-move tactical suites (WAC/STS) and positive SPRT.

#### BC-081 — Implement ProbCut (Probabilistic Cutoff) (`src/search.blood`)
- **Priority:** `P2` | **Labels:** `search` | **Depends on:** `BC-074`, `BC-044`
- **Inspired by:** Stockfish, Ethereal, and Koivisto.
- **Scope:**
  - On non-PV, non-check nodes with `depth >= 5` and non-mate `beta`:
    - Compute `probcut_beta = beta + margin` (optionally tuned for `improving`).
    - If TT already gives a high enough shallow failure, skip; otherwise iterate captures/promotions passing `SEE >= probcut_beta - static_eval`.
    - First run `qsearch(-probcut_beta, -probcut_beta + 1)`; only if it fails high, run reduced search at `depth - 4`.
    - On fail-high (`>= probcut_beta`), store into TT at `depth - 3` and return `score`!
- **Acceptance Criteria:**
  - Positive SPRT at STC and LTC with no missed mate regressions.

#### BC-082 — Full History Heuristic Suite: Butterfly, Continuation (1-/2-/4-ply), Capture History & Gravity Malus (`src/search.blood`)
- **Priority:** `P2` | **Labels:** `search`, `perf` | **Depends on:** `BC-073`, `BC-074`
- **Inspired by:** Ethereal / Torch / Stockfish move ordering & LMR engine.
- **Scope:**
  - Replace basic `[color][from][to]` history with:
    - **Butterfly / Quiet History:** `[color][from][to]` (consider threat-indexed variant later!).
    - **Continuation History:** `[prev_piece][prev_to][piece][to]` indexed via `SearchStack` at `ply - 1` (countermove), `ply - 2` (follow-up move!), and `ply - 4` (deep motif!). Check exact memory footprint (~1–4 MB — fits L3 cache easily).
    - **Capture History:** `[piece][to][captured_pt]` used alongside MVV-LVA in `GOOD_CAPTURES` / `BAD_CAPTURES` and `QSEARCH`!
  - **Bonus & Malus gravity update:** on beta cutoff by move `m`, reward `m` by `+bonus(depth)` and **penalize all previously searched moves of that class** by `-malus(depth)`, clamped via `h += delta - h * |delta| / MAX_HIST` (overflow-safe `i32` math!).
  - Feed combined history score directly into LMR reduction adjustment!
- **Acceptance Criteria:**
  - Significant jump in first-move beta-cutoff rate and strong positive SPRT.

#### BC-083 — Implement Evaluation Correction History (`PawnCorrHist` & `NonPawnCorrHist`) (`src/search.blood` + `src/eval.blood`)
- **Priority:** `P2` | **Labels:** `search`, `eval` | **Depends on:** `BC-069`, `BC-079`
- **Inspired by:** Modern Stockfish, Berserk, Ethereal, and Torch (one of the highest Elo/LOC search ideas in modern chess!).
- **Scope:**
  - Maintain compact tables keyed by `pawn_hash % CORR_SIZE` (and optionally `non_pawn_hash[us]` / `non_pawn_hash[them]`):
    - Size e.g. `16384` entries × `i16` (32 KB per table — fits L1/L2 cache!).
  - Adjust `static_eval` with bounded weighted sum of correction entries (`clamp(raw_eval + corr / scale, -MATE_BOUND + 1, MATE_BOUND - 1)`).
  - Update correction tables after search when `!in_check`, best move is quiet (not capture/promo), and search score agrees with update guard (`EXACT`, or `LOWER && best > eval`, or `UPPER && best < eval`), using bounded EMA/gravity weight scaled by `depth`!
- **Acceptance Criteria:**
  - Verified positive SPRT even on top of classical PeSTO eval; clean reset on `ucinewgame`.

#### BC-084 — O(1) `gives_check(move)`, main-search SEE Pruning & Quiet History Pruning (`src/search.blood`)
- **Priority:** `P2` | **Labels:** `search`, `movegen`, `perf` | **Depends on:** `BC-069`, `BC-082`, `BC-044`
- **Inspired by:** Stockfish `check_squares`/`blockers_for_king` + Ethereal pruning suite.
- **Scope:**
  - Implement O(1) `gives_check(board, move)` using `StateInfo.check_squares` + `StateInfo.blockers_for_king[them]` (covering direct checks, discovered checks, promotions, castling rook checks, and en passant discovered checks — unit test every single type against `make_move + is_in_check` oracle!).
  - Add SPRT-gated shallow-depth pruning in move loop:
    - **Quiet History Pruning** (prune quiet moves with strongly negative combined history at low depth)
    - **Main-search SEE Pruning** (prune bad quiets with `SEE < -quiet_margin * depth` and bad captures with `SEE < -cap_margin * depth * depth`).
- **Acceptance Criteria:**
  - `gives_check` matches brute-force oracle 100% across all perft/property tests; pruning terms SPRT-verified.

#### BC-085 — Implement 50-move rule evaluation damping (`src/eval.blood` + `src/search.blood`)
- **Priority:** `P2` | **Labels:** `eval`, `search` | **Depends on:** `BC-054`
- **Inspired by:** Stockfish & Ethereal endgame draw awareness.
- **Scope:**
  - Scale static/adjusted eval linearly toward `0` as `halfmove` rises (e.g., `eval = eval * (200 - halfmove) / 200`, guarded so mate scores are untouched!).
  - Prevents engine from confidently hoarding a `+4.0` eval until halfmove 100 unexpectedly forces a draw!
- **Acceptance Criteria:**
  - Tested on high-halfmove winning positions (prefers pawn pushes/captures resetting clock!); SPRT-verified.

#### BC-086 — Root Move tracking, Node-Fraction Time Management & Single-Reply cutoff (`src/search.blood`)
- **Priority:** `P2` | **Labels:** `search`, `uci` | **Depends on:** `BC-056`, `BC-073`
- **Inspired by:** Stockfish, Berserk, and Torch time management.
- **Scope:**
  - Track a `RootMove` struct per legal root move (`mv`, `nodes`, `score`, `prev_score`, `pv`).
  - Scale soft time limit by:
    - **Node fraction:** if `best_move.nodes / total_nodes` is very high (e.g., 0.85), shrink soft limit; if low (contested position), extend soft limit!
    - **Best-move stability:** consecutive iterations choosing the same move lower time spent; switches reset streak and extend time.
    - **Score drop:** falling eval vs previous iteration extends time up to a safe hard cap.
  - Fast exit when only 1 legal root move exists (except in `go infinite` / analysis mode).
- **Acceptance Criteria:**
  - Unit tests verify node-fraction/stability scaling under `std.sys.Clock.Test`; SPRT-verified Elo gain at fixed TC.

#### BC-087 — LMR `cutoff_cnt`, `cut_node` & deeper/shallower re-search refinements (`src/search.blood`)
- **Priority:** `P2` | **Labels:** `search` | **Depends on:** `BC-051`, `BC-073`, `BC-082`
- **Inspired by:** Stockfish / Berserk modern LMR heuristics.
- **Scope:**
  - Track `ss.cutoff_cnt` on child node: if a move fails high in the parent's loop, increment parent's `cutoff_cnt`; raise LMR when `child.cutoff_cnt > 3`.
  - Apply `cut_node` adjustment (`if cut_node { r += 2 }`) and `tt_pv` adjustment (`if ss.tt_pv { r -= 1 }`).
  - After reduced zero-window LMR search beats `alpha`, apply Stockfish's **do-deeper / do-shallower** heuristic comparing score against `best_score + margin` before full re-search.
  - Track and test each sub-term independently via SPRT!
- **Acceptance Criteria:**
  - Each kept sub-term passes SPRT individually (drop losers cleanly).

#### BC-088 — Classical Endgame Recognizers, KPK Bitbase & Draw Scaling (`src/eval.blood`)
- **Priority:** `P2` | **Labels:** `eval` | **Depends on:** `BC-054`, `BC-055`
- **Inspired by:** Glaurung/Stockfish classical evaluation heritage.
- **Scope:**
  - Precompute or embed **KPK (King+Pawn vs King) exact bitbase** (tiny ~24 KB retrogradely solved table — instant 100% exact win/draw knowledge!).
  - Add targeted classical endgame terms/scalers:
    - Opposite-colored bishops draw scaling (divide score when no other majors/minors!)
    - Wrong-colored rook pawn draw check (`K+B+a/h-pawn vs K`)
    - KBN vs K corner mop-up (drives defending king to bishop-colored corner!)
    - Pawnless endgame scaling (e.g., `K+R+B vs K+R`, `K+N+N vs K`).
- **Acceptance Criteria:**
  - Unit tests confirm 100% accuracy on canonical KPK win/draw studies and wrong-bishop rook-pawn draws; positive SPRT.

---

### C. Torch-Style Data, Tuning, Infrastructure & Verification

#### BC-089 — Research & prototype single-pass `MultiPV` extraction (`src/search.blood` + `src/uci.blood`)
- **Priority:** `P2` | **Labels:** `search`, `uci`, `enhancement` | **Depends on:** `BC-060`, `BC-073`
- **Inspired by:** Torch's single-pass MultiPV architecture built for Chess.com Game Review.
- **Scope:**
  - Document and compare standard root-loop exclusion `MultiPV` (`K` searches per depth) against Torch-style single-pass / shared-window `MultiPV` extraction (keeping top-`K` bounds/PVs simultaneously during root search!).
  - Prototype only after core single-PV search hits target strength, benchmarking time-to-depth for `MultiPV=3` and `MultiPV=5`.
- **Acceptance Criteria:**
  - Design note comparing accuracy/NPS of both approaches; verified top-`K` distinct legal PV lines emitted in descending score order.

#### BC-090 — Build automated SPSA parameter tuning driver (`scripts/spsa.blood`)
- **Priority:** `P2` | **Labels:** `testing`, `perf`, `enhancement` | **Depends on:** `BC-057`, `BC-075`
- **Inspired by:** Andrew Grant's OpenBench & Stockfish Fishtest SPSA tuning.
- **Scope:**
  - Build a lightweight local SPSA driver reading `TuneParams` ranges/steps, perturbing parameters `+c/-c` in paired games via FastChess/CuteChess, updating `theta` with decaying step size `a_k`, and writing JSON/CSV convergence logs.
  - Validate the final tuned vector with a clean full SPRT against pre-tune defaults!
- **Acceptance Criteria:**
  - Successfully completes a multi-thousand-game local SPSA tune and reproduces measurable Elo gain in SPRT.

#### BC-091 — Implement self-play training data generator (`datagen`) (`src/datagen.blood`)
- **Priority:** `P2` | **Labels:** `eval`, `enhancement`, `testing` | **Depends on:** `BC-054`, `BC-060`
- **Inspired by:** Torch, Koivisto, Berserk, and Ethereal training pipelines.
- **Scope:**
  - Add a CLI `datagen` subcommand playing ultra-fast self-play games at fixed nodes (e.g., `5,000`–`15,000` nodes/move) from `8–12` random opening plies filtered by `|static_eval| < 300`.
  - Filter out noisy positions (in check, tactical capture best move) and adjudicate decisive/draw games cleanly.
  - Write compact binary output `(position, score, wdl)` suitable for Texel tuning (`BC-063`) or NNUE training (`BC-066`).
  - Support deterministic seed + resumable appending without leaking memory (`blood profile --heap-live`).
- **Acceptance Criteria:**
  - Generates 100k+ valid, deduplicated, verified positions cleanly with flat RSS memory.

#### BC-092 — Spec NNUE quantization, trainer compatibility & Finny Tables (`docs/` + `src/eval.blood`)
- **Priority:** `P2` | **Labels:** `eval`, `perf`, `documentation` | **Depends on:** `BC-066`, `BC-091`
- **Inspired by:** Torch (`PyTorch-NNUE`), Koivisto/Berserk (`Bullet`), and modern Stockfish Finny Tables.
- **Scope:**
  - Write the exact format/math contract before implementing NNUE:
    - Feature topology (e.g., mirrored `768 -> HL -> 1` or king-bucketed `HalfKA`)
    - Quantized **SCReLU** (`clamp(x, 0, QA)^2`), scales (`QA`, `QB`, `EVAL_SCALE`), int16/int32 accumulator overflow proofs (critical under Blood's default checked arithmetic!)
    - Output buckets by material count (modern Torch/Stockfish/Berserk trick!)
    - **Finny Tables** (per-king-bucket cached accumulator snapshots for ultra-fast incremental refreshes when the king crosses buckets!)
    - External trainer format compatibility (PyTorch-NNUE or Bullet).
- **Acceptance Criteria:**
  - Spec verified mathematically against `i16`/`i32` overflow bounds in Blood before writing kernel code.

#### BC-093 — Design WDL evaluation model, dynamic contempt & club-level strength-limiting modes (`src/uci.blood` + `src/eval.blood`)
- **Priority:** `P2` | **Labels:** `uci`, `eval`, `enhancement` | **Depends on:** `BC-060`, `BC-091`
- **Inspired by:** Torch's Chess.com analysis/bot goals and Stockfish's WDL normalization.
- **Scope:**
  - Keep `0` contempt default for objective play/testing.
  - Fit a simple logistic WDL model from self-play games so cp scores map cleanly to Win/Draw/Loss probabilities (supports `UCI_ShowWDL` and normalized centipawns where `+1.00 = 50% win chance`!).
  - Optionally design `UCI_LimitStrength` / `UCI_Elo` (node cap + MultiPV softmax selection) for human-friendly club-level sparring.
- **Acceptance Criteria:**
  - WDL curve fits self-play data within sane calibration error; `0`-contempt default untouched in tournament benchmarks.

#### BC-094 — Audit struct memory layout, cache alignment & TT prefetching in Blood (`src/` + `docs/`)
- **Priority:** `P2` | **Labels:** `perf`, `blood-dx` | **Depends on:** `BC-058`, `BC-077`
- **Inspired by:** Torch's cache/SIMD engineering and Stockfish's TT prefetching.
- **Scope:**
  - Measure exact byte sizes & alignments of `Board`, `StateInfo`, `MoveList`, `SearchStack`, `TTEntry`, `TTCluster`, and history tables in Blood `v0.0.27`.
  - Eliminate unexpected struct padding or oversized stack frames; verify `@align(64)` / `@align(128)` placement for cache-line hygiene.
  - Investigate whether Blood exposes LLVM prefetch intrinsics (for issuing TT prefetch right after updating Zobrist key inside `make_move`, before legality/loop work!).
  - Document `std.simd` readiness on `x86-64-v3` (AVX2) for future NNUE/movegen vectorization.
- **Acceptance Criteria:**
  - Memory layout table and prefetch/SIMD findings recorded in `docs/writeup.md`; any layout tweaks verified with `blood bench --compare`.

#### BC-095 — Build differential cross-engine fuzzing oracle against Stockfish (`scripts/diff_fuzz.py`)
- **Priority:** `P2` | **Labels:** `testing`, `movegen`, `bug` | **Depends on:** `BC-026`, `BC-034`
- **Inspired by:** Differential testing discipline across Glaurung/Stockfish forks and Torch greenfield bring-up.
- **Scope:**
  - Script generating thousands of pseudo-random legal game positions (skewed toward castling, promotions, en passant, double checks, and endgames!) and comparing:
    - `bloodchess` `perft 1..3` divide output vs Stockfish `go perft 1..3`
    - Exact sorted legal UCI move list match on every position
    - Optional check-status / game-over agreement (`bestmove 0000` on mate/stalemate).
  - Print minimal reproducing FEN + move sequence immediately on any mismatch!
- **Acceptance Criteria:**
  - Passes 10,000+ randomized/edge-case positions with zero discrepancies vs reference Stockfish.

---

## Top-Engine Specialty Study Additions (`BC-096`–`BC-119`)

Beyond Stockfish and Torch, each top engine lineage excels at a distinct discipline. This section captures the highest-leverage, Blood-appropriate ideas from each:

| Engine Lineage | What It Does Best / Signature Innovation | Issues |
|---|---|---|
| **Reckless, PlentyChess, Viridithas, Obsidian, Caissa** | Modern 2024–2026 open-source leaders (incl. Rust engines!): fail-soft AB, fractional depth, threat-indexed history & threat-input NNUE, shared SMP correction history, clean-room self-play data, SIMD sparsity | `BC-096`–`BC-102` |
| **Leela Chess Zero (`lc0`)** | True WDL evaluation & Elo-parameterized WDL contempt, strategic/odds-chess risk calibration, DAG transposition-aware graph search | `BC-103`–`BC-105` |
| **Komodo Dragon** (Larry Kaufman & Mark Lefler) | Quadratic material-imbalance tables, pawn-count exchange-sac scaling, king-attack danger curves, personalities, hybrid AB/MCTS mode | `BC-106`–`BC-109` |
| **Fruit, Texel, Crafty** | Clean orthogonal classical eval + `eval` trace (Letouzey), Texel tuning `K`/holdout discipline (Österlund), fail-low panic TM & persistent learning (Hyatt) | `BC-110`–`BC-114` |
| **Shredder, HIARCS, Fritz** + Cross-Engine Tooling | Internal 5-piece endgame heuristics (Shredder), strong low-node/small-RAM play (HIARCS), PGN blunder-analysis UX (Fritz), search-tree stats & UCI chaos fuzzing | `BC-115`–`BC-119` |

---

### A. Modern Open-Source Leaders (`Reckless`, `PlentyChess`, `Viridithas`, `Obsidian`, `Caissa`)

#### BC-096 — Standardize Fail-Soft Alpha-Beta across search & `qsearch` (`src/search.blood`)
- **Priority:** `P1` | **Labels:** `search`, `architecture` | **Depends on:** `BC-031`, `BC-032`
- **Inspired by:** `Reckless`, `PlentyChess`, `Viridithas`, and `Stockfish`.
- **Scope:**
  - Always initialize `best_score = -INF` and return `best_score` instead of hard-clamping returns to `alpha` / `beta`.
  - Ensure TT store uses `best_score` vs **original** `alpha`/`beta` (`UPPER` if `<= orig_alpha`, `LOWER` if `>= beta`, else `EXACT`), and aspiration windows widen using returned exact fail-low/fail-high scores!
  - In `qsearch`, return `stand_pat` / `best_score` fail-soft (never accidentally return uninitialized `-INF` when all captures are pruned!).
- **Acceptance Criteria:**
  - Explicit tests verifying fail-soft bounds, TT bound classification, and zero `-INF` leakage when in check or under delta/SEE pruning.

#### BC-097 — Fixed-point Fractional Depth for LMR & extensions (`src/search.blood`)
- **Priority:** `P2` | **Labels:** `search`, `perf` | **Depends on:** `BC-051`, `BC-075`
- **Inspired by:** `PlentyChess` & `Viridithas` pushing fractional depth deeper into search heuristics.
- **Scope:**
  - Evaluate representing LMR reduction/extension adjustments in fixed-point units (e.g., `1024 = 1 ply` or `16 = 1 ply`, converting to integer ply at recursion boundary) so fine-grained factors (`improving`, `cut_node`, `tt_pv`, history, `cutoff_cnt`) accumulate smoothly instead of suffering repeated integer truncation!
  - Keep `TuneParams` compatible with SPSA (`BC-090`) and avoid `f64` in the hot loop.
- **Acceptance Criteria:**
  - SPRT-tested against integer-only LMR; zero float ops in hot search path.

#### BC-098 — Threat-Indexed Quiet History & Attack-Aware Move Ordering (`src/search.blood`)
- **Priority:** `P2` | **Labels:** `search`, `perf` | **Depends on:** `BC-069`, `BC-082`
- **Inspired by:** `PlentyChess`, `Reckless`, and modern `Stockfish`.
- **Scope:**
  - Maintain bitboard(s) of squares attacked by enemy pieces (especially lesser-piece threats: pawn attacks against minors/majors, minor attacks against rooks/queens!).
  - Index quiet history (or add a dedicated `threat_history` term) by whether `from` and `to` are currently threatened (`[color][from_threatened][to_threatened][from][to]`), rewarding moves that escape threats safely and penalizing moves stepping into enemy attacks!
- **Acceptance Criteria:**
  - Measurable node reduction / higher cutoff rate; SPRT-verified.

#### BC-099 — Extend NNUE Spec with Threat-Input & Pawn-Pair Features (`docs/` + `src/eval.blood`)
- **Priority:** `P2` | **Labels:** `eval`, `documentation`, `enhancement` | **Depends on:** `BC-092`
- **Inspired by:** `PlentyChess` (#3 world), `Reckless` (#2 world, TCEC S29 Superfinalist), and `Viridithas` (v20+ threat inputs).
- **Scope:**
  - Update the `BC-092` NNUE design spec to evaluate **threat-input features** (attack/defense pairs between pieces — punishes loose/hanging pieces directly in the accumulator!) and **pawn-pair features** alongside king-bucketed PSQT inputs.
  - Document accumulator update cost (piece move triggers incremental add/sub of changed attack pairs!) vs Elo gain tradeoffs before implementing.
- **Acceptance Criteria:**
  - Clear written cost/benefit spec comparing classic `768`/`HalfKA` vs threat-input NNUE.

#### BC-100 — Shared Correction History & NUMA-Aware Layout for Lazy SMP (`src/search.blood`)
- **Priority:** `P2` | **Labels:** `search`, `perf`, `enhancement` | **Depends on:** `BC-064`, `BC-083`
- **Inspired by:** `PlentyChess` & `Reckless` SMP scaling.
- **Scope:**
  - When Lazy SMP (`BC-064`) is built, allow worker threads to share `PawnCorrHist` / `NonPawnCorrHist` (carefully padded with `@align(128)` / `CachePadded<T>` or racy-safe atomic i16 reads/writes) instead of duplicating isolated tables per thread.
  - Note NUMA / first-touch TT zeroing strategy (each worker touches its slice of TT/local buffers when multi-socket matters).
- **Acceptance Criteria:**
  - Measured 4-thread / 8-thread SPRT improvement over unshared per-thread correction tables.

#### BC-101 — Clean-Room Self-Play Data & Original-Weights Policy (`docs/` + `src/datagen.blood`)
- **Priority:** `P2` | **Labels:** `eval`, `documentation`, `testing` | **Depends on:** `BC-091`
- **Inspired by:** `Viridithas` (famous for training its ~3600+ Elo networks strictly on **original self-play data**, zero Stockfish labels!).
- **Scope:**
  - Document and support an optional pure self-play bootstrap loop: classical PeSTO → `datagen` v1 → NNUE v1 → `datagen` v2 → NNUE v2.
  - Record data provenance, seed, commit SHA, and position filter criteria for every dataset generated so weights remain 100% reproducible and legally clean!
- **Acceptance Criteria:**
  - Metadata manifest JSON emitted alongside every `datagen` batch.

#### BC-102 — Sparse Accumulator & `std.simd` (`x86-64-v3` AVX2) Readiness Audit (`src/` + `docs/`)
- **Priority:** `P2` | **Labels:** `perf`, `blood-dx` | **Depends on:** `BC-058`, `BC-094`
- **Inspired by:** `Caissa`, `Reckless`, and `Torch` SIMD engineering.
- **Scope:**
  - Prototype a standalone micro-benchmark in Blood using `std.simd` (`i16x16`/`u8x32` per Blood's `perf.md` guidance) for quantized dot-product + SCReLU activation with sparse zero-skipping (skip 4-byte/8-byte chunks that are all zero after ReLU/SCReLU!).
  - Maintain a clean portable scalar fallback for `BLOOD_CPU=generic` and Wasm!
- **Acceptance Criteria:**
  - Scalar vs `std.simd` output matches bit-for-bit; `blood bench` records exact speedup factor and `blood profile --asm` confirms AVX2 emission.

---

### B. Neural / MCTS / WDL & Risk Calibration (`Leela Chess Zero — lc0`)

#### BC-103 — WDL Probability Model & Elo-Parameterized WDL Contempt (`src/eval.blood` + `src/uci.blood`)
- **Priority:** `P2` | **Labels:** `eval`, `uci`, `enhancement` | **Depends on:** `BC-093`
- **Inspired by:** `lc0`'s WDL head and WDL rescale/contempt system.
- **Scope:**
  - Replace crude flat centipawn contempt with a **WDL-based contempt** transformation parameterized by expected Elo gap (`ContemptElo`, default `0`):
    - Given `(W, D, L)` implied by `(eval, material_phase)`, skew draw risk toward sharp unbalanced lines when facing weaker opponents and toward solid draw lines when facing much stronger opponents!
  - Expose `UCI_ShowWDL` emitting `wdl <w> <d> <l>` (permille summing to `1000`) inside UCI `info`.
- **Acceptance Criteria:**
  - `wdl` values always sum to `1000` and stay monotonic with centipawn score; `ContemptElo = 0` preserves exact objective play.

#### BC-104 — Odds-Chess / Unorthodox Material Robustness & Sharpness Notes (`tests/` + `src/eval.blood`)
- **Priority:** `P2` | **Labels:** `eval`, `testing` | **Depends on:** `BC-029`, `BC-054`
- **Inspired by:** `lc0`'s excellence at odds chess (knight/pawn odds) & dynamic compensation.
- **Scope:**
  - Add test positions with asymmetric/odds material (e.g., down a knight for 3 pawns, Q vs R+B+P, exchange sac, pawn-odds startpos) verifying `bloodchess` doesn't produce pathological eval spikes, false draw pruning, or broken phase calculations (e.g., `phase > MAX_PHASE` when extra promoted queens exist!).
  - **CRITICAL CHECK:** clamp `game_phase` to `<= 24` when multiple promoted queens exist so tapered eval `(mg * phase + eg * (24 - phase)) / 24` NEVER multiplies `eg` by a negative number!
- **Acceptance Criteria:**
  - Multi-queen/odds FENs evaluate smoothly with zero overflow or negative-phase bugs.

#### BC-105 — Stretch: DAG Transposition-Aware Graph Search Exploration (`docs/`)
- **Priority:** `P4` | **Labels:** `search`, `architecture`, `enhancement` | **Depends on:** `BC-109`
- **Inspired by:** `lc0`'s evolution from tree search to a **Directed Acyclic Graph (DAG)** eliminating duplicate transposition subtrees.
- **Scope:**
  - Research note exploring how an optional MCTS mode (`BC-109`) can merge transposed nodes safely (handling rule-50 counter, repetition path dependence, and backprop updates across multiple parents!).
- **Acceptance Criteria:**
  - Design doc outlining cycle-safety & rule-50 edge cases before any code is written.

---

### C. Material Imbalances, King Danger & Practical Play (`Komodo Dragon`)

#### BC-106 — Kaufman Quadratic Material Imbalance Table & Exchange-Sacrifice Scaling (`src/eval.blood`)
- **Priority:** `P2` | **Labels:** `eval` | **Depends on:** `BC-054`, `BC-069`
- **Inspired by:** GM Larry Kaufman's landmark material imbalance research powering `Komodo Dragon` (and adopted in classic `Stockfish`!).
- **Scope:**
  - Add a compact cached `MaterialEntry` hash table (keyed by `material_key`, e.g., 4–8 KB) computing **polynomial/quadratic** adjustments from piece counts:
    - Bishop pair bonus scaled by total pawn count / remaining minors
    - Knights penalized slightly as pawns disappear; bishops & rooks appreciate in open endgames
    - **Exchange sacrifice** (`R vs N/B`) & **Queen vs R+R / R+2 minors** calibration conditioned on pawn count (avoid blind overvaluing of raw rook material in closed middlegames!).
  - Keep all math integer-only and symmetry-tested (`eval(pos) == eval(mirror(pos))`).
- **Acceptance Criteria:**
  - Symmetry test passes; imbalance table hit rate high; SPRT-verified against flat PeSTO piece values.

#### BC-107 — Non-Linear Quadratic King-Safety Attack-Weight Curve (`src/eval.blood`)
- **Priority:** `P2` | **Labels:** `eval` | **Depends on:** `BC-055`
- **Inspired by:** `Komodo Dragon` & classical `Stockfish` king danger modeling.
- **Scope:**
  - Score king-zone attacks (squares adjacent to + 1 rank in front of enemy king) with per-piece attacker weights (`N=2, B=2, R=3, Q=5`), **attacker count multiplier**, safe-check bonuses, pawn-shield quality, and open/semi-open files near the king — then map through a **quadratic danger curve** (1 lone attacker ≈ tiny penalty; 3+ coordinated attackers with queen ≈ huge penalty!).
  - Gate strictly on king zone attacks and taper to `0` in endgames (avoid chasing non-existent mating nets without queens!).
- **Acceptance Criteria:**
  - Tactical king-attack test FENs scored sensibly; SPRT-verified Elo gain.

#### BC-108 — Optional Playstyle Personalities UCI Option (`src/uci.blood` + `src/search.blood`)
- **Priority:** `P3` | **Labels:** `uci`, `enhancement` | **Depends on:** `BC-075`, `BC-103`
- **Inspired by:** `Komodo Dragon`'s sparring personalities.
- **Scope:**
  - Expose optional `Personality` UCI combo option (`Standard`, `Aggressive`, `Positional`, `Solid`) applying documented overlays onto `TuneParams` (e.g., king-attack weight, pawn-structure weight, mobility, WDL contempt).
  - Keep `Standard` strictly untouched as the default competitive profile!
- **Acceptance Criteria:**
  - Selecting each personality demonstrably shifts style stats (draws, avg game length, sac rate) while keeping 0 illegal moves.

#### BC-109 — Stretch: Experimental Hybrid Alpha-Beta / MCTS Mode (`src/search.blood`)
- **Priority:** `P4` | **Labels:** `search`, `enhancement` | **Depends on:** `BC-060`, `BC-089`
- **Inspired by:** `Komodo Dragon`'s dual Alpha-Beta + MCTS architecture.
- **Scope:**
  - Prototype an optional `Use MCTS` mode using PUCT selection + shallow alpha-beta value backups (no GPU required!) to study practical human-sparring difficulty and wide MultiPV stability.
- **Acceptance Criteria:**
  - Plays complete legal games cleanly; comparative MultiPV & tactical benchmark logged.

---

### D. Simplicity, Automated Tuning & Classical Foundations (`Fruit`, `Texel`, `Crafty`)

#### BC-110 — Keep Early Classical Eval Clean, Orthogonal & Fruit-Simple (`src/eval.blood`)
- **Priority:** `P1` | **Labels:** `eval`, `architecture` | **Depends on:** `BC-029`, `BC-054`
- **Inspired by:** Fabien Letouzey's `Fruit` (2004–2005), which beat sprawling legacy engines through minimal, orthogonal, impeccably tuned code.
- **Scope:**
  - Enforce an architectural rule during M2–M3: **do not** add speculative overlapping eval terms before PeSTO + mobility + pawn basics are solid and measured.
  - Require every new eval term to be: (1) orthogonal to existing terms, (2) zero-allocation, (3) symmetry-tested, and (4) individually SPRT-positive.
- **Acceptance Criteria:**
  - Every term in `eval.blood` has a documented justification and SPRT record in `docs/writeup.md`.

#### BC-111 — Add Detailed `eval` Trace Breakdown Command (`src/eval.blood` + `src/uci.blood`)
- **Priority:** `P2` | **Labels:** `eval`, `uci`, `testing` | **Depends on:** `BC-054`, `BC-055`
- **Inspired by:** `Fruit` & `Stockfish`'s `eval` trace printout.
- **Scope:**
  - Upgrade the `eval` debug command to print a clean tabular breakdown (White / Black / Total for both MG and EG): Material, Imbalance, PST, Pawns, Mobility, King Safety, Passed Pawns, Phase, Scale Factor, Correction History, 50-move Damping, and Final Side-to-Move Score!
  - Zero cost in normal search (separate trace path or compile-time/generic flag so hot `evaluate()` stays branch-free!).
- **Acceptance Criteria:**
  - Sum of traced terms matches `evaluate()` **exactly** on every tested FEN!

#### BC-112 — Texel Tuning Discipline: `K`-Solver, Holdout Split & Regularization (`scripts/` or `src/tuner.blood`)
- **Priority:** `P2` | **Labels:** `eval`, `testing` | **Depends on:** `BC-063`, `BC-091`
- **Inspired by:** Peter Österlund's `Texel` (origin of automated chess evaluation tuning!).
- **Scope:**
  - Before optimizing eval weights, implement:
    - Optimal sigmoid scaling constant `K` solver (minimize validation MSE over `sigmoid(eval * K / 400)`).
    - Strict **train / validation holdout split** (e.g., 80/20 **by game**, NOT by position, to prevent leaking near-duplicate positions across sets!).
    - Mild L2 regularization and sanity bounds so rare terms (e.g., corner PSTs, 7th-rank pawn edge cases) don't overfit to wild numbers!
- **Acceptance Criteria:**
  - Tuner logs both train and validation MSE per epoch and stops/warns on validation divergence.

#### BC-113 — Crafty-Style Fail-Low Panic Time Recovery (`src/search.blood`)
- **Priority:** `P2` | **Labels:** `search`, `uci` | **Depends on:** `BC-056`, `BC-086`
- **Inspired by:** Bob Hyatt's `Crafty` panic time control.
- **Scope:**
  - When a root aspiration re-search fails low by more than a threshold (e.g., `>= 30–50 cp` drop vs previous completed iteration!), enter **panic mode**: grant additional time allowance (clamped strictly under `hard_limit` minus `Move Overhead`!) so the engine resolves the sudden tactic instead of rushing a blunder move!
  - Test deterministically under `std.sys.Clock.Test`!
- **Acceptance Criteria:**
  - Zero time forfeits under panic mode; synthetic tactic-reveal test confirms engine finishes resolving fail-low instead of aborting early.

#### BC-114 — Spec Optional Persistent Position Learning File (Off by Default) (`docs/`)
- **Priority:** `P2` | **Labels:** `enhancement`, `documentation` | **Depends on:** `BC-060`
- **Inspired by:** `Crafty`'s persistent book/position learning.
- **Scope:**
  - Write a short design note for an optional persistent learning/cache file (explicitly **disabled by default** in UCI/tests so benchmarks, `bench`, and SPRT stay 100% deterministic and reproducible!).
- **Acceptance Criteria:**
  - Design covers file format, Zobrist keying, max size cap, corruption recovery, and `LearnFile` UCI option.

---

### E. Endgame Precision, Low-Node Quality, UX & Reliability (`Shredder`, `HIARCS`, `Fritz` + Tooling)

#### BC-115 — Shredder-Style Internal 5-Piece Endgame Heuristics (`src/eval.blood`)
- **Priority:** `P2` | **Labels:** `eval` | **Depends on:** `BC-088`
- **Inspired by:** Stefan Meyer-Kahlen's `Shredder` (`Shredderbases` endgame mastery).
- **Scope:**
  - Add compact, exact/near-exact internal recognizers (no external tablebase files required!):
    - **KR vs KP:** recognize Philidor/basic drawn setups and cutting-off-king wins
    - **KQ vs KP:** recognize stalemate-trap draws with `a`/`c`/`f`/`h` pawns on rank 7!
    - **KR vs KB / KR vs KN:** drawish scaling when defending king occupies safe corner/zone
    - **K + 2N vs K (+ P):** recognize dead-draw vs mateable edge cases.
    - *(Note: wrong-colored bishop `KBP vs K` canonical owner is `BC-088`.)*
- **Acceptance Criteria:**
  - Unit tests cover canonical study FENs for every listed endgame class; SPRT-verified.

#### BC-116 — HIARCS-Style Low-Node & Small-Memory Efficiency Benchmark (`tests/` + `scripts/`)
- **Priority:** `P2` | **Labels:** `testing`, `perf`, `eval` | **Depends on:** `BC-057`, `BC-059`
- **Inspired by:** Mark Uniacke's `HIARCS` (legendary strength on constrained PDA/mobile hardware via pure search/eval efficiency!).
- **Scope:**
  - Add a fixed-node / small-hash benchmark profile (`nodes = 10k`, `50k`, `Hash = 1..4 MB`) evaluating WAC tactical accuracy and self-play Elo **independently of raw NPS**!
  - Directly validates search/eval intelligence and informs the Wasm browser build (`BC-065`).
- **Acceptance Criteria:**
  - Low-node WAC & Elo baselines tracked alongside normal TC benchmarks in `docs/writeup.md`.

#### BC-117 — Offline PGN Blunder-Analysis Script (Fritz / Game-Review Style) (`scripts/analyze_pgn.py`)
- **Priority:** `P2` | **Labels:** `uci`, `testing`, `enhancement` | **Depends on:** `BC-060`, `BC-103`
- **Inspired by:** `Fritz` & Chess.com/`Torch` Game Review UX.
- **Scope:**
  - Build a lightweight script feeding a PGN file into `bloodchess.exe` via UCI (`MultiPV`, `WDL`, `position`, `go movetime`) and outputting an annotated summary: average centipawn loss (ACPL), WDL swings, and flagged inaccuracies/mistakes/blunders with engine's preferred lines!
  - Doubles as an awesome end-to-end real-world UCI protocol stress test!
- **Acceptance Criteria:**
  - Cleanly analyzes a multi-game PGN end-to-end with zero UCI parse errors or hangs.

#### BC-118 — Compile-Time Debug Search Statistics (`--stats`) (`src/search.blood`)
- **Priority:** `P2` | **Labels:** `search`, `testing`, `perf` | **Depends on:** `BC-074`, `BC-080`, `BC-081`
- **Inspired by:** Engineering instrumentation habits across `Stockfish`, `Ethereal`, and `Crafty`.
- **Scope:**
  - Behind a zero-overhead debug/feature flag (disabled in release builds!), collect and print per-`bench` diagnostics:
    - First-move beta-cutoff rate (%)
    - TT hit rate (exact / lower / upper / miss)
    - Quiet-moves-generated skip rate (%)
    - Qsearch node share (%)
    - NMP / RFP / FP / LMP / ProbCut cutoff counts
    - LMR reduced searches vs re-search %
    - Singular / double / negative extension counts & Multi-Cut count.
- **Acceptance Criteria:**
  - Debug build emits clean stats table after `bench`; release build has **identical** `bench` signature and zero stat-counter overhead.

#### BC-119 — Automated UCI Protocol Chaos & Edge-Case Fuzz Harness (`scripts/uci_fuzz.py`)
- **Priority:** `P2` | **Labels:** `uci`, `testing`, `bug` | **Depends on:** `BC-035`, `BC-060`
- **Inspired by:** Hardening standards across `OpenBench` / `CuteChess` / `FastChess` tournament engines.
- **Scope:**
  - Hammer the compiled `bloodchess.exe` subprocess with hostile & chaotic UCI streams:
    - Rapid `go infinite` → `stop` bursts (1–20 ms delays)
    - `position` / `setoption` sent right after `stop`
    - `Hash=0`, `Hash=1`, `Hash=1024`, `Hash=1`, invalid `setoption` names/values
    - Negative/zero/huge `wtime`, `btime`, `movetime`, `movestogo=0`
    - Duplicate `uci` / `isready`, unknown garbage commands, non-UTF-8 bytes
    - 1,000-ply legal games (stress history buffer bounds!)
    - Abrupt stdin/stdout pipe closure mid-search.
  - Assert **0 crashes, 0 `blood trap:` exits, 0 illegal moves, 0 hangs (>2s timeout)**.
- **Acceptance Criteria:**
  - Completes 1,000+ randomized UCI interaction scenarios cleanly on Windows.

---

## Overlap & Consolidation Audit (`BC-001`–`BC-119`)

Existing IDs are kept stable so links/references never break. Use this matrix to avoid duplicating work or splitting PRs inconsistently:

| # | Overlapping Cluster | Issues Involved | Relationship | Canonical Owner / Recommended Resolution |
|---|---|---|---|---|
| 1 | **TT layout & `static_eval` caching** | `BC-041`, `BC-077`, `BC-079` | Partial overlap | `BC-041` = M3 single-slot baseline; `BC-077` = 3×10-byte 32-byte cluster upgrade (supersedes layout); `BC-079` = search-side `static_eval` reuse + `tt_pv`. |
| 2 | **Move ordering, history & staged `MovePicker`** | `BC-043`, `BC-058`, `BC-074`, `BC-082`, `BC-098` | Phased overlap | `BC-058` duplicate removed (ref `BC-074`). Order: `BC-043` → `BC-074` → `BC-082` → `BC-098`. |
| 3 | **Eval terms (bishop pair, OCB, wrong bishop, king safety)** | `BC-029`, `BC-054`, `BC-055`, `BC-088`, `BC-106`, `BC-107`, `BC-110`, `BC-115` | **High overlap** | `BC-110` is a design policy (not separate code). Canonical owners: **bishop pair** → `BC-106` (drop duplicate in `BC-055`); **opposite-colored bishops** → `BC-088` (drop duplicate in `BC-055`); **wrong-bishop `KBP vs K`** → `BC-088` (keep `BC-115` for KRvKP, KQvKP, KRvKB/KN, K+2N); **king safety** → `BC-107` (replaces simple count in `BC-055`). |
| 4 | **Texel tuning** | `BC-063`, `BC-112` | **Direct overlap** | Implement as one unit: `BC-063` (optimizer) using `BC-112`'s `K`-solver, by-game holdout split, and L2 regularization contract. |
| 5 | **WDL, `UCI_ShowWDL` & Contempt** | `BC-068`, `BC-093`, `BC-103` | **Triple overlap** | Canonical split: `BC-103` owns WDL model + `ContemptElo` + `UCI_ShowWDL`; `BC-093` owns `UCI_LimitStrength`/`UCI_Elo` + normalized cp; `BC-068` narrowed to **pondering** only. |
| 6 | **`MultiPV`** | `BC-068`, `BC-089` | Partial overlap | `BC-068` = standard root-exclusion `MultiPV`; `BC-089` = single-pass extraction optimization study. |
| 7 | **Time management** | `BC-037`, `BC-056`, `BC-086`, `BC-113` | Layered overlap | `BC-037` (basic `movetime`/nodes) → `BC-056` (soft/hard + `Move Overhead`) → `BC-086` (`RootMove`, node-fraction, stability, single-reply) → `BC-113` (aspiration fail-low emergency panic recovery only). |
| 8 | **NNUE design & SIMD** | `BC-066`, `BC-092`, `BC-099`, `BC-102` | Spec + impl | `BC-092` (core spec) + `BC-099` (threat-input amendment) + `BC-102` (SIMD micro-bench) all feed `BC-066` (implementation). |
| 9 | **Profiling, layout & prefetch** | `BC-058`, `BC-094`, `BC-102` | Complementary | `BC-058` = compiler/profile pass; `BC-094` = struct sizes/alignment/TT prefetch; `BC-102` = SIMD dot-product kernel. |
| 10 | **Board state & legal movegen** | `BC-011`, `BC-018`, `BC-024`, `BC-025`, `BC-069`, `BC-070` | Phased upgrade | `BC-069` upgrades `UndoInfo` (`BC-011`) → `StateInfo`; `BC-070` replaces trial filter (`BC-025`) with pin-aware generation, keeping `BC-025` as a **differential test oracle**. |
| 11 | **`eval` debug command** | `BC-034`, `BC-111` | Phased upgrade | `BC-034` = 1-line score output; `BC-111` = full tabular MG/EG trace breakdown. |
| 12 | **UCI tests & chaos fuzzing** | `BC-036`, `BC-060`, `BC-119` | Complementary | `BC-036` = deterministic in-process mocked effects; `BC-060` = option surface audit; `BC-119` = hostile live subprocess chaos fuzzing. |
| 13 | **`bench`, SPRT & patch logs** | `BC-008`, `BC-026`, `BC-057`, `BC-072`, `BC-076` | Naming & log overlap | Keep distinct: `BC-026` = Blood `blood bench` perft micro-bench; `BC-072` = UCI `bench` exact node-count signature. Share **one** patch log across `BC-057` & `BC-076` (and template in `BC-008`). |
| 14 | **LMR & `SearchStack`** | `BC-051`, `BC-053`, `BC-073`, `BC-087`, `BC-097` | Subsumed/layered | `BC-073` (`SearchStack`) subsumes `BC-053`'s standalone `eval_stack`; LMR progresses `BC-051` → `BC-087` → `BC-097`. |
| 15 | **Self-play `datagen` & provenance** | `BC-091`, `BC-101` | Companion | `BC-101` adds the manifest JSON + clean-room provenance policy directly onto `BC-091` (no second generator!). |
| 16 | **Repetition detection** | `BC-027`, `BC-078` | Complementary | `BC-027` detects actual repeats; `BC-078` (cuckoo) detects 1-move-away cycles early. |

---

## Missed-Gap Audit Additions (`BC-120`–`BC-141`)

Critical correctness, Windows/Blood runtime, UCI compliance, and tooling gaps surfaced by auditing `BC-001`–`BC-119`:

### BC-120 — Lock canonical Legal En-Passant Zobrist hashing rule (`src/zobrist.blood` + `src/board.blood`)
- **Priority:** `P0` | **Labels:** `bug`, `tt`, `movegen` | **Depends on:** `BC-017`, `BC-021`
- **Scope:**
  - `BC-017`/`BC-021` left EP Zobrist hashing policy open ("always vs capturable"). Under FIDE repetition rules & Polyglot compatibility, an EP square only distinguishes two positions if an enemy pawn can **actually legally capture en passant** (including horizontal-pin check — a pinned pawn doesn't count!).
  - Lock **one canonical rule** across `compute_full_hash`, `make_move`, `make_null_move`, and repetition detection.
  - Note: still store raw `ep_sq` for FEN round-trip (`BC-020`) or document the exact distinction clearly!
- **Acceptance Criteria:**
  - Tests cover: double push with no adjacent enemy pawn, adjacent enemy pawn pinned horizontally, and unpinned legal EP pawn — asserting identical repetition/Zobrist semantics.

### BC-121 — Windows 1 MB default stack limit & recursive frame-size audit (`src/search.blood`)
- **Priority:** `P0` | **Labels:** `bug`, `perf`, `blood-dx` | **Depends on:** `BC-011`, `BC-031`, `BC-032`
- **Scope:**
  - Windows defaults thread stacks to **1 MB**! Putting `MoveList` (`[Move; 256]` + `[i32; 256]` ≈ 1.5 KB+), `ScoredMove`, and large `StateInfo`/`SearchStack` structs directly on recursion frames — especially in debug (`-O0`) builds — can hit `STATUS_STACK_OVERFLOW` (`0xC00000FD`) before `MAX_PLY = 128`!
  - Store `move_lists[MAX_PLY]`, `StateInfo`, and `SearchStack` inside the reusable `Searcher` / `Board` arena (allocated once) instead of copying them onto each recursive stack frame; check exact per-frame byte budget with `blood profile --static` / linker stack flags.
- **Acceptance Criteria:**
  - Deep forced-depth test driving search + `qsearch` all the way to `MAX_PLY` passes in **both** `--dev` and `--release` builds on Windows with zero stack overflow.

### BC-122 — Implement `go searchmoves <m1> <m2> ...` root filtering (`src/uci.blood` + `src/search.blood`)
- **Priority:** `P0` | **Labels:** `uci`, `search` | **Depends on:** `BC-028`, `BC-034`
- **Scope:**
  - Parse `searchmoves` token list (stops at next UCI `go` keyword like `depth`/`wtime`/`movetime`/`infinite`!).
  - Filter root move generation strictly to the intersection of requested moves and legal moves; deduplicate repeated moves; ignore illegal/malformed entries cleanly without crashing.
  - Return `bestmove 0000` only if the valid intersection is empty.
- **Acceptance Criteria:**
  - Unit tests verify single restricted move, subset of moves, duplicate move, unknown keyword boundary, and illegal-only list.

### BC-123 — Full UCI `setoption` spec compliance & Windows UTF-8 BOM handling (`src/uci.blood`)
- **Priority:** `P0` | **Labels:** `uci`, `bug` | **Depends on:** `BC-033`, `BC-034`
- **Scope:**
  - Per UCI protocol specification:
    - Option names are **case-insensitive** (`hash` == `Hash`, `clear hash` == `Clear Hash`).
    - `button` options (`Clear Hash`) have **no `value` token**.
    - Collapse arbitrary runs of spaces/tabs between tokens (multi-word names like `Move Overhead`).
    - Strip leading UTF-8 BOM (`0xEF 0xBB 0xBF`) on first stdin line (common on Windows PowerShell/GUI pipes!).
    - Handle `value <empty>` gracefully without trapping.
- **Acceptance Criteria:**
  - Mocked UCI tests in `tests/uci_tests.blood` cover every case above with zero errors.

### BC-124 — Root abort & fail-low `bestmove` safety guarantees (`src/search.blood`)
- **Priority:** `P0` | **Labels:** `search`, `bug` | **Depends on:** `BC-035`, `BC-037`, `BC-045`
- **Scope:**
  - Explicitly guard every stop/abort path so the engine **never** returns `MOVE_NONE` or throws away a good move:
    - Before starting depth 1, initialize `best_move` to the first legal root move (if any).
    - If aborted mid-depth-`N`, emit the `best_move` from the **last completed** depth `N - 1` (unless a strictly better move was already completed at root during depth `N`).
    - If root aspiration **fails low** and aborts before resolving, do not overwrite the prior completed move with a partially searched blunder.
    - When 0 legal moves exist, immediately return `0000` cleanly.
- **Acceptance Criteria:**
  - Deterministic abort tests injected mid-depth-1, mid-depth-N, and mid-fail-low verify legal, safe `bestmove` every time.

### BC-125 — Add Quiescence Search TT probing & storing with sentinel depths (`src/search.blood` + `src/tt.blood`)
- **Priority:** `P1` | **Labels:** `search`, `tt` | **Depends on:** `BC-032`, `BC-041`
- **Scope:**
  - Add TT probe and store inside `qsearch`:
    - Use explicit sentinel depths (e.g., `DEPTH_QS_CHECKS = 0`, `DEPTH_QS_NO_CHECKS = -1`, ensuring TT `depth` field is signed `i8` or mapped safely!).
    - Never use a non-PV TT cutoff incorrectly on a PV node; cache `raw_eval` (stand-pat) to avoid re-evaluating transposed capture trees.
    - Watch `i8`/unsigned depth encoding mismatch if `BC-077` uses `depth: u8`! (Store `depth + OFFSET` or reserve `0` for QS/unsearched!)
- **Acceptance Criteria:**
  - Unit tests confirm zero depth-underflow/overwrite bugs between depth `1`, QS-checks, and QS-no-checks entries; SPRT-verified.

### BC-126 — Safe PV extraction (no TT cycles) & UCI aspiration `lowerbound`/`upperbound` info (`src/search.blood` + `src/uci.blood`)
- **Priority:** `P1` | **Labels:** `search`, `uci`, `bug` | **Depends on:** `BC-031`, `BC-045`
- **Scope:**
  - Keep triangular PV table as the authoritative PV source (do **not** rely blindly on TT walks, which hit overwritten entries or infinite cycles in repetition positions!). If ever extending a truncated PV via TT, track visited Zobrist hashes, cap length at `MAX_PLY`, and validate legality on a cloned board!
  - Emit accurate UCI `lowerbound` / `upperbound` tokens inside `info` on aspiration fail-high / fail-low instead of reporting bounded scores as exact.
- **Acceptance Criteria:**
  - Repetition-heavy test positions never hang or print illegal moves in `pv`; GUIs receive correct bound tokens during wide score swings.

### BC-127 — Game-rule clock & malformed `position` edge-case tests (`src/board.blood` + `src/uci.blood`)
- **Priority:** `P1` | **Labels:** `bug`, `movegen`, `uci`, `testing` | **Depends on:** `BC-021`, `BC-034`
- **Scope:**
  - Explicit regression tests for classic overlooked rules:
    - **Castling does NOT reset `halfmove_clock`!**
    - En passant capture DOES reset `halfmove_clock`.
    - Promotion giving discovered checkmate and promotion causing stalemate.
    - `position startpos moves e2e4 BADMOVE e7e5`: stop applying cleanly, log warning to stderr, do **not** corrupt board with partial/illegal state (explicitly choose reject-whole-command vs stop-at-invalid policy and document it!).
- **Acceptance Criteria:**
  - All 4 edge cases covered by automated tests.

### BC-128 — Root proven-mate early stop optimization (`src/search.blood`)
- **Priority:** `P1` | **Labels:** `search`, `uci` | **Depends on:** `BC-037`, `BC-047`
- **Scope:**
  - In non-`infinite` mode, if a proven mate score is found (`|score| >= MATE_BOUND`) and search depth exceeds the mate ply distance (or `go mate N` target is proven!), stop iterating instead of wasting clock verifying depth 30 on a forced mate-in-2.
  - Ensure `score_to_uci_mate(score)` always reports exact full-move distance.
- **Acceptance Criteria:**
  - Mate-in-2 position under `go wtime 60000` returns promptly with exact `score mate 2` instead of burning time budget.

### BC-129 — Proper `qsearch` Delta Pruning & endgame/promotion guardrails (`src/search.blood`)
- **Priority:** `P1` | **Labels:** `search` | **Depends on:** `BC-032`, `BC-044`
- **Scope:**
  - Properly scope delta pruning (only briefly noted in `BC-032`):
    - Skip captures when `stand_pat + captured_piece_val + DELTA_MARGIN < alpha`.
    - **Strictly disable** when: (a) `is_in_check`, (b) move is a **promotion**, (c) remaining non-pawn material is low (late endgame tactics/zugzwang!).
  - Also test ordering/pruning `qsearch` promotions cleanly (queen promo vs underpromotion).
- **Acceptance Criteria:**
  - SPRT-verified; promotion-tactic and endgame-tactic regression FENs still solve accurately.

### BC-130 — Inter-turn History Aging & Killer Reset Policy across `go` calls (`src/search.blood`)
- **Priority:** `P1` | **Labels:** `search`, `bug` | **Depends on:** `BC-043`, `BC-082`
- **Scope:**
  - `BC-043` only resets history/killers on `ucinewgame`. Define explicit behavior at the start of **every** `go`:
    - **Killers:** clear (or shift down by 2 plies — clearing is cleaner and avoids stale ply alignment!).
    - **History tables:** decay/age (e.g., `h /= 2` or `h /= 4`) or keep bounded with gravity — verify via SPRT!
    - **Countermove / continuation history:** test decay vs preserve across turns via SPRT.
- **Acceptance Criteria:**
  - Consistent policy documented and tested for multi-move games (and preserves determinism when `ucinewgame` is sent).

### BC-131 — EPD test-suite parser (`bm`, `am`, `id`, `ce` opcodes) (`tests/` or `scripts/`)
- **Priority:** `P1` | **Labels:** `testing`, `search` | **Depends on:** `BC-059`, `BC-132`
- **Scope:**
  - `BC-059` references WAC 300 and STS without scoping the file parser! Implement an EPD parser supporting:
    - 4-field FEN prefix (defaulting `halfmove=0, fullmove=1`)
    - `bm` (one or more best moves — space-separated!), `am` (avoid moves), `id`, `ce`, `c0` (STS score maps!)
    - Semicolon termination and trailing comments.
- **Acceptance Criteria:**
  - Parses standard WAC 300 and STS EPD files cleanly with zero parse errors.

### BC-132 — SAN (Standard Algebraic Notation) formatter & parser (`src/san.blood` or test helper)
- **Priority:** `P1` | **Labels:** `testing`, `uci`, `movegen` | **Depends on:** `BC-025`
- **Scope:**
  - Needed natively for WAC/STS EPD suites (`bm Nxf7+`, `bm O-O-O`), PGN blunder annotation (`BC-117`), and readable debug traces!
  - Handle: piece letter, file/rank disambiguation (only when ambiguous among **legal** moves!), capture `x`, ep, castling `O-O`/`O-O-O` (also accept `0-0`/`0-0-0` on parse!), promotions `=Q`, check `+`, checkmate `#`.
- **Acceptance Criteria:**
  - Round-trip test `move -> to_san -> parse_san == move` passes for every legal move across all 6 perft positions!

### BC-133 — Saturating `i16` TT & Correction-History clamping helpers (`src/tt.blood` + `src/search.blood`)
- **Priority:** `P1` | **Labels:** `bug`, `tt`, `blood-dx` | **Depends on:** `BC-030`, `BC-077`, `BC-083`
- **Scope:**
  - Blood traps integer overflow in release builds too! Explicitly add checked/saturating helpers:
    - `to_tt_score(score: i32, ply: i32) -> i16` (clamped strictly to `[-32767, 32767]` — avoid `-32768` so unary `-` never traps!)
    - `from_tt_score(score: i16, ply: i32) -> i32`
    - `to_tt_eval(eval: i32) -> i16` with dedicated `EVAL_NONE: i16 = -32768` sentinel!
    - Saturating clamp before every `PawnCorrHist`/`NonPawnCorrHist` update and lookup.
- **Acceptance Criteria:**
  - Boundary unit tests feed `i32::MAX`, `i32::MIN`, `MATE_SCORE`, `-MATE_SCORE`, and `EVAL_NONE` with zero traps.

### BC-134 — Windows signal handling (`CTRL_C_EVENT`), stdin EOF & zombie-thread shutdown (`src/uci.blood`)
- **Priority:** `P1` | **Labels:** `uci`, `bug`, `blood-dx` | **Depends on:** `BC-035`
- **Scope:**
  - Verify clean termination on Windows when: (a) stdin hits EOF while a search is running, (b) stdout pipe breaks mid-`info` stream, (c) user sends `Ctrl+C` in console, (d) GUI terminates child process gracefully via `quit`.
  - Ensure the background stdin reader thread (`BC-035`) joins/exits cleanly without hanging process exit or triggering runtime panics!
- **Acceptance Criteria:**
  - All 4 shutdown paths exit cleanly within <100 ms with no zombie processes.

### BC-135 — Single source of truth for engine version & build metadata (`package.blood` + `src/main.blood`)
- **Priority:** `P1` | **Labels:** `architecture`, `toolchain` | **Depends on:** `BC-002`, `BC-062`
- **Scope:**
  - Currently `ENGINE_VERSION = "0.0.1"` is hardcoded in `src/main.blood`, while `package.blood` has no version field.
  - Centralize version string (and optional build tag / git commit SHA / CPU target) so UCI `id name`, CLI `--version`, `bench` header, and git release tags never drift!
- **Acceptance Criteria:**
  - Updating version in one place reflects in `uci` output, `--version`, and release packaging.

### BC-136 — Additional classical eval terms: Knight Outposts, Bad Bishop & Trapped Pieces (`src/eval.blood`)
- **Priority:** `P2` | **Labels:** `eval` | **Depends on:** `BC-055`
- **Scope:**
  - Three high-value classical heuristics omitted from `BC-055`:
    - **Knight outposts:** knight on ranks 4–6 (mirrored for Black) unsupported by enemy pawn attacks and supported by a friendly pawn.
    - **Bad bishop / pawn-color harmony:** slight penalty scaled by own pawns sitting on the bishop's square color (especially central blocked pawns).
    - **Basic trapped pieces:** bishop trapped on `a7`/`h7`/`a2`/`h2` by `b6`/`g6`/`b3`/`g3` pawn; rook trapped behind own uncastled king on `f1`/`g1`/`h1` (`a1`/`b1`/`c1`).
  - Gate each term individually via SPRT!
- **Acceptance Criteria:**
  - Symmetry tests pass; each retained term demonstrates positive SPRT.

### BC-137 — Time-control rollover, `btime`/`wtime` polarity & extreme clock tests (`src/search.blood`)
- **Priority:** `P2` | **Labels:** `search`, `testing`, `bug` | **Depends on:** `BC-056`, `BC-086`
- **Scope:**
  - Dedicated deterministic unit tests (under `std.sys.Clock.Test`) checking:
    - **Side-to-move polarity:** Black to move reads `btime`/`binc`, NOT `wtime`/`winc`!
    - `movestogo = 1` leaves `Move Overhead` safety buffer (never spends 100.0%!).
    - `movestogo = 0` or omitted (sudden death) doesn't trap `division_by_zero`!
    - Low clock with large increment (e.g., `wtime 50 winc 2000`) clamps safely to `< wtime - overhead`!
    - Huge clock values (`wtime 1000000000`) do not overflow ms↔ns multiplications!
- **Acceptance Criteria:**
  - All extreme clock tests pass with zero traps and zero time forfeits.

### BC-138 — Repeatable benchmarking hygiene (warmup, median-of-N, RSS, throttling guard) (`scripts/` + `docs/`)
- **Priority:** `P2` | **Labels:** `perf`, `testing` | **Depends on:** `BC-026`, `BC-072`
- **Scope:**
  - Standardize local NPS/latency comparisons to avoid laptop turbo-boost/background noise:
    - Run 1 discarded warmup + median of 5 interleaved runs (`blood profile --against` when comparing two binaries!).
    - Record `std.perf.peak_rss_bytes()` alongside NPS and node signature.
    - Document CPU pinning (`start /affinity`) option on Windows for tight micro-benchmarks.
- **Acceptance Criteria:**
  - Variance across repeated baseline runs drops cleanly and methodology is noted in `docs/writeup.md`.

### BC-139 — `excluded_move` isolation & TT safety in Singular Extensions (`src/search.blood`)
- **Priority:** `P2` | **Labels:** `search`, `bug` | **Depends on:** `BC-080`
- **Scope:**
  - Subtle singular-extension bugs to explicitly prevent & unit-test:
    - **Never store to TT** when `ss.excluded_move != MOVE_NONE` (partial search corrupts the real node's entry!).
    - If `excluded_move` is the **only** legal move, return `alpha` / non-mate sentinel cleanly — do **not** falsely score the node as checkmate (`-MATE_SCORE + ply`)!
    - Disable/guard NMP and ProbCut cleanly during excluded-move verification searches.
- **Acceptance Criteria:**
  - Dedicated regression test on a forced-single-move position at depth >= 8 passes with exact score and clean TT.

### BC-140 — Blood pre-alpha compiler pinning & upgrade playbook (`docs/`)
- **Priority:** `P2` | **Labels:** `toolchain`, `blood-dx`, `documentation` | **Depends on:** `BC-005`, `BC-072`
- **Scope:**
  - Blood is `0.x` pre-alpha with **no backward compatibility before 1.0**. Document a disciplined upgrade workflow:
    - Keep `bloodchess` pinned to `v0.0.27` during active milestones.
    - Run `blood update --check` / test new releases on a dedicated branch.
    - Use `blood rewrite --to X.Y.Z` (WSL2/Linux) for migrations, then verify full `blood test`, `blood check`, `blood lint`, and **exact `bench` signature parity** (`BC-072`) before bumping!
- **Acceptance Criteria:**
  - Upgrade checklist documented in `AGENTS.md` or `docs/writeup.md`.

### BC-141 — Third-party data, table & code license attribution audit (`THIRD_PARTY_NOTICES.md`)
- **Priority:** `P3` | **Labels:** `documentation` | **Depends on:** `BC-062`
- **Scope:**
  - Audit and credit all external assets/tables/references included or referenced by GPL-licensed `bloodchess`:
    - PeSTO evaluation tables (if adopted)
    - Magic constants (if pre-computed externally vs generated in-repo)
    - Perft suites, WAC 300, STS, UHO/8moves opening books
    - Syzygy / Fathom license compatibility with GPL-3.0-only, if ever linked in `BC-067`
    - NNUE training datasets (`Lc0` ODbL vs clean-room self-play `BC-101`).
- **Acceptance Criteria:**
  - `THIRD_PARTY_NOTICES.md` accurately lists every external asset and license with zero unattributed imports.

---

## Neural Net Training (`BC-142`–`BC-154`)

The plan and its reasons are in [`training.md`](training.md). GitHub numbers differ from the `BC` numbers here, because pull requests took #142 to #158.

### BC-142 — Add a soft node limit and matching move/score results to the search (`src/search.blood`) (#159)
- **Priority:** `P1` | **Labels:** `search`, `testing` | **Depends on:** `BC-037`
- **Scope:**
  - `Limits.nodes` stops in the middle of a depth. Data generation needs `soft_nodes`: finish the current depth, then stop, with a hard limit (about 8x) as a safety net.
  - `Searcher.run` updates `found.best` from an unfinished depth but leaves `found.score` at the last finished depth. The two can then describe different moves, which would be a wrong training label. Return a pair that belongs together, or report that the last depth was partial.
  - Node limits alone must give identical results for the same position, table state and seed, whatever the machine load.
- **Acceptance Criteria:**
  - Tests cover: soft limit finishes its depth, hard limit still stops, and best move and score come from the same search result.
  - Two runs of the same fixed-node search give the same move, score and node count.

### BC-143 — Read and write viriformat game files (`src/viriformat.blood`) (#160)
- **Priority:** `P1` | **Labels:** `eval`, `testing` | **Depends on:** `BC-028`
- **Scope:**
  - Use viriformat as the only training file format. The bullet trainer loads it directly, and whole games cost 4 bytes per move after a 32-byte start position. This replaces the custom `(position, score, wdl)` format suggested in `BC-091`.
  - Spec: https://github.com/cosmobobak/viriformat (README).
  - Easy mistakes, each needing a test:
    - Scores are **White-relative**; our search returns side-to-move scores.
    - Castling is king-takes-rook (`e1h1`), not `e1g1`.
    - A rook that can still castle is piece type 6, not 3.
    - Fill in the fullmove counter. The trainer's default filter drops positions before ply 16 and works the ply out from it.
    - The default filter only drops scores of 31,339 or more. Our mates are about 29,000 and would be kept as ordinary scores, so write mates as +/-32,000.
- **Acceptance Criteria:**
  - The start-position example in the viriformat README is reproduced byte for byte.
  - Property test: random games survive write then read, including castling, en passant and all promotions.
  - The specification's whole example game is read and written exactly. (Checking with bullet's own tool needs Rust, so it moved to BC-147.)

### BC-144 — Reach useful search depth at 5,000 nodes before generating data (`src/search.blood`) (#161)
- **Priority:** `P1` | **Labels:** `search`, `eval`, `testing` | **Depends on:** `BC-043`, `BC-044`, `BC-129`, `BC-046`, `BC-048`, `BC-051`
- **Scope:**
  - Training labels are only as good as the search behind them. Measured on 2026-12-30 (`4000e37`, 180 positions after 8 to 40 random plies, empty table):
    - 5,000 nodes: median depth 3; 41 of 180 positions got no further than depth 2, and 2 finished no depth at all.
    - 20,000 nodes: median depth 4.
    - Kiwipete needs 6,028 nodes for depth 1, nearly all in quiescence search.
  - Add a repeatable script for this measurement and run it again after move ordering, SEE and delta pruning, then PVS, null move and LMR.
- **Acceptance Criteria:**
  - Script committed, with results logged in `docs/writeup.md`.
  - At 5,000 nodes: median depth at least 7 and every position finishes depth 1. Adjust the target once, with a reason, if the measurements show it is wrong.
  - No mass data generation starts before this passes.

### BC-145 — Run data generation in several processes, resumable and at low priority (`scripts/datagen.ps1`) (#162)
- **Priority:** `P2` | **Labels:** `toolchain`, `testing` | **Depends on:** `BC-091`, `BC-143`
- **Scope:**
  - Start N copies of `bloodchess datagen`, each with its own seed, file and small hash table. Separate processes avoid any need for a multi-threaded search.
  - Run below normal priority with a chosen process count, so the PC stays usable.
  - After a crash or Ctrl+C, cut an unfinished game off the end of the file and carry on without repeating seeds.
  - Print games, positions per second and disk use while running.
  - Budget: 5,000 nodes took 2.7 ms per move with 3 processes on the 5600X, so 5 processes should give about 1,800 positions/s before filtering. Replace this estimate with a measurement.
- **Acceptance Criteria:**
  - Killing the run at a random moment and restarting leaves only complete, valid games.
  - Measured positions/s for 1, 5 and 10 processes recorded in `docs/training.md`.

### BC-146 — Check every dataset and print a report before training on it (`scripts/` or `src/datagen.blood`) (#163)
- **Priority:** `P1` | **Labels:** `testing`, `eval` | **Depends on:** `BC-143`
- **Scope:**
  - Replay every game and reject the file on an illegal move, a wrong result or a truncated record.
  - Report: games, positions kept after filtering, duplicate rate, win/draw/loss split, White's score, game length, piece-count histogram, score histogram, and average result per score band.
  - The last one catches the worst silent bug: if the result does not rise with the score, a sign is flipped.
  - Keep data outside git, with a SHA-256 in the `BC-101` manifest.
- **Acceptance Criteria:**
  - Deliberately broken files (flipped scores, bad move, cut-off end) are each caught by a test.
  - A report is saved next to every dataset used for a net.

### BC-147 — Set up the bullet trainer in `trainer/` with a pinned version and a smoke test (#164)
- **Priority:** `P1` | **Labels:** `toolchain`, `eval` | **Depends on:** `BC-143`
- **Scope:**
  - Small Rust crate that depends on `bullet_lib` (https://github.com/jw1912/bullet, MIT) at a fixed commit, starting from its `examples/simple.rs`.
  - Needs Rust and the NVIDIA CUDA Toolkit, with `CUDA_PATH` set. Neither is installed on the dev PC yet. The GPU is an RTX 3060 with 12 GB.
  - Trainer code stays out of the engine: the engine is still pure Blood and only reads the finished weights.
  - Record training speed (positions/s) and GPU memory use, then use them to set the schedule in `BC-151`.
- **Acceptance Criteria:**
  - From a clean clone, documented steps build the trainer on Windows.
  - Training on one small file lowers the loss, and writes `quantised.bin` with the expected size.
  - `bullet-utils viribinpack count` reports the right number of games and positions for a file written by `src/viriformat.blood`.
  - The exact bullet commit is in `Cargo.lock` and `docs/training.md`.

### BC-148 — Decide how the engine loads its weights, and add `EvalFile` (`src/nnue.blood`) (#165)
- **Priority:** `P1` | **Labels:** `eval`, `architecture`, `blood-dx` | **Depends on:** `BC-041`
- **Scope:**
  - No file-embedding feature turned up in the Blood 0.0.27 docs. Two options to measure:
    - Generate a `.blood` file with the weights as a `const` array. A 128-wide net has 98,689 numbers; a 102,400-entry literal is already known to compile in about 4 s. Wider nets may not.
    - Read a file next to the exe at startup, which needs the `.Fs` capability.
  - Whichever ships, add a UCI `EvalFile` option so two nets can be tested against each other without rebuilding.
  - Check size, a header with the layer width, and a checksum. On a bad file, say so with `info string` and keep the classical evaluation.
- **Acceptance Criteria:**
  - Compile time, exe size and startup time recorded for widths 128 and 256.
  - Missing, short and corrupt files never crash the engine.

### BC-149 — Prove that Blood computes exactly what the trainer computes (`src/nnue.blood`) (#166)
- **Priority:** `P1` | **Labels:** `eval`, `testing`, `blood-dx` | **Depends on:** `BC-147`, `BC-148`
- **Scope:**
  - Compare three versions on about 1,000 fixed positions: the reference integer code from bullet's example, a plain Blood version, and the SIMD version.
  - Square and color mix-ups give a net that plays badly without any error, so test White to move, Black to move, and color-flipped twins.
  - Integer limits with QA 255, QB 64, SCALE 400 and output weights up to 127:
    - The sum for a 128-wide net peaks at 2,114,092,800, just inside `i32`. A 256-wide net can overflow it.
    - Multiplying by SCALE afterwards can overflow `i32` even at width 128, and Blood traps on that in release builds. Use `i64` from the final sum on.
  - SIMD is possible: a prototype using `std.simd.i16x16` `min`/`max`, `*` and `madd` matched plain code on 2,000 random inputs and on the worst case.
- **Acceptance Criteria:**
  - All three versions agree exactly on every position.
  - A test with the largest possible weights does not trap.

### BC-150 — Update the accumulators move by move, checked against a full rebuild (`src/nnue.blood` + `src/board.blood`) (#167)
- **Priority:** `P1` | **Labels:** `eval`, `perf`, `testing` | **Depends on:** `BC-149`
- **Scope:**
  - Split out of `BC-066`, because this is where most NNUE bugs hide.
  - Keep one accumulator pair per ply in the searcher, allocated once. `unmake_move` then only steps back.
  - Handle captures, en passant (the captured pawn is not on the target square), castling (four changes), promotions and null moves (no change).
  - Work out a position's accumulator only when its evaluation is needed.
- **Acceptance Criteria:**
  - Property test: after every move and unmove in random games, the updated accumulator equals a full rebuild.
  - A `@budget(max_heap_allocs: 0)` test covers it.
  - Nodes per second logged against the classical evaluation.

### BC-151 — Train and ship net 1: `(768 -> 128)x2 -> 1` from our own games (#168)
- **Priority:** `P1` | **Labels:** `eval`, `enhancement` | **Depends on:** `BC-144`, `BC-145`, `BC-146`, `BC-147`, `BC-150`
- **Scope:**
  - Start as small as possible. Bullet's docs warn that larger designs need more data and can lose strength at first.
  - Data: 20 to 50 million positions after filtering, from the classical engine at 5,000 nodes per move.
  - Settings: bullet's `simple` example (AdamW, batch 16,384, QA 255, QB 64, SCALE 400). Try result weights 0.25, 0.5 and 0.75.
  - Hold back 5% of **games** (not positions) and stop when their loss stops improving. The example's full schedule shows about 4 billion positions, or 80 passes over 50 million.
  - If it loses, check in this order: `BC-149` exactness, the dataset report, amount of data, then settings.
- **Acceptance Criteria:**
  - Net 1 beats the classical evaluation under the `BC-152` rules.
  - Data manifest, trainer commit, settings and loss curve are saved, so the net can be rebuilt.

### BC-152 — Set the rules for accepting a new net, and keep a net log (`docs/training.md`) (#169)
- **Priority:** `P1` | **Labels:** `testing`, `documentation` | **Depends on:** `BC-057`, `BC-072`
- **Scope:**
  - Lower loss does not mean stronger play. Only games decide.
  - Test each net twice against the current best: at fixed nodes (is the knowledge better?) and at `8+0.08` (is it still better at its real speed?). Only the second decides.
  - Log every net, including rejected ones: SHA-256, dataset, settings, loss, both results, nodes per second.
  - A new net changes the `bench` number, so update it in the same commit.
- **Acceptance Criteria:**
  - One command tests two nets with the same exe through `EvalFile`.
  - The log has an entry for the classical baseline and for each net tried.

### BC-153 — Keep evaluation scores on one scale when the net changes (`src/nnue.blood` + `src/search.blood`) (#170)
- **Priority:** `P2` | **Labels:** `eval`, `search` | **Depends on:** `BC-151`
- **Scope:**
  - Pruning margins are in centipawns. A net whose scores run 30% larger silently changes every one of them, so a good net can look bad.
  - For each new net, measure its scores against the old net on a fixed set of positions and store one scale factor with the net.
  - Clamp the result inside the mate range (`score.MATE_BOUND`).
  - Retune search margins (`BC-090`, #90) only after a net is accepted.
- **Acceptance Criteria:**
  - The average absolute score on the fixed positions stays within 5% between nets.
  - A test shows that no net output can be mistaken for a mate score.

### BC-154 — Train later nets from the net's own games, changing one thing at a time (#171)
- **Priority:** `P2` | **Labels:** `eval`, `enhancement`, `testing` | **Depends on:** `BC-151`, `BC-152`
- **Scope:**
  - Loop: best net plays new games, train on them, test, repeat. This is how the policy in `BC-101` is carried out.
  - For each round compare: new data only, or new plus the previous round.
  - Then test one change per run, in this order: more data, result weight, width 256, output buckets by piece count, mirrored king, width 512. Threat inputs (`BC-099`, #99) come last.
  - Stop widening when the fixed-node result improves but the timed result does not.
- **Acceptance Criteria:**
  - At least two rounds finished and logged.
  - Each accepted change has its own test result.

---

## Evaluation Research Gaps (`BC-155`–`BC-162`)

Lessons from reading how current top engines turn a raw evaluation into the score they search with, limited to what the issues above did not cover.

### BC-155 — Do not reuse scores that were lowered by the 50-move rule (`src/search.blood` + `src/tt.blood`) (#188)
- **Priority:** `P2` | **Labels:** `bug`, `search`, `tt` | **Depends on:** `BC-041`
- **Scope:**
  - The search ignores table scores once the clock reaches `NEAR_FIFTY` (80), but still **stores** scores found there. A later search of the same position with a lower clock then trusts a draw that no longer applies.
  - Reproduced on 2026-12-31 (`522032f`): search `7k/8/5K2/8/8/8/8/Q7 w - - 98 100` to depth 6, then the same position with clock 0 to depth 3, without `ucinewgame`. The result is `cp 1057`, not `mate 2`. An earlier search at clock 0 or 97 does no harm here. `7k/8/5K2/8/8/8/8/R7 w` fails the same way and still misses the mate at depth 5.
  - Within one game this should be rare, because a pawn move or capture leaves the old positions behind for good. It mainly affects analysis, where a user edits the clock or loads another FEN.
  - Options to compare: do not store scores at high clocks (keep the move), or mix a coarse clock bucket into the table key near the limit. Note that a node below 80 can also inherit a draw score from deeper in its own tree.
- **Acceptance Criteria:**
  - Both positions above find `mate 2` at depth 3 after an earlier search at clock 97, 98 or 99.
  - Fixed-depth node counts at clock 0 do not change with an empty table.

### BC-156 — Adjust the static evaluation in one place, in a fixed order (`src/search.blood` + `src/eval.blood`) (#189)
- **Priority:** `P1` | **Labels:** `architecture`, `search`, `eval` | **Depends on:** `BC-079`
- **Scope:**
  - `BC-079` (raw score in the table), `BC-083` (correction history), `BC-085` (50-move damping), `BC-158` and `BC-160` each change the static score. Nothing yet says in which order, or which result may be stored.
  - Add one function that takes the raw score and returns the adjusted one. Suggested order: material scaling and optimism, 50-move damping, correction history, then a clamp inside `score.MATE_BOUND`.
  - Store only the raw score in the table. Everything else depends on the clock, the history or the current search, so a stored adjusted score is wrong when the position is met again. The engines we studied differ here, and some do cache an adjusted value.
  - Limit the clock to 100 before damping. `Board.from_fen` accepts clocks up to 9,999, and `(200 - clock) / 200` changes the sign above 200. The rules already make such positions draws after the root, so the exposed places are the root and the `eval` command.
- **Acceptance Criteria:**
  - Test: the same position met at clocks 0 and 60 has the same stored raw score and different adjusted scores.
  - Test: for clocks 0, 99, 100, 200 and 9,999, the adjusted score never changes sign because of damping and never counts as a mate.

### BC-157 — Test that the whole search treats both colors alike (`src/search_tests.blood`) (#190)
- **Priority:** `P1` | **Labels:** `testing`, `search`, `eval` | **Depends on:** `BC-037`
- **Scope:**
  - The mirror test in `src/eval_tests.blood` covers the evaluation only. Terms added in the search, such as contempt (`BC-103`), optimism (`BC-160`) and correction history (`BC-083`), can have the wrong sign for one color without failing it.
  - While reading Viridithas we found code that appears to flip an already side-relative draw score for Black. Its default contempt of 0 would hide that. We have not confirmed it by running the engine.
  - Search each position and its color-swapped twin from an empty table and compare the scores. A one-off check on 2026-12-31 (`522032f`) matched on 8 positions at depths 1 to 5, so exact equality is realistic today.
  - Repeat the test with every such option set to a **non-zero** value, because defaults of 0 hide sign errors.
- **Acceptance Criteria:**
  - Scores are identical for at least 8 position pairs at depths 1 to 5, including one near the 50-move limit and one with a repetition.
  - Deliberately flipping the draw score for Black, with a non-zero value, makes the test fail.

### BC-158 — Scale the evaluation by the material left on the board (`src/eval.blood`) (#191)
- **Priority:** `P2` | **Labels:** `eval` | **Depends on:** `BC-057`, `BC-156`
- **Scope:**
  - Stockfish, Viridithas and others multiply the final score by a factor that grows with material. The side that is ahead then prefers to trade pieces, and the side behind prefers to keep them.
  - This differs from tapering (`BC-054`), which picks between two sets of values, and from `BC-088`, which scales known drawish endings.
  - Our evaluation is hand-written, so do not copy their constants: they were fitted to neural nets. Start with a small range and tune it.
  - Check that the factor does not overlap with the trade-down effect already present in the endgame piece values.
- **Acceptance Criteria:**
  - The mirror test still passes, and no factor changes the sign of a score.
  - Kept only if it passes SPRT. The result is logged either way.

### BC-159 — Prune less where the evaluation has been unreliable (`src/search.blood`) (#192)
- **Priority:** `P3` | **Labels:** `search`, `eval` | **Depends on:** `BC-049`, `BC-051`, `BC-083`
- **Scope:**
  - Correction history (`BC-083`) records how wrong the static score has been in similar positions. Its **size**, whatever the sign, therefore measures doubt.
  - Stockfish and Viridithas use that size to widen pruning margins and to reduce late moves less. Stormphrax uses it in its reverse futility margin.
  - Test the uses separately: first the reverse futility margin, then late move reductions.
- **Acceptance Criteria:**
  - With all corrections at zero, the `bench` node count does not change.
  - Each use has its own SPRT result and is kept only if it passes.

### BC-160 — Try optimism: lean the evaluation towards the side that is doing well (`src/search.blood`) (#193)
- **Priority:** `P3` | **Labels:** `enhancement`, `search`, `eval` | **Depends on:** `BC-045`, `BC-156`, `BC-157`
- **Scope:**
  - Stockfish, Viridithas and Stormphrax turn the root's running average score into a small bonus for the side that is ahead and an equal penalty for the other. It encourages the better side to keep the tension.
  - Unlike contempt (`BC-103`), it follows the current search and not the opponent's rating.
  - It must have opposite signs for the two colors, stay bounded, and start at zero on each `go`.
  - Never store a score that includes it (`BC-156`).
- **Acceptance Criteria:**
  - The color test in `BC-157` passes with optimism on.
  - Repeating a fixed-node search after `ucinewgame` gives the same result.
  - Kept only if it passes SPRT.

### BC-161 — Check that every announced mate is real (`scripts/` + `src/search_tests.blood`) (#194)
- **Priority:** `P1` | **Labels:** `testing`, `search` | **Depends on:** `BC-128`, `BC-131`
- **Scope:**
  - Each pruning method has its own mate guard in its own issue (`BC-048`, `BC-049`, `BC-079` to `BC-081`), but nothing tests them together. A missed guard shows up as a mate that does not exist.
  - Collect mate positions with known shortest distances, plus positions where a mate looks close but is not there.
  - Score three things: mates found, mates announced **shorter than possible** (always a bug), and announced mates whose line does not end in mate.
  - Run it with a small hash and again without clearing the table, since stored scores are a common source of false mates.
  - This is separate from `BC-059`, which counts solved tactical positions.
- **Acceptance Criteria:**
  - No announced mate is shorter than the known distance, at several fixed node counts.
  - A short version runs in the normal gate. The full version is tagged `slow`.
  - Removing the null-move mate guard on purpose makes at least one test fail.

### BC-162 — Measure where the static evaluation is most wrong (`scripts/`) (#195)
- **Priority:** `P2` | **Labels:** `testing`, `eval` | **Depends on:** `BC-055`, `BC-072`
- **Scope:**
  - SPRT says whether a change helps but not what the evaluation misunderstands. Compare the static score of quiet positions with our own much deeper search.
  - Group the error by type: phase, material left, opposite-colored bishops, blocked pawns, exposed king, extra exchange. Report count, average error and average bias for each group.
  - Also report jumps: how much the score changes across an even trade compared with what the deeper search says. This matters again for output buckets (`BC-154`), where a capture switches to different weights.
  - Use the report to choose the next evaluation term. A smaller error is a hint, not a reason to accept a change.
- **Acceptance Criteria:**
  - One command writes the same report twice for the same engine and positions.
  - The baseline and the three worst groups are recorded in `docs/writeup.md`.

---

## Where Stockfish Is Weak (`BC-163`–`BC-165`)

Problems that Stockfish's own developers and users report, where a different engine could do better.

### BC-163 — Keep solving the short mates and zugzwangs that pruning hides (`src/search_tests.blood` + `scripts/`) (#209)
- **Priority:** `P2` | **Labels:** `testing`, `search` | **Depends on:** BC-048 (#48), BC-050 (#50), BC-161 (#194)
- **Scope:**
  - Stockfish's developers say null move and futility pruning can hide mates as short as two moves for well over 1M nodes ([Stockfish #7442](https://github.com/official-stockfish/Stockfish/pull/7442)). Our own first late move pruning had the same fault: it dropped the mating check in Morphy's mate in two.
  - Keep a set of such positions, plus mutual zugzwangs, and record the nodes each needs. Start with:
    - `8/7p/7R/3p1N2/3P2pN/4p1P1/3pPppk/3Kbr2 b - - 0 1`, mate in 2. That page reports about 1.8M nodes for Stockfish. We first announce it after about 1,500.
    - `6R1/7p/5K2/7p/7k/7p/7P/8 b - - 1 1`
    - `8/8/3B4/KN4R1/4k1B1/1P6/8/8 w - - 0 1`
    - `8/8/p1p5/1p5p/1P5p/8/PPP2K1p/4R1rk w - - 0 1`, where only `e1f1` wins.
  - Different from BC-161, which looks for mates that are **not** real.
- **Acceptance Criteria:**
  - One command prints nodes to solution for every position. The numbers are fixed for a given build.
  - A pruning change that makes a position unsolvable within its limit fails the check.

### BC-164 — Recognize blocked positions and fortresses (`src/eval.blood`) (#210)
- **Priority:** `P2` | **Labels:** `eval`, `search` | **Depends on:** BC-088 (#88), BC-162 (#195)
- **Scope:**
  - Blocked positions and fortresses are a known weak spot of engines, Stockfish included: they report a winning score that never becomes a win.
  - Collect positions whose result is certain, from tablebases or a proof, not from an engine's opinion. Include near misses that look blocked but are won.
  - First idea: when every pawn is blocked and no pawn can be captured or attacked, move the score towards a draw. Second idea: notice that the score has not moved over many depths.
  - The simple 50-move damping in BC-085 (#85) was measured and rejected, so do not repeat it.
- **Acceptance Criteria:**
  - Fewer certain draws are scored above 1.5 pawns, and no won position in the set drops below that.
  - Kept only if it does not lose Elo in a match. The result is logged either way.

### BC-165 — Measure our real rating and our distance to Stockfish (`scripts/`) (#211)
- **Priority:** `P1` | **Labels:** `testing` | **Depends on:** BC-039 (#39), BC-057 (#57)
- **Scope:**
  - Every match so far is against our own older builds, so nobody knows our real rating or our distance to Stockfish.
  - Play a few engines with known CCRL ratings, from about 2000 to 3000, and estimate our rating with an error margin.
  - Play Stockfish with reduced nodes and find the handicap at which we score 50%. Repeat after each large change: the shrinking handicap is the progress measure.
  - `scripts/match.py` needs `d` and `perft` from both engines for the rules. Either take the rules only from our engine, or use FastChess.
  - Save the lost games. They show where to look next.
- **Acceptance Criteria:**
  - One command gives a rating with a margin and the current Stockfish handicap.
  - Both are logged in `docs/writeup.md` with versions, time control and hardware.

---

## Same Search, Less Time (`BC-166`–`BC-170`)

Changes that make each node cheaper and leave the search exactly as it is. The rule for all of them: `bench` must give the same node count, at depth 5 and at depth 9. If it does not, the change belongs in a match (section 4.6 of `docs/writeup.md`), not here.

**What was measured (2026-12-31, commit `6cffcf6`, Ryzen 5 5600X, other programs running):** no single function dominates, so gains will be small and have to add up. Blood's CPU sampler does not run on Windows, so the samples came from a small script of our own, which cannot tell some private functions apart. On this busy PC, wall time varied by more than the gain of any single code change, even over nine alternating runs. Counting the CPU cycles of the process (`QueryProcessCycleTime`) was steadier but still not enough for gains of a few percent. So do BC-138 (#138) before BC-168 to BC-170, and measure on an idle PC.

**Tried without a gain:** finding the best remaining move in `best_left` with one loop inside `MoveScores`, to save bounds checks. Computing the files with pawns once for rooks and isolated pawns (BC-168). Both changes of BC-169, and removing the squares that pawns and the enemy king guard from the king's steps all at once.

**Older issues that also save time per node:** BC-074 (#74, generate moves in stages), BC-079 (#79, keep the evaluation in the table) and BC-094 (#94, prefetch the table). They can change the node count, so they may need a match.

### BC-166 — Keep table setup out of the `bench` time (`src/bench.blood`) (#230)
- **Priority:** `P1` | **Labels:** `bug`, `testing`, `perf` | **Depends on:** BC-072 (#72)
- **Scope:**
  - `bench.run` starts its clock before creating the 24 searchers, so the time includes filling 24 tables of 16 MB. That takes about 80 ms: `bench 1` searches 1,831 nodes in 86 ms.
  - At the default depth 5 this is over half of the 105 to 170 ms total. `bench` then reports 0.4 to 0.6 M nodes per second, while the same build reports about 1.65 M at depth 9.
  - Time only the searches. Add up the time around each `Searcher.run`, or create the searchers first.
  - Depth 5 now searches only 64,340 nodes, too few to time. Either raise `DEFAULT_DEPTH`, as its comment suggests, which changes `bench.txt`, or document a deeper `bench N` for speed.
- **Acceptance Criteria:**
  - The node count at each depth is unchanged.
  - Nodes per second at the default depth is no longer dominated by setup. The old and new numbers are in `docs/writeup.md`.

### BC-167 — Build releases with full link-time optimization (`scripts/` + `docs/writeup.md`) (#231)
- **Priority:** `P1` | **Labels:** `perf`, `toolchain` | **Depends on:** BC-166 (#230)
- **Scope:**
  - Build with `--opt 3 --lto full` instead of the defaults. This takes one experiment out of BC-058 (#58), because it looks like the largest single gain.
  - Measured on `bench 9`, same 939,649 nodes, other programs running: 1.16 times as fast comparing best runs by wall time, and 1.11 times by CPU cycles. Medians said 1.2 to 1.36. A second, noisier wall time run disagreed with itself: 0.97 by best runs, 1.20 by median. So confirm the size of the gain on an idle PC first.
  - `--opt 3` alone and `BLOOD_CPU=native` showed no gain in best runs. `--lto thin` gave about 1.08. One PGO trial showed no gain either, and with thin LTO its profile did not match the build. Retry PGO with a profile collected from a full LTO build.
  - Use the same flags in `scripts/verify.ps1`, in CI and wherever an exe is built for matches or data generation. Never compare two builds with different flags.
- **Acceptance Criteria:**
  - `bench` gives the same node count at depths 5 and 9 with the old and new flags.
  - `scripts/uci_fuzz.py` and `scripts/shutdown_test.py` pass on the new exe, and the deep perft tests still pass.
  - The gain on an idle PC and the change in build time are in `docs/writeup.md`.

### BC-168 — Stop recomputing what the evaluation already knows (`src/eval.blood` + `src/board.blood`) (#232)
- **Priority:** `P2` | **Labels:** `perf`, `eval` | **Depends on:** BC-138 (#138), BC-167 (#231)
- **Scope:**
  - `piece_score` visits every piece on each call to add up piece values and the phase. Keep the three sums in `Board` instead, changed only by `put` and `take`, like the hash.
  - `passed_pawns` is computed twice per color, in `passed_score` and again in `king_race`. Compute it once and pass it to both. `king_race` can also skip pawns whose `KING_RACE` weight is 0.
  - `rook_files` computes the pawn files of both colors twice. Compute them once.
  - Do these as separate commits and keep only those that measure faster. The first two were tried and keep the node count, but neither gain could be told from noise alone. Together with the changes in BC-169 (#233) and a tighter `best_left` they gave 1.07 to 1.17 times the speed on top of full LTO.
  - A neural net (BC-151, #168) replaces this evaluation, so do not spend long here. Until then, data generation gets faster too.
- **Acceptance Criteria:**
  - Same `bench` node count at depths 5 and 9, and every evaluation test passes.
  - `broken_invariant` checks the stored sums against a full recount, so the existing make and unmake tests cover them, FEN loading included.

### BC-169 — Make legality tests cheaper (`src/movegen.blood` + `src/search.blood`) (#233)
- **Priority:** `P2` | **Labels:** `perf`, `movegen`, `search` | **Depends on:** BC-138 (#138), BC-167 (#231)
- **Scope:**
  - `is_safe_for_king` collects every attacker of a square with `attackers_to`, then only asks whether there is one. Stop at the first, as `is_attacked` does, but with the king taken off the board. `attackers_to` took about 7% of samples. Exchange evaluation uses it as well, so not all of that can be saved.
  - Quiescence search plays each capture, tests for check and takes illegal ones back. Use `movegen.is_legal` with one `king_threats` per position instead, and compute that only if there are captures. This is not certain to win: most captures are legal, and `king_threats` costs something too.
  - Separate commits again. Both were tried and keep the node count, but neither gain could be told from noise alone.
  - Different from BC-069 (#69), which would store the threats with each position, and from BC-074 (#74), which would generate fewer moves.
- **Acceptance Criteria:**
  - Same `bench` node count at depths 5 and 9. Perft and `scripts/diff_fuzz.py` pass.
  - Each change that stays has its own measured gain in `docs/writeup.md`.

### BC-170 — Ask about check and rare draws only once (`src/search.blood` + `src/rules.blood`) (#234)
- **Priority:** `P2` | **Labels:** `perf`, `search` | **Depends on:** BC-138 (#138), BC-167 (#231)
- **Scope:**
  - Found by reading the code and not tried yet.
  - After playing a late quiet move, `negamax` tests whether it gives check, to decide on a reduction. The child then tests the same thing on entry, and `movegen.legal` finds the checkers a third time. Pass the answer down, and reuse it when a reduced move is searched again.
  - `is_insufficient_material` and `is_wrong_bishop_draw` run at every node, though both need very few pieces. Test something cheap first, such as whether both sides still have a piece other than king, pawns and bishops. The guard must never skip a real draw. `is_wrong_bishop_draw` took about 1.4% of samples.
  - If BC-069 (#69) is done first, the check part is already covered.
- **Acceptance Criteria:**
  - Same `bench` node count at depths 5 and 9. All rules and mate tests pass.
  - A test compares the guarded draw tests with the unguarded ones on random positions with few pieces.

---

## Attribution (`BC-171`)

### BC-171 — Keep Claude out of the contributor list (`AGENTS.md` + `.github/`) (#245)
- **Priority:** `P1` | **Labels:** `documentation`, `toolchain` | **Depends on:** nothing
- **Scope:**
  - GitHub counts co-authors as contributors, so commits must not name Claude. `README.md` credits Claude Code instead.
  - Work through the checklist in #245 until one full pass finds nothing. It covers the rule, a CI check, the history and the other branches.
- **Acceptance Criteria:**
  - No commit on `main` names Claude as author, committer or co-author, and CI rejects new ones.

---

## Top-Engine Study, December 2026 (`BC-172`–`BC-181`)

What the strongest engines share and we lack, from reading the source of many of them. The measurements and the full steps are in the GitHub issues. BC-181 (#270) has the overview and the order of work.

### BC-172 — Judge search ideas at realistic search lengths, and retest the ones we rejected (`docs/writeup.md`) (#261)
- **Priority:** `P1` | **Labels:** `testing`, `search` | **Depends on:** nothing. BC-173 (#262) makes it much easier
- **Scope:**
  - Ideas that nearly every top engine uses keep failing here, mostly in matches with 5,000 to 10,000 nodes per move. A real game searches far more, and history tables and depth-based ideas need that. This is a hypothesis.
  - Change section 4.10 of `docs/writeup.md`: a large change that fails at 10,000 nodes is logged as "Rejected at 10,000 nodes". It is final only after a match with at least 100,000 nodes per move, or at `8+0.08` on an idle PC.
  - Check the hypothesis first with late move reductions (#51), on against off, at 10,000 and at 100,000 nodes.
  - Then retest one idea at a time: continuation history (#82), correction history (#83), hash table in quiescence search (#125), `improving` (#53), singular extensions (#80). Choose the seed before the first game.
- **Acceptance Criteria:**
  - Section 4.10 has the new rule.
  - Section 7.1 has both late move reduction matches and one long match for each of the five ideas, whatever the result.
  - Each of the five issues has a comment with its long result: kept, or closed as not useful here.

### BC-173 — Let `match.py` save its games and continue an interrupted match (`scripts/match.py`) (#262)
- **Priority:** `P1` | **Labels:** `testing`, `toolchain` | **Depends on:** nothing
- **Scope:**
  - A match that is stopped is lost, and so are its games. Matches must be able to run overnight and go on the next day.
  - Add `--save FILE`: a first line with everything that defines the match, then one line per finished pair of games. If the file exists and its first line agrees, go on with the missing pairs. If not, stop with exit code 3 and say what differs.
  - Ignore a cut-off last line. Ctrl+C prints the totals and `UNDECIDED`, and exits with 2.
  - The decision rule stays the same: one SPRT over all pairs, old and new.
- **Acceptance Criteria:**
  - A match killed half way and continued ends with the same wins, draws and losses as one that was not.
  - Continuing with another engine, seed or limit is refused, with the reason.
  - CI runs a short match, stops it and continues it. Section 4.6 of `docs/writeup.md` shows the command.

### BC-174 — Let `datagen` play with a net, so that later nets can learn from it (`src/datagen.blood`) (#263)
- **Priority:** `P1` | **Labels:** `eval`, `testing` | **Depends on:** BC-150 (#167). Needed by BC-154 (#171)
- **Scope:**
  - BC-154 trains each net on games of the one before. `datagen` always uses the classical evaluation, so that cannot start.
  - Add `--net FILE`, also to `scripts/datagen.ps1`. If the net does not load, print the reason and exit with 2. Never fall back to the classical evaluation. Without `--net` nothing changes.
  - Print the net's SHA-256 at the start, or "classical evaluation". Refuse to continue a file made with another net.
  - Check the limits that end games early against the net's own scale (BC-153, #170).
- **Acceptance Criteria:**
  - The same seed, net and node limit give the same file twice, also after a stop in the middle.
  - A missing or damaged net writes no games and exits with 2.
  - `check-data` accepts a file made with a net.
  - `docs/training.md` has the command and the measured positions per second with a net.

### BC-175 — Keep the hash table useful when the 50-move clock is high (`src/search.blood`) (#264)
- **Priority:** `P2` | **Labels:** `search`, `tt`, `perf` | **Depends on:** nothing. Follows BC-155 (#188)
- **Scope:**
  - Endings without pawns take many times more nodes when the clock is high. From clock 80 on no stored score is used, and a score that a 50-move draw has touched is never stored.
  - From clock 80 on, mix the exact clock into the table key at every `probe` and `store`. Leave `b.hash` alone, because repetitions depend on it. Then use and store scores normally there. Below 80 keep today's rule.
  - #264 has the two test positions and the results of a prototype, which must be measured again on current `main`.
- **Acceptance Criteria:**
  - Both positions need at most 10 times as many nodes to depth 12 at clock 90 as at clock 0.
  - The tests from BC-155 and `src/mate_tests.blood` pass, slow ones too.
  - A match with `--elo0 -10 --elo1 0` is accepted and logged, and `bench.txt` has the new number.

### BC-176 — Stop looking for mates longer than one already found (`src/search.blood`) (#265)
- **Priority:** `P3` | **Labels:** `search`, `good first issue` | **Depends on:** nothing
- **Scope:**
  - Mate distance pruning: once a mate is known, a longer line cannot be better. It is a proof and not a guess, so it cannot hide a mate. Expect almost no Elo, but mates are found and confirmed sooner.
  - In `negamax`, after the draw and `MAX_PLY` tests and before the table is probed, and never at the root.
  - Keep it behind `trust_order`, or adapt the fail-soft tests, which compare narrow windows with full ones.
- **Acceptance Criteria:**
  - `src/mate_tests.blood` and the fail-soft tests pass.
  - The nodes on the mate positions go down, and no mate distance changes.
  - A match with `--elo0 -10 --elo1 0` is accepted, and `bench.txt` has the new number.

### BC-177 — Four search ideas from top engines that the backlog lacked, with first results (`src/search.blood`) (#266)
- **Priority:** `P3` | **Labels:** `search`, `enhancement` | **Depends on:** BC-172 (#261), BC-151 (#168). Do **not** start before both
- **Scope:**
  - A: correct a reduction in hindsight, when the position looks better or worse than the parent expected.
  - B: return softer scores above beta from reverse futility pruning and standing pat.
  - C: reduce late losing captures too, not only quiet moves.
  - D: raise a quiet move's history at once if it made our evaluation better.
  - First versions of A, B and C won nothing in short matches. #266 has what was tried and the results.
  - Do BC-073 (#73) first. Then one idea per branch and match, in the order D, A, C, B, at 100,000 nodes. Do not copy other engines' margins: they are tuned for their nets.
- **Acceptance Criteria:**
  - Each idea has a logged match at 100,000 nodes or more with a net loaded.
  - Only accepted ones are merged. Then the issue is closed, whatever the results.

### BC-178 — Plan the net's growth after width 512 (`docs/training.md` + `src/nnue.blood`) (#267)
- **Priority:** `P3` | **Labels:** `eval`, `enhancement` | **Depends on:** BC-154 (#171)
- **Scope:**
  - BC-154 stops at width 512, and BC-099 (#99) goes straight to threat inputs. The step between them is missing.
  - One change per net, in this order: finish BC-154, king input buckets (needs the cached refreshes of BC-092, #92), two small layers after the first, skipping zeros in the first of them (BC-102, #102), then pawn pairs and threats (BC-099).
  - Larger nets need more data. If net 1 disappoints, try more data first.
  - For each change, write the format and the overflow proof first, raise `VERSION` in `src/nnue.blood`, and get exact agreement from `scripts/net_check.py` before training.
- **Acceptance Criteria:**
  - `docs/training.md` has this order with the data needed for each step.
  - Each step has a row in the net log with both matches.
  - Stop when two steps in a row are not accepted at `8+0.08`.

### BC-179 — Support Chess960, for testing and for more varied training games (`src/board.blood` + `src/movegen.blood` + `src/uci.blood`) (#268)
- **Priority:** `P4` | **Labels:** `enhancement`, `movegen`, `uci` | **Depends on:** BC-151 (#168), BC-060 (#60)
- **Scope:**
  - Games from shuffled starting positions show the net positions that normal openings never reach. Until this is done, do not advertise `UCI_Chess960`.
  - Store the starting square of each castling rook in `Board`. Write castling inside the engine as "king takes own rook", and take both pieces off before putting both back.
  - Every square the king crosses must be safe, both paths must be free apart from these two pieces, and the rook may be pinned along the first rank.
  - Read and write Shredder-FEN and X-FEN. Check `src/tracker.blood` and `src/viriformat.blood` too. Only then add `datagen --frc`.
- **Acceptance Criteria:**
  - Chess960 perft positions match published counts, and `diff_fuzz.py` agrees with Stockfish on 10,000 shuffled games.
  - Normal chess keeps the same `bench` number, and `speed.py` shows no loss.
  - `scripts/verify.ps1 -Slow` passes.

### BC-180 — Bring the README and the documents up to date (`README.md` + `docs/`) (#269)
- **Priority:** `P1` | **Labels:** `documentation`, `good first issue` | **Depends on:** nothing
- **Scope:**
  - The repository is public, and its README undersold the engine and was wrong in places. Correct the status, the feature list, the roadmap and this file, checking every line against the code.
- **Acceptance Criteria:**
  - The outdated statements listed in #269 are gone, except in text marked as history.
  - Every feature listed as working can be found in `src/`.
  - No engine change, so `bench.txt` stays the same.

### BC-181 — Top-engine study: what they share, what we lack, and what to do first (#270)
- **Priority:** `P1` | **Labels:** `documentation`, `architecture` | **Depends on:** nothing
- **Scope:**
  - The overview of this section. The work is in the issues it links.
  - In short: top engines have a good net, and a way of testing that lets many small gains add up. Those are our two largest gaps.
  - Order: first be able to trust a result (BC-180, BC-173, BC-172, BC-165), then the net (BC-151, BC-174, BC-154), then the search, retested with a net.
- **Acceptance Criteria:**
  - Every box in #270 is ticked, or has a comment saying why not.

---

## Measured Weaknesses, January 2027 (`BC-182`–`BC-185`)

Found by measuring the engine, not by reading about others.

### BC-182 — Win with an extra queen or rook even in very fast games (`src/eval.blood`) (#321)
- **Priority:** `P1` | **Labels:** `eval` | **Depends on:** nothing
- **Scope:**
  - Measured on 2027-01-01 at `66f399d`, as White against Stockfish 16, from random positions with White to move and the same nodes per move for both:

    | White has | 20,000 nodes | 200,000 nodes |
    |---|---|---|
    | King and queen | 20 of 30 won | 30 of 30 won |
    | King and rook | 20 of 30 won | 28 of 30 won |
    | King and two bishops | 6 of 10 won | 10 of 10 won |
    | King, bishop and knight | 2 of 10 won | Not measured |

  - The six queen and rook draws that were looked at were all threefold repetitions within 20 plies. The score hardly moved meanwhile, because the evaluation does not say what progress is. Two to try: `8/8/2Q5/1K6/8/8/k7/8 w - - 0 1` and `8/8/4R2K/8/8/8/8/k7 w - - 0 1`.
  - When one side has a bare king and the other enough to mate, add a bonus for driving that king to the edge and for bringing the own king closer. With bishop and knight, drive it to a corner of the bishop's color.
  - It must also work with a net, which may see few such positions in training.
  - BC-088 (#88) was rejected as one large change of draw rules and scaling. This is only about winning, so measure it alone.
- **Acceptance Criteria:**
  - With queen, rook or two bishops, 50 random won positions each are all won at 20,000 nodes. Bishop and knight is measured and logged.
  - A match shows that nothing is lost (section 4.10 of `docs/writeup.md`).

### BC-183 — Win back the tactics lost since BC-144 (`src/search.blood`) (#322)
- **Priority:** `P2` | **Labels:** `search`, `testing` | **Depends on:** nothing
- **Scope:**
  - Solved positions with 100,000 nodes and 16 MB, measured on 2027-01-01 with the same `tactics` command. WAC is the file of section 7.4:

    | Commit | Change | WAC | `suites/lichess.epd` |
    |---|---|---|---|
    | `4d35c6e` | Before BC-144 | 264 | 267 |
    | `3756bc9` | BC-144, two plies deeper | 246 | 261 |
    | `93ece64` | BC-084, BC-082 | 252 | 264 |
    | `ca96d7b` | BC-074, moves in stages | 254 | 261 |
    | `bab80eb` | BC-125, table in quiescence search | 248 | 258 |

  - So BC-144 cost the most. This answers the open question in section 7.5, which change lost them.
  - BC-144 was several changes at once. Turn each one off alone and count again, then look at the positions that were lost.
  - Try exceptions for the rules that hide these moves. Do not take BC-144 back: it won its matches.
- **Acceptance Criteria:**
  - The log says how many positions each part of BC-144 costs.
  - A change is kept only if it wins a match, or loses nothing and solves clearly more positions. Solving puzzles alone is not enough.

### BC-184 — Check whether net 1 cures the caution in endgames (`src/eval.blood`) (#323)
- **Priority:** `P3` | **Labels:** `eval`, `testing` | **Depends on:** BC-151 (#168)
- **Scope:**
  - The baseline in section 7.3 shows that in endgames (phase 0 to 7) the search gives the better side about 36 centipawns more than the evaluation does. In the middlegame the two agree, with a bias of 4.
  - Repeat `eval-report` with net 1, on the same file and with the same options, and compare the groups: `eval-report FILE --net net1.net`.
  - If the net has the same bias, look at how many endgame positions its data has, and at the result weight, before anything else.
  - If net 1 is not accepted, fit the classical endgame weights with `tune` (BC-112) instead. The simple factor for material in BC-158 (#191) was rejected, so do not repeat it.
- **Acceptance Criteria:**
  - Section 7.3 has the same table for net 1.
  - Either the endgame bias is clearly smaller, or a follow-up issue says what to try.

### BC-185 — Test every common tactic by name, with puzzles sorted by theme (`suites/` + `src/tactics.blood`) (#338)
- **Priority:** `P2` | **Labels:** `testing`, `search` | **Depends on:** nothing
- **Scope:**
  - The engine has one mixed suite of 300 hard puzzles (`suites/lichess.epd`, BC-059, #59). It says how many are solved, not which kinds of tactics are missed.
  - Build `suites/themes.epd` from the [Lichess puzzle database](https://database.lichess.org/#puzzles): over 6 million puzzles tagged by theme, released under CC0. Commit only the selection, and credit it in `THIRD_PARTY_NOTICES.md` like the first suite.
  - 50 puzzles for each of these 27 themes, by their Lichess names:
    - **Double threats and lines:** `fork`, `pin`, `skewer`, `xRayAttack`, `discoveredAttack`, `discoveredCheck`, `doubleCheck`
    - **Against defenders:** `deflection`, `attraction`, `interference`, `clearance`, `capturingDefender`, `intermezzo`
    - **Loose pieces:** `hangingPiece`, `trappedPiece`
    - **Against the king:** `exposedKing`, `kingsideAttack`, `backRankMate`, `smotheredMate`, `sacrifice`
    - **Pawns:** `advancedPawn`, `promotion`, `underPromotion`, `enPassant`
    - **Hard to see:** `quietMove`, `defensiveMove`, `zugzwang`
  - Choose them with a script in Blood, `scripts/puzzles.blood`, that reads the unpacked CSV from stdin. The same file and options must give the same suite. Filter on rating, rating deviation, popularity and plays, and use no puzzle twice or from `suites/lichess.epd`. A rare theme may have fewer than 50.
  - Most puzzles have several themes. Store the one it was chosen for in an operation of the EPD line. `c0` may already have a meaning in `src/epd.blood`, so check first.
  - The position is the one after the first move of the puzzle, and `bm` is the next move. Other mates in one count as solved too on Lichess, so leave out `mateIn1`.
  - `bloodchess tactics` prints solved and total for each theme, worst first, when a file has themes. Its output for other files stays the same.
- **Not in scope:** putting puzzles into the engine as a lookup table. Nearly every game leaves known puzzle positions, so it would not play better. The suite shows what to fix, and a match decides whether a fix is kept (section 4.13 of `docs/writeup.md`).
- **Acceptance Criteria:**
  - One command lists the score per theme, and the first result is in section 7.4 with the commit and the settings.
  - Every `bm` is legal in its position, checked by a test.
  - The weakest themes that are clearly below the rest have a follow-up issue, or a note in #322.
  - No change to the search, so `bench.txt` stays the same.

---

## Full Review, January 2027 (`BC-186`–`BC-191`)

Found by reading the engine at `3f69073` and running its tests, the fuzz test and trials of our own. Nothing else failed: all normal and slow tests, `bench`, 1,500 fuzz scenarios and the shutdown test passed.

### BC-186 — Correct the correction history keys after Chess960 castling (`src/corrections.blood`) (#352)
- **Priority:** `P2` | **Labels:** `bug`, `search` | **Depends on:** nothing. Follows BC-083 (#83) and BC-179 (#268)
- **Scope:**
  - `Keys.after` assumes that the rook castles from the a- or h-file, and guesses the side from the direction the king moves. In Chess960 both can be wrong, and the keys then no longer fit the position for the rest of the line.
  - Confirmed in the engine at `3f69073`: after castling in `1r2k1r1/8/8/8/8/8/8/1R2K1R1 w GBgb - 0 1`, and in `rk5r/8/8/8/8/8/8/RK5R w HAha - 0 1`, the keys differ from `Keys.of`. Normal castling is right.
  - The effect is small: corrections are read from and written to the wrong entries. It cannot cause an illegal move, and the next search starts with the right keys.
  - Take the squares from `b.setup.rook_squares(m)`, as `src/tracker.blood` does. A trial of this fixed both positions and kept the `bench` number.
- **Acceptance Criteria:**
  - "the keys follow every kind of move" in `src/corrections_tests.blood` also covers Chess960 castling, fails before the fix and passes after it.
  - `bench.txt` stays the same.

### BC-187 — Run the fuzz test in Chess960 too (`scripts/uci_fuzz.py`) (#353)
- **Priority:** `P2` | **Labels:** `testing`, `uci` | **Depends on:** nothing. Follows BC-179 (#268)
- **Scope:**
  - `scripts/uci_fuzz.py` never turns Chess960 on: it sends `UCI_Chess960` only without a value, with `x` and with `false`. `scripts/diff_fuzz.py --chess960` compares the move generator and plays no search, and CI does not run it. So no automatic test plays whole Chess960 games with the search.
  - BC-186 (#352) got through that gap: BC-083 and BC-179 each passed their own tests, and nothing tested them together.
  - Set the option to `true` in some scenarios, start from shuffled positions, and teach the script's own judge that castling is the king taking its rook.
  - Add a search test that plays castling moves from Chess960 positions and compares everything kept from move to move with the same worked out from nothing: hash, evaluation sums, net sums and correction keys.
  - A check by hand on 2027-01-01 at `3f69073` found no illegal move: 400 games from random Chess960 starts, 46,824 engine moves at 1,500 nodes with 520 castlings, judged by python-chess.
- **Acceptance Criteria:**
  - CI plays Chess960 scenarios, and the script says how many.
  - The new search test fails with BC-186 unfixed and passes with it fixed.

### BC-188 — Run the slow tests and a Windows build in CI (`.github/workflows/verify.yml`) (#354)
- **Priority:** `P2` | **Labels:** `testing`, `toolchain` | **Depends on:** nothing. Follows BC-006 (#6)
- **Scope:**
  - **Slow tests:** CI skips them unless someone starts it by hand. Several pull requests say that they were not run, such as #312, #342 and #350. All 16 pass at `3f69073`, and took 45 seconds with compiling on a cloud machine with 2 cores. That is cheap enough for every pull request.
  - **Windows:** it is the primary target (section 5 of `docs/writeup.md`) and experimental in Blood, but the only CI job runs on Linux, and many pull requests say that Windows was not tested. Add a job that builds the engine and runs the normal tests, `bench` and a short fuzz and shutdown test there.
  - **Every merge:** `cancel-in-progress` also applies to `main`. When several pull requests are merged within minutes, only the last gets a result: 8 of the last 30 runs on `main` were cancelled. Cancel only runs of pull requests.
- **Acceptance Criteria:**
  - A pull request that breaks a slow test, or only the Windows build, fails CI.
  - Two merges in a row both get a finished run.
  - The Blood version and its checksums still stand in one place.

### BC-189 — Let `quit` and `stop` end `perft` and `bench` (`src/uci.blood` + `src/link.blood`) (#355)
- **Priority:** `P3` | **Labels:** `bug`, `uci` | **Depends on:** nothing. Follows BC-035 (#35)
- **Scope:**
  - `go perft`, `perft` and `bench` do not listen while they run. After `go perft 7` and then `quit`, the engine was still running 15 seconds later, and the same with `bench 25`. `isready` is not answered during `go perft 7` either. Measured on 2027-01-01 at `3f69073`.
  - The code comments say so, but depths up to 20 are accepted. A typing mistake then leaves a process that has to be killed, and a GUI or script that closes the engine at that moment leaves it behind, using a whole core.
  - Look for `quit`, `stop` and a closed stdout now and then. Keep `movegen.perft` itself as quick as it is, because its speed is measured.
  - After `stop`, say that the count is not complete. A partial `bench` must not print a node count that looks like the real one.
  - At the end of input a command still finishes first, so that commands can be piped in from a file.
- **Acceptance Criteria:**
  - `scripts/shutdown_test.py` covers `quit` during `go perft 7` and `bench 25`, and both end within its usual limit.
  - `isready` is answered during both.
  - `perft` and `bench` print the same as before when nothing interrupts them, and `scripts/speed.py` shows no loss.

### BC-190 — Do not play on in the old position after a refused FEN (`src/fen.blood` + `src/uci.blood`) (#356)
- **Priority:** `P3` | **Labels:** `bug`, `uci` | **Depends on:** nothing. Follows BC-019 (#19) and BC-127 (#127)
- **Scope:**
  - A FEN that breaks a rule is refused with an `info string`, and the old position stays. The next `go` then answers with a move for that old position. A GUI takes it for a move in the new one, where it is usually illegal.
  - Three kinds of FEN are refused although the position is clear. Each was tried on 2027-01-01 at `3f69073`:
    - `8/8/8/4k3/8/8/4P3/4K3 w - - 0 0`: move number 0. `src/viriformat.blood` already reads it as 1.
    - `4k3/8/8/8/8/8/8/4K2R w KQkq - 0 1`: castling rights without the rook or king. Drop those rights.
    - `4k3/8/8/8/8/4P3/8/4K3 b - e3 0 1`: an en passant square that no pawn can have skipped. Drop it.
  - Accept these from `position`, with an `info string` that says what was changed. Keep the strict reader for test files and training data, where a mistake should be noticed.
  - After a FEN that is still refused, answer `go` with `bestmove 0000` and the reason, until a good `position` or `ucinewgame` arrives. This changes section 4.7 of `docs/writeup.md`, which now says that the old position stays.
- **Acceptance Criteria:**
  - Tests in `src/uci_tests.blood` cover the three FENs, and a `go` after one that cannot be read.
  - `from_fen` stays as strict as it is, and its tests pass unchanged.
  - Section 4.7 describes the new behavior, and `scripts/uci_fuzz.py` expects it.

### BC-191 — Check the endgame tables with 5 men, and measure what tables gain (`src/syzygy.blood` + `docs/writeup.md`) (#357)
- **Priority:** `P3` | **Labels:** `testing`, `search` | **Depends on:** nothing. Follows BC-067 (#67)
- **Scope:**
  - The engine offers `SyzygyPath` for up to 5 men, but section 4.30 of `docs/writeup.md` and the README say that files with 5 men were never tried, and the gain in strength was not measured. #67 is closed, so nothing keeps track of that.
  - Some positions come up only with 5 men, such as three pawns on one side, or two against one. An error in reading those would not crash: the engine would trust a wrong result.
  - Repeat the checks of section 4.30 with the 5-men files: WDL and DTZ of random positions against python-chess, en passant included, and endings played out with a random halfmove clock.
  - Measure the time to load all of them and the memory they take. `src/syzygy.blood` expects less than 400 MB for WDL.
  - Play a match with tables against the same build without, and one on the clock, since each lookup costs time.
  - Do not commit the files.
- **Acceptance Criteria:**
  - Section 4.30 has the 5-men results and no longer lists them as not checked, or a follow-up issue has the differences.
  - Both matches are in section 7.1, whatever the result.
  - The README no longer says that they are not tested.

---

## More Nodes per Second (`BC-192`)

### BC-192 — Search more nodes per second without changing the moves (`src/types.blood` + `src/search.blood`) (#373)
- **Priority:** `P3` | **Labels:** `perf`, `search` | **Depends on:** nothing. Follows BC-094 (#94)
- **Scope:**
  - Profile the engine again and look for work that can go without changing what it plays: repeated work per node, branches the processor guesses wrong, and work done before a cutoff that could come after it.
  - Look at the search, the move picker, the evaluation, the exchange evaluation, the move generator, the transposition table and the history tables.
  - Leave out checkers, blockers and pinners stored in the position: that is #69.
  - Try one idea at a time.
- **Acceptance Criteria:**
  - `bench.txt` does not change.
  - Each idea that stays has a CPU-cost range of `scripts/speed.py` wholly above 1, in a second run too, and a commit of its own.
  - `docs/writeup.md` has the measured gain of each idea that stays, and the ideas that failed.

---

## Judged by Stockfish, January 2027 (`BC-193`)

### BC-193 — Let `eval-report` use Stockfish as the judge (`src/eval_report.blood`) (#386)
- **Priority:** `P2` | **Labels:** `eval`, `testing` | **Depends on:** nothing. Follows BC-162 (#195)
- **Scope:**
  - `eval-report` compares the evaluation with our own deeper search, so both can be wrong together. In 36 lost games against Stockfish 18 they often were.
  - Add `--judge PATH` to take the deep scores from a UCI engine instead. Keep the groups and the margins.
  - Ask the judge for win, draw and loss chances too, so that the report does not depend on the scale of its centipawns.
  - Only for measuring. Never train or tune on these scores (#101).
- **Acceptance Criteria:**
  - Without `--judge` the report does not change.
  - Section 7.3 of `docs/writeup.md` has the same file judged both ways, and says which groups look fine to our own search but not to Stockfish.
  - If one group is clearly worst, its issue (#55, #106, #107, #136 or #323) gets the number.

---

## Gauntlet Against Stockfish, January 2027 (`BC-195` – `BC-197`)

From 460 games against nine levels of Stockfish 17.1 (section 7.2 of `docs/writeup.md`). Most losses began in the middlegame, and many won positions were not won. The cure for the first is net 1 (BC-151, #168); these three make both visible. None changes the engine.

### BC-195 — Add misjudged positions from normal openings (`suites/misjudged-openings.epd`)
- **Priority:** `P2` | **Labels:** `eval`, `testing` | **Depends on:** nothing. Follows BC-194 (#387)
- **Scope:**
  - Half of `suites/misjudged.epd` is from move 12 or before, after 8 random plies that nobody would choose.
  - Collect positions from games with normal openings, by the same rules. Only for testing (#101).
- **Acceptance Criteria:**
  - A test reads the file, and section 7.4 of `docs/writeup.md` has a baseline to compare net 1 with.

### BC-196 — Play the rating games from normal openings (`scripts/rating.blood` + `suites/openings.txt`)
- **Priority:** `P2` | **Labels:** `testing` | **Depends on:** nothing. Follows BC-165 (#211)
- **Scope:**
  - Add `--openings FILE`. Every opponent gets the same lines, with both colors. Print the score in percent for each level.
  - Without the option the games stay the same.
- **Acceptance Criteria:**
  - A move that is not legal stops the script before the first game, with exit code 3.

### BC-197 — Measure how many won positions we win (`scripts/rating.blood` + `suites/conversion.epd`)
- **Priority:** `P2` | **Labels:** `testing`, `eval` | **Depends on:** nothing. Related: BC-184 (#323)
- **Scope:**
  - At the 2800 level we won 27 of the 46 games in which we once had a won position, and at 3000 11 of 24. Matches between our own builds hardly show this.
  - Add `--convert FILE`: play each won position once against Stockfish with equal nodes, and count.
- **Acceptance Criteria:**
  - Section 7.7 of `docs/writeup.md` has a baseline, and a check that the positions can be won with so many nodes.

---

## Classic Chess Engine Bug Watchlist (Cross-Cutting)

Keep this checklist handy during code review — these bugs disproportionately hit from-scratch engines:

1. **En passant horizontal discovered check** (`BC-025`) — removing *both* pawns exposes the king to a rook/queen on the same rank.
2. **En passant capture removes pawn at `to ± 8`, not `to`** (`BC-021`).
3. **Queenside castling when `b1`/`b8` is attacked is LEGAL** (only empty required); `c1`/`d1`/`e1` cannot be attacked (`BC-024`, `BC-025`).
4. **Capturing an unmoved rook clears the opponent's castling right** (`BC-021`).
5. **Reversed pawn attack lookup polarity** inside `is_square_attacked` (`BC-023`).
6. **Wrong evaluation sign for Negamax** — must be side-to-move relative (`BC-029`).
7. **Mate-score ply normalization forgotten in TT** — breaks mate distance & search ordering (`BC-041`, `BC-042`).
8. **Blindly playing TT `best_move` on hash collision** without pseudo-legality check (`BC-042`).
9. **Standing pat in Quiescence Search while in check** (`BC-032`).
10. **50-move rule overriding checkmate on halfmove 100** (`BC-027`).
11. **Repetition scan crossing irreversible pawn move/capture** (`BC-027`).
12. **NMP without Zugzwang guard / allowing double-null / failing to clear `ep_sq`** (`BC-048`).
13. **Piped stdout buffering hanging GUIs** or `\r\n` breaking UCI parsers (`BC-033`, `BC-039`).
14. **Silent `i32` / `u64` trap under Blood's default checked arithmetic** — especially `(-x).to_u64()` wrapping, `shift_out_of_bounds`, `division_by_zero` on `elapsed_ms == 0`, and `s.push_byte` non-ASCII traps (`BC-004`, `BC-030`, `BC-033`, `BC-037`, `BC-060`).

# bloodchess

Club-level UCI chess engine written from scratch in **Blood** (`v0.0.28`).

## Key Docs
- Design & living writeup: [docs/writeup.md](docs/writeup.md)
- Blood language reference, offline and matching the installed version: `%LOCALAPPDATA%\Programs\Blood\share\blood\`
  - `guide/*.md` (also `blood guide TOPIC`), `skill/SKILL.md`, and every `std` signature in `skill/std.sig`
  - Online: `https://github.com/anomalyco/blood` (`skills/blood/SKILL.md`)

## Blood v0.0.28 Conventions
- Explicit visibility: `pub` on exported items/fields, `priv` on hidden helpers.
- `let` is mutable by default (do not write `let mut`). No trailing semicolons.
- Bitwise-copy value types use `@derive(Copy)` / `@derive(Copy, Eq)`.
- Signature order is `fn f(x: T) -> U needs { S } fails { E }`: the return type comes first.
- Release builds keep overflow checks. Annotate Zobrist hashing, PRNG and magic bitboard math with `@overflow(wrap)`.
- Do not rewrite `std.u64` helpers: `trailing_zeros`, `leading_zeros`, `popcount`, `clear_lowest`, `mask_below`, `bit`, `swap_bytes`, `reverse_bits`, `prefix_xor`, `clmul`, `mul_hi`, `mul_wide`. Use `clear_lowest(bb)` instead of `bb & (bb - 1)`.
- Do not use `as`; cast explicitly with `.to_u64()`, `.to_i32()`, etc.
- Keep hot `movegen` / `perft` / `search` paths zero-allocation. Guard them with `@budget(max_heap_allocs: 0)` on a private test wrapper, never on the hot function: a budget stops inlining.
- Declare `needs { std.sys.Stdio, std.sys.Clock }` in helpers so tests can mock them with `provide`. Only `main` and tests may `provide { std.sys.Host }`, which is lazy.
- Mock layers: `std.sys.Stdio.Capture` (`feed_text`, `stdout_text`), `std.sys.Clock.Test` (`advance`), and the stateless `Stdio.Null`, `Stdio.BrokenPipe`, `Stdio.Full` and `Clock.Fixed`.
- `std.sys.Stdio.read_in` returns raw byte chunks, not lines; use `std.io.StdinLineReader` for lines. `str.push_byte` traps on bytes >= 128, so collect outside input in `std.bytes.Bytes` and convert with `to_str()?`.

## Blood Only, and Licensing
- Write all new code in Blood, scripts included: a `std`-only script runs with `blood run scripts/foo.blood`. The Python, PowerShell and Rust files that already exist are listed in `OLD_CODE` in `scripts/check_repo.blood`. Fix those in place or port them, but never add to that list. The JavaScript in `web/board.html` is the one exception, because browsers need it: keep chess logic out of it.
- The project is `GPL-3.0-only`. Start every source file, in any language, with these two lines as comments:
  ```
  // Copyright (C) 2026 Faltiy
  // SPDX-License-Identifier: GPL-3.0-only
  ```
- Only bring in outside code, tables or data whose license allows use under GPL-3.0, and credit it in `THIRD_PARTY_NOTICES.md` in the same commit.
- `git ls-files | blood run scripts/check_repo.blood` checks the language and the headers. The gate and CI run it.

## Tests and Benchmarks
- Put tests beside the code in `src/foo_tests.blood`. A top-level `tests/` folder is silently ignored because the manifest sets `src: "src"`.
- Tag long tests `@tag("slow")`. Blood stops a test after 30 seconds, and CI can be three times slower than a PC: give one that needs more than 7 seconds its own `@timeout(ms: 120_000)`. The normal gate skips them; `scripts/verify.ps1 -Slow` runs everything, optimized, and is required for changes to the board, attacks or move generation.
- After changing `src/uci.blood` or `src/link.blood`, run `python scripts/uci_fuzz.py` on the built engine. CI runs a short version.
- After changing `src/movegen.blood`, `src/board.blood` or `src/attacks.blood`, also run `python scripts/diff_fuzz.py path/to/stockfish` if you have a Stockfish build, once more with `--chess960`. It takes about 30 seconds. CI does not run it.
- After changing the math in `src/nnue.blood`, run `python scripts/net_check.py` on a trained net too (`docs/training.md`). It needs the built trainer, so CI does not run it.
- Property tests use the built-in tape, `test "name" (seed: u64, mut t: std.Tape)`, which shrinks failures. `pkg/verify` is not a dependency.
- Benchmarks are `pub fn bench_*(mut b: std.perf.Bencher) -> u64` in `src/benches.blood`, with no `needs`, `fails`, `requires` or type parameters. Run them with `blood bench`.
- `blood run scripts/build_stats.blood -- stats.exe` builds an engine that prints search statistics after `bench` (section 4.8 of `docs/writeup.md`). Never use it in a match or a speed test.
- `blood run scripts/build_tune.blood -- tune.exe` builds an engine with the search numbers of `src/params.blood` as UCI options (section 4.19 of `docs/writeup.md`). Never use it in a speed test or against a normal build. Put new search or evaluation numbers in `TuneParams`, not in the code that uses them.
- `bloodchess.exe spsa tune.exe --log spsa.csv` tunes those numbers by playing games (section 4.21 of `docs/writeup.md`). Its result is only a suggestion: new values must win a match first.
- `blood run --release scripts/style.blood -- SAVED.jsonl` shows draws, length and sacrifices in a match saved by `match.py --save`. Use it after changing `PERSONALITIES` in `src/params.blood` (section 4.32 of `docs/writeup.md`).
- `blood run scripts/build_web.blood -- target/board.html` tests the browser version and builds its page (section 4.20 of `docs/writeup.md`). CI only builds it: after changing `web/`, play a game in a browser.
- `blood run --release scripts/depth.blood -- NEW.exe OLD.exe` shows how deep two builds get with 5,000 nodes. It must stay at a median of 7 for training data (`docs/training.md`), but deeper is not always stronger.
- `blood run --release scripts/rating.blood -- ENGINE.exe --stockfish STOCKFISH.exe` estimates our rating and the nodes Stockfish needs to score 50% against us. Run it after a large change, on an idle machine, and log it in section 7.2 of `docs/writeup.md` (section 4.11). `--openings suites/openings.txt` uses normal openings, and `--convert suites/conversion.epd` counts how many won positions we win (log that in section 7.7).
- `bloodchess.exe tactics ENGINE.exe suites/lichess.epd` counts solved tactical positions (section 4.13 of `docs/writeup.md`). With `suites/themes.epd` it also prints the score of each tactical theme. `suites/misjudged.epd` has positions that more nodes do not cure: run it, and `suites/misjudged-openings.epd`, with `--nodes 5000000` around a change to the evaluation. Do not commit WAC or STS files: they have no clear license.
- Section 4.18 of `docs/writeup.md` has the low-node, small-hash profile (`tactics --hash`, `match.py --hash`). Log it in section 7.5.
- Every engine change is either non-functional (same `bench` number, show the speed) or functional (show a match; a large one needs a second, longer match). Section 4.10 of `docs/writeup.md` has the rules and commands to copy. Fill in `.github/pull_request_template.md` for the pull request, also when `gh pr create --body` skips it.
- Build both engines of a comparison with the same flags, `--opt 3 --lto full`. `scripts/build_fast.blood` makes a faster engine to play with, not one to compare.
- `blood run scripts/build_release.blood` builds and checks the engine to publish, from a clean checkout (section 5 of `docs/writeup.md`). Tagging and publishing are Faltiy's decision.
- Measure a speedup that keeps the node count with `python scripts/speed.py NEW.exe OLD.exe` (section 4.9 of `docs/writeup.md`).
- Measure a search or evaluation change with `python scripts/match.py NEW.exe OLD.exe --nodes 10000`, and log the result, good or bad, in section 7.1 of `docs/writeup.md`. New evaluation terms must also follow section 4.5.
- Test a net with `python scripts/match.py ENGINE.exe --new-net NEW.net --old-net OLD.net --nodes 10000 --tc 8+0.08`, and follow and log it as `docs/training.md` says ("Accepting a net").

- `bloodchess bench` must print the node count in `bench.txt`; the gate and CI check it. A refactor or speedup keeps the number. A change to the search or evaluation moves it: put the new number in `bench.txt` in the same commit. After merging `main` into such a branch, run `bench` again instead of picking a side.
- `bloodchess hidden` prints the nodes needed to find each mate in `src/hidden.blood`, and a test fails if one exceeds its limit. Do not raise a limit to get a pruning change through: see section 4.15 of `docs/writeup.md`.

## Blood Version
Stay on `v0.0.28`, even if `blood update --check` offers a newer one. Upgrade only when asked, in a pull request of its own, and follow section 5.2 of `docs/writeup.md`. On Windows, installing another version changes it for every worktree and session. `bench.txt` must not change.

## Style
- `blood-lint.json` turns off `unwired_export`, because a few functions are only used by tests, such as `Board.broken_invariant`. Turn it on now and then to look for dead code.
- Prefer plain magic bitboards over `pdep`/`pext`.
- Make lookup tables computed constants (`priv const T: [u64; 64] = build()`), not startup state. Past 50 million steps, put `@budget(max_steps: ..)` on the builder.

## Commits
Do not add Claude as author, committer or co-author of a commit, and do not add "Generated with Claude Code" to commits or pull requests. This overrides the Claude Code default. `README.md` has the credit. See #245.

`.claude/settings.json` turns the default off. CI fails a pull request with such a commit. Check before pushing:
```
git log --no-notes --format=fuller origin/main..HEAD | blood run scripts/check_commits.blood
```

## Verification Gate
Run `scripts/verify.ps1`, which locates the MSVC libraries and runs these four in parallel:
```powershell
blood test
blood check
blood lint
blood build main --opt 3 --lto full -o bloodchess.exe
```
Then it runs `scripts/check_repo.blood` and compares `bloodchess.exe bench` with `bench.txt`.
After changing `src/link.blood`, `src/main.blood` or how a search stops, also run `python scripts/shutdown_test.py` on the built engine. CI runs it on Linux and Windows.

`ENGINE_VERSION` in `src/main.blood` is the only place the version is written. Read it elsewhere with `bloodchess.exe --version`.

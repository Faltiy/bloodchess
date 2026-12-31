# bloodchess

Club-level UCI chess engine written from scratch in **Blood** (`v0.0.27`).

## Key Docs
- Design & living writeup: [docs/writeup.md](docs/writeup.md)
- Blood language reference: `https://github.com/anomalyco/blood` (`skills/blood/SKILL.md`)

## Blood v0.0.27 Conventions
- Explicit visibility: `pub` on exported items/fields, `priv` on hidden helpers.
- `let` is mutable by default (do not write `let mut`). No trailing semicolons.
- Bitwise-copy value types use `@derive(Copy)` / `@derive(Copy, Eq)`.
- Annotate Zobrist hashing, PRNG, magic bitboard math, and `bb & (bb - 1)` with `@overflow(wrap)`.
- Use `std.u64.trailing_zeros`, `leading_zeros`, `popcount`, `swap_bytes`, `mul_hi` from `std/bits.blood`.
- Do not use `as`; cast explicitly with `.to_u64()`, `.to_i32()`, etc.
- Keep hot `movegen` / `perft` / `search` paths zero-allocation and guard them with `@budget(max_heap_allocs: 0)` tests.
- Declare `needs { std.sys.Stdio, std.sys.Clock }` instead of reading/writing global I/O directly so UCI tests can mock effects with `provide`.
- Prefer plain magic bitboards over `pdep`/`pext`.

## Verification Gate
Run `scripts/verify.ps1`, which locates the MSVC libraries and runs these four in parallel:
```powershell
blood test
blood check
blood lint
blood build main -o bloodchess.exe
```

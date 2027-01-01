# Net design

What the engine's nets look like, why their numbers cannot overflow, and what larger designs would cost. How to train, check and accept a net is in [training.md](training.md).

## The format in use

`src/nnue.blood` reads exactly one shape, `(768 -> width)x2 -> 1`:

- **Inputs:** 768 per player, one for each piece color, kind and square. Own pieces come first. Black sees the board turned over, so both players' first rank is the same. There are no king buckets, no left-right mirroring and no output buckets.
- **First layer:** for each player, a bias plus one column of `width` weights per piece. `width` is a multiple of 16 up to 1,024. Net 1 uses 128.
- **Activation (SCReLU):** `clamp(x, 0, QA)²`.
- **Output:** the half of the player to move comes first, then the other one, times `2 * width` weights.
- **Scales:** QA 255, QB 64, SCALE 400. All weights are `i16`.

The score in centipawns, with both divisions rounding towards zero:

```
sum   = Σ clamp(x, 0, QA)² * weight
score = (sum / QA + output bias) * SCALE * factor / (QA * QB * 1000)
```

The factor puts the scores of different nets on one scale ([Keeping one scale](training.md#keeping-one-scale)). At 1,000, which is a factor of 1, the score is exactly bullet's.

The file is little-endian. A 24-byte header comes before the weights:

| Byte | Content |
|---|---|
| 0 | `BCNN` |
| 4 | Format version, 2 |
| 6 | Width |
| 8, 10, 12 | QA, QB, SCALE |
| 14 | Factor in thousandths, 100 to 10,000 |
| 16 | xxh64 checksum of bytes 0 to 15 and the weights |
| 24 | `768 * width` input weights, `width` biases, `2 * width` output weights, 1 output bias |

**Trainer:** the weights have the order and rounding of bullet's `simple` example, at the commit fixed in `trainer/Cargo.toml`. `pack-net` checks bullet's `quantised.bin` and adds the header. Nets from `nnue-pytorch` are not supported.

**Version 1** had a zero instead of the factor. It still loads, with a factor of 1. The factor needed a new version because engines that know only version 1 do not look at those two bytes: they would play the net on the wrong scale without saying so. Now they refuse it.

**Any other shape needs a new format version.** An older engine then refuses the file instead of reading it wrongly.

## Why nothing overflows

bullet keeps every weight within ±1.98, multiplies it by its scale and rounds. `Net.parse` refuses anything larger, so these limits hold for every net that plays:

| Number | Largest | Type | Type's limit |
|---|---|---|---|
| Input weight or bias | 1.98 * 255 → 505 | `i16` | 32,767 |
| Output weight | 1.98 * 64 → 127 | `i16` | 32,767 |
| Output bias | 1.98 * 255 * 64 → 32,314 | `i16` | 32,767 |
| First layer: 32 pieces and a bias | 33 * 505 = 16,665 | `i16` | 32,767 |
| Activated input times weight | 255 * 127 = 32,385 | `i16` | 32,767 |
| One of 8 lanes of the sum, width 1,024 | 2,114,092,800 | `i32` | 2,147,483,647 |
| All lanes, and the scaling | More than `i32` | `i64` | — |
| The score at the largest factor | 16,263,920 | `i32` | 2,147,483,647 |

`src/nnue_tests.blood` checks this twice. One test works the table out from the constants, so it fails if QA, QB or the largest width changes without a new proof. Another runs nets made of the largest weights at four widths, with SIMD and in plain code with overflow checks.

Following a move takes pieces away before it adds any, so the sums on the way never hold more than 32 pieces either.

## King buckets and Finny tables

Not built. Without king buckets a king move changes two inputs like any other move, so there is nothing to speed up yet.

With king buckets, each region of king squares has its own 768 columns. When a king changes its region, all sums of that player must be worked out again. A Finny table makes this cheaper: it remembers the last sums for each region, and only the pieces that differ are updated. Stockfish has one and [credits the idea](https://github.com/official-stockfish/Stockfish/blob/master/src/nnue/nnue_accumulator.h) to the author of Koivisto. Ours would be:

- **Key:** player, mirrored or not, king bucket.
- **Entry:** `width` sums as `i16`, and the 12 piece bitboards they belong to. At width 128 that is 352 bytes, so 16 buckets with mirroring take 64 entries, or 22,528 bytes.
- **Start:** the biases and an empty board. Loading a net starts again from there.
- **Use:** compare the 12 bitboards, take away the pieces that are gone, add the new ones, and save both sums and bitboards. Removing first keeps the proof above.
- **Place:** inside `Tracker`, allocated once. The sums per ply stay as they are, because undoing a move must not touch the table.
- **Test:** equal to `Net.refresh` after every move of random games, as `tracker_tests.blood` does now.

**Output buckets** by number of pieces are simpler: only the output weights and bias repeat, one set is used per position, and the proof does not change.

## Threat and pawn-pair inputs

**Threat inputs** say "this piece attacks that one", for example "our queen on d1 attacks their knight on h5". **Pawn pairs** are two pawns on the same file or on neighboring ones. Both come on top of the piece inputs and do not replace them. The [nnue-pytorch guide](https://github.com/official-stockfish/nnue-pytorch/blob/master/docs/nnue.md) describes them as `Full_Threats` and `PP_3Wide`.

### Cost

The sizes are calculated for width 128. Threat and pawn-pair weights are `i8`, as in that guide, and the others `i16`.

| Inputs | Number | Weights | Active at most | Worked out again when |
|---|---|---|---|---|
| 768, in use | 768 | 196,608 bytes | 32 | Never |
| 768 with 16 king buckets | 12,288 | 3,145,728 bytes | 32 | The king changes its bucket |
| HalfKA, mirrored (`HalfKAv2_hm`) | 22,528 | 5,767,168 bytes | 32 | The king moves |
| + threats | + 59,808 | + 7,655,424 bytes | 256 | The king changes halves, if mirrored |
| + pawn pairs | + 4,560 | + 583,680 bytes | 120 | The same |

22,528 is 32 king squares times 11 kinds of piece (the kings share one) times 64 squares. 59,808 is [Stockfish's number](https://github.com/official-stockfish/Stockfish/blob/master/src/nnue/features/full_threats.h), which leaves out pairs that say the same, and 256 is the limit it uses. 4,560 is every pair of 96 pawn places, and 120 every pair of 16 pawns.

A piece that moves also opens and closes lines for others, so more inputs change per move. Counted on 2026-12-31 over the 13,771 moves of 100 `datagen` games (seed 1, 1,000 nodes per move):

| | Active, average | Active, most | Changed per move, average | Changed, most |
|---|---|---|---|---|
| Pieces | Not counted | 32 | 2.2 | 4 |
| Threats | 18.4 | 60 | 5.4 | 27 |
| Pawn pairs | 12.1 | 39 | 1.1 | 15 |

The threats here are all attacks on any piece, also those Stockfish leaves out, so its scheme changes fewer. These are moves that were played; a search also tries worse ones. 27% of them were king moves, the ones for which HalfKA needs its Finny table.

So all three together change about four times as many columns per move as today. Finding out which attacks changed is extra work, and new code in the hot path. Its time is not known until it is built.

**The overflow proof would not hold as it is.** With 256 threats and 120 pawn pairs at the `i8` limit of 127, a sum could reach 16,665 + 376 * 127 = 64,417, too much for `i16`. The trainer would have to keep these weights within ±42 (16,665 + 376 * 42 = 32,457), or a smaller number of active inputs must be proven.

### Benefit, as others measured it

| Engine | Change | Result in Elo |
|---|---|---|
| [Stockfish](https://github.com/official-stockfish/Stockfish/commit/8e5392d79a36aba5b997cf6fb590937e3e624e80) | Threats added to HalfKA | Passed its short and long tests. 13.9 ± 1.9 on ARM |
| [Ferrook](https://github.com/ferrook/ferrook/pull/14) | Threats and pawn pairs, into 128 of 512 units | 22 ± 7 at `8+0.08`, 39 ± 9 at `40+0.4`, with the same data |
| [Berserk](https://github.com/jhonnold/berserk/pull/604) | Pawn pairs added to threats | 1.9 ± 1.7 at `60+0.6` |

All three already had king buckets. We have neither those nor a large dataset, so these gains are no forecast for us.

### Decision

Keep `768 -> 128` until a net beats the classical evaluation (#168). Then go one step at a time, each with its own match on the clock:

1. **More width and output buckets.** They need no new update code.
2. **King buckets with mirroring and a Finny table.** Start with few: each bucket gets only a part of the data.
3. **Threats,** if a profile leaves room for about 3.5 times as many changed columns as pieces alone. Train with the smaller weight limit, and compare with a net from the same data and recipe without threats.
4. **Pawn pairs,** last. They change little per move, but the one separate measurement above is small.

Two small layers after the first come between steps 2 and 3. The full order, with the data others needed, is in [training.md](training.md#after-width-512).

Steps 2 to 4 need more data than step 1, because they have many times as many input weights to learn.

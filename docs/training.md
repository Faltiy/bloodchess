# Training plan

**Decision:** the engine learns its evaluation from its own games. We start with a small neural net (NNUE), trained on the dev PC with [bullet](https://github.com/jw1912/bullet) and run by our own Blood code. No outside games, scores or weights are used (BC-101, #101).

Search is not trained. It stays hand-written, and its margins are tuned later by playing games (BC-090, #90).

## The loop

1. **Play.** The engine plays itself at 5,000 nodes per move from random openings, saving each move, its score and the game result. `Limits.for_training` in `src/search.blood` sets the limit: the depth in progress is finished, so a move can take more than 5,000.
2. **Check.** Every file is replayed and summarized before use.
3. **Train.** bullet fits the net to a mix of search score and game result, on the GPU.
4. **Test.** The new net plays the old one. Only a win in games counts, not a lower loss. See [Accepting a net](#accepting-a-net).
5. **Repeat** with the better net playing the games.

## Order of work

| Step | Issues | Done when |
|---|---|---|
| 1. Finish the core search | #43, #44, #129, #46, #48, #51 | 5,000 nodes gives useful depth (#161) |
| 2. Be able to measure strength | #39, #57, #72, #169 | One command tests two versions |
| 3. Tapered evaluation, the first teacher | #54 | It beats the current evaluation |
| 4. Make data | #159, #160, #91, #162, #163 | 20 to 50 million checked positions |
| 5. Trainer | #164 | It trains on a small file |
| 6. Run nets in Blood | #165, #92, #166, #167 | Exact match with the trainer |
| 7. Net 1 | #168 | It beats the tapered evaluation |
| 8. Improve | #170, #171 | Each round wins its test |

Steps 5 and 6 need only a small test file, so they can run alongside steps 1 to 4. The specification in BC-092 (#92) comes before the code in BC-066 (#66), although the backlog lists them the other way round.

**Why step 1 is first.** On 2026-12-30 (`4000e37`), over 180 positions, 5,000 nodes reached a median depth of only 3, and 41 positions got no further than depth 2. A net trained on that would learn from weak answers.

**Step 1 is done (BC-144, 2026-12-31).** `blood run --release scripts/depth.blood -- bloodchess.exe` measures it: 180 positions after 8 to 40 random moves, and 180 from the engine's own games, each with an empty table.

| Engine | Nodes | Random positions: median, mean | Own games: median, mean |
|---|---|---|---|
| `0aa64a2`, before | 5,000 | 5, 4.95 | 5, 4.92 |
| BC-144 | 5,000 | **7**, 6.67 | 6, 6.40 |
| `0aa64a2`, before | 20,000 | 7, 7.12 | 7, 7.07 |
| BC-144 | 20,000 | 10, 9.80 | 10, 9.88 |

The goal of 7 is for the random positions, as in the first measurement. Real games are about a quarter of a ply harder and still have a median of 6. The 7 also held on two sets of 400 other random positions (`--seed 2` and `3`), and every position finished depth 1. The few that stop at depth 2 have a forced mate, which ends the search.

Depth alone proves little: several changes that searched deeper lost games. Measure depth and play a match, see the log in section 7.1 of `docs/writeup.md`.

## Net 1

| | Choice | Reason |
|---|---|---|
| Shape | `(768 -> 128)x2 -> 1`, SCReLU | bullet's own starting point. Bigger designs need more data |
| Numbers | `i16`, QA 255, QB 64, SCALE 400 | bullet's `simple` example, and its products fit `i16` |
| Size | 98,689 weights, about 193 KB | Compiled into the engine, see [Loading a net](#loading-a-net) |
| Final sum | `i64` | `i32` can overflow after scaling, and Blood traps on that |
| Data file | viriformat | bullet reads it directly, at 4 bytes per move |
| Held back | 5% of games | Splitting by position would leak near-copies |

The exact format, the proof that nothing overflows and larger designs are in [nnue.md](nnue.md).

A Blood prototype of the SIMD output layer (`std.simd.i16x16`) matched plain code on 2,000 random inputs and on the worst case. Its speed has not been measured.

## Training a net

`trainer/` is a small Rust program that uses bullet at commit `43e36092f8d659da15de82e9c7c2267bda48afdb`, fixed in `trainer/Cargo.toml` and `Cargo.lock`. It is not part of the engine, and neither the gate nor CI builds it. Do not share built copies: bullet builds in GPL and AGPL crates, see [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).

**Setup on Windows**, once:

```powershell
winget install --id Rustlang.Rustup -e
winget install --id Nvidia.CUDA -e --version 13.3
```

- The CUDA version must not be newer than the one the graphics driver supports, which `nvidia-smi` shows at the top right. Plain `winget install` takes the newest.
- The Visual Studio C++ tools are needed too, as for the engine.
- Open a new terminal afterwards, so that `CUDA_PATH` and `PATH` are set. `trainer/rust-toolchain.toml` picks the Rust version by itself.

**Build and train**, in the folder `trainer`:

```powershell
cargo build --release --locked
.\target\release\trainer.exe D:\data\set1\seed-1.vf D:\data\set1\seed-2.vf --name net1
..\bloodchess.exe pack-net checkpoints\net1-40\quantised.bin net1.net
```

Without arguments the trainer lists its options. The defaults are those of bullet's example: 40 superbatches of 6,104 batches, each of 16,384 positions. Several files are mixed game by game.

**To compare a data file with bullet's own reader**, build its tool and count. Games and positions must equal those of `check-data`:

```powershell
cargo install --locked --git https://github.com/jw1912/bullet --rev 43e36092f8d659da15de82e9c7c2267bda48afdb bullet-utils --root tools
.\tools\bin\bullet-utils.exe viribinpack count D:\data\set1\seed-1.vf
```

### Held-back games

bullet cannot measure the loss on games it does not train on: at this commit its `test_set` setting only prints a warning. The loss it shows is on the training data and cannot reveal overfitting. So our own engine does it:

```powershell
.\bloodchess.exe split-data seed-1.vf seed-1-train.vf seed-1-held.vf
.\bloodchess.exe net-loss held.vf net1-10.net net1-20.net --result-weight 0.75
```

- **`split-data`** copies 5% of the games to the second file and the rest to the first, byte for byte. The start position decides, so games from the same opening stay together, in any file and any order. Train only on the first. Files of games can be joined with `copy /b`.
- **`net-loss`** has one row for the classical evaluation and one for each net from `pack-net`. Give the result weight that the net was trained with. The first column is bullet's loss, on the positions that the trainer keeps. The others compare with the game result alone and the search score alone, and only these can be compared between nets with different result weights.
- **When to stop:** compare the checkpoints of one training. If the loss on the held-back games rises while bullet's own falls, the net is learning its games by heart: take the earlier checkpoint.

A lower loss still does not mean stronger play. Only games decide, see [Accepting a net](#accepting-a-net).

**Smoke test** on 2026-12-31, RTX 3060, other programs running: 900 games at 1,000 nodes per move, 113,625 positions of which 70,036 are kept. bullet counted the same games and positions as `check-data`.

| | Result |
|---|---|
| Length | 10 superbatches of 1,024 batches, 168 million positions, 39 s |
| Loss | 0.0036 in the first superbatch, 0.000027 in the last |
| Speed | 3.7 to 6.6 million positions per second |
| GPU memory | Less than 0.5 GB |
| `quantised.bin` | 197,440 bytes, as expected for width 128. `pack-net` and `EvalFile` accept it |
| Largest weight | 304 of at most 505 in the first layer, 41 of at most 127 in the second |

A loss this low means the net has learned 70,036 positions by heart, so this net is not for playing. Still, worked out with a separate script, it gives both colors the same score in mirrored positions, about 860 for an extra queen and 410 for an extra knight. So pieces, colors and squares are in the order we expect.

## Loading a net

**Decision (BC-148):** the net we ship is a `const` array inside the engine, so a release stays one file that needs nothing beside it. The UCI option `EvalFile` loads another net from a file, to test two nets without rebuilding.

Measured on 2026-12-31 on the dev PC at `2d687f8`, with made-up weights: one `blood build main` each, and the median of 41 runs of `uci` and `quit`. Other programs were using the whole CPU, so small differences in time mean nothing.

| Net inside the engine | Build | Size of the exe | Start to exit |
|---|---|---|---|
| None | 7.4 s | 1,799,680 bytes | 17.2 ms |
| Width 128 | 7.8 s | 1,997,312 bytes | 15.5 ms |
| Width 256 | 8.5 s | 2,194,432 bytes | 15.8 ms |

So a compiled-in net costs its own size, about a second of building at width 256, and no measurable startup time.

**Net files.** bullet's `quantised.bin` does not say what it holds, so a net of another width or scale could load and just play badly. Turn it into our format first:

```powershell
.\bloodchess.exe pack-net quantised.bin net1.net
```

This works out the width from the size and adds a header with the format version, width, QA, QB, SCALE, a factor of 1 and a checksum (layout in `src/nnue.blood`). Widths are multiples of 16 up to 1,024. Then, over UCI:

```
setoption name EvalFile value C:\nets\net1.net
```

The engine answers with an `info string`. If the file is missing, cut off, damaged or made for other settings, it says why and uses the classical evaluation, even if a good net was loaded before. `<empty>` removes the net.

Files with weights larger than training can produce are refused too: 505 in the first layer, 127 in the second and 32,314 for the last bias. With these limits no sum can overflow, at any width up to 1,024.

**A loaded net plays.** The search judges every position with it instead of the classical evaluation, except a bare king against enough to mate it (section 7.7 of `docs/writeup.md`) or against a single pawn that wins (section 4.34), and `eval` also shows its score, as `Net: ` and centipawns for the side to move. `Raw net: ` is the same without our own rules, such as those for bare kings and blocked positions, and is what `net_check.py` compares. Loading or removing a net clears the hash table, because the two kinds of score do not mix. `bench` still uses the classical evaluation, and so does `datagen` without `--net` (see [Playing with a net](#playing-with-a-net)).

## Keeping one scale

The margins of the search are in centipawns. A net whose scores are 30% larger changes what all of them mean, so a good net can look bad. Before its matches, put every new net on the scale of the best one:

```powershell
.\bloodchess.exe scale-net net2.net net2-scaled.net --like net1-scaled.net
```

Without `--like` the scale is that of the classical evaluation. Use that for net 1, because today's margins belong to it.

- **What it does:** both score the same 1,000 positions, and the new net gets the factor that makes the average absolute score the same. It then measures the result again. If that is more than 5% off, or the factor is not between 0.1 and 10, it writes nothing and exits with 2.
- **The factor is stored in the net file,** in thousandths. The weights do not change. A factor in the `--like` net counts too, so the scale is handed on from net to net.
- **Positions:** `src/scale_positions.blood`, two from each of our own games. Do not change them: factors measured on other positions cannot be compared.
- **Mate scores:** the search limits every net score to 28,000 either way (`eval.adjust`), and mates start beyond that. A test searches with the highest and lowest scores any net can give, at the largest factor.
- **Exactness:** `net_check.py` packs the net itself, with a factor of 1, so it still compares with bullet's own numbers.
- **Search margins** are tuned again (#90) only after a net is accepted.

**Not tested on trained nets.** There is none yet (#168). The tests use made-up nets, so the 5% between two real nets is still to be shown (#170).

## Following moves

A move changes two to four of the net's 768 inputs, so `src/tracker.blood` works the first layer out from the position before instead of from nothing. It keeps one row of sums per ply, so undoing a move costs nothing. A move is only written down at first, and the sums follow when a score is needed.

The tests compare the sums with a full rebuild after every move and every undone move, for each kind of move and in random games. They also check that whole searches visit the same number of positions either way.

CPU time per position searched, on the dev PC on 2026-12-31: 5 positions of 300,000 nodes each, median of 14 alternating runs with other programs running. The net has width 128 and was trained on 900 games:

| | Time | Positions per second |
|---|---|---|
| Classical evaluation | 526 ns | 1.90 million |
| Net, following moves | 568 ns | 1.76 million |

So a net costs about 8% more per position (0.98 to 1.16 times between runs). The two search different trees, so this is not the cost of the evaluation alone.

## Checking the math

`src/nnue.blood` has the net's math twice: `evaluate` with SIMD, and `evaluate_plain` one number at a time with overflow checks. Both must give the same score, to the centipawn, as the integer code in bullet's example. `trainer/src/bin/reference.rs` holds that code and takes its inputs from bullet's own `Chess768`.

- **In every test run:** 1,000 positions with a made-up net, against scores saved in `src/nnue_reference_tests.blood`. Half are from random games with either side to move, and half are their color-swapped twins.
- **For every new net,** from the main folder:

```powershell
python scripts/net_check.py bloodchess.exe trainer/target/release/reference.exe --net trainer/checkpoints/net1-40/quantised.bin
```

On 2026-12-31 all 1,000 scores were equal for the made-up net and for one trained on 900 games.

Speed for one middlegame position at width 128, from `blood bench` on the dev PC with other programs running:

| | Time |
|---|---|
| Classical evaluation | 0.14 µs |
| Net with SIMD, from nothing | 0.64 µs |
| Net one number at a time | 20 µs |

## Making a dataset

```powershell
.\bloodchess.exe datagen games.vf --seed 1 --games 10000
```

- **Stopping and continuing:** stop it at any time. The same command goes on after the last complete game, and the finished file is the same as from a run without a break. `--games` counts the whole file.
- **Several processes:** use the script below. Each file gets its own manifest, with its seed and number of games.
- **A rebuilt engine** with a different search or evaluation cannot continue an old file, and says so. Start a new one. The same goes for another net.
- **Openings:** 8 to 12 random moves. An opening is dropped if the first search scores it beyond 300 centipawns.
- **End of a game:** by the rules, or early when the result is clear. That means a score of at least 1,500 for the same side 6 moves in a row, or, from move 40, scores within 10 of zero 12 moves in a row. Moves of both sides count.
- **All positions are stored**, including noisy ones. The format needs every move, and the trainer's filter skips captures and checks.

`--nodes` changes the 5,000 nodes per move.

### The manifest

`datagen` writes `games.vf.manifest.json` next to the games (#101). Keep the two files together. It has:

- **The engine:** name, version and the commit it was built from. The engine cannot know its commit, so give it: `--commit (git rev-parse HEAD)`, or `-Commit` for the script. Build from a clean checkout of that commit first. Without it the manifest says `null`, and such data must not train a net that we publish. A later run of the same file keeps the commit.
- **The settings:** seed, number of games, nodes per move, hash size, the rules for openings and for ending games early, and the evaluation, with the SHA-256 of the net if one played.
- **The filter:** the kinds of position that the trainer must leave out. The file itself holds all positions.
- **The result:** the SHA-256 of the file. `complete` is `false`, and the number of games and the SHA-256 are `null`, until the run has played all its games.

### Where data and weights may come from

- **Games:** only from `datagen`, so every score is from this engine's own search. No outside games, scores, opening books, tablebase scores or weights.
- **Weights:** a net starts from random weights, or from one of our own nets. Nothing is copied or distilled from another engine's net.
- **Records:** keep with every net the manifests of its data, the `check-data` reports, the trainer's commit, its settings and the SHA-256 of the net.

**The bootstrap loop** (optional after the first net):

1. The classical evaluation, which starts from the PeSTO tables (`THIRD_PARTY_NOTICES.md`), plays data set 1. That set is from `d782ae4`, before the weights were fitted (BC-063).
2. Data set 1 trains net 1. It must pass "Accepting a net".
3. Net 1 plays data set 2, with `--net`. The manifests name its SHA-256, so the chain can be followed back to step 1.
4. Data set 2 trains net 2. It must beat net 1 in the same test. If it does not, keep net 1 and stop.

### Playing with a net

```powershell
.\bloodchess.exe datagen games.vf --seed 1 --games 10000 --net net1.net
```

The file comes from `pack-net`, as for `EvalFile`. The first line of the output gives its SHA-256, which the manifest also has, or says that the classical evaluation plays. If the net is missing or damaged, `datagen` says why, plays no games and exits with 2. It never uses the classical evaluation instead.

**The numbers below are from a made-up net**, the one of `scripts/net_check.py`. Its weights are random, so it plays badly and its scores mean nothing. They show that the tools work, not what a trained net does. Measure them again with the first real net.

Measured on 2026-12-31 on the dev PC under Linux (WSL), 5,000 nodes per move:

| | Classical evaluation | Made-up net, width 128 |
|---|---|---|
| Positions per second of CPU time, one process | 435 (377 to 457) | 388 (338 to 399) |
| Games ended early | 103 of 150 (69%) | 140 of 150 (93%) |
| of these, as won | 81 | 137 |
| of these, as drawn | 22 | 3 |

- **Speed:** median and range of 4 alternating runs with seed 1, 15 games without and 25 with the net. Other programs were using the whole CPU, so this is CPU time, not the time on the clock as in the table further down. The two play different games, so this is not the cost of the net alone.
- **Games ended early:** seeds 11 to 13, 50 games each. `datagen` now prints both counts with its progress, for the games of that run.
- **The limits still have to be checked for a real net (#170):** 1,500 for a won game, 10 for a drawn one and 300 for an opening are in centipawns of the classical evaluation. Put the net on that scale first with `scale-net` ([Keeping one scale](#keeping-one-scale)). If its share of games ended early is far from the classical one, look at these limits before making a large dataset.

### Several processes at once

```powershell
powershell -ExecutionPolicy Bypass -File scripts/datagen.ps1 D:\data\set1 -GamesPerFile 10000 -Processes 5 -Seed 1
```

This runs five engines below normal priority, so the PC stays usable. They write `seed-1.vf` to `seed-5.vf`, 10,000 games each. Every 30 seconds it prints the games, positions per second and disk use. The engines report every 100 games, so the numbers move in steps.

- **Stopping and continuing:** press Ctrl+C at any time. The same command goes on, as above. More games or more processes may be asked for later; with fewer processes, the other files are left as they are.
- **The engine is copied into the folder** on the first run, and later runs use that copy. So rebuilding the engine does not stop a dataset from being continued. A new engine needs a new folder.
- **With a net:** add `-Net C:\nets\net1.net`. The net is copied into the folder too, as `datagen.net`, and that copy plays. Later runs use it even without `-Net`. Another net needs a new folder, and the script says so.
- **If only the script is killed**, for example in Task Manager, the engines go on. The script then refuses to start again on their files until they are done or ended.

Speed on the dev PC, measured on 2026-12-31 with the engine at `5208434`, 5,000 nodes per move and 100 games per process. One run each, with no other matches running:

| Processes | Positions per second | Compared with one |
|---|---|---|
| 1 | 290 | 1.0 |
| 5 | 1,102 | 3.8 |
| 10 | 1,727 | 6.0 |

These count all positions, before filtering, over the whole run including its start and end. Ten processes are the fastest, but they use nearly the whole CPU (6 cores, 12 threads), so the default is five.

## Checking a dataset

```powershell
.\bloodchess.exe check-data games.vf
```

This prints a report and saves it as `games.vf.report.txt`. Keep that file with the dataset. Its SHA-256 must be the one in the manifest. The exit code is 0 if the file may be used, 1 if it may not, and 2 if it could not be checked.

A file is rejected for:

- **Damage:** a cut-off game, an impossible position or an illegal move. The report gives the byte where the good games end.
- **A wrong result:** the last position is mate, stalemate or a draw by the rules, and the stored result differs. A game stopped earlier may have any result.
- **Scores that do not point to the winner.** For each won game, the check asks whether most scores of at least 100 centipawns favored the winner. At least two thirds of the games must agree. White and Black to move are judged separately, because storing scores from the mover's side turns only Black's around. Fewer than 20 such games is too few to judge: the file passes, and the report says so.

"Kept" positions follow the default filter of bullet's viriformat loader: from move 9 on, no mate scores, at least 4 pieces, no capture or promotion played, and not in check. The trainer uses this filter too. If you change it in `trainer/src/main.rs`, change `skip_reason` in `src/dataset.blood` to match.

Datasets stay outside git: `*.vf` and `*.report.txt` are ignored.

## Hardware and time

Dev PC: Ryzen 5 5600X (6 cores), RTX 3060 12 GB, 32 GB RAM, about 960 GB free disk.

- **Data:** five processes make about 1,100 positions per second at 5,000 nodes per move (measured below). If half survive filtering, 50 million take roughly 25 hours, or 16 with ten processes. Stronger pruning or slower evaluation will change it.
- **Disk:** about 4 bytes per move, so 100 million moves is about 0.4 GB.
- **Training:** about 4 to 6 million positions per second, so the full default schedule of 4 billion positions should take 11 to 17 minutes (see [Training a net](#training-a-net)).
- **Installed:** Rust 1.101.0 through rustup, and the NVIDIA CUDA Toolkit 13.3.

## Tuning the classical evaluation

```powershell
.\bloodchess.exe tune games.vf
```

This fits the evaluation weights (`src/params.blood`, and the piece-square tables in `src/eval.blood`) to the results of training games, known as Texel tuning (BC-112). It only suggests: it writes `games.vf.weights.txt`, with every weight before and after, and changes nothing in the engine. New weights are a functional change and must win a match, see section 4.10 of `docs/writeup.md`. Files from `datagen` can be joined into one, since a file is just games one after another.

- **Positions** are those the trainer would keep, see [Checking a dataset](#checking-a-dataset).
- **Split by game:** a fifth of the games are held back for validation and never fitted. The start position decides, so games from the same opening stay together, in any file and any order.
- **`K`** turns a score into an expected result, `sigmoid(score * K / 400)`. It is solved first, for the lowest validation error with the engine's weights, and then stays.
- **Regularization:** moving a weight to the end of its range adds 0.0001 to the error, and halfway a quarter of that. So a weight that few positions use stays where it is.
- **Ranges:** 60 centipawns either way for piece values, 30 for squares and passed pawns, 15 for isolated pawns and rook files, 3 for mobility and king distance. Only squares may go below 0. The output marks weights at their limit.
- **Log:** the mean squared error of both parts for every epoch. After 10 epochs without a lower validation error it warns and stops. The weights are always those of the epoch with the lowest one.

The exit code is 0 if the weights fit the held-back games better, 1 if not, and 2 if it could not try. The validation games choose `K` and the epoch, so their error is slightly too kind.

**Trial** on 2026-12-31, 3,000 games at 1,000 nodes per move (`--seed 162` and `--seed 112`, 1,500 each), in 2 s:

| | Training | Validation |
|---|---|---|
| Games, positions | 2,458, 207,399 | 542, 43,693 |
| Error with the engine's weights, `K` 2.0172 | 0.0893965 | 0.0928688 |
| Best epoch, 48 | 0.0871197 | 0.0923141 |
| Stopped at epoch 58 | 0.0871148 | 0.0923239 |

With a tenth of the penalty the best validation error was 0.0925602, so the penalty stays. No match was played and no weight was changed.

**The weights in the engine** (BC-063) are from 2027-01-02: 10,262 games at 5,000 nodes per move, played by `8a2f5e7` with seeds 631 to 634 in 15 minutes on 4 cores. The SHA-256 of the four files joined in that order is `51ab3664…a42d`. The fit took 5 s.

| | Training | Validation |
|---|---|---|
| Games, positions | 8,200, 724,537 | 2,062, 179,226 |
| Error with the old weights, `K` 2.4710 | 0.0839462 | 0.0820583 |
| Best epoch, 35 | | 0.0815085, and 0.0815415 in whole centipawns |

- No weight reached the end of its range. Knights and bishops gained most, 19 and 29 centipawns in the middlegame, and passed pawns now count more in the endgame on the first ranks and less on the last.
- The weight for having the move, the prices in `VALUES` and what drives a bare king are not fitted.
- The three matches are in section 7.1 of `docs/writeup.md`.

**The danger to the kings** (BC-107) is a square, not a sum of weights times counts, so `tune` leaves its numbers alone. They were fitted once, on 2027-01-02, with a throwaway script that is not in the repository: 10,000 games at 5,000 nodes per move, played by `b524748` with seeds 1071 to 1074 (SHA-256 of the four files joined in that order: `9bf6580b…338b`). The other weights stayed as they were, and the same fifth of the games was held back: 174,146 of 886,099 positions.

| Counted near the enemy king, squared, `K` 2.5 | Validation error |
|---|---|
| Nothing, the engine before | 0.0810429 |
| Attacking pieces | 0.0808638 |
| Attacking pieces, weak squares and the pawns in front | 0.0807745 |
| Attacking pieces, weak squares and safe checks | 0.0807228 |
| All of these, as in the engine, before rounding | 0.0806814 |
| The same in whole quarters, at most 150 for each side | 0.0806688 |

Pawns two ranks ahead of the king, files without pawns, and safe checks by a bishop added next to nothing and were left out.

## Why not something else

- **More tuning of the classical evaluation (Texel, #63):** done once, for about 9 Elo, see [above](#tuning-the-classical-evaluation). More of it is useful only if the net fails. The new terms in #55, #106, #107, #115 and #136 would mostly be replaced by net 1.
- **Stockfish's trainer (`nnue-pytorch`):** GPL-3.0, a 30 to 60 GB container, and built around far larger nets and datasets.
- **AlphaZero-style learning with tree search:** needs far more games and GPU time than one PC has, and a different search.
- **Public Stockfish or Lc0 data:** a faster start, but it breaks the own-data rule in #101.

## Accepting a net

Lower loss does not mean stronger play, so only games decide. Every net plays two matches against the current best, which is the classical evaluation until a net beats it:

```powershell
python scripts/match.py .\bloodchess.exe --new-net net2.net --old-net net1.net --nodes 10000 --tc 8+0.08
```

Leave out `--old-net` to play against the classical evaluation. Both sides run the same exe, and the match breaks if a net does not load.

| Match | Question | Counts |
|---|---|---|
| 10,000 nodes per move | Does the net know more? | For information. It explains a loss on the clock |
| `8+0.08` | Is it still better at its real speed? | **This one decides** |

1. Before the matches, run `net_check.py` on the net (see [Checking the math](#checking-the-math)). A net that Blood scores differently from the trainer is not tested. Then run `scale-net`, play with the file it writes, and log its factor.
2. Use the match settings as they are: `--elo0 0 --elo1 10`, 5% error each way, 16 MB of hash. Choose the seed before the first game, and do not repeat a lost match with another one.
3. Play the timed match on an idle PC, with no more games at once (`--concurrency`) than the CPU has cores. Losses on time (`time forfeit` in the output) mean the PC was too busy: play it again.
4. The net is accepted only if the timed match ends with `ACCEPTED`. `UNDECIDED` is not enough.
5. Log every net below, rejected ones too. The script prints the SHA-256 of both nets and, for the timed match, their speed. Keep the files of rejected nets until the next one is accepted.
6. An accepted net that becomes the engine's own evaluation changes the `bench` number. Put the new number in `bench.txt` in the same commit. A net loaded with `EvalFile` does not change it, because `bench` uses the evaluation inside the engine.
7. To pick one of several nets, such as those with different result weights (#168), compare them with `--nodes` only. The pick then plays both matches with a new `--seed`, because the best of many looks better than it is.

What a result means:

| Fixed nodes | `8+0.08` | Next step |
|---|---|---|
| Better | Better | Accept |
| Better | Not better | It knows more but is too slow. Make it faster or smaller |
| Not better | Not better | Look at the exactness check, the dataset report, the amount of data, then the settings |
| Not better | Better | Accept, but first check the speeds: the gain comes from there |

Then look at what the net still misjudges, on the same file as the baseline in section 7.3 of `docs/writeup.md`, and log the table there. For net 1 the question is whether it is less careful in endgames than the classical evaluation (#323):

```powershell
.\bloodchess.exe eval-report report.vf --net net1-scaled.net
```

After accepting a net or new evaluation weights, fit the win, draw and loss chances again (section 4.25 of `docs/writeup.md`).

## After width 512

The plan for the nets after #171 (BC-178, #267). Nothing here is built. Each step is one change and one net.

**Where it leads.** Four strong engines have ended up with almost the same design. Read in their source on 2027-01-01:

| Engine | King buckets | Other inputs | Width | Layers after it | Output buckets |
|---|---|---|---|---|---|
| [Obsidian](https://github.com/gab8192/Obsidian/blob/720614a61ed6201037516d555f0bd2f7e5aeae3c/src/nnue.h) | 13 | None | 1,536 | 16, 32 | 8 |
| [Reckless](https://github.com/codedeliveryservice/Reckless/blob/01a2f98cbddfcb7b59e236678736174ad2afd624/src/nnue.rs) | 10 | Threats | 768 | 16, 32 | 8 |
| [Caissa](https://github.com/Witek902/Caissa/blob/bb687ccc66d907baabf9410637685a49b54da76a/src/backend/PackedNeuralNetwork.hpp) | 32 | Threats, pawn pairs | 768 | 16, 32 | 8, each with and without queens |
| [Viridithas](https://github.com/cosmobobak/viridithas/blob/54570e291018ecf3b9f3fee87c46a228f94e1a49/src/nnue/network.rs) | 16 | Threats, pawn pairs | 1,024 | 32, 32 | 8 |

**The order:**

| Step | Change | Needs first | Positions [Hobbes](https://github.com/kelseyde/hobbes-chess-engine/blob/d88f0038ea2c2bf7bfd1c6d39a59e0f739f9ecc6/network_history.txt) had for it |
|---|---|---|---|
| 1 | Finish #171: output buckets, mirrored king, width up to 512 | Net 1 (#168) | 115 million at width 128, 210 at 256, 310 at 384, 900 at 512 |
| 2 | King input buckets, 4 at first | A Finny table ([nnue.md](nnue.md#king-buckets-and-finny-tables)) | 1.7 billion with 4 buckets at width 1,024. The net before, without buckets, had 1.2 billion |
| 3 | Two small layers after the first, 16 and 32 wide | Step 4 planned with it, see below | About 28 billion, at width 1,280 |
| 4 | Skip zeros in the first of these layers | Step 3. The net stays the same | None: a speedup, not a new net |
| 5 | Threats, then pawn pairs, as two nets | The smaller weight limit in [nnue.md](nnue.md#threat-and-pawn-pair-inputs) | About 37.5 billion for its first net with threats (`hobbes-45`), about 40 billion for pawn pairs (`hobbes-47`) |

**How to read the data column.** Hobbes trains only on its own games, as we do ([README](https://github.com/kelseyde/hobbes-chess-engine/blob/d88f0038ea2c2bf7bfd1c6d39a59e0f739f9ecc6/README.md)). The counts are what its log says it used, not the least that would have worked, and the log does not say whether they are before or after filtering. For steps 3 and 5 they are the sum of the sets listed for the first training stage. So they are a guide and no rule. We plan 20 to 50 million for net 1, less than half of what Hobbes had at the same width. If net 1 disappoints, try more data first.

**Our own limit is making the data.** At the 1,100 positions per second under [Hardware and time](#hardware-and-time), with half surviving the filter, 900 million take about 19 days and 1.7 billion about 36. The 28 to 40 billion of steps 3 and 5 would take about 1.6 to 2.3 years on this PC. Those steps need many more positions per second, more PCs, or proof that less data is enough.

**What to expect of step 3.** Hobbes logged 42.6 ± 11.6 Elo at 20,000 nodes and 9.0 ± 4.7 at `8+0.08` (`hobbes-39`). So most of the gain was lost again on the clock. The same net also got its first 8 output buckets and multiplied pairs of first-layer outputs, so the layers alone did not earn all of it. Later changes to the layers add to this number and are not in it.

**Notes on the steps:**

- **Step 2:** bullet's [`3_input_buckets.rs`](https://github.com/jw1912/bullet/blob/43e36092f8d659da15de82e9c7c2267bda48afdb/examples/progression/3_input_buckets.rs) has the training side: mirrored king buckets, and a shared set of input weights that is added to each bucket, so that rare buckets learn from all positions. Two weights are then added into one, so the trainer must clip both at 0.99 to stay within our limit of 505. The example does.
- **Step 3:** the training side is [`4_multi_layer.rs`](https://github.com/jw1912/bullet/blob/43e36092f8d659da15de82e9c7c2267bda48afdb/examples/progression/4_multi_layer.rs), at width 1,024. It multiplies the first half of each player's outputs by the second half. The weights of the first small layer are `i8`, and the later layers are `f32`. The example says its file order is not the one for fast code.
- **Overflow in step 3:** two products of a full `u8` (255) and an `i8` of 127 add up to 64,770, too much for `i16`. Reckless and Caissa shift the multiplied outputs right by 9 bits, so they are at most 127, and two products at most 32,258. Write the proof for our format before the code.
- **`f32` in step 3:** "exactly the same score" then also depends on the order of the additions. Decide this in the format: a fixed order, or integers.
- **Step 4 has not been measured here.** Section 4.17 of [writeup.md](writeup.md) found that skipping zeros does not pay, but for a layer with one output, where a skipped register saves a few instructions. Here each group of 4 inputs feeds 16 outputs or more, so a skipped group saves much more. All four engines above do it. How much it saves us depends on how many outputs of our net are 0. Count them on a trained net, then measure both kernels.
- **Steps 3 and 4 belong together.** Train step 3 only when both kernels are ready and timed with made-up weights. Otherwise its timed match measures slow code.

**For each change, in this order:**

1. Write the format and the overflow proof in [nnue.md](nnue.md).
2. Raise `VERSION` in `src/nnue.blood`. Extend `evaluate_plain` and `trainer/src/bin/reference.rs`.
3. Get exact agreement from `net_check.py` with a made-up net.
4. Only then train. Play both matches and add a row to the [net log](#net-log), also for a rejected net.

**Stop when two steps in a row are not accepted at `8+0.08`.** Step 4 is not counted, because it has no net of its own.

**Not verified:** how strong these designs would be for us, whether their authors chose them for the reasons given here, and the Elo numbers, which are from Hobbes' own log.

## Net log

One row per net, oldest first. A result is Elo with its 95% margin and the number of games. Speed is in million nodes per second.

| Net | SHA-256 | Date | Dataset | Settings | Loss | Against | 10,000 nodes | `8+0.08` | Speed | Accepted |
|---|---|---|---|---|---|---|---|---|---|---|
| Classical baseline (`3756bc9`) | No file | 2026-12-31 | None | Hand-written, bench 212,416 | — | — | 0, the reference | 0, the reference | 1.76 | The best so far |
| Smoke test, width 128 | Not recorded | 2026-12-31 | 900 games at 1,000 nodes, 70,036 positions kept | 10 superbatches of 1,024 batches | 0.000027, learned by heart | — | Not played | Not played | Not measured | No, made only to test the tools |
| Second test net, width 128 | `e58e8802e72c8ca7655d34a03d4463b6457f5ffa648aadff8f25de1ffd50c85a` | 2026-12-31 | The same 900 games | 4 superbatches of 1,024 batches, result weight 0.75 | 0.000129, learned by heart | Classical | -918 ± 836, 100 games | -918 ± 836, 100 games | 1.53 | No, rejected. Made only to test the tools |

The second test net scored one draw and 99 losses in each match (seed 1, `6aeb475`), so its margin means little. Both speeds are from the timed match, which ran with other programs open. No game was lost on time.

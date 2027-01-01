# Design note: a learning file

**Status:** design only (#114). Nothing here is built, and no gain has been measured.

The engine could remember, from one game to the next, positions where it found out late that it stood worse than it thought. Next time it knows from the first move of its search.

**Where the idea comes from:** Crafty. Its manual, quoted on the [Chess Programming Wiki](https://www.chessprogramming.org/Persistent_Hash_Table), says that a position is saved when its search value is significantly lower than that of the last search. The file holds 65,536 positions, the oldest make way, and all of them are put into the transposition table before each search.

## Off by default

```
option name LearnFile type string default <empty>
```

- `<empty>` means off: no file is read or written, and the search is the same as today. `BookFile` and `EvalFile` work this way too.
- A path turns it on. The engine answers with an `info string` that gives the number of positions, or the reason why the file cannot be used.
- A file that does not exist yet is fine. It is made when there is something to save.
- `bench`, `datagen` and the tests never set it. `scripts/match.py` must not either: with a file, a game depends on the games before it, so the statistics of a match no longer hold.

## What is saved

After a search, its root position is saved if all of these hold:

1. The search finished at least depth 12.
2. The score is at least 50 centipawns below the last one for the same side in this game.
3. It is not a mate score, and the 50-move counter is below 80. The transposition table has the same limit (`NEAR_FIFTY`), because its key does not hold the counter.
4. The position has not occurred before in this game, so its score does not come from a repetition.
5. It was a normal search: not `searchmoves`, not MultiPV, not weakened play.

12 and 50 are first guesses, to be tuned.

## File format

Little-endian, a 40-byte header and then 16 bytes per position:

| Byte | Content |
|---|---|
| 0 | `BCLF` |
| 4 | Format version, 1 (`u16`) |
| 6 | Zero (`u16`) |
| 8 | Key check: xxh64 of all Zobrist keys |
| 16 | Evaluation: checksum of the net, or 0 and the engine version for the classical evaluation |
| 24 | Number of positions (`u32`), and the next one to replace (`u32`) |
| 32 | xxh64 checksum of bytes 0 to 31 and all positions |

| Byte of a position | Content |
|---|---|
| 0 | `Board.hash` (`u64`) |
| 8 | Best move (`u16`) |
| 10 | Score for the side to move (`i16`) |
| 12 | Depth (`u8`) |
| 13 | Kind of bound (`u8`), always exact in version 1 |
| 14 | Zero (`u16`) |

**Key.** `Board.hash` covers the pieces, the side to move, castling rights and an en passant capture that is possible. It is built from a fixed seed, so it is the same in every run. If the keys ever change, the key check no longer matches and the file is refused. Two positions with the same 64-bit key are possible but very rare. The move is then only a wrong hint, as in the transposition table, and the score is wrong for one entry.

**Evaluation.** Scores of two evaluations do not mix, which is why loading a net clears the hash table today. A file made with another one is refused, not converted.

## Size limit

65,536 positions, so at most 1,048,616 bytes. This is fixed, not an option. A position that is already there is replaced in place if the new search was at least as deep. Otherwise the oldest position makes way, in a ring. A larger file is refused by its size, before it is read.

## Reading and using it

The file is read once, when the option is set, and kept in memory. Before each search all positions go into the transposition table, after `new_search` and as ordinary entries, so the search itself needs no new code. They are added again each time because the search may have replaced them.

With 65,536 positions and the default 16 MB table of 1,048,576 slots, they fill at most 1 slot in 16. With `Hash` at 1 MB they could fill nearly the whole table, so at most a quarter of the slots are used, newest positions first.

## Damage

- **Writing:** after `bestmove` has been sent, and only if a position was added. The whole file goes to a temporary file that is then renamed (`std.sys.Fs.write_atomic`), so a crash leaves the old file or the new one, never half of one.
- **Reading:** size, `BCLF`, version, key check, evaluation, number and checksum are checked in this order. A move from the file is never played without being found among the legal ones, as in the transposition table.
- **A damaged file** is never repaired in part and never overwritten. The engine says what is wrong and plays without learning. The user deletes or moves the file.
- **A failed write** gives one `info string`, and the engine goes on without writing for the rest of the run. It never stops a game.
- **Two engines with one file:** the last one to write wins, and positions of the other are lost. The file stays valid. Use one file per engine.

## Tests to write with it

- Without the option, `bench` gives the number in `bench.txt` and an in-memory file system stays empty.
- Writing and reading give the same positions, also when the ring has wrapped around.
- Every changed bit and every cut length is refused, as for net files.
- A full disk or a folder as the path does not stop a game.
- With a file, a position saved after a late surprise gets its lower score from depth 1.

## Before building it

It helps only if the same positions come up again, as against one opponent with a small book. Our matches use many openings and would not show it. Since results with a file depend on each other, measure it in pairs of long series from a few openings, each series starting with an empty file. If that shows nothing, close the idea.

# Third-party notices

`bloodchess` is licensed under the GNU GPL, version 3 only (see [`LICENSE`](LICENSE)). This file lists what comes from elsewhere. Add an entry in the same commit that brings in outside code, tables or data.

## Code

| What | Where | Source | License |
|---|---|---|---|
| bullet's `examples/simple.rs`, adapted | `trainer/src/main.rs`, `trainer/src/bin/reference.rs` | [jw1912/bullet](https://github.com/jw1912/bullet), commit `43e36092` | MIT, Copyright (c) 2023 Jamie Whiting |
| Blood's standard library and runtime, compiled into the engine | Not in this repository | [anomalyco/blood](https://github.com/anomalyco/blood), `v0.0.27` | MIT, Copyright (c) 2026 Anomaly |

The trainer also downloads the Rust packages in `trainer/Cargo.lock`, each under its own license, and uses NVIDIA's CUDA. None of them is in this repository or in the engine.

A released engine must come with this file and with `THIRD-PARTY-NOTICES.md` from the Blood release, which covers the parts of Blood that come from others.

## Tables and data

| What | Where | Source | License |
|---|---|---|---|
| PeSTO material values and piece-square tables | `src/eval.blood` | Ronald Friederich, published on the [Chess Programming Wiki](https://www.chessprogramming.org/PeSTO%27s_Evaluation_Function) | None named for the tables. The wiki's text is CC BY-SA 3.0 |
| The 781 Polyglot random numbers | `src/polyglot_keys.blood` | The [format description](http://hgm.nubati.net/book_format.html), from Polyglot's source | Polyglot is GPL. The description lets any program implement the format |
| Perft positions and counts | `src/movegen_tests.blood`, `src/fen_tests.blood`, `src/bench.blood` | [Chess Programming Wiki](https://www.chessprogramming.org/Perft_Results) | None named. The wiki's text is CC BY-SA 3.0 |
| Three positions from "Win at Chess" (`WAC.001` to `WAC.003`) | `src/epd_tests.blood` | The WAC test suite, from Fred Reinfeld's book | None named |
| A drawn position | `src/rules_tests.blood` | Stockfish issue 6481 | None named |

## Made here

- The magic numbers in `src/attacks.blood` come from `scripts/find_magics.blood`.
- Training data comes only from the engine's own games. No outside games, scores or nets are used.
- No opening book, endgame tablebase or net is included.
- `src/viriformat.blood` is written from the format's [specification](https://github.com/cosmobobak/viriformat).

## MIT License

It applies to bullet (Copyright (c) 2023 Jamie Whiting) and to Blood (Copyright (c) 2026 Anomaly):

```text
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

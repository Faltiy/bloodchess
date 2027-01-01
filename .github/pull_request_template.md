<!-- What changes and why. Closes #... -->

## Class

<!-- Keep one line and delete the others. The rules and commands are in section 4.10 of docs/writeup.md. -->

- **No engine change:** docs, scripts or tests only.
- **Non-functional:** a speedup or a cleanup. `bench` prints the number in `bench.txt`, unchanged.
- **Functional:** the search, the evaluation or the use of the clock changes.

## Evidence

<!-- Delete what does not apply. -->

- `bench`: OLD -> NEW nodes
- Speed (`scripts/speed.py`): CPU cost ...x (... to ...)
- Match (`scripts/match.py`, with its options): games, + = -, Elo, accepted / rejected / undecided
- Second match with longer searches, for a large change:
- [ ] The result is logged in section 7 or 7.1 of `docs/writeup.md`, even if it was rejected

## Tested

<!-- scripts/verify.ps1, and the extra checks AGENTS.md asks for. Say what was not tested. -->

# Sudoku (Python)

A small Sudoku game for the terminal, written in pure Python with no third-party dependencies. You can play puzzles, solve any puzzle string, and generate new puzzles that have a unique solution.

```
     c1 c2 c3  c4 c5 c6  c7 c8 c9
   +---------+---------+---------+
r1 | 5  3  . | .  7  . | .  .  . |
r2 | 6  .  . | 1  9  5 | .  .  . |
r3 | .  9  8 | .  .  . | .  6  . |
   +---------+---------+---------+
r4 | 8  .  . | .  6  . | .  .  3 |
r5 | 4  .  . | 8  .  3 | .  .  1 |
r6 | 7  .  . | .  2  . | .  .  6 |
   +---------+---------+---------+
r7 | .  6  . | .  .  . | 2  8  . |
r8 | .  .  . | 4  1  9 | .  .  5 |
r9 | .  .  . | .  8  . | .  7  9 |
   +---------+---------+---------+
```

## Features

- **Play** in the terminal with a simple command interface.
- **Solver**: backtracking with bitmasks and the "minimum remaining values" rule. It solves hard puzzles almost instantly.
- **Generator**: makes puzzles with a unique solution at three levels: easy, medium and hard.
- **Hints**, mistake checking and a clear command.
- No dependencies. Needs Python 3.10 or newer.

## Quick start

Run it directly from the repository:

```bash
python3 -m sudoku
```

Or install it as a command:

```bash
pip install -e .
sudoku
```

## Play

```bash
python3 -m sudoku                      # medium puzzle
python3 -m sudoku --difficulty hard    # easy, medium or hard
python3 -m sudoku play --seed 42       # repeatable puzzle
python3 -m sudoku play --puzzle "530070000600195000098000060800060003400803001700020006060000280000419005000080079"
```

Inside the game you type commands:

| Input | Action |
| --- | --- |
| `row col value` | Put a value (1-9) in a cell. Row and column are 1 to 9. Example: `4 7 5` |
| `clear row col` | Remove your value from a cell. |
| `hint` or `hint row col` | Fill one random empty cell, or the cell you name, with the correct value. |
| `check` | List your filled cells that do not match the solution. |
| `new` or `new easy` | Start a new puzzle. Level: easy, medium or hard. |
| `solve` | Show the solution and end the game. |
| `help` | Show the command list. |
| `quit` | Exit the game. |

The game refuses values that repeat in the same row, column or 3x3 box. It counts the hints you use. When the grid matches the solution, you win.

## Solve a puzzle

```bash
python3 -m sudoku solve "530070000600195000098000060800060003400803001700020006060000280000419005000080079"
```

The puzzle string has 81 characters: digits 1-9 for clues, and `0` or `.` for empty cells. Spaces, new lines and `|` are ignored, so you can paste a grid in rows. The command prints the solved grid and the solution string. It exits with code 1 if the puzzle has no solution.

## Generate a puzzle

```bash
python3 -m sudoku generate --difficulty hard --seed 7 --with-solution
```

The output includes a `Puzzle:` line. You can pass that string to `play --puzzle` or `solve`.

## Use as a library

```python
from sudoku import Game, generate_puzzle, solve

generated = generate_puzzle("medium", seed=1)
game = Game(generated.puzzle, solution=generated.solution)

row, col, value = game.hint()
print(game.remaining())
print(game.is_solved())
print(solve(generated.puzzle) == generated.solution)
```

## How difficulty works

Difficulty comes from the number of clues that remain: easy has 42 clues, medium has 32 and hard aims for 26. Every generated puzzle keeps a unique solution. The generator removes clues in pairs that are 180 degrees apart, so the puzzle looks symmetric.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

GitHub Actions runs the same tests on Python 3.10 to 3.13 for every push
and pull request.

## Architecture

Read [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the high-level and
low-level design, with diagrams of the solve, generate and play flows.

```mermaid
flowchart LR
    cli["sudoku.cli"] --> game["Game"]
    cli --> solver["Solver"]
    cli --> generator["Generator"]
    game --> board["Board helpers"]
    game --> solver
    generator --> solver
    solver --> board
```

The code has one-way layers: `cli -> game -> solver -> board`. The same
core is used by the CLI and by library callers.

## Project layout

```
sudoku/
  board.py      grid parsing, formatting and validation
  solver.py     backtracking solver
  generator.py  puzzle generator with unique solutions
  game.py       game state, moves, hints and checks
  cli.py        command-line interface
tests/
  test_sudoku.py
docs/
  ARCHITECTURE.md   high-level and low-level design with diagrams
.github/
  workflows/ci.yml  unit tests on Python 3.10 to 3.13
```

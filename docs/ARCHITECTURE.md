# Architecture

This document explains how Sudoku (Python) is built. It has a high-level
design (HLD) for the whole system and a low-level design (LLD) for the
modules. Diagrams use Mermaid and render on GitHub.

## 1. High-level design

### 1.1 Goals and constraints

- Pure Python 3.10+. No third-party runtime dependencies.
- Three use cases: **play**, **solve**, **generate**.
- Library use and terminal use share one core (`sudoku/__init__.py`).
- The solver is fast enough for interactive use and for generation.

### 1.2 Context

```mermaid
flowchart LR
    user["Player or script"] --> cli["CLI (sudoku.cli)"]
    cli --> game["Game (sudoku.game)"]
    cli --> solver["Solver (sudoku.solver)"]
    cli --> gen["Generator (sudoku.generator)"]
    game --> board["Board helpers (sudoku.board)"]
    game --> solver
    gen --> solver
    gen --> board
    solver --> board
    lib["Python library caller"] --> game
    lib --> solver
    lib --> gen
```

### 1.3 Layers

| Layer | Module | Responsibility |
| --- | --- | --- |
| Presentation | `sudoku/cli.py` | Parse arguments, read commands, print output, map errors to exit codes. |
| Application | `sudoku/game.py` | Hold game state, enforce move rules, count hints, track mistakes. |
| Domain services | `sudoku/solver.py`, `sudoku/generator.py` | Solve, count solutions, generate unique puzzles. |
| Domain model | `sudoku/board.py` | Grid type, parse, format, render, validate. |

Dependencies point one way: `cli -> game -> solver -> board`. There are no
cycles. `board.py` imports nothing from the other modules.

### 1.4 Main flows

**Solve flow**

```mermaid
sequenceDiagram
    actor U as User
    participant CLI as cli.main
    participant B as board.parse_grid
    participant S as solver.solve
    U->>CLI: sudoku solve <string>
    CLI->>B: parse_grid(text)
    B-->>CLI: Grid or ValueError
    CLI->>S: solve(grid)
    S-->>CLI: solved Grid or None
    CLI-->>U: grid + string, or error (exit 1)
```

**Generate flow**

```mermaid
sequenceDiagram
    participant G as generator.generate_puzzle
    participant R as random_solution
    participant S as solver.count_solutions
    G->>R: fill a random full grid
    loop remove clues (symmetric pairs)
        G->>S: count_solutions(puzzle, limit=2)
        alt unique solution
            S-->>G: 1
        else more than one solution
            S-->>G: 2, restore the pair
        end
    end
    G-->>G: GeneratedPuzzle(puzzle, solution, difficulty)
```

**Play flow**

```mermaid
sequenceDiagram
    actor U as User
    participant CLI as cli.play
    participant G as Game
    U->>CLI: row col value
    CLI->>G: set_value(row-1, col-1, value)
    alt valid move
        G-->>CLI: ok
    else bad cell or value
        G-->>CLI: InvalidMoveError
    else repeats in row, column or box
        G-->>CLI: ConflictError
    end
    CLI-->>U: grid + status, or error text
```

## 2. Low-level design

### 2.1 Module contracts

```mermaid
classDiagram
    class Game {
        +Grid puzzle
        +Grid grid
        +Grid solution
        +str difficulty
        +int hints_used
        +is_given(row, col) bool
        +remaining() int
        +wrong_cells() list
        +check() bool
        +is_solved() bool
        +set_value(row, col, value)
        +clear(row, col)
        +hint(row=None, col=None) tuple
    }
    class SudokuError
    class InvalidMoveError
    class ConflictError
    class GeneratedPuzzle {
        <<frozen dataclass>>
        +Grid puzzle
        +Grid solution
        +str difficulty
    }
    SudokuError <|-- InvalidMoveError
    SudokuError <|-- ConflictError
    Game ..> SudokuError : raises
```

| Symbol | Contract |
| --- | --- |
| `parse_grid(text)` | Accept 81 cells: `1-9` clues, `0` or `.` empty. Ignore spaces, tabs, newlines and `|`. Raise `ValueError` on wrong length or bad character. |
| `format_grid(grid)` | Return 81 characters with `.` for empty cells. |
| `is_valid_grid(grid)` | True only for a 9x9 grid with ints 0-9 and no repeat in any row, column or box. |
| `solve(grid)` | Return a solved copy, or `None` when there is no solution. Does not mutate the input. |
| `count_solutions(grid, limit=2)` | Count solutions, stop at `limit`. `limit=1` counts at most one. |
| `generate_puzzle(difficulty, seed=None, symmetric=True)` | Return `GeneratedPuzzle` with a unique solution. Same seed gives the same puzzle. |
| `Game(puzzle, solution=None, difficulty="custom", rng=None)` | Raise `ValueError` if puzzle is not 9x9, has no solution, or a given clue does not match the solution. |
| `Game.set_value(row, col, value)` | Raise `InvalidMoveError` for a given clue, bad cell, or value outside 1-9. Raise `ConflictError` when the value repeats in the row, column or 3x3 box. |
| `Game.hint(row=None, col=None)` | Fill one empty cell with the solution value and add 1 to `hints_used`. |

Row and column indexes are **0-based** in the library. The CLI converts
user input from 1-based numbers.

### 2.2 Solver internals

The solver keeps three bitmask arrays (rows, columns, boxes). Bit `n-1`
means digit `n` is used. It selects the empty cell with the fewest
candidate digits (minimum remaining values, MRV) and backtracks.

```mermaid
flowchart TD
    A[_find_solutions] --> B{limit >= 1 and grid is 9x9?}
    B -- no --> E[ValueError]
    B -- yes --> C[_initial_masks]
    C --> D{conflict or bad value?}
    D -- yes --> Z[return empty list]
    D -- no --> F[_search]
    F --> G{empty cell with 0 candidates?}
    G -- yes --> Z2[backtrack]
    G -- no --> H{board full?}
    H -- yes --> I[record solution copy]
    H -- no --> J[try each candidate of best cell]
    J --> F
    I --> K{len == limit?}
    K -- yes --> L[return]
    K -- no --> J
```

Complexity: worst case exponential in empty cells; MRV plus bitmasks
keep hard 9x9 puzzles fast in practice.

### 2.3 Generator internals

1. `random_solution(rng)` fills an empty grid with randomized backtracking.
2. Shuffle the 81 cell positions.
3. For each cell, remove it and its 180-degree mirror (when symmetric).
4. Keep the removal only if `count_solutions(puzzle, limit=2) == 1`.
5. Stop when clues reach `DIFFICULTY_CLUES[difficulty]`.

Difficulty is clue count only: easy 42, medium 32, hard 26. Clue count is
never lower than the target, and it stays at most 8 above it.

### 2.4 Game state and invariants

```mermaid
stateDiagram-v2
    [*] --> Ready: Game(puzzle, solution)
    Ready --> Ready: set_value / clear / hint (not solved)
    Ready --> Solved: grid == solution
    Solved --> [*]
    Ready --> [*]: CLI quit or solve command
```

Invariants held by `Game`:

- `puzzle` never changes. Given cells cannot be edited or cleared.
- `grid` starts equal to `puzzle` and differs only on non-given cells.
- `solution` matches every given clue and is a valid solved grid.
- Every user value accepted by `set_value` respects Sudoku rules.
- `remaining()` equals the count of empty cells in `grid`.

### 2.5 CLI output and errors

- `main()` inserts the `play` subcommand when no command is given or the
  first argument is an option other than `-h`, `--help`, `--version`.
- `play()` takes injectable `stdin` and `stdout` for tests.
- Return codes: `0` on success, quit or win; `1` on bad input, no
  solution, or an invalid puzzle.
- `cmd_generate` prints `Puzzle:` and optional `Solution:` lines that
  `play --puzzle` and `solve` accept again.

## 3. Tests and quality gates

- `python3 -m unittest discover -s tests -v` runs the full suite.
- Tests cover board parsing, solver correctness, generator uniqueness and
  reproducibility, game rules and scripted CLI sessions.
- CI runs the same command on Python 3.10 to 3.13.

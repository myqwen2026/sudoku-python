"""Generate Sudoku puzzles that have a unique solution."""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Literal

from .board import EMPTY, SIZE, Grid, box_index, copy_grid
from .solver import ALL_DIGITS, count_solutions

Difficulty = Literal["easy", "medium", "hard"]

# Number of clues that remain in a puzzle of each difficulty.
DIFFICULTY_CLUES: dict[str, int] = {"easy": 42, "medium": 32, "hard": 26}

_ORDERED_DIFFICULTIES = list(DIFFICULTY_CLUES)


@dataclass(frozen=True)
class GeneratedPuzzle:
    """A puzzle and its full solution."""

    puzzle: Grid
    solution: Grid
    difficulty: str


def random_solution(rng: random.Random) -> Grid:
    """Return a random, fully filled, valid Sudoku grid."""
    grid = [[EMPTY] * SIZE for _ in range(SIZE)]
    rows = [0] * SIZE
    cols = [0] * SIZE
    boxes = [0] * SIZE

    def fill(position: int) -> bool:
        if position == SIZE * SIZE:
            return True
        row, col = divmod(position, SIZE)
        box = box_index(row, col)
        mask = ALL_DIGITS & ~(rows[row] | cols[col] | boxes[box])
        digits = [d for d in range(1, SIZE + 1) if mask & (1 << (d - 1))]
        rng.shuffle(digits)
        for digit in digits:
            bit = 1 << (digit - 1)
            grid[row][col] = digit
            rows[row] |= bit
            cols[col] |= bit
            boxes[box] |= bit
            if fill(position + 1):
                return True
            grid[row][col] = EMPTY
            rows[row] ^= bit
            cols[col] ^= bit
            boxes[box] ^= bit
        return False

    fill(0)
    return grid


def generate_puzzle(
    difficulty: str = "medium",
    seed: int | None = None,
    symmetric: bool = True,
) -> GeneratedPuzzle:
    """Generate a puzzle with a unique solution.

    ``difficulty`` is ``"easy"``, ``"medium"`` or ``"hard"``. The generator
    starts from a full grid and removes clues while the solution stays unique.
    With ``symmetric=True`` it removes cells in pairs that are 180 degrees
    apart. The same ``seed`` always gives the same puzzle.
    """
    if difficulty not in DIFFICULTY_CLUES:
        options = ", ".join(_ORDERED_DIFFICULTIES)
        raise ValueError(f"Unknown difficulty {difficulty!r}. Choose from: {options}.")

    rng = random.Random(seed)
    solution = random_solution(rng)
    puzzle = copy_grid(solution)
    target = DIFFICULTY_CLUES[difficulty]
    clues = SIZE * SIZE

    cells = [(row, col) for row in range(SIZE) for col in range(SIZE)]
    rng.shuffle(cells)
    for row, col in cells:
        if clues <= target:
            break
        if puzzle[row][col] == EMPTY:
            continue

        partners = [(row, col)]
        if symmetric:
            mirror = (SIZE - 1 - row, SIZE - 1 - col)
            if mirror != (row, col):
                partners.append(mirror)
        removed = [(r, c) for r, c in partners if puzzle[r][c] != EMPTY]
        # Keep the clue count at or just above the target.
        if clues - len(removed) < target:
            removed = removed[: clues - target]
        if not removed:
            continue

        for r, c in removed:
            puzzle[r][c] = EMPTY
        if count_solutions(puzzle, limit=2) == 1:
            clues -= len(removed)
        else:
            for r, c in removed:
                puzzle[r][c] = solution[r][c]

    return GeneratedPuzzle(puzzle=puzzle, solution=solution, difficulty=difficulty)

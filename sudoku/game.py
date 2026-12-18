"""Game state for a single Sudoku puzzle."""

from __future__ import annotations

import random

from .board import EMPTY, SIZE, Grid, copy_grid
from .solver import solve

BOX = 3


class SudokuError(Exception):
    """Base class for errors in the Sudoku game."""


class InvalidMoveError(SudokuError):
    """The move is not allowed."""


class ConflictError(SudokuError):
    """The value breaks the Sudoku rules."""


class Game:
    """A playable Sudoku puzzle.

    Rows and columns are 0-based inside this class. The user interface uses
    1-based numbers.
    """

    def __init__(
        self,
        puzzle: Grid,
        solution: Grid | None = None,
        difficulty: str = "custom",
        rng: random.Random | None = None,
    ) -> None:
        if len(puzzle) != SIZE or any(len(row) != SIZE for row in puzzle):
            raise ValueError("Puzzle must be a 9x9 grid.")
        self.puzzle = copy_grid(puzzle)
        self.grid = copy_grid(puzzle)
        self.difficulty = difficulty
        self._rng = rng or random.Random()
        self.hints_used = 0

        if solution is None:
            solution = solve(puzzle)
            if solution is None:
                raise ValueError("This puzzle has no solution.")
        for row in range(SIZE):
            for col in range(SIZE):
                given = self.puzzle[row][col]
                if given and solution[row][col] != given:
                    raise ValueError("The solution does not match the puzzle clues.")
        self.solution = copy_grid(solution)

    # -- queries ---------------------------------------------------------

    def is_given(self, row: int, col: int) -> bool:
        """Return True if the cell is an original clue."""
        return self.puzzle[row][col] != EMPTY

    def remaining(self) -> int:
        """Return the number of empty cells."""
        return sum(1 for row in self.grid for value in row if value == EMPTY)

    def wrong_cells(self) -> list[tuple[int, int]]:
        """Return the filled cells that do not match the solution."""
        return [
            (row, col)
            for row in range(SIZE)
            for col in range(SIZE)
            if self.grid[row][col] != EMPTY and self.grid[row][col] != self.solution[row][col]
        ]

    def check(self) -> bool:
        """Return True when every filled cell matches the solution."""
        return not self.wrong_cells()

    def is_solved(self) -> bool:
        """Return True when the grid equals the solution."""
        return self.grid == self.solution

    # -- moves -----------------------------------------------------------

    def set_value(self, row: int, col: int, value: int) -> None:
        """Put a value (1-9) in an empty or user-filled cell.

        Raise InvalidMoveError for a bad cell or value, and ConflictError
        when the value repeats in the same row, column or 3x3 box.
        """
        self._check_position(row, col)
        if self.is_given(row, col):
            raise InvalidMoveError(f"Cell r{row + 1}c{col + 1} is a given clue and cannot be changed.")
        if not 1 <= value <= SIZE:
            raise InvalidMoveError("Value must be between 1 and 9.")

        for other_col in range(SIZE):
            if other_col != col and self.grid[row][other_col] == value:
                raise ConflictError(f"{value} is already in row {row + 1}.")
        for other_row in range(SIZE):
            if other_row != row and self.grid[other_row][col] == value:
                raise ConflictError(f"{value} is already in column {col + 1}.")
        box_row = (row // BOX) * BOX
        box_col = (col // BOX) * BOX
        for r in range(box_row, box_row + BOX):
            for c in range(box_col, box_col + BOX):
                if (r, c) != (row, col) and self.grid[r][c] == value:
                    raise ConflictError(f"{value} is already in this 3x3 box.")

        self.grid[row][col] = value

    def clear(self, row: int, col: int) -> None:
        """Remove the user's value from a cell."""
        self._check_position(row, col)
        if self.is_given(row, col):
            raise InvalidMoveError(f"Cell r{row + 1}c{col + 1} is a given clue and cannot be changed.")
        self.grid[row][col] = EMPTY

    def hint(self, row: int | None = None, col: int | None = None) -> tuple[int, int, int]:
        """Fill one empty cell with its correct value.

        Without arguments, pick a random empty cell. Return (row, col, value).
        """
        if row is None or col is None:
            empties = [
                (r, c)
                for r in range(SIZE)
                for c in range(SIZE)
                if self.grid[r][c] == EMPTY
            ]
            if not empties:
                raise InvalidMoveError("The board is already full.")
            row, col = self._rng.choice(empties)
        else:
            self._check_position(row, col)
            if self.grid[row][col] != EMPTY:
                raise InvalidMoveError(f"Cell r{row + 1}c{col + 1} is not empty.")
        value = self.solution[row][col]
        self.grid[row][col] = value
        self.hints_used += 1
        return row, col, value

    # -- helpers ---------------------------------------------------------

    @staticmethod
    def _check_position(row: int, col: int) -> None:
        if not (0 <= row < SIZE and 0 <= col < SIZE):
            raise InvalidMoveError("Row and column must be between 1 and 9.")

"""Sudoku solver: backtracking with bitmasks and the MRV heuristic."""

from __future__ import annotations

from .board import EMPTY, SIZE, Grid, box_index, copy_grid

ALL_DIGITS = (1 << SIZE) - 1  # Bits 0-8 stand for digits 1-9.


def _initial_masks(grid: Grid):
    """Return the used-digit masks for rows, columns and boxes.

    Return None if the grid has an out-of-range value or a repeated digit.
    """
    rows = [0] * SIZE
    cols = [0] * SIZE
    boxes = [0] * SIZE
    for row in range(SIZE):
        for col in range(SIZE):
            value = grid[row][col]
            if value == EMPTY:
                continue
            if not 0 <= value <= SIZE:
                return None
            bit = 1 << (value - 1)
            box = box_index(row, col)
            if rows[row] & bit or cols[col] & bit or boxes[box] & bit:
                return None
            rows[row] |= bit
            cols[col] |= bit
            boxes[box] |= bit
    return rows, cols, boxes


def _candidates(rows, cols, boxes, row: int, col: int) -> int:
    return ALL_DIGITS & ~(rows[row] | cols[col] | boxes[box_index(row, col)])


def _search(grid: Grid, rows, cols, boxes, limit: int, solutions: list[Grid]) -> None:
    """Find up to ``limit`` solutions and append them to ``solutions``."""
    # Pick the empty cell with the fewest candidates (minimum remaining values).
    best_row = best_col = -1
    best_mask = 0
    best_count = SIZE + 1
    for row in range(SIZE):
        for col in range(SIZE):
            if grid[row][col] != EMPTY:
                continue
            mask = _candidates(rows, cols, boxes, row, col)
            count = mask.bit_count()
            if count == 0:
                return
            if count < best_count:
                best_row, best_col, best_mask, best_count = row, col, mask, count
                if count == 1:
                    break
        if best_count == 1:
            break

    if best_row == -1:
        solutions.append(copy_grid(grid))
        return

    box = box_index(best_row, best_col)
    mask = best_mask
    while mask:
        bit = mask & -mask
        mask ^= bit
        digit = bit.bit_length()
        grid[best_row][best_col] = digit
        rows[best_row] |= bit
        cols[best_col] |= bit
        boxes[box] |= bit
        _search(grid, rows, cols, boxes, limit, solutions)
        grid[best_row][best_col] = EMPTY
        rows[best_row] ^= bit
        cols[best_col] ^= bit
        boxes[box] ^= bit
        if len(solutions) >= limit:
            return


def _find_solutions(grid: Grid, limit: int) -> list[Grid]:
    if limit < 1:
        raise ValueError("limit must be at least 1.")
    if len(grid) != SIZE or any(len(row) != SIZE for row in grid):
        raise ValueError("Grid must be 9x9.")
    work = copy_grid(grid)
    masks = _initial_masks(work)
    if masks is None:
        return []
    rows, cols, boxes = masks
    solutions: list[Grid] = []
    _search(work, rows, cols, boxes, limit, solutions)
    return solutions


def solve(grid: Grid) -> Grid | None:
    """Return a solved copy of the grid, or None if there is no solution."""
    solutions = _find_solutions(grid, limit=1)
    return solutions[0] if solutions else None


def count_solutions(grid: Grid, limit: int = 2) -> int:
    """Count solutions of the puzzle, stopping at ``limit``.

    Use ``limit=2`` to test if a puzzle has a unique solution.
    """
    return len(_find_solutions(grid, limit))

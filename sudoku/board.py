"""Sudoku board helpers: parsing, formatting and validation."""

from __future__ import annotations

Grid = list[list[int]]

SIZE = 9
BOX = 3
EMPTY = 0


def empty_grid() -> Grid:
    """Return a 9x9 grid full of empty cells."""
    return [[EMPTY] * SIZE for _ in range(SIZE)]


def copy_grid(grid: Grid) -> Grid:
    """Return a deep copy of a 9x9 grid."""
    return [row[:] for row in grid]


def box_index(row: int, col: int) -> int:
    """Return the number (0-8) of the 3x3 box that holds the cell."""
    return (row // BOX) * BOX + col // BOX


def parse_grid(text: str) -> Grid:
    """Parse a puzzle string into a 9x9 grid.

    The string must have 81 cells. Digits 1-9 are clues. ``0`` and ``.``
    are empty cells. Spaces, tabs, newlines and ``|`` characters are ignored.
    """
    cells = [ch for ch in text if ch not in " \t\r\n|"]
    if len(cells) != SIZE * SIZE:
        raise ValueError(f"Expected 81 cells, got {len(cells)}.")
    grid = empty_grid()
    for index, ch in enumerate(cells):
        row, col = divmod(index, SIZE)
        if ch in "0.":
            grid[row][col] = EMPTY
        elif ch in "123456789":
            grid[row][col] = int(ch)
        else:
            raise ValueError(f"Invalid character {ch!r} at cell {index + 1}.")
    return grid


def format_grid(grid: Grid) -> str:
    """Return the grid as an 81-character string, with '.' for empty cells."""
    return "".join(str(value) if value else "." for row in grid for value in row)


def render_grid(grid: Grid) -> str:
    """Return a printable multi-line view of the grid."""
    border = "   +---------+---------+---------+"
    header = (
        "     "
        + " ".join(f"c{c}" for c in range(1, 4))
        + "  "
        + " ".join(f"c{c}" for c in range(4, 7))
        + "  "
        + " ".join(f"c{c}" for c in range(7, 10))
    )
    lines = [header, border]
    for row in range(SIZE):
        groups = [
            "".join(f" {grid[row][col] or '.'} " for col in range(start, start + BOX))
            for start in (0, 3, 6)
        ]
        lines.append(f"r{row + 1} |" + "|".join(groups) + "|")
        if row in (2, 5):
            lines.append(border)
    lines.append(border)
    return "\n".join(lines)


def is_valid_grid(grid: Grid) -> bool:
    """Return True if the grid is 9x9 and has no repeated digits."""
    if len(grid) != SIZE or any(len(row) != SIZE for row in grid):
        return False
    for row in range(SIZE):
        for col in range(SIZE):
            value = grid[row][col]
            if not isinstance(value, int) or not 0 <= value <= SIZE:
                return False

    for index in range(SIZE):
        row_values = [value for value in grid[index] if value]
        if len(row_values) != len(set(row_values)):
            return False
        col_values = [grid[row][index] for row in range(SIZE) if grid[row][index]]
        if len(col_values) != len(set(col_values)):
            return False
        box_values = [
            grid[row][col]
            for row in range((index // BOX) * BOX, (index // BOX) * BOX + BOX)
            for col in range((index % BOX) * BOX, (index % BOX) * BOX + BOX)
            if grid[row][col]
        ]
        if len(box_values) != len(set(box_values)):
            return False
    return True

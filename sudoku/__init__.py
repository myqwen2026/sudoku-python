"""Sudoku: play, solve and generate Sudoku puzzles in the terminal."""

from .board import Grid, format_grid, is_valid_grid, parse_grid, render_grid
from .game import ConflictError, Game, InvalidMoveError, SudokuError
from .generator import DIFFICULTY_CLUES, GeneratedPuzzle, generate_puzzle
from .solver import count_solutions, solve

__version__ = "1.0.0"

__all__ = [
    "ConflictError",
    "DIFFICULTY_CLUES",
    "Game",
    "GeneratedPuzzle",
    "Grid",
    "InvalidMoveError",
    "SudokuError",
    "__version__",
    "count_solutions",
    "format_grid",
    "generate_puzzle",
    "is_valid_grid",
    "parse_grid",
    "render_grid",
    "solve",
]

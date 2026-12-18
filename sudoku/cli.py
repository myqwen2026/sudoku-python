"""Command-line interface for the Sudoku game."""

from __future__ import annotations

import argparse
import random
import sys
from typing import TextIO

from . import __version__
from .board import format_grid, parse_grid, render_grid
from .game import Game, SudokuError
from .generator import DIFFICULTY_CLUES, generate_puzzle
from .solver import solve

HELP_TEXT = """\
Commands:
  row col value   Put a value (1-9) in a cell. Row and column are 1-9.
                  Example: 4 7 5
  clear row col   Remove your value from a cell.
  hint [row col]  Fill one empty cell with the correct value.
  check           List your filled cells that do not match the solution.
  new [level]     Start a new puzzle. Level: easy, medium or hard.
  solve           Show the solution and end the game.
  help            Show this help.
  quit            Exit the game.
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sudoku",
        description="Play, solve and generate Sudoku puzzles.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command")

    play_parser = sub.add_parser("play", help="Play a puzzle in the terminal (default).")
    play_parser.add_argument(
        "-d",
        "--difficulty",
        choices=list(DIFFICULTY_CLUES),
        default="medium",
        help="Puzzle difficulty (default: medium).",
    )
    play_parser.add_argument("--seed", type=int, default=None, help="Random seed for a repeatable puzzle.")
    play_parser.add_argument("--puzzle", metavar="STRING", default=None, help="Play a specific 81-character puzzle.")
    play_parser.add_argument("--solution", metavar="STRING", default=None, help="Solution for --puzzle.")

    solve_parser = sub.add_parser("solve", help="Solve a puzzle given as an 81-character string.")
    solve_parser.add_argument("puzzle", help="Puzzle string: digits 1-9, and 0 or '.' for empty cells.")

    generate_parser = sub.add_parser("generate", help="Generate a new puzzle.")
    generate_parser.add_argument(
        "-d",
        "--difficulty",
        choices=list(DIFFICULTY_CLUES),
        default="medium",
        help="Puzzle difficulty (default: medium).",
    )
    generate_parser.add_argument("--seed", type=int, default=None, help="Random seed for a repeatable puzzle.")
    generate_parser.add_argument("--with-solution", action="store_true", help="Also print the solution.")
    return parser


def _make_game(
    difficulty: str,
    seed: int | None,
    puzzle_text: str | None,
    solution_text: str | None,
) -> Game:
    if puzzle_text is not None:
        puzzle = parse_grid(puzzle_text)
        solution = parse_grid(solution_text) if solution_text is not None else None
        return Game(puzzle, solution=solution, difficulty="custom")
    generated = generate_puzzle(difficulty, seed=seed)
    return Game(generated.puzzle, solution=generated.solution, difficulty=difficulty)


def play(
    difficulty: str = "medium",
    seed: int | None = None,
    puzzle_text: str | None = None,
    solution_text: str | None = None,
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
) -> int:
    """Run an interactive Sudoku game. Return 0 on success, 1 on error."""
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout

    try:
        game = _make_game(difficulty, seed, puzzle_text, solution_text)
    except ValueError as exc:
        print(f"Error: {exc}", file=stdout)
        return 1

    new_seed_rng = random.Random(seed) if seed is not None else None

    def show_game() -> None:
        print(file=stdout)
        print(render_grid(game.grid), file=stdout)
        word = "hint" if game.hints_used == 1 else "hints"
        print(
            f"\nDifficulty: {game.difficulty}   Empty cells: {game.remaining()}   Hints used: {game.hints_used}",
            file=stdout,
        )

    print("Sudoku - type 'help' for commands.", file=stdout)
    show_game()

    while True:
        print("\nsudoku> ", end="", file=stdout, flush=True)
        line = stdin.readline()
        if line == "":
            print(file=stdout)
            return 0
        parts = line.split()
        if not parts:
            continue
        command = parts[0].lower()

        if command in ("q", "quit", "exit"):
            return 0

        if command in ("h", "help", "?"):
            stdout.write(HELP_TEXT)
            continue

        if command in ("n", "new"):
            if len(parts) > 1:
                level = parts[1].lower()
            elif difficulty in DIFFICULTY_CLUES:
                level = difficulty
            else:
                level = "medium"
            if level not in DIFFICULTY_CLUES:
                print(f"Unknown level {level!r}. Choose easy, medium or hard.", file=stdout)
                continue
            new_seed = new_seed_rng.randrange(2**31) if new_seed_rng is not None else None
            generated = generate_puzzle(level, seed=new_seed)
            game = Game(generated.puzzle, solution=generated.solution, difficulty=level)
            print(f"New {level} puzzle.", file=stdout)
            show_game()
            continue

        if command in ("s", "solve"):
            print("Solution:", file=stdout)
            print(render_grid(game.solution), file=stdout)
            print("Game ended.", file=stdout)
            return 0

        if command == "check":
            wrong = game.wrong_cells()
            if not wrong:
                print("No mistakes so far. Keep going!", file=stdout)
            else:
                cells = ", ".join(f"r{r + 1}c{c + 1}" for r, c in wrong)
                noun = "cell" if len(wrong) == 1 else "cells"
                print(f"{len(wrong)} wrong {noun}: {cells}", file=stdout)
            continue

        if command == "hint":
            if len(parts) not in (1, 3):
                print("Usage: hint   or   hint row col   (row and column are 1-9)", file=stdout)
                continue
            try:
                if len(parts) == 3:
                    row, col, value = game.hint(int(parts[1]) - 1, int(parts[2]) - 1)
                else:
                    row, col, value = game.hint()
            except ValueError:
                print("Row and column must be numbers from 1 to 9.", file=stdout)
                continue
            except SudokuError as exc:
                print(exc, file=stdout)
                continue
            print(f"Hint: r{row + 1}c{col + 1} = {value}", file=stdout)
            show_game()
            if game.is_solved():
                print("\nCongratulations! You solved the puzzle.", file=stdout)
                return 0
            continue

        if command == "clear":
            if len(parts) != 3:
                print("Usage: clear row col", file=stdout)
                continue
            try:
                row, col = int(parts[1]) - 1, int(parts[2]) - 1
                game.clear(row, col)
            except ValueError:
                print("Row and column must be numbers from 1 to 9.", file=stdout)
                continue
            except SudokuError as exc:
                print(exc, file=stdout)
                continue
            show_game()
            continue

        if len(parts) == 3:
            try:
                row, col, value = (int(part) for part in parts)
            except ValueError:
                print("Usage: row col value   (for example: 4 7 5). Type 'help' for commands.", file=stdout)
                continue
            try:
                if value == 0:
                    game.clear(row - 1, col - 1)
                else:
                    game.set_value(row - 1, col - 1, value)
            except SudokuError as exc:
                print(exc, file=stdout)
                continue
            show_game()
            if game.is_solved():
                print("\nCongratulations! You solved the puzzle.", file=stdout)
                return 0
            continue

        print("Unknown command. Type 'help' for commands.", file=stdout)


def cmd_solve(puzzle_text: str, stdout: TextIO) -> int:
    try:
        grid = parse_grid(puzzle_text)
    except ValueError as exc:
        print(f"Error: {exc}", file=stdout)
        return 1
    solution = solve(grid)
    if solution is None:
        print("This puzzle has no solution.", file=stdout)
        return 1
    print(render_grid(solution), file=stdout)
    print(format_grid(solution), file=stdout)
    return 0


def cmd_generate(difficulty: str, seed: int | None, with_solution: bool, stdout: TextIO) -> int:
    generated = generate_puzzle(difficulty, seed=seed)
    clues = sum(1 for row in generated.puzzle for value in row if value)
    print(render_grid(generated.puzzle), file=stdout)
    print(f"\nDifficulty: {difficulty}   Clues: {clues}", file=stdout)
    print(f"Puzzle:   {format_grid(generated.puzzle)}", file=stdout)
    if with_solution:
        print(f"Solution: {format_grid(generated.solution)}", file=stdout)
    return 0


def main(
    argv: list[str] | None = None,
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
) -> int:
    """Run the command-line interface. Return an exit code."""
    argv = list(sys.argv[1:] if argv is None else argv)
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout

    # No command, or a play option at the top level, means "play".
    if not argv or (argv[0].startswith("-") and argv[0] not in ("-h", "--help", "--version")):
        argv.insert(0, "play")

    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "play":
        return play(
            difficulty=args.difficulty,
            seed=args.seed,
            puzzle_text=args.puzzle,
            solution_text=args.solution,
            stdin=stdin,
            stdout=stdout,
        )
    if args.command == "solve":
        return cmd_solve(args.puzzle, stdout)
    if args.command == "generate":
        return cmd_generate(args.difficulty, args.seed, args.with_solution, stdout)
    parser.print_help(stdout)
    return 0

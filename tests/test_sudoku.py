import io
import random
import re
import unittest

from sudoku import cli
from sudoku.board import EMPTY, format_grid, is_valid_grid, parse_grid, render_grid
from sudoku.game import ConflictError, Game, InvalidMoveError
from sudoku.generator import DIFFICULTY_CLUES, generate_puzzle
from sudoku.solver import count_solutions, solve

EASY_PUZZLE = "530070000600195000098000060800060003400803001700020006060000280000419005000080079"
EASY_SOLUTION = "534678912672195348198342567859761423426853791713924856961537284287419635345286179"
EMPTY_PUZZLE = "." * 81


class BoardTests(unittest.TestCase):
    def test_parse_dots_and_whitespace(self):
        text = "53. .7....\n600195000|098000060800060003400803001700020006060000280000419005000080079"
        grid = parse_grid(text)
        self.assertEqual(grid[0], [5, 3, 0, 0, 7, 0, 0, 0, 0])
        self.assertEqual(grid[8], [0, 0, 0, 0, 8, 0, 0, 7, 9])

    def test_parse_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            parse_grid("123")
        with self.assertRaises(ValueError):
            parse_grid("x" * 81)

    def test_format_round_trip(self):
        grid = parse_grid(EASY_PUZZLE)
        canonical = EASY_PUZZLE.replace("0", ".")
        self.assertEqual(format_grid(grid), canonical)
        self.assertEqual(format_grid(parse_grid(format_grid(grid))), canonical)

    def test_render_grid(self):
        text = render_grid(parse_grid(EASY_PUZZLE))
        lines = text.splitlines()
        self.assertEqual(len(lines), 14)
        self.assertTrue(lines[2].startswith("r1 | 5  3  . |"))
        self.assertTrue(any(line.startswith("r9 |") for line in lines))

    def test_is_valid_grid(self):
        self.assertTrue(is_valid_grid(parse_grid(EASY_SOLUTION)))
        self.assertTrue(is_valid_grid(parse_grid(EASY_PUZZLE)))
        bad = parse_grid(EASY_PUZZLE)
        bad[0][2] = 5  # Repeat a 5 in row 1.
        self.assertFalse(is_valid_grid(bad))


class SolverTests(unittest.TestCase):
    def test_solve_known_puzzle(self):
        solution = solve(parse_grid(EASY_PUZZLE))
        self.assertIsNotNone(solution)
        self.assertEqual(format_grid(solution), EASY_SOLUTION)
        self.assertTrue(is_valid_grid(solution))

    def test_solve_does_not_change_input(self):
        grid = parse_grid(EASY_PUZZLE)
        solve(grid)
        self.assertEqual(format_grid(grid), EASY_PUZZLE.replace("0", "."))

    def test_solve_unsolvable(self):
        grid = parse_grid(EASY_PUZZLE)
        grid[0][2] = 5  # Two 5s in the first row.
        self.assertIsNone(solve(grid))
        self.assertEqual(count_solutions(grid), 0)

    def test_count_solutions(self):
        self.assertEqual(count_solutions(parse_grid(EASY_PUZZLE)), 1)
        self.assertEqual(count_solutions(parse_grid(EASY_SOLUTION)), 1)
        self.assertEqual(count_solutions(parse_grid(EMPTY_PUZZLE), limit=2), 2)
        self.assertEqual(count_solutions(parse_grid(EMPTY_PUZZLE), limit=1), 1)


class GeneratorTests(unittest.TestCase):
    def test_generated_puzzles_are_valid_and_unique(self):
        for difficulty, target in DIFFICULTY_CLUES.items():
            for seed in (0, 1, 2):
                with self.subTest(difficulty=difficulty, seed=seed):
                    generated = generate_puzzle(difficulty, seed=seed)
                    self.assertEqual(generated.difficulty, difficulty)
                    self.assertTrue(is_valid_grid(generated.puzzle))
                    self.assertTrue(is_valid_grid(generated.solution))
                    self.assertEqual(count_solutions(generated.puzzle, limit=2), 1)
                    self.assertEqual(solve(generated.solution), generated.solution)

                    clues = 0
                    for row in range(9):
                        for col in range(9):
                            given = generated.puzzle[row][col]
                            if given:
                                clues += 1
                                self.assertEqual(given, generated.solution[row][col])
                    self.assertGreaterEqual(clues, target)
                    self.assertLessEqual(clues, target + 8)

                    found = solve(generated.puzzle)
                    self.assertIsNotNone(found)
                    self.assertEqual(format_grid(found), format_grid(generated.solution))

    def test_easy_puzzle_has_expected_clue_count(self):
        for seed in range(3):
            generated = generate_puzzle("easy", seed=seed)
            clues = sum(1 for row in generated.puzzle for value in row if value)
            self.assertEqual(clues, DIFFICULTY_CLUES["easy"])

    def test_seed_is_reproducible(self):
        first = generate_puzzle("medium", seed=42)
        second = generate_puzzle("medium", seed=42)
        self.assertEqual(format_grid(first.puzzle), format_grid(second.puzzle))
        self.assertEqual(format_grid(first.solution), format_grid(second.solution))

    def test_unsymmetric_generation(self):
        generated = generate_puzzle("easy", seed=5, symmetric=False)
        self.assertEqual(count_solutions(generated.puzzle, limit=2), 1)

    def test_unknown_difficulty(self):
        with self.assertRaises(ValueError):
            generate_puzzle("impossible")


class GameTests(unittest.TestCase):
    def setUp(self):
        self.game = Game(parse_grid(EASY_PUZZLE), difficulty="test", rng=random.Random(0))

    def test_solution_must_match_clues(self):
        wrong = parse_grid(EASY_SOLUTION)
        wrong[0][0] = 1
        with self.assertRaises(ValueError):
            Game(parse_grid(EASY_PUZZLE), solution=wrong)

    def test_unsolvable_puzzle(self):
        with self.assertRaises(ValueError):
            Game(parse_grid("5" * 81))

    def test_rejects_givens_and_bad_values(self):
        with self.assertRaises(InvalidMoveError):
            self.game.set_value(0, 0, 5)
        with self.assertRaises(InvalidMoveError):
            self.game.clear(0, 0)
        with self.assertRaises(InvalidMoveError):
            self.game.set_value(0, 2, 0)
        with self.assertRaises(InvalidMoveError):
            self.game.set_value(0, 2, 10)
        with self.assertRaises(InvalidMoveError):
            self.game.set_value(9, 0, 1)
        with self.assertRaises(InvalidMoveError):
            self.game.set_value(-1, 0, 1)

    def test_conflicts(self):
        # r1c3 is empty. Row 1 has a 5, column 3 has no 6 but box 1 does;
        # column 1 has a 6.
        with self.assertRaises(ConflictError) as ctx:
            self.game.set_value(0, 2, 5)
        self.assertIn("row 1", str(ctx.exception))
        with self.assertRaises(ConflictError) as ctx:
            self.game.set_value(0, 2, 6)
        self.assertIn("box", str(ctx.exception))
        with self.assertRaises(ConflictError) as ctx:
            self.game.set_value(4, 4, 6)
        self.assertIn("column 5", str(ctx.exception))

    def test_move_clear_and_check(self):
        self.game.set_value(0, 2, 1)  # Wrong value, but no conflict.
        self.assertEqual(self.game.grid[0][2], 1)
        self.assertEqual(self.game.wrong_cells(), [(0, 2)])
        self.assertFalse(self.game.check())
        self.game.clear(0, 2)
        self.assertEqual(self.game.grid[0][2], EMPTY)
        self.assertTrue(self.game.check())
        self.assertEqual(self.game.remaining(), 51)

    def test_hints(self):
        row, col, value = self.game.hint(0, 2)
        self.assertEqual((row, col, value), (0, 2, 4))
        self.assertEqual(self.game.hints_used, 1)
        with self.assertRaises(InvalidMoveError):
            self.game.hint(0, 2)
        row, col, value = self.game.hint()
        self.assertEqual(value, self.game.solution[row][col])
        self.assertEqual(self.game.hints_used, 2)

    def test_play_to_completion(self):
        solution = parse_grid(EASY_SOLUTION)
        for row in range(9):
            for col in range(9):
                if not self.game.is_given(row, col):
                    self.game.set_value(row, col, solution[row][col])
        self.assertTrue(self.game.is_solved())
        self.assertTrue(self.game.check())
        self.assertEqual(self.game.remaining(), 0)


class CliTests(unittest.TestCase):
    def test_solve_command(self):
        out = io.StringIO()
        code = cli.main(["solve", EASY_PUZZLE], stdout=out)
        text = out.getvalue()
        self.assertEqual(code, 0)
        self.assertIn(EASY_SOLUTION, text)
        self.assertIn("r9 |", text)

    def test_solve_command_bad_input(self):
        out = io.StringIO()
        self.assertEqual(cli.main(["solve", "123"], stdout=out), 1)
        self.assertIn("Expected 81 cells", out.getvalue())

        out = io.StringIO()
        self.assertEqual(cli.main(["solve", "5" * 81], stdout=out), 1)
        self.assertIn("no solution", out.getvalue())

    def test_generate_command(self):
        out = io.StringIO()
        code = cli.main(["generate", "--difficulty", "easy", "--seed", "3", "--with-solution"], stdout=out)
        text = out.getvalue()
        self.assertEqual(code, 0)
        puzzle = re.search(r"Puzzle:\s+(\S+)", text).group(1)
        solution = re.search(r"Solution:\s+(\S+)", text).group(1)
        self.assertEqual(len(puzzle), 81)
        self.assertEqual(format_grid(solve(parse_grid(puzzle))), solution)

    def test_play_scripted_win(self):
        solution = parse_grid(EASY_SOLUTION)
        puzzle = parse_grid(EASY_PUZZLE)
        moves = ["1 1 9", "help"]  # First move is on a given clue and must fail.
        for row in range(9):
            for col in range(9):
                if puzzle[row][col] == EMPTY:
                    moves.append(f"{row + 1} {col + 1} {solution[row][col]}")
        script = "\n".join(moves) + "\n"
        out = io.StringIO()
        code = cli.main(["play", "--puzzle", EASY_PUZZLE], stdin=io.StringIO(script), stdout=out)
        text = out.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("given clue", text)
        self.assertIn("row col value", text)
        self.assertIn("Congratulations! You solved the puzzle.", text)

    def test_play_hint_check_new_and_quit(self):
        script = "check\nhint 1 3\ncheck\nclear 1 3\nnew easy\nquit\n"
        out = io.StringIO()
        code = cli.main(
            ["play", "--puzzle", EASY_PUZZLE],
            stdin=io.StringIO(script),
            stdout=out,
        )
        text = out.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("No mistakes so far", text)
        self.assertIn("Hint: r1c3 = 4", text)
        self.assertIn("New easy puzzle.", text)

    def test_play_bad_commands(self):
        script = "1 2\nfoo\n1 1 x\n1 3 1\nhint 9 9\ncheck\nsolve\n"
        out = io.StringIO()
        code = cli.main(["play", "--puzzle", EASY_PUZZLE], stdin=io.StringIO(script), stdout=out)
        text = out.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("Unknown", text)
        self.assertIn("Usage: row col value", text)
        # 1 in r1c3 is wrong but has no conflict.
        self.assertIn("1 wrong cell: r1c3", text)
        self.assertIn("Cell r9c9 is not empty.", text)
        self.assertIn("Solution:", text)

    def test_default_command_is_play(self):
        out = io.StringIO()
        code = cli.main(["--difficulty", "easy", "--seed", "5"], stdin=io.StringIO("quit\n"), stdout=out)
        self.assertEqual(code, 0)
        self.assertIn("Sudoku - type 'help' for commands.", out.getvalue())
        self.assertIn("Difficulty: easy", out.getvalue())

    def test_play_rejects_bad_puzzle(self):
        out = io.StringIO()
        code = cli.main(["play", "--puzzle", "abc"], stdin=io.StringIO(""), stdout=out)
        self.assertEqual(code, 1)
        self.assertIn("Error:", out.getvalue())

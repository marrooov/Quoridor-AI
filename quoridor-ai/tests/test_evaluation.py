
import unittest

from ai.evaluation import (
    calculate_distance_score,
    evaluate_positions,
    evaluate_state,
    evaluate_game_state,
    evaluate_terminal_state
)
from game.game_state import create_initial_state


class TestEvaluation(unittest.TestCase):

    def setUp(self):
        self.state = create_initial_state()

    def test_calculate_distance_score(self):
        self.assertEqual(calculate_distance_score(3, 6), 3)

    def test_closer_distance_gives_better_score(self):
        score1 = evaluate_positions(3, 6, 5, 5)
        score2 = evaluate_positions(4, 6, 5, 5)

        self.assertGreater(score1, score2)

    def test_more_walls_gives_better_score(self):
        score = evaluate_positions(5, 5, 8, 6)
        self.assertEqual(score, 1.0)

    def test_equal_positions_and_walls_give_zero(self):
        self.assertEqual(evaluate_positions(5, 5, 5, 5), 0)

    def test_negative_distance_is_rejected(self):
        with self.assertRaises(ValueError):
            calculate_distance_score(-1, 5)

    def test_negative_walls_are_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_positions(5, 5, -1, 5)

    def test_more_than_max_walls_is_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_positions(5, 5, 11, 5)

    def test_evaluate_initial_state(self):
        self.assertEqual(evaluate_state(self.state, "Red"), 0)

    def test_evaluate_from_both_players_perspective(self):
        self.state["players"]["Red"]["position"] = (5, 4)

        red_score = evaluate_state(self.state, "Red")
        blue_score = evaluate_state(self.state, "Blue")

        self.assertGreater(red_score, 0)
        self.assertLess(blue_score, 0)

    def test_more_walls_improves_player_score(self):
        self.state["players"]["Red"]["walls_remaining"] = 8
        self.state["players"]["Blue"]["walls_remaining"] = 5

        self.assertEqual(evaluate_state(self.state, "Red"), 1.5)

    def test_winning_terminal_state(self):
        self.state["players"]["Red"]["position"] = (0, 4)

        self.assertEqual(evaluate_terminal_state(self.state, "Red"), 10000)

    def test_losing_terminal_state(self):
        self.state["players"]["Blue"]["position"] = (8, 4)

        self.assertEqual(evaluate_terminal_state(self.state, "Red"), -10000)

    def test_terminal_state_from_winner_perspective(self):
        self.state["players"]["Blue"]["position"] = (8, 4)

        self.assertEqual(evaluate_state(self.state, "Blue"), 10000)

    def test_state_without_winner(self):
        self.assertEqual(evaluate_terminal_state(self.state, "Red"), 0)

    def test_invalid_player(self):
        with self.assertRaises(ValueError):
            evaluate_state(self.state, "Green")

    def test_old_function_name_still_works(self):
        self.assertEqual(
            evaluate_game_state(self.state, "Red"),
            evaluate_state(self.state, "Red")
        )


if __name__ == "__main__":
    unittest.main()

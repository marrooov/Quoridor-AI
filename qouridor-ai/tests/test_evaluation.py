
import unittest

from ai.evaluation import (
    calculate_distance_score,
    evaluate_positions,
    evaluate_terminal_state
)


class TestEvaluation(unittest.TestCase):

    def test_calculate_distance_score(self):
        score = calculate_distance_score(3, 6)
        self.assertEqual(score, 3)

    def test_closer_distance_gives_better_score(self):
        score1 = evaluate_positions(3, 6, 5, 5)
        score2 = evaluate_positions(4, 6, 5, 5)

        self.assertGreater(score1, score2)

    def test_more_walls_gives_better_score(self):
        score = evaluate_positions(5, 5, 8, 6)
        self.assertEqual(score, 1.0)

    def test_equal_positions_and_walls_give_zero(self):
        score = evaluate_positions(5, 5, 5, 5)
        self.assertEqual(score, 0)

    def test_negative_distance_is_rejected(self):
        with self.assertRaises(ValueError):
            calculate_distance_score(-1, 5)

    def test_negative_walls_are_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_positions(5, 5, -1, 5)

    def test_more_than_max_walls_is_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_positions(5, 5, 11, 5)

    def test_winning_state(self):
        self.assertEqual(
            evaluate_terminal_state("Red", "Red"),
            10000
        )

    def test_losing_state(self):
        self.assertEqual(
            evaluate_terminal_state("Blue", "Red"),
            -10000
        )

    def test_state_without_winner(self):
        self.assertEqual(
            evaluate_terminal_state(None, "Red"),
            0
        )


if __name__ == "__main__":
    unittest.main()

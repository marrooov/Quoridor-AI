import json
import unittest

from game.game_rules import validate_action
from game.game_state import create_initial_state
from simulation.game_controller import GameController, HUMAN_VS_HUMAN
from simulation.match_runner import (
    calculate_win_rate,
    run_match,
    run_multiple_matches,
)


class MatchRunnerTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.result = run_match(red_depth=1, blue_depth=1)

    def test_match_has_winner_and_turn_count(self):
        self.assertTrue(self.result["completed"])
        self.assertIn(self.result["winner"], ("Red", "Blue"))
        self.assertEqual(
            self.result["total_turns"], len(self.result["history"])
        )

    def test_history_replays_to_the_same_result(self):
        actions = [dict(entry) for entry in self.result["history"]]
        game = GameController(lambda state, side: actions.pop(0))
        game.start_game(HUMAN_VS_HUMAN)

        for entry in self.result["history"]:
            self.assertEqual(game.state["current_player"], entry["player"])
            self.assertTrue(game.execute_turn())

        self.assertEqual(game.state["winner"], self.result["winner"])

    def test_wall_counts(self):
        for side, walls in self.result["walls"].items():
            placed = sum(
                e["player"] == side and e["type"] == "wall"
                for e in self.result["history"]
            )
            self.assertEqual(walls["used"], placed)
            self.assertEqual(walls["used"] + walls["remaining"], 10)

    def test_turn_limit_gives_unfinished_match(self):
        result = run_match(1, 1, max_turns=3)

        self.assertFalse(result["completed"])
        self.assertIsNone(result["winner"])
        self.assertEqual(result["total_turns"], 3)

    def test_batch_is_independent_and_summarised(self):
        results = run_multiple_matches(2, 1, 1)
        first, second = results["matches"]
        summary = results["summary"]

        # No seed: a fresh state each time gives the same game.
        self.assertEqual(first, second)
        self.assertEqual(summary["total_matches"], 2)
        self.assertEqual(summary["completed_matches"], 2)
        self.assertEqual(summary["red_wins"] + summary["blue_wins"], 2)
        json.dumps(results)

    def test_seed_is_reproducible_and_legal(self):
        first = run_match(1, 1, max_turns=6, seed=7)

        self.assertEqual(first, run_match(1, 1, max_turns=6, seed=7))

        action = dict(first["history"][0])
        self.assertTrue(
            validate_action(create_initial_state(), "Red", action)
        )

    def test_win_rate_ignores_unfinished_matches(self):
        results = [
            {"completed": True, "winner": "Red"},
            {"completed": True, "winner": "Blue"},
            {"completed": False, "winner": None},
        ]

        self.assertEqual(calculate_win_rate(results, "Red"), 0.5)
        self.assertEqual(calculate_win_rate([], "Red"), 0.0)

        with self.assertRaises(ValueError):
            calculate_win_rate(results, "Green")

    def test_invalid_number_of_matches(self):
        with self.assertRaises(ValueError):
            run_multiple_matches(0)

        with self.assertRaises(TypeError):
            run_multiple_matches(1.5)


if __name__ == "__main__":
    unittest.main()

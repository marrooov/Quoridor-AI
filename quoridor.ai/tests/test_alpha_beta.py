import random
import unittest
from unittest.mock import patch

from ai import alpha_beta as ab
from ai.minimax import apply_action
from game.game_state import copy_state, create_initial_state
from game.legal_actions import get_legal_actions
from game.game_rules import get_winner
from tests.comparison import make_state, run_minimax


class MatchesMinimaxTests(unittest.TestCase):

    def assert_matches(self, state, depth):
        score, action, minimax_nodes = run_minimax(state, depth)
        result = ab.alpha_beta_search(state, depth)

        self.assertEqual(result.score, score)
        self.assertEqual(result.action, action)
        self.assertLessEqual(result.nodes, minimax_nodes)

        return result.nodes, minimax_nodes

    def test_initial_state(self):
        pruned, full = self.assert_matches(create_initial_state(), 2)

        self.assertLess(pruned, full)

    def test_deeper_search_without_walls(self):
        state = make_state(red=(5, 4), blue=(3, 4), walls=(0, 0))

        for depth in (1, 2, 3, 4, 5):
            with self.subTest(depth=depth):
                self.assert_matches(state, depth)

    def test_blue_as_max(self):
        self.assert_matches(
            make_state(red=(4, 0), blue=(5, 4), walls=(1, 1), turn="Blue"), 2
        )

    def test_immediate_win(self):
        self.assert_matches(make_state(red=(1, 4), blue=(4, 0)), 2)

    def test_opponent_about_to_win(self):
        self.assert_matches(make_state(red=(5, 6), blue=(7, 2)), 2)

    def test_random_positions(self):
        rng = random.Random(7)

        for game in range(6):
            state = make_state(walls=(1, 1))

            for _ in range(rng.randint(2, 10)):
                next_state = apply_action(
                    state, rng.choice(get_legal_actions(state))
                )

                if get_winner(next_state) is not None:
                    break

                state = next_state

            with self.subTest(game=game):
                self.assert_matches(state, 2)


class PruningRuleTests(unittest.TestCase):
    """A hand-made tree: MAX root, two MIN children, known leaf values."""

    def search(self, second_leaf):
        tree = {"root": ["a", "b"], "a": ["a1", "a2"], "b": ["b1", "b2"]}
        values = {"a1": 3, "a2": 5, "b1": second_leaf, "b2": 100}
        visited = []

        def child(state, name):
            visited.append(name)
            turn = "Blue" if state["current_player"] == "Red" else "Red"
            return {"name": name, "current_player": turn}

        with patch.object(ab, "get_winner", return_value=None), \
                patch.object(ab, "get_legal_actions",
                             lambda s, p: tree[s["name"]]), \
                patch.object(ab, "apply_action", child), \
                patch.object(ab, "evaluate_state",
                             lambda s, p: values[s["name"]]):
            result = ab.alpha_beta_search(
                {"name": "root", "current_player": "Red"}, 2
            )

        return result, visited

    def test_prunes_when_beta_is_below_alpha(self):
        result, visited = self.search(second_leaf=2)

        self.assertNotIn("b2", visited)
        self.assertEqual((result.score, result.action), (3, "a"))
        self.assertEqual(result.nodes, 6)

    def test_prunes_when_beta_equals_alpha(self):
        result, visited = self.search(second_leaf=3)

        self.assertNotIn("b2", visited)
        self.assertEqual((result.score, result.action), (3, "a"))

    def test_no_pruning_when_beta_is_above_alpha(self):
        result, visited = self.search(second_leaf=4)

        self.assertIn("b2", visited)
        self.assertEqual((result.score, result.action), (4, "b"))
        self.assertEqual(result.nodes, 7)


class InterfaceTests(unittest.TestCase):

    def test_get_best_action(self):
        state = make_state(red=(1, 4), blue=(4, 0))

        self.assertEqual(
            ab.get_best_action(state),
            {"type": "move", "destination": (0, 4)},
        )

    def test_state_is_not_modified(self):
        state = make_state(red=(5, 4), blue=(3, 4))
        before = copy_state(state)

        ab.alpha_beta_search(state, 2)

        self.assertEqual(state, before)

    def test_finished_game_returns_none(self):
        state = create_initial_state()
        state["status"] = "finished"

        self.assertIsNone(ab.get_best_action(state))

    def test_invalid_depth(self):
        state = create_initial_state()

        with self.assertRaises(ValueError):
            ab.get_best_action(state, 0)

        for depth in (1.5, True):
            with self.assertRaises(TypeError):
                ab.get_best_action(state, depth)


if __name__ == "__main__":
    unittest.main()

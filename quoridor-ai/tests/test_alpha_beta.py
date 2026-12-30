import unittest

from ai.alpha_beta import alpha_beta, get_best_action
from ai.minimax import minimax
from game.game_state import copy_state, create_initial_state


def sample_states():
    """Small positions (no walls left) plus one with walls."""

    for red, blue, player in [
        ((8, 4), (0, 4), "Red"),
        ((5, 4), (4, 4), "Blue"),
        ((1, 4), (4, 0), "Red"),
    ]:
        state = create_initial_state()
        state["players"]["Red"]["position"] = red
        state["players"]["Blue"]["position"] = blue
        state["current_player"] = player

        for data in state["players"].values():
            data["walls_remaining"] = 0

        yield state, 3

    yield create_initial_state(), 2


class AlphaBetaTests(unittest.TestCase):

    def test_matches_minimax(self):
        for state, depth in sample_states():
            player = state["current_player"]

            self.assertEqual(
                alpha_beta(state, depth, player),
                minimax(state, depth, player),
            )

    def test_prunes_nodes(self):
        state = create_initial_state()

        for data in state["players"].values():
            data["walls_remaining"] = 0

        stats = {}
        alpha_beta(state, 3, "Red", stats=stats)

        # Count the full tree (no pruning) for comparison.
        full = {}

        def count(node, depth):
            from ai.minimax import apply_action
            from game.legal_actions import get_legal_actions

            full["nodes"] = full.get("nodes", 0) + 1

            if depth:
                for action in get_legal_actions(node):
                    count(apply_action(node, action), depth - 1)

        count(state, 3)

        self.assertLess(stats["nodes"], full["nodes"])

    def test_state_is_not_modified(self):
        state = create_initial_state()
        before = copy_state(state)

        get_best_action(state, 2)

        self.assertEqual(state, before)

    def test_invalid_depth(self):
        with self.assertRaises(ValueError):
            get_best_action(create_initial_state(), 0)


if __name__ == "__main__":
    unittest.main()

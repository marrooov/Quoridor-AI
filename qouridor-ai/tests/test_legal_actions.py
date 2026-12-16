
import unittest

from game.legal_actions import get_legal_actions
from game.game_state import create_initial_state, copy_state


class LegalActionsTests(unittest.TestCase):

    def setUp(self):
        self.state = create_initial_state()

    def test_initial_state_has_legal_moves(self):
        actions = get_legal_actions(self.state)

        moves = [a for a in actions if a["type"] == "move"]

        self.assertEqual(len(moves), 3)

    def test_initial_state_has_legal_walls(self):
        actions = get_legal_actions(self.state)

        walls = [a for a in actions if a["type"] == "wall"]

        self.assertEqual(len(walls), 128)

    def test_move_action_format(self):
        actions = get_legal_actions(self.state)

        move = next(a for a in actions if a["type"] == "move")

        self.assertEqual(
            set(move.keys()),
            {"type", "destination"}
        )

    def test_wall_action_format(self):
        actions = get_legal_actions(self.state)

        wall = next(a for a in actions if a["type"] == "wall")

        self.assertEqual(
            set(wall.keys()),
            {"type", "row", "col", "orientation"}
        )

    def test_wall_positions_are_in_range(self):
        actions = get_legal_actions(self.state)

        walls = [a for a in actions if a["type"] == "wall"]

        for wall in walls:
            self.assertIn(wall["row"], range(8))
            self.assertIn(wall["col"], range(8))

    def test_wall_orientations_are_valid(self):
        actions = get_legal_actions(self.state)

        walls = [a for a in actions if a["type"] == "wall"]

        for wall in walls:
            self.assertIn(
                wall["orientation"],
                ("horizontal", "vertical")
            )

    def test_no_walls_remaining(self):
        self.state["players"]["Red"]["walls_remaining"] = 0

        actions = get_legal_actions(self.state)

        self.assertTrue(
            all(action["type"] == "move" for action in actions)
        )

    def test_wrong_player_turn(self):
        self.assertEqual(
            get_legal_actions(self.state, "Blue"),
            []
        )

    def test_finished_game(self):
        self.state["status"] = "finished"

        self.assertEqual(get_legal_actions(self.state), [])

    def test_unknown_player(self):
        self.assertEqual(
            get_legal_actions(self.state, "Green"),
            []
        )

    def test_original_state_is_not_modified(self):
        before = copy_state(self.state)

        get_legal_actions(self.state)

        self.assertEqual(self.state, before)

    def test_no_duplicate_actions(self):
        actions = get_legal_actions(self.state)

        self.assertEqual(len(actions), len({
            str(action) for action in actions
        }))


if __name__ == "__main__":
    unittest.main()

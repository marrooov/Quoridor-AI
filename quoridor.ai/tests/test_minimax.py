import unittest
from unittest.mock import patch

from ai import minimax as mm
from game.game_rules import validate_action
from game.game_state import create_initial_state, copy_state


def move(row, col):
    return {"type": "move", "destination": (row, col)}


class MinimaxTests(unittest.TestCase):

    def setUp(self):
        self.state = create_initial_state()

    def place_pawns(self, red, blue):
        self.state["players"]["Red"]["position"] = red
        self.state["players"]["Blue"]["position"] = blue

    def remove_walls(self):
        for data in self.state["players"].values():
            data["walls_remaining"] = 0

    def test_red_takes_immediate_win(self):
        self.place_pawns((1, 4), (4, 0))

        for depth in (1, 2):
            self.assertEqual(
                mm.get_best_action(self.state, depth), move(0, 4)
            )

    def test_blue_as_max_takes_immediate_win(self):
        self.place_pawns((4, 0), (7, 4))
        self.state["current_player"] = "Blue"

        self.assertEqual(mm.get_best_action(self.state, 2), move(8, 4))

    def test_blocks_opponent_about_to_win(self):
        self.place_pawns((5, 6), (7, 2))

        action = mm.get_best_action(self.state, 2)

        self.assertEqual(action["type"], "wall")
        after = mm.apply_action(self.state, action)
        self.assertFalse(
            validate_action(after, "Blue", move(8, 2))
        )

    def test_hand_checked_position_without_walls(self):
        # Red steps to (7,4), Blue replies (1,4): distances 7 and 7.
        self.remove_walls()

        self.assertEqual(
            mm.minimax(self.state, 2, "Red"), (0, move(7, 4))
        )

    def test_selected_action_is_legal(self):
        action = mm.get_best_action(self.state, 1)

        self.assertTrue(validate_action(self.state, "Red", action))

    def test_state_is_not_modified(self):
        self.place_pawns((5, 4), (3, 4))
        before = copy_state(self.state)

        mm.get_best_action(self.state, 2)

        self.assertEqual(self.state, before)

    def test_turns_alternate(self):
        self.remove_walls()
        turns = []
        real = mm.get_legal_actions

        def spy(state, player):
            turns.append(player)
            return real(state, player)

        with patch.object(mm, "get_legal_actions", spy):
            mm.get_best_action(self.state, 3)

        # Depth-first order: root, first child, its 3 children, ...
        self.assertEqual(turns[:3], ["Red", "Blue", "Red"])
        self.assertEqual(turns.count("Red"), 1 + 9)
        self.assertEqual(turns.count("Blue"), 3)

    def test_apply_wall_action(self):
        action = {
            "type": "wall", "row": 3, "col": 3,
            "orientation": "horizontal",
        }

        after = mm.apply_action(self.state, action)

        self.assertEqual(after["walls"]["horizontal"], [(3, 3)])
        self.assertEqual(after["players"]["Red"]["walls_remaining"], 9)
        self.assertEqual(after["current_player"], "Blue")
        self.assertEqual(self.state, create_initial_state())

    def test_finished_game_returns_none(self):
        self.state["status"] = "finished"

        self.assertIsNone(mm.get_best_action(self.state))

    def test_no_legal_actions(self):
        with patch.object(mm, "get_legal_actions", return_value=[]):
            self.assertIsNone(mm.get_best_action(self.state))
            self.assertEqual(mm.minimax(self.state, 2, "Red"), (0, None))

    def test_invalid_depth(self):
        for depth in (0, -1):
            with self.assertRaises(ValueError):
                mm.get_best_action(self.state, depth)

        with self.assertRaises(TypeError):
            mm.get_best_action(self.state, 1.5)


if __name__ == "__main__":
    unittest.main()

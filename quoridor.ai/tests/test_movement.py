import unittest

from game.game_state import create_initial_state
from game.movement import (
    get_legal_moves,
    get_jump_moves,
    is_move_valid
)


class MovementTests(unittest.TestCase):

    def setUp(self):
        self.state = create_initial_state()

    def set_positions(self, red, blue):
        self.state["players"]["Red"]["position"] = red
        self.state["players"]["Blue"]["position"] = blue

    def test_initial_movement(self):
        self.assertEqual(
            set(get_legal_moves(self.state)),
            {(7, 4), (8, 3), (8, 5)}
        )

    def test_normal_movement(self):
        self.set_positions((4, 4), (0, 4))

        self.assertEqual(
            set(get_legal_moves(self.state)),
            {(3, 4), (5, 4), (4, 3), (4, 5)}
        )

    def test_board_edges(self):
        self.set_positions((0, 0), (8, 4))

        self.assertEqual(
            set(get_legal_moves(self.state)),
            {(0, 1), (1, 0)}
        )

    def test_outside_board(self):
        self.assertFalse(
            is_move_valid(self.state, (9, 4))
        )

    def test_own_position(self):
        self.assertFalse(
            is_move_valid(self.state, (8, 4))
        )

    def test_normal_diagonal_invalid(self):
        self.set_positions((4, 4), (0, 4))

        self.assertFalse(
            is_move_valid(self.state, (3, 3))
        )

    def test_horizontal_wall(self):
        self.set_positions((4, 4), (0, 4))

        self.state["walls"]["horizontal"].append(
            (3, 4)
        )

        self.assertFalse(
            is_move_valid(self.state, (3, 4))
        )

    def test_vertical_wall(self):
        self.set_positions((4, 4), (0, 4))

        self.state["walls"]["vertical"].append(
            (4, 4)
        )

        self.assertFalse(
            is_move_valid(self.state, (4, 5))
        )

    def test_vertical_straight_jump(self):
        self.set_positions((4, 4), (3, 4))

        self.assertEqual(
            get_jump_moves(self.state),
            [(2, 4)]
        )

    def test_horizontal_straight_jump(self):
        self.set_positions((4, 4), (4, 5))

        self.assertEqual(
            get_jump_moves(self.state),
            [(4, 6)]
        )

    def test_opponent_position_invalid(self):
        self.set_positions((4, 4), (3, 4))

        self.assertFalse(
            is_move_valid(self.state, (3, 4))
        )

    def test_blocked_vertical_jump(self):
        self.set_positions((4, 4), (3, 4))

        self.state["walls"]["horizontal"].append(
            (2, 4)
        )

        self.assertEqual(
            set(get_jump_moves(self.state)),
            {(3, 3), (3, 5)}
        )

    def test_blocked_horizontal_jump(self):
        self.set_positions((4, 4), (4, 5))

        self.state["walls"]["vertical"].append(
            (4, 5)
        )

        self.assertEqual(
            set(get_jump_moves(self.state)),
            {(3, 5), (5, 5)}
        )

    def test_boundary_diagonal_jump(self):
        self.set_positions((1, 4), (0, 4))

        self.assertEqual(
            set(get_jump_moves(self.state)),
            {(0, 3), (0, 5)}
        )

    def test_horizontal_boundary_jump(self):
        self.set_positions((4, 7), (4, 8))

        self.assertEqual(
            set(get_jump_moves(self.state)),
            {(3, 8), (5, 8)}
        )

    def test_wall_between_players(self):
        self.set_positions((4, 4), (3, 4))

        self.state["walls"]["horizontal"].append(
            (3, 4)
        )

        self.assertEqual(
            get_jump_moves(self.state),
            []
        )

    def test_blocked_diagonal(self):
        self.set_positions((4, 4), (3, 4))

        self.state["walls"]["horizontal"].append(
            (2, 4)
        )

        self.state["walls"]["vertical"].append(
            (3, 3)
        )

        self.assertEqual(
            get_jump_moves(self.state),
            [(3, 5)]
        )

    def test_diagonal_when_straight_available(self):
        self.set_positions((4, 4), (3, 4))

        self.assertFalse(
            is_move_valid(self.state, (3, 3))
        )

    def test_blue_turn(self):
        self.state["current_player"] = "Blue"

        self.assertEqual(
            set(get_legal_moves(self.state)),
            {(1, 4), (0, 3), (0, 5)}
        )

    def test_finished_game(self):
        self.state["status"] = "finished"
        self.state["winner"] = "Red"

        self.assertEqual(
            get_legal_moves(self.state),
            []
        )


if __name__ == "__main__":
    unittest.main()
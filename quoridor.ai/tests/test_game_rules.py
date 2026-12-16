import unittest

from ai.pathfinding import find_shortest_path
from game.game_rules import (
    get_winner,
    is_game_over,
    validate_action,
)
from game.game_state import create_initial_state, copy_state


def move(destination):
    return {"type": "move", "destination": destination}


def wall(row, col, orientation):
    return {
        "type": "wall",
        "row": row,
        "col": col,
        "orientation": orientation,
    }


class ActionValidationTests(unittest.TestCase):

    def setUp(self):
        self.state = create_initial_state()

    # ---------- moves ----------

    def test_legal_move(self):
        self.assertTrue(validate_action(self.state, "Red", move((7, 4))))

    def test_illegal_move(self):
        self.assertFalse(validate_action(self.state, "Red", move((6, 4))))

    def test_move_outside_board(self):
        self.assertFalse(validate_action(self.state, "Red", move((9, 4))))

    def test_move_accepts_list_destination(self):
        self.assertTrue(validate_action(self.state, "Red", move([7, 4])))

    def test_move_missing_destination(self):
        self.assertFalse(validate_action(self.state, "Red", {"type": "move"}))

    # ---------- walls ----------

    def test_legal_wall(self):
        self.assertTrue(
            validate_action(self.state, "Red", wall(3, 3, "horizontal"))
        )

    def test_wall_out_of_range(self):
        self.assertFalse(
            validate_action(self.state, "Red", wall(8, 0, "horizontal"))
        )

    def test_wall_overlap_rejected(self):
        self.state["walls"]["horizontal"].append((3, 3))

        self.assertFalse(
            validate_action(self.state, "Red", wall(3, 4, "horizontal"))
        )

    def test_wall_crossing_rejected(self):
        self.state["walls"]["horizontal"].append((3, 3))

        self.assertFalse(
            validate_action(self.state, "Red", wall(3, 3, "vertical"))
        )

    def test_wall_with_no_walls_remaining(self):
        self.state["players"]["Red"]["walls_remaining"] = 0

        self.assertFalse(
            validate_action(self.state, "Red", wall(3, 3, "horizontal"))
        )

    def test_wall_missing_fields(self):
        self.assertFalse(
            validate_action(self.state, "Red", {"type": "wall", "row": 3})
        )

    # ---------- general ----------

    def test_wrong_player_turn(self):
        self.assertFalse(validate_action(self.state, "Blue", move((1, 4))))

    def test_blue_turn_valid(self):
        self.state["current_player"] = "Blue"

        self.assertTrue(validate_action(self.state, "Blue", move((1, 4))))

    def test_unknown_player(self):
        self.assertFalse(validate_action(self.state, "Green", move((7, 4))))

    def test_unknown_action_type(self):
        self.assertFalse(
            validate_action(self.state, "Red", {"type": "jump"})
        )

    def test_action_not_a_dict(self):
        self.assertFalse(validate_action(self.state, "Red", "move"))
        self.assertFalse(validate_action(self.state, "Red", None))

    def test_finished_game_rejects_everything(self):
        self.state["status"] = "finished"

        self.assertFalse(validate_action(self.state, "Red", move((7, 4))))
        self.assertFalse(
            validate_action(self.state, "Red", wall(3, 3, "horizontal"))
        )


class RoutePreservationTests(unittest.TestCase):

    def setUp(self):
        self.state = create_initial_state()

    def test_barrier_with_one_gap_keeps_routes(self):
        # Horizontal walls under row 3 cover columns 0-7; column 8 is open.
        for col in (0, 2, 4, 6):
            self.state["walls"]["horizontal"].append((3, col))

        self.assertIsNotNone(find_shortest_path(self.state, "Red"))
        self.assertIsNotNone(find_shortest_path(self.state, "Blue"))
        self.assertTrue(
            validate_action(self.state, "Red", wall(0, 0, "horizontal"))
        )

    def test_trapped_pawn_wall_is_rejected(self):
        """Red in corner (8,0); row 8 is sealed from row 7 except at
        column 8. A vertical wall at (7,7) cuts column 8 off -> rejected."""

        self.state["players"]["Red"]["position"] = (8, 0)

        for col in (0, 2, 4, 6):
            self.state["walls"]["horizontal"].append((7, col))

        # Before the proposed wall Red still has a route (via column 8).
        self.assertIsNotNone(find_shortest_path(self.state, "Red"))

        self.assertFalse(
            validate_action(self.state, "Red", wall(7, 7, "vertical"))
        )

    def test_rejected_wall_does_not_modify_state(self):
        self.state["players"]["Red"]["position"] = (8, 0)
        for col in (0, 2, 4, 6):
            self.state["walls"]["horizontal"].append((7, col))

        before = copy_state(self.state)

        self.assertFalse(
            validate_action(self.state, "Red", wall(7, 7, "vertical"))
        )

        self.assertEqual(self.state, before)

    def test_valid_action_does_not_modify_state(self):
        before = copy_state(self.state)

        self.assertTrue(
            validate_action(self.state, "Red", wall(3, 3, "horizontal"))
        )
        self.assertTrue(validate_action(self.state, "Red", move((7, 4))))

        self.assertEqual(self.state, before)


class EndGameTests(unittest.TestCase):

    def setUp(self):
        self.state = create_initial_state()

    def test_no_winner_at_start(self):
        self.assertIsNone(get_winner(self.state))
        self.assertFalse(is_game_over(self.state))

    def test_red_wins_on_row_0(self):
        self.state["players"]["Red"]["position"] = (0, 3)

        self.assertEqual(get_winner(self.state), "Red")
        self.assertTrue(is_game_over(self.state))

    def test_blue_wins_on_row_8(self):
        self.state["players"]["Blue"]["position"] = (8, 5)

        self.assertEqual(get_winner(self.state), "Blue")
        self.assertTrue(is_game_over(self.state))

    def test_red_on_row_8_is_not_a_win(self):
        # Red starts on row 8 (its own start row): no winner.
        self.assertIsNone(get_winner(self.state))

    def test_blue_on_row_0_is_not_a_win(self):
        # Blue starts on row 0 (its own start row): no winner.
        self.assertEqual(self.state["players"]["Blue"]["position"][0], 0)
        self.assertIsNone(get_winner(self.state))

    def test_not_over_one_step_before_goal(self):
        self.state["players"]["Red"]["position"] = (1, 4)

        self.assertFalse(is_game_over(self.state))


if __name__ == "__main__":
    unittest.main()
import unittest

from game.game_state import create_initial_state
from game.movement import is_wall_blocking
from game.wall_manager import (
    get_blocked_edges,
    is_wall_placement_valid,
    place_wall,
    wall_edges,
)


class WallManagerTests(unittest.TestCase):

    def setUp(self):
        self.state = create_initial_state()

    # ---------- edges ----------

    def test_horizontal_wall_edges(self):
        self.assertEqual(
            wall_edges(3, 4, "horizontal"),
            [((3, 4), (4, 4)), ((3, 5), (4, 5))]
        )

    def test_vertical_wall_edges(self):
        self.assertEqual(
            wall_edges(3, 4, "vertical"),
            [((3, 4), (3, 5)), ((4, 4), (4, 5))]
        )

    def test_horizontal_wall_blocks_exactly_two_passages(self):
        place_wall(self.state, 3, 4, "horizontal")

        self.assertEqual(
            get_blocked_edges(self.state),
            {
                frozenset({(3, 4), (4, 4)}),
                frozenset({(3, 5), (4, 5)}),
            }
        )

    def test_vertical_wall_blocks_exactly_two_passages(self):
        place_wall(self.state, 3, 4, "vertical")

        self.assertEqual(
            get_blocked_edges(self.state),
            {
                frozenset({(3, 4), (3, 5)}),
                frozenset({(4, 4), (4, 5)}),
            }
        )

    def test_matches_movement_module(self):
        """Every wall must agree with game.movement.is_wall_blocking."""

        for orientation in ("horizontal", "vertical"):
            for row in range(8):
                for col in range(8):
                    state = create_initial_state()
                    place_wall(state, row, col, orientation)

                    blocked_by_movement = set()
                    for r in range(9):
                        for c in range(9):
                            for dr, dc in ((1, 0), (0, 1)):
                                a, b = (r, c), (r + dr, c + dc)
                                if b[0] > 8 or b[1] > 8:
                                    continue
                                if is_wall_blocking(state, a, b):
                                    blocked_by_movement.add(
                                        frozenset((a, b))
                                    )

                    self.assertEqual(
                        blocked_by_movement,
                        get_blocked_edges(state),
                        (row, col, orientation)
                    )
                    self.assertEqual(len(blocked_by_movement), 2)

    # ---------- anchors ----------

    def test_valid_corner_anchors(self):
        for orientation in ("horizontal", "vertical"):
            self.assertTrue(
                is_wall_placement_valid(self.state, 0, 0, orientation)
            )
            self.assertTrue(
                is_wall_placement_valid(self.state, 7, 7, orientation)
            )

    def test_out_of_range_anchors(self):
        for orientation in ("horizontal", "vertical"):
            for row, col in [(-1, 0), (0, -1), (8, 0), (0, 8), (8, 8)]:
                with self.subTest(row=row, col=col, o=orientation):
                    self.assertFalse(
                        is_wall_placement_valid(
                            self.state, row, col, orientation
                        )
                    )

    def test_invalid_orientation(self):
        self.assertFalse(
            is_wall_placement_valid(self.state, 3, 3, "diagonal")
        )

    def test_non_integer_anchor(self):
        self.assertFalse(
            is_wall_placement_valid(self.state, 3.0, 3, "horizontal")
        )
        self.assertFalse(
            is_wall_placement_valid(self.state, True, 3, "horizontal")
        )

    # ---------- overlap / crossing ----------

    def test_same_wall_twice_rejected(self):
        place_wall(self.state, 3, 3, "horizontal")

        self.assertFalse(
            is_wall_placement_valid(self.state, 3, 3, "horizontal")
        )

    def test_horizontal_overlap_rejected(self):
        place_wall(self.state, 3, 3, "horizontal")

        self.assertFalse(
            is_wall_placement_valid(self.state, 3, 2, "horizontal")
        )
        self.assertFalse(
            is_wall_placement_valid(self.state, 3, 4, "horizontal")
        )

    def test_vertical_overlap_rejected(self):
        place_wall(self.state, 3, 3, "vertical")

        self.assertFalse(
            is_wall_placement_valid(self.state, 2, 3, "vertical")
        )
        self.assertFalse(
            is_wall_placement_valid(self.state, 4, 3, "vertical")
        )

    def test_crossing_rejected_both_ways(self):
        place_wall(self.state, 3, 3, "horizontal")
        self.assertFalse(
            is_wall_placement_valid(self.state, 3, 3, "vertical")
        )

        state = create_initial_state()
        place_wall(state, 3, 3, "vertical")
        self.assertFalse(
            is_wall_placement_valid(state, 3, 3, "horizontal")
        )

    def test_adjacent_non_overlapping_walls_allowed(self):
        place_wall(self.state, 3, 3, "horizontal")

        self.assertTrue(
            is_wall_placement_valid(self.state, 3, 5, "horizontal")
        )
        self.assertTrue(
            is_wall_placement_valid(self.state, 4, 3, "horizontal")
        )
        self.assertTrue(
            is_wall_placement_valid(self.state, 4, 3, "vertical")
        )
        self.assertTrue(
            is_wall_placement_valid(self.state, 3, 4, "vertical")
        )

    # ---------- inventory ----------

    def test_successful_placement_consumes_one_wall(self):
        place_wall(self.state, 3, 3, "horizontal")

        self.assertEqual(
            self.state["players"]["Red"]["walls_remaining"], 9
        )
        self.assertEqual(
            self.state["players"]["Blue"]["walls_remaining"], 10
        )
        self.assertEqual(self.state["walls"]["horizontal"], [(3, 3)])

    def test_blue_placement_consumes_blue_wall(self):
        place_wall(self.state, 2, 2, "vertical", player="Blue")

        self.assertEqual(
            self.state["players"]["Blue"]["walls_remaining"], 9
        )
        self.assertEqual(
            self.state["players"]["Red"]["walls_remaining"], 10
        )

    def test_no_walls_remaining_rejected(self):
        self.state["players"]["Red"]["walls_remaining"] = 0

        self.assertFalse(
            is_wall_placement_valid(self.state, 3, 3, "horizontal")
        )

    def test_failed_placement_changes_nothing(self):
        self.state["players"]["Red"]["walls_remaining"] = 0
        before = create_initial_state()
        before["players"]["Red"]["walls_remaining"] = 0

        with self.assertRaises(ValueError):
            place_wall(self.state, 3, 3, "horizontal")

        self.assertEqual(self.state, before)

    def test_invalid_placement_raises_and_keeps_count(self):
        place_wall(self.state, 3, 3, "horizontal")

        with self.assertRaises(ValueError):
            place_wall(self.state, 3, 4, "horizontal")

        self.assertEqual(
            self.state["players"]["Red"]["walls_remaining"], 9
        )
        self.assertEqual(self.state["walls"]["horizontal"], [(3, 3)])

    def test_finished_game_rejected(self):
        self.state["status"] = "finished"

        self.assertFalse(
            is_wall_placement_valid(self.state, 3, 3, "horizontal")
        )


if __name__ == "__main__":
    unittest.main()
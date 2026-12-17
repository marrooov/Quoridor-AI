import unittest
from interface.coords import (
    cell_center,
    cell_to_rect,
    screen_to_cell,
    screen_to_wall_anchor,
    wall_to_rect,
)
from interface.themes import CELL_SIZE, GRID_SIZE, GROOVE_SIZE


class TestCoordinateTranslation(unittest.TestCase):
    def test_all_81_cells_round_trip(self):
        for r in range(GRID_SIZE):
            for c in range(GRID_SIZE):
                cx, cy = cell_center(r, c)
                self.assertEqual(screen_to_cell(cx, cy), (r, c))

    def test_outside_board_returns_none(self):
        self.assertIsNone(screen_to_cell(0, 0))
        self.assertIsNone(screen_to_cell(-10, -10))
        self.assertIsNone(screen_to_cell(2000, 2000))

    def test_groove_click_returns_none_for_cell(self):
        # Right edge of cell (0, 0) + 2px lands inside the vertical groove
        x, y, w, _ = cell_to_rect(0, 0)
        groove_x = x + w + 2
        groove_y = y + 10
        self.assertIsNone(screen_to_cell(groove_x, groove_y))

    def test_wall_dimensions_and_anchor_snap(self):
        expected_len = 2 * CELL_SIZE + GROOVE_SIZE

        hx, hy, hw, hh = wall_to_rect(3, 4, "H")
        self.assertEqual((hw, hh), (expected_len, GROOVE_SIZE))

        vx, vy, vw, vh = wall_to_rect(3, 4, "V")
        self.assertEqual((vw, vh), (GROOVE_SIZE, expected_len))

        # Intersection at bottom-right of cell (3, 4) should snap back to (3, 4)
        c_x, c_y, c_w, c_h = cell_to_rect(3, 4)
        anchor = screen_to_wall_anchor(c_x + c_w + 3, c_y + c_h + 3)
        self.assertEqual(anchor, (3, 4))

    def test_invalid_wall_orientation_raises(self):
        with self.assertRaises(ValueError):
            wall_to_rect(0, 0, "D")


if __name__ == "__main__":
    unittest.main()
import unittest
from game.board import (
    BOARD_COLS,
    BOARD_ROWS,
    create_board,
    is_valid_position,
)


class TestBoard(unittest.TestCase):
    def test_board_dimensions(self):
        board = create_board()
        self.assertEqual(len(board), BOARD_ROWS)
        for row in board:
            self.assertEqual(len(row), BOARD_COLS)

    def test_total_valid_cells_count(self):
        valid_cells = [
            (r, c)
            for r in range(-5, 15)
            for c in range(-5, 15)
            if is_valid_position(r, c)
        ]
        self.assertEqual(len(valid_cells), 81)

    def test_corners_and_center(self):
        self.assertTrue(is_valid_position(0, 0))  # Top-left
        self.assertTrue(is_valid_position(0, 8))  # Top-right
        self.assertTrue(is_valid_position(8, 0))  # Bottom-left
        self.assertTrue(is_valid_position(8, 8))  # Bottom-right
        self.assertTrue(is_valid_position(4, 4))

    def test_out_of_range_positions(self):
        invalid_coords = [
            (-1, 0),   # Above top edge
            (0, -1),   # Left of left edge
            (9, 4),    # Below bottom edge
            (4, 9),    # Right of right edge
            (-1, -1),  # Negative corner
            (9, 9),    # Positive out-of-bounds corner
        ]
        for row, col in invalid_coords:
            with self.subTest(row=row, col=col):
                self.assertFalse(is_valid_position(row, col))


if __name__ == "__main__":
    unittest.main()
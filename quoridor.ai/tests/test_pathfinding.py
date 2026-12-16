import unittest

from ai.pathfinding import find_shortest_path, get_neighbors
from game.game_state import create_initial_state, copy_state
from game.wall_manager import get_blocked_edges, place_wall


class PathfindingTests(unittest.TestCase):

    def setUp(self):
        self.state = create_initial_state()

    # ---------- empty board ----------

    def test_empty_board_red(self):
        self.assertEqual(find_shortest_path(self.state, "Red"), 8)

    def test_empty_board_blue(self):
        self.assertEqual(find_shortest_path(self.state, "Blue"), 8)

    def test_already_on_target_row(self):
        self.state["players"]["Red"]["position"] = (0, 2)

        self.assertEqual(find_shortest_path(self.state, "Red"), 0)

    def test_return_path_empty_board(self):
        path = find_shortest_path(self.state, "Red", return_path=True)

        self.assertEqual(path[0], (8, 4))
        self.assertEqual(path[-1][0], 0)
        self.assertEqual(len(path) - 1, 8)

    # ---------- neighbors ----------

    def test_neighbors_corner(self):
        self.assertEqual(
            set(get_neighbors((0, 0), self.state)),
            {(0, 1), (1, 0)}
        )

    def test_neighbors_respect_walls(self):
        place_wall(self.state, 3, 4, "horizontal")  # blocks (3,4)-(4,4)
        place_wall(self.state, 4, 4, "vertical", player="Blue")

        self.assertEqual(
            set(get_neighbors((4, 4), self.state)),
            {(5, 4), (4, 3)}
        )

    # ---------- walls lengthen route ----------

    def test_wall_lengthens_red_route(self):
        # Blocks (7,3)-(8,3) and (7,4)-(8,4)
        place_wall(self.state, 7, 3, "horizontal")

        self.assertEqual(find_shortest_path(self.state, "Red"), 9)

    def test_wall_lengthens_blue_route(self):
        # Blocks (0,4)-(1,4) and (0,5)-(1,5)
        place_wall(self.state, 0, 4, "horizontal")

        self.assertEqual(find_shortest_path(self.state, "Blue"), 9)

    def test_path_never_crosses_blocked_edge(self):
        place_wall(self.state, 7, 3, "horizontal")
        place_wall(self.state, 5, 4, "horizontal", player="Blue")
        place_wall(self.state, 6, 5, "vertical")

        blocked = get_blocked_edges(self.state)

        for player in ("Red", "Blue"):
            path = find_shortest_path(self.state, player, return_path=True)

            self.assertIsNotNone(path)
            for a, b in zip(path, path[1:]):
                self.assertNotIn(frozenset((a, b)), blocked)

    # ---------- unreachable ----------

    def test_unreachable_target_returns_none(self):
        # Trap Red in the corner (8, 0). The two walls cross at the same
        # anchor, so they are added directly (place_wall would reject it).
        self.state["players"]["Red"]["position"] = (8, 0)
        self.state["walls"]["horizontal"].append((7, 0))
        self.state["walls"]["vertical"].append((7, 0))

        self.assertIsNone(find_shortest_path(self.state, "Red"))
        self.assertIsNone(
            find_shortest_path(self.state, "Red", return_path=True)
        )

    # ---------- temporary states ----------

    def test_temporary_state_does_not_modify_original(self):
        temp = copy_state(self.state)
        place_wall(temp, 7, 3, "horizontal")

        self.assertEqual(find_shortest_path(temp, "Red"), 9)
        self.assertEqual(find_shortest_path(self.state, "Red"), 8)


if __name__ == "__main__":
    unittest.main()
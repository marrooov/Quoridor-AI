import copy
import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
from interface.board_view import BoardView, apply_window_branding, draw_path_hint
from interface.themes import WINDOW_HEIGHT, WINDOW_WIDTH


class TestBoardView(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.surface = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def test_draw_does_not_mutate_state_and_switches_themes(self):
        apply_window_branding("Quoridor AI Test")
        view = BoardView("tabletop")

        state = {
            "p1_pos": (8, 4),
            "p2_pos": (0, 4),
            "walls": [(5, 3, "H"), (2, 4, "V")],
        }
        snapshot_before = copy.deepcopy(state)

        view.draw(self.surface, state)
        view.set_theme("midnight")
        view.draw(self.surface, state)

        self.assertEqual(state, snapshot_before)

    def test_draw_path_hint_handles_edge_cases(self):
        view = BoardView("tabletop")
        sample_path = [(8, 4), (7, 4), (6, 4), (6, 5)]

        draw_path_hint(self.surface, None, (230, 57, 70))
        view.draw_path_hint(self.surface, None)
        view.draw_path_hint(self.surface, [])
        view.draw_path_hint(self.surface, [(4, 4)])
        view.draw_path_hint(self.surface, sample_path, (230, 57, 70))


if __name__ == "__main__":
    unittest.main()
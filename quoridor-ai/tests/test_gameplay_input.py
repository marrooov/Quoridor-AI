import copy
import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

from ai.agents_config import HUMAN
from game.game_state import create_initial_state
from interface.board_view import BoardView
from interface.coords import cell_center, cell_to_rect, wall_to_rect
from interface.gameplay_input import (
    ActionFeedback,  # noqa: F401
    GameplayInputAdapter,
    HORIZONTAL,
    MODE_MOVE,
    MODE_WALL,
    VERTICAL,
    to_board_snapshot,
)
from interface.screen_state import AppState, InMemorySettings, ScreenStateMachine
from interface.themes import GROOVE_SIZE, WINDOW_HEIGHT, WINDOW_WIDTH
from interface.ui_widgets import MenuFonts
from simulation.game_controller import GameController


def motion(pos):
    return pygame.event.Event(pygame.MOUSEMOTION, {"pos": pos})


def click(pos, button=1):
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": pos, "button": button})


def key(k):
    return pygame.event.Event(pygame.KEYDOWN, {"key": k})


def anchor_pos(row, col):
    """Screen position at the center of groove intersection (row, col)."""
    x, y, w, h = cell_to_rect(row, col)
    return (x + w + GROOVE_SIZE // 2, y + h + GROOVE_SIZE // 2)


class MatchHarness:
    """Wires ScreenStateMachine + GameController + input adapter like the GUI."""

    def __init__(self, mode="human_vs_human", human_side="red", depth=1):
        self.sm = ScreenStateMachine(settings=InMemorySettings())
        self.sm.match_config.human_side = human_side
        self.sm.open_play()  # START_MENU -> MODE_SELECT
        if mode == "human_vs_human":
            self.sm.select_mode(mode)
        else:
            self.sm.select_mode(mode)
            profile = next(
                p for p in self.sm.difficulty_profiles if p.key == "easy"
            )
            self.sm.select_difficulty(profile)
        assert self.sm.state == AppState.GAMEPLAY

        self.queue = []
        self.adapter = GameplayInputAdapter(self.sm)

        def input_provider(state, side):
            return self.queue.pop(0) if self.queue else None

        def on_state_change(state):
            self.adapter.on_state_change(state)

        self.controller = GameController(input_provider, on_state_change)

        def submit(action):
            if self.controller.state is None:
                return False
            self.queue.append(dict(action))
            applied = self.controller.execute_turn()
            if not applied:
                self.queue.clear()
            return applied

        self.adapter.on_action = submit

        if mode == "human_vs_ai":
            ai_side = "Red" if human_side == "blue" else "Blue"
        else:
            ai_side = "Blue"
        self.controller.start_game(
            mode, ai_side=ai_side, red_depth=depth, blue_depth=depth
        )


class TestGameplayInputAdapter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.surface = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        cls.fonts = MenuFonts()

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    # --- pawn movement -------------------------------------------------

    def test_hover_previews_only_legal_destinations(self):
        h = MatchHarness()
        a = h.adapter
        before = copy.deepcopy(h.controller.state)

        self.assertTrue(a.is_board_input_enabled())
        self.assertEqual(a.mode, MODE_MOVE)
        self.assertEqual(a.legal_destinations(), {(7, 4), (8, 3), (8, 5)})

        # Hover legal destination.
        self.assertTrue(a.handle_event(motion(cell_center(7, 4))))
        self.assertEqual(a.hovered_destination, (7, 4))
        self.assertIsNone(a.hovered_wall_anchor)

        # Hover illegal cell (two rows away).
        a.handle_event(motion(cell_center(6, 4)))
        self.assertIsNone(a.hovered_destination)

        # Hover own occupied cell.
        a.handle_event(motion(cell_center(8, 4)))
        self.assertIsNone(a.hovered_destination)

        # Hover a groove (not a cell).
        a.handle_event(motion(anchor_pos(7, 4)))
        self.assertIsNone(a.hovered_destination)

        # No hover changed the controller/game state.
        self.assertEqual(h.controller.state, before)

    def test_click_legal_destination_moves_through_controller(self):
        h = MatchHarness()
        a = h.adapter

        a.handle_event(motion(cell_center(7, 4)))
        self.assertEqual(a.hovered_destination, (7, 4))
        self.assertTrue(a.handle_event(click(cell_center(7, 4), 1)))

        state = h.controller.state
        self.assertEqual(state["players"]["Red"]["position"], (7, 4))
        self.assertEqual(state["players"]["Red"]["walls_remaining"], 10)
        self.assertEqual(state["current_player"], "Blue")
        self.assertEqual(a.feedback.kind, "accepted")
        self.assertIn("e7", a.feedback.message)
        self.assertIsNone(a.hovered_destination)

        # Turn switched to Blue (human in Human vs Human); Blue can hover.
        a.handle_event(motion(cell_center(1, 4)))
        self.assertEqual(a.hovered_destination, (1, 4))

    def test_illegal_move_click_rejected_without_state_change(self):
        h = MatchHarness()
        a = h.adapter
        before = copy.deepcopy(h.controller.state)

        self.assertTrue(a.handle_event(click(cell_center(6, 4), 1)))

        self.assertEqual(h.controller.state, before)
        self.assertEqual(a.feedback.kind, "rejected")
        self.assertIsNone(a.hovered_destination)

    def test_click_outside_board_not_consumed_and_clears_preview(self):
        h = MatchHarness()
        a = h.adapter
        a.handle_event(motion(cell_center(7, 4)))
        self.assertEqual(a.hovered_destination, (7, 4))

        # Sidebar click (left) is not the adapter's concern.
        self.assertFalse(a.handle_event(click((800, 400), 1)))
        self.assertIsNone(a.hovered_destination)
        self.assertEqual(h.controller.state["players"]["Red"]["position"], (8, 4))

        # Hover again, then right-click outside the board is ignored.
        a.handle_event(motion(cell_center(7, 4)))
        self.assertFalse(a.handle_event(click((800, 400), 3)))
        self.assertEqual(a.wall_orientation, HORIZONTAL)

    def test_pointer_leaves_board_clears_previews(self):
        h = MatchHarness()
        a = h.adapter

        a.handle_event(motion(cell_center(7, 4)))
        self.assertEqual(a.hovered_destination, (7, 4))
        self.assertFalse(a.handle_event(motion((10, 10))))
        self.assertIsNone(a.hovered_destination)

        a.handle_event(motion(cell_center(7, 4)))
        self.assertEqual(a.hovered_destination, (7, 4))
        self.assertFalse(a.handle_event(motion((800, 400))))
        self.assertIsNone(a.hovered_destination)

        a.handle_event(motion(cell_center(7, 4)))
        self.assertEqual(a.hovered_destination, (7, 4))
        leave_type = getattr(pygame, "WINDOWLEAVE", None)
        if leave_type is not None:
            a.handle_event(pygame.event.Event(leave_type))
        else:
            a.cancel_selection()
        self.assertIsNone(a.hovered_destination)

    # --- wall placement and rotation ----------------------------------

    def test_wall_mode_ghost_preview_valid_and_rotation_controls(self):
        h = MatchHarness()
        a = h.adapter
        before = copy.deepcopy(h.controller.state)

        # Toggle wall mode with W.
        self.assertTrue(a.handle_event(key(pygame.K_w)))
        self.assertEqual(a.mode, MODE_WALL)

        a.handle_event(motion(anchor_pos(4, 4)))
        self.assertEqual(a.hovered_wall_anchor, (4, 4))
        self.assertIs(a.hovered_wall_valid, True)
        self.assertEqual(a.wall_orientation, HORIZONTAL)
        self.assertEqual(
            a.hovered_wall_action,
            {"type": "wall", "row": 4, "col": 4, "orientation": "horizontal"},
        )

        # Right-click rotates the preview orientation at the same anchor.
        self.assertTrue(a.handle_event(click(anchor_pos(4, 4), 3)))
        self.assertEqual(a.wall_orientation, VERTICAL)
        self.assertEqual(a.hovered_wall_anchor, (4, 4))
        self.assertIs(a.hovered_wall_valid, True)
        self.assertEqual(a.hovered_wall_action["orientation"], "vertical")

        # R rotates back to horizontal.
        self.assertTrue(a.handle_event(key(pygame.K_r)))
        self.assertEqual(a.wall_orientation, HORIZONTAL)
        self.assertEqual(a.hovered_wall_action["orientation"], "horizontal")

        # Space rotates to vertical and back.
        self.assertTrue(a.handle_event(key(pygame.K_SPACE)))
        self.assertEqual(a.wall_orientation, VERTICAL)
        self.assertEqual(a.hovered_wall_action["orientation"], "vertical")
        a.handle_event(key(pygame.K_SPACE))
        self.assertEqual(a.wall_orientation, HORIZONTAL)

        # W toggles back to move mode.
        a.handle_event(key(pygame.K_w))
        self.assertEqual(a.mode, MODE_MOVE)
        self.assertIsNone(a.hovered_wall_anchor)

        self.assertEqual(h.controller.state, before)

    def test_click_valid_wall_places_through_controller(self):
        h = MatchHarness()
        a = h.adapter

        a.handle_event(key(pygame.K_w))
        a.handle_event(motion(anchor_pos(4, 4)))
        self.assertIs(a.hovered_wall_valid, True)
        self.assertTrue(a.handle_event(click(anchor_pos(4, 4), 1)))

        state = h.controller.state
        self.assertIn((4, 4), state["walls"]["horizontal"])
        self.assertEqual(len(state["walls"]["vertical"]), 0)
        self.assertEqual(state["players"]["Red"]["walls_remaining"], 9)
        self.assertEqual(state["current_player"], "Blue")
        self.assertEqual(a.feedback.kind, "accepted")
        self.assertIn("H(4,4)", a.feedback.message)

    def test_invalid_wall_preview_and_click_rejected(self):
        h = MatchHarness()
        a = h.adapter

        # Red places H(4,4); turn switches to Blue (also human here).
        a.handle_event(key(pygame.K_w))
        a.handle_event(motion(anchor_pos(4, 4)))
        a.handle_event(click(anchor_pos(4, 4), 1))
        self.assertIn((4, 4), h.controller.state["walls"]["horizontal"])
        state_after_red = copy.deepcopy(h.controller.state)

        # Same wall again is invalid.
        a.handle_event(motion(anchor_pos(4, 4)))
        self.assertEqual(a.hovered_wall_anchor, (4, 4))
        self.assertIs(a.hovered_wall_valid, False)

        # Crossing wall at same anchor is invalid.
        a.handle_event(key(pygame.K_r))  # H -> V
        self.assertEqual(a.wall_orientation, VERTICAL)
        self.assertEqual(a.hovered_wall_anchor, (4, 4))
        self.assertIs(a.hovered_wall_valid, False)

        # Invalid wall click reports rejection and leaves state untouched.
        self.assertTrue(a.handle_event(click(anchor_pos(4, 4), 1)))
        self.assertEqual(a.feedback.kind, "rejected")
        self.assertEqual(h.controller.state, state_after_red)

        # Adjacent overlapping horizontal wall is invalid.
        a.handle_event(key(pygame.K_r))  # V -> H
        a.handle_event(motion(anchor_pos(4, 5)))
        self.assertEqual(a.hovered_wall_anchor, (4, 5))
        self.assertIs(a.hovered_wall_valid, False)

        # Distant horizontal wall remains valid.
        a.handle_event(motion(anchor_pos(4, 7)))
        self.assertEqual(a.hovered_wall_anchor, (4, 7))
        self.assertIs(a.hovered_wall_valid, True)

    # --- hint overlay --------------------------------------------------

    def test_hint_toggle_is_visual_only(self):
        h = MatchHarness()
        a = h.adapter
        before = copy.deepcopy(h.controller.state)

        self.assertTrue(a.hints_enabled)
        path = a.hint_path()
        self.assertIsNotNone(path)
        self.assertEqual(path[0], (8, 4))
        self.assertEqual(path[-1][0], 0)
        self.assertEqual(h.controller.state, before)

        self.assertTrue(a.handle_event(key(pygame.K_h)))
        self.assertFalse(a.hints_enabled)
        self.assertIsNone(a.hint_path())

        self.assertTrue(a.handle_event(key(pygame.K_h)))
        self.assertTrue(a.hints_enabled)
        self.assertIsNotNone(a.hint_path())
        self.assertEqual(h.controller.state, before)

    # --- pause / modal / gating ---------------------------------------

    def test_escape_requests_pause_overlay_and_overlay_rejects_input(self):
        h = MatchHarness()
        a = h.adapter
        a.handle_event(motion(cell_center(7, 4)))
        self.assertEqual(a.hovered_destination, (7, 4))

        self.assertTrue(a.handle_event(key(pygame.K_ESCAPE)))
        self.assertEqual(h.sm.state, AppState.PAUSE_OVERLAY)
        self.assertIsNone(a.hovered_destination)

        prev_game_state = copy.deepcopy(h.controller.state)
        self.assertFalse(a.handle_event(motion(cell_center(7, 4))))
        self.assertFalse(a.handle_event(click(cell_center(7, 4), 1)))
        self.assertFalse(a.handle_event(key(pygame.K_h)))
        self.assertFalse(a.handle_event(key(pygame.K_r)))
        self.assertFalse(a.handle_event(key(pygame.K_SPACE)))
        self.assertFalse(a.handle_event(key(pygame.K_w)))
        self.assertFalse(a.handle_event(key(pygame.K_ESCAPE)))
        self.assertEqual(h.sm.state, AppState.PAUSE_OVERLAY)
        self.assertEqual(h.controller.state, prev_game_state)
        self.assertIsNone(a.hovered_destination)

        # Resume restores interaction.
        h.sm.resume_game()
        self.assertTrue(a.is_board_input_enabled())
        self.assertTrue(a.handle_event(motion(cell_center(7, 4))))
        self.assertEqual(a.hovered_destination, (7, 4))

    def test_input_ignored_on_ai_turn_and_while_ai_pending(self):
        h = MatchHarness(mode="human_vs_ai", human_side="red")
        a = h.adapter
        self.assertEqual(a.human_sides(), {"Red"})

        # Red (human) moves; now Blue (AI) turn.
        self.assertTrue(a.handle_event(click(cell_center(7, 4), 1)))
        self.assertEqual(h.controller.state["current_player"], "Blue")
        self.assertFalse(a.is_board_input_enabled())

        before = copy.deepcopy(h.controller.state)
        self.assertFalse(a.handle_event(motion(cell_center(1, 4))))
        self.assertIsNone(a.hovered_destination)
        self.assertFalse(a.handle_event(click(cell_center(1, 4), 1)))
        self.assertFalse(a.handle_event(click(anchor_pos(4, 4), 1)))
        self.assertFalse(a.handle_event(key(pygame.K_h)))
        self.assertFalse(a.handle_event(key(pygame.K_r)))
        self.assertFalse(a.handle_event(key(pygame.K_w)))
        self.assertEqual(h.controller.state, before)

        # AI executes its turn; controller notifies adapter and Red is active.
        self.assertTrue(h.controller.execute_turn())
        self.assertEqual(h.controller.state["current_player"], "Red")
        self.assertTrue(a.is_board_input_enabled())
        dest = sorted(a.legal_destinations())[0]
        a.handle_event(motion(cell_center(*dest)))
        self.assertEqual(a.hovered_destination, dest)

        # AI-pending flag blocks human input too and clears previews.
        a.set_ai_pending(True)
        self.assertFalse(a.is_board_input_enabled())
        self.assertIsNone(a.hovered_destination)
        pending_state = copy.deepcopy(h.controller.state)
        self.assertFalse(a.handle_event(click(cell_center(*dest), 1)))
        self.assertEqual(h.controller.state, pending_state)
        a.set_ai_pending(False)
        self.assertTrue(a.is_board_input_enabled())

    def test_ai_vs_ai_ignores_board_input_and_remains_automated(self):
        h = MatchHarness(mode="ai_vs_ai", depth=1)
        a = h.adapter
        self.assertEqual(a.human_sides(), set())
        self.assertFalse(a.is_board_input_enabled())

        before = copy.deepcopy(h.controller.state)
        self.assertFalse(a.handle_event(motion(cell_center(7, 4))))
        self.assertIsNone(a.hovered_destination)
        self.assertFalse(a.handle_event(click(cell_center(7, 4), 1)))
        self.assertFalse(a.handle_event(click(anchor_pos(4, 4), 1)))
        self.assertFalse(a.handle_event(key(pygame.K_w)))
        self.assertFalse(a.handle_event(key(pygame.K_r)))
        self.assertFalse(a.handle_event(key(pygame.K_h)))
        self.assertEqual(h.controller.state, before)
        self.assertIsNone(a.feedback)

        # Both sides stay automated and the adapter mirrors controller updates.
        self.assertTrue(h.controller.execute_turn())
        self.assertNotEqual(h.controller.state, before)
        self.assertEqual(a.state, h.controller.state)
        self.assertFalse(a.is_board_input_enabled())

        # Pause shortcut remains available for the spectate screen.
        self.assertTrue(a.handle_event(key(pygame.K_ESCAPE)))
        self.assertEqual(h.sm.state, AppState.PAUSE_OVERLAY)

    def test_human_vs_ai_can_play_blue_when_configured(self):
        h = MatchHarness(mode="human_vs_ai", human_side="blue", depth=1)
        a = h.adapter
        self.assertEqual(a.human_sides(), {"Blue"})
        self.assertFalse(a.is_board_input_enabled())  # Red AI starts

        self.assertTrue(h.controller.execute_turn())
        self.assertEqual(h.controller.state["current_player"], "Blue")
        self.assertTrue(a.is_board_input_enabled())

        dest = sorted(a.legal_destinations())[0]
        a.handle_event(motion(cell_center(*dest)))
        self.assertEqual(a.hovered_destination, dest)
        self.assertTrue(a.handle_event(click(cell_center(*dest), 1)))
        self.assertEqual(a.feedback.kind, "accepted")
        self.assertEqual(h.controller.state["current_player"], "Red")

    def test_match_ended_ignores_all_input(self):
        h = MatchHarness()
        a = h.adapter
        finished = copy.deepcopy(h.controller.state)
        finished["status"] = "finished"
        finished["winner"] = "Red"
        a.on_state_change(finished)

        self.assertFalse(a.is_board_input_enabled())
        self.assertIsNone(a.feedback)
        before = copy.deepcopy(h.controller.state)

        self.assertFalse(a.handle_event(motion(cell_center(7, 4))))
        self.assertIsNone(a.hovered_destination)
        self.assertFalse(a.handle_event(click(cell_center(7, 4), 1)))
        self.assertFalse(a.handle_event(key(pygame.K_h)))
        self.assertFalse(a.handle_event(key(pygame.K_w)))
        self.assertFalse(a.handle_event(key(pygame.K_ESCAPE)))
        self.assertEqual(h.sm.state, AppState.GAMEPLAY)
        self.assertEqual(h.controller.state, before)

    def test_state_update_and_cancel_clear_previews_and_feedback(self):
        h = MatchHarness()
        a = h.adapter

        a.handle_event(motion(cell_center(7, 4)))
        self.assertEqual(a.hovered_destination, (7, 4))
        a.handle_event(click(cell_center(6, 4), 1))
        self.assertEqual(a.feedback.kind, "rejected")

        a.on_state_change(copy.deepcopy(h.controller.state))
        self.assertIsNone(a.hovered_destination)
        self.assertIsNone(a.feedback)

        a.handle_event(motion(cell_center(7, 4)))
        self.assertEqual(a.hovered_destination, (7, 4))
        a.cancel_selection()
        self.assertIsNone(a.hovered_destination)

    def test_action_feedback_when_controller_missing_or_rejects(self):
        h = MatchHarness()
        a = h.adapter
        before = copy.deepcopy(h.controller.state)

        a.on_action = lambda action: False
        self.assertTrue(a.handle_event(click(cell_center(7, 4), 1)))
        self.assertEqual(a.feedback.kind, "rejected")
        self.assertIsNone(a.hovered_destination)

        a.on_action = None
        self.assertTrue(a.handle_event(click(cell_center(7, 4), 1)))
        self.assertEqual(a.feedback.kind, "rejected")
        self.assertIsNone(a.hovered_destination)
        self.assertEqual(h.controller.state, before)

        a.notify_action_result(True, "Wall accepted")
        self.assertEqual(a.feedback.kind, "accepted")
        a.notify_action_result(False, "No")
        self.assertEqual(a.feedback.kind, "rejected")

    # --- snapshot and rendering ---------------------------------------

    def test_to_board_snapshot_converts_game_state(self):
        state = create_initial_state()
        state["players"]["Red"]["position"] = (7, 4)
        state["walls"]["horizontal"].append((4, 4))
        state["walls"]["vertical"].append((2, 3))

        snap = to_board_snapshot(state)
        self.assertEqual(snap["p1_pos"], (7, 4))
        self.assertEqual(snap["p2_pos"], (0, 4))
        self.assertEqual(
            set(snap["walls"]), {(4, 4, "H"), (2, 3, "V")}
        )
        self.assertIsNone(to_board_snapshot(None))

        surface = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))
        BoardView("tabletop").draw(surface, snap)

    def test_draw_previews_feedback_and_valid_invalid_wall_visuals(self):
        h = MatchHarness()
        a = h.adapter
        a.fonts = self.fonts
        h.sm.settings.hints_enabled = False

        # Move-mode hover preview draws on the hovered legal cell.
        a.handle_event(motion(cell_center(7, 4)))
        self.assertEqual(a.hovered_destination, (7, 4))
        surface = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        a.draw(surface)
        self.assertGreater(surface.get_at(cell_center(7, 4)).a, 0)

        # Wall mode: valid ghost wall is drawn green-ish.
        a.handle_event(key(pygame.K_w))
        a.handle_event(motion(anchor_pos(4, 4)))
        self.assertIs(a.hovered_wall_valid, True)
        valid_surface = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        a.draw(valid_surface)
        wx, wy, _, _ = wall_to_rect(4, 4, "H")
        sample_pt = (wx + 8, wy + 2)
        valid_px = valid_surface.get_at(sample_pt)
        self.assertGreater(valid_px.g, valid_px.r)

        # Place the wall; on the next turn the same anchor is invalid (red-ish).
        a.handle_event(click(anchor_pos(4, 4), 1))
        h.sm.settings.hints_enabled = False
        a.handle_event(motion(anchor_pos(4, 4)))
        self.assertEqual(a.hovered_wall_anchor, (4, 4))
        self.assertIs(a.hovered_wall_valid, False)
        invalid_surface = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        a.draw(invalid_surface)
        invalid_px = invalid_surface.get_at(sample_pt)
        self.assertGreater(invalid_px.r, invalid_px.g)
        self.assertNotEqual(valid_px, invalid_px)

        # Hints enabled draws the shortest-path overlay without raising.
        h.sm.settings.hints_enabled = True
        hint_surface = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        a.draw(hint_surface)
        path = a.hint_path()
        self.assertIsNotNone(path)
        # Starting cell's center is marked along the dashed hint route.
        self.assertGreater(hint_surface.get_at(cell_center(*path[1])).a, 0)


if __name__ == "__main__":
    unittest.main()

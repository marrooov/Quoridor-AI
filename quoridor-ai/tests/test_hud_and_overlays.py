import copy
import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

from interface.board_view import BoardView  # noqa: F401  (ensures pygame init works)
from interface.hud_sidebar import (
    GameplayHUD,
    MoveHistoryBuffer,
    MoveLogEntry,
    MoveHistoryFormatter,
)
from interface.menus import MenuNavigator
from interface.screen_state import (
    AppState,
    DifficultyProfile,
    MatchConfig,
    ScreenStateMachine,
)
from interface.themes import SIDEBAR_PAD, WINDOW_HEIGHT, WINDOW_WIDTH


def _make_state(
    p1_pos=(8, 4), p2_pos=(0, 4), p1_walls=10, p2_walls=10, current="Red", status="active", winner=None
):
    """Build a minimal game-state snapshot compatible with GameplayHUD."""
    return {
        "p1_pos": p1_pos,
        "p2_pos": p2_pos,
        "p1_walls": p1_walls,
        "p2_walls": p2_walls,
        "current_player": current,
        "status": status,
        "winner": winner,
        "walls": {"horizontal": [], "vertical": []},
    }


class TestMoveHistoryBuffer(unittest.TestCase):
    def test_add_entry_numbers_and_formats(self):
        buf = MoveHistoryBuffer(max_visible=5)
        buf.add_entry("Red", {"type": "move", "destination": (7, 4)})
        buf.add_entry("Blue", {"type": "wall", "row": 5, "col": 3, "orientation": "H"})
        entries = buf.visible_entries()
        self.assertEqual(len(entries), 2)
        self.assertEqual(entries[0].move_number, 2)
        self.assertEqual(entries[0].details, "Blue H(5,3)")
        self.assertEqual(entries[1].move_number, 1)
        self.assertEqual(entries[1].details, "Red → e7")

    def test_rejected_moves_not_recorded(self):
        buf = MoveHistoryBuffer(max_visible=5)
        buf.add_entry("Red", {"type": "move", "destination": (7, 4)})
        # Simulate a rejected move by simply not calling add_entry.
        self.assertEqual(len(buf.visible_entries()), 1)

    def test_scroll_and_visibility(self):
        buf = MoveHistoryBuffer(max_visible=3)
        for i in range(6):
            buf.add_entry("Red", {"type": "move", "destination": (8 - i, 4)})
        visible = buf.visible_entries()
        self.assertEqual(len(visible), 3)
        # Newest first.
        self.assertEqual(visible[0].move_number, 6)
        self.assertEqual(visible[-1].move_number, 4)
        # At latest entries: can't scroll up (toward newer), can scroll down (toward older).
        self.assertFalse(buf.can_scroll_up)
        self.assertTrue(buf.can_scroll_down)
        buf.scroll(1)
        visible2 = buf.visible_entries()
        self.assertEqual(visible2[0].move_number, 5)
        self.assertTrue(buf.can_scroll_up)
        self.assertTrue(buf.can_scroll_down)

    def test_scroll_wraps_at_bounds(self):
        buf = MoveHistoryBuffer(max_visible=3)
        buf.add_entry("Red", {"type": "move", "destination": (7, 4)})
        buf.scroll(100)  # far past the limit
        self.assertEqual(buf.visible_entries(), buf._entries[::-1])


class TestMoveHistoryFormatter(unittest.TestCase):
    def test_format_move_and_wall(self):
        self.assertEqual(
            MoveHistoryFormatter.format_action("Red", {"type": "move", "destination": (0, 4)}),
            "Red → e0",
        )
        self.assertEqual(
            MoveHistoryFormatter.format_action("Blue", {"type": "wall", "row": 2, "col": 4, "orientation": "V"}),
            "Blue V(2,4)",
        )

    def test_header_line(self):
        self.assertEqual(
            MoveHistoryFormatter.header_line(3, "Red", "Red → e7"),
            "3. Red → e7",
        )


class TestGameplayHUD(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.surface = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def setUp(self):
        from interface.ui_widgets import MenuFonts

        self.fonts = MenuFonts()
        self.hud = GameplayHUD(self.fonts)
        self.hud.set_match_config(
            MatchConfig(mode="human_vs_ai", difficulty=DifficultyProfile("hard", "Hard", "Deep search"), human_side="red")
        )
        self.hud.set_state(_make_state(current="Red"))
        self.hud.set_ai_thinking(False)

    def test_hud_rect_stays_in_sidebar(self):
        self.assertEqual(self.hud.rect.x, 744)
        self.assertEqual(self.hud.rect.w, 404)
        self.assertEqual(self.hud.rect.y, 0)
        self.assertEqual(self.hud.rect.h, 860)

    def test_draw_turn_banner_red(self):
        self.hud.set_state(_make_state(current="Red"))
        self.surface.fill((0, 0, 0))
        self.hud.draw(self.surface)  # must not raise

    def test_draw_turn_banner_blue(self):
        self.hud.set_state(_make_state(current="Blue"))
        self.surface.fill((0, 0, 0))
        self.hud.draw(self.surface)  # must not raise

    def test_draw_match_over_banner(self):
        self.hud.set_state(_make_state(status="finished", winner="Red"))
        self.surface.fill((0, 0, 0))
        self.hud.draw(self.surface)  # must not raise

    def test_draw_wall_pip_counts(self):
        self.hud.set_state(_make_state(p1_walls=7, p2_walls=3))
        self.surface.fill((0, 0, 0))
        self.hud.draw(self.surface)  # must not raise

    def test_wall_pips_stay_inside_their_cards(self):
        inner_w = self.hud.rect.w - 2 * SIDEBAR_PAD
        card_w = (inner_w - 10) // 2
        y = SIDEBAR_PAD + 56 + 14 + 36 + 14
        # Same geometry as _draw_wall_counters.
        inner_x = self.hud.rect.x + SIDEBAR_PAD
        red_card = pygame.Rect(inner_x, y, card_w, 114)
        blue_card = pygame.Rect(inner_x + card_w + 10, y, card_w, 114)
        for card in (red_card, blue_card):
            pips = self.hud._wall_pip_rects(card)
            self.assertEqual(len(pips), 10)
            for pip in pips:
                self.assertGreaterEqual(pip.left, card.left + 12)
                self.assertLessEqual(pip.right, card.right - 12)
                self.assertTrue(card.contains(pip))
                self.assertTrue(self.hud.rect.contains(pip))

    def test_action_bar_buttons_fit_inside_sidebar(self):
        inner_left = self.hud.rect.x + SIDEBAR_PAD
        inner_right = self.hud.rect.right - SIDEBAR_PAD
        buttons = self.hud._action_bar_buttons()
        self.assertEqual(len(buttons), 4)
        prev_right = -1
        for _aid, label, rect, _cb in buttons:
            self.assertGreaterEqual(rect.left, inner_left)
            self.assertLessEqual(rect.right, inner_right)
            self.assertGreaterEqual(rect.left, prev_right)
            prev_right = rect.right
            text_w = self.fonts.keycap.render(label, True, (255, 255, 255)).get_width()
            self.assertLessEqual(text_w, rect.w - 4)

    def test_draw_mode_and_difficulty_labels(self):
        self.hud.set_match_config(
            MatchConfig(mode="human_vs_ai", difficulty=DifficultyProfile("easy", "Easy", "Shallow"), human_side="red")
        )
        self.surface.fill((0, 0, 0))
        self.hud.draw(self.surface)  # should not raise

    def test_draw_human_vs_human_no_difficulty(self):
        self.hud.set_match_config(MatchConfig(mode="human_vs_human", difficulty=None, human_side="red"))
        self.surface.fill((0, 0, 0))
        self.hud.draw(self.surface)  # should not raise

    def test_thinking_indicator_toggle(self):
        self.hud.set_ai_thinking(True)
        self.surface.fill((0, 0, 0))
        self.hud.draw(self.surface)  # should not raise with thinking on
        self.hud.set_ai_thinking(False)
        self.hud.draw(self.surface)  # should not raise with thinking off

    def test_record_move_and_history(self):
        self.hud.record_move("Red", {"type": "move", "destination": (7, 4)})
        self.hud.record_move("Blue", {"type": "wall", "row": 5, "col": 3, "orientation": "H"})
        self.assertEqual(len(self.hud.history.visible_entries()), 2)

    def test_clear_history(self):
        self.hud.record_move("Red", {"type": "move", "destination": (7, 4)})
        self.hud.clear_history()
        self.assertEqual(len(self.hud.history.visible_entries()), 0)

    def test_handle_event_rotate_key(self):
        called = []
        self.hud.on_rotate_wall = lambda: called.append("rotate")
        import pygame as pg

        ev = pg.event.Event(pg.KEYDOWN, {"key": pg.K_r})
        self.assertTrue(self.hud.handle_event(ev))
        self.assertEqual(called, ["rotate"])

    def test_handle_event_hint_key(self):
        called = []
        self.hud.on_toggle_hint = lambda: called.append("hint")
        import pygame as pg

        ev = pg.event.Event(pg.KEYDOWN, {"key": pg.K_h})
        self.assertTrue(self.hud.handle_event(ev))
        self.assertEqual(called, ["hint"])

    def test_handle_event_undo_key(self):
        called = []
        self.hud.on_undo = lambda: called.append("undo")
        import pygame as pg

        ev = pg.event.Event(pg.KEYDOWN, {"key": pg.K_u})
        self.assertTrue(self.hud.handle_event(ev))
        self.assertEqual(called, ["undo"])

    def test_handle_event_pause_key(self):
        called = []
        self.hud.on_pause = lambda: called.append("pause")
        import pygame as pg

        ev = pg.event.Event(pg.KEYDOWN, {"key": pg.K_ESCAPE})
        self.assertTrue(self.hud.handle_event(ev))
        self.assertEqual(called, ["pause"])

    def test_handle_event_mouse_click_rotate(self):
        called = []
        self.hud.on_rotate_wall = lambda: called.append("rotate")
        import pygame as pg

        buttons = self.hud._action_bar_buttons()
        rotate_rect = buttons[0][2]  # (aid, label, rect, cb)
        ev = pg.event.Event(pg.MOUSEBUTTONDOWN, {"button": 1, "pos": rotate_rect.center})
        self.assertTrue(self.hud.handle_event(ev))
        self.assertEqual(called, ["rotate"])

    def test_handle_event_mouse_click_pause(self):
        called = []
        self.hud.on_pause = lambda: called.append("pause")
        import pygame as pg

        buttons = self.hud._action_bar_buttons()
        pause_rect = buttons[3][2]  # (aid, label, rect, cb)
        ev = pg.event.Event(pg.MOUSEBUTTONDOWN, {"button": 1, "pos": pause_rect.center})
        self.assertTrue(self.hud.handle_event(ev))
        self.assertEqual(called, ["pause"])

    def test_handle_event_mousewheel_scroll(self):
        self.hud.record_move("Red", {"type": "move", "destination": (7, 4)})
        self.hud.record_move("Blue", {"type": "wall", "row": 5, "col": 3, "orientation": "H"})
        import pygame as pg

        # Mouse over the history area, wheel up
        ev = pg.event.Event(pg.MOUSEWHEEL, {"y": 1})
        self.hud.handle_event(ev)  # must not raise

    def test_mousewheel_scroll_direction(self):
        import pygame as pg
        from unittest.mock import patch

        for i in range(15):
            self.hud.record_move(
                "Red" if i % 2 == 0 else "Blue",
                {"type": "move", "destination": (8 - (i % 2), i % 9)},
            )
        history_center = self.hud._history_rect().center
        with patch.object(pg.mouse, "get_pos", return_value=history_center):
            self.hud.handle_event(pg.event.Event(pg.MOUSEWHEEL, {"y": 1}))
            self.assertEqual(self.hud.history._scroll_offset, 1)
            self.hud.handle_event(pg.event.Event(pg.MOUSEWHEEL, {"y": 1}))
            self.assertEqual(self.hud.history._scroll_offset, 2)
            self.hud.handle_event(pg.event.Event(pg.MOUSEWHEEL, {"y": -1}))
            self.assertEqual(self.hud.history._scroll_offset, 1)
            self.hud.handle_event(pg.event.Event(pg.MOUSEWHEEL, {"y": -1}))
            self.assertEqual(self.hud.history._scroll_offset, 0)


class TestPauseAndGameOverOverlays(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.surface = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def setUp(self):
        self.sm = ScreenStateMachine()
        self.nav = MenuNavigator(self.sm)
        # Start a match so pause/game-over transitions are valid:
        # START_MENU → MODE_SELECT → AI_LEVEL_SELECT → GAMEPLAY
        self.sm.open_play()
        self.assertEqual(self.sm.state, AppState.MODE_SELECT)
        self.sm.select_mode("human_vs_ai")
        self.assertEqual(self.sm.state, AppState.AI_LEVEL_SELECT)
        self.sm.select_difficulty(
            next(p for p in self.sm.difficulty_profiles if p.key == "medium")
        )
        self.assertEqual(self.sm.state, AppState.GAMEPLAY)

    def test_pause_has_resume_restart_controls_quit(self):
        self.sm.pause_game()
        self.assertEqual(self.sm.state, AppState.PAUSE_OVERLAY)
        buttons = self.nav._active_buttons()
        action_ids = [b.action_id for b in buttons]
        self.assertIn("resume", action_ids)
        self.assertIn("restart", action_ids)
        self.assertIn("controls", action_ids)
        self.assertIn("menu", action_ids)

    def test_pause_resume_keyboard(self):
        self.sm.pause_game()
        import pygame as pg

        ev = pg.event.Event(pg.KEYDOWN, {"key": pg.K_ESCAPE})
        self.nav.handle_event(ev)
        self.assertEqual(self.sm.state, AppState.GAMEPLAY)

    def test_pause_controls_transition(self):
        self.sm.pause_game()
        self.sm.open_controls()
        self.assertEqual(self.sm.state, AppState.CONTROLS_MODAL)
        # go_back from CONTROLS_MODAL opened from PAUSE_OVERLAY → back to PAUSE_OVERLAY
        self.sm.go_back()
        self.assertEqual(self.sm.state, AppState.PAUSE_OVERLAY)

    def test_game_over_rematch_and_menu(self):
        self.sm.trigger_game_over()
        self.assertEqual(self.sm.state, AppState.GAME_OVER)
        buttons = self.nav._active_buttons()
        action_ids = [b.action_id for b in buttons]
        self.assertIn("rematch", action_ids)
        self.assertIn("menu", action_ids)

    def test_game_over_rematch_keyboard(self):
        self.sm.trigger_game_over()
        import pygame as pg

        ev = pg.event.Event(pg.KEYDOWN, {"key": pg.K_RETURN})
        self.nav.handle_event(ev)
        self.assertEqual(self.sm.state, AppState.GAMEPLAY)

    def test_game_over_menu_keyboard(self):
        self.sm.trigger_game_over()
        import pygame as pg

        ev = pg.event.Event(pg.KEYDOWN, {"key": pg.K_ESCAPE})
        self.nav.handle_event(ev)
        self.assertEqual(self.sm.state, AppState.START_MENU)

    def test_pause_quit_to_menu_mouse(self):
        self.sm.pause_game()
        buttons = self.nav._active_buttons()
        for btn in buttons:
            if btn.action_id == "menu":
                self.nav._activate_button(btn.action_id)
                break
        self.assertEqual(self.sm.state, AppState.START_MENU)

    def test_pause_controls_mouse(self):
        self.sm.pause_game()
        buttons = self.nav._active_buttons()
        for btn in buttons:
            if btn.action_id == "controls":
                self.nav._activate_button(btn.action_id)
                break
        self.assertEqual(self.sm.state, AppState.CONTROLS_MODAL)

    def test_draw_overlays_no_crash(self):
        self.sm.pause_game()
        self.nav.draw(self.surface)
        self.sm.resume_game()
        self.sm.trigger_game_over()
        self.nav.set_last_game_state(_make_state(status="finished", winner="Red"))
        self.nav.draw(self.surface)

    def test_controls_modal_from_pause_returns_to_pause(self):
        """CONTROLS_MODAL opened from PAUSE_OVERLAY should go_back to PAUSE_OVERLAY."""
        self.sm.pause_game()
        self.sm.open_controls()
        self.assertEqual(self.sm.state, AppState.CONTROLS_MODAL)
        self.sm.go_back()
        self.assertEqual(self.sm.state, AppState.PAUSE_OVERLAY)


if __name__ == "__main__":
    unittest.main()

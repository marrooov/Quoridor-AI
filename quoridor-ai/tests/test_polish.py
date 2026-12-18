import copy
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from interface.app import QuoridorApp
from interface.audio import SoundManager
from interface.board_view import BoardView
from interface.coords import cell_center, cell_to_rect
from interface.menus import MenuNavigator
from interface.screen_state import (
    AppState,
    DifficultyProfile,
    InMemorySettings,
    ScreenStateMachine,
)
from interface.settings_store import JsonSettingsStore
from interface.themes import GROOVE_SIZE, THEMES, WINDOW_HEIGHT, WINDOW_WIDTH
from interface.toasts import ToastManager
from interface.ui_widgets import MenuButton, MenuFonts, ToggleRow


def click(pos, button=1):
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": pos, "button": button})


def motion(pos):
    return pygame.event.Event(pygame.MOUSEMOTION, {"pos": pos})


def key_event(key):
    return pygame.event.Event(pygame.KEYDOWN, {"key": key})


def anchor_pos(row, col):
    x, y, w, h = cell_to_rect(row, col)
    return (x + w + GROOVE_SIZE // 2, y + h + GROOVE_SIZE // 2)


class TestSettingsPersistence(unittest.TestCase):
    def test_missing_file_uses_defaults_and_creates_on_change(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "settings.json"
            store = JsonSettingsStore(path)
            self.assertTrue(store.sound_enabled)
            self.assertTrue(store.hints_enabled)
            self.assertEqual(store.theme, "tabletop")
            self.assertFalse(path.exists())

            store.sound_enabled = False
            store.hints_enabled = False
            store.theme = "midnight"
            self.assertTrue(path.is_file())

            reloaded = JsonSettingsStore(path)
            self.assertFalse(reloaded.sound_enabled)
            self.assertFalse(reloaded.hints_enabled)
            self.assertEqual(reloaded.theme, "midnight")

    def test_corrupt_or_non_dict_file_falls_back_safely(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "settings.json"
            for raw in ("{not json", "[]", '"text"', "", "\x00\x01"):
                path.write_text(raw, encoding="utf-8", errors="ignore")
                store = JsonSettingsStore(path)
                self.assertTrue(store.sound_enabled)
                self.assertTrue(store.hints_enabled)
                self.assertEqual(store.theme, "tabletop")

    def test_invalid_field_types_and_unknown_theme_are_ignored(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "settings.json"
            path.write_text(
                json.dumps(
                    {
                        "sound_enabled": "yes",
                        "hints_enabled": 0,
                        "theme": "neon-rainbow",
                    }
                ),
                encoding="utf-8",
            )
            store = JsonSettingsStore(path)
            self.assertTrue(store.sound_enabled)
            self.assertTrue(store.hints_enabled)
            self.assertEqual(store.theme, "tabletop")
            store.theme = "bogus"
            self.assertEqual(store.theme, "tabletop")
            self.assertEqual(store.as_dict()["theme"], "tabletop")

    def test_save_failure_is_non_fatal(self):
        with tempfile.TemporaryDirectory() as td:
            directory_as_path = Path(td) / "settings.json"
            directory_as_path.mkdir()
            store = JsonSettingsStore(directory_as_path)
            store.sound_enabled = False
            self.assertFalse(store.sound_enabled)
            self.assertFalse(store.save())


class TestSoundManager(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.surface = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def test_respects_sound_off_and_never_crashes_with_missing_assets(self):
        settings = InMemorySettings(sound_enabled=False)
        with tempfile.TemporaryDirectory() as td:
            manager = SoundManager(settings, assets_dir=td)
            self.assertFalse(manager.play("move"))
            settings.sound_enabled = True
            for name in (
                "button_hover",
                "button_click",
                "toggle",
                "move",
                "wall",
                "invalid",
                "match_complete",
                "unknown_sound",
            ):
                manager._last_played.clear()
                manager.play(name)
            manager.stop_all()
            manager.shutdown()
            self.assertFalse(manager.play("move"))

    def test_plays_via_mocked_backend_and_honours_live_toggle(self):
        settings = InMemorySettings(sound_enabled=True)
        manager = SoundManager(settings)

        class FakeSound:
            def __init__(self):
                self.plays = 0

            def play(self):
                self.plays += 1

        fake = FakeSound()
        with patch.object(manager, "_ensure_initialized", return_value=True), patch.object(
            manager, "_load_sound", return_value=fake
        ):
            self.assertTrue(manager.play("move"))
            self.assertEqual(fake.plays, 1)
            settings.sound_enabled = False
            manager._last_played.clear()
            self.assertFalse(manager.play("move"))
            self.assertEqual(fake.plays, 1)
            settings.sound_enabled = True
            manager._last_played.clear()
            self.assertTrue(manager.play("move"))
            self.assertEqual(fake.plays, 2)
        manager.shutdown()


class TestToasts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.surface = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        cls.fonts = MenuFonts()

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def test_toasts_expire_without_blocking_and_draw(self):
        toasts = ToastManager(max_visible=2)
        self.assertIsNotNone(toasts.show("Invalid move", "error", duration=1.0))
        self.assertIsNotNone(toasts.show("Invalid move", "error", duration=1.0))
        self.assertEqual(len(toasts), 1)  # coalesced duplicate
        toasts.show("Second", "success", duration=1.0)
        toasts.show("Third", "info", duration=1.0)
        self.assertEqual(len(toasts), 2)  # bounded stack
        self.assertEqual([t.message for t in toasts.toasts], ["Second", "Third"])

        toasts.update(0.4)
        self.assertEqual(len(toasts), 2)
        self.surface.fill((0, 0, 0))
        toasts.draw(self.surface, self.fonts)
        # At least one pixel of the toast bubble was rendered.
        self.assertNotEqual(self.surface.get_at((WINDOW_WIDTH // 2, WINDOW_HEIGHT - 52)), (0, 0, 0))

        toasts.update(0.7)
        self.assertEqual(len(toasts), 0)
        toasts.draw(self.surface, self.fonts)
        toasts.show("", "info")
        self.assertEqual(len(toasts), 0)
        toasts.show("x" * 500, "error")
        self.assertLessEqual(len(toasts.toasts[0].message), toasts.max_message_chars)
        toasts.clear()
        self.assertEqual(len(toasts), 0)


class TestPawnAnimationAndVisualStates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.surface = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        cls.fonts = MenuFonts()

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def test_pawn_animation_interpolates_and_clears_without_blocking_state(self):
        view = BoardView("tabletop")
        snapshot = {
            "p1_pos": (7, 4),
            "p2_pos": (0, 4),
            "walls": [(4, 4, "H")],
        }
        before = copy.deepcopy(snapshot)
        view.draw(self.surface, snapshot)
        self.assertEqual(snapshot, before)

        view.start_pawn_animation("p1", (8, 4), (7, 4), duration=0.2)
        self.assertTrue(view.has_active_animation)
        x0, y0 = view._pawn_draw_origin("p1", (7, 4))
        fx, fy, _, _ = cell_to_rect(8, 4)
        self.assertAlmostEqual(x0, fx, places=3)
        self.assertAlmostEqual(y0, fy, places=3)

        view.update(0.1)
        mid_x, mid_y = view._pawn_draw_origin("p1", (7, 4))
        tx, ty, _, _ = cell_to_rect(7, 4)
        self.assertGreater(mid_y, ty)
        self.assertLess(mid_y, fy)
        view.draw(self.surface, snapshot)
        self.assertEqual(snapshot, before)  # render never mutates authoritative state

        view.update(0.15)
        self.assertFalse(view.has_active_animation)
        self.assertAlmostEqual(view._pawn_draw_origin("p1", (7, 4))[0], tx, places=3)
        self.assertAlmostEqual(view._pawn_draw_origin("p1", (7, 4))[1], ty, places=3)

        # Mismatched authoritative position cancels stale animation.
        view.start_pawn_animation("p2", (0, 4), (1, 4), duration=1.0)
        view.update(0.1)
        view._pawn_draw_origin("p2", (2, 2))
        self.assertFalse(view.has_active_animation)

    def test_menu_button_and_toggle_all_states_draw(self):
        btn = MenuButton(
            "demo",
            "DEMO",
            pygame.Rect(100, 100, 300, 60),
            subtitle="Subtitle",
            shortcut_hint="ENTER",
        )
        for kwargs in (
            {},
            {"focused": True},
            {"hovered": True},
            {"pressed": True},
            {"selected": True},
            {"disabled": True},
        ):
            self.surface.fill((0, 0, 0))
            btn.draw(self.surface, self.fonts, **kwargs)
        btn.accent = (230, 57, 70)
        for kwargs in ({}, {"pressed": True}, {"selected": True}, {"disabled": True}):
            btn.draw(self.surface, self.fonts, **kwargs)

        row = ToggleRow("sound_enabled", "Sound", "Description", pygame.Rect(100, 200, 420, 66))
        for value in (True, False):
            for kwargs in (
                {},
                {"focused": True},
                {"hovered": True},
                {"pressed": True},
                {"disabled": True},
            ):
                row.draw(self.surface, self.fonts, value=value, **kwargs)


class TestPolishIntegration(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.settings_path = Path(self.tmp.name) / "settings.json"
        self.store = JsonSettingsStore(self.settings_path)
        self.app = QuoridorApp(settings=self.store)

    def tearDown(self):
        self.app.shutdown()
        self.tmp.cleanup()

    def click_button(self, action_id):
        button = next(
            b for b in self.app.nav._active_buttons() if b.action_id == action_id
        )
        return self.app.handle_event(click(button.rect.center))

    def start_hvh(self):
        self.click_button("play")
        self.click_button("human_vs_human")
        self.assertEqual(self.app.sm.state, AppState.GAMEPLAY)

    def test_settings_ui_toggles_persist_and_apply_theme_and_sounds(self):
        app = self.app
        calls = []
        app.sound.play = lambda name: calls.append(name) or True
        self.click_button("settings")
        self.assertEqual(app.sm.state, AppState.SETTINGS_MODAL)
        toggles, back = app.nav._build_settings_items()
        self.assertEqual(
            [t.setting_key for t in toggles],
            ["sound_enabled", "hints_enabled", "theme"],
        )
        # Sound off
        app.handle_event(click(toggles[0].rect.center))
        self.assertFalse(self.store.sound_enabled)
        # Hints off
        app.handle_event(click(toggles[1].rect.center))
        self.assertFalse(self.store.hints_enabled)
        # Theme toggle
        app.handle_event(click(toggles[2].rect.center))
        self.assertEqual(self.store.theme, "midnight")
        app.update(0.016)
        app.draw()
        self.assertEqual(app.board_view.theme, THEMES["midnight"])
        self.assertEqual(app.nav.backdrop.board_view.theme, THEMES["midnight"])

        reloaded = JsonSettingsStore(self.settings_path)
        self.assertFalse(reloaded.sound_enabled)
        self.assertFalse(reloaded.hints_enabled)
        self.assertEqual(reloaded.theme, "midnight")

        # Back button works and preserves persisted values.
        app.handle_event(click(back.rect.center))
        self.assertEqual(app.sm.state, AppState.START_MENU)
        self.assertIn("button_click", calls)

    def test_invalid_action_toast_is_non_blocking_and_cleans_up(self):
        app = self.app
        calls = []
        app.sound.play = lambda name: calls.append(name) or True
        self.start_hvh()
        state_before = copy.deepcopy(app.controller.state)

        app.handle_event(click(cell_center(6, 4)))
        self.assertEqual(app.controller.state, state_before)
        self.assertEqual(len(app.toasts), 1)
        self.assertEqual(app.toasts.toasts[0].kind, "error")
        self.assertIn("invalid", calls)

        # The game remains interactive while the toast is visible.
        app.handle_event(click(cell_center(7, 4)))
        self.assertEqual(app.controller.state["players"]["Red"]["position"], (7, 4))
        self.assertIn("move", calls)

        # A fresh toast disappears over time without blocking update/draw.
        app.handle_event(click(cell_center(5, 4)))
        self.assertGreater(len(app.toasts), 0)
        app.update(5.0)
        app.draw()
        self.assertEqual(len(app.toasts), 0)

        # Leaving the gameplay screen clears transient toasts/animations.
        app.handle_event(click(cell_center(6, 4)))
        app.board_view.start_pawn_animation("p1", (8, 4), (7, 4), duration=1.0)
        self.assertGreater(len(app.toasts), 0)
        self.app.handle_event(key_event(pygame.K_ESCAPE))
        self.assertEqual(app.sm.state, AppState.PAUSE_OVERLAY)
        self.assertEqual(len(app.toasts), 0)
        self.assertFalse(app.board_view.has_active_animation)

    def test_pawn_animation_triggered_by_accepted_move_and_cleared_on_restart(self):
        app = self.app
        self.start_hvh()
        app.handle_event(click(cell_center(7, 4)))
        # Authoritative state updates immediately; animation is purely visual.
        self.assertEqual(app.controller.state["players"]["Red"]["position"], (7, 4))
        self.assertEqual(app.controller.state["current_player"], "Blue")
        self.assertTrue(app.board_view.has_active_animation)
        app.update(0.05)
        app.draw()
        app.update(1.0)
        self.assertFalse(app.board_view.has_active_animation)

        app.handle_event(click(cell_center(1, 4)))  # Blue moves
        self.assertTrue(app.board_view.has_active_animation)
        app.handle_event(key_event(pygame.K_ESCAPE))
        self.click_button("restart")
        self.assertFalse(app.board_view.has_active_animation)
        self.assertEqual(len(app.toasts), 0)
        self.assertEqual(app.controller.state["current_player"], "Red")

    def test_unavailable_actions_show_toasts_and_disabled_hud_undo_is_safe(self):
        app = self.app
        calls = []
        app.sound.play = lambda name: calls.append(name) or True
        self.start_hvh()
        buttons = app.hud._action_bar_buttons()
        undo_rect = buttons[2][2]
        # Undo has no callback; clicking shows a friendly toast and does not crash.
        app.handle_event(click(undo_rect.center))
        self.assertEqual(len(app.toasts), 1)
        self.assertIn("Undo", app.toasts.toasts[0].message)
        app.draw()  # disabled action bar rendering must not crash

    def test_ai_pending_click_and_error_feedback_show_toasts_without_state_change(self):
        app = self.app
        # Slow worker keeps the AI turn pending so locked interactions can be tested.
        created = []

        class SlowAgent:
            def __init__(self):
                self.calls = 0

            def choose_action(self, state):
                self.calls += 1
                time.sleep(0.25)
                from game.movement import get_legal_moves

                side = state["current_player"]
                return {"type": "move", "destination": sorted(get_legal_moves(state, side))[0]}

        from interface.ai_worker import AIWorker

        def make_agent(side, level):
            agent = SlowAgent()
            created.append(agent)
            return agent

        with patch("interface.app.build_configured_agent", side_effect=make_agent):
            self.click_button("play")
            self.click_button("human_vs_ai")
            self.click_button("diff:easy")
            app.handle_event(click(cell_center(7, 4)))
            app.update(0.01)
            self.assertTrue(app.adapter.ai_pending)
            before = copy.deepcopy(app.controller.state)
            app.handle_event(click(cell_center(1, 4)))
            self.assertEqual(app.controller.state, before)
            self.assertGreater(len(app.toasts), 0)
            self.assertIn("AI is thinking", app.toasts.toasts[-1].message)
            app.draw()

    def test_shutdown_cleans_toasts_animations_and_sound(self):
        app = self.app
        self.start_hvh()
        app.handle_event(click(cell_center(6, 4)))
        app.board_view.start_pawn_animation("p1", (8, 4), (7, 4), duration=1.0)
        self.assertGreater(len(app.toasts), 0)
        app.shutdown()
        self.assertEqual(len(app.toasts), 0)
        self.assertFalse(app.board_view.has_active_animation)
        self.assertFalse(app.worker.is_alive)

    def test_disabled_menu_button_does_not_activate_and_notifies(self):
        notices = []
        app = self.app
        app.nav.on_notice = notices.append
        sm = ScreenStateMachine(settings=InMemorySettings())
        nav = MenuNavigator(sm, on_notice=notices.append)
        btn = MenuButton("disabled_demo", "DISABLED", pygame.Rect(10, 10, 200, 50), disabled=True)
        self.assertFalse(btn.hit_test((0, 0)))
        self.assertTrue(btn.hit_test(btn.rect.center))
        nav._active_buttons = lambda: [btn]
        nav.handle_event(click(btn.rect.center))
        self.assertEqual(sm.state, AppState.START_MENU)
        self.assertTrue(any("unavailable" in n for n in notices))


if __name__ == "__main__":
    unittest.main()

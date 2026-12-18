import copy
import os
import threading
import time
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

from ai.agents_config import HUMAN
from game.game_state import copy_state
from game.movement import get_legal_moves
from interface.app import (
    AsyncAIAgent,
    QuoridorApp,
)
from interface.coords import cell_center, cell_to_rect
from interface.gameplay_input import MODE_MOVE, MODE_WALL
from interface.screen_state import AppState
from interface.themes import GROOVE_SIZE


def anchor_pos(row, col):
    x, y, w, h = cell_to_rect(row, col)
    return (x + w + GROOVE_SIZE // 2, y + h + GROOVE_SIZE // 2)


def key_event(key):
    return pygame.event.Event(pygame.KEYDOWN, {"key": key})


def click_event(pos, button=1):
    return pygame.event.Event(
        pygame.MOUSEBUTTONDOWN, {"pos": pos, "button": button}
    )


def motion_event(pos):
    return pygame.event.Event(pygame.MOUSEMOTION, {"pos": pos})


class GoalRaceAgent:
    """Fast deterministic AI delegate that races to the goal row."""

    def __init__(self, delay=0.0, mutate=False, error=None):
        self.delay = delay
        self.mutate = mutate
        self.error = error
        self.calls = 0
        self.thread_ident = None
        self.received_state = None

    def choose_action(self, state):
        self.calls += 1
        self.thread_ident = threading.get_ident()
        self.received_state = state
        if self.delay:
            time.sleep(self.delay)
        if self.error is not None:
            raise self.error

        side = state["current_player"]
        if side == "Red":
            row, col = state["players"]["Red"]["position"]
            target = (row - 1, 4)
        else:
            # Blue first walks to column 0, then races down the left edge.
            row, col = state["players"]["Blue"]["position"]
            if col > 0:
                target = (row, col - 1)
            else:
                target = (row + 1, 0)

        legal = [tuple(move) for move in get_legal_moves(state, side)]
        if target in legal:
            action = {"type": "move", "destination": target}
        else:
            action = {"type": "move", "destination": legal[0]}
        if self.mutate:
            state["players"]["Blue"]["position"] = (8, 8)
            state["status"] = "finished"
        return action


class AppIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.app = QuoridorApp()

    def tearDown(self):
        self.app.shutdown()

    # --- helpers ------------------------------------------------------

    def click_button(self, action_id):
        button = next(
            b for b in self.app.nav._active_buttons() if b.action_id == action_id
        )
        consumed = self.app.handle_event(click_event(button.rect.center))
        self.assertTrue(consumed)

    def click_cell(self, row, col):
        return self.app.handle_event(click_event(cell_center(row, col)))

    def press(self, key):
        return self.app.handle_event(key_event(key))

    def step_until(self, predicate, timeout=5.0, dt=0.05, sleep=0.003):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self.app.update(dt)
            self.app.draw()
            if predicate():
                return True
            time.sleep(sleep)
        return predicate()

    def play_human_vs_human_red_win(self):
        for _ in range(40):
            if self.app.sm.state != AppState.GAMEPLAY:
                break
            state = self.app.controller.state
            side = state["current_player"]
            row, col = state["players"][side]["position"]
            if side == "Red":
                blue = state["players"]["Blue"]["position"]
                dest = (row - 2, col) if blue == (row - 1, col) else (row - 1, col)
                self.click_cell(*dest)
            else:
                dest = (row, 3 if col == 4 else 4)
                self.click_cell(*dest)
        self.assertEqual(self.app.sm.state, AppState.GAME_OVER)

    # --- tests --------------------------------------------------------

    def test_starts_on_start_menu_and_menus_modals_navigate(self):
        app = self.app
        self.assertEqual(app.sm.state, AppState.START_MENU)
        self.assertIsNone(app.controller)
        app.draw()
        self.assertEqual(pygame.display.get_caption()[0], "Quoridor AI")

        # Start Menu -> Controls modal -> back.
        self.click_button("controls")
        self.assertEqual(app.sm.state, AppState.CONTROLS_MODAL)
        app.draw()
        self.press(pygame.K_ESCAPE)
        self.assertEqual(app.sm.state, AppState.START_MENU)

        # Start Menu -> Settings modal -> toggle -> back.
        self.click_button("settings")
        self.assertEqual(app.sm.state, AppState.SETTINGS_MODAL)
        before = app.sm.settings.hints_enabled
        toggles, _ = app.nav._build_settings_items()
        app.handle_event(click_event(toggles[1].rect.center))
        self.assertNotEqual(app.sm.settings.hints_enabled, before)
        app.draw()
        self.press(pygame.K_ESCAPE)
        self.assertEqual(app.sm.state, AppState.START_MENU)

        # Start Menu -> Mode Select -> back.
        self.click_button("play")
        self.assertEqual(app.sm.state, AppState.MODE_SELECT)
        app.draw()
        self.click_button("back")
        self.assertEqual(app.sm.state, AppState.START_MENU)

    def test_human_vs_human_moves_walls_pause_restart_rematch_menu(self):
        app = self.app
        self.click_button("play")
        self.click_button("human_vs_human")
        self.assertEqual(app.sm.state, AppState.GAMEPLAY)
        self.assertEqual(app.controller.players, {"Red": HUMAN, "Blue": HUMAN})
        self.assertTrue(app.adapter.is_board_input_enabled())
        app.draw()

        # Illegal click is rejected without changing state.
        before = copy_state(app.controller.state)
        self.click_cell(6, 4)
        self.assertEqual(app.controller.state, before)
        self.assertEqual(app.adapter.feedback.kind, "rejected")
        self.assertEqual(len(app.hud.history._entries), 0)

        # Legal Red click moves through the controller and records history.
        self.click_cell(7, 4)
        self.assertEqual(app.controller.state["players"]["Red"]["position"], (7, 4))
        self.assertEqual(app.controller.state["current_player"], "Blue")
        self.assertEqual(app.adapter.feedback.kind, "accepted")
        self.assertEqual(len(app.hud.history._entries), 1)

        # Wall mode preview + placement for Blue.
        self.press(pygame.K_w)
        self.assertEqual(app.adapter.mode, MODE_WALL)
        app.handle_event(motion_event(anchor_pos(4, 4)))
        self.assertIs(app.adapter.hovered_wall_valid, True)
        app.handle_event(click_event(anchor_pos(4, 4)))
        self.assertIn((4, 4), app.controller.state["walls"]["horizontal"])
        self.assertEqual(app.controller.state["current_player"], "Red")
        self.assertEqual(len(app.hud.history._entries), 2)
        self.press(pygame.K_w)
        self.assertEqual(app.adapter.mode, MODE_MOVE)

        # Pause -> How to Play modal -> back to Pause -> resume.
        self.press(pygame.K_ESCAPE)
        self.assertEqual(app.sm.state, AppState.PAUSE_OVERLAY)
        app.draw()
        self.click_button("controls")
        self.assertEqual(app.sm.state, AppState.CONTROLS_MODAL)
        app.draw()
        self.press(pygame.K_ESCAPE)
        self.assertEqual(app.sm.state, AppState.PAUSE_OVERLAY)
        self.click_button("resume")
        self.assertEqual(app.sm.state, AppState.GAMEPLAY)

        # Pause -> Restart resets the match and clears history.
        old_controller = app.controller
        self.press(pygame.K_ESCAPE)
        self.click_button("restart")
        self.assertEqual(app.sm.state, AppState.GAMEPLAY)
        self.assertIsNot(app.controller, old_controller)
        self.assertEqual(app.controller.state["players"]["Red"]["position"], (8, 4))
        self.assertEqual(app.controller.state["players"]["Blue"]["position"], (0, 4))
        self.assertEqual(app.controller.state["walls"], {"horizontal": [], "vertical": []})
        self.assertEqual(len(app.hud.history._entries), 0)

        # Play to a real checkmate -> Game Over -> Rematch.
        self.play_human_vs_human_red_win()
        self.assertEqual(app.controller.state["winner"], "Red")
        self.assertEqual(app.nav.winner_label, "PLAYER 1 (RED) WINS!")
        app.draw()
        self.click_button("rematch")
        self.assertEqual(app.sm.state, AppState.GAMEPLAY)
        self.assertEqual(app.controller.state["status"], "active")
        self.assertIsNone(app.controller.state["winner"])
        self.assertEqual(len(app.hud.history._entries), 0)
        self.assertEqual(app.controller.state["players"]["Red"]["position"], (8, 4))

        # Pause -> Quit to Menu releases the match.
        self.press(pygame.K_ESCAPE)
        self.click_button("menu")
        self.assertEqual(app.sm.state, AppState.START_MENU)
        self.assertIsNone(app.controller)
        self.assertIsNone(app.adapter.state)
        self.assertIsNone(app.hud.state)
        self.assertEqual(len(app.hud.history._entries), 0)
        app.draw()

    def test_human_vs_ai_uses_selected_profile_and_blocks_input_pending(self):
        app = self.app
        self.click_button("play")
        self.click_button("human_vs_ai")
        self.assertEqual(app.sm.state, AppState.AI_LEVEL_SELECT)
        app.draw()
        level_ids = [b.action_id for b in app.nav._active_buttons()]
        self.assertEqual(
            [i for i in level_ids if i.startswith("diff:")],
            ["diff:easy", "diff:medium", "diff:hard"],
        )
        self.click_button("diff:easy")
        self.assertEqual(app.sm.state, AppState.GAMEPLAY)

        self.assertIs(app.controller.players["Red"], HUMAN)
        blue = app.controller.players["Blue"]
        self.assertIsInstance(blue, AsyncAIAgent)
        # Full Easy profile settings reach the configured AI delegate.
        self.assertEqual(blue.depth, 1)
        self.assertEqual(blue.delegate.max_wall_candidates, 12)
        self.assertFalse(blue.delegate.move_ordering)

        self.click_cell(7, 4)
        self.assertEqual(app.controller.state["current_player"], "Blue")
        self.assertEqual(len(app.hud.history._entries), 1)
        # One update submits the background job and shows thinking status.
        app.update(1 / 60)
        self.assertTrue(app.adapter.ai_pending)
        self.assertTrue(app.hud.ai_thinking)
        self.assertFalse(app.adapter.is_board_input_enabled())

        # Board/key input is rejected while AI work is pending.
        pending_state = copy_state(app.controller.state)
        hints_before = app.sm.settings.hints_enabled
        self.click_cell(1, 4)
        self.press(pygame.K_h)
        self.press(pygame.K_w)
        self.press(pygame.K_r)
        self.assertEqual(app.controller.state, pending_state)
        self.assertEqual(app.sm.settings.hints_enabled, hints_before)
        self.assertEqual(app.adapter.mode, MODE_MOVE)
        app.draw()

        # Background result arrives, is applied on the main thread, and the
        # human regains control.
        applied = self.step_until(
            lambda: app.controller.state["current_player"] == "Red"
            and not app.adapter.ai_pending
        )
        self.assertTrue(applied)
        self.assertFalse(app.hud.ai_thinking)
        self.assertTrue(app.adapter.is_board_input_enabled())
        self.assertNotEqual(
            app.controller.state["players"]["Blue"]["position"], (0, 4)
        )
        self.assertEqual(len(app.hud.history._entries), 2)
        self.assertEqual(app.controller.state["status"], "active")

        self.press(pygame.K_ESCAPE)
        self.click_button("menu")
        self.assertIsNone(app.controller)
        self.assertFalse(app.hud.ai_thinking)

    def test_ai_vs_ai_runs_automatically_finishes_rematches_and_pauses(self):
        app = self.app
        builder_calls = []

        def make_agent(side, level):
            builder_calls.append((side, level))
            return GoalRaceAgent()

        with patch("interface.app.build_configured_agent", side_effect=make_agent):
            self.click_button("play")
            self.click_button("ai_vs_ai")
            self.assertEqual(app.sm.state, AppState.AI_LEVEL_SELECT)
            self.click_button("diff:easy")
            self.assertEqual(app.sm.state, AppState.GAMEPLAY)

            self.assertEqual(
                builder_calls, [("Red", "easy"), ("Blue", "easy")]
            )
            self.assertEqual(app.adapter.human_sides(), set())
            self.assertIsInstance(app.controller.players["Red"], AsyncAIAgent)
            self.assertIsInstance(app.controller.players["Blue"], AsyncAIAgent)
            self.assertFalse(app.adapter.is_board_input_enabled())

            # Human board input is ignored in automated mode.
            initial = copy_state(app.controller.state)
            self.click_cell(7, 4)
            self.press(pygame.K_w)
            self.press(pygame.K_h)
            self.assertEqual(app.controller.state, initial)
            self.assertIsNone(app.adapter.feedback)
            app.draw()

            finished = self.step_until(
                lambda: app.sm.state == AppState.GAME_OVER, timeout=8.0
            )
            self.assertTrue(finished)
            self.assertEqual(app.controller.state["winner"], "Red")
            self.assertEqual(app.controller.state["status"], "finished")
            self.assertEqual(len(app.hud.history._entries), 15)
            self.assertEqual(
                [e.player for e in reversed(app.hud.history._entries)][:4],
                ["Red", "Blue", "Red", "Blue"],
            )
            app.draw()

            # Rematch resets controller/state/history.
            old_controller = app.controller
            self.click_button("rematch")
            self.assertEqual(app.sm.state, AppState.GAMEPLAY)
            self.assertIsNot(app.controller, old_controller)
            self.assertEqual(app.controller.state["current_player"], "Red")
            self.assertEqual(
                app.controller.state["players"]["Red"]["position"], (8, 4)
            )
            self.assertEqual(len(app.hud.history._entries), 0)

            # Pause while AI is thinking suspends state updates; resume
            # continues the automated match.
            app.update(0.05)
            self.assertTrue(app.hud.ai_thinking)
            self.press(pygame.K_ESCAPE)
            self.assertEqual(app.sm.state, AppState.PAUSE_OVERLAY)
            paused_state = copy_state(app.controller.state)
            paused_history = len(app.hud.history._entries)
            for _ in range(6):
                app.update(0.05)
                app.draw()
                time.sleep(0.01)
            self.assertEqual(app.controller.state, paused_state)
            self.assertEqual(len(app.hud.history._entries), paused_history)

            self.click_button("resume")
            self.assertEqual(app.sm.state, AppState.GAMEPLAY)
            resumed = self.step_until(
                lambda: len(app.hud.history._entries) > paused_history,
                timeout=3.0,
            )
            self.assertTrue(resumed)
            app.draw()

            # Pause -> Quit to Menu cleans up automated state.
            self.press(pygame.K_ESCAPE)
            self.click_button("menu")
            self.assertEqual(app.sm.state, AppState.START_MENU)
            self.assertIsNone(app.controller)
            self.assertFalse(app.hud.ai_thinking)
            app.draw()

    def test_slow_ai_keeps_main_thread_responsive_and_pause_cancels_restart(self):
        app = self.app
        created = []

        def make_agent(side, level):
            agent = GoalRaceAgent(delay=0.35, mutate=True)
            created.append(agent)
            return agent

        with patch("interface.app.build_configured_agent", side_effect=make_agent):
            self.click_button("play")
            self.click_button("human_vs_ai")
            self.click_button("diff:easy")
            self.click_cell(7, 4)
            self.assertEqual(app.controller.state["current_player"], "Blue")

            # Submitting the background job returns immediately.
            started = time.perf_counter()
            app.update(0.01)
            app.draw()
            self.assertLess(time.perf_counter() - started, 0.25)
            self.assertTrue(app.adapter.ai_pending)
            self.assertTrue(app.hud.ai_thinking)
            self.assertEqual(len(created), 1)
            agent = created[0]

            # Main thread stays responsive while the worker sleeps/searches.
            started = time.perf_counter()
            for _ in range(5):
                app.update(0.01)
                app.draw()
            self.assertLess(time.perf_counter() - started, 0.25)
            live_state = app.controller.state
            self.assertEqual(live_state["players"]["Blue"]["position"], (0, 4))

            # Pause suspends application even after the worker result is ready.
            self.press(pygame.K_ESCAPE)
            self.assertEqual(app.sm.state, AppState.PAUSE_OVERLAY)
            deadline = time.monotonic() + 0.45
            while time.monotonic() < deadline:
                app.update(0.05)
                app.draw()
                time.sleep(0.02)
            self.assertEqual(app.sm.state, AppState.PAUSE_OVERLAY)
            self.assertEqual(live_state["players"]["Blue"]["position"], (0, 4))
            self.assertEqual(len(app.hud.history._entries), 1)

            # Resume applies the result on the main thread.  The worker's
            # snapshot mutation never touched the live state.
            self.click_button("resume")
            applied = self.step_until(
                lambda: app.controller.state["current_player"] == "Red"
                and not app.adapter.ai_pending
            )
            self.assertTrue(applied)
            self.assertEqual(app.controller.state["players"]["Blue"]["position"], (0, 3))
            self.assertEqual(app.controller.state["players"]["Red"]["position"], (7, 4))
            self.assertEqual(app.controller.state["status"], "active")
            self.assertEqual(len(app.hud.history._entries), 2)
            self.assertIsNot(agent.received_state, app.controller.state)
            self.assertNotEqual(agent.thread_ident, threading.get_ident())

            # Another AI turn is pending, then Restart drops its stale result.
            self.click_cell(6, 4)
            self.assertEqual(app.controller.state["current_player"], "Blue")
            app.update(0.01)
            self.assertTrue(app.adapter.ai_pending)
            self.press(pygame.K_ESCAPE)
            self.assertEqual(app.sm.state, AppState.PAUSE_OVERLAY)
            self.click_button("restart")
            self.assertEqual(app.sm.state, AppState.GAMEPLAY)
            fresh_controller = app.controller
            self.assertEqual(fresh_controller.state["current_player"], "Red")
            self.assertEqual(fresh_controller.state["players"]["Red"]["position"], (8, 4))
            self.assertEqual(fresh_controller.state["players"]["Blue"]["position"], (0, 4))

            deadline = time.monotonic() + 0.5
            while time.monotonic() < deadline:
                app.update(0.05)
                app.draw()
                time.sleep(0.02)
            self.assertIs(app.controller, fresh_controller)
            self.assertEqual(app.controller.state["players"]["Red"]["position"], (8, 4))
            self.assertEqual(app.controller.state["players"]["Blue"]["position"], (0, 4))
            self.assertEqual(app.controller.state["current_player"], "Red")
            self.assertEqual(len(app.hud.history._entries), 0)
            self.assertFalse(app.adapter.ai_pending)
            self.assertFalse(app.hud.ai_thinking)

    def test_worker_error_is_reported_without_blocking_or_looping(self):
        app = self.app
        created = []

        def make_agent(side, level):
            agent = GoalRaceAgent(error=RuntimeError("boom"))
            created.append(agent)
            return agent

        with patch("interface.app.build_configured_agent", side_effect=make_agent):
            self.click_button("play")
            self.click_button("human_vs_ai")
            self.click_button("diff:easy")
            self.click_cell(7, 4)
            failed = self.step_until(
                lambda: app.adapter.feedback is not None
                and app.adapter.feedback.kind == "rejected",
                timeout=3.0,
            )
            self.assertTrue(failed)
            self.assertIn("AI error", app.adapter.feedback.message)
            self.assertIn("boom", app.adapter.feedback.message)
            self.assertFalse(app.adapter.ai_pending)
            self.assertFalse(app.hud.ai_thinking)
            self.assertEqual(app.controller.state["current_player"], "Blue")
            self.assertEqual(
                app.controller.state["players"]["Blue"]["position"], (0, 4)
            )
            self.assertEqual(len(app.hud.history._entries), 1)
            self.assertEqual(created[0].calls, 1)

            # The failed turn is not retried in a loop.
            for _ in range(5):
                app.update(0.05)
                time.sleep(0.01)
            self.assertEqual(created[0].calls, 1)
            app.draw()
            self.press(pygame.K_ESCAPE)
            self.assertEqual(app.sm.state, AppState.PAUSE_OVERLAY)
            self.click_button("menu")
            self.assertEqual(app.sm.state, AppState.START_MENU)
            self.assertIsNone(app.controller)

    def test_quit_event_and_run_loop_exit_cleanly(self):
        app = self.app
        import main as main_module

        self.assertTrue(callable(main_module.main))
        pygame.event.post(pygame.event.Event(pygame.QUIT))
        rc = app.run(max_frames=10)
        self.assertEqual(rc, 0)
        self.assertTrue(app.sm.should_exit)
        self.assertFalse(app.worker.is_alive)
        self.assertIsNone(app.controller)


if __name__ == "__main__":
    unittest.main()

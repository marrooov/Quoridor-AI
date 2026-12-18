"""Integrated multi-screen Pygame application for Quoridor AI.

``QuoridorApp`` wires together every GUI/engine contract:

* SCRUM-23 ``ScreenStateMachine`` + ``MenuNavigator`` (screens/overlays),
* SCRUM-19 ``BoardView`` + coordinate helpers,
* SCRUM-20 ``GameplayHUD`` (sidebar, move history, thinking indicator),
* SCRUM-24 ``GameplayInputAdapter`` (mouse/keyboard input and previews),
* SCRUM-16 mode configuration (Human vs Human / Human vs AI / AI vs AI),
* SCRUM-17 ``GameController`` (validation and authoritative state), and
* SCRUM-26 difficulty profiles (depth + configured AI agent per side).

All AI searches run on :class:`interface.ai_worker.AIWorker` using a
deep-copied state snapshot; results are polled and validated/applied on the
Pygame main thread only.  This module contains the only application loop and
targets 60 FPS via ``pygame.time.Clock.tick(60)``.
"""

from __future__ import annotations

import copy
from typing import Any

import pygame

from ai.agent_factory import build_configured_agent
from ai.agents_config import HUMAN
from ai.minimax import DEFAULT_DEPTH
from game.game_state import copy_state
from interface.ai_worker import AIResult, AIWorker
from interface.board_view import BoardView, apply_window_branding
from interface.gameplay_input import (
    MODE_MOVE,
    GameplayInputAdapter,
    to_board_snapshot,
)
from interface.hud_sidebar import GameplayHUD
from interface.menus import MenuNavigator
from interface.screen_state import (
    AppState,
    DifficultyProfile,
    InMemorySettings,
    MatchConfig,
    ScreenStateMachine,
    SettingsStore,
)
from interface.themes import WINDOW_HEIGHT, WINDOW_WIDTH
from simulation.game_controller import GameController

MODE_HUMAN_VS_HUMAN = "human_vs_human"
MODE_HUMAN_VS_AI = "human_vs_ai"
MODE_AI_VS_AI = "ai_vs_ai"

#: Minimum time an AI turn stays in the "AI is thinking..." state before the
#: already-computed result is applied.  Keeps fast (Easy) responses readable
#: without ever blocking the main thread.
MIN_AI_TURN_DELAY = 0.20


class AsyncAIAgent:
    """Controller player wrapper whose action arrives from the AI worker.

    The controller remains the single authority that validates and applies
    actions.  When the background worker returns an action, the app hands it
    to this wrapper and calls ``controller.execute_turn()`` on the main
    thread; ``choose_action`` then returns that precomputed action instead of
    searching synchronously on the UI thread.
    """

    def __init__(self, delegate: Any, side: str) -> None:
        self.delegate = delegate
        self.side = side
        self._next_action: dict | None = None

    def set_action(self, action: dict | None) -> None:
        self._next_action = copy.deepcopy(action) if action is not None else None

    def clear_action(self) -> None:
        self._next_action = None

    def choose_action(self, state: dict) -> dict | None:
        action = self._next_action
        self._next_action = None
        return copy.deepcopy(action)

    def __getattr__(self, name: str) -> Any:
        # Proxy read-only introspection (e.g. ``depth``) to the real agent.
        delegate = self.__dict__.get("delegate")
        if delegate is None:
            raise AttributeError(name)
        return getattr(delegate, name)


class QuoridorApp:
    """Complete standalone Quoridor AI desktop application."""

    def __init__(
        self,
        *,
        settings: SettingsStore | None = None,
        difficulty_profiles: list[DifficultyProfile] | None = None,
        worker: AIWorker | None = None,
        surface: pygame.Surface | None = None,
    ) -> None:
        pygame.init()
        self.screen = surface or pygame.display.set_mode(
            (WINDOW_WIDTH, WINDOW_HEIGHT)
        )
        apply_window_branding("Quoridor AI")
        self.clock = pygame.time.Clock()

        self.worker = worker or AIWorker()

        self.sm = ScreenStateMachine(
            settings=settings if settings is not None else InMemorySettings(),
            difficulty_profiles=difficulty_profiles,
        )
        self.nav = MenuNavigator(
            self.sm,
            on_start_match=self.start_match,
            on_restart_match=self.restart_match,
        )
        self.board_view = BoardView("tabletop")
        self.adapter = GameplayInputAdapter(self.sm, fonts=self.nav.fonts)
        self.adapter.on_action = self.submit_human_action
        self.hud = GameplayHUD(
            self.nav.fonts,
            on_pause=self._request_pause,
            on_toggle_hint=self._hud_toggle_hints,
            on_rotate_wall=self._hud_rotate_wall,
            on_undo=None,
        )

        # Active match/session runtime.
        self.controller: GameController | None = None
        self._human_input_queue: list[dict] = []
        self._ai_agents: dict[str, AsyncAIAgent] = {}
        self._pending_request_id: int | None = None
        self._pending_side: str | None = None
        self._pending_elapsed: float = 0.0
        self._ready_result: AIResult | None = None
        self._ai_error: str | None = None
        self._shutdown = False

    # ------------------------------------------------------------------
    # Main loop
    # ------------------------------------------------------------------

    def run(self, max_frames: int | None = None) -> int:
        """Run the 60 FPS event/update/render loop until exit."""
        frames = 0
        try:
            while not self.sm.should_exit:
                dt = self.clock.tick(60) / 1000.0
                # Clamp a long stall (e.g. window drag) so animations/cooldowns
                # do not jump ahead.
                dt = min(dt, 0.1)

                self.pump_events()
                if self.sm.should_exit:
                    break

                self.update(dt)
                self.draw()
                frames += 1
                if max_frames is not None and frames >= max_frames:
                    break
        finally:
            self.shutdown()
        return 0

    def pump_events(self) -> None:
        """Translate all pending Pygame events into application actions."""
        for event in pygame.event.get():
            self.handle_event(event)
            if self.sm.should_exit:
                break

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Route one Pygame event to the active screen/overlay or gameplay."""
        if event.type == pygame.QUIT:
            self.sm.request_exit()
            return True

        if self.sm.state == AppState.GAMEPLAY:
            if self.adapter.handle_event(event):
                self._sync_after_transition()
                return True
            if self.hud.handle_event(event):
                self._sync_after_transition()
                return True
            return False

        consumed = self.nav.handle_event(event)
        self._sync_after_transition()
        return consumed

    def update(self, dt: float) -> None:
        """Advance UI animations and background AI turn handling."""
        self.nav.update(dt)
        self._sync_after_transition()
        if self.sm.state != AppState.GAMEPLAY:
            return
        self._update_ai_turn(dt)

    def draw(self) -> None:
        """Render the active screen (plus gameplay scene when appropriate)."""
        if self._game_scene_visible():
            self.screen.fill(self.board_view.theme.window_bg)
            snapshot = to_board_snapshot(self.adapter.state)
            if snapshot is not None:
                self.board_view.draw(self.screen, snapshot)
            self.adapter.draw(self.screen)
            self.hud.draw(self.screen)
        self.nav.draw(self.screen)
        pygame.display.flip()

    def shutdown(self) -> None:
        """Stop the worker thread and release Pygame resources cleanly."""
        if self._shutdown:
            return
        self._shutdown = True
        try:
            self.worker.cancel_pending()
            self.worker.shutdown(timeout=1.0)
        except Exception:
            pass
        self.controller = None
        self._human_input_queue.clear()
        self._ai_agents = {}
        try:
            pygame.quit()
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Match lifecycle
    # ------------------------------------------------------------------

    def start_match(self, config: MatchConfig | None = None) -> None:
        """Create a fresh controller/agents for the selected match config."""
        config = config or self.sm.match_config
        self._end_session()

        self._ai_error = None
        self._human_input_queue.clear()
        self.adapter.set_ai_pending(False)
        self.adapter.set_mode(MODE_MOVE)
        self.adapter.feedback = None
        self.adapter.on_action = self.submit_human_action
        self.hud.set_match_config(config)
        self.hud.clear_history()
        self.hud.set_ai_thinking(False)
        self.hud.set_state(None)
        self.nav.set_last_game_state(None)

        controller = GameController(
            self._human_input_provider,
            on_state_change=self._on_controller_state,
        )
        self.controller = controller

        depth = self._depth_for(config)
        ai_side = "Blue"
        if config.mode == MODE_HUMAN_VS_AI:
            human = str(config.human_side or "red").strip().lower()
            ai_side = "Red" if human == "blue" else "Blue"
        controller.start_game(
            config.mode,
            ai_side=ai_side,
            red_depth=depth,
            blue_depth=depth,
        )

        # Wrap every AI side so its decision comes from the background
        # worker.  Use the full SCRUM-26 profile settings when available.
        self._ai_agents = {}
        for side in ("Red", "Blue"):
            agent = controller.players[side]
            if agent is HUMAN:
                continue
            delegate = agent
            if config.difficulty is not None:
                try:
                    configured = build_configured_agent(
                        side, config.difficulty.key
                    )
                except Exception:
                    configured = None
                if configured is not None:
                    delegate = configured
            bridge = AsyncAIAgent(delegate, side)
            controller.players[side] = bridge
            self._ai_agents[side] = bridge

        self.adapter.set_state(controller.state)

    def restart_match(self, config: MatchConfig | None = None) -> None:
        """Cancel any pending AI work and start a fresh match."""
        self.start_match(config or self.sm.match_config)

    def _end_session(self) -> None:
        """Cancel background work and release the active match."""
        self.worker.cancel_pending()
        self.controller = None
        self._human_input_queue.clear()
        self._ai_agents = {}
        self._ai_error = None
        self._clear_pending_ai_state()
        self.adapter.on_state_change(None)
        self.adapter.set_ai_pending(False)
        self.hud.clear_history()
        self.hud.set_state(None)
        self.hud.set_ai_thinking(False)
        self.nav.set_last_game_state(None)

    @staticmethod
    def _depth_for(config: MatchConfig) -> int:
        profile = config.difficulty
        if profile is not None:
            raw = (profile.config or {}).get("depth", DEFAULT_DEPTH)
            try:
                return int(raw)
            except (TypeError, ValueError):
                return DEFAULT_DEPTH
        return DEFAULT_DEPTH

    # ------------------------------------------------------------------
    # Controller callbacks (always invoked on the main thread)
    # ------------------------------------------------------------------

    def _human_input_provider(self, state: dict, side: str) -> dict | None:
        return self._human_input_queue.pop(0) if self._human_input_queue else None

    def _on_controller_state(self, state: dict) -> None:
        self.adapter.on_state_change(state)
        self.hud.set_state(state)
        self.nav.set_last_game_state(state)

        if state.get("status") == "finished":
            winner = state.get("winner")
            if winner == "Blue":
                self.nav.set_winner("PLAYER 2 (BLUE) WINS!", is_p1_red=False)
            else:
                self.nav.set_winner("PLAYER 1 (RED) WINS!", is_p1_red=True)
            self._clear_pending_ai_state()
            if self.sm.state == AppState.GAMEPLAY:
                self.sm.trigger_game_over()

    def submit_human_action(self, action: dict) -> bool:
        """Apply one validated human action through the SCRUM-17 controller."""
        controller = self.controller
        if controller is None or controller.state is None:
            return False
        if self.sm.state != AppState.GAMEPLAY:
            return False
        if self._pending_request_id is not None or self.adapter.ai_pending:
            return False
        if self._ai_error is not None:
            return False

        side = controller.state.get("current_player")
        if side not in controller.players:
            return False
        if controller.players[side] is not HUMAN:
            return False
        if controller.is_over():
            return False

        action_copy = copy.deepcopy(action)
        self._human_input_queue.append(action_copy)
        applied = controller.execute_turn()
        if not applied:
            self._human_input_queue.clear()
            return False
        self.hud.record_move(side, action_copy)
        return True

    # ------------------------------------------------------------------
    # Background AI turn handling
    # ------------------------------------------------------------------

    def _update_ai_turn(self, dt: float) -> None:
        controller = self.controller
        if controller is None or controller.state is None:
            return
        if controller.is_over():
            self._clear_pending_ai_state()
            return

        self._poll_ai_results()

        state = controller.state
        if state.get("status") != "active" or state.get("winner") is not None:
            self._clear_pending_ai_state()
            return

        side = state.get("current_player")
        agent = controller.players.get(side) if side else None
        if agent is HUMAN or agent is None:
            if self._pending_request_id is not None:
                self._clear_pending_ai_state(cancel_worker=True)
            return

        if self._ai_error is not None:
            return

        if self._pending_request_id is None:
            bridge = self._ai_agents.get(side)
            if bridge is None:
                self._report_ai_error("No AI agent configured for this side")
                return
            try:
                # copy_state gives the worker an isolated snapshot; AIWorker
                # deep-copies again before crossing the thread boundary.
                self._pending_request_id = self.worker.submit(
                    copy_state(state), side, bridge.delegate
                )
            except Exception as exc:
                self._report_ai_error(str(exc))
                return
            self._pending_side = side
            self._pending_elapsed = 0.0
            self._ready_result = None
            self.adapter.set_ai_pending(True)
            self.hud.set_ai_thinking(True)

        # A result is only applied on the main thread, after the minimum
        # "thinking" delay, and only if it still belongs to the live turn.
        self._pending_elapsed += dt
        if self._ready_result is not None and self._pending_elapsed >= MIN_AI_TURN_DELAY:
            result = self._ready_result
            self._ready_result = None
            self._pending_request_id = None
            self._pending_side = None
            self._pending_elapsed = 0.0
            self.adapter.set_ai_pending(False)
            self.hud.set_ai_thinking(False)
            self._apply_ai_result(result)

    def _poll_ai_results(self) -> None:
        for result in self.worker.poll():
            if result.request_id != self._pending_request_id:
                continue  # stale/orphaned result from a cancelled match
            if result.side != self._pending_side:
                continue
            if result.error is not None:
                self._report_ai_error(result.error)
                continue
            if result.action is None:
                self._report_ai_error("AI returned no legal action")
                continue
            self._ready_result = result

    def _apply_ai_result(self, result: AIResult) -> None:
        controller = self.controller
        if controller is None or controller.state is None:
            return
        if controller.state.get("status") != "active":
            return
        if controller.state.get("current_player") != result.side:
            return
        bridge = controller.players.get(result.side)
        if not isinstance(bridge, AsyncAIAgent):
            return

        bridge.set_action(result.action)
        try:
            applied = controller.execute_turn()
        finally:
            bridge.clear_action()

        if not applied:
            self._report_ai_error("AI action rejected by controller")
            return
        if result.action is not None:
            self.hud.record_move(result.side, result.action)

    def _report_ai_error(self, message: str) -> None:
        self._ai_error = message
        self._pending_request_id = None
        self._pending_side = None
        self._pending_elapsed = 0.0
        self._ready_result = None
        self.adapter.set_ai_pending(False)
        self.hud.set_ai_thinking(False)
        self.adapter.notify_action_result(False, f"AI error: {message}")

    def _clear_pending_ai_state(self, cancel_worker: bool = False) -> None:
        self._pending_request_id = None
        self._pending_side = None
        self._pending_elapsed = 0.0
        self._ready_result = None
        self.adapter.set_ai_pending(False)
        self.hud.set_ai_thinking(False)
        if cancel_worker:
            self.worker.cancel_pending()

    # ------------------------------------------------------------------
    # HUD callbacks / screen synchronization
    # ------------------------------------------------------------------

    def _request_pause(self) -> None:
        if self.sm.state != AppState.GAMEPLAY:
            return
        self.adapter.clear_previews()
        try:
            self.sm.pause_game()
        except Exception:
            pass

    def _hud_toggle_hints(self) -> None:
        if self.sm.state == AppState.GAMEPLAY and self.adapter.is_board_input_enabled():
            self.adapter.toggle_hints()

    def _hud_rotate_wall(self) -> None:
        if self.sm.state == AppState.GAMEPLAY and self.adapter.is_board_input_enabled():
            self.adapter.rotate_wall()

    def _sync_after_transition(self) -> None:
        """Release the match when the navigator returns to the Start Menu."""
        if self.sm.state == AppState.START_MENU and self.controller is not None:
            self._end_session()
        elif self.sm.state != AppState.GAMEPLAY:
            self.adapter.clear_previews()

    def _game_scene_visible(self) -> bool:
        if self.controller is None or self.controller.state is None:
            return False
        state = self.sm.state
        if state in (AppState.GAMEPLAY, AppState.PAUSE_OVERLAY, AppState.GAME_OVER):
            return True
        if (
            state in (AppState.CONTROLS_MODAL, AppState.SETTINGS_MODAL)
            and self.sm._previous_state == AppState.PAUSE_OVERLAY
        ):
            return True
        return False

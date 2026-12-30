"""Interactive mouse/keyboard input adapter for the Quoridor AI Gameplay screen.

The adapter:

* translates mouse positions with the SCRUM-19 coordinate helpers
  (``screen_to_cell`` / ``screen_to_wall_anchor``);
* shows hover previews only for legal pawn destinations;
* provides a wall-placement mode with translucent ghost-wall previews that
  visually distinguish valid (green) from invalid (red) placements;
* rotates the wall preview with right-click, ``R`` or ``Space``;
* toggles wall-placement mode with ``W`` (or ``Tab``);
* requests the Pause overlay with ``Esc`` through the SCRUM-23
  ``ScreenStateMachine`` (non-blocking);
* toggles the read-only shortest-path hint overlay with ``H``;
* submits requested actions to the SCRUM-17 ``GameController`` through
  ``on_action`` and never mutates game state itself.

Validation is delegated to the read-only engine helpers
(``game.movement`` / ``game.game_rules.validate_action``).  Accepted actions
are applied only by the controller/engine.

The adapter ignores board input when it is not a human player's turn, while an
AI action is pending, when a modal/overlay owns input, or after the match has
ended.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import pygame

from ai.pathfinding import find_shortest_path
from game.game_rules import validate_action
from game.movement import get_legal_moves
from interface.board_view import draw_path_hint
from interface.coords import (
    cell_to_rect,
    screen_to_cell,
    screen_to_wall_anchor,
    wall_to_rect,
)
from interface.screen_state import AppState, ScreenStateMachine
from interface.themes import (
    BOARD_CANVAS_SIZE,
    BOARD_ORIGIN_X,
    BOARD_ORIGIN_Y,
)
from interface.ui_widgets import PALETTE, MenuFonts

MODE_MOVE = "move"
MODE_WALL = "wall"

HORIZONTAL = "horizontal"
VERTICAL = "vertical"

COLUMN_LETTERS = "abcdefghi"

#: Board interaction area (left of the sidebar).
BOARD_RECT = pygame.Rect(
    BOARD_ORIGIN_X, BOARD_ORIGIN_Y, BOARD_CANVAS_SIZE, BOARD_CANVAS_SIZE
)


@dataclass(frozen=True)
class ActionFeedback:
    """User-facing result of the latest accepted or rejected action."""

    kind: str  # "accepted" | "rejected"
    message: str
    action: dict | None = None


def to_board_snapshot(state: dict | None) -> dict | None:
    """Convert a controller/game state into the legacy ``BoardView`` snapshot.

    ``BoardView.draw`` expects ``p1_pos`` / ``p2_pos`` and an iterable of
    ``(row, col, "H"|"V")`` walls, whereas game logic stores
    ``players[*]["position"]`` and ``walls["horizontal"|"vertical"]``.
    Returns ``None`` when no state is available.
    """
    if not isinstance(state, dict):
        return None

    players = state.get("players")
    if isinstance(players, dict) and "Red" in players and "Blue" in players:
        walls: list[tuple[int, int, str]] = []
        wall_map = state.get("walls", {})
        if isinstance(wall_map, dict):
            for row, col in wall_map.get("horizontal", ()):
                walls.append((int(row), int(col), "H"))
            for row, col in wall_map.get("vertical", ()):
                walls.append((int(row), int(col), "V"))
        return {
            "p1_pos": tuple(players["Red"]["position"]),
            "p2_pos": tuple(players["Blue"]["position"]),
            "walls": walls,
        }

    # Already in legacy snapshot form.
    snapshot: dict = {
        "p1_pos": state.get("p1_pos", (8, 4)),
        "p2_pos": state.get("p2_pos", (0, 4)),
        "walls": list(state.get("walls", ())),
    }
    return snapshot


def _cell_notation(row: int, col: int) -> str:
    return f"{COLUMN_LETTERS[col]}{row}"


def _wall_notation(row: int, col: int, orientation: str) -> str:
    tag = "H" if orientation == HORIZONTAL else "V"
    return f"{tag}({row},{col})"


class GameplayInputAdapter:
    """Controller-facing mouse/keyboard input handler for the Gameplay screen."""

    def __init__(
        self,
        state_machine: ScreenStateMachine,
        *,
        on_action: Callable[[dict], bool | None] | None = None,
        fonts: MenuFonts | None = None,
    ) -> None:
        self.sm = state_machine
        self.on_action = on_action
        self.fonts = fonts

        # Latest state snapshot, fed by the controller's on_state_change.
        self.state: dict | None = None

        # While True, an AI action is pending (e.g. worker thread in SCRUM-25).
        self.ai_pending: bool = False

        # Interaction mode and wall preview orientation.
        self.mode: str = MODE_MOVE
        self.wall_orientation: str = HORIZONTAL

        # Pointer / preview state.  All cleared on cancel/leave/state update.
        self.pointer_pos: tuple[int, int] | None = None
        self._hovered_destination: tuple[int, int] | None = None
        self._hovered_wall: tuple[int, int] | None = None
        self._hovered_wall_valid: bool | None = None

        # Latest accepted/rejected feedback shown to the player.
        self.feedback: ActionFeedback | None = None

        self._hints_fallback: bool = True
        self._fallback_font: pygame.font.Font | None = None

    # ------------------------------------------------------------------
    # State / match lifecycle
    # ------------------------------------------------------------------

    def set_state(self, state: dict | None) -> None:
        """Update the cached state snapshot and clear stale previews."""
        self.state = state
        self.clear_previews()

    def on_state_change(self, state: dict | None) -> None:
        """Controller ``on_state_change`` hook.

        The game state changed (accepted action, turn switch, restart or game
        over): clear previews, pending hover and stale feedback.
        """
        self.state = state
        self.clear_previews()
        self.feedback = None

    def set_ai_pending(self, pending: bool) -> None:
        """Mark whether an AI action is currently pending."""
        self.ai_pending = bool(pending)
        if self.ai_pending:
            self.clear_previews()

    def human_sides(self) -> set[str]:
        """Return the sides controlled by a human for the active match mode."""
        config = self.sm.match_config
        if config.mode == "human_vs_human":
            return {"Red", "Blue"}
        if config.mode == "human_vs_ai":
            side = str(config.human_side or "red").strip().lower()
            return {"Blue"} if side == "blue" else {"Red"}
        return set()

    def is_board_input_enabled(self) -> bool:
        """True only when board interaction is currently allowed."""
        if self.sm.state != AppState.GAMEPLAY:
            return False
        if self.ai_pending:
            return False
        state = self.state
        if not isinstance(state, dict):
            return False
        if state.get("status") != "active" or state.get("winner") is not None:
            return False
        current = state.get("current_player")
        return current in ("Red", "Blue") and current in self.human_sides()

    def legal_destinations(self) -> set[tuple[int, int]]:
        """Return legal pawn destinations for the active human player."""
        state = self.state
        if not isinstance(state, dict) or state.get("status") != "active":
            return set()
        current = state.get("current_player")
        if current not in ("Red", "Blue") or current not in self.human_sides():
            return set()
        return set(get_legal_moves(state, current))

    def hint_path(self) -> list[tuple[int, int]] | None:
        """Read-only shortest-path hint cells, or None when hidden/unavailable."""
        if not self.hints_enabled:
            return None
        if not self.is_board_input_enabled():
            return None
        state = self.state
        assert state is not None
        current = state["current_player"]
        path = find_shortest_path(state, current, return_path=True)
        return list(path) if isinstance(path, list) and path else None

    @property
    def hints_enabled(self) -> bool:
        settings = getattr(self.sm, "settings", None)
        if settings is not None and hasattr(settings, "hints_enabled"):
            return bool(settings.hints_enabled)
        return self._hints_fallback

    def toggle_hints(self) -> bool:
        """Toggle the shortest-path hint overlay and return the new value."""
        new_value = not self.hints_enabled
        settings = getattr(self.sm, "settings", None)
        if settings is not None and hasattr(settings, "hints_enabled"):
            try:
                settings.hints_enabled = new_value
                return new_value
            except Exception:
                pass
        self._hints_fallback = new_value
        return new_value

    # ------------------------------------------------------------------
    # Preview properties
    # ------------------------------------------------------------------

    @property
    def hovered_destination(self) -> tuple[int, int] | None:
        """Hovered legal pawn destination, or None."""
        return self._hovered_destination

    @property
    def hovered_wall_anchor(self) -> tuple[int, int] | None:
        """Hovered groove anchor for the ghost wall, or None."""
        return self._hovered_wall

    @property
    def hovered_wall_valid(self) -> bool | None:
        """Validity of the hovered ghost wall (None when no ghost wall)."""
        return self._hovered_wall_valid

    @property
    def hovered_wall_action(self) -> dict | None:
        if self._hovered_wall is None:
            return None
        row, col = self._hovered_wall
        return {
            "type": "wall",
            "row": row,
            "col": col,
            "orientation": self.wall_orientation,
        }

    # ------------------------------------------------------------------
    # Preview lifecycle / mode controls
    # ------------------------------------------------------------------

    def _reset_hover(self) -> None:
        self._hovered_destination = None
        self._hovered_wall = None
        self._hovered_wall_valid = None

    def clear_previews(self) -> None:
        """Clear hover previews, pointer and the pending selection."""
        self._reset_hover()
        self.pointer_pos = None

    # Alias used by the Gameplay screen on cancel.
    cancel_selection = clear_previews

    def toggle_wall_mode(self) -> str:
        """Switch between move mode and wall-placement mode."""
        self.set_mode(MODE_WALL if self.mode == MODE_MOVE else MODE_MOVE)
        return self.mode

    def set_mode(self, mode: str) -> str:
        if mode not in (MODE_MOVE, MODE_WALL):
            raise ValueError(f"Unknown input mode: {mode!r}")
        self.mode = mode
        self._reset_hover()
        self._refresh_hover()
        return self.mode

    def rotate_wall(self) -> str:
        """Rotate the wall preview orientation (H <-> V)."""
        self.wall_orientation = (
            VERTICAL if self.wall_orientation == HORIZONTAL else HORIZONTAL
        )
        self._refresh_hover()
        return self.wall_orientation

    # ------------------------------------------------------------------
    # Event handling
    # ------------------------------------------------------------------

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Handle a Pygame event.  Return True when the adapter consumed it."""
        # A modal / menu / overlay owns input.
        if self.sm.state != AppState.GAMEPLAY:
            return False

        event_type = event.type

        if event_type == pygame.KEYDOWN:
            return self._handle_keydown(event)

        if event_type == pygame.MOUSEMOTION:
            if not self.is_board_input_enabled():
                self.clear_previews()
                return False
            if not BOARD_RECT.collidepoint(event.pos):
                # Pointer left the board.
                self.clear_previews()
                return False
            self.pointer_pos = event.pos
            self._refresh_hover()
            return True

        window_leave = getattr(pygame, "WINDOWLEAVE", None)
        if window_leave is not None and event_type == window_leave:
            self.clear_previews()
            return False

        if event_type == pygame.MOUSEBUTTONDOWN:
            if not self.is_board_input_enabled():
                self.clear_previews()
                return False
            if not BOARD_RECT.collidepoint(event.pos):
                # Sidebar / outside-board click: not ours.
                if event.button == 1:
                    self.clear_previews()
                return False
            if event.button == 3:
                # Right-click rotates the wall preview.
                self.pointer_pos = event.pos
                self.rotate_wall()
                return True
            if event.button == 1:
                self.pointer_pos = event.pos
                self._refresh_hover()
                self._handle_left_click()
                return True
            return False

        return False

    def _handle_keydown(self, event: pygame.event.Event) -> bool:
        if event.key == pygame.K_ESCAPE:
            return self._request_pause()

        if not self.is_board_input_enabled():
            return False

        if event.key in (pygame.K_r, pygame.K_SPACE):
            self.rotate_wall()
            return True
        if event.key == pygame.K_h:
            self.toggle_hints()
            return True
        if event.key in (pygame.K_w, pygame.K_TAB):
            self.toggle_wall_mode()
            return True
        return False

    def _request_pause(self) -> bool:
        """Esc requests the Pause overlay through the state machine."""
        self.clear_previews()
        state = self.state
        if isinstance(state, dict) and state.get("status") != "active":
            # Match ended: gameplay shortcuts are ignored.
            return False
        self.sm.pause_game()
        return True

    def _refresh_hover(self) -> None:
        self._reset_hover()

        if not self.is_board_input_enabled() or self.pointer_pos is None:
            return
        if not BOARD_RECT.collidepoint(self.pointer_pos):
            return

        state = self.state
        assert state is not None
        current = state["current_player"]

        if self.mode == MODE_WALL:
            anchor = screen_to_wall_anchor(*self.pointer_pos)
            if anchor is None:
                return
            row, col = anchor
            self._hovered_wall = (int(row), int(col))
            action = self.hovered_wall_action
            assert action is not None
            self._hovered_wall_valid = bool(
                validate_action(state, current, action)
            )
        else:
            cell = screen_to_cell(*self.pointer_pos)
            if cell is None:
                return
            if cell in self.legal_destinations():
                self._hovered_destination = (int(cell[0]), int(cell[1]))

    def _handle_left_click(self) -> None:
        if not self.is_board_input_enabled():
            return
        state = self.state
        assert state is not None
        current = state["current_player"]
        assert self.pointer_pos is not None

        if self.mode == MODE_WALL:
            anchor = screen_to_wall_anchor(*self.pointer_pos)
            if anchor is None:
                self._reject("Click a groove intersection to place a wall")
                return
            row, col = anchor
            action = {
                "type": "wall",
                "row": int(row),
                "col": int(col),
                "orientation": self.wall_orientation,
            }
            if validate_action(state, current, action):
                self._submit(action)
            else:
                self._reject(
                    "Invalid wall placement (blocked, overlapping, or no walls left)"
                )
            return

        cell = screen_to_cell(*self.pointer_pos)
        if cell is None:
            self._reject("Click a highlighted tile to move your pawn")
            return
        if cell in self.legal_destinations():
            self._submit(
                {"type": "move", "destination": (int(cell[0]), int(cell[1]))}
            )
        else:
            self._reject("Illegal move — choose a highlighted destination")

    # ------------------------------------------------------------------
    # Controller submission and feedback
    # ------------------------------------------------------------------

    def _reject(self, message: str) -> None:
        self.feedback = ActionFeedback(kind="rejected", message=message)

    def _submit(self, action: dict) -> bool:
        """Send a validated request to the controller; never touch state."""
        action_copy = dict(action)
        self.clear_previews()

        if self.on_action is None:
            self.feedback = ActionFeedback(
                kind="rejected",
                message="No controller is connected to apply actions",
                action=action_copy,
            )
            return False

        result = self.on_action(dict(action_copy))
        if result is False:
            self.feedback = ActionFeedback(
                kind="rejected",
                message="Action rejected by the controller",
                action=action_copy,
            )
            return False

        self.feedback = ActionFeedback(
            kind="accepted",
            message=self._accepted_message(action_copy),
            action=action_copy,
        )
        return True

    def notify_action_result(
        self, accepted: bool, message: str | None = None, action: dict | None = None
    ) -> None:
        """Allow an asynchronous controller to report the final outcome."""
        if accepted:
            self.clear_previews()
            self.feedback = ActionFeedback(
                kind="accepted",
                message=message or "Action accepted",
                action=dict(action) if action is not None else None,
            )
        else:
            self.feedback = ActionFeedback(
                kind="rejected",
                message=message or "Action rejected — illegal move or wall placement",
                action=dict(action) if action is not None else None,
            )

    @staticmethod
    def _accepted_message(action: dict) -> str:
        if action.get("type") == "wall":
            return "Wall accepted — " + _wall_notation(
                action["row"], action["col"], action["orientation"]
            )
        row, col = action["destination"]
        return "Move accepted — " + _cell_notation(int(row), int(col))

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------

    def draw(self, surface: pygame.Surface) -> None:
        """Render the hint overlay, previews, and action feedback."""
        if self.sm.state != AppState.GAMEPLAY:
            return
        state = self.state
        if not isinstance(state, dict):
            return

        if state.get("status") == "active" and self.is_board_input_enabled():
            path = self.hint_path()
            if path:
                current = state["current_player"]
                color = (
                    PALETTE.primary_accent
                    if current == "Red"
                    else PALETTE.secondary_accent
                )
                draw_path_hint(surface, path, color)

            if self.mode == MODE_WALL:
                self._draw_ghost_wall(surface)
            else:
                self._draw_pawn_hover(surface)

        self._draw_mode_badge(surface)
        self._draw_feedback(surface)

    def _draw_pawn_hover(self, surface: pygame.Surface) -> None:
        cell = self._hovered_destination
        if cell is None:
            return
        x, y, w, h = cell_to_rect(*cell)
        overlay = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(
            overlay, (*PALETTE.success_accent, 95), (0, 0, w, h), border_radius=10
        )
        pygame.draw.rect(
            overlay,
            (*PALETTE.success_accent, 255),
            (1, 1, w - 2, h - 2),
            width=3,
            border_radius=10,
        )
        # Target dot marker.
        cx, cy = w // 2, h // 2
        pygame.draw.circle(overlay, (255, 255, 255, 235), (cx, cy), 7)
        pygame.draw.circle(overlay, (*PALETTE.success_accent, 255), (cx, cy), 4)
        surface.blit(overlay, (x, y))

    def _draw_ghost_wall(self, surface: pygame.Surface) -> None:
        anchor = self._hovered_wall
        if anchor is None:
            return
        row, col = anchor
        orientation_char = "H" if self.wall_orientation == HORIZONTAL else "V"
        x, y, w, h = wall_to_rect(row, col, orientation_char)
        valid = bool(self._hovered_wall_valid)
        color = PALETTE.success_accent if valid else PALETTE.primary_accent

        # Slightly inflated translucent slab so the thin groove stays legible.
        ghost = pygame.Surface((w + 4, h + 4), pygame.SRCALPHA)
        radius = max(3, min(w + 4, h + 4) // 2)
        pygame.draw.rect(
            ghost, (*color, 150), (0, 0, w + 4, h + 4), border_radius=radius
        )
        pygame.draw.rect(
            ghost, (*color, 255), (0, 0, w + 4, h + 4), width=2, border_radius=radius
        )
        if not valid:
            cx, cy = (w + 4) // 2, (h + 4) // 2
            d = 4
            pygame.draw.line(
                ghost, (255, 255, 255, 255), (cx - d, cy - d), (cx + d, cy + d), 2
            )
            pygame.draw.line(
                ghost, (255, 255, 255, 255), (cx + d, cy - d), (cx - d, cy + d), 2
            )
        surface.blit(ghost, (x - 2, y - 2))

    def _draw_mode_badge(self, surface: pygame.Surface) -> None:
        if self.fonts is not None:
            font = self.fonts.caption
        else:
            font = self._get_fallback_font()

        if self.mode == MODE_WALL:
            orient = "H" if self.wall_orientation == HORIZONTAL else "V"
            text = (
                f"WALL MODE [{orient}]  ·  click a groove  ·  [R]/[Space]/right-click rotate"
                "  ·  [W] move mode"
            )
            color = PALETTE.gold_accent
        else:
            text = "MOVE MODE  ·  click a highlighted tile  ·  [W] walls  ·  [H] hints"
            color = PALETTE.text_secondary

        surf = font.render(text, True, color)
        pad_x = 14
        h = 26
        w = int(surf.get_width()) + pad_x * 2
        x = BOARD_ORIGIN_X + (BOARD_CANVAS_SIZE - w) // 2
        y = BOARD_ORIGIN_Y + BOARD_CANVAS_SIZE + 10

        pill = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(pill, (*PALETTE.card_bg, 230), (0, 0, w, h), border_radius=h // 2)
        pygame.draw.rect(pill, (*PALETTE.panel_border, 255), (0, 0, w, h), width=1, border_radius=h // 2)
        surface.blit(pill, (x, y))
        surface.blit(
            surf,
            (x + pad_x, y + (h - surf.get_height()) // 2),
        )

    def _draw_feedback(self, surface: pygame.Surface) -> None:
        feedback = self.feedback
        if feedback is None:
            return
        font = self.fonts.body_bold if self.fonts is not None else self._get_fallback_font()
        text = font.render(feedback.message, True, PALETTE.text_primary)
        if feedback.kind == "accepted":
            color = PALETTE.success_accent
        elif feedback.kind == "rejected":
            color = PALETTE.primary_accent
        else:
            color = PALETTE.gold_accent

        pad_x = 16
        h = 30
        w = max(120, text.get_width() + pad_x * 2 + 6)
        x = BOARD_ORIGIN_X + (BOARD_CANVAS_SIZE - w) // 2
        y = BOARD_ORIGIN_Y + BOARD_CANVAS_SIZE + 46

        pill = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(pill, (*PALETTE.card_bg, 245), (0, 0, w, h), border_radius=9)
        pygame.draw.rect(pill, (*color, 210), (0, 0, w, h), width=1, border_radius=9)
        pygame.draw.rect(pill, color, (0, 6, 4, h - 12), border_radius=2)
        surface.blit(pill, (x, y))
        surface.blit(
            text,
            (x + 3 + (w - 3 - text.get_width()) // 2, y + (h - text.get_height()) // 2),
        )

    def _get_fallback_font(self) -> pygame.font.Font:
        if self._fallback_font is None:
            if not pygame.font.get_init():
                pygame.font.init()
            self._fallback_font = pygame.font.SysFont(
                ["segoeui", "arial"], 13, bold=True
            )
        return self._fallback_font


__all__ = [
    "ActionFeedback",
    "BOARD_RECT",
    "GameplayInputAdapter",
    "HORIZONTAL",
    "MODE_MOVE",
    "MODE_WALL",
    "VERTICAL",
    "to_board_snapshot",
]

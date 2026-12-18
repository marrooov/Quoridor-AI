"""Gameplay HUD and sidebar components for Quoridor AI.

Renders strictly within ``pygame.Rect(SIDEBAR_X, 0, SIDEBAR_W, WINDOW_HEIGHT)``
and never overlaps the board area.  All interactions are callback-driven so
SCRUM-25 can plug in ``GameController`` without touching game rules.
"""

from dataclasses import dataclass, field
import math
import os
import time

import pygame

from interface.display import design_mouse_pos
from interface.screen_state import DifficultyProfile, MatchConfig
from interface.themes import SIDEBAR_PAD, SIDEBAR_W, SIDEBAR_X, WINDOW_HEIGHT
from interface.ui_widgets import PALETTE, MenuFonts

COLUMN_LETTERS = "abcdefghi"

# Sidebar layout constants (all inside SIDEBAR_X .. SIDEBAR_X + SIDEBAR_W).
_SIDEBAR_INNER_X = SIDEBAR_X + SIDEBAR_PAD
_SIDEBAR_INNER_W = SIDEBAR_W - 2 * SIDEBAR_PAD

_BANNER_H = 56
_META_H = 36
_WALL_CARD_H = 114
_THINKING_H = 30
_HISTORY_H = 300
_ACTION_BAR_H = 128
_GAP = 14


def _cell_notation(row: int, col: int) -> str:
    """Return algebraic notation for a cell, e.g. (7, 4) -> 'e7'."""
    return f"{COLUMN_LETTERS[col]}{row}"


def _wall_notation(row: int, col: int, orientation: str) -> str:
    """Return notation for a wall placement, e.g. H(5,3) or V(2,4)."""
    return f"{orientation.upper()}({row},{col})"


@dataclass
class MoveLogEntry:
    """A single confirmed move recorded in the move history."""

    move_number: int
    player: str  # "Red" or "Blue"
    action_type: str  # "move" | "wall"
    details: str  # human-readable notation string
    raw: dict  # original action dict for reference


class MoveHistoryFormatter:
    """Formats move/actions into clean algebraic/grid notation strings."""

    @staticmethod
    def format_action(player: str, action: dict) -> str:
        """Return a display string for a confirmed action."""
        action_type = action.get("type", "move")
        if action_type == "wall":
            row = action.get("row", 0)
            col = action.get("col", 0)
            orientation = action.get("orientation", "H")
            return f"{player} {_wall_notation(row, col, orientation)}"
        dest = action.get("destination", (0, 0))
        row, col = int(dest[0]), int(dest[1])
        return f"{player} → {_cell_notation(row, col)}"

    @staticmethod
    def header_line(move_number: int, player: str, action_str: str) -> str:
        """Return a numbered history line, e.g. ``'1. Red → e7'``."""
        return f"{move_number}. {action_str}"


class MoveHistoryBuffer:
    """Bounded, scrollable history of confirmed moves.

    Only accepted actions are recorded — rejected moves/walls never appear.
    """

    def __init__(self, max_visible: int = 12) -> None:
        self._entries: list[MoveLogEntry] = []
        self._max_visible = max_visible
        self._scroll_offset = 0  # 0 = showing latest entries

    def add_entry(self, player: str, action: dict) -> None:
        """Record a confirmed move/wall.  Caller is responsible for filtering
        rejections before calling this."""
        action_type = action.get("type", "move")
        details = MoveHistoryFormatter.format_action(player, action)
        entry = MoveLogEntry(
            move_number=len(self._entries) + 1,
            player=player,
            action_type=action_type,
            details=details,
            raw=action,
        )
        self._entries.append(entry)
        # Auto-scroll to latest.
        self._scroll_offset = 0

    def clear(self) -> None:
        self._entries.clear()
        self._scroll_offset = 0

    def scroll(self, delta: int) -> None:
        """Adjust scroll offset.  Positive = scroll down (toward older)."""
        max_offset = max(0, len(self._entries) - self._max_visible)
        self._scroll_offset = min(max_offset, max(0, self._scroll_offset + delta))

    def visible_entries(self) -> list[MoveLogEntry]:
        """Return the entries currently visible, newest first."""
        if not self._entries:
            return []
        start = max(0, len(self._entries) - self._max_visible - self._scroll_offset)
        end = len(self._entries) - self._scroll_offset
        return list(reversed(self._entries[start:end]))

    @property
    def can_scroll_up(self) -> bool:
        return self._scroll_offset > 0

    @property
    def can_scroll_down(self) -> bool:
        return self._scroll_offset < max(0, len(self._entries) - self._max_visible)


def _extract_player_info(state: dict, player_key: str) -> tuple[tuple[int, int] | None, int]:
    """Extract (position, walls_remaining) for a player from either state format.

    Supports both the ``game_state.py`` ``players`` dict format and the
    simplified ``p1_pos`` / ``p2_pos`` snapshot format used by board_view.
    """
    # Modern format: state["players"]["Red"]["position"]
    players = state.get("players")
    if isinstance(players, dict) and player_key in players:
        pinfo = players[player_key]
        pos = pinfo.get("position")
        walls = pinfo.get("walls_remaining", 0)
        if isinstance(pos, (list, tuple)):
            return (int(pos[0]), int(pos[1])), int(walls)
        return None, int(walls)

    # Legacy snapshot format: state["p1_pos"] / state["p2_pos"]
    pos_key = "p1_pos" if player_key == "Red" else "p2_pos"
    walls_key = "p1_walls" if player_key == "Red" else "p2_walls"
    pos = state.get(pos_key)
    walls = state.get(walls_key, 0)
    if isinstance(pos, (list, tuple)):
        return (int(pos[0]), int(pos[1])), int(walls)
    return None, int(walls)


def _extract_current_player(state: dict) -> str | None:
    if state.get("current_player") in ("Red", "Blue"):
        return state["current_player"]
    if state.get("current_turn") in ("Red", "Blue"):
        return state["current_turn"]
    return None


def _extract_walls_count(state: dict) -> int:
    """Return total walls placed on the board (any orientation)."""
    walls = state.get("walls")
    if isinstance(walls, dict):
        return len(walls.get("horizontal", [])) + len(walls.get("vertical", []))
    if isinstance(walls, (list, tuple)):
        return len(walls)
    return 0


class GameplayHUD:
    """Gameplay heads-up display rendered in the right-hand sidebar.

    All geometry stays inside ``pygame.Rect(SIDEBAR_X, 0, SIDEBAR_W,
    WINDOW_HEIGHT)``.  Every user action invokes a caller-supplied callback —
    the HUD never mutates game rules or AI logic.
    """

    def __init__(
        self,
        fonts: MenuFonts,
        *,
        on_pause=None,
        on_toggle_hint=None,
        on_rotate_wall=None,
        on_undo=None,
        on_restart_match=None,
        on_notice=None,
    ) -> None:
        self.fonts = fonts
        self.rect = pygame.Rect(SIDEBAR_X, 0, SIDEBAR_W, WINDOW_HEIGHT)

        # Callbacks (plugged in by SCRUM-25).
        self.on_pause = on_pause
        self.on_toggle_hint = on_toggle_hint
        self.on_rotate_wall = on_rotate_wall
        self.on_undo = on_undo
        self.on_restart_match = on_restart_match
        self.on_notice = on_notice

        # Runtime state.
        self.match_config: MatchConfig | None = None
        self.state: dict | None = None
        self.ai_thinking = False

        # History buffer.
        self.history = MoveHistoryBuffer(max_visible=12)

        # Focus tracking for keyboard navigation of the action bar.
        self._action_bar_focus = 0
        self._pressed_action_idx: int | None = None
        self._pressed_until = 0.0

        # Thinking animation phase.
        self._think_phase = 0.0

    # ------------------------------------------------------------------
    # State updates (called by SCRUM-25 / controller)
    # ------------------------------------------------------------------

    def set_match_config(self, config: MatchConfig | None) -> None:
        self.match_config = config

    def set_state(self, state: dict | None) -> None:
        self.state = state

    def set_ai_thinking(self, thinking: bool) -> None:
        self.ai_thinking = thinking

    def record_move(self, player: str, action: dict) -> None:
        """Record a confirmed move in the history buffer."""
        self.history.add_entry(player, action)

    def clear_history(self) -> None:
        self.history.clear()

    # ------------------------------------------------------------------
    # Event handling (mouse + keyboard)
    # ------------------------------------------------------------------

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Return True if the event was consumed by the HUD."""
        if event.type == pygame.KEYDOWN:
            return self._handle_keydown(event)

        if event.type == pygame.MOUSEWHEEL:
            if self._history_rect().collidepoint(design_mouse_pos()):
                self.history.scroll(event.y)  # wheel up = scroll toward older history
                return True
            return False

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            # Use the event's click position, not the current mouse position,
            # so headless tests (and real clicks) both work correctly.
            if self.rect.collidepoint(event.pos):
                return self._handle_mouse_click(event.pos)
            return False

        return False

    def _handle_keydown(self, event: pygame.event.Event) -> bool:
        if event.key == pygame.K_r and self.on_rotate_wall:
            self.on_rotate_wall()
            return True
        if event.key == pygame.K_h and self.on_toggle_hint:
            self.on_toggle_hint()
            return True
        if event.key == pygame.K_u and self.on_undo:
            self.on_undo()
            return True
        if event.key == pygame.K_ESCAPE and self.on_pause:
            self.on_pause()
            return True
        if event.key == pygame.K_UP:
            self._action_bar_focus = max(0, self._action_bar_focus - 1)
            return True
        if event.key == pygame.K_DOWN:
            self._action_bar_focus = min(3, self._action_bar_focus + 1)
            return True
        if event.key == pygame.K_RETURN:
            self._invoke_action(self._action_bar_focus)
            return True
        return False

    def _handle_mouse_click(self, pos: tuple[int, int]) -> bool:
        # Quick action bar buttons.
        buttons = self._action_bar_buttons()
        for idx, (_aid, _label, btn_rect, _cb) in enumerate(buttons):
            if btn_rect.collidepoint(pos):
                self._action_bar_focus = idx
                self._pressed_action_idx = idx
                self._pressed_until = time.monotonic() + 0.14
                self._invoke_action(idx)
                return True
        return False

    def _invoke_action(self, idx: int) -> None:
        mapping = {
            0: ("Rotate wall", "on_rotate_wall", self.on_rotate_wall),
            1: ("Shortest-path hints", "on_toggle_hint", self.on_toggle_hint),
            2: ("Undo", "on_undo", self.on_undo),
            3: ("Pause", "on_pause", self.on_pause),
        }
        label, _attr, cb = mapping.get(idx, (None, None, None))
        if cb:
            cb()
        elif self.on_notice is not None:
            try:
                self.on_notice(f"{label} is not available in this match")
            except Exception:
                pass

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------

    def draw(self, surface: pygame.Surface) -> None:
        """Render the entire HUD into the sidebar region."""
        cx = SIDEBAR_X + SIDEBAR_W // 2
        y = SIDEBAR_PAD

        # 1. Active turn banner.
        banner_rect = pygame.Rect(_SIDEBAR_INNER_X, y, _SIDEBAR_INNER_W, _BANNER_H)
        self._draw_turn_banner(surface, banner_rect)
        y += _BANNER_H + _GAP

        # 2. Match metadata pill.
        meta_rect = pygame.Rect(_SIDEBAR_INNER_X, y, _SIDEBAR_INNER_W, _META_H)
        self._draw_match_meta(surface, meta_rect)
        y += _META_H + _GAP

        # 3. Wall counters (Red + Blue cards).
        wall_rect = pygame.Rect(_SIDEBAR_INNER_X, y, _SIDEBAR_INNER_W, _WALL_CARD_H)
        self._draw_wall_counters(surface, wall_rect)
        y += _WALL_CARD_H + _GAP

        # 4. AI thinking indicator.
        think_rect = pygame.Rect(_SIDEBAR_INNER_X, y, _SIDEBAR_INNER_W, _THINKING_H)
        self._draw_thinking_indicator(surface, think_rect)
        y += _THINKING_H + _GAP

        # 5. Scrollable move history.
        history_rect = pygame.Rect(_SIDEBAR_INNER_X, y, _SIDEBAR_INNER_W, _HISTORY_H)
        self._draw_move_history(surface, history_rect)
        y += _HISTORY_H + _GAP

        # 6. Quick action bar.
        action_rect = pygame.Rect(_SIDEBAR_INNER_X, y, _SIDEBAR_INNER_W, _ACTION_BAR_H)
        self._draw_action_bar(surface, action_rect)

    # -- individual component renderers --------------------------------

    def _draw_turn_banner(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        current = _extract_current_player(self.state) if self.state else None
        status = self.state.get("status") if self.state else "active"
        winner = self.state.get("winner") if self.state else None

        if status == "finished" or winner is not None:
            accent = PALETTE.gold_accent
            text = "MATCH OVER"
            sub = f"{winner} wins!" if winner else "Game over"
        elif current == "Red":
            accent = PALETTE.primary_accent
            text = "RED TO MOVE"
            sub = "Player 1"
        elif current == "Blue":
            accent = PALETTE.secondary_accent
            text = "BLUE TO MOVE"
            sub = "Player 2"
        else:
            accent = PALETTE.text_muted
            text = "WAITING"
            sub = "Waiting for players"

        # Flat card with an accent stripe: calmer than a solid color block.
        pygame.draw.rect(surface, PALETTE.card_bg, rect, border_radius=10)
        pygame.draw.rect(surface, PALETTE.panel_border, rect, width=1, border_radius=10)
        stripe = pygame.Rect(rect.x + 1, rect.y + 10, 4, rect.h - 20)
        pygame.draw.rect(surface, accent, stripe, border_radius=2)

        t_surf = self.fonts.heading.render(text, True, accent)
        s_surf = self.fonts.caption.render(sub, True, PALETTE.text_secondary)
        surface.blit(t_surf, (rect.x + 18, rect.y + 10))
        surface.blit(s_surf, (rect.x + 18, rect.y + 34))

        # Side-to-move dot on the right.
        pygame.draw.circle(surface, accent, (rect.right - 20, rect.centery), 5)

    def _draw_match_meta(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        mode = "Human vs Human"
        difficulty = "—"
        if self.match_config:
            mode_map = {
                "human_vs_human": "Human vs Human",
                "human_vs_ai": "Human vs AI",
                "ai_vs_ai": "AI vs AI",
            }
            mode = mode_map.get(self.match_config.mode, "Human vs AI")
            if self.match_config.difficulty is not None:
                difficulty = self.match_config.difficulty.label

        pygame.draw.rect(surface, PALETTE.card_bg, rect, border_radius=8)
        pygame.draw.rect(surface, PALETTE.panel_border, rect, width=1, border_radius=8)

        m_surf = self.fonts.caption.render(mode, True, PALETTE.text_primary)
        d_surf = self.fonts.caption.render(f"AI · {difficulty}", True, PALETTE.text_muted)
        surface.blit(m_surf, (rect.x + 14, rect.centery - m_surf.get_height() // 2))
        surface.blit(
            d_surf,
            (rect.right - d_surf.get_width() - 14, rect.centery - d_surf.get_height() // 2),
        )

    def _draw_wall_counters(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        red_walls = 10
        blue_walls = 10
        if self.state:
            _, red_walls = _extract_player_info(self.state, "Red")
            _, blue_walls = _extract_player_info(self.state, "Blue")

        card_w = (_SIDEBAR_INNER_W - 10) // 2
        red_rect = pygame.Rect(rect.x, rect.y, card_w, rect.h)
        blue_rect = pygame.Rect(rect.x + card_w + 10, rect.y, card_w, rect.h)

        self._draw_player_wall_card(surface, red_rect, "RED", red_walls, PALETTE.primary_accent)
        self._draw_player_wall_card(surface, blue_rect, "BLUE", blue_walls, PALETTE.secondary_accent)

    def _wall_pip_rects(self, rect: pygame.Rect, count: int = 10) -> list[pygame.Rect]:
        """Return evenly spaced pip rects that stay within ``rect``."""
        padding = 12
        pip_gap = 4
        available = max(1, rect.w - 2 * padding)
        pip_w = max(4, (available - (count - 1) * pip_gap) // count)
        total_w = count * pip_w + (count - 1) * pip_gap
        # Center the row inside the card's inner padding.
        start_x = rect.x + padding + max(0, (available - total_w) // 2)
        start_y = rect.bottom - 24
        pip_h = 6
        return [
            pygame.Rect(start_x + i * (pip_w + pip_gap), start_y, pip_w, pip_h)
            for i in range(count)
        ]

    def _draw_player_wall_card(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        label: str,
        walls_remaining: int,
        accent: tuple[int, int, int],
    ) -> None:
        pygame.draw.rect(surface, PALETTE.card_bg, rect, border_radius=8)
        pygame.draw.rect(surface, PALETTE.panel_border, rect, width=1, border_radius=8)

        # Colored dot + small caps label.
        pygame.draw.circle(surface, accent, (rect.x + 16, rect.y + 19), 4)
        l_surf = self.fonts.caption.render(label, True, PALETTE.text_secondary)
        surface.blit(l_surf, (rect.x + 26, rect.y + 11))

        # Numeric count with a quiet unit label.
        n_surf = self.fonts.heading.render(str(walls_remaining), True, accent)
        surface.blit(n_surf, (rect.x + 12, rect.y + 36))
        unit = self.fonts.caption.render("left", True, PALETTE.text_muted)
        surface.blit(unit, (rect.x + 16 + n_surf.get_width(), rect.y + 43))

        # Wall pips row along the bottom of the card.
        for i, pip_rect in enumerate(self._wall_pip_rects(rect)):
            filled = i < walls_remaining
            pip_color = accent if filled else (52, 60, 76)
            pygame.draw.rect(surface, pip_color, pip_rect, border_radius=3)

    def _draw_thinking_indicator(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        if not self.ai_thinking:
            return

        self._think_phase = (self._think_phase + 0.12) % math.tau
        badge_w, badge_h = 138, 26
        badge_rect = pygame.Rect(
            rect.x + (rect.w - badge_w) // 2,
            rect.y + (rect.h - badge_h) // 2,
            badge_w,
            badge_h,
        )
        pygame.draw.rect(surface, PALETTE.card_bg, badge_rect, border_radius=13)
        pygame.draw.rect(surface, PALETTE.panel_border, badge_rect, width=1, border_radius=13)

        # Three pulsing dots.
        for i in range(3):
            wave = 0.5 + 0.5 * math.sin(self._think_phase - i * 0.9)
            alpha = int(110 + 145 * wave)
            dot_x = badge_rect.x + 16 + i * 10
            dot_surf = pygame.Surface((8, 8), pygame.SRCALPHA)
            pygame.draw.circle(dot_surf, (*PALETTE.gold_accent, alpha), (4, 4), 3)
            surface.blit(dot_surf, (dot_x, badge_rect.centery - 4))

        t_surf = self.fonts.caption.render("AI thinking", True, PALETTE.text_secondary)
        surface.blit(
            t_surf,
            (
                badge_rect.x + 48,
                badge_rect.centery - t_surf.get_height() // 2,
            ),
        )

    def _draw_move_history(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        pygame.draw.rect(surface, PALETTE.card_bg, rect, border_radius=8)
        pygame.draw.rect(surface, PALETTE.panel_border, rect, width=1, border_radius=8)

        # Header.
        h_surf = self.fonts.caption.render("MOVE HISTORY", True, PALETTE.text_muted)
        surface.blit(h_surf, (rect.x + 14, rect.y + 10))
        pygame.draw.line(
            surface,
            PALETTE.panel_border,
            (rect.x + 12, rect.y + 32),
            (rect.right - 12, rect.y + 32),
            1,
        )

        # Clipping region for entries.
        entry_area = pygame.Rect(rect.x + 8, rect.y + 38, rect.w - 16, rect.h - 48)
        clip = surface.get_clip()
        surface.set_clip(entry_area)

        entries = self.history.visible_entries()
        entry_h = 20
        start_y = entry_area.y
        for idx, entry in enumerate(reversed(entries)):
            entry_y = start_y + (len(entries) - 1 - idx) * entry_h
            if entry_y < entry_area.y or entry_y > entry_area.bottom - entry_h:
                continue

            # Subtle alternating row band for readability.
            if idx % 2 == 0:
                band = pygame.Rect(entry_area.x, entry_y, entry_area.w, entry_h)
                pygame.draw.rect(surface, (33, 40, 54), band, border_radius=4)

            dot_color = PALETTE.primary_accent if entry.player == "Red" else PALETTE.secondary_accent
            pygame.draw.circle(surface, dot_color, (entry_area.x + 10, entry_y + entry_h // 2), 3)

            text = MoveHistoryFormatter.header_line(entry.move_number, entry.player, entry.details)
            t_surf = self.fonts.caption.render(text, True, PALETTE.text_secondary)
            surface.blit(t_surf, (entry_area.x + 20, entry_y + 2))

        surface.set_clip(clip)

        if not entries:
            empty = self.fonts.caption.render("No moves yet", True, PALETTE.text_muted)
            surface.blit(
                empty,
                (entry_area.centerx - empty.get_width() // 2, entry_area.y + 14),
            )

        # Scroll indicators.
        if self.history.can_scroll_up:
            up = self.fonts.caption.render("▲", True, PALETTE.text_muted)
            surface.blit(up, (rect.right - up.get_width() - 12, rect.y + 12))
        if self.history.can_scroll_down:
            dn = self.fonts.caption.render("▼", True, PALETTE.text_muted)
            surface.blit(dn, (rect.right - dn.get_width() - 12, rect.bottom - 20))

    def _history_rect(self) -> pygame.Rect:
        y = SIDEBAR_PAD + _BANNER_H + _GAP + _META_H + _GAP + _WALL_CARD_H + _GAP + _THINKING_H + _GAP
        return pygame.Rect(_SIDEBAR_INNER_X, y, _SIDEBAR_INNER_W, _HISTORY_H)

    def _action_bar_buttons(self) -> list:
        w, h = 85, 40
        gap = 8
        y0 = (
            SIDEBAR_PAD
            + _BANNER_H + _GAP
            + _META_H + _GAP
            + _WALL_CARD_H + _GAP
            + _THINKING_H + _GAP
            + _HISTORY_H + _GAP
        )
        # Fit the four buttons exactly within the sidebar's inner width.
        total_w = 4 * w + 3 * gap
        x0 = _SIDEBAR_INNER_X + (_SIDEBAR_INNER_W - total_w) // 2
        labels = [
            ("rotate", "Rotate [R]", self.on_rotate_wall),
            ("hint", "Hint [H]", self.on_toggle_hint),
            ("undo", "Undo [U]", self.on_undo),
            ("pause", "Pause [ESC]", self.on_pause),
        ]
        buttons = []
        for idx, (aid, label, cb) in enumerate(labels):
            rect = pygame.Rect(x0 + idx * (w + gap), y0, w, h)
            buttons.append((aid, label, rect, cb))
        return buttons

    def _draw_action_bar(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        # Section label.
        l_surf = self.fonts.caption.render("ACTIONS", True, PALETTE.text_muted)
        surface.blit(l_surf, (rect.x + 2, rect.y + 6))

        buttons = self._action_bar_buttons()
        for idx, (aid, label, btn_rect, cb) in enumerate(buttons):
            disabled = cb is None
            focused = (self._action_bar_focus == idx) and not disabled
            hovered = btn_rect.collidepoint(design_mouse_pos()) and not disabled
            pressed = (
                self._pressed_action_idx == idx
                and time.monotonic() < self._pressed_until
                and not disabled
            )
            active = focused or hovered or pressed

            if disabled:
                bg = (30, 35, 45)
                border = (52, 60, 74)
                text_color = PALETTE.text_muted
            else:
                bg = (33, 40, 53) if pressed else (PALETTE.card_hover if active else PALETTE.card_bg)
                if focused or pressed:
                    border = PALETTE.gold_accent
                elif hovered:
                    border = PALETTE.panel_highlight
                else:
                    border = PALETTE.panel_border
                text_color = PALETTE.text_primary

            if focused:
                glow_rect = btn_rect.inflate(6, 6)
                glow = pygame.Surface((glow_rect.width, glow_rect.height), pygame.SRCALPHA)
                pygame.draw.rect(glow, (*PALETTE.gold_accent, 55), (0, 0, glow_rect.width, glow_rect.height), border_radius=11)
                surface.blit(glow, glow_rect.topleft)

            draw_rect = btn_rect.move(0, 1) if pressed else btn_rect
            pygame.draw.rect(surface, bg, draw_rect, border_radius=8)
            pygame.draw.rect(surface, border, draw_rect, width=2 if active else 1, border_radius=8)

            t_surf = self.fonts.keycap.render(label, True, text_color)
            surface.blit(
                t_surf,
                (
                    draw_rect.centerx - t_surf.get_width() // 2,
                    draw_rect.centery - t_surf.get_height() // 2,
                ),
            )

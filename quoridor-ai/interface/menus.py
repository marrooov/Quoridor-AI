"""Branded Pygame screens, modals, and overlays driven by ScreenStateMachine."""

import math
import random
import copy
from typing import Callable
import pygame
from interface.board_view import BoardView, apply_window_branding, draw_path_hint
from interface.gameplay_input import GameplayInputAdapter, to_board_snapshot
from interface.hud_sidebar import GameplayHUD, _extract_player_info, _extract_walls_count
from interface.screen_state import (
    AppState,
    DifficultyProfile,
    MatchConfig,
    ScreenStateMachine,
)
from interface.themes import WINDOW_HEIGHT, WINDOW_WIDTH
from interface.ui_widgets import (
    PALETTE,
    MenuButton,
    MenuFonts,
    ToggleRow,
    draw_glass_panel,
    draw_keycap,
)

# SCRUM-26 difficulty profiles (authoritative source for Easy/Medium/Hard).
# ScreenStateMachine.auto-discovers ai.difficulty.DIFFICULTY_PROFILES when no
# explicit list is passed; here we import directly so the preview matches
# production behavior exactly.
try:
    from ai.difficulty import DIFFICULTY_PROFILES as _SCRUM26_PROFILES

    _PREVIEW_PROFILES = [
        DifficultyProfile(
            key=key,
            label=cfg["label"],
            description=cfg.get("description", ""),
            config=cfg,
        )
        for key, cfg in _SCRUM26_PROFILES.items()
    ]
except ImportError:
    _PREVIEW_PROFILES = []


class _AmbientBoardBackdrop:
    """Renders a live, atmospheric Quoridor board preview behind menu screens."""

    def __init__(self) -> None:
        self.board_view = BoardView("tabletop")
        self.demo_states = [
            {
                "p1_pos": (7, 4),
                "p2_pos": (1, 4),
                "walls": [(5, 3, "H"), (2, 4, "V")],
                "hint": [(7, 4), (6, 4), (6, 5), (5, 5), (4, 5)],
            },
            {
                "p1_pos": (6, 5),
                "p2_pos": (2, 4),
                "walls": [(5, 3, "H"), (2, 4, "V"), (4, 4, "H")],
                "hint": [(6, 5), (6, 6), (5, 6), (4, 6), (3, 6)],
            },
            {
                "p1_pos": (5, 6),
                "p2_pos": (3, 3),
                "walls": [(5, 3, "H"), (2, 4, "V"), (4, 4, "H"), (3, 5, "V")],
                "hint": [(5, 6), (4, 6), (3, 6), (2, 6), (1, 6)],
            },
        ]
        self.phase = 0.0
        self.motes = [
            [
                random.uniform(0, WINDOW_WIDTH),
                random.uniform(0, WINDOW_HEIGHT),
                random.uniform(-12, 12),
                random.uniform(-18, -6),
                random.uniform(1.5, 3.5),
            ]
            for _ in range(28)
        ]

    def update(self, dt: float) -> None:
        self.phase += dt * 0.35
        for m in self.motes:
            m[0] += m[2] * dt
            m[1] += m[3] * dt
            if m[1] < -10:
                m[1] = WINDOW_HEIGHT + 10
                m[0] = random.uniform(0, WINDOW_WIDTH)

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(PALETTE.bg_base)
        idx = int(self.phase) % len(self.demo_states)
        snap = self.demo_states[idx]

        # Render board slightly offset left and dim it with an atmospheric scrim
        self.board_view.draw(surface, snap)
        draw_path_hint(surface, snap["hint"], PALETTE.primary_accent)

        scrim = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        scrim.fill((12, 15, 22, 195))
        surface.blit(scrim, (0, 0))

        # Subtle floating ambient dust particles
        for mx, my, _, _, radius in self.motes:
            ps = pygame.Surface((int(radius * 2 + 2), int(radius * 2 + 2)), pygame.SRCALPHA)
            pygame.draw.circle(ps, (235, 195, 145, 55), (int(radius + 1), int(radius + 1)), int(radius))
            surface.blit(ps, (int(mx), int(my)))


class MenuNavigator:
    """
    Manages input handling, keyboard focus, and rendering for all menu screens
    and gameplay overlays (Pause / Game Over) via `ScreenStateMachine`.
    """

    def __init__(
        self,
        state_machine: ScreenStateMachine,
        on_start_match: Callable[[MatchConfig], None] | None = None,
        on_restart_match: Callable[[MatchConfig], None] | None = None,
    ) -> None:
        self.sm = state_machine
        self.on_start_match = on_start_match
        self.on_restart_match = on_restart_match
        self.fonts = MenuFonts()
        self.backdrop = _AmbientBoardBackdrop()

        self._focus_idx: int = 0
        self._last_state: AppState = self.sm.state
        self.winner_label: str = "PLAYER 1 (RED) WINS!"
        self.winner_accent: tuple[int, int, int] = PALETTE.primary_accent
        self._last_game_state: dict | None = None

    def set_last_game_state(self, state: dict | None) -> None:
        """Store the final game state for the Game Over winner summary."""
        self._last_game_state = state

    def set_winner(self, label: str, is_p1_red: bool = True) -> None:
        """Configure the Game Over banner text and accent color before triggering GAME_OVER."""
        self.winner_label = label
        self.winner_accent = PALETTE.primary_accent if is_p1_red else PALETTE.secondary_accent

    def update(self, dt: float) -> None:
        if self.sm.state != self._last_state:
            self._focus_idx = 0
            self._last_state = self.sm.state
        if self.sm.state not in (AppState.GAMEPLAY, AppState.PAUSE_OVERLAY, AppState.GAME_OVER):
            self.backdrop.update(dt)

    # --- Widget Builders per Active State ---

    def _build_start_buttons(self) -> list[MenuButton]:
        cx = WINDOW_WIDTH // 2
        w, h = 360, 58
        x = cx - w // 2
        y0 = 330
        gap = 72
        return [
            MenuButton(
                "play",
                "PLAY MATCH",
                pygame.Rect(x, y0, w, h),
                subtitle="Choose Human vs AI, Local 2P, or AI Spectate",
                accent=PALETTE.primary_accent,
                shortcut_hint="ENTER",
            ),
            MenuButton(
                "controls",
                "GAME CONTROLS & RULES",
                pygame.Rect(x, y0 + gap, w, h),
                subtitle="Movement, pawn jumps, wall placement & shortcuts",
            ),
            MenuButton(
                "settings",
                "SETTINGS",
                pygame.Rect(x, y0 + gap * 2, w, h),
                subtitle="Sound effects & shortest-path hint visibility",
            ),
            MenuButton(
                "exit",
                "EXIT TO DESKTOP",
                pygame.Rect(x, y0 + gap * 3, w, h),
                shortcut_hint="ESC",
            ),
        ]

    def _build_mode_buttons(self) -> list[MenuButton]:
        cx = WINDOW_WIDTH // 2
        w, h = 440, 68
        x = cx - w // 2
        y0 = 285
        gap = 82
        return [
            MenuButton(
                "human_vs_ai",
                "HUMAN vs AI",
                pygame.Rect(x, y0, w, h),
                subtitle="Challenge the Minimax AI agent as Red (Player 1)",
                accent=PALETTE.primary_accent,
            ),
            MenuButton(
                "human_vs_human",
                "HUMAN vs HUMAN",
                pygame.Rect(x, y0 + gap, w, h),
                subtitle="Local 2-player pass-and-play on one tabletop",
            ),
            MenuButton(
                "ai_vs_ai",
                "AI vs AI (SPECTATE)",
                pygame.Rect(x, y0 + gap * 2, w, h),
                subtitle="Watch two autonomous AI agents battle for the goal",
            ),
            MenuButton(
                "back",
                "BACK TO START MENU",
                pygame.Rect(x, y0 + gap * 3 + 10, w, 50),
                shortcut_hint="ESC",
            ),
        ]

    def _build_ai_level_buttons(self) -> list[MenuButton]:
        cx = WINDOW_WIDTH // 2
        w, h = 440, 66
        x = cx - w // 2
        y0 = 285
        gap = 80
        accents = {
            "easy": PALETTE.success_accent,
            "medium": PALETTE.gold_accent,
            "hard": PALETTE.primary_accent,
        }
        buttons: list[MenuButton] = []
        for idx, profile in enumerate(self.sm.difficulty_profiles):
            buttons.append(
                MenuButton(
                    f"diff:{profile.key}",
                    profile.label.upper(),
                    pygame.Rect(x, y0 + idx * gap, w, h),
                    subtitle=profile.description,
                    accent=accents.get(profile.key.lower()),
                )
            )
        buttons.append(
            MenuButton(
                "back",
                "BACK TO MODE SELECT",
                pygame.Rect(x, y0 + len(self.sm.difficulty_profiles) * gap + 10, w, 50),
                shortcut_hint="ESC",
            )
        )
        return buttons

    def _build_pause_buttons(self) -> list[MenuButton]:
        cx = WINDOW_WIDTH // 2
        w, h = 340, 52
        x = cx - w // 2
        y0 = 300
        gap = 66
        return [
            MenuButton("resume", "RESUME MATCH", pygame.Rect(x, y0, w, h), accent=PALETTE.success_accent, shortcut_hint="ESC"),
            MenuButton("restart", "RESTART MATCH", pygame.Rect(x, y0 + gap, w, h)),
            MenuButton("controls", "HOW TO PLAY", pygame.Rect(x, y0 + gap * 2, w, h)),
            MenuButton("menu", "QUIT TO MENU", pygame.Rect(x, y0 + gap * 3, w, h)),
        ]

    def _build_game_over_buttons(self) -> list[MenuButton]:
        cx = WINDOW_WIDTH // 2
        w, h = 340, 56
        x = cx - w // 2
        y0 = 415
        gap = 72
        return [
            MenuButton("rematch", "PLAY REMATCH", pygame.Rect(x, y0, w, h), accent=PALETTE.primary_accent, shortcut_hint="ENTER"),
            MenuButton("menu", "RETURN TO MAIN MENU", pygame.Rect(x, y0 + gap, w, h), shortcut_hint="ESC"),
        ]

    def _build_settings_items(self) -> tuple[list[ToggleRow], MenuButton]:
        cx = WINDOW_WIDTH // 2
        w = 480
        x = cx - w // 2
        toggles = [
            ToggleRow(
                "sound_enabled",
                "Tabletop Sound Effects",
                "Wooden pawn clacks, wall placement thuds & chimes",
                pygame.Rect(x, 300, w, 66),
            ),
            ToggleRow(
                "hints_enabled",
                "Shortest-Path Hint Overlay",
                "Display dotted BFS path line toward your goal row [H]",
                pygame.Rect(x, 382, w, 66),
            ),
        ]
        back_btn = MenuButton("back", "DONE & BACK", pygame.Rect(cx - 140, 485, 280, 50), shortcut_hint="ESC")
        return toggles, back_btn

    # --- Event Handling (Keyboard + Mouse) ---

    def handle_event(self, event: pygame.event.Event) -> bool:
        """
        Process a Pygame event for the active screen/overlay.
        Returns True if the event was consumed by the menu/overlay layer.
        """
        state = self.sm.state

        if state == AppState.GAMEPLAY:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                self.sm.pause_game()
                return True
            return False

        if state == AppState.CONTROLS_MODAL:
            if event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_SPACE):
                self.sm.go_back()
                return True
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                back_btn = self._controls_back_button()
                if back_btn.hit_test(event.pos):
                    self.sm.go_back()
                return True
            return True

        if state == AppState.SETTINGS_MODAL:
            return self._handle_settings_event(event)

        buttons = self._active_buttons()
        if not buttons:
            return False

        if event.type == pygame.MOUSEMOTION:
            for i, btn in enumerate(buttons):
                if btn.hit_test(event.pos):
                    self._focus_idx = i
                    break
            return True

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, btn in enumerate(buttons):
                if btn.hit_test(event.pos):
                    self._focus_idx = i
                    self._activate_button(btn.action_id)
                    return True
            return True

        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_UP, pygame.K_w):
                self._focus_idx = (self._focus_idx - 1) % len(buttons)
                return True
            if event.key in (pygame.K_DOWN, pygame.K_s):
                self._focus_idx = (self._focus_idx + 1) % len(buttons)
                return True
            if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self._activate_button(buttons[self._focus_idx].action_id)
                return True
            if event.key == pygame.K_ESCAPE:
                self._handle_escape_shortcut()
                return True

        return True

    def _handle_settings_event(self, event: pygame.event.Event) -> bool:
        toggles, back_btn = self._build_settings_items()
        total_items = len(toggles) + 1

        if event.type == pygame.MOUSEMOTION:
            for idx, row in enumerate(toggles):
                if row.hit_test(event.pos):
                    self._focus_idx = idx
            if back_btn.hit_test(event.pos):
                self._focus_idx = len(toggles)
            return True

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for idx, row in enumerate(toggles):
                if row.hit_test(event.pos):
                    self._focus_idx = idx
                    self._flip_setting(row.setting_key)
                    return True
            if back_btn.hit_test(event.pos):
                self.sm.go_back()
            return True

        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_UP, pygame.K_w):
                self._focus_idx = (self._focus_idx - 1) % total_items
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self._focus_idx = (self._focus_idx + 1) % total_items
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_LEFT, pygame.K_RIGHT):
                if self._focus_idx < len(toggles):
                    self._flip_setting(toggles[self._focus_idx].setting_key)
                else:
                    self.sm.go_back()
            elif event.key == pygame.K_ESCAPE:
                self.sm.go_back()
            return True

        return True

    def _flip_setting(self, key: str) -> None:
        if key == "sound_enabled":
            self.sm.settings.sound_enabled = not self.sm.settings.sound_enabled
        elif key == "hints_enabled":
            self.sm.settings.hints_enabled = not self.sm.settings.hints_enabled

    def _active_buttons(self) -> list[MenuButton]:
        st = self.sm.state
        if st == AppState.START_MENU:
            return self._build_start_buttons()
        if st == AppState.MODE_SELECT:
            return self._build_mode_buttons()
        if st == AppState.AI_LEVEL_SELECT:
            return self._build_ai_level_buttons()
        if st == AppState.PAUSE_OVERLAY:
            return self._build_pause_buttons()
        if st == AppState.GAME_OVER:
            return self._build_game_over_buttons()
        return []

    def _handle_escape_shortcut(self) -> None:
        st = self.sm.state
        if st == AppState.START_MENU:
            self.sm.request_exit()
        elif st in (AppState.MODE_SELECT, AppState.AI_LEVEL_SELECT):
            self.sm.go_back()
        elif st == AppState.PAUSE_OVERLAY:
            self.sm.resume_game()
        elif st == AppState.GAME_OVER:
            self.sm.return_to_menu()

    def _activate_button(self, action_id: str) -> None:
        if action_id == "play":
            self.sm.open_play()
        elif action_id == "controls":
            self.sm.open_controls()
        elif action_id == "settings":
            self.sm.open_settings()
        elif action_id == "exit":
            self.sm.request_exit()
        elif action_id in ("human_vs_human", "human_vs_ai", "ai_vs_ai"):
            new_state = self.sm.select_mode(action_id)
            if new_state == AppState.GAMEPLAY and self.on_start_match:
                self.on_start_match(self.sm.match_config)
        elif action_id.startswith("diff:"):
            diff_key = action_id.split(":", 1)[1]
            profile = next((p for p in self.sm.difficulty_profiles if p.key == diff_key), None)
            if profile is not None:
                self.sm.select_difficulty(profile)
                if self.on_start_match:
                    self.on_start_match(self.sm.match_config)
        elif action_id == "back":
            self.sm.go_back()
        elif action_id == "resume":
            self.sm.resume_game()
        elif action_id == "restart":
            self.sm.restart_match()
            if self.on_restart_match:
                self.on_restart_match(self.sm.match_config)
            elif self.on_start_match:
                self.on_start_match(self.sm.match_config)
        elif action_id == "controls":
            self.sm.open_controls()
        elif action_id == "rematch":
            self.sm.rematch()
            if self.on_restart_match:
                self.on_restart_match(self.sm.match_config)
            elif self.on_start_match:
                self.on_start_match(self.sm.match_config)
        elif action_id == "menu":
            self.sm.return_to_menu()

    # --- Rendering ---

    def draw(self, surface: pygame.Surface) -> None:
        """Render the active menu screen or gameplay modal overlay."""
        st = self.sm.state
        if st == AppState.GAMEPLAY:
            return

        mouse_pos = pygame.mouse.get_pos()

        if st in (AppState.PAUSE_OVERLAY, AppState.GAME_OVER) or (
            st == AppState.SETTINGS_MODAL and self.sm._previous_state == AppState.PAUSE_OVERLAY
        ):
            scrim = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
            scrim.fill(PALETTE.scrim_rgba)
            surface.blit(scrim, (0, 0))
        else:
            self.backdrop.draw(surface)

        if st == AppState.START_MENU:
            self._draw_start_menu(surface, mouse_pos)
        elif st == AppState.MODE_SELECT:
            self._draw_button_screen(
                surface,
                mouse_pos,
                title="SELECT MATCH MODE",
                subtitle="Choose how you want to play on the 9×9 Quoridor tabletop",
                panel_h=455,
            )
        elif st == AppState.AI_LEVEL_SELECT:
            mode_tag = "HUMAN vs AI" if self.sm.match_config.mode == "human_vs_ai" else "AI vs AI"
            self._draw_button_screen(
                surface,
                mouse_pos,
                title="SELECT AI DIFFICULTY",
                subtitle=f"Mode: {mode_tag}  —  Choose the Minimax search profile",
                panel_h=455,
            )
        elif st == AppState.CONTROLS_MODAL:
            self._draw_controls_modal(surface, mouse_pos)
        elif st == AppState.SETTINGS_MODAL:
            self._draw_settings_modal(surface, mouse_pos)
        elif st == AppState.PAUSE_OVERLAY:
            self._draw_button_screen(
                surface,
                mouse_pos,
                title="MATCH PAUSED",
                subtitle="Game timer & AI turn execution suspended",
                panel_h=400,
            )
        elif st == AppState.GAME_OVER:
            self._draw_game_over_overlay(surface, mouse_pos)

    def _draw_start_menu(self, surface: pygame.Surface, mouse_pos: tuple[int, int]) -> None:
        cx = WINDOW_WIDTH // 2
        panel = pygame.Rect(cx - 240, 145, 480, 520)
        draw_glass_panel(surface, panel)

        # Glowing Red vs Blue emblem dots
        pygame.draw.circle(surface, PALETTE.primary_accent, (cx - 18, 188), 9)
        pygame.draw.circle(surface, PALETTE.secondary_accent, (cx + 18, 188), 9)

        hero = self.fonts.hero.render("QUORIDOR AI", True, PALETTE.text_primary)
        sub = self.fonts.body.render("STRATEGIC PATHFINDING & MINIMAX TABLETOP", True, PALETTE.gold_accent)
        surface.blit(hero, (cx - hero.get_width() // 2, 208))
        surface.blit(sub, (cx - sub.get_width() // 2, 268))

        buttons = self._build_start_buttons()
        for idx, btn in enumerate(buttons):
            btn.draw(surface, self.fonts, focused=(idx == self._focus_idx), hovered=btn.hit_test(mouse_pos))

    def _draw_button_screen(
        self,
        surface: pygame.Surface,
        mouse_pos: tuple[int, int],
        title: str,
        subtitle: str,
        panel_h: int,
    ) -> None:
        cx = WINDOW_WIDTH // 2
        panel = pygame.Rect(cx - 270, 175, 540, panel_h)
        draw_glass_panel(surface, panel)

        t_surf = self.fonts.title.render(title, True, PALETTE.text_primary)
        s_surf = self.fonts.body.render(subtitle, True, PALETTE.text_secondary)
        surface.blit(t_surf, (cx - t_surf.get_width() // 2, 205))
        surface.blit(s_surf, (cx - s_surf.get_width() // 2, 244))

        buttons = self._active_buttons()
        for idx, btn in enumerate(buttons):
            btn.draw(surface, self.fonts, focused=(idx == self._focus_idx), hovered=btn.hit_test(mouse_pos))

    def _controls_back_button(self) -> MenuButton:
        cx = WINDOW_WIDTH // 2
        return MenuButton("back", "GOT IT — BACK TO MENU", pygame.Rect(cx - 160, 625, 320, 50), shortcut_hint="ESC")

    def _draw_controls_modal(self, surface: pygame.Surface, mouse_pos: tuple[int, int]) -> None:
        cx = WINDOW_WIDTH // 2
        panel = pygame.Rect(cx - 330, 130, 660, 570)
        draw_glass_panel(surface, panel)

        title = self.fonts.title.render("HOW TO PLAY & CONTROLS", True, PALETTE.text_primary)
        surface.blit(title, (cx - title.get_width() // 2, 158))

        rules = [
            ("WIN CONDITION", "Race your pawn to the opposite baseline (Red → Row 0, Blue → Row 8) before your opponent."),
            ("PAWN MOVEMENT", "Click any highlighted orthogonal tile (Up, Down, Left, Right) to advance one square."),
            ("LEGAL PAWN JUMPS", "Jump straight over an adjacent opponent pawn, or diagonally around them if a wall blocks behind."),
            ("WALL PLACEMENT", "Hover over any dark board groove and Left-Click to block paths (10 walls per player; must always leave a valid path)."),
        ]
        y = 212
        for heading, desc in rules:
            h_surf = self.fonts.body_bold.render(heading, True, PALETTE.gold_accent)
            d_surf = self.fonts.caption.render(desc, True, PALETTE.text_secondary)
            surface.blit(h_surf, (panel.x + 36, y))
            surface.blit(d_surf, (panel.x + 36, y + 22))
            y += 58

        # Shortcut keycap grid
        pygame.draw.line(surface, PALETTE.panel_border, (panel.x + 36, y + 4), (panel.right - 36, y + 4), 1)
        y += 20
        shortcuts = [
            ("R / Right-Click", "Rotate Wall (H ↔ V)"),
            ("H", "Toggle Shortest-Path Hint"),
            ("U", "Undo Last Turn"),
            ("ESC", "Pause / Resume Match"),
        ]
        for idx, (key_txt, action_txt) in enumerate(shortcuts):
            col_x = panel.x + 36 + (idx % 2) * 305
            row_y = y + (idx // 2) * 44
            cap = draw_keycap(surface, self.fonts, key_txt, col_x, row_y)
            lbl = self.fonts.caption.render(action_txt, True, PALETTE.text_primary)
            surface.blit(lbl, (cap.right + 10, row_y + 4))

        back_btn = self._controls_back_button()
        back_btn.draw(surface, self.fonts, focused=True, hovered=back_btn.hit_test(mouse_pos))

    def _draw_settings_modal(self, surface: pygame.Surface, mouse_pos: tuple[int, int]) -> None:
        cx = WINDOW_WIDTH // 2
        panel = pygame.Rect(cx - 280, 195, 560, 375)
        draw_glass_panel(surface, panel)

        title = self.fonts.title.render("GAME SETTINGS", True, PALETTE.text_primary)
        sub = self.fonts.caption.render("Preferences apply immediately across matches", True, PALETTE.text_secondary)
        surface.blit(title, (cx - title.get_width() // 2, 224))
        surface.blit(sub, (cx - sub.get_width() // 2, 260))

        toggles, back_btn = self._build_settings_items()
        vals = {
            "sound_enabled": self.sm.settings.sound_enabled,
            "hints_enabled": self.sm.settings.hints_enabled,
        }
        for idx, row in enumerate(toggles):
            row.draw(
                surface,
                self.fonts,
                value=vals[row.setting_key],
                focused=(idx == self._focus_idx),
                hovered=row.hit_test(mouse_pos),
            )
        back_btn.draw(
            surface,
            self.fonts,
            focused=(self._focus_idx == len(toggles)),
            hovered=back_btn.hit_test(mouse_pos),
        )

    def _draw_game_over_overlay(self, surface: pygame.Surface, mouse_pos: tuple[int, int]) -> None:
        cx = WINDOW_WIDTH // 2
        panel = pygame.Rect(cx - 250, 220, 500, 365)
        draw_glass_panel(surface, panel, border_color=self.winner_accent)

        badge = self.fonts.body_bold.render("MATCH COMPLETE", True, PALETTE.gold_accent)
        title = self.fonts.title.render(self.winner_label, True, PALETTE.text_primary)
        sub = self.fonts.body.render("Challenge again or return to the main menu", True, PALETTE.text_secondary)

        surface.blit(badge, (cx - badge.get_width() // 2, 252))
        surface.blit(title, (cx - title.get_width() // 2, 290))
        surface.blit(sub, (cx - sub.get_width() // 2, 326))

        # --- Winner summary stats ---
        red_walls = blue_walls = 10
        total_walls = 0
        state = self._last_game_state
        if state:
            _, red_walls = _extract_player_info(state, "Red")
            _, blue_walls = _extract_player_info(state, "Blue")
            total_walls = _extract_walls_count(state)

        stat_y = 372
        stat_gap = 20
        lines = [
            ("Red walls remaining", red_walls, PALETTE.primary_accent),
            ("Blue walls remaining", blue_walls, PALETTE.secondary_accent),
            ("Total walls placed", total_walls, PALETTE.gold_accent),
        ]
        for label, value, color in lines:
            l_surf = self.fonts.caption.render(label, True, PALETTE.text_secondary)
            v_surf = self.fonts.body_bold.render(str(value), True, color)
            surface.blit(l_surf, (cx - 130, stat_y))
            surface.blit(v_surf, (cx + 110 - v_surf.get_width(), stat_y))
            stat_y += stat_gap

        buttons = self._build_game_over_buttons()
        for idx, btn in enumerate(buttons):
            btn.draw(surface, self.fonts, focused=(idx == self._focus_idx), hovered=btn.hit_test(mouse_pos))


if __name__ == "__main__":
    from ai.agents_config import HUMAN
    from simulation.game_controller import GameController

    pygame.init()
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    apply_window_branding("Quoridor AI — Gameplay Preview")
    clock = pygame.time.Clock()

    # SCRUM-26 difficulty profiles (authoritative source for Easy/Medium/Hard).
    preview_profiles = list(_PREVIEW_PROFILES) if _PREVIEW_PROFILES else [
        DifficultyProfile("easy", "Easy", "Shallow lookahead — great for learning wall tactics"),
        DifficultyProfile("medium", "Medium", "Balanced tactical path blocking and racing"),
        DifficultyProfile("hard", "Hard", "Deep Minimax search with aggressive wall traps"),
    ]
    sm = ScreenStateMachine(difficulty_profiles=preview_profiles)
    runtime = {"controller": None, "ai_wait": 0.0}
    human_input_queue: list[dict] = []

    # SCRUM-24 interactive gameplay input adapter (mouse + keyboard).
    adapter = GameplayInputAdapter(sm)

    def _human_input_provider(state, side):
        return human_input_queue.pop(0) if human_input_queue else None

    def _on_controller_state(state):
        adapter.on_state_change(state)
        hud.set_state(state)
        nav.set_last_game_state(state)
        if state.get("status") == "finished":
            winner = state.get("winner")
            if winner == "Blue":
                nav.set_winner("PLAYER 2 (BLUE) WINS!", is_p1_red=False)
            else:
                nav.set_winner("PLAYER 1 (RED) WINS!", is_p1_red=True)
            if sm.state == AppState.GAMEPLAY:
                sm.trigger_game_over()

    def submit_human_action(action):
        """Controller-facing submit callback: queue + execute one human turn."""
        controller = runtime["controller"]
        if controller is None or controller.state is None:
            return False
        side = controller.state["current_player"]
        agent = controller.players.get(side) if controller.players else None
        if agent is not HUMAN:
            return False
        human_input_queue.append(dict(action))
        applied = controller.execute_turn()
        if not applied:
            human_input_queue.clear()
        return applied

    def start_match(config):
        human_input_queue.clear()
        controller = GameController(
            _human_input_provider, on_state_change=_on_controller_state
        )
        runtime["controller"] = controller
        runtime["ai_wait"] = 0.0
        adapter.set_ai_pending(False)
        adapter.on_action = submit_human_action
        adapter.set_mode("move")
        adapter.feedback = None
        hud.set_match_config(config)
        hud.clear_history()
        hud.set_ai_thinking(False)
        hud.set_state(None)

        depth = 1
        if config.difficulty is not None:
            depth = int((config.difficulty.config or {}).get("depth", 1))
        if config.mode == "human_vs_ai":
            human_side = (
                "Blue"
                if str(config.human_side).strip().lower() == "blue"
                else "Red"
            )
            ai_side = "Red" if human_side == "Blue" else "Blue"
        else:
            ai_side = "Blue"

        controller.start_game(
            config.mode,
            ai_side=ai_side,
            red_depth=depth,
            blue_depth=depth,
        )

    nav = MenuNavigator(
        sm,
        on_start_match=start_match,
        on_restart_match=start_match,
    )
    adapter.fonts = nav.fonts

    # --- Gameplay HUD (wired into the gameplay flow) ---
    hud = GameplayHUD(
        nav.fonts,
        on_pause=lambda: sm.pause_game(),
        on_toggle_hint=lambda: adapter.toggle_hints(),
        on_rotate_wall=lambda: adapter.rotate_wall(),
        on_undo=lambda: print("[HUD] undo"),
        on_restart_match=lambda: sm.restart_match(),
    )
    board_view = BoardView("tabletop")

    while not sm.should_exit:
        dt = clock.tick(60) / 1000.0

        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                sm.request_exit()
            elif sm.state == AppState.GAMEPLAY:
                # Board / keyboard shortcuts go through the SCRUM-24 input
                # adapter first; sidebar interactions go to the HUD.
                if adapter.handle_event(ev):
                    continue
                if hud.handle_event(ev):
                    continue
                if ev.type == pygame.KEYDOWN and ev.key == pygame.K_g:
                    nav.set_winner("PLAYER 1 (RED) WINS!", is_p1_red=True)
                    nav.set_last_game_state(copy.deepcopy(adapter.state))
                    sm.trigger_game_over()
            else:
                nav.handle_event(ev)

        nav.update(dt)

        # Automated AI turns run through the controller; board input stays
        # locked while an AI action is pending.
        if sm.state == AppState.GAMEPLAY:
            controller = runtime["controller"]
            if controller is not None and controller.state is not None:
                if controller.is_over():
                    adapter.set_ai_pending(False)
                    hud.set_ai_thinking(False)
                else:
                    side = controller.state["current_player"]
                    agent = (
                        controller.players.get(side) if controller.players else None
                    )
                    if agent is not HUMAN and agent is not None:
                        if not adapter.ai_pending:
                            adapter.set_ai_pending(True)
                            hud.set_ai_thinking(True)
                            runtime["ai_wait"] = 0.0
                        runtime["ai_wait"] += dt
                        if runtime["ai_wait"] >= 0.25:
                            runtime["ai_wait"] = 0.0
                            controller.execute_turn()
                            adapter.set_ai_pending(False)
                            hud.set_ai_thinking(False)
                    else:
                        runtime["ai_wait"] = 0.0
                        if adapter.ai_pending:
                            adapter.set_ai_pending(False)
                        hud.set_ai_thinking(False)

        if sm.state in (AppState.GAMEPLAY, AppState.PAUSE_OVERLAY):
            screen.fill(board_view.theme.window_bg)
            snapshot = to_board_snapshot(adapter.state)
            if snapshot is not None:
                board_view.draw(screen, snapshot)
            adapter.draw(screen)
            hud.draw(screen)

        nav.draw(screen)
        pygame.display.flip()

    pygame.quit()
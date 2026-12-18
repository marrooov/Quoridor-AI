"""Branded Pygame screens, modals, and overlays driven by ScreenStateMachine."""

import random
from typing import Callable
import pygame
from interface.board_view import BoardView, draw_path_hint
from interface.display import design_mouse_pos
from interface.hud_sidebar import _extract_player_info, _extract_walls_count
from interface.screen_state import (
    AppState,
    MatchConfig,
    ScreenStateMachine,
)
from interface.themes import THEMES, WINDOW_HEIGHT, WINDOW_WIDTH
from interface.ui_widgets import (
    PALETTE,
    MenuButton,
    MenuFonts,
    ToggleRow,
    draw_glass_panel,
    draw_keycap,
)

_SETTING_KEYS = ("sound_enabled", "hints_enabled", "theme")


def _theme_key(settings) -> str:
    key = str(getattr(settings, "theme", "tabletop") or "tabletop").strip().lower()
    return key if key in THEMES else "tabletop"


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
        self._scrim = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        self._scrim.fill((9, 12, 18, 216))

    def update(self, dt: float) -> None:
        self.phase += dt * 0.25

    def set_theme(self, theme_key: str) -> None:
        self.board_view.set_theme(theme_key)

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(PALETTE.bg_base)
        idx = int(self.phase) % len(self.demo_states)
        snap = self.demo_states[idx]

        # Calm, dimmed board preview behind the menus.
        self.board_view.draw(surface, snap)
        draw_path_hint(surface, snap["hint"], PALETTE.primary_accent)
        surface.blit(self._scrim, (0, 0))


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
        *,
        sound: object | None = None,
        on_setting_changed: Callable[[str], None] | None = None,
        on_notice: Callable[[str], None] | None = None,
    ) -> None:
        self.sm = state_machine
        self.on_start_match = on_start_match
        self.on_restart_match = on_restart_match
        self.sound = sound
        self.on_setting_changed = on_setting_changed
        self.on_notice = on_notice
        self.fonts = MenuFonts()
        self.backdrop = _AmbientBoardBackdrop()
        self._applied_theme: str = _theme_key(self.sm.settings)
        self.backdrop.set_theme(self._applied_theme)

        self._focus_idx: int = 0
        self._last_state: AppState = self.sm.state
        self.winner_label: str = "PLAYER 1 (RED) WINS!"
        self.winner_accent: tuple[int, int, int] = PALETTE.primary_accent
        self._last_game_state: dict | None = None
        self._pressed_action: str | None = None
        self._pressed_timer: float = 0.0
        self._last_hover_key: str | None = None

    # -- Optional effects helpers --------------------------------------

    def _play_sound(self, name: str) -> None:
        sound = self.sound
        if sound is None:
            return
        try:
            sound.play(name)
        except Exception:
            pass

    def _notify(self, message: str) -> None:
        if self.on_notice is not None:
            try:
                self.on_notice(message)
            except Exception:
                pass

    def _sync_theme(self) -> None:
        key = _theme_key(self.sm.settings)
        if key != self._applied_theme:
            self._applied_theme = key
            self.backdrop.set_theme(key)

    def _mark_pressed(self, action_id: str) -> None:
        self._pressed_action = action_id
        self._pressed_timer = 0.14

    def _is_pressed(self, action_id: str) -> bool:
        return self._pressed_action == action_id and self._pressed_timer > 0.0

    def set_last_game_state(self, state: dict | None) -> None:
        """Store the final game state for the Game Over winner summary."""
        self._last_game_state = state

    def set_winner(self, label: str, is_p1_red: bool = True) -> None:
        """Configure the Game Over banner text and accent color before triggering GAME_OVER."""
        self.winner_label = label
        self.winner_accent = PALETTE.primary_accent if is_p1_red else PALETTE.secondary_accent

    def update(self, dt: float) -> None:
        if self._pressed_timer > 0.0:
            self._pressed_timer = max(0.0, self._pressed_timer - max(0.0, float(dt)))
            if self._pressed_timer == 0.0:
                self._pressed_action = None
        if self.sm.state != self._last_state:
            self._focus_idx = 0
            self._last_state = self.sm.state
            self._pressed_action = None
            self._pressed_timer = 0.0
            self._last_hover_key = None
        self._sync_theme()
        if self.sm.state not in (AppState.GAMEPLAY, AppState.PAUSE_OVERLAY, AppState.GAME_OVER):
            self.backdrop.update(dt)

    # --- Widget Builders per Active State ---

    def _build_start_buttons(self) -> list[MenuButton]:
        cx = WINDOW_WIDTH // 2
        w, h = 380, 56
        x = cx - w // 2
        y0 = 308
        gap = 68
        return [
            MenuButton(
                "play",
                "PLAY MATCH",
                pygame.Rect(x, y0, w, h),
                subtitle="Human vs AI, local 2P, or AI spectate",
                accent=PALETTE.primary_accent,
                shortcut_hint="ENTER",
            ),
            MenuButton(
                "controls",
                "HOW TO PLAY",
                pygame.Rect(x, y0 + gap, w, h),
                subtitle="Movement, jumps, walls & shortcuts",
            ),
            MenuButton(
                "settings",
                "SETTINGS",
                pygame.Rect(x, y0 + gap * 2, w, h),
                subtitle="Sound, path hints & theme",
            ),
            MenuButton(
                "exit",
                "EXIT",
                pygame.Rect(x, y0 + gap * 3, w, h),
                shortcut_hint="ESC",
            ),
        ]

    def _build_mode_buttons(self) -> list[MenuButton]:
        cx = WINDOW_WIDTH // 2
        w, h = 440, 64
        x = cx - w // 2
        y0 = 286
        gap = 76
        saved_mode = self.sm.match_config.mode
        return [
            MenuButton(
                "human_vs_ai",
                "HUMAN vs AI",
                pygame.Rect(x, y0, w, h),
                subtitle="Play as Red against the AI",
                accent=PALETTE.primary_accent,
                selected=(saved_mode == "human_vs_ai"),
            ),
            MenuButton(
                "human_vs_human",
                "HUMAN vs HUMAN",
                pygame.Rect(x, y0 + gap, w, h),
                subtitle="Local two-player match",
                selected=(saved_mode == "human_vs_human"),
            ),
            MenuButton(
                "ai_vs_ai",
                "AI vs AI (SPECTATE)",
                pygame.Rect(x, y0 + gap * 2, w, h),
                subtitle="Watch two AI agents play",
                selected=(saved_mode == "ai_vs_ai"),
            ),
            MenuButton(
                "back",
                "BACK",
                pygame.Rect(x, y0 + gap * 3 + 4, w, 48),
                shortcut_hint="ESC",
            ),
        ]

    def _build_ai_level_buttons(self) -> list[MenuButton]:
        cx = WINDOW_WIDTH // 2
        w, h = 440, 64
        x = cx - w // 2
        y0 = 286
        gap = 76
        accents = {
            "easy": PALETTE.success_accent,
            "medium": PALETTE.gold_accent,
            "hard": PALETTE.primary_accent,
        }
        buttons: list[MenuButton] = []
        selected_key = (
            self.sm.match_config.difficulty.key
            if self.sm.match_config.difficulty is not None
            else None
        )
        for idx, profile in enumerate(self.sm.difficulty_profiles):
            buttons.append(
                MenuButton(
                    f"diff:{profile.key}",
                    profile.label.upper(),
                    pygame.Rect(x, y0 + idx * gap, w, h),
                    subtitle=profile.description,
                    accent=accents.get(profile.key.lower()),
                    selected=(profile.key == selected_key),
                )
            )
        buttons.append(
            MenuButton(
                "back",
                "BACK",
                pygame.Rect(x, y0 + len(self.sm.difficulty_profiles) * gap + 4, w, 48),
                shortcut_hint="ESC",
            )
        )
        return buttons

    def _build_pause_buttons(self) -> list[MenuButton]:
        cx = WINDOW_WIDTH // 2
        w, h = 340, 52
        x = cx - w // 2
        y0 = 286
        gap = 64
        return [
            MenuButton("resume", "RESUME", pygame.Rect(x, y0, w, h), accent=PALETTE.success_accent, shortcut_hint="ESC"),
            MenuButton("restart", "RESTART MATCH", pygame.Rect(x, y0 + gap, w, h)),
            MenuButton("controls", "HOW TO PLAY", pygame.Rect(x, y0 + gap * 2, w, h)),
            MenuButton("menu", "QUIT TO MENU", pygame.Rect(x, y0 + gap * 3, w, h)),
        ]

    def _build_game_over_buttons(self) -> list[MenuButton]:
        cx = WINDOW_WIDTH // 2
        w, h = 340, 54
        x = cx - w // 2
        y0 = 448
        gap = 64
        return [
            MenuButton("rematch", "PLAY REMATCH", pygame.Rect(x, y0, w, h), accent=PALETTE.primary_accent, shortcut_hint="ENTER"),
            MenuButton("menu", "MAIN MENU", pygame.Rect(x, y0 + gap, w, h), shortcut_hint="ESC"),
        ]

    def _build_settings_items(self) -> tuple[list[ToggleRow], MenuButton]:
        cx = WINDOW_WIDTH // 2
        w = 500
        x = cx - w // 2
        toggles = [
            ToggleRow(
                "sound_enabled",
                "Tabletop Sound Effects",
                "Pawn clacks, wall thuds and chimes",
                pygame.Rect(x, 274, w, 62),
            ),
            ToggleRow(
                "hints_enabled",
                "Shortest-Path Hint Overlay",
                "Dotted route line toward your goal [H]",
                pygame.Rect(x, 346, w, 62),
            ),
            ToggleRow(
                "theme",
                "Midnight Slate Theme",
                "Switch between Tabletop and Midnight Slate",
                pygame.Rect(x, 418, w, 62),
            ),
        ]
        back_btn = MenuButton("back", "DONE", pygame.Rect(cx - 140, 512, 280, 46), shortcut_hint="ESC")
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
                self._mark_pressed("pause")
                self._play_sound("button_click")
                self.sm.pause_game()
                return True
            return False

        if state == AppState.CONTROLS_MODAL:
            if event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_SPACE):
                self._mark_pressed("back")
                self._play_sound("button_click")
                self.sm.go_back()
                return True
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                back_btn = self._controls_back_button()
                if back_btn.hit_test(event.pos):
                    self._mark_pressed("back")
                    self._play_sound("button_click")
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
                    hover_key = f"btn:{btn.action_id}"
                    if hover_key != self._last_hover_key:
                        self._last_hover_key = hover_key
                        if not btn.disabled:
                            self._play_sound("button_hover")
                    break
            else:
                self._last_hover_key = None
            return True

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, btn in enumerate(buttons):
                if btn.hit_test(event.pos):
                    self._focus_idx = i
                    self._mark_pressed(btn.action_id)
                    if btn.disabled:
                        self._play_sound("invalid")
                        self._notify(f"{btn.label} is currently unavailable")
                    else:
                        self._play_sound("button_click")
                        self._activate_button(btn.action_id)
                    return True
            return True

        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_UP, pygame.K_w):
                self._focus_idx = (self._focus_idx - 1) % len(buttons)
                self._play_sound("button_hover")
                return True
            if event.key in (pygame.K_DOWN, pygame.K_s):
                self._focus_idx = (self._focus_idx + 1) % len(buttons)
                self._play_sound("button_hover")
                return True
            if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                btn = buttons[self._focus_idx]
                self._mark_pressed(btn.action_id)
                if btn.disabled:
                    self._play_sound("invalid")
                    self._notify(f"{btn.label} is currently unavailable")
                else:
                    self._play_sound("button_click")
                    self._activate_button(btn.action_id)
                return True
            if event.key == pygame.K_ESCAPE:
                self._play_sound("button_click")
                self._handle_escape_shortcut()
                return True

        return True

    def _handle_settings_event(self, event: pygame.event.Event) -> bool:
        toggles, back_btn = self._build_settings_items()
        total_items = len(toggles) + 1

        if event.type == pygame.MOUSEMOTION:
            hover_key = None
            for idx, row in enumerate(toggles):
                if row.hit_test(event.pos):
                    self._focus_idx = idx
                    hover_key = f"toggle:{row.setting_key}"
                    break
            if back_btn.hit_test(event.pos):
                self._focus_idx = len(toggles)
                hover_key = "settings_back"
            if hover_key != self._last_hover_key:
                self._last_hover_key = hover_key
                if hover_key is not None:
                    self._play_sound("button_hover")
            return True

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for idx, row in enumerate(toggles):
                if row.hit_test(event.pos):
                    self._focus_idx = idx
                    self._mark_pressed(row.setting_key)
                    self._flip_setting(row.setting_key)
                    self._play_sound("toggle")
                    return True
            if back_btn.hit_test(event.pos):
                self._mark_pressed("back")
                self._play_sound("button_click")
                self.sm.go_back()
            return True

        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_UP, pygame.K_w):
                self._focus_idx = (self._focus_idx - 1) % total_items
                self._play_sound("button_hover")
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self._focus_idx = (self._focus_idx + 1) % total_items
                self._play_sound("button_hover")
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_LEFT, pygame.K_RIGHT):
                if self._focus_idx < len(toggles):
                    row = toggles[self._focus_idx]
                    self._mark_pressed(row.setting_key)
                    self._flip_setting(row.setting_key)
                    self._play_sound("toggle")
                else:
                    self._mark_pressed("back")
                    self._play_sound("button_click")
                    self.sm.go_back()
            elif event.key == pygame.K_ESCAPE:
                self._play_sound("button_click")
                self.sm.go_back()
            return True

        return True

    def _flip_setting(self, key: str) -> None:
        settings = self.sm.settings
        if key == "sound_enabled":
            settings.sound_enabled = not bool(getattr(settings, "sound_enabled", True))
        elif key == "hints_enabled":
            settings.hints_enabled = not bool(getattr(settings, "hints_enabled", True))
        elif key == "theme":
            current = _theme_key(settings)
            new_theme = "midnight" if current != "midnight" else "tabletop"
            try:
                settings.theme = new_theme
            except Exception:
                pass
            self._sync_theme()
        else:
            return
        if self.on_setting_changed is not None:
            try:
                self.on_setting_changed(key)
            except Exception:
                pass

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

        self._sync_theme()
        mouse_pos = design_mouse_pos()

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
                title="SELECT MODE",
                subtitle="Choose how to play on the 9×9 board",
                panel_h=450,
            )
        elif st == AppState.AI_LEVEL_SELECT:
            mode_tag = "Human vs AI" if self.sm.match_config.mode == "human_vs_ai" else "AI vs AI"
            self._draw_button_screen(
                surface,
                mouse_pos,
                title="SELECT DIFFICULTY",
                subtitle=f"Mode: {mode_tag}",
                panel_h=450,
            )
        elif st == AppState.CONTROLS_MODAL:
            self._draw_controls_modal(surface, mouse_pos)
        elif st == AppState.SETTINGS_MODAL:
            self._draw_settings_modal(surface, mouse_pos)
        elif st == AppState.PAUSE_OVERLAY:
            self._draw_button_screen(
                surface,
                mouse_pos,
                title="PAUSED",
                subtitle="The match and AI turns are suspended",
                panel_h=380,
            )
        elif st == AppState.GAME_OVER:
            self._draw_game_over_overlay(surface, mouse_pos)

    def _draw_start_menu(self, surface: pygame.Surface, mouse_pos: tuple[int, int]) -> None:
        cx = WINDOW_WIDTH // 2
        panel = pygame.Rect(cx - 260, 132, 520, 500)
        draw_glass_panel(surface, panel)

        # Red vs Blue emblem.
        pygame.draw.circle(surface, PALETTE.primary_accent, (cx - 12, 174), 7)
        pygame.draw.circle(surface, PALETTE.secondary_accent, (cx + 12, 174), 7)

        hero = self.fonts.hero.render("QUORIDOR AI", True, PALETTE.text_primary)
        sub = self.fonts.caption.render("STRATEGY BOARD GAME  ·  MINIMAX AI", True, PALETTE.gold_accent)
        surface.blit(hero, (cx - hero.get_width() // 2, 194))
        surface.blit(sub, (cx - sub.get_width() // 2, 256))
        pygame.draw.line(
            surface,
            PALETTE.panel_border,
            (cx - 120, 286),
            (cx + 120, 286),
            1,
        )

        buttons = self._build_start_buttons()
        for idx, btn in enumerate(buttons):
            btn.draw(
                surface,
                self.fonts,
                focused=(idx == self._focus_idx),
                hovered=btn.hit_test(mouse_pos),
                pressed=self._is_pressed(btn.action_id),
            )

        hint = self.fonts.caption.render(
            "Use the mouse, or ↑ ↓ and Enter", True, PALETTE.text_muted
        )
        surface.blit(hint, (cx - hint.get_width() // 2, 596))

    def _draw_button_screen(
        self,
        surface: pygame.Surface,
        mouse_pos: tuple[int, int],
        title: str,
        subtitle: str,
        panel_h: int,
    ) -> None:
        cx = WINDOW_WIDTH // 2
        panel = pygame.Rect(cx - 280, 160, 560, panel_h)
        draw_glass_panel(surface, panel)

        t_surf = self.fonts.title.render(title, True, PALETTE.text_primary)
        s_surf = self.fonts.body.render(subtitle, True, PALETTE.text_secondary)
        surface.blit(t_surf, (cx - t_surf.get_width() // 2, 188))
        surface.blit(s_surf, (cx - s_surf.get_width() // 2, 228))
        pygame.draw.line(
            surface,
            PALETTE.panel_border,
            (cx - 110, 258),
            (cx + 110, 258),
            1,
        )

        buttons = self._active_buttons()
        for idx, btn in enumerate(buttons):
            btn.draw(
                surface,
                self.fonts,
                focused=(idx == self._focus_idx),
                hovered=btn.hit_test(mouse_pos),
                pressed=self._is_pressed(btn.action_id),
            )

    def _controls_back_button(self) -> MenuButton:
        cx = WINDOW_WIDTH // 2
        return MenuButton("back", "GOT IT", pygame.Rect(cx - 160, 566, 320, 46), shortcut_hint="ESC")

    def _draw_controls_modal(self, surface: pygame.Surface, mouse_pos: tuple[int, int]) -> None:
        cx = WINDOW_WIDTH // 2
        panel = pygame.Rect(cx - 350, 110, 700, 540)
        draw_glass_panel(surface, panel)

        title = self.fonts.title.render("HOW TO PLAY", True, PALETTE.text_primary)
        surface.blit(title, (cx - title.get_width() // 2, 138))

        rules = [
            ("WIN CONDITION", "Race your pawn to the opposite baseline (Red → Row 0, Blue → Row 8)."),
            ("PAWN MOVEMENT", "Click a highlighted adjacent tile to move one square."),
            ("PAWN JUMPS", "Jump straight over an adjacent pawn, or diagonally when a wall blocks behind."),
            ("WALLS", "Hover a groove and left-click to place a wall (10 each; a route must stay open)."),
        ]
        y = 194
        for heading, desc in rules:
            h_surf = self.fonts.body_bold.render(heading, True, PALETTE.gold_accent)
            d_surf = self.fonts.caption.render(desc, True, PALETTE.text_secondary)
            surface.blit(h_surf, (panel.x + 40, y))
            surface.blit(d_surf, (panel.x + 40, y + 22))
            y += 58

        pygame.draw.line(
            surface,
            PALETTE.panel_border,
            (panel.x + 40, y + 4),
            (panel.right - 40, y + 4),
            1,
        )
        y += 20
        shortcuts = [
            ("R / Right-Click", "Rotate wall (H ↔ V)"),
            ("W / Tab", "Toggle wall mode"),
            ("H", "Toggle path hint"),
            ("ESC", "Pause / resume"),
        ]
        for idx, (key_txt, action_txt) in enumerate(shortcuts):
            col_x = panel.x + 40 + (idx % 2) * 320
            row_y = y + (idx // 2) * 44
            cap = draw_keycap(surface, self.fonts, key_txt, col_x, row_y)
            lbl = self.fonts.caption.render(action_txt, True, PALETTE.text_primary)
            surface.blit(lbl, (cap.right + 10, row_y + 4))

        back_btn = self._controls_back_button()
        back_btn.draw(
            surface,
            self.fonts,
            focused=True,
            hovered=back_btn.hit_test(mouse_pos),
            pressed=self._is_pressed("back"),
        )

    def _draw_settings_modal(self, surface: pygame.Surface, mouse_pos: tuple[int, int]) -> None:
        cx = WINDOW_WIDTH // 2
        panel = pygame.Rect(cx - 290, 165, 580, 430)
        draw_glass_panel(surface, panel)

        title = self.fonts.title.render("SETTINGS", True, PALETTE.text_primary)
        sub = self.fonts.caption.render("Changes apply immediately and are saved", True, PALETTE.text_secondary)
        surface.blit(title, (cx - title.get_width() // 2, 190))
        surface.blit(sub, (cx - sub.get_width() // 2, 226))

        toggles, back_btn = self._build_settings_items()
        vals = {
            "sound_enabled": bool(getattr(self.sm.settings, "sound_enabled", True)),
            "hints_enabled": bool(getattr(self.sm.settings, "hints_enabled", True)),
            "theme": _theme_key(self.sm.settings) == "midnight",
        }
        for idx, row in enumerate(toggles):
            row.draw(
                surface,
                self.fonts,
                value=vals.get(row.setting_key, False),
                focused=(idx == self._focus_idx),
                hovered=row.hit_test(mouse_pos),
                pressed=self._is_pressed(row.setting_key),
            )
        back_btn.draw(
            surface,
            self.fonts,
            focused=(self._focus_idx == len(toggles)),
            hovered=back_btn.hit_test(mouse_pos),
            pressed=self._is_pressed("back"),
        )

    def _draw_game_over_overlay(self, surface: pygame.Surface, mouse_pos: tuple[int, int]) -> None:
        cx = WINDOW_WIDTH // 2
        panel = pygame.Rect(cx - 260, 190, 520, 440)
        draw_glass_panel(surface, panel, border_color=self.winner_accent)

        badge = self.fonts.caption.render("MATCH COMPLETE", True, PALETTE.gold_accent)
        title = self.fonts.title.render(self.winner_label, True, PALETTE.text_primary)
        sub = self.fonts.body.render("Play again or return to the menu", True, PALETTE.text_secondary)

        surface.blit(badge, (cx - badge.get_width() // 2, 220))
        surface.blit(title, (cx - title.get_width() // 2, 252))
        surface.blit(sub, (cx - sub.get_width() // 2, 294))

        # Winner summary stats.
        red_walls = blue_walls = 10
        total_walls = 0
        state = self._last_game_state
        if state:
            _, red_walls = _extract_player_info(state, "Red")
            _, blue_walls = _extract_player_info(state, "Blue")
            total_walls = _extract_walls_count(state)

        stat_y = 342
        stat_gap = 26
        lines = [
            ("Red walls remaining", red_walls, PALETTE.primary_accent),
            ("Blue walls remaining", blue_walls, PALETTE.secondary_accent),
            ("Walls placed", total_walls, PALETTE.gold_accent),
        ]
        for label, value, color in lines:
            l_surf = self.fonts.caption.render(label, True, PALETTE.text_secondary)
            v_surf = self.fonts.body_bold.render(str(value), True, color)
            surface.blit(l_surf, (panel.x + 50, stat_y))
            surface.blit(v_surf, (panel.right - 50 - v_surf.get_width(), stat_y))
            stat_y += stat_gap

        buttons = self._build_game_over_buttons()
        for idx, btn in enumerate(buttons):
            btn.draw(
                surface,
                self.fonts,
                focused=(idx == self._focus_idx),
                hovered=btn.hit_test(mouse_pos),
                pressed=self._is_pressed(btn.action_id),
            )

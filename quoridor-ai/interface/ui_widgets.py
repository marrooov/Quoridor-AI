"""Polished, mouse- and keyboard-navigable UI widgets for Quoridor AI screens."""

from dataclasses import dataclass
from pathlib import Path
import pygame

ASSETS_FONTS_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"


@dataclass(frozen=True)
class MenuPalette:
    """Clean dark-slate palette shared by menus, modals, HUD and toasts."""

    bg_base: tuple[int, int, int] = (13, 16, 23)
    scrim_rgba: tuple[int, int, int, int] = (8, 10, 15, 210)
    panel_bg: tuple[int, int, int, int] = (22, 27, 37, 246)
    panel_border: tuple[int, int, int] = (46, 56, 74)
    panel_highlight: tuple[int, int, int] = (84, 98, 124)

    card_bg: tuple[int, int, int] = (28, 34, 47)
    card_hover: tuple[int, int, int] = (37, 46, 62)
    card_selected: tuple[int, int, int] = (42, 53, 72)

    primary_accent: tuple[int, int, int] = (230, 57, 70)     # Quoridor Red
    secondary_accent: tuple[int, int, int] = (58, 134, 255)  # Quoridor Blue
    gold_accent: tuple[int, int, int] = (224, 148, 72)       # Warm Wood / Gold
    success_accent: tuple[int, int, int] = (64, 196, 128)    # Active Toggle Green

    text_primary: tuple[int, int, int] = (244, 247, 252)
    text_secondary: tuple[int, int, int] = (170, 181, 198)
    text_muted: tuple[int, int, int] = (116, 128, 148)


PALETTE = MenuPalette()


def _rgba(color: tuple[int, int, int], alpha: int) -> tuple[int, int, int, int]:
    return (color[0], color[1], color[2], max(0, min(255, int(alpha))))


class MenuFonts:
    """Font loader preferring bundled TTFs in assets/fonts/ with SysFont fallback."""

    def __init__(self) -> None:
        self.hero = self._load("Inter-Bold.ttf", 48, bold=True)
        self.title = self._load("Inter-Bold.ttf", 28, bold=True)
        self.heading = self._load("Inter-Bold.ttf", 19, bold=True)
        self.body = self._load("Inter-Regular.ttf", 15, bold=False)
        self.body_bold = self._load("Inter-Bold.ttf", 15, bold=True)
        self.caption = self._load("Inter-Regular.ttf", 13, bold=False)
        self.keycap = self._load("JetBrainsMono-Bold.ttf", 12, bold=True, mono=True)

    def _load(
        self, filename: str, size: int, bold: bool = False, mono: bool = False
    ) -> pygame.font.Font:
        ttf_path = ASSETS_FONTS_DIR / filename
        if ttf_path.exists():
            try:
                return pygame.font.Font(str(ttf_path), size)
            except Exception:
                pass
        families = ["consolas", "couriernew"] if mono else ["segoeui", "inter", "arial"]
        return pygame.font.SysFont(families, size, bold=bold)


def draw_glass_panel(
    surface: pygame.Surface,
    rect: pygame.Rect,
    border_color: tuple[int, int, int] = PALETTE.panel_border,
    radius: int = 16,
    fill_rgba: tuple[int, int, int, int] = PALETTE.panel_bg,
) -> None:
    """Render a clean flat card with a soft shadow and a thin top rim."""
    shadow = pygame.Surface((rect.width + 24, rect.height + 24), pygame.SRCALPHA)
    for spread, alpha in ((12, 26), (8, 44), (4, 62)):
        pygame.draw.rect(
            shadow,
            (3, 5, 9, alpha),
            (12 - spread // 2, 14 - spread // 2, rect.width + spread, rect.height + spread),
            border_radius=radius + 4,
        )
    surface.blit(shadow, (rect.x - 12, rect.y - 12))

    panel = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
    pygame.draw.rect(panel, fill_rgba, (0, 0, rect.width, rect.height), border_radius=radius)
    surface.blit(panel, rect.topleft)

    pygame.draw.rect(surface, border_color, rect, width=1, border_radius=radius)
    pygame.draw.line(
        surface,
        PALETTE.panel_highlight,
        (rect.x + radius, rect.y + 1),
        (rect.right - radius, rect.y + 1),
        width=1,
    )


def draw_keycap(
    surface: pygame.Surface, fonts: MenuFonts, text: str, x: int, y: int
) -> pygame.Rect:
    """Render a tactile keyboard keycap badge (e.g., '[ESC]', '[R]') and return its rect."""
    label = fonts.keycap.render(text, True, PALETTE.text_primary)
    w = max(28, label.get_width() + 14)
    h = 24
    rect = pygame.Rect(x, y, w, h)
    pygame.draw.rect(surface, (19, 23, 32), rect.move(0, 2), border_radius=6)
    pygame.draw.rect(surface, (42, 50, 64), rect, border_radius=6)
    pygame.draw.rect(surface, (74, 86, 108), rect, width=1, border_radius=6)
    surface.blit(label, (rect.centerx - label.get_width() // 2, rect.centery - label.get_height() // 2))
    return rect


class MenuButton:
    """Interactive button supporting hover, pressed, selected, disabled and focus."""

    def __init__(
        self,
        action_id: str,
        label: str,
        rect: pygame.Rect,
        subtitle: str = "",
        accent: tuple[int, int, int] | None = None,
        shortcut_hint: str = "",
        *,
        selected: bool = False,
        disabled: bool = False,
    ) -> None:
        self.action_id = action_id
        self.label = label
        self.rect = rect
        self.subtitle = subtitle
        self.accent = accent
        self.shortcut_hint = shortcut_hint
        self.selected = selected
        self.disabled = disabled

    def hit_test(self, pos: tuple[int, int]) -> bool:
        return self.rect.collidepoint(pos)

    def draw(
        self,
        surface: pygame.Surface,
        fonts: MenuFonts,
        focused: bool = False,
        hovered: bool = False,
        pressed: bool = False,
        selected: bool | None = None,
        disabled: bool | None = None,
    ) -> None:
        is_selected = self.selected if selected is None else selected
        is_disabled = self.disabled if disabled is None else disabled
        if is_disabled:
            focused = False
            pressed = False
        active = focused or hovered or pressed or is_selected

        if is_disabled:
            bg = (26, 31, 41)
            border = (46, 54, 68)
            text_color = PALETTE.text_muted
            sub_color = (88, 98, 114)
        elif self.accent is not None:
            base_col = self.accent
            delta = -18 if pressed else (10 if active else -8)
            bg = (
                max(0, min(255, base_col[0] + delta)),
                max(0, min(255, base_col[1] + delta)),
                max(0, min(255, base_col[2] + delta)),
            )
            border = (
                max(0, min(255, base_col[0] + 34)),
                max(0, min(255, base_col[1] + 34)),
                max(0, min(255, base_col[2] + 34)),
            )
            text_color = PALETTE.text_primary
            sub_color = (236, 238, 245)
        else:
            if pressed:
                bg = (32, 39, 52)
            elif is_selected:
                bg = PALETTE.card_selected
            else:
                bg = PALETTE.card_hover if active else PALETTE.card_bg
            if focused:
                border = PALETTE.gold_accent
            elif is_selected:
                border = PALETTE.success_accent
            elif hovered:
                border = PALETTE.panel_highlight
            else:
                border = PALETTE.panel_border
            text_color = PALETTE.text_primary
            sub_color = PALETTE.text_secondary

        radius = 10

        # Soft outer glow on keyboard focus.
        if focused and not is_disabled:
            glow_rect = self.rect.inflate(8, 8)
            glow = pygame.Surface((glow_rect.width, glow_rect.height), pygame.SRCALPHA)
            glow_col = self.accent or PALETTE.gold_accent
            pygame.draw.rect(
                glow, _rgba(glow_col, 50), (0, 0, glow_rect.width, glow_rect.height), border_radius=radius + 3
            )
            surface.blit(glow, glow_rect.topleft)

        draw_rect = self.rect.move(0, 1) if pressed else self.rect
        pygame.draw.rect(surface, bg, draw_rect, border_radius=radius)
        pygame.draw.rect(
            surface,
            border,
            draw_rect,
            width=2 if (focused and not is_disabled) else 1,
            border_radius=radius,
        )

        # Selected indicator stripe on the left edge.
        if is_selected and not is_disabled:
            stripe = pygame.Rect(draw_rect.x + 4, draw_rect.y + 12, 4, max(6, draw_rect.h - 24))
            pygame.draw.rect(surface, self.accent or PALETTE.success_accent, stripe, border_radius=2)

        lbl_surf = fonts.heading.render(self.label, True, text_color)
        content_x = draw_rect.x + 22 + (8 if is_selected else 0)
        if self.subtitle:
            sub_surf = fonts.caption.render(self.subtitle, True, sub_color)
            total_h = lbl_surf.get_height() + 3 + sub_surf.get_height()
            top_y = draw_rect.centery - total_h // 2
            surface.blit(lbl_surf, (content_x, top_y))
            surface.blit(sub_surf, (content_x, top_y + lbl_surf.get_height() + 3))
        else:
            surface.blit(
                lbl_surf,
                (
                    draw_rect.centerx - lbl_surf.get_width() // 2,
                    draw_rect.centery - lbl_surf.get_height() // 2,
                ),
            )

        if self.shortcut_hint and not is_disabled:
            cap_w = max(32, fonts.keycap.size(self.shortcut_hint)[0] + 14)
            draw_keycap(
                surface,
                fonts,
                self.shortcut_hint,
                draw_rect.right - cap_w - 16,
                draw_rect.centery - 12,
            )


class ToggleRow:
    """Interactive settings row with an animated pill switch."""

    def __init__(
        self,
        setting_key: str,
        title: str,
        description: str,
        rect: pygame.Rect,
    ) -> None:
        self.setting_key = setting_key
        self.title = title
        self.description = description
        self.rect = rect

    def hit_test(self, pos: tuple[int, int]) -> bool:
        return self.rect.collidepoint(pos)

    def draw(
        self,
        surface: pygame.Surface,
        fonts: MenuFonts,
        value: bool,
        focused: bool = False,
        hovered: bool = False,
        pressed: bool = False,
        disabled: bool = False,
    ) -> None:
        if disabled:
            focused = hovered = pressed = False
        active = focused or hovered or pressed
        if disabled:
            bg = (26, 31, 41)
            border = (46, 54, 68)
            text_color = PALETTE.text_muted
            desc_color = (88, 98, 114)
        else:
            bg = (32, 39, 52) if pressed else (PALETTE.card_hover if active else PALETTE.card_bg)
            if focused:
                border = PALETTE.gold_accent
            elif hovered:
                border = PALETTE.panel_highlight
            elif value:
                border = (46, 112, 92)
            else:
                border = PALETTE.panel_border
            text_color = PALETTE.text_primary
            desc_color = PALETTE.text_secondary

        if focused and not disabled:
            glow_rect = self.rect.inflate(6, 6)
            glow = pygame.Surface((glow_rect.width, glow_rect.height), pygame.SRCALPHA)
            pygame.draw.rect(
                glow, _rgba(PALETTE.gold_accent, 46), (0, 0, glow_rect.width, glow_rect.height), border_radius=14
            )
            surface.blit(glow, glow_rect.topleft)

        radius = 10
        draw_rect = self.rect.move(0, 1) if pressed else self.rect
        pygame.draw.rect(surface, bg, draw_rect, border_radius=radius)
        pygame.draw.rect(
            surface,
            border,
            draw_rect,
            width=2 if (focused and not disabled) else 1,
            border_radius=radius,
        )
        if value and not disabled:
            pygame.draw.rect(
                surface,
                PALETTE.success_accent,
                (draw_rect.x, draw_rect.y + 14, 3, max(4, draw_rect.h - 28)),
                border_radius=2,
            )

        t_surf = fonts.body_bold.render(self.title, True, text_color)
        d_surf = fonts.caption.render(self.description, True, desc_color)
        text_x = draw_rect.x + 18
        avail = draw_rect.right - 88 - text_x
        if d_surf.get_width() > avail > 0:
            clipped = self.description
            while len(clipped) > 4 and fonts.caption.size(clipped + "…")[0] > avail:
                clipped = clipped[:-1]
            d_surf = fonts.caption.render(clipped.rstrip() + "…", True, desc_color)
        text_y = draw_rect.centery - (t_surf.get_height() + 2 + d_surf.get_height()) // 2
        surface.blit(t_surf, (text_x, text_y))
        surface.blit(d_surf, (text_x, text_y + t_surf.get_height() + 2))

        # Pill toggle switch on right.
        pill_w, pill_h = 48, 26
        pill_rect = pygame.Rect(
            draw_rect.right - pill_w - 20,
            draw_rect.centery - pill_h // 2,
            pill_w,
            pill_h,
        )
        if disabled:
            pill_col = (44, 50, 62)
        else:
            pill_col = PALETTE.success_accent if value else (56, 64, 80)
        if pressed and not disabled:
            pill_col = (max(0, pill_col[0] - 18), max(0, pill_col[1] - 18), max(0, pill_col[2] - 18))
        pygame.draw.rect(surface, pill_col, pill_rect, border_radius=pill_h // 2)
        if not disabled:
            pygame.draw.rect(
                surface,
                (
                    max(0, pill_col[0] - 30),
                    max(0, pill_col[1] - 30),
                    max(0, pill_col[2] - 30),
                ),
                pill_rect,
                width=1,
                border_radius=pill_h // 2,
            )

        knob_r = 9
        knob_x = pill_rect.right - knob_r - 4 if value else pill_rect.x + knob_r + 4
        knob_col = (182, 190, 202) if disabled else (250, 252, 255)
        pygame.draw.circle(surface, (10, 13, 18), (knob_x, pill_rect.centery + 1), knob_r)
        pygame.draw.circle(surface, knob_col, (knob_x, pill_rect.centery), knob_r)

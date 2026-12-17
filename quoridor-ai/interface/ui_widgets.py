"""Polished, mouse- and keyboard-navigable UI widgets for Quoridor AI screens."""

from dataclasses import dataclass
from pathlib import Path
import pygame

ASSETS_FONTS_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"


@dataclass(frozen=True)
class MenuPalette:
    """Cohesive dark-slate & warm-amber tabletop palette for all menus and modals."""

    bg_base: tuple[int, int, int] = (17, 21, 28)
    scrim_rgba: tuple[int, int, int, int] = (10, 13, 18, 205)
    panel_bg: tuple[int, int, int, int] = (26, 31, 41, 240)
    panel_border: tuple[int, int, int] = (58, 68, 86)
    panel_highlight: tuple[int, int, int] = (92, 106, 132)

    card_bg: tuple[int, int, int] = (34, 41, 54)
    card_hover: tuple[int, int, int] = (44, 53, 69)
    card_selected: tuple[int, int, int] = (48, 58, 76)

    primary_accent: tuple[int, int, int] = (230, 57, 70)     # Quoridor Red
    secondary_accent: tuple[int, int, int] = (58, 134, 255)  # Quoridor Blue
    gold_accent: tuple[int, int, int] = (224, 148, 72)       # Warm Wood / Gold
    success_accent: tuple[int, int, int] = (64, 196, 128)    # Active Toggle Green

    text_primary: tuple[int, int, int] = (244, 247, 252)
    text_secondary: tuple[int, int, int] = (172, 182, 198)
    text_muted: tuple[int, int, int] = (122, 133, 150)


PALETTE = MenuPalette()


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
    radius: int = 18,
    fill_rgba: tuple[int, int, int, int] = PALETTE.panel_bg,
) -> None:
    """Render a layered glassmorphic card with soft drop shadow and top bevel rim."""
    # Drop shadow
    shadow = pygame.Surface((rect.width + 16, rect.height + 16), pygame.SRCALPHA)
    pygame.draw.rect(shadow, (5, 7, 11, 145), (4, 8, rect.width + 8, rect.height + 8), border_radius=radius + 4)
    surface.blit(shadow, (rect.x - 8, rect.y - 6))

    # Translucent body
    panel = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
    pygame.draw.rect(panel, fill_rgba, (0, 0, rect.width, rect.height), border_radius=radius)
    surface.blit(panel, rect.topleft)

    # Outer border + subtle top inner highlight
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
    pygame.draw.rect(surface, (20, 24, 32), rect.move(0, 2), border_radius=6)
    pygame.draw.rect(surface, (46, 54, 68), rect, border_radius=6)
    pygame.draw.rect(surface, (82, 94, 116), rect, width=1, border_radius=6)
    surface.blit(label, (rect.centerx - label.get_width() // 2, rect.centery - label.get_height() // 2))
    return rect


class MenuButton:
    """Interactive button supporting mouse hover/click and keyboard focus."""

    def __init__(
        self,
        action_id: str,
        label: str,
        rect: pygame.Rect,
        subtitle: str = "",
        accent: tuple[int, int, int] | None = None,
        shortcut_hint: str = "",
    ) -> None:
        self.action_id = action_id
        self.label = label
        self.rect = rect
        self.subtitle = subtitle
        self.accent = accent
        self.shortcut_hint = shortcut_hint

    def hit_test(self, pos: tuple[int, int]) -> bool:
        return self.rect.collidepoint(pos)

    def draw(
        self,
        surface: pygame.Surface,
        fonts: MenuFonts,
        focused: bool = False,
        hovered: bool = False,
    ) -> None:
        active = focused or hovered
        is_primary = self.accent is not None

        if self.accent is not None:
            base_col = self.accent
            bg = (
                (min(255, base_col[0] + 22), min(255, base_col[1] + 22), min(255, base_col[2] + 22))
                if active
                else base_col
            )
            border = (255, 220, 225) if active else (
                max(0, base_col[0] - 25), max(0, base_col[1] - 25), max(0, base_col[2] - 25)
            )
        else:
            bg = PALETTE.card_hover if active else PALETTE.card_bg
            border = PALETTE.gold_accent if focused else (PALETTE.panel_highlight if hovered else PALETTE.panel_border)

        # Outer focus glow
        if focused:
            glow_rect = self.rect.inflate(8, 8)
            glow = pygame.Surface((glow_rect.width, glow_rect.height), pygame.SRCALPHA)
            glow_col = self.accent or PALETTE.gold_accent
            pygame.draw.rect(glow, (*glow_col, 65), (0, 0, glow_rect.width, glow_rect.height), border_radius=15)
            surface.blit(glow, glow_rect.topleft)

        # Subtle bottom depth ledge
        pygame.draw.rect(surface, (12, 15, 21), self.rect.move(0, 3), border_radius=12)
        pygame.draw.rect(surface, bg, self.rect, border_radius=12)
        pygame.draw.rect(surface, border, self.rect, width=2 if active else 1, border_radius=12)

        # Text layout
        lbl_surf = fonts.heading.render(self.label, True, PALETTE.text_primary)
        if self.subtitle:
            sub_surf = fonts.caption.render(self.subtitle, True, (235, 238, 245) if is_primary else PALETTE.text_secondary)
            total_h = lbl_surf.get_height() + 2 + sub_surf.get_height()
            top_y = self.rect.centery - total_h // 2
            surface.blit(lbl_surf, (self.rect.x + 22, top_y))
            surface.blit(sub_surf, (self.rect.x + 22, top_y + lbl_surf.get_height() + 2))
        else:
            surface.blit(
                lbl_surf,
                (self.rect.centerx - lbl_surf.get_width() // 2, self.rect.centery - lbl_surf.get_height() // 2),
            )

        if self.shortcut_hint:
            cap_w = max(32, fonts.keycap.size(self.shortcut_hint)[0] + 14)
            draw_keycap(surface, fonts, self.shortcut_hint, self.rect.right - cap_w - 16, self.rect.centery - 12)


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
    ) -> None:
        active = focused or hovered
        bg = PALETTE.card_hover if active else PALETTE.card_bg
        border = PALETTE.gold_accent if focused else (PALETTE.panel_highlight if hovered else PALETTE.panel_border)

        pygame.draw.rect(surface, bg, self.rect, border_radius=12)
        pygame.draw.rect(surface, border, self.rect, width=2 if active else 1, border_radius=12)

        t_surf = fonts.body_bold.render(self.title, True, PALETTE.text_primary)
        d_surf = fonts.caption.render(self.description, True, PALETTE.text_secondary)
        surface.blit(t_surf, (self.rect.x + 18, self.rect.y + 12))
        surface.blit(d_surf, (self.rect.x + 18, self.rect.y + 34))

        # Pill toggle switch on right
        pill_w, pill_h = 54, 28
        pill_rect = pygame.Rect(self.rect.right - pill_w - 20, self.rect.centery - pill_h // 2, pill_w, pill_h)
        pill_col = PALETTE.success_accent if value else (58, 66, 82)
        pygame.draw.rect(surface, pill_col, pill_rect, border_radius=pill_h // 2)

        knob_r = 10
        knob_x = pill_rect.right - knob_r - 4 if value else pill_rect.x + knob_r + 4
        pygame.draw.circle(surface, (250, 252, 255), (knob_x, pill_rect.centery), knob_r)
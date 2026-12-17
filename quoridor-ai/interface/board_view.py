"""Pygame board renderer and window branding for Quoridor AI with 3D tactile assets."""

import math
from pathlib import Path
import pygame
from interface.coords import cell_center, cell_to_rect, wall_to_rect
from interface.themes import (
    BOARD_CANVAS_SIZE,
    BOARD_ORIGIN_X,
    BOARD_ORIGIN_Y,
    CELL_SIZE,
    GRID_SIZE,
    GROOVE_SIZE,
    THEMES,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
    BoardTheme,
)

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"


def apply_window_branding(title: str = "Quoridor AI") -> None:
    """Set desktop window title and load bundled icon from assets/."""
    pygame.display.set_caption(title)
    icon_path = ASSETS_DIR / "icon.png"
    if icon_path.exists():
        try:
            icon_surface = pygame.image.load(str(icon_path))
            pygame.display.set_icon(icon_surface)
        except Exception:
            pass
    else:
        fallback = pygame.Surface((32, 32), pygame.SRCALPHA)
        pygame.draw.rect(fallback, (43, 48, 59), (0, 0, 32, 32), border_radius=6)
        pygame.draw.circle(fallback, (230, 57, 70), (11, 20), 6)
        pygame.draw.circle(fallback, (58, 134, 255), (21, 12), 6)
        pygame.display.set_icon(fallback)


def draw_path_hint(
    surface: pygame.Surface,
    path_cells: list[tuple[int, int]] | tuple[tuple[int, int], ...] | None,
    color: tuple[int, int, int],
) -> None:
    """
    Render a dashed polyline connecting cell centers along a path.
    Stateless and read-only; safely handles None, empty, or single-cell paths.
    """
    if not path_cells:
        return

    centers = [cell_center(r, c) for r, c in path_cells]

    if len(centers) == 1:
        pygame.draw.circle(surface, color, centers[0], 5)
        return

    dash_len = 8.0
    gap_len = 6.0

    for i in range(len(centers) - 1):
        x1, y1 = centers[i]
        x2, y2 = centers[i + 1]
        dx, dy = x2 - x1, y2 - y1
        seg_len = math.hypot(dx, dy)
        if seg_len == 0:
            continue

        ux, uy = dx / seg_len, dy / seg_len
        dist = 0.0
        while dist < seg_len:
            end_dist = min(dist + dash_len, seg_len)
            sx, sy = int(round(x1 + ux * dist)), int(round(y1 + uy * dist))
            ex, ey = int(round(x1 + ux * end_dist)), int(round(y1 + uy * end_dist))
            pygame.draw.line(surface, color, (sx, sy), (ex, ey), width=3)
            dist += dash_len + gap_len

    for cx, cy in centers:
        pygame.draw.circle(surface, (255, 255, 255), (cx, cy), 5)
        pygame.draw.circle(surface, color, (cx, cy), 3)


class BoardView:
    """Stateless renderer for the 9x9 Quoridor board, 3D pawns, and 3D walls."""

    def __init__(self, theme_key: str = "tabletop") -> None:
        self.theme: BoardTheme = THEMES.get(theme_key, THEMES["tabletop"])
        self._tile_cache: pygame.Surface | None = None
        self._p1_sprite: pygame.Surface | None = None
        self._p2_sprite: pygame.Surface | None = None
        self._rebuild_sprites()

    def set_theme(self, theme_key: str) -> None:
        if theme_key in THEMES and THEMES[theme_key] != self.theme:
            self.theme = THEMES[theme_key]
            self._rebuild_sprites()

    def _rebuild_sprites(self) -> None:
        """Pre-render wood-textured tile and sculpted 3D pawn sprites for fast 60 FPS blitting."""
        self._tile_cache = self._build_tile_sprite()
        self._p1_sprite = self._build_pawn_sprite(self.theme.p1_color)
        self._p2_sprite = self._build_pawn_sprite(self.theme.p2_color)

    def _build_tile_sprite(self) -> pygame.Surface:
        surf = pygame.Surface((CELL_SIZE, CELL_SIZE), pygame.SRCALPHA)
        base = self.theme.cell_color

        # Recessed bottom bevel
        dark_edge = (max(0, base[0] - 42), max(0, base[1] - 40), max(0, base[2] - 36))
        pygame.draw.rect(surf, dark_edge, (0, 2, CELL_SIZE, CELL_SIZE - 2), border_radius=7)

        # Main wooden tile surface
        face_rect = pygame.Rect(0, 0, CELL_SIZE, CELL_SIZE - 3)
        pygame.draw.rect(surf, base, face_rect, border_radius=7)

        # Subtle wood-grain streaks clipped to tile interior
        grain_surf = pygame.Surface((CELL_SIZE - 8, CELL_SIZE - 10), pygame.SRCALPHA)
        grain_col = (max(0, base[0] - 16), max(0, base[1] - 16), max(0, base[2] - 15), 75)
        for y_off, thickness in ((9, 2), (21, 1), (34, 2), (45, 1)):
            pygame.draw.line(grain_surf, grain_col, (2, y_off), (CELL_SIZE - 10, y_off), thickness)
        surf.blit(grain_surf, (4, 4))

        # Top-left warm rim highlight + inner border
        light_edge = (min(255, base[0] + 24), min(255, base[1] + 24), min(255, base[2] + 22))
        pygame.draw.line(surf, light_edge, (4, 1), (CELL_SIZE - 5, 1), width=2)
        pygame.draw.rect(surf, light_edge, face_rect, width=1, border_radius=7)
        return surf

    def _build_pawn_sprite(self, color: tuple[int, int, int]) -> pygame.Surface:
        """Render a high-contrast 3D sculpted pawn centered in a CELL_SIZE x CELL_SIZE sprite."""
        surf = pygame.Surface((CELL_SIZE, CELL_SIZE), pygame.SRCALPHA)
        cx, cy = CELL_SIZE // 2, CELL_SIZE // 2

        highlight = (min(255, color[0] + 85), min(255, color[1] + 85), min(255, color[2] + 85))
        mid_light = (min(255, color[0] + 38), min(255, color[1] + 38), min(255, color[2] + 38))
        shadow = (max(0, color[0] - 58), max(0, color[1] - 58), max(0, color[2] - 48))
        deep_shadow = (max(0, color[0] - 90), max(0, color[1] - 90), max(0, color[2] - 80))

        # 1. Ground Cast Shadow (offset bottom-right)
        pygame.draw.ellipse(surf, (14, 16, 20, 165), (cx - 16, cy + 8, 38, 17))

        # 2. Wide Sculpted Base Pedestal
        base_y = cy + 12
        base_w, base_h = 36, 13
        pygame.draw.ellipse(surf, deep_shadow, (cx - base_w // 2, base_y, base_w, base_h))
        pygame.draw.ellipse(surf, shadow, (cx - base_w // 2, base_y - 2, base_w, base_h))
        pygame.draw.ellipse(
            surf, color, (cx - (base_w - 2) // 2, base_y - 4, base_w - 2, base_h - 1)
        )
        pygame.draw.ellipse(
            surf, mid_light, (cx - (base_w - 6) // 2, base_y - 5, base_w - 6, base_h - 4)
        )

        # 3. Tapered Conical Body
        body_shadow = [
            (cx - 15, base_y + 1),
            (cx - 9, cy - 5),
            (cx + 9, cy - 5),
            (cx + 15, base_y + 1),
        ]
        pygame.draw.polygon(surf, shadow, body_shadow)

        body_main = [
            (cx - 13, base_y),
            (cx - 7, cy - 5),
            (cx + 7, cy - 5),
            (cx + 13, base_y),
        ]
        pygame.draw.polygon(surf, color, body_main)

        body_highlight = [
            (cx - 7, base_y),
            (cx - 3, cy - 5),
            (cx + 2, cy - 5),
            (cx - 1, base_y),
        ]
        pygame.draw.polygon(surf, mid_light, body_highlight)

        # 4. Sculpted Neck Collar
        neck_y = cy - 6
        pygame.draw.ellipse(surf, deep_shadow, (cx - 10, neck_y, 20, 6))
        pygame.draw.ellipse(surf, color, (cx - 9, neck_y - 1, 18, 5))
        pygame.draw.ellipse(surf, highlight, (cx - 7, neck_y - 1, 11, 2))

        # 5. Glossy Spherical Head
        head_r = 12
        head_y = cy - 17
        pygame.draw.circle(surf, deep_shadow, (cx, head_y), head_r)
        pygame.draw.circle(surf, shadow, (cx - 1, head_y - 1), head_r - 1)
        pygame.draw.circle(surf, color, (cx - 2, head_y - 2), head_r - 2)
        pygame.draw.circle(surf, mid_light, (cx - 4, head_y - 4), head_r - 5)

        # Crisp specular glint
        pygame.draw.circle(surf, (255, 255, 255), (cx - 5, head_y - 5), 3)
        return surf

    def draw(self, surface: pygame.Surface, state_snapshot: dict) -> None:
        """
        Render the board from a read-only state dictionary/object.
        Expected keys:
          - 'p1_pos': (row, col)  # Red player (goal: row 0)
          - 'p2_pos': (row, col)  # Blue player (goal: row 8)
          - 'walls': iterable of (row, col, orientation)
        """
        # 1. Outer wooden/slate frame with double bevel
        board_rect = pygame.Rect(
            BOARD_ORIGIN_X, BOARD_ORIGIN_Y, BOARD_CANVAS_SIZE, BOARD_CANVAS_SIZE
        )
        pygame.draw.rect(surface, self.theme.board_base, board_rect, border_radius=16)

        outer_rim = (
            min(255, self.theme.board_base[0] + 18),
            min(255, self.theme.board_base[1] + 18),
            min(255, self.theme.board_base[2] + 18),
        )
        pygame.draw.rect(surface, outer_rim, board_rect, width=2, border_radius=16)

        # Recessed dark playing bed
        bed_rect = board_rect.inflate(-18, -18)
        pygame.draw.rect(surface, self.theme.groove_color, bed_rect, border_radius=12)

        # 2. Goal-row edge highlights with soft ambient glow
        self._draw_goal_highlights(surface)

        # 3. 81 Pre-rendered 3D Wood Tiles
        for r in range(GRID_SIZE):
            for c in range(GRID_SIZE):
                x, y, _, _ = cell_to_rect(r, c)
                if self._tile_cache is not None:
                    surface.blit(self._tile_cache, (x, y))

        # Subtle groove intersection pegs (8x8 wall anchor dots)
        peg_color = (
            min(255, self.theme.groove_color[0] + 16),
            min(255, self.theme.groove_color[1] + 16),
            min(255, self.theme.groove_color[2] + 18),
        )
        for r in range(GRID_SIZE - 1):
            for c in range(GRID_SIZE - 1):
                x, y, w, h = cell_to_rect(r, c)
                pygame.draw.circle(
                    surface, peg_color, (x + w + GROOVE_SIZE // 2, y + h + GROOVE_SIZE // 2), 2
                )

        # 4. 3D Placed Walls
        for wall in state_snapshot.get("walls", ()):
            w_row, w_col, orientation = wall
            self._draw_3d_wall(surface, w_row, w_col, orientation)

        # 5. 3D Sculpted Pawns (Red = P1, Blue = P2)
        if "p1_pos" in state_snapshot and self._p1_sprite is not None:
            x, y, _, _ = cell_to_rect(*state_snapshot["p1_pos"])
            surface.blit(self._p1_sprite, (x, y))
        if "p2_pos" in state_snapshot and self._p2_sprite is not None:
            x, y, _, _ = cell_to_rect(*state_snapshot["p2_pos"])
            surface.blit(self._p2_sprite, (x, y))

    def draw_path_hint(
        self,
        surface: pygame.Surface,
        path_cells: list[tuple[int, int]] | tuple[tuple[int, int], ...] | None,
        color: tuple[int, int, int] | None = None,
    ) -> None:
        """Convenience method delegating to stateless draw_path_hint."""
        draw_path_hint(surface, path_cells, color or self.theme.p1_color)

    def _draw_3d_wall(
        self, surface: pygame.Surface, row: int, col: int, orientation: str
    ) -> None:
        x, y, w, h = wall_to_rect(row, col, orientation)
        depth = 4

        # 1. Cast shadow into groove
        shadow_rect = pygame.Rect(x + 2, y + depth + 1, w, h)
        pygame.draw.rect(surface, (10, 12, 16), shadow_rect, border_radius=4)

        # 2. Darker extruded side/front face
        front_rect = pygame.Rect(x, y + 2, w, h)
        dark_wood = (
            max(0, self.theme.wall_color[0] - 58),
            max(0, self.theme.wall_color[1] - 46),
            max(0, self.theme.wall_color[2] - 34),
        )
        pygame.draw.rect(surface, dark_wood, front_rect, border_radius=4)

        # 3. Top lit wood surface
        top_rect = pygame.Rect(x, y, w, h - depth)
        pygame.draw.rect(surface, self.theme.wall_color, top_rect, border_radius=4)

        # 4. Specular rim highlight
        highlight_color = (
            min(255, self.theme.wall_color[0] + 42),
            min(255, self.theme.wall_color[1] + 42),
            min(255, self.theme.wall_color[2] + 35),
        )
        pygame.draw.rect(surface, highlight_color, top_rect, width=1, border_radius=4)

    def _draw_goal_highlights(self, surface: pygame.Surface) -> None:
        x0, y0, _, _ = cell_to_rect(0, 0)
        x8, _, w8, _ = cell_to_rect(0, 8)
        total_w = (x8 + w8) - x0

        # Red goal strip + soft glow (Top)
        glow_surf = pygame.Surface((total_w + 8, 14), pygame.SRCALPHA)
        pygame.draw.rect(
            glow_surf, (*self.theme.p1_color, 55), (0, 0, total_w + 8, 14), border_radius=6
        )
        surface.blit(glow_surf, (x0 - 4, y0 - 15))

        red_bar = pygame.Rect(x0, y0 - 11, total_w, 5)
        pygame.draw.rect(surface, self.theme.p1_color, red_bar, border_radius=3)
        pygame.draw.rect(surface, (255, 165, 170), red_bar, width=1, border_radius=3)

        # Blue goal strip + soft glow (Bottom)
        _, y_bot, _, h_bot = cell_to_rect(8, 0)
        glow_surf_b = pygame.Surface((total_w + 8, 14), pygame.SRCALPHA)
        pygame.draw.rect(
            glow_surf_b, (*self.theme.p2_color, 55), (0, 0, total_w + 8, 14), border_radius=6
        )
        surface.blit(glow_surf_b, (x0 - 4, y_bot + h_bot + 1))

        blue_bar = pygame.Rect(x0, y_bot + h_bot + 6, total_w, 5)
        pygame.draw.rect(surface, self.theme.p2_color, blue_bar, border_radius=3)
        pygame.draw.rect(surface, (165, 215, 255), blue_bar, width=1, border_radius=3)


if __name__ == "__main__":
    pygame.init()
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    apply_window_branding("Quoridor AI — Board Visual Preview (3D Tactile)")
    clock = pygame.time.Clock()

    theme_keys = list(THEMES.keys())
    current_idx = 0
    board_view = BoardView(theme_keys[current_idx])

    sample_state = {
        "p1_pos": (8, 4),  # Red pawn
        "p2_pos": (0, 4),  # Blue pawn
        "walls": [
            (6, 3, "H"),
            (2, 4, "V"),
        ],
    }
    # Sample path routing cleanly around wall (6, 3, "H")
    sample_hint = [(8, 4), (7, 4), (7, 5), (6, 5), (5, 5), (5, 4)]

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_t:
                current_idx = (current_idx + 1) % len(theme_keys)
                board_view.set_theme(theme_keys[current_idx])

        screen.fill(board_view.theme.window_bg)
        board_view.draw(screen, sample_state)
        board_view.draw_path_hint(screen, sample_hint)
        pygame.display.flip()
        clock.tick(60)

    pygame.quit()
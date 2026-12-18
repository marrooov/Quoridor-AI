import math
import random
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

BOARD_CACHE_MARGIN = 26


TILE_VARIANTS = 5

# Row 0 is Red's goal row and row 8 is Blue's. They are tinted toward the
# owning player's color, muted well below 1.0 so they read as shaded wood
# rather than flat painted plastic.
GOAL_ROW_TINT = 0.22

COLUMN_LETTERS = "abcdefghi"
LABEL_FONT_SIZE = 11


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
        # Fallback generated icon
        fallback = pygame.Surface((32, 32), pygame.SRCALPHA)
        pygame.draw.rect(fallback, (43, 48, 59), (0, 0, 32, 32), border_radius=6)
        pygame.draw.circle(fallback, (230, 57, 70), (11, 20), 6)
        pygame.draw.circle(fallback, (58, 134, 255), (21, 12), 6)
        pygame.display.set_icon(fallback)


def _shift(
    color: tuple[int, int, int], dr: int, dg: int, db: int
) -> tuple[int, int, int]:
    """Brighten or darken an RGB triple without wrapping."""
    return (
        max(0, min(255, color[0] + dr)),
        max(0, min(255, color[1] + dg)),
        max(0, min(255, color[2] + db)),
    )


def _blend(
    a: tuple[int, int, int], b: tuple[int, int, int], t: float
) -> tuple[int, int, int]:
    """Linear mix of two RGB triples; `t` = 0 keeps `a`, 1 yields `b`."""
    return (
        int(round(a[0] + (b[0] - a[0]) * t)),
        int(round(a[1] + (b[1] - a[1]) * t)),
        int(round(a[2] + (b[2] - a[2]) * t)),
    )


def _dash_polyline(
    surface: pygame.Surface,
    points: list[tuple[int, int]],
    color: tuple[int, int, int] | tuple[int, int, int, int],
    dash: float,
    gap: float,
    width: int,
) -> None:
    """Draw a dashed polyline with a phase that stays continuous across
    corners, so bends do not produce a lopsided dash."""
    period = dash + gap
    travelled = 0.0

    for i in range(len(points) - 1):
        x1, y1 = points[i]
        x2, y2 = points[i + 1]
        seg_len = math.hypot(x2 - x1, y2 - y1)
        if seg_len == 0:
            continue

        steps = max(1, int(seg_len // 2))
        previous_on = None

        for step in range(steps + 1):
            t = step / steps
            px = x1 + (x2 - x1) * t
            py = y1 + (y2 - y1) * t
            on = ((travelled + seg_len * t) % period) < dash

            if on and previous_on is not None:
                pygame.draw.line(surface, color, previous_on, (px, py), width)
            previous_on = (px, py) if on else None

        travelled += seg_len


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

    # Soft glow underlay, then the crisp dashes on top.
    glow = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    _dash_polyline(glow, centers, (*color, 70), 9.0, 6.0, 6)
    surface.blit(glow, (0, 0))

    _dash_polyline(surface, centers, color, 9.0, 6.0, 3)

    # Waypoint beads mark each turn of the route. The leading cell is the
    # pawn's own square, which is already occupied, so it stays unmarked.
    for cx, cy in centers[1:]:
        pygame.draw.circle(surface, (255, 255, 255), (cx, cy), 3)
        pygame.draw.circle(surface, color, (cx, cy), 2)


class BoardView:
    """Stateless renderer for the 9x9 Quoridor board, 3D pawns, and 3D walls."""

    def __init__(self, theme_key: str = "tabletop") -> None:
        self.theme: BoardTheme = THEMES.get(theme_key, THEMES["tabletop"])
        self._board_cache: pygame.Surface | None = None
        self._tile_variants: list[pygame.Surface] = []
        self._p1_sprite: pygame.Surface | None = None
        self._p2_sprite: pygame.Surface | None = None
        # Visual-only pawn interpolation state keyed by "p1"/"p2".  It never
        # affects authoritative game state; mismatched snapshots cancel it.
        self._pawn_animations: dict[str, dict] = {}
        self._rebuild_sprites()

    def set_theme(self, theme_key: str) -> None:
        if theme_key in THEMES and THEMES[theme_key] != self.theme:
            self.theme = THEMES[theme_key]
            self._rebuild_sprites()

    # ------------------------------------------------------------------
    # Visual-only pawn movement animation
    # ------------------------------------------------------------------

    def start_pawn_animation(
        self,
        player_key: str,
        from_pos: tuple[int, int],
        to_pos: tuple[int, int],
        duration: float = 0.18,
    ) -> None:
        """Animate a pawn from ``from_pos`` to ``to_pos`` (visual only)."""
        if player_key not in ("p1", "p2"):
            return
        try:
            start = (int(from_pos[0]), int(from_pos[1]))
            end = (int(to_pos[0]), int(to_pos[1]))
        except (TypeError, ValueError, IndexError):
            return
        if start == end:
            self._pawn_animations.pop(player_key, None)
            return
        self._pawn_animations[player_key] = {
            "from": start,
            "to": end,
            "elapsed": 0.0,
            "duration": max(0.01, float(duration)),
        }

    def animate_pawn_move(
        self,
        player_key: str,
        from_pos: tuple[int, int],
        to_pos: tuple[int, int],
        duration: float = 0.18,
    ) -> None:
        """Alias for :meth:`start_pawn_animation`."""
        self.start_pawn_animation(player_key, from_pos, to_pos, duration)

    def clear_animations(self) -> None:
        self._pawn_animations.clear()

    @property
    def has_active_animation(self) -> bool:
        return bool(self._pawn_animations)

    def update(self, dt: float) -> None:
        """Advance visual animation timers; safe to call every frame."""
        if not self._pawn_animations:
            return
        step = max(0.0, float(dt))
        for key in list(self._pawn_animations):
            anim = self._pawn_animations[key]
            anim["elapsed"] += step
            if anim["elapsed"] >= anim["duration"]:
                self._pawn_animations.pop(key, None)

    def _pawn_draw_origin(
        self, player_key: str, cell: tuple[int, int]
    ) -> tuple[float, float]:
        """Top-left sprite position, interpolated while an animation is live."""
        x, y, _, _ = cell_to_rect(*cell)
        anim = self._pawn_animations.get(player_key)
        if anim is not None:
            if anim["to"] != tuple(cell):
                # Authoritative position moved elsewhere (restart/rematch, or
                # an unexpected jump): drop the stale visual animation.
                self._pawn_animations.pop(player_key, None)
            elif anim["elapsed"] < anim["duration"]:
                t = max(0.0, min(1.0, anim["elapsed"] / anim["duration"]))
                eased = 1.0 - (1.0 - t) ** 3  # smooth ease-out
                fx, fy, _, _ = cell_to_rect(*anim["from"])
                tx, ty, _, _ = cell_to_rect(*anim["to"])
                return (
                    fx + (tx - fx) * eased,
                    fy + (ty - fy) * eased,
                )
        return float(x), float(y)

    # ------------------------------------------------------------------
    # Sprite construction
    # ------------------------------------------------------------------

    def _rebuild_sprites(self) -> None:
        """Pre-render every static texture for the active theme."""
        self._tile_variants = [
            self._build_tile_sprite(seed=1000 + i) for i in range(TILE_VARIANTS)
        ]
        # Goal-row tiles: same wood grain and bevels, base shifted toward
        # the player color so the row is shaded, not filled in.
        self._goal_tile_variants = {
            "Red": [
                self._build_tile_sprite(
                    seed=2000 + i,
                    base=_blend(self.theme.cell_color, self.theme.p1_color, GOAL_ROW_TINT),
                )
                for i in range(TILE_VARIANTS)
            ],
            "Blue": [
                self._build_tile_sprite(
                    seed=3000 + i,
                    base=_blend(self.theme.cell_color, self.theme.p2_color, GOAL_ROW_TINT),
                )
                for i in range(TILE_VARIANTS)
            ],
        }
        self._p1_sprite = self._build_pawn_sprite(self.theme.p1_color)
        self._p2_sprite = self._build_pawn_sprite(self.theme.p2_color)
        self._board_cache = self._build_board_cache()

    def _build_tile_sprite(
        self, seed: int, base: tuple[int, int, int] | None = None
    ) -> pygame.Surface:
        """One clean tile: flat face, a thin lit rim and a shallow lower edge.

        ``seed`` only nudges the face tone by a hair so the grid does not look
        perfectly synthetic; there is no grain or heavy bevel any more.
        """
        rng = random.Random(seed)
        surf = pygame.Surface((CELL_SIZE, CELL_SIZE), pygame.SRCALPHA)
        base = base if base is not None else self.theme.cell_color
        jitter = rng.randint(-3, 3)
        base = _shift(base, jitter, jitter, jitter)

        radius = 8
        edge = _shift(base, -42, -42, -38)
        rim = _shift(base, 14, 14, 12)

        # Shallow extruded lower edge (2px) for a hint of depth.
        pygame.draw.rect(surf, edge, (0, 2, CELL_SIZE, CELL_SIZE - 2), border_radius=radius)

        # Flat face with a very soft vertical falloff.
        face = pygame.Rect(0, 0, CELL_SIZE, CELL_SIZE - 2)
        pygame.draw.rect(surf, base, face, border_radius=radius)
        falloff = pygame.Surface((CELL_SIZE, CELL_SIZE), pygame.SRCALPHA)
        for i in range(CELL_SIZE // 2):
            alpha = int(16 * (i / (CELL_SIZE // 2)))
            y = CELL_SIZE // 2 + i - 2
            pygame.draw.line(falloff, (0, 0, 0, alpha), (2, y), (CELL_SIZE - 3, y), 1)
        mask = pygame.Surface((CELL_SIZE, CELL_SIZE), pygame.SRCALPHA)
        pygame.draw.rect(mask, (255, 255, 255, 255), face, border_radius=radius)
        falloff.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        surf.blit(falloff, (0, 0))

        # Single-pixel lit rim along the top edge only.
        pygame.draw.line(surf, rim, (radius, 1), (CELL_SIZE - radius - 1, 1), 1)

        return surf

    def _build_pawn_sprite(self, color: tuple[int, int, int]) -> pygame.Surface:
        """Render a high-contrast 3D sculpted pawn centered in a CELL_SIZE sprite."""
        surf = pygame.Surface((CELL_SIZE, CELL_SIZE), pygame.SRCALPHA)
        cx, cy = CELL_SIZE // 2, CELL_SIZE // 2

        highlight = _shift(color, 92, 92, 92)
        mid_light = _shift(color, 42, 42, 42)
        shadow = _shift(color, -60, -60, -50)
        deep_shadow = _shift(color, -96, -96, -86)

        # 1. Soft ground cast shadow, built from stacked translucent ellipses
        #    so the edge fades instead of ending abruptly.
        for grow, alpha in ((6, 34), (4, 46), (2, 62), (0, 84)):
            pygame.draw.ellipse(
                surf,
                (12, 14, 18, alpha),
                (cx - 18 + grow // 2, cy + 9 + grow // 2, 40 - grow, 18 - grow // 2),
            )

        # 2. Wide sculpted base pedestal.
        base_y = cy + 13
        base_w, base_h = 40, 14
        pygame.draw.ellipse(surf, deep_shadow, (cx - base_w // 2, base_y, base_w, base_h))
        pygame.draw.ellipse(surf, shadow, (cx - base_w // 2, base_y - 2, base_w, base_h))
        pygame.draw.ellipse(
            surf, color, (cx - (base_w - 2) // 2, base_y - 4, base_w - 2, base_h - 1)
        )
        pygame.draw.ellipse(
            surf, mid_light, (cx - (base_w - 8) // 2, base_y - 5, base_w - 8, base_h - 5)
        )

        # 3. Tapered conical body.
        pygame.draw.polygon(
            surf,
            shadow,
            [(cx - 16, base_y + 1), (cx - 10, cy - 6), (cx + 10, cy - 6), (cx + 16, base_y + 1)],
        )
        pygame.draw.polygon(
            surf,
            color,
            [(cx - 14, base_y), (cx - 8, cy - 6), (cx + 8, cy - 6), (cx + 14, base_y)],
        )
        pygame.draw.polygon(
            surf,
            mid_light,
            [(cx - 8, base_y), (cx - 4, cy - 6), (cx + 1, cy - 6), (cx - 2, base_y)],
        )

        # 4. Sculpted neck collar.
        neck_y = cy - 7
        pygame.draw.ellipse(surf, deep_shadow, (cx - 11, neck_y, 22, 7))
        pygame.draw.ellipse(surf, color, (cx - 10, neck_y - 1, 20, 6))
        pygame.draw.ellipse(surf, highlight, (cx - 8, neck_y - 1, 12, 2))

        # 5. Glossy spherical head with a specular glint.
        head_r = 13
        head_y = cy - 16
        pygame.draw.circle(surf, deep_shadow, (cx, head_y), head_r)
        pygame.draw.circle(surf, shadow, (cx - 1, head_y - 1), head_r - 1)
        pygame.draw.circle(surf, color, (cx - 2, head_y - 2), head_r - 2)
        pygame.draw.circle(surf, mid_light, (cx - 4, head_y - 4), head_r - 6)
        pygame.draw.circle(surf, (255, 255, 255), (cx - 6, head_y - 6), 3)
        pygame.draw.circle(surf, (255, 255, 255, 150), (cx + 3, head_y + 4), 2)
        return surf

    def _build_board_cache(self) -> pygame.Surface:
        """Pre-render the frame, bed, tiles (incl. tinted goal rows) and pegs once."""
        margin = BOARD_CACHE_MARGIN
        side = BOARD_CANVAS_SIZE + 2 * margin
        surf = pygame.Surface((side, side), pygame.SRCALPHA)
        theme = self.theme

        def to_cache(x: int, y: int) -> tuple[int, int]:
            """Window coordinates -> cache coordinates.

            `cell_to_rect()` already folds in BOARD_ORIGIN_*, so it is
            subtracted here before the cache margin is applied.
            """
            return (x - BOARD_ORIGIN_X + margin, y - BOARD_ORIGIN_Y + margin)

        board_rect = pygame.Rect(0, 0, BOARD_CANVAS_SIZE, BOARD_CANVAS_SIZE).move(margin, margin)

        # --- Ambient drop shadow spilling outside the frame ---
        for i in range(7, 0, -1):
            ring = board_rect.inflate(i * 4, i * 4)
            layer = pygame.Surface((ring.w, ring.h), pygame.SRCALPHA)
            pygame.draw.rect(
                layer,
                (0, 0, 0, 5 * (8 - i)),
                layer.get_rect(),
                border_radius=20 + i * 3,
            )
            surf.blit(layer, ring.topleft)

        # --- Raised frame with a double bevel ---
        pygame.draw.rect(surf, theme.board_base, board_rect, border_radius=18)
        pygame.draw.rect(
            surf, _shift(theme.board_base, 22, 22, 24), board_rect, width=2, border_radius=18
        )
        pygame.draw.rect(
            surf,
            _shift(theme.board_base, -14, -14, -14),
            board_rect.inflate(-5, -5),
            width=1,
            border_radius=15,
        )

        # --- Recessed playing bed with an inner shadow lip ---
        bed = board_rect.inflate(-18, -18)
        pygame.draw.rect(surf, theme.groove_color, bed, border_radius=12)
        lip = pygame.Surface((bed.w, bed.h), pygame.SRCALPHA)
        pygame.draw.rect(lip, (0, 0, 0, 78), lip.get_rect(), width=7, border_radius=12)
        surf.blit(lip, bed.topleft)

        # --- Per-tile contact shadow, cast into the grooves ---
        shadows = pygame.Surface((side, side), pygame.SRCALPHA)
        for r in range(GRID_SIZE):
            for c in range(GRID_SIZE):
                x, y, w, h = cell_to_rect(r, c)
                tx, ty = to_cache(x, y)
                pygame.draw.rect(
                    shadows,
                    (0, 0, 0, 60),
                    (tx + 1, ty + 3, w, h - 1),
                    border_radius=8,
                )
        surf.blit(shadows, (0, 0))

        # --- The 81 wood tiles (goal rows shaded toward the owner's color) ---
        for r in range(GRID_SIZE):
            if r == 0:
                variants = self._goal_tile_variants["Red"]
            elif r == GRID_SIZE - 1:
                variants = self._goal_tile_variants["Blue"]
            else:
                variants = self._tile_variants

            for c in range(GRID_SIZE):
                x, y, _, _ = cell_to_rect(r, c)
                variant = variants[(r * 3 + c * 5) % len(variants)]
                surf.blit(variant, to_cache(x, y))

        # --- Groove intersection pegs (wall anchor affordance) ---
        peg_color = _shift(theme.groove_color, 12, 12, 14)
        for r in range(GRID_SIZE - 1):
            for c in range(GRID_SIZE - 1):
                x, y, w, h = cell_to_rect(r, c)
                tx, ty = to_cache(x, y)
                cx = tx + w + GROOVE_SIZE // 2
                cy = ty + h + GROOVE_SIZE // 2
                pygame.draw.circle(surf, peg_color, (cx, cy), 2)

        self._draw_coordinate_labels(surf, to_cache, board_rect)

        return surf

    def _label_font(self) -> pygame.font.Font:
        if not pygame.font.get_init():
            pygame.font.init()
        font_path = ASSETS_DIR / "fonts" / "Inter-Bold.ttf"
        if font_path.exists():
            try:
                return pygame.font.Font(str(font_path), LABEL_FONT_SIZE)
            except Exception:
                pass
        return pygame.font.SysFont(["segoeui", "arial"], LABEL_FONT_SIZE, bold=True)

    def _draw_coordinate_labels(self, surf, to_cache, board_rect: pygame.Rect) -> None:
        """Small column letters (a-i) above the frame and row numbers (0-8)
        to its left, matching the move-history notation."""
        font = self._label_font()
        color = self.theme.label_color
        gap = BOARD_CACHE_MARGIN // 2
        for c in range(GRID_SIZE):
            x, y, w, _ = cell_to_rect(0, c)
            tx, _ = to_cache(x, y)
            text = font.render(COLUMN_LETTERS[c], True, color)
            surf.blit(text, text.get_rect(center=(tx + w // 2, board_rect.top - gap)))
        for r in range(GRID_SIZE):
            x, y, _, h = cell_to_rect(r, 0)
            _, ty = to_cache(x, y)
            text = font.render(str(r), True, color)
            surf.blit(text, text.get_rect(center=(board_rect.left - gap, ty + h // 2)))

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------

    def draw(self, surface: pygame.Surface, state_snapshot: dict) -> None:
        """
        Render the board from a read-only state dictionary/object.
        Expected keys:
          - 'p1_pos': (row, col)  # Red player (goal: row 0)
          - 'p2_pos': (row, col)  # Blue player (goal: row 8)
          - 'walls': iterable of (row, col, orientation)
        """
        if self._board_cache is None:
            self._rebuild_sprites()

        margin = BOARD_CACHE_MARGIN
        assert self._board_cache is not None
        surface.blit(
            self._board_cache, (BOARD_ORIGIN_X - margin, BOARD_ORIGIN_Y - margin)
        )

        # 3D placed walls
        for wall in state_snapshot.get("walls", ()):
            w_row, w_col, orientation = wall
            self._draw_3d_wall(surface, w_row, w_col, orientation)

        # 3D sculpted pawns (Red = P1, Blue = P2), with optional visual
        # interpolation between confirmed cell positions.
        if "p1_pos" in state_snapshot and self._p1_sprite is not None:
            cell = tuple(state_snapshot["p1_pos"])
            px, py = self._pawn_draw_origin("p1", cell)
            surface.blit(self._p1_sprite, (int(round(px)), int(round(py))))
        if "p2_pos" in state_snapshot and self._p2_sprite is not None:
            cell = tuple(state_snapshot["p2_pos"])
            px, py = self._pawn_draw_origin("p2", cell)
            surface.blit(self._p2_sprite, (int(round(px)), int(round(py))))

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

        top_face = pygame.Rect(x, y, w, h - depth)
        front_face = pygame.Rect(x, y + depth - 1, w, h - depth + 1)
        dark_wood = _shift(self.theme.wall_color, -62, -50, -38)
        light_wood = _shift(self.theme.wall_color, 46, 46, 38)

        # 1. Cast shadow into the groove.
        shadow = pygame.Surface((w + 8, h + 8), pygame.SRCALPHA)
        pygame.draw.rect(shadow, (8, 10, 14, 120), (3, 5, w + 2, h + 2), border_radius=6)
        surface.blit(shadow, (x - 4, y - 4))

        # 2. Extruded front/side face. The radius is half the short edge, so
        #    the plank gets milled, pill-shaped ends without extra shapes
        #    poking outside its bounds.
        pygame.draw.rect(
            surface,
            dark_wood,
            front_face,
            border_radius=min(front_face.w, front_face.h) // 2,
        )

        # 3. Top lit wood surface.
        top_radius = min(top_face.w, top_face.h) // 2
        pygame.draw.rect(surface, self.theme.wall_color, top_face, border_radius=top_radius)

        # 4. Grain streaks + a specular rim along the leading edge.
        grain = pygame.Surface((w, h), pygame.SRCALPHA)
        if orientation.upper() == "V":
            for offset in (4, 8):
                pygame.draw.line(grain, (*dark_wood, 95), (offset, 8), (offset, h - 12), 1)
            pygame.draw.line(grain, (*light_wood, 210), (3, 8), (3, h - 12), 1)
        else:
            for offset in (3, 6):
                pygame.draw.line(grain, (*dark_wood, 95), (10, offset), (w - 12, offset), 1)
            pygame.draw.line(grain, (*light_wood, 210), (10, 2), (w - 12, 2), 1)
        surface.blit(grain, (x, y))

        pygame.draw.rect(
            surface, light_wood, top_face, width=1, border_radius=top_radius
        )

if __name__ == "__main__":
    pygame.init()
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    apply_window_branding("Quoridor AI — Board Visual Preview (3D Tactile)")
    clock = pygame.time.Clock()

    theme_keys = list(THEMES.keys())
    current_idx = 0
    board_view = BoardView(theme_keys[current_idx])

    sample_state = {
        "p1_pos": (7, 4),  # Red pawn
        "p2_pos": (1, 4),  # Blue pawn
        "walls": [
            (6, 3, "H"),
            (3, 4, "V"),
            (2, 2, "H"),
        ],
    }
    # Sample path routing legally around the placed walls and ending on
    # Red's goal row (row 0).
    sample_hint = [
        (7, 4), (7, 3), (7, 2), (6, 2), (5, 2),
        (4, 2), (3, 2), (3, 1), (2, 1), (1, 1), (0, 1),
    ]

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
        board_view.draw_path_hint(screen, sample_hint, board_view.theme.p1_color)
        pygame.display.flip()
        clock.tick(60)

    pygame.quit()

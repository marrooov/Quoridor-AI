"""GUI rendering and coordinate translation layer for Quoridor AI."""

from interface.board_view import BoardView, apply_window_branding, draw_path_hint
from interface.coords import (
    cell_center,
    cell_to_rect,
    screen_to_cell,
    screen_to_wall_anchor,
    wall_to_rect,
)
from interface.themes import (
    SIDEBAR_PAD,
    SIDEBAR_W,
    SIDEBAR_X,
    THEMES,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
    BoardTheme,
)

__all__ = [
    "BoardTheme",
    "BoardView",
    "SIDEBAR_PAD",
    "SIDEBAR_W",
    "SIDEBAR_X",
    "THEMES",
    "WINDOW_HEIGHT",
    "WINDOW_WIDTH",
    "apply_window_branding",
    "cell_center",
    "cell_to_rect",
    "draw_path_hint",
    "screen_to_cell",
    "screen_to_wall_anchor",
    "wall_to_rect",
]
from dataclasses import dataclass

WINDOW_WIDTH = 1180
WINDOW_HEIGHT = 860
BOARD_CANVAS_SIZE = 680  # Square 680x680 area on the left side of the window
BOARD_ORIGIN_X = 40
BOARD_ORIGIN_Y = 40

SIDEBAR_X = 744          # BOARD_ORIGIN_X (40) + BOARD_CANVAS_SIZE (680) + 24 gap
SIDEBAR_W = 404
SIDEBAR_PAD = 20

GRID_SIZE = 9
CELL_SIZE = 60
GROOVE_SIZE = 12
BOARD_PADDING = 22  # Outer border around the 9x9 grid


@dataclass(frozen=True)
class BoardTheme:
    name: str
    window_bg: tuple[int, int, int]
    board_base: tuple[int, int, int]
    groove_color: tuple[int, int, int]
    cell_color: tuple[int, int, int]
    cell_hover: tuple[int, int, int]
    p1_color: tuple[int, int, int]        # Red (starts bottom row 8 -> goal row 0)
    p2_color: tuple[int, int, int]        # Blue (starts top row 0 -> goal row 8)
    pawn_ring: tuple[int, int, int]
    wall_color: tuple[int, int, int]
    wall_border: tuple[int, int, int]
    label_color: tuple[int, int, int] = (120, 128, 142)


THEMES: dict[str, BoardTheme] = {
    "tabletop": BoardTheme(
        name="Modern Tabletop",
        window_bg=(30, 34, 41),
        board_base=(43, 48, 59),
        groove_color=(33, 37, 46),
        cell_color=(232, 227, 215),
        cell_hover=(218, 208, 186),
        p1_color=(230, 57, 70),       # Red
        p2_color=(58, 134, 255),      # Blue
        pawn_ring=(255, 255, 255),
        wall_color=(217, 119, 54),
        wall_border=(168, 84, 28),
    ),
    "midnight": BoardTheme(
        name="Midnight Slate",
        window_bg=(18, 20, 23),
        board_base=(28, 32, 39),
        groove_color=(20, 23, 28),
        cell_color=(45, 52, 64),
        cell_hover=(62, 72, 88),
        p1_color=(255, 89, 94),       # Red
        p2_color=(66, 165, 245),      # Blue
        pawn_ring=(240, 244, 248),
        wall_color=(244, 162, 97),
        wall_border=(199, 125, 65),
    ),
}
from interface.themes import (
    BOARD_ORIGIN_X,
    BOARD_ORIGIN_Y,
    BOARD_PADDING,
    CELL_SIZE,
    GRID_SIZE,
    GROOVE_SIZE,
)

STEP = CELL_SIZE + GROOVE_SIZE  


def cell_to_rect(row: int, col: int) -> tuple[int, int, int, int]:
    x = BOARD_ORIGIN_X + BOARD_PADDING + col * STEP
    y = BOARD_ORIGIN_Y + BOARD_PADDING + row * STEP
    return (x, y, CELL_SIZE, CELL_SIZE)


def cell_center(row: int, col: int) -> tuple[int, int]:
    x, y, w, h = cell_to_rect(row, col)
    return (x + w // 2, y + h // 2)


def screen_to_cell(x: int, y: int) -> tuple[int, int] | None:
    rel_x = x - (BOARD_ORIGIN_X + BOARD_PADDING)
    rel_y = y - (BOARD_ORIGIN_Y + BOARD_PADDING)
    if rel_x < 0 or rel_y < 0:
        return None

    col, rem_x = divmod(rel_x, STEP)
    row, rem_y = divmod(rel_y, STEP)

    if 0 <= row < GRID_SIZE and 0 <= col < GRID_SIZE:
        if rem_x < CELL_SIZE and rem_y < CELL_SIZE:
            return (int(row), int(col))
    return None


def wall_to_rect(row: int, col: int, orientation: str) -> tuple[int, int, int, int]:
    wall_length = 2 * CELL_SIZE + GROOVE_SIZE
    cell_x, cell_y, _, _ = cell_to_rect(row, col)

    if orientation.upper() == "H":
        wx = cell_x
        wy = cell_y + CELL_SIZE
        return (wx, wy, wall_length, GROOVE_SIZE)
    elif orientation.upper() == "V":
        wx = cell_x + CELL_SIZE
        wy = cell_y
        return (wx, wy, GROOVE_SIZE, wall_length)
    else:
        raise ValueError(f"Invalid wall orientation: {orientation!r}")


def screen_to_wall_anchor(x: int, y: int) -> tuple[int, int] | None:

    rel_x = x - (BOARD_ORIGIN_X + BOARD_PADDING)
    rel_y = y - (BOARD_ORIGIN_Y + BOARD_PADDING)
    total_grid = GRID_SIZE * CELL_SIZE + (GRID_SIZE - 1) * GROOVE_SIZE

    if not (0 <= rel_x <= total_grid and 0 <= rel_y <= total_grid):
        return None

    anchor_col = round((rel_x - CELL_SIZE - GROOVE_SIZE / 2) / STEP)
    anchor_row = round((rel_y - CELL_SIZE - GROOVE_SIZE / 2) / STEP)

    if 0 <= anchor_row <= 7 and 0 <= anchor_col <= 7:
        return (int(anchor_row), int(anchor_col))
    return None
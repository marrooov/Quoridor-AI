BOARD_ROWS = 9
BOARD_COLS = 9
MIN_INDEX = 0
MAX_INDEX = 8

EMPTY_CELL = 0


def create_board() -> list[list[int]]:
    return [[EMPTY_CELL for _ in range(BOARD_COLS)] for _ in range(BOARD_ROWS)]


def is_valid_position(row: int, col: int) -> bool:
    if not (isinstance(row, int) and isinstance(col, int)):
        return False
    if isinstance(row, bool) or isinstance(col, bool):
        return False
    return (MIN_INDEX <= row <= MAX_INDEX) and (MIN_INDEX <= col <= MAX_INDEX)
from game.board import is_valid_position


DIRECTIONS = [
    (-1, 0),  # Up
    (1, 0),   # Down
    (0, -1),  # Left
    (0, 1)    # Right
]


def get_opponent(player):
    return "Blue" if player == "Red" else "Red"


def is_wall_blocking(state, start, end):
    """Check whether a wall blocks two adjacent cells."""

    r1, c1 = start
    r2, c2 = end

    horizontal = state["walls"]["horizontal"]
    vertical = state["walls"]["vertical"]

    if c1 == c2 and abs(r1 - r2) == 1:
        row = min(r1, r2)

        return (
            (row, c1) in horizontal
            or (row, c1 - 1) in horizontal
        )

    if r1 == r2 and abs(c1 - c2) == 1:
        col = min(c1, c2)

        return (
            (r1, col) in vertical
            or (r1 - 1, col) in vertical
        )

    return False


def can_step(state, start, end):
    """Check board boundaries and wall restrictions."""

    return (
        is_valid_position(*start)
        and is_valid_position(*end)
        and abs(start[0] - end[0])
            + abs(start[1] - end[1]) == 1
        and not is_wall_blocking(state, start, end)
    )


def get_jump_moves(state, player=None):
    """Return legal straight and diagonal jump moves."""

    if player is None:
        player = state["current_player"]

    if state["status"] != "active":
        return []

    opponent = get_opponent(player)

    current = state["players"][player]["position"]
    enemy = state["players"][opponent]["position"]

    dr = enemy[0] - current[0]
    dc = enemy[1] - current[1]

    # Opponent must be directly adjacent.
    if abs(dr) + abs(dc) != 1:
        return []

    # Cannot jump over a wall between the pawns.
    if not can_step(state, current, enemy):
        return []

    # Try a straight jump first.
    behind = (enemy[0] + dr, enemy[1] + dc)

    if can_step(state, enemy, behind):
        return [behind]

    # Straight jump unavailable: try diagonal jumps.
    diagonal_moves = []

    if dr != 0:
        side_directions = [(0, -1), (0, 1)]
    else:
        side_directions = [(-1, 0), (1, 0)]

    for sr, sc in side_directions:
        destination = (
            enemy[0] + sr,
            enemy[1] + sc
        )

        if can_step(state, enemy, destination):
            diagonal_moves.append(destination)

    return diagonal_moves


def get_legal_moves(state, player=None):
    """Return every legal destination for a pawn."""

    if player is None:
        player = state["current_player"]

    if state["status"] != "active":
        return []

    opponent = get_opponent(player)

    current = state["players"][player]["position"]
    enemy = state["players"][opponent]["position"]

    legal_moves = []

    for dr, dc in DIRECTIONS:
        destination = (
            current[0] + dr,
            current[1] + dc
        )

        if not can_step(state, current, destination):
            continue

        if destination == current:
            continue

        if destination == enemy:
            legal_moves.extend(
                get_jump_moves(state, player)
            )
        else:
            legal_moves.append(destination)

    return legal_moves


def is_move_valid(state, destination, player=None):
    """Validate a requested pawn destination."""

    return destination in get_legal_moves(state, player)
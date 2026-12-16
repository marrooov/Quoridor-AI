"""Wall representation, validation and placement.

WALL CONVENTION (shared by the whole team)
------------------------------------------
A wall is identified by (row, col, orientation).
row and col are the wall's ANCHOR and both range from 0 to 7.

The anchor is the intersection point at the bottom-right corner of cell
(row, col), i.e. the point shared by these four cells:

        (row, col)     (row, col+1)
        (row+1, col)   (row+1, col+1)

HORIZONTAL wall at (r, c) blocks exactly two passages (vertical moves):
    (r, c)   <-> (r+1, c)
    (r, c+1) <-> (r+1, c+1)

VERTICAL wall at (r, c) blocks exactly two passages (horizontal moves):
    (r, c)   <-> (r, c+1)
    (r+1, c) <-> (r+1, c+1)

Storage inside the game state (same as game_state.py):
    state["walls"]["horizontal"] -> list of (row, col)
    state["walls"]["vertical"]   -> list of (row, col)

Invalid placements:
    - orientation not horizontal/vertical, or anchor outside 0..7
    - the player has no walls remaining (or game is not active)
    - same wall already exists
    - OVERLAP: same orientation, neighbouring anchor
        horizontal: (r, c-1) or (r, c+1)
        vertical:   (r-1, c) or (r+1, c)
    - CROSSING: other orientation at the same anchor (r, c)

NOTE: checking that a wall does not cut off every route to the goal is NOT
done here. It belongs to the legal-action layer, using ai.pathfinding.
"""

HORIZONTAL = "horizontal"
VERTICAL = "vertical"
ORIENTATIONS = (HORIZONTAL, VERTICAL)

MIN_ANCHOR = 0
MAX_ANCHOR = 7


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def is_anchor_in_range(row, col):
    return (
        _is_int(row)
        and _is_int(col)
        and MIN_ANCHOR <= row <= MAX_ANCHOR
        and MIN_ANCHOR <= col <= MAX_ANCHOR
    )


def wall_edges(row, col, orientation):
    """Return the two passages (edges) blocked by one wall."""

    if orientation == HORIZONTAL:
        return [
            ((row, col), (row + 1, col)),
            ((row, col + 1), (row + 1, col + 1)),
        ]

    if orientation == VERTICAL:
        return [
            ((row, col), (row, col + 1)),
            ((row + 1, col), (row + 1, col + 1)),
        ]

    raise ValueError(f"Invalid orientation: {orientation!r}")


def get_blocked_edges(state):
    """Return a set of all blocked passages.

    Each passage is a frozenset({cell_a, cell_b}), so direction
    does not matter.
    """

    blocked = set()

    for orientation in ORIENTATIONS:
        for row, col in state["walls"][orientation]:
            for a, b in wall_edges(row, col, orientation):
                blocked.add(frozenset((a, b)))

    return blocked


def is_wall_placement_valid(state, row, col, orientation, player=None):
    """Check a wall placement (without checking route preservation)."""

    if player is None:
        player = state["current_player"]

    if state["status"] != "active":
        return False

    if orientation not in ORIENTATIONS:
        return False

    if not is_anchor_in_range(row, col):
        return False

    if player not in state["players"]:
        return False

    if state["players"][player]["walls_remaining"] <= 0:
        return False

    walls = state["walls"]

    # Same wall already placed.
    if (row, col) in walls[orientation]:
        return False

    # Overlap with a wall of the same orientation.
    if orientation == HORIZONTAL:
        neighbours = [(row, col - 1), (row, col + 1)]
    else:
        neighbours = [(row - 1, col), (row + 1, col)]

    if any(n in walls[orientation] for n in neighbours):
        return False

    # Crossing: other orientation at the same anchor.
    other = VERTICAL if orientation == HORIZONTAL else HORIZONTAL

    if (row, col) in walls[other]:
        return False

    return True


def place_wall(state, row, col, orientation, player=None):
    """Place a wall and consume one wall from the player.

    Modifies `state` in place and returns it.
    Raises ValueError if the placement is invalid.
    """

    if player is None:
        player = state["current_player"]

    if not is_wall_placement_valid(state, row, col, orientation, player):
        raise ValueError(
            f"Invalid wall placement: {(row, col, orientation)} "
            f"for player {player}"
        )

    state["walls"][orientation].append((row, col))
    state["players"][player]["walls_remaining"] -= 1

    return state
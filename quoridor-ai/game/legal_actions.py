"""Legal action generation for Quoridor.

Wall legality is checked without copying the whole state: wall sets are
mutated in place for the route test and always restored, and the route check
is skipped when a wall touches neither player's current shortest path.
"""

from ai.pathfinding import shortest_distance, shortest_path_edges
from game.movement import get_legal_moves
from game.wall_manager import (
    HORIZONTAL,
    ORIENTATIONS,
    VERTICAL,
)

_GOAL_ROWS = {"Red": 0, "Blue": 8}


def get_legal_actions(state, player=None):
    """
    Return all legal actions for the selected player.

    Move format:
        {"type": "move", "destination": (row, col)}

    Wall format:
        {
            "type": "wall",
            "row": row,
            "col": col,
            "orientation": "horizontal" or "vertical"
        }

    The original game state is never modified.
    """

    if player is None:
        player = state["current_player"]

    if state["status"] != "active":
        return []

    if player not in state["players"]:
        return []

    if player != state["current_player"]:
        return []

    legal_actions = [
        {"type": "move", "destination": destination}
        for destination in get_legal_moves(state, player)
    ]

    # 2. Generate all possible wall placements.
    if state["players"][player]["walls_remaining"] <= 0:
        return legal_actions

    walls = state["walls"]
    horizontal_list = walls["horizontal"]
    vertical_list = walls["vertical"]
    hset = set(horizontal_list)
    vset = set(vertical_list)

    red = state["players"]["Red"]["position"]
    blue = state["players"]["Blue"]["position"]
    red_start = (int(red[0]), int(red[1]))
    blue_start = (int(blue[0]), int(blue[1]))

    # One shortest path per side: a wall that touches neither path cannot
    # cut either player off, so the expensive re-check can be skipped.
    red_edges = shortest_path_edges(red_start[0], red_start[1], 0, hset, vset)
    blue_edges = shortest_path_edges(blue_start[0], blue_start[1], 8, hset, vset)
    red_disconnected = red_edges is None
    blue_disconnected = blue_edges is None
    red_edges = red_edges or set()
    blue_edges = blue_edges or set()

    def edge(a, b):
        return (a, b) if a < b else (b, a)

    for row in range(8):
        for col in range(8):
            for orientation in ORIENTATIONS:
                if orientation == HORIZONTAL:
                    wall = (row, col)
                    if (
                        wall in hset
                        or (row, col - 1) in hset
                        or (row, col + 1) in hset
                        or wall in vset
                    ):
                        continue
                    target_set = hset
                    # Horizontal wall blocks vertical passages under it.
                    e1 = edge(row * 9 + col, (row + 1) * 9 + col)
                    e2 = edge(row * 9 + col + 1, (row + 1) * 9 + col + 1)
                else:
                    wall = (row, col)
                    if (
                        wall in vset
                        or (row - 1, col) in vset
                        or (row + 1, col) in vset
                        or wall in hset
                    ):
                        continue
                    target_set = vset
                    # Vertical wall blocks horizontal passages beside it.
                    e1 = edge(row * 9 + col, row * 9 + col + 1)
                    e2 = edge((row + 1) * 9 + col, (row + 1) * 9 + col + 1)

                touches_red = (
                    red_disconnected or e1 in red_edges or e2 in red_edges
                )
                touches_blue = (
                    blue_disconnected or e1 in blue_edges or e2 in blue_edges
                )
                if not touches_red and not touches_blue:
                    legal_actions.append({
                        "type": "wall",
                        "row": row,
                        "col": col,
                        "orientation": orientation,
                    })
                    continue

                target_set.add(wall)
                try:
                    if touches_red and shortest_distance(
                        red_start[0], red_start[1], 0, hset, vset
                    ) is None:
                        continue
                    if touches_blue and shortest_distance(
                        blue_start[0], blue_start[1], 8, hset, vset
                    ) is None:
                        continue
                finally:
                    target_set.discard(wall)

                legal_actions.append({
                    "type": "wall",
                    "row": row,
                    "col": col,
                    "orientation": orientation,
                })

    return legal_actions

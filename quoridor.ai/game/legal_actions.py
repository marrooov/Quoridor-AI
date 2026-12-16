
from ai.pathfinding import find_shortest_path
from game.game_state import copy_state
from game.movement import get_legal_moves
from game.wall_manager import (
    ORIENTATIONS,
    is_wall_placement_valid,
    place_wall,
)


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

    legal_actions = []

    # 1. Generate all legal pawn moves.
    for destination in get_legal_moves(state, player):
        legal_actions.append({
            "type": "move",
            "destination": destination,
        })

    # 2. Generate all possible wall placements.
    if state["players"][player]["walls_remaining"] <= 0:
        return legal_actions

    for row in range(8):
        for col in range(8):
            for orientation in ORIENTATIONS:

                # Check basic wall placement rules.
                if not is_wall_placement_valid(
                    state, row, col, orientation, player
                ):
                    continue

                # Test the wall on a temporary state.
                temp_state = copy_state(state)

                place_wall(
                    temp_state, row, col, orientation, player
                )

                # Both players must still have a path to their goals.
                red_path = find_shortest_path(temp_state, "Red")
                blue_path = find_shortest_path(temp_state, "Blue")

                if red_path is None or blue_path is None:
                    continue

                legal_actions.append({
                    "type": "wall",
                    "row": row,
                    "col": col,
                    "orientation": orientation,
                })

    return legal_actions

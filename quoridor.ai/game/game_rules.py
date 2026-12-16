"""Central action validation and official win / route rules.

ACTION FORMAT (shared by the whole team)
----------------------------------------
Move: {"type": "move", "destination": (row, col)}
Wall: {"type": "wall", "row": r, "col": c, "orientation": "horizontal"|"vertical"}

validate_action never modifies the real state: wall route checks are done
on a temporary copy.
"""

from ai.pathfinding import find_shortest_path
from game.game_state import copy_state
from game.movement import is_move_valid
from game.wall_manager import is_wall_placement_valid, place_wall

MOVE = "move"
WALL = "wall"

TARGET_ROWS = {
    "Red": 0,
    "Blue": 8,
}


def has_route_for_both(state):
    """True if both Red and Blue still have a path to their goal row."""

    return (
        find_shortest_path(state, "Red") is not None
        and find_shortest_path(state, "Blue") is not None
    )


def is_wall_action_valid(state, player, row, col, orientation):
    """Wall placement rules + route preservation (on a temporary state)."""

    if not is_wall_placement_valid(state, row, col, orientation, player):
        return False

    temp = copy_state(state)
    place_wall(temp, row, col, orientation, player)

    return has_route_for_both(temp)


def validate_action(state, player, action):
    """Return True if `action` is legal for `player`, else False.

    Never modifies `state`.
    """

    if not isinstance(action, dict):
        return False

    if state["status"] != "active":
        return False

    if player not in state["players"]:
        return False

    if player != state["current_player"]:
        return False

    action_type = action.get("type")

    if action_type == MOVE:
        destination = action.get("destination")

        if not (isinstance(destination, (tuple, list)) and len(destination) == 2):
            return False

        return is_move_valid(state, tuple(destination), player)

    if action_type == WALL:
        try:
            row = action["row"]
            col = action["col"]
            orientation = action["orientation"]
        except KeyError:
            return False

        return is_wall_action_valid(state, player, row, col, orientation)

    return False


def get_winner(state):
    """Return "Red", "Blue", or None if nobody has reached their goal."""

    for player, target_row in TARGET_ROWS.items():
        if state["players"][player]["position"][0] == target_row:
            return player

    return None


def is_game_over(state):
    """True if a player has reached their target row."""

    return get_winner(state) is not None
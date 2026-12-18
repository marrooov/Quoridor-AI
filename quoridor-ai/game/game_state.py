def create_initial_state():
    """Create and return a new Quoridor game state."""

    return {
        "players": {
            "Red": {
                "position": (8, 4),
                "walls_remaining": 10
            },
            "Blue": {
                "position": (0, 4),
                "walls_remaining": 10
            }
        },
        "walls": {
            "horizontal": [],
            "vertical": []
        },
        "current_player": "Red",
        "status": "active",
        "winner": None
    }


def copy_state(state):
    """Return an independent copy of the game state.

    A hand-written copy is used instead of ``copy.deepcopy`` because state
    snapshots are taken on every AI node and every controller update.
    """

    copied = dict(state)

    players = state.get("players")
    if isinstance(players, dict):
        copied_players = {}
        for side, info in players.items():
            if isinstance(info, dict):
                new_info = dict(info)
                position = info.get("position")
                if isinstance(position, (list, tuple)):
                    new_info["position"] = tuple(position)
                copied_players[side] = new_info
            else:
                copied_players[side] = info
        copied["players"] = copied_players

    walls = state.get("walls")
    if isinstance(walls, dict):
        copied_walls = {}
        for key, value in walls.items():
            if isinstance(value, (list, tuple)):
                copied_walls[key] = list(value)
            else:
                copied_walls[key] = value
        copied["walls"] = copied_walls

    return copied

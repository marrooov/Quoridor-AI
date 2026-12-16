from copy import deepcopy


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
    """Return an independent deep copy of the game state."""

    return deepcopy(state)
"""Heuristic evaluation functions for Quoridor AI."""

from ai.pathfinding import find_shortest_path
from game.game_rules import get_winner


WALL_WEIGHT = 0.5
MAX_WALLS = 10
WIN_SCORE = 10000

VALID_PLAYERS = ("Red", "Blue")


def normalize_player(player):
    """Normalize player identifiers to 'Red' or 'Blue'."""

    if not isinstance(player, str):
        raise ValueError("player must be Red or Blue")

    normalized = player.strip().lower()

    if normalized not in ("red", "blue"):
        raise ValueError("player must be Red or Blue")

    return normalized.capitalize()


def validate_player(player):
    """Validate a player identifier."""

    normalize_player(player)


def validate_non_negative_integer(value, name):
    """Ensure a value is a non-negative integer."""

    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"{name} must be an integer")

    if value < 0:
        raise ValueError(f"{name} cannot be negative")


def validate_wall_count(walls, name):
    """Validate the number of remaining walls."""

    validate_non_negative_integer(walls, name)

    if walls > MAX_WALLS:
        raise ValueError(
            f"{name} cannot exceed {MAX_WALLS}"
        )


def calculate_distance_score(my_distance, opponent_distance):
    """Calculate the shortest-path advantage."""

    validate_non_negative_integer(
        my_distance,
        "my_distance",
    )

    validate_non_negative_integer(
        opponent_distance,
        "opponent_distance",
    )

    return opponent_distance - my_distance


def evaluate_positions(
    my_distance,
    opponent_distance,
    my_walls,
    opponent_walls,
):
    """Evaluate positional and remaining-wall advantages."""

    validate_wall_count(my_walls, "my_walls")
    validate_wall_count(opponent_walls, "opponent_walls")

    distance_score = calculate_distance_score(
        my_distance,
        opponent_distance,
    )

    wall_score = WALL_WEIGHT * (
        my_walls - opponent_walls
    )

    return distance_score + wall_score


def evaluate_terminal_state(state, player):
    """Evaluate a terminal game state."""

    player = normalize_player(player)

    winner = get_winner(state)

    if winner is None:
        return 0

    return (
        WIN_SCORE
        if winner == player
        else -WIN_SCORE
    )


def evaluate_state(state, player):
    """Evaluate a non-terminal or terminal Quoridor state."""

    player = normalize_player(player)

    winner = get_winner(state)

    if winner is not None:
        return WIN_SCORE if winner == player else -WIN_SCORE

    opponent = (
        "Blue" if player == "Red" else "Red"
    )

    my_distance = find_shortest_path(
        state,
        player,
    )

    opponent_distance = find_shortest_path(
        state,
        opponent,
    )

    if my_distance is None or opponent_distance is None:
        raise ValueError(
            "Both players must have a valid path to the goal"
        )

    my_walls = state["players"][player]["walls_remaining"]

    opponent_walls = state["players"][opponent]["walls_remaining"]

    return evaluate_positions(
        my_distance,
        opponent_distance,
        my_walls,
        opponent_walls,
    )


# Backward compatibility.
evaluate_game_state = evaluate_state

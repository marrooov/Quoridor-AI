
from ai.pathfinding import find_shortest_path
from game.game_rules import get_winner

# Each remaining wall adds 0.5 to the evaluation score.
WALL_WEIGHT = 0.5

MAX_WALLS = 10
WIN_SCORE = 10000


def validate_player(player):
    if player not in ("Red", "Blue"):
        raise ValueError("player must be Red or Blue")


def validate_non_negative_integer(value, name):
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"{name} must be an integer")

    if value < 0:
        raise ValueError(f"{name} cannot be negative")


def validate_wall_count(walls, name):
    validate_non_negative_integer(walls, name)

    if walls > MAX_WALLS:
        raise ValueError(f"{name} cannot exceed {MAX_WALLS}")


def calculate_distance_score(my_distance, opponent_distance):
    validate_non_negative_integer(my_distance, "my_distance")
    validate_non_negative_integer(opponent_distance, "opponent_distance")

    return opponent_distance - my_distance


def evaluate_positions(
    my_distance,
    opponent_distance,
    my_walls,
    opponent_walls
):
    validate_wall_count(my_walls, "my_walls")
    validate_wall_count(opponent_walls, "opponent_walls")

    distance_score = calculate_distance_score(
        my_distance,
        opponent_distance
    )

    wall_score = WALL_WEIGHT * (my_walls - opponent_walls)

    return distance_score + wall_score


def evaluate_terminal_state(state, player):
    validate_player(player)

    winner = get_winner(state)

    if winner is None:
        return 0

    return WIN_SCORE if winner == player else -WIN_SCORE


def evaluate_state(state, player):
    validate_player(player)

    # Check terminal state before applying the normal evaluation.
    winner = get_winner(state)

    if winner is not None:
        return evaluate_terminal_state(state, player)

    opponent = "Blue" if player == "Red" else "Red"

    my_distance = find_shortest_path(state, player)
    opponent_distance = find_shortest_path(state, opponent)

    if my_distance is None or opponent_distance is None:
        raise ValueError("Both players must have a valid path to the goal")

    my_walls = state["players"][player]["walls_remaining"]
    opponent_walls = state["players"][opponent]["walls_remaining"]

    return evaluate_positions(
        my_distance,
        opponent_distance,
        my_walls,
        opponent_walls
    )


# Keep the previous function name for compatibility.
evaluate_game_state = evaluate_state

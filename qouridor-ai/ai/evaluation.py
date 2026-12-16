
WALL_WEIGHT = 0.5
MAX_WALLS = 10
WIN_SCORE = 10000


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


def evaluate_terminal_state(winner, player):
    if player not in ("Red", "Blue"):
        raise ValueError("player must be Red or Blue")

    if winner not in ("Red", "Blue", None):
        raise ValueError("winner must be Red, Blue, or None")

    if winner is None:
        return 0

    if winner == player:
        return WIN_SCORE

    return -WIN_SCORE

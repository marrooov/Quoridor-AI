from ai.evaluation import evaluate_state
from game.game_rules import get_winner
from game.game_state import copy_state
from game.legal_actions import get_legal_actions
from game.movement import get_opponent
from game.wall_manager import place_wall

DEFAULT_DEPTH = 2


def apply_action(state, action):
     

    new_state = copy_state(state)
    player = new_state["current_player"]

    if action["type"] == "move":
        new_state["players"][player]["position"] = action["destination"]
    elif action["type"] == "wall":
        place_wall(
            new_state,
            action["row"],
            action["col"],
            action["orientation"],
            player,
        )
    else:
        raise ValueError(f"Unknown action type: {action['type']!r}")

    winner = get_winner(new_state)

    if winner is None:
        new_state["current_player"] = get_opponent(player)
    else:
        new_state["status"] = "finished"
        new_state["winner"] = winner

    return new_state


def minimax(state, depth, max_player):

    winner = get_winner(state)

    if winner is not None:
        score = evaluate_state(state, max_player)
        # More remaining depth means the game ended sooner:
        # prefer faster wins and slower losses.
        score += depth if winner == max_player else -depth
        return score, None

    if depth == 0:
        return evaluate_state(state, max_player), None

    actions = get_legal_actions(state, state["current_player"])

    if not actions:
        return evaluate_state(state, max_player), None

    maximizing = state["current_player"] == max_player
    best_score = float("-inf") if maximizing else float("inf")
    best_action = None

    for action in actions:
        score, _ = minimax(apply_action(state, action), depth - 1, max_player)

        if (maximizing and score > best_score) or (
            not maximizing and score < best_score
        ):
            best_score = score
            best_action = action

    return best_score, best_action


def get_best_action(state, depth=DEFAULT_DEPTH):

    if not isinstance(depth, int) or isinstance(depth, bool):
        raise TypeError("depth must be an integer")

    if depth < 1:
        raise ValueError("depth must be at least 1")

    _, action = minimax(state, depth, state["current_player"])
    return action

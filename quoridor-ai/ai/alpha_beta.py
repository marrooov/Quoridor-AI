"""Minimax search with Alpha-Beta pruning.

Returns the same score and action as ai.minimax, but skips branches
that cannot change the result.
"""

from ai.evaluation import evaluate_state
from ai.minimax import DEFAULT_DEPTH, apply_action
from game.game_rules import get_winner
from game.legal_actions import get_legal_actions


def alpha_beta(
    state,
    depth,
    max_player,
    alpha=float("-inf"),
    beta=float("inf"),
    action_generator=get_legal_actions,
    evaluator=evaluate_state,
    stats=None,
):
    """Return (score, action) from max_player's point of view.

    If `stats` is a dict, stats["nodes"] counts the visited states.
    """

    if stats is not None:
        stats["nodes"] = stats.get("nodes", 0) + 1

    winner = get_winner(state)

    if winner is not None:
        score = evaluator(state, max_player)
        # Prefer faster wins and slower losses.
        score += depth if winner == max_player else -depth
        return score, None

    if depth == 0:
        return evaluator(state, max_player), None

    actions = action_generator(state, state["current_player"])

    if not actions:
        return evaluator(state, max_player), None

    maximizing = state["current_player"] == max_player
    best_score = float("-inf") if maximizing else float("inf")
    best_action = None

    for action in actions:
        score, _ = alpha_beta(
            apply_action(state, action),
            depth - 1,
            max_player,
            alpha,
            beta,
            action_generator,
            evaluator,
            stats,
        )

        if maximizing:
            if score > best_score:
                best_score, best_action = score, action
            alpha = max(alpha, best_score)
        else:
            if score < best_score:
                best_score, best_action = score, action
            beta = min(beta, best_score)

        if alpha >= beta:
            break  # The remaining actions cannot change the result.

    return best_score, best_action


def validate_depth(depth):
    if not isinstance(depth, int) or isinstance(depth, bool):
        raise TypeError("depth must be an integer")

    if depth < 1:
        raise ValueError("depth must be at least 1")


def get_best_action(state, depth=DEFAULT_DEPTH):
    """Best action for the current player, or None if there is none."""

    validate_depth(depth)

    _, action = alpha_beta(state, depth, state["current_player"])
    return action

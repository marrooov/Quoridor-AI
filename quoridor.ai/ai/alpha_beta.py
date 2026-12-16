"""Minimax search with Alpha-Beta pruning.

Same action format, state copying, legal-action generator, evaluation
function, terminal checks and depth limit as ai.minimax. The only
difference is that branches which cannot change the result are skipped.

alpha: best value already guaranteed to MAX on the current path.
beta:  best value already guaranteed to MIN on the current path.
"""

from typing import NamedTuple, Optional

from ai.evaluation import evaluate_state
from ai.minimax import DEFAULT_DEPTH, apply_action
from game.game_rules import get_winner
from game.legal_actions import get_legal_actions


class SearchResult(NamedTuple):
    score: float
    action: Optional[dict]
    nodes: int  # visited search nodes, including the root and the leaves


def _search(state, depth, alpha, beta, max_player, counter):
    """Return (score, best_action). counter is a one-item list."""

    counter[0] += 1

    winner = get_winner(state)

    if winner is not None:
        score = evaluate_state(state, max_player)
        # Prefer faster wins and slower losses (same rule as Minimax).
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
        score, _ = _search(
            apply_action(state, action),
            depth - 1,
            alpha,
            beta,
            max_player,
            counter,
        )

        # The comparisons are strict, so on a tie the first action is kept,
        # exactly as in Minimax.
        if maximizing:
            if score > best_score:
                best_score, best_action = score, action
            alpha = max(alpha, best_score)
        else:
            if score < best_score:
                best_score, best_action = score, action
            beta = min(beta, best_score)

        # The other side already has an option at least as good elsewhere,
        # so the remaining actions cannot change the result.
        if alpha >= beta:
            break

    return best_score, best_action


def alpha_beta_search(state, depth=DEFAULT_DEPTH, max_player=None):
    """Search `state` and return a SearchResult(score, action, nodes).

    max_player defaults to the player whose turn it is.
    The given state is not modified.
    """

    if not isinstance(depth, int) or isinstance(depth, bool):
        raise TypeError("depth must be an integer")

    if depth < 1:
        raise ValueError("depth must be at least 1")

    if max_player is None:
        max_player = state["current_player"]

    counter = [0]
    score, action = _search(
        state,
        depth,
        float("-inf"),
        float("inf"),
        max_player,
        counter,
    )

    return SearchResult(score, action, counter[0])


def get_best_action(state, depth=DEFAULT_DEPTH):
    """Return the best action for the current player, or None."""

    return alpha_beta_search(state, depth).action

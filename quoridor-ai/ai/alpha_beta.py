"""Alpha-Beta search with transposition table, move ordering, and iterative
deepening for Quoridor AI.

Public API is unchanged: ``alpha_beta()``, ``validate_depth()``, and
``get_best_action()`` keep their original signatures.  New opt-in helpers
(``search_with_time_limit``, ``TranspositionTable``) can be used by agents
that want deeper search within a wall-clock budget.
"""

from __future__ import annotations

import time
from typing import Any

from ai.evaluation import evaluate_state
from ai.minimax import DEFAULT_DEPTH, apply_action
from game.game_rules import get_winner
from game.legal_actions import get_legal_actions

_EXACT = 0
_LOWER = 1
_UPPER = 2


class TranspositionTable:
    """Caches searched states to avoid re-exploring identical positions.

    Keys are cheap hashable tuples built from the pawn positions, remaining
    walls, side to move and sorted wall lists.  Entries store the best score,
    depth, bound type and action found, and are only reused when the cached
    search depth is at least as deep as the current request.
    """

    def __init__(self) -> None:
        self._table: dict[tuple, dict[str, Any]] = {}
        self.hits = 0
        self.misses = 0

    def _key(self, state: dict) -> tuple:
        players = state["players"]
        red = players["Red"]
        blue = players["Blue"]
        walls = state["walls"]
        return (
            tuple(red["position"]),
            tuple(blue["position"]),
            red["walls_remaining"],
            blue["walls_remaining"],
            state["current_player"],
            tuple(sorted(walls["horizontal"])),
            tuple(sorted(walls["vertical"])),
        )

    def probe(
        self,
        state: dict,
        depth: int,
        alpha: float,
        beta: float,
    ) -> tuple[bool, float, Any]:
        """Return (hit, score, action) if a usable cached entry exists."""
        key = self._key(state)
        entry = self._table.get(key)
        if entry is None or entry.get("depth", -1) < depth:
            self.misses += 1
            return False, 0.0, None
        self.hits += 1
        score = entry["score"]
        action = entry.get("action")
        flag = entry.get("flag", _EXACT)
        if flag == _EXACT:
            return True, score, action
        if flag == _LOWER:
            if score >= beta:
                return True, score, action
            self.misses += 1
            return False, 0.0, None
        # _UPPER bound
        if score <= alpha:
            return True, score, action
        self.misses += 1
        return False, 0.0, None

    def record(
        self,
        state: dict,
        depth: int,
        score: float,
        action: Any,
        flag: int = _EXACT,
    ) -> None:
        key = self._key(state)
        existing = self._table.get(key)
        if existing is None or existing.get("depth", -1) <= depth:
            self._table[key] = {
                "depth": depth,
                "score": score,
                "action": action,
                "flag": flag,
            }

    def clear(self) -> None:
        self._table.clear()
        self.hits = 0
        self.misses = 0

    def __len__(self) -> int:
        return len(self._table)


_GOAL_ROW = {"Red": 0, "Blue": 8}
_OPPONENT = {"Red": "Blue", "Blue": "Red"}
_OPP_GOAL = {"Red": 8, "Blue": 0}


def _order_actions(
    state: dict,
    actions: list[dict],
    player: str,
    max_player: str,
) -> list[dict]:
    """Order actions so high-value moves are searched first.

    Better move ordering lets Alpha-Beta prune dramatically more branches:
    winning/advancing moves first, then opponent-blocking walls, then the
    rest.  Ordering is advisory and never changes correctness.
    """

    goal_row = _GOAL_ROW.get(player, 0)
    opp_goal = _OPP_GOAL.get(player, 8)
    is_red = player == "Red"

    scored = []
    for action in actions:
        if action.get("type") != "move":
            row = action.get("row", 0)
            col = action.get("col", 0)
            row_gap = row - opp_goal
            if row_gap < 0:
                row_gap = -row_gap
            col_gap = col - 4
            if col_gap < 0:
                col_gap = -col_gap
            scored.append(((2, row_gap, col_gap), action))
            continue

        dest = action.get("destination")
        if not (isinstance(dest, (tuple, list)) and len(dest) == 2):
            scored.append(((3, 0, 0), action))
            continue
        row = int(dest[0])
        col = int(dest[1])
        if row == goal_row:
            scored.append(((0, 0, 0), action))
        else:
            progress = (8 - row) if is_red else row
            col_gap = col - 4
            if col_gap < 0:
                col_gap = -col_gap
            scored.append(((1, -progress, col_gap), action))

    try:
        scored.sort(key=lambda item: item[0])
        return [action for _, action in scored]
    except Exception:
        return actions


def alpha_beta(
    state,
    depth,
    max_player,
    alpha=float("-inf"),
    beta=float("inf"),
    action_generator=get_legal_actions,
    evaluator=evaluate_state,
    stats=None,
    tt: TranspositionTable | None = None,
    move_ordering: bool = True,
):
    """Return (score, action) from max_player's point of view.

    If ``stats`` is a dict, stats["nodes"] counts the visited states.
    ``tt`` is an optional :class:`TranspositionTable`; when provided, already
    searched states are reused.  ``move_ordering`` sorts candidate actions to
    improve pruning efficiency.
    """

    if stats is not None:
        stats["nodes"] = stats.get("nodes", 0) + 1

    winner = get_winner(state)

    if winner is not None:
        score = evaluator(state, max_player)
        score += depth if winner == max_player else -depth
        return score, None

    if depth == 0:
        return evaluator(state, max_player), None

    current_player = state["current_player"]

    if tt is not None:
        hit, score, action = tt.probe(state, depth, alpha, beta)
        if hit:
            return score, action

    actions = action_generator(state, current_player)

    if not actions:
        return evaluator(state, max_player), None

    if move_ordering:
        actions = _order_actions(state, actions, current_player, max_player)

    maximizing = current_player == max_player
    best_score = float("-inf") if maximizing else float("inf")
    best_action = None
    original_alpha = alpha
    original_beta = beta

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
            tt,
            move_ordering,
        )

        if maximizing:
            if score > best_score:
                best_score, best_action = score, action
            if best_score > alpha:
                alpha = best_score
        else:
            if score < best_score:
                best_score, best_action = score, action
            if best_score < beta:
                beta = best_score

        if alpha >= beta:
            break

    if tt is not None:
        if best_score <= original_alpha:
            flag = _UPPER
        elif best_score >= original_beta:
            flag = _LOWER
        else:
            flag = _EXACT
        tt.record(state, depth, best_score, best_action, flag)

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


def search_with_time_limit(
    state,
    max_player,
    depth_limit: int,
    time_budget_seconds: float = 1.0,
    action_generator=get_legal_actions,
    evaluator=evaluate_state,
    tt: TranspositionTable | None = None,
    move_ordering: bool = True,
):
    """Iterative-deepening Alpha-Beta with a wall-clock budget.

    Searches depth 1, 2, ... up to ``depth_limit`` until the time budget is
    nearly exhausted, returning the best action found so far.
    Returns ``(best_action, depth_reached)``.
    """

    validate_depth(depth_limit)
    if time_budget_seconds <= 0:
        _, action = alpha_beta(
            state,
            depth_limit,
            max_player,
            action_generator=action_generator,
            evaluator=evaluator,
            tt=tt,
            move_ordering=move_ordering,
        )
        return action, depth_limit

    start = time.monotonic()
    best_action = None
    depth_reached = 0

    for depth in range(1, depth_limit + 1):
        if time.monotonic() - start >= time_budget_seconds and depth > 1:
            break

        try:
            score, action = alpha_beta(
                state,
                depth,
                max_player,
                action_generator=action_generator,
                evaluator=evaluator,
                tt=tt,
                move_ordering=move_ordering,
            )
        except RecursionError:
            break

        best_action = action
        depth_reached = depth

        if abs(score or 0) >= 9000:
            break

    return best_action, depth_reached


__all__ = [
    "TranspositionTable",
    "alpha_beta",
    "get_best_action",
    "search_with_time_limit",
    "validate_depth",
]

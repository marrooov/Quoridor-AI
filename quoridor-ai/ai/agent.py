
"""AI player that selects Quoridor actions using Alpha-Beta search.

This module contains no GUI or Pygame dependencies.
"""

from typing import cast

from ai.alpha_beta import alpha_beta, TranspositionTable, validate_depth
from ai.evaluation import evaluate_state, normalize_player
from ai.minimax import DEFAULT_DEPTH, minimax

from game.game_rules import get_winner
from game.legal_actions import get_legal_actions


class AIAgent:
    """A reusable AI player for one side of Quoridor."""

    def __init__(
        self,
        player,
        depth=DEFAULT_DEPTH,
        action_generator=get_legal_actions,
        evaluator=evaluate_state,
        use_alpha_beta: bool = True,
        move_ordering: bool = False,
        max_wall_candidates: int | None = None,
    ):
        # Normalize and validate the player.
        self.player = normalize_player(player)

        validate_depth(depth)

        if not callable(action_generator):
            raise TypeError("action_generator must be callable")

        if not callable(evaluator):
            raise TypeError("evaluator must be callable")

        self.depth = depth
        self.action_generator = action_generator
        self.evaluator = evaluator
        self.use_alpha_beta = use_alpha_beta
        self.move_ordering = move_ordering
        self.max_wall_candidates = max_wall_candidates
        # Transposition table caches searched states so identical positions
        # reached via different move orders are not re-explored.
        self._tt = TranspositionTable()

    def choose_action(self, state):
        """Choose the best legal action using Alpha-Beta search.

        Returns None when:
        - The game is finished.
        - It is not this agent's turn.
        - No legal actions are available.

        The original state must not be modified.
        """

        # Check game status.
        if state["status"] != "active":
            return None

        # Check whether a winner already exists.
        if get_winner(state) is not None:
            return None

        # Check whether it is this agent's turn.
        if state["current_player"] != self.player:
            return None

        # Generate legal actions, optionally capping wall candidates for fast tiers.
        legal_actions = cast(
            list[dict[str, object]],
            self.action_generator(state, self.player),
        )
        if not legal_actions:
            return None

        # Cap wall-heavy action lists for lightweight tiers so search stays fast.
        if self.max_wall_candidates is not None:
            moves = [a for a in legal_actions if a.get("type") != "wall"]
            walls = [a for a in legal_actions if a.get("type") == "wall"]
            if len(walls) > self.max_wall_candidates:
                walls = walls[: self.max_wall_candidates]
            legal_actions = moves + walls

        # Simple move ordering: winning moves / short paths first, which lets
        # Alpha-Beta prune more aggressively.
        if self.move_ordering:

            def _sort_key(action: dict[str, object]) -> tuple[int, int, str]:
                if action.get("type") == "wall":
                    return (1, 0, "wall")
                dest = action.get("destination")
                if (
                    isinstance(dest, (tuple, list))
                    and len(dest) == 2
                    and all(isinstance(value, int) for value in dest)
                ):
                    row, col = dest
                    # Prefer advancing toward the agent's own goal row.
                    goal_row = 0 if self.player == "Red" else 8
                    return (0, abs(row - goal_row), "move")
                return (2, 0, "other")

            try:
                legal_actions.sort(key=_sort_key)
            except TypeError:
                pass  # Ordering is advisory; never break on weird action shapes.

        # Execute Alpha-Beta search (default) or plain Minimax for tiers that
        # opt out of pruning.
        if self.use_alpha_beta:
            _, best_action = alpha_beta(
                state,
                self.depth,
                self.player,
                action_generator=self.action_generator,
                evaluator=self.evaluator,
                tt=self._tt,
                move_ordering=self.move_ordering,
            )
        else:
            _, best_action = minimax(state, self.depth, self.player)

        # Keep the cached positions bounded between turns.
        if len(self._tt) > 120000:
            self._tt.clear()

        # Safety check.
        if best_action not in legal_actions:
            return legal_actions[0]

        return best_action

"""AI player that picks a Quoridor action with Alpha-Beta search.

No display or Pygame code belongs here.
"""

from ai.alpha_beta import alpha_beta, validate_depth
from ai.evaluation import evaluate_state, validate_player
from ai.minimax import DEFAULT_DEPTH
from game.game_rules import get_winner
from game.legal_actions import get_legal_actions


class AIAgent:
    """A reusable AI player for one side ("Red" or "Blue")."""

    def __init__(
        self,
        player,
        depth=DEFAULT_DEPTH,
        action_generator=get_legal_actions,
        evaluator=evaluate_state,
    ):
        validate_player(player)
        validate_depth(depth)

        self.player = player
        self.depth = depth
        self.action_generator = action_generator
        self.evaluator = evaluator

    def choose_action(self, state):
        """Return a legal action in the shared action format.

        Returns None when the game is over, it is not this agent's turn,
        or there are no legal actions. `state` is not modified.

            {"type": "move", "destination": (row, col)}
            {"type": "wall", "row": r, "col": c, "orientation": "..."}
        """

        if (
            state["status"] != "active"
            or get_winner(state) is not None
            or state["current_player"] != self.player
        ):
            return None

        legal_actions = self.action_generator(state, self.player)

        if not legal_actions:
            return None

        _, action = alpha_beta(
            state,
            self.depth,
            self.player,
            action_generator=self.action_generator,
            evaluator=self.evaluator,
        )

        # Safety net: never hand the controller an illegal action.
        if action not in legal_actions:
            return legal_actions[0]

        return action

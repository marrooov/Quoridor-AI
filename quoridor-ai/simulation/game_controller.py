"""Central game controller. No Pygame, CLI or rendering code belongs here.

The GUI supplies two callbacks:
    input_provider(state, side) -> action, or None if no input yet
    on_state_change(state)      -> redraw the board
Both receive a copy of the state.
"""

from ai.agents_config import (
    AI_VS_AI,
    HUMAN,
    HUMAN_VS_AI,
    SIDES,
    create_players,
)
from ai.minimax import DEFAULT_DEPTH
from game.game_rules import MOVE, get_winner, validate_action
from game.game_state import copy_state, create_initial_state
from game.movement import get_opponent
from game.wall_manager import place_wall

HUMAN_VS_HUMAN = "human_vs_human"
DEFAULT_MAX_TURNS = 500


class GameController:

    def __init__(self, input_provider=None, on_state_change=None):
        self.input_provider = input_provider
        self.on_state_change = on_state_change
        self.state = None
        self.players = None
        self._last_input_empty = False

    def start_game(self, mode, ai_side="Blue", red_depth=DEFAULT_DEPTH,
                   blue_depth=DEFAULT_DEPTH):
        """Start a new match in the selected mode."""
        if mode == HUMAN_VS_HUMAN:
            players = {side: HUMAN for side in SIDES}
        elif mode in (HUMAN_VS_AI, AI_VS_AI):
            players = create_players(mode, ai_side, red_depth, blue_depth)
        else:
            raise ValueError(f"Unknown game mode: {mode!r}")

        if HUMAN in players.values() and self.input_provider is None:
            raise ValueError("Human players need an input_provider")

        self.players = players
        self.state = create_initial_state()
        self._notify()

    def is_over(self):
        self._require_game()
        return self.state["status"] == "finished"

    def execute_turn(self):
        """Play one turn. Return True only if an action was applied."""
        if self.is_over():
            return False

        side = self.state["current_player"]
        agent = self.players[side]

        if agent is HUMAN:
            action = self.input_provider(copy_state(self.state), side)
            self._last_input_empty = action is None
        else:
            action = agent.choose_action(copy_state(self.state))

        if not validate_action(self.state, side, action):
            return False

        self._apply(side, action)
        self._notify()
        return True

    def switch_turn(self):
        self.state["current_player"] = get_opponent(self.state["current_player"])

    def run_match(self, max_turns=DEFAULT_MAX_TURNS):
        """Play until someone wins and return the winner.

        Returns None if a human has no input yet, or after max_turns attempts.
        A GUI with its own event loop should call execute_turn() instead.
        """
        for _ in range(max_turns):
            if self.is_over():
                break

            side = self.state["current_player"]

            if not self.execute_turn():
                # A rejected action is asked for again; no action means stop.
                if self.players[side] is HUMAN and self._last_input_empty:
                    break

        return self.state["winner"]

    def _apply(self, side, action):
        if action["type"] == MOVE:
            destination = tuple(action["destination"])
            self.state["players"][side]["position"] = destination
        else:
            place_wall(self.state, action["row"], action["col"],
                       action["orientation"], side)

        winner = get_winner(self.state)

        if winner is None:
            self.switch_turn()
        else:
            self.state["status"] = "finished"
            self.state["winner"] = winner

    def _notify(self):
        if self.on_state_change is not None:
            self.on_state_change(copy_state(self.state))

    def _require_game(self):
        if self.state is None:
            raise RuntimeError("Call start_game() first")

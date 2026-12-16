import unittest

from ai.agent import AIAgent
from game.game_rules import validate_action
from game.game_state import copy_state, create_initial_state
from game.legal_actions import get_legal_actions


def state_for(player, red=(8, 4), blue=(0, 4)):
    state = create_initial_state()
    state["players"]["Red"]["position"] = red
    state["players"]["Blue"]["position"] = blue
    state["current_player"] = player
    return state


class AIAgentTests(unittest.TestCase):

    def test_returns_legal_action_for_both_players(self):
        for player in ("Red", "Blue"):
            state = state_for(player)
            action = AIAgent(player).choose_action(state)

            self.assertIn(action, get_legal_actions(state, player))
            self.assertTrue(validate_action(state, player, action))

    def test_takes_winning_move_for_both_players(self):
        cases = [
            ("Red", state_for("Red", red=(1, 4), blue=(4, 0)), (0, 4)),
            ("Blue", state_for("Blue", red=(4, 0), blue=(7, 4)), (8, 4)),
        ]

        for player, state, goal in cases:
            self.assertEqual(
                AIAgent(player).choose_action(state),
                {"type": "move", "destination": goal},
            )

    def test_state_is_not_modified(self):
        state = state_for("Red")
        before = copy_state(state)

        AIAgent("Red").choose_action(state)

        self.assertEqual(state, before)

    def test_not_its_turn(self):
        self.assertIsNone(AIAgent("Blue").choose_action(state_for("Red")))

    def test_terminal_states(self):
        finished = state_for("Red")
        finished["status"] = "finished"

        # A pawn on its goal row, even if status was not updated.
        won = state_for("Blue", red=(0, 0))

        self.assertIsNone(AIAgent("Red").choose_action(finished))
        self.assertIsNone(AIAgent("Blue").choose_action(won))

    def test_empty_action_list(self):
        agent = AIAgent("Red", action_generator=lambda state, player: [])

        self.assertIsNone(agent.choose_action(state_for("Red")))

    def test_invalid_configuration(self):
        with self.assertRaises(ValueError):
            AIAgent("Green")

        with self.assertRaises(ValueError):
            AIAgent("Red", depth=0)

        with self.assertRaises(TypeError):
            AIAgent("Red", depth=1.5)


if __name__ == "__main__":
    unittest.main()

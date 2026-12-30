import unittest

from ai.agents_config import (
    AI_VS_AI,
    HUMAN,
    HUMAN_VS_AI,
    create_ai_agent,
    create_players,
)
from game.game_rules import validate_action
from game.game_state import create_initial_state


class AgentsConfigTests(unittest.TestCase):

    def test_ai_vs_ai_creates_both_sides(self):
        players = create_players(AI_VS_AI, red_depth=1, blue_depth=3)

        for side, depth in (("Red", 1), ("Blue", 3)):
            self.assertEqual(players[side].player, side)
            self.assertEqual(players[side].depth, depth)

    def test_human_vs_ai_creates_only_one_agent(self):
        for ai_side, human_side in (("Red", "Blue"), ("Blue", "Red")):
            players = create_players(HUMAN_VS_AI, ai_side=ai_side)

            self.assertEqual(players[ai_side].player, ai_side)
            self.assertIs(players[human_side], HUMAN)

    def test_each_agent_returns_legal_action(self):
        for side in ("Red", "Blue"):
            state = create_initial_state()
            state["current_player"] = side

            action = create_ai_agent(side, depth=1).choose_action(state)

            self.assertTrue(validate_action(state, side, action))

    def test_invalid_settings(self):
        with self.assertRaises(ValueError):
            create_players("online")

        with self.assertRaises(ValueError):
            create_players(HUMAN_VS_AI, ai_side="Green")

        with self.assertRaises(ValueError):
            create_ai_agent("Red", depth=0)


if __name__ == "__main__":
    unittest.main()

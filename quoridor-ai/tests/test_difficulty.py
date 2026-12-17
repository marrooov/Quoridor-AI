import inspect
import unittest
from ai.agent_factory import build_configured_agent, configure_match_agents
from ai.difficulty import (
    DIFFICULTY_PROFILES,
    DifficultyLevel,
    get_agent_search_settings,
    get_difficulty_config,
    normalize_difficulty,
)
from game.game_state import copy_state, create_initial_state
from game.legal_actions import get_legal_actions
from interface.screen_state import AppState, ScreenStateMachine


def _invoke_agent(agent, state: dict):
    """Call AIAgent's decision method cleanly."""
    for method_name in ("choose_action", "select_action", "get_action", "act", "decide", "move"):
        fn = getattr(agent, method_name, None)
        if callable(fn):
            sig = inspect.signature(fn)
            if len(sig.parameters) >= 2:
                turn = state.get("current_turn") or state.get("turn") or "blue"
                return fn(state, turn)
            return fn(state)
    raise AttributeError(f"Agent {type(agent).__name__} has no recognized action method")



def _make_midgame_state() -> dict:
    """Build a valid mid-game state for the Blue player."""

    state = copy_state(create_initial_state())

    # Move both players to mid-game positions.
    if "players" in state:
        state["players"]["Red"]["position"] = (6, 4)
        state["players"]["Blue"]["position"] = (2, 4)

    elif "p1_pos" in state:
        state["p1_pos"] = (6, 4)
        state["p2_pos"] = (2, 4)

    elif "positions" in state:
        keys = list(state["positions"].keys())
        state["positions"][keys[0]] = (6, 4)
        state["positions"][keys[1]] = (2, 4)

    # Set Blue as the active player.
    if "current_player" in state:
        state["current_player"] = "Blue"

    if "current_turn" in state:
        state["current_turn"] = "blue"

    if "turn" in state:
        state["turn"] = "blue"

    return state



class TestDifficultyLevels(unittest.TestCase):
    def test_easy_medium_hard_profiles_have_ordered_depths_and_alpha_beta(self):
        easy = get_difficulty_config("easy")
        medium = get_difficulty_config(DifficultyLevel.MEDIUM)
        hard = get_difficulty_config("HARD")

        self.assertEqual(easy.depth, 1)
        self.assertEqual(medium.depth, 2)
        self.assertEqual(hard.depth, 3)

        self.assertTrue(easy.use_alpha_beta)
        self.assertTrue(medium.use_alpha_beta)
        self.assertTrue(hard.use_alpha_beta)

        self.assertEqual(get_agent_search_settings("hard")["depth"], 3)
        self.assertEqual(normalize_difficulty(None), DifficultyLevel.MEDIUM)

        with self.assertRaises(ValueError):
            normalize_difficulty("impossible")

    def test_gui_state_machine_discovers_scrum26_profiles_automatically(self):
        self.assertEqual(set(DIFFICULTY_PROFILES.keys()), {"easy", "medium", "hard"})

        sm = ScreenStateMachine()
        self.assertTrue(sm.has_ai_levels)
        self.assertEqual([p.key for p in sm.difficulty_profiles], ["easy", "medium", "hard"])

        sm.open_play()
        sm.select_mode("human_vs_ai")
        self.assertEqual(sm.state, AppState.AI_LEVEL_SELECT)

        hard_profile = next(p for p in sm.difficulty_profiles if p.key == "hard")
        sm.select_difficulty(hard_profile)
        self.assertEqual(sm.state, AppState.GAMEPLAY)
        hard_profile = next(p for p in sm.difficulty_profiles if p.key == "hard")
        sm.select_difficulty(hard_profile)
        self.assertEqual(sm.state, AppState.GAMEPLAY)
        self.assertIsNotNone(sm.match_config.difficulty)
        assert sm.match_config.difficulty is not None
        self.assertEqual(sm.match_config.difficulty.config["depth"], 3)


    def test_each_difficulty_level_returns_legal_actions(self):
        state = _make_midgame_state()
        legal = list(get_legal_actions(state))

        agents_map = configure_match_agents("human_vs_ai", level="hard", human_side="red")
        self.assertIsNone(agents_map["red"])
        self.assertIsNotNone(agents_map["blue"])

        for tier in ("easy", "medium", "hard"):
            agent = build_configured_agent("blue", tier)
            self.assertEqual(agent.depth, get_difficulty_config(tier).depth)
            action = _invoke_agent(agent, state)
            self.assertIn(action, legal, f"Illegal action {action} returned at tier={tier}")


if __name__ == "__main__":
    unittest.main()
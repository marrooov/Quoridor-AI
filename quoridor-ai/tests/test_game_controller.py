import unittest

from ai.agent import AIAgent

from simulation.game_controller import (
    AI_VS_AI,
    HUMAN_VS_AI,
    HUMAN_VS_HUMAN,
    GameController,
)


def move(row, col):
    return {"type": "move", "destination": (row, col)}


def walk_forward(state, side):
    """A scripted human: Red walks up column 4, Blue steps side to side."""
    row, col = state["players"][side]["position"]

    if side == "Blue":
        return move(row, 3 if col == 4 else 4)

    if state["players"]["Blue"]["position"] == (row - 1, col):
        return move(row - 2, col)  # jump over the Blue pawn

    return move(row - 1, col)


class GameControllerTests(unittest.TestCase):

    def test_human_vs_human_match(self):
        seen = []
        game = GameController(walk_forward, seen.append)
        game.start_game(HUMAN_VS_HUMAN)

        self.assertEqual(game.run_match(), "Red")
        self.assertTrue(game.is_over())
        self.assertEqual(seen[-1]["winner"], "Red")
        self.assertFalse(game.execute_turn())

    def test_human_vs_ai_match(self):
        def human(state, side):
            # Place one wall first, then pass input through the AI's own logic.
            if state["players"][side]["walls_remaining"] == 10:
                return {"type": "wall", "row": 3, "col": 0,
                        "orientation": "horizontal"}
            return AIAgent(side, depth=1).choose_action(state)

        game = GameController(human)
        game.start_game(HUMAN_VS_AI, blue_depth=1)

        self.assertIn(game.run_match(), ("Red", "Blue"))

    def test_ai_vs_ai_match(self):
        game = GameController()
        game.start_game(AI_VS_AI, red_depth=1, blue_depth=1)

        self.assertIn(game.run_match(), ("Red", "Blue"))

    def test_turn_order_and_invalid_action(self):
        actions = [move(0, 0), None, move(7, 4)]
        game = GameController(lambda state, side: actions.pop(0))
        game.start_game(HUMAN_VS_HUMAN)

        for _ in range(2):
            self.assertFalse(game.execute_turn())
            self.assertEqual(game.state["current_player"], "Red")

        self.assertTrue(game.execute_turn())
        self.assertEqual(game.state["current_player"], "Blue")

    def test_run_match_stops_without_input(self):
        game = GameController(lambda state, side: None)
        game.start_game(HUMAN_VS_HUMAN)

        self.assertIsNone(game.run_match())
        self.assertFalse(game.is_over())

    def test_gui_cannot_change_real_state(self):
        game = GameController(on_state_change=lambda state: state.clear())
        game.start_game(AI_VS_AI)

        self.assertEqual(game.state["current_player"], "Red")

    def test_invalid_setup(self):
        with self.assertRaises(ValueError):
            GameController().start_game("online")

        with self.assertRaises(ValueError):
            GameController().start_game(HUMAN_VS_HUMAN)


if __name__ == "__main__":
    unittest.main()

"""Automated AI-vs-AI matches and statistics.

All rules and turn handling come from GameController. This module only
records what happens. Human turns are never routed through it.

Quoridor has no draws. A match that reaches max_turns without a winner is
"unfinished" and is left out of the win rates.

The agents are deterministic, so matches with the same settings are
identical. Pass `seed` to break ties between equal actions randomly (but
reproducibly), so a batch can contain different games. At depth 1 there may
be no ties that matter, and the games stay identical.
"""

import argparse
import json
import random

from ai.minimax import DEFAULT_DEPTH
from game.game_rules import MOVE
from simulation.game_controller import (
    AI_VS_AI,
    DEFAULT_MAX_TURNS,
    SIDES,
    GameController,
)


class _RecordingAgent:
    """Wraps an AI agent and remembers the last action it chose."""

    def __init__(self, agent):
        self.agent = agent
        self.last_action = None

    def choose_action(self, state):
        self.last_action = self.agent.choose_action(state)
        return self.last_action


def _shuffled(generator, rng):
    """Shuffle within moves and within walls; moves stay first."""

    def generate(state, player):
        actions = generator(state, player)
        rng.shuffle(actions)
        actions.sort(key=lambda action: action["type"] != MOVE)
        return actions

    return generate


def run_match(red_depth=DEFAULT_DEPTH, blue_depth=DEFAULT_DEPTH,
              max_turns=DEFAULT_MAX_TURNS, seed=None):
    """Play one AI-vs-AI match on a new state and return its result."""

    game = GameController()
    game.start_game(AI_VS_AI, red_depth=red_depth, blue_depth=blue_depth)

    if seed is not None:
        rng = random.Random(seed)

        for agent in game.players.values():
            agent.action_generator = _shuffled(agent.action_generator, rng)

    recorders = {side: _RecordingAgent(game.players[side]) for side in SIDES}
    game.players = recorders
    initial_walls = {
        side: game.state["players"][side]["walls_remaining"] for side in SIDES
    }
    history = []

    while not game.is_over() and len(history) < max_turns:
        side = game.state["current_player"]

        # An AI that fails once would fail again on the same state.
        if not game.execute_turn():
            break

        action = dict(recorders[side].last_action)
        history.append({
            "turn": len(history) + 1,
            "player": side,
            "type": action.pop("type"),
            **action,
        })

    walls = {}

    for side in SIDES:
        remaining = game.state["players"][side]["walls_remaining"]
        walls[side] = {
            "remaining": remaining,
            "used": initial_walls[side] - remaining,
        }

    return {
        "winner": game.state["winner"],
        "completed": game.is_over(),
        "total_turns": len(history),
        "walls": walls,
        "depths": {"Red": red_depth, "Blue": blue_depth},
        "seed": seed,
        "history": history,
    }


def calculate_win_rate(results, side):
    """Wins of `side` divided by completed matches (0.0 to 1.0)."""

    if side not in SIDES:
        raise ValueError("side must be Red or Blue")

    completed = [result for result in results if result["completed"]]

    if not completed:
        return 0.0

    return sum(r["winner"] == side for r in completed) / len(completed)


def run_multiple_matches(number_of_matches, red_depth=DEFAULT_DEPTH,
                         blue_depth=DEFAULT_DEPTH,
                         max_turns=DEFAULT_MAX_TURNS, seed=None):
    """Run independent matches and return {"matches": [...], "summary": {}}.

    With a seed, match i uses seed + i.
    """

    if (not isinstance(number_of_matches, int)
            or isinstance(number_of_matches, bool)):
        raise TypeError("number_of_matches must be an integer")

    if number_of_matches < 1:
        raise ValueError("number_of_matches must be at least 1")

    matches = [
        run_match(red_depth, blue_depth, max_turns,
                  None if seed is None else seed + i)
        for i in range(number_of_matches)
    ]
    completed = [match for match in matches if match["completed"]]

    summary = {
        "total_matches": len(matches),
        "completed_matches": len(completed),
        "unfinished_matches": len(matches) - len(completed),
        "red_wins": sum(m["winner"] == "Red" for m in completed),
        "blue_wins": sum(m["winner"] == "Blue" for m in completed),
        "red_win_rate": calculate_win_rate(matches, "Red"),
        "blue_win_rate": calculate_win_rate(matches, "Blue"),
        "average_turns": (
            sum(m["total_turns"] for m in completed) / len(completed)
            if completed else 0.0
        ),
    }

    return {"matches": matches, "summary": summary}


def main():
    parser = argparse.ArgumentParser(description="Run AI-vs-AI matches.")
    parser.add_argument("--matches", type=int, default=1)
    parser.add_argument("--red-depth", type=int, default=1)
    parser.add_argument("--blue-depth", type=int, default=1)
    parser.add_argument("--max-turns", type=int, default=DEFAULT_MAX_TURNS)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--output", help="save the full results as JSON")
    args = parser.parse_args()

    results = run_multiple_matches(
        args.matches, args.red_depth, args.blue_depth,
        args.max_turns, args.seed,
    )

    for number, match in enumerate(results["matches"], 1):
        print(
            f"Match {number}: winner={match['winner']} "
            f"turns={match['total_turns']} "
            f"walls used: Red={match['walls']['Red']['used']} "
            f"Blue={match['walls']['Blue']['used']}"
        )

    print(json.dumps(results["summary"], indent=2))

    if args.output:
        with open(args.output, "w", encoding="utf-8") as file:
            json.dump(results, file, indent=2)


if __name__ == "__main__":
    main()

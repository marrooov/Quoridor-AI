"""Benchmark decision latency (ms) for Easy, Medium, and Hard AI difficulty levels.

Run with::

    python -m scripts.benchmark_difficulty

from the ``quoridor-ai`` directory (so the ``ai`` and ``game`` packages are on
``sys.path``).
"""

import statistics
import time
from copy import deepcopy

from ai.agent_factory import build_configured_agent
from ai.difficulty import get_difficulty_config
from game.game_state import copy_state, create_initial_state
from game.legal_actions import get_legal_actions


def _build_positions() -> list[tuple[str, dict]]:
    """Build representative positions using the real state schema.

    Schema:
        state["players"][side]["position"]   -> (row, col)
        state["players"][side]["walls_remaining"] -> int
        state["walls"]                      -> {"horizontal": [(r,c), ...],
                                               "vertical": [(r,c), ...]}
        state["current_player"]             -> "Red" | "Blue"
        state["status"]                     -> "active"
        state["winner"]                     -> None
    """

    def _new() -> dict:
        s = copy_state(create_initial_state())
        s["current_player"] = "Blue"  # benchmark the AI (Blue) to move
        return s

    opening = _new()

    midgame = _new()
    midgame["players"]["Red"]["position"] = (5, 4)
    midgame["players"]["Blue"]["position"] = (3, 4)
    midgame["walls"]["horizontal"] = [(6, 3), (2, 4)]
    midgame["walls"]["vertical"] = [(4, 2)]
    midgame["players"]["Red"]["walls_remaining"] = 7
    midgame["players"]["Blue"]["walls_remaining"] = 7

    endgame = _new()
    endgame["players"]["Red"]["position"] = (2, 3)
    endgame["players"]["Blue"]["position"] = (6, 5)
    endgame["walls"]["horizontal"] = [(3, 2)]
    endgame["walls"]["vertical"] = [(5, 4)]
    endgame["players"]["Red"]["walls_remaining"] = 3
    endgame["players"]["Blue"]["walls_remaining"] = 2

    return [
        ("Opening (0 walls)", opening),
        ("Mid-game (3 walls)", midgame),
        ("Endgame Race", endgame),
    ]


def run_benchmark(samples: int = 5) -> None:
    positions = _build_positions()

    print(f"{'Level':<10} | {'Depth':<5} | {'Position':<20} | {'Avg (ms)':>10} | {'Max (ms)':>10} | {'Action'}")
    print("-" * 90)

    for tier in ("easy", "medium", "hard"):
        cfg = get_difficulty_config(tier)
        agent = build_configured_agent("blue", tier)
        for pos_name, state in positions:
            ts_ms: list[float] = []
            chosen = None
            legal_count = 0
            for _ in range(samples):
                state_copy = deepcopy(state)
                legal_actions = list(get_legal_actions(state_copy, "Blue"))
                legal_count = len(legal_actions)
                t0 = time.perf_counter()
                chosen = agent.choose_action(state_copy)
                ts_ms.append((time.perf_counter() - t0) * 1000.0)
            avg_ms = statistics.mean(ts_ms)
            max_ms = max(ts_ms)
            action_str = str(chosen) if chosen is not None else "None"
            print(
                f"{cfg.label:<10} | {cfg.depth:<5} | {pos_name:<20} | "
                f"{avg_ms:10.2f} | {max_ms:10.2f} | {action_str}"
            )


if __name__ == "__main__":
    run_benchmark()

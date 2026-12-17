"""Central place for configuring AI agents.

Sides without an AI are human players and are represented by HUMAN (None).
"""

from ai.agent import AIAgent
from ai.evaluation import validate_player
from ai.minimax import DEFAULT_DEPTH

SIDES = ("Red", "Blue")
HUMAN = None

AI_VS_AI = "ai_vs_ai"
HUMAN_VS_AI = "human_vs_ai"


def create_ai_agent(side, depth=DEFAULT_DEPTH):
    """Return an AI agent bound to `side`.

    `depth` is the search setting chosen by the difficulty level.
    """
    return AIAgent(side, depth=depth)


def create_players(mode, ai_side="Blue", red_depth=DEFAULT_DEPTH,
                   blue_depth=DEFAULT_DEPTH):
    """Return {"Red": player, "Blue": player} for the game controller.

    Each value is an AIAgent, or HUMAN for a human player.
    `ai_side` is used only in Human-vs-AI mode.
    """
    if mode not in (AI_VS_AI, HUMAN_VS_AI):
        raise ValueError(f"Unknown game mode: {mode!r}")

    if mode == HUMAN_VS_AI:
        validate_player(ai_side)
        ai_sides = (ai_side,)
    else:
        ai_sides = SIDES

    depths = {"Red": red_depth, "Blue": blue_depth}

    return {
        side: create_ai_agent(side, depths[side]) if side in ai_sides else HUMAN
        for side in SIDES
    }

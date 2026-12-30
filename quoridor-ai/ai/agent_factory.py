
"""Bridge connecting difficulty profiles to AI agents."""

import inspect
from typing import Any

from ai.agent import AIAgent
from ai.difficulty import (
    DifficultyConfig,
    DifficultyLevel,
    get_difficulty_config,
)


def normalize_side(side: str) -> str:
    """Normalize a player side to the canonical AI representation."""

    if not isinstance(side, str):
        raise ValueError("side must be 'red' or 'blue'")

    normalized = side.strip().lower()

    if normalized not in ("red", "blue"):
        raise ValueError("side must be 'red' or 'blue'")

    return normalized.capitalize()


def build_configured_agent(
    side: str,
    level: str | DifficultyLevel | DifficultyConfig | None = None,
) -> AIAgent:
    """Build an AI agent using the selected difficulty profile."""

    canonical_side = normalize_side(side)

    config = (
        level
        if isinstance(level, DifficultyConfig)
        else get_difficulty_config(level)
    )

    signature = inspect.signature(AIAgent.__init__)
    parameters = signature.parameters

    candidate_kwargs: dict[str, Any] = {
        "player": canonical_side,
        "side": canonical_side,
        "depth": config.depth,
        "max_depth": config.depth,
        "use_alpha_beta": config.use_alpha_beta,
        "alpha_beta": config.use_alpha_beta,
        "move_ordering": config.move_ordering,
        "max_wall_candidates": config.max_wall_candidates,
    }

    filtered_kwargs = {
        key: value
        for key, value in candidate_kwargs.items()
        if key in parameters
    }

    if "player" not in filtered_kwargs:
        raise TypeError(
            "AIAgent.__init__ must accept a 'player' parameter"
        )

    return AIAgent(**filtered_kwargs)


def configure_match_agents(
    mode: str,
    level: str | DifficultyLevel | DifficultyConfig | None = None,
    human_side: str = "red",
) -> dict[str, AIAgent | None]:
    """
    Configure agents for a match.

    Dictionary keys always use lowercase:
        {'red': ..., 'blue': ...}

    AI agents internally use canonical names:
        'Red' or 'Blue'
    """

    if not isinstance(mode, str):
        raise ValueError("mode must be a string")

    normalized_mode = mode.strip().lower()

    if normalized_mode == "human_vs_human":
        return {
            "red": None,
            "blue": None,
        }

    if normalized_mode == "human_vs_ai":
        human_key = normalize_side(human_side).lower()
        ai_key = "blue" if human_key == "red" else "red"

        return {
            human_key: None,
            ai_key: build_configured_agent(ai_key, level),
        }

    if normalized_mode == "ai_vs_ai":
        return {
            "red": build_configured_agent("red", level),
            "blue": build_configured_agent("blue", level),
        }

    raise ValueError(f"Unsupported match mode: {mode}")

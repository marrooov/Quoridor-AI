"""AI Difficulty Profiles (Easy, Medium, Hard) and Search Configuration for Quoridor AI."""

from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any


class DifficultyLevel(str, Enum):
    """Supported player-selectable AI difficulty tiers."""

    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


@dataclass(frozen=True)
class DifficultyConfig:
    """
    Immutable Minimax + Alpha-Beta search parameters for a difficulty level.
    Decoupled from game rules and UI rendering.
    """

    level: DifficultyLevel
    label: str
    description: str
    depth: int
    use_alpha_beta: bool = True
    move_ordering: bool = True
    max_wall_candidates: int | None = None

    def to_agent_kwargs(self) -> dict[str, Any]:
        """Return clean keyword arguments compatible with AI agent / controller builders."""
        return {
            "difficulty": self.level.value,
            "depth": self.depth,
            "use_alpha_beta": self.use_alpha_beta,
            "move_ordering": self.move_ordering,
            "max_wall_candidates": self.max_wall_candidates,
        }

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["level"] = self.level.value
        return data


# Difficulty presets for desktop play. Measured decision times (5 samples,
# Blue to move, pure Python, no background thread) on representative positions:
#
#   Level   Depth  Opening   Mid-game  Endgame
#   Easy    1      ~139 ms   ~108 ms   ~14 ms
#   Medium  2      ~6 022 ms ~4 275 ms ~611 ms
#   Hard    3      ~23 702 ms ~24 144 ms ~3 153 ms
#
# Hard at depth 3 exceeds a sub-second budget; SCRUM-25 adds a background
# worker thread with a "Thinking…" overlay so the UI stays responsive while
# deep searches run. Depths are kept as documented (Easy=1, Medium=2, Hard=3)
# because they define the AI's strategic lookahead, not wall-clock latency.
DIFFICULTY_CONFIGS: dict[DifficultyLevel, DifficultyConfig] = {
    DifficultyLevel.EASY: DifficultyConfig(
        level=DifficultyLevel.EASY,
        label="Easy",
        description="1-ply lookahead — fast, forgiving responses ideal for learning wall tactics",
        depth=1,
        use_alpha_beta=True,
        move_ordering=False,
        max_wall_candidates=12,
    ),
    DifficultyLevel.MEDIUM: DifficultyConfig(
        level=DifficultyLevel.MEDIUM,
        label="Medium",
        description="2-ply Alpha-Beta search — balanced path racing and defensive wall blocks",
        depth=2,
        use_alpha_beta=True,
        move_ordering=True,
        max_wall_candidates=24,
    ),
    DifficultyLevel.HARD: DifficultyConfig(
        level=DifficultyLevel.HARD,
        label="Hard",
        description="3-ply Alpha-Beta with move ordering — aggressive shortest-path traps",
        depth=3,
        use_alpha_beta=True,
        move_ordering=True,
        max_wall_candidates=None,
    ),
}

# Exported dictionary contract consumed automatically by interface/screen_state.py (SCRUM-23)
DIFFICULTY_PROFILES: dict[str, dict[str, Any]] = {
    lvl.value: cfg.to_dict() for lvl, cfg in DIFFICULTY_CONFIGS.items()
}


def normalize_difficulty(level: str | DifficultyLevel | None) -> DifficultyLevel:
    """Coerce string or Enum input into a valid DifficultyLevel (defaults to MEDIUM)."""
    if level is None:
        return DifficultyLevel.MEDIUM
    if isinstance(level, DifficultyLevel):
        return level
    cleaned = str(level).strip().lower()
    try:
        return DifficultyLevel(cleaned)
    except ValueError as exc:
        valid = ", ".join(item.value for item in DifficultyLevel)
        raise ValueError(f"Unknown difficulty '{level}'. Expected one of: {valid}") from exc


def get_difficulty_config(level: str | DifficultyLevel | None = None) -> DifficultyConfig:
    """Return the immutable DifficultyConfig for the requested tier."""
    normalized = normalize_difficulty(level)
    return DIFFICULTY_CONFIGS[normalized]


def get_agent_search_settings(level: str | DifficultyLevel | None = None) -> dict[str, Any]:
    """Configuration helper returning agent-ready search parameters for the chosen tier."""
    return get_difficulty_config(level).to_agent_kwargs()


def search_depth_for_difficulty(
    level: str | DifficultyLevel | None = None,
) -> int:
    """
    Return the Minimax/Alpha-Beta search depth for the chosen difficulty.

    Used by the match controller (SCRUM-25) to translate a user-selected GUI
    tier into a concrete search setting for ``create_players``.
    """
    return get_difficulty_config(level).depth
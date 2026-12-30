"""Explicit Application State Machine, Transition Map & Configuration Contracts."""

from dataclasses import dataclass, field
from enum import Enum, auto
import importlib
from typing import Protocol


class AppState(Enum):
    """All distinct UI screens and modal overlays in the Quoridor AI application."""

    START_MENU = auto()
    CONTROLS_MODAL = auto()
    SETTINGS_MODAL = auto()
    MODE_SELECT = auto()
    AI_LEVEL_SELECT = auto()
    GAMEPLAY = auto()
    PAUSE_OVERLAY = auto()
    GAME_OVER = auto()


# Documented, deterministic state transition map
VALID_TRANSITIONS: dict[AppState, frozenset[AppState]] = {
    AppState.START_MENU: frozenset({
        AppState.MODE_SELECT,
        AppState.CONTROLS_MODAL,
        AppState.SETTINGS_MODAL,
    }),
    AppState.CONTROLS_MODAL: frozenset({
        AppState.START_MENU,
        AppState.PAUSE_OVERLAY,  # Return to pause if opened from pause overlay
    }),
    AppState.SETTINGS_MODAL: frozenset({
        AppState.START_MENU,
        AppState.PAUSE_OVERLAY,
    }),
    AppState.MODE_SELECT: frozenset({
        AppState.START_MENU,
        AppState.AI_LEVEL_SELECT,
        AppState.GAMEPLAY,  # Direct transition when mode == "human_vs_human"
    }),
    AppState.AI_LEVEL_SELECT: frozenset({
        AppState.MODE_SELECT,
        AppState.GAMEPLAY,
    }),
    AppState.GAMEPLAY: frozenset({
        AppState.PAUSE_OVERLAY,
        AppState.GAME_OVER,
    }),
    AppState.PAUSE_OVERLAY: frozenset({
        AppState.GAMEPLAY,        # Resume or Restart
        AppState.SETTINGS_MODAL,  # Adjust SFX / Hints mid-match
        AppState.CONTROLS_MODAL,  # How to Play while paused
        AppState.START_MENU,      # Quit to Menu
    }),
    AppState.GAME_OVER: frozenset({
        AppState.GAMEPLAY,        # Rematch
        AppState.START_MENU,      # Return to Menu
    }),
}


class InvalidStateTransitionError(RuntimeError):
    """Raised when attempting an illegal screen transition."""


class SettingsStore(Protocol):
    """Interface for reading/writing user preferences.

    Implemented by default with :class:`InMemorySettings` and persistently by
    :class:`interface.settings_store.JsonSettingsStore`.
    """

    @property
    def sound_enabled(self) -> bool: ...

    @sound_enabled.setter
    def sound_enabled(self, value: bool) -> None: ...

    @property
    def hints_enabled(self) -> bool: ...

    @hints_enabled.setter
    def hints_enabled(self, value: bool) -> None: ...

    @property
    def theme(self) -> str: ...

    @theme.setter
    def theme(self, value: str) -> None: ...


@dataclass
class InMemorySettings:
    """Default runtime settings store.

    :class:`interface.settings_store.JsonSettingsStore` can be swapped in for
    persistent preferences; the UI only relies on this attribute interface.
    """

    sound_enabled: bool = True
    hints_enabled: bool = True
    theme: str = "tabletop"


@dataclass(frozen=True)
class DifficultyProfile:
    """Represents an AI difficulty tier supplied by SCRUM-26."""

    key: str          # e.g., "easy", "medium", "hard"
    label: str        # e.g., "Easy", "Medium", "Hard"
    description: str  # Short player-facing summary
    config: dict = field(default_factory=dict)


def resolve_scrum26_profiles() -> list[DifficultyProfile]:
    """
    Attempt to load final AI difficulty profiles from SCRUM-26 modules.
    Returns an empty list if SCRUM-26 is not yet integrated so the UI never
    hard-codes competing AI behavior.
    """
    candidate_modules = ("ai.difficulty", "ai.levels", "simulation.agents_config")
    for mod_name in candidate_modules:
        try:
            mod = importlib.import_module(mod_name)
        except ImportError:
            continue

        raw_profiles = getattr(mod, "DIFFICULTY_PROFILES", None)
        if isinstance(raw_profiles, dict) and raw_profiles:
            profiles: list[DifficultyProfile] = []
            for key, cfg in raw_profiles.items():
                cfg_dict = dict(cfg) if isinstance(cfg, dict) else {"value": cfg}
                profiles.append(
                    DifficultyProfile(
                        key=str(key).lower(),
                        label=str(cfg_dict.get("label", str(key).title())),
                        description=str(cfg_dict.get("description", f"{str(key).title()} AI opponent")),
                        config=cfg_dict,
                    )
                )
            return profiles

    return []


@dataclass
class MatchConfig:
    """Final match configuration passed to SCRUM-16 / SCRUM-17 / SCRUM-25 on match launch."""

    mode: str = "human_vs_ai"  # "human_vs_human" | "human_vs_ai" | "ai_vs_ai"
    difficulty: DifficultyProfile | None = None
    human_side: str = "red"    # Red starts at row 8 -> goal row 0


class ScreenStateMachine:
    """
    Pure-Python state machine governing screen navigation and exit lifecycle.
    Decoupled from game rules and board state.
    """

    def __init__(
        self,
        settings: SettingsStore | None = None,
        difficulty_profiles: list[DifficultyProfile] | None = None,
    ) -> None:
        self.state: AppState = AppState.START_MENU
        self._previous_state: AppState = AppState.START_MENU
        self.settings: SettingsStore = settings or InMemorySettings()
        self.difficulty_profiles: list[DifficultyProfile] = (
            difficulty_profiles if difficulty_profiles is not None else resolve_scrum26_profiles()
        )
        self.match_config: MatchConfig = MatchConfig()
        self.should_exit: bool = False

    @property
    def has_ai_levels(self) -> bool:
        """True when SCRUM-26 difficulty profiles are available for selection."""
        return len(self.difficulty_profiles) > 0

    def transition_to(self, target: AppState) -> AppState:
        """Validate and execute a transition to `target`."""
        if target == self.state:
            return self.state
        allowed = VALID_TRANSITIONS.get(self.state, frozenset())
        if target not in allowed:
            raise InvalidStateTransitionError(
                f"Cannot transition from {self.state.name} to {target.name}"
            )
        self._previous_state = self.state
        self.state = target
        return self.state

    # --- High-level navigation actions ---

    def open_play(self) -> AppState:
        return self.transition_to(AppState.MODE_SELECT)

    def open_controls(self) -> AppState:
        return self.transition_to(AppState.CONTROLS_MODAL)

    def open_settings(self) -> AppState:
        return self.transition_to(AppState.SETTINGS_MODAL)

    def select_mode(self, mode: str) -> AppState:

        if mode not in ("human_vs_human", "human_vs_ai", "ai_vs_ai"):
            raise ValueError(f"Unsupported mode: {mode}")
        self.match_config.mode = mode
        if mode == "human_vs_human":
            self.match_config.difficulty = None
            return self.transition_to(AppState.GAMEPLAY)

        if self.has_ai_levels:
            return self.transition_to(AppState.AI_LEVEL_SELECT)

        # Fallback if SCRUM-26 profiles are not yet registered
        self.match_config.difficulty = None
        return self.transition_to(AppState.GAMEPLAY)

    def select_difficulty(self, profile: DifficultyProfile) -> AppState:
        self.match_config.difficulty = profile
        return self.transition_to(AppState.GAMEPLAY)

    def go_back(self) -> AppState:
        """Navigate cleanly back to the preceding screen."""
        if self.state == AppState.CONTROLS_MODAL:
            return self.transition_to(
                AppState.PAUSE_OVERLAY
                if self._previous_state == AppState.PAUSE_OVERLAY
                else AppState.START_MENU
            )
        if self.state == AppState.SETTINGS_MODAL:
            target = (
                AppState.PAUSE_OVERLAY
                if self._previous_state == AppState.PAUSE_OVERLAY
                else AppState.START_MENU
            )
            return self.transition_to(target)
        if self.state == AppState.MODE_SELECT:
            return self.transition_to(AppState.START_MENU)
        if self.state == AppState.AI_LEVEL_SELECT:
            return self.transition_to(AppState.MODE_SELECT)
        return self.state

    # --- Gameplay / Pause / Game Over callbacks ---

    def pause_game(self) -> AppState:
        return self.transition_to(AppState.PAUSE_OVERLAY)

    def resume_game(self) -> AppState:
        return self.transition_to(AppState.GAMEPLAY)

    def restart_match(self) -> AppState:
        return self.transition_to(AppState.GAMEPLAY)

    def trigger_game_over(self) -> AppState:
        return self.transition_to(AppState.GAME_OVER)

    def rematch(self) -> AppState:
        return self.transition_to(AppState.GAMEPLAY)

    def return_to_menu(self) -> AppState:
        return self.transition_to(AppState.START_MENU)

    def request_exit(self) -> None:
        self.should_exit = True
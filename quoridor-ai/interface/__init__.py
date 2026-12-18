"""GUI rendering, coordinate translation, and screen navigation layer for Quoridor AI."""

from interface.ai_worker import AIRequest, AIResult, AIWorker
from interface.app import AsyncAIAgent, QuoridorApp
from interface.board_view import BoardView, apply_window_branding, draw_path_hint
from interface.coords import (
    cell_center,
    cell_to_rect,
    screen_to_cell,
    screen_to_wall_anchor,
    wall_to_rect,
)
from interface.gameplay_input import (
    ActionFeedback,
    GameplayInputAdapter,
    to_board_snapshot,
)
from interface.hud_sidebar import GameplayHUD, MoveHistoryBuffer, MoveLogEntry
from interface.menus import MenuNavigator
from interface.screen_state import (
    VALID_TRANSITIONS,
    AppState,
    DifficultyProfile,
    InMemorySettings,
    InvalidStateTransitionError,
    MatchConfig,
    ScreenStateMachine,
    SettingsStore,
    resolve_scrum26_profiles,
)
from interface.themes import (
    SIDEBAR_PAD,
    SIDEBAR_W,
    SIDEBAR_X,
    THEMES,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
    BoardTheme,
)

__all__ = [
    "AIRequest",
    "AIResult",
    "AIWorker",
    "ActionFeedback",
    "AppState",
    "AsyncAIAgent",
    "BoardTheme",
    "BoardView",
    "DifficultyProfile",
    "GameplayHUD",
    "GameplayInputAdapter",
    "InMemorySettings",
    "InvalidStateTransitionError",
    "MatchConfig",
    "MenuNavigator",
    "QuoridorApp",
    "MoveHistoryBuffer",
    "MoveLogEntry",
    "SIDEBAR_PAD",
    "SIDEBAR_W",
    "SIDEBAR_X",
    "ScreenStateMachine",
    "SettingsStore",
    "THEMES",
    "VALID_TRANSITIONS",
    "WINDOW_HEIGHT",
    "WINDOW_WIDTH",
    "apply_window_branding",
    "cell_center",
    "cell_to_rect",
    "draw_path_hint",
    "resolve_scrum26_profiles",
    "screen_to_cell",
    "screen_to_wall_anchor",
    "to_board_snapshot",
    "wall_to_rect",
]
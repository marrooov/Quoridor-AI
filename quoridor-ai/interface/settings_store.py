"""Persistent JSON-backed preferences store for Quoridor AI.

Preferences are saved to ``settings.json`` in the project root by default.
Reads are defensive: a missing, unreadable, or corrupt file falls back to
safe defaults instead of crashing the application.  Writes are atomic
(temp file + replace) and never raise into the UI event loop.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

DEFAULT_SETTINGS_PATH = Path(__file__).resolve().parent.parent / "settings.json"
VALID_THEMES = ("tabletop", "midnight")

_DEFAULTS: dict[str, Any] = {
    "sound_enabled": True,
    "hints_enabled": True,
    "theme": "tabletop",
}


class JsonSettingsStore:
    """JSON-backed implementation of the interface ``SettingsStore`` protocol."""

    def __init__(self, path: str | os.PathLike | None = None) -> None:
        self.path: Path = Path(path) if path is not None else DEFAULT_SETTINGS_PATH
        self._sound_enabled: bool = bool(_DEFAULTS["sound_enabled"])
        self._hints_enabled: bool = bool(_DEFAULTS["hints_enabled"])
        self._theme: str = str(_DEFAULTS["theme"])
        self.load()

    # -- Individual preferences ---------------------------------------

    @property
    def sound_enabled(self) -> bool:
        return self._sound_enabled

    @sound_enabled.setter
    def sound_enabled(self, value: bool) -> None:
        self._sound_enabled = bool(value)
        self.save()

    @property
    def hints_enabled(self) -> bool:
        return self._hints_enabled

    @hints_enabled.setter
    def hints_enabled(self, value: bool) -> None:
        self._hints_enabled = bool(value)
        self.save()

    @property
    def theme(self) -> str:
        return self._theme

    @theme.setter
    def theme(self, value: str) -> None:
        key = str(value).strip().lower() if isinstance(value, str) else ""
        self._theme = key if key in VALID_THEMES else str(_DEFAULTS["theme"])
        self.save()

    # -- Persistence ----------------------------------------------------

    def as_dict(self) -> dict[str, Any]:
        return {
            "sound_enabled": self._sound_enabled,
            "hints_enabled": self._hints_enabled,
            "theme": self._theme,
        }

    def load(self) -> None:
        """Load preferences from disk, falling back to defaults on any error."""
        self._sound_enabled = bool(_DEFAULTS["sound_enabled"])
        self._hints_enabled = bool(_DEFAULTS["hints_enabled"])
        self._theme = str(_DEFAULTS["theme"])
        try:
            raw = self.path.read_text(encoding="utf-8")
            data = json.loads(raw)
        except (OSError, UnicodeError, json.JSONDecodeError, ValueError):
            return
        if not isinstance(data, dict):
            return

        for key in ("sound_enabled", "hints_enabled"):
            if key in data and isinstance(data[key], bool):
                setattr(self, f"_{key}", data[key])

        raw_theme = data.get("theme")
        if isinstance(raw_theme, str):
            theme_key = raw_theme.strip().lower()
            if theme_key in VALID_THEMES:
                self._theme = theme_key

    def save(self) -> bool:
        """Persist preferences atomically; return True on success."""
        tmp_path = self.path.with_name(self.path.name + ".tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp_path.write_text(
                json.dumps(self.as_dict(), indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            os.replace(tmp_path, self.path)
            return True
        except (OSError, TypeError, ValueError):
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass
            return False


# Friendly alias for callers that prefer an explicit name.
PersistentSettingsStore = JsonSettingsStore

__all__ = [
    "DEFAULT_SETTINGS_PATH",
    "JsonSettingsStore",
    "PersistentSettingsStore",
    "VALID_THEMES",
]

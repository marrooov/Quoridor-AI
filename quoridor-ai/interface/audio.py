"""Optional, defensive sound-effect manager for Quoridor AI.

* Respects the live ``sound_enabled`` setting on every play request.
* Uses optional audio files from ``assets/audio/`` when present, otherwise
  falls back to short synthesized tones so the app still has subtle feedback
  without any bundled audio assets.
* Missing audio assets, a missing audio device, or a dummy SDL audio driver
  never crash the UI: failures simply disable playback silently.
"""

from __future__ import annotations

import io
import math
import struct
import time
import wave
from pathlib import Path
from typing import Any

import pygame

AUDIO_DIR = Path(__file__).resolve().parent.parent / "assets" / "audio"

# event name -> (frequency Hz, duration seconds, volume 0..1, optional sweep)
_SYNTH_SPECS: dict[str, tuple[float, float, float, float]] = {
    "button_hover": (720.0, 0.035, 0.10, 0.0),
    "button_click": (540.0, 0.055, 0.18, 40.0),
    "toggle": (660.0, 0.060, 0.16, 80.0),
    "move": (330.0, 0.090, 0.22, 90.0),
    "wall": (170.0, 0.110, 0.30, -30.0),
    "invalid": (150.0, 0.130, 0.24, -40.0),
    "match_complete": (880.0, 0.260, 0.28, 220.0),
}

_SAMPLE_RATE = 44100
_THROTTLE_SECONDS = 0.035


def _synthesize_wav(freq: float, duration: float, sweep: float) -> bytes:
    """Build a tiny mono 16-bit WAV buffer with a soft attack/release."""
    frames = max(1, int(_SAMPLE_RATE * duration))
    samples = bytearray()
    phase = 0.0
    for i in range(frames):
        t = i / frames
        hz = max(40.0, freq + sweep * t)
        phase += math.tau * hz / _SAMPLE_RATE
        # Soft envelope to avoid clicks and keep the cue subtle.
        env = min(1.0, i / max(1, frames * 0.12)) * (1.0 - t) ** 1.8
        value = int(32767 * 0.55 * env * math.sin(phase))
        samples.extend(struct.pack("<h", max(-32768, min(32767, value))))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(_SAMPLE_RATE)
        wav.writeframes(bytes(samples))
    return buf.getvalue()


class SoundManager:
    """Small wrapper around pygame.mixer that never raises into the UI."""

    def __init__(
        self,
        settings: Any | None = None,
        assets_dir: str | Path | None = None,
        *,
        enabled: bool = True,
    ) -> None:
        self._settings = settings
        self._assets_dir = Path(assets_dir) if assets_dir is not None else AUDIO_DIR
        self._enabled = bool(enabled)
        self._available = False
        self._initialized = False
        self._sounds: dict[str, Any] = {}
        self._last_played: dict[str, float] = {}
        self._muted = False

    # ------------------------------------------------------------------
    # Availability / settings
    # ------------------------------------------------------------------

    @property
    def available(self) -> bool:
        return self._available and not self._muted

    @property
    def sound_enabled(self) -> bool:
        settings = self._settings
        if settings is not None:
            try:
                return bool(getattr(settings, "sound_enabled", True))
            except Exception:
                return False
        return self._enabled

    def set_settings(self, settings: Any | None) -> None:
        self._settings = settings

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = bool(enabled)

    def _ensure_initialized(self) -> bool:
        if self._initialized:
            return self._available
        self._initialized = True
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=_SAMPLE_RATE, size=-16, channels=1, buffer=256)
            if not pygame.mixer.get_init():
                self._available = False
                return False
            self._available = True
        except Exception:
            self._available = False
        return self._available

    def _load_sound(self, name: str) -> Any | None:
        if name in self._sounds:
            return self._sounds[name]
        sound = None
        # 1. Optional bundled asset (wav/ogg/mp3) if present.
        for ext in (".wav", ".ogg", ".mp3"):
            candidate = self._assets_dir / f"{name}{ext}"
            if candidate.is_file():
                try:
                    sound = pygame.mixer.Sound(str(candidate))
                    break
                except Exception:
                    sound = None
        # 2. Synthesized fallback when the asset is absent/unreadable.
        if sound is None and name in _SYNTH_SPECS:
            try:
                freq, duration, volume, sweep = _SYNTH_SPECS[name]
                raw = _synthesize_wav(freq, duration, sweep)
                sound = pygame.mixer.Sound(file=io.BytesIO(raw))
                try:
                    sound.set_volume(volume)
                except Exception:
                    pass
            except Exception:
                sound = None
        self._sounds[name] = sound
        return sound

    # ------------------------------------------------------------------
    # Playback
    # ------------------------------------------------------------------

    def play(self, name: str) -> bool:
        """Play a named cue if sound is enabled and audio is usable.

        Always returns without raising; returns True when a cue was triggered.
        """
        try:
            if not self.sound_enabled:
                return False
            if self._muted:
                return False
            now = time.monotonic()
            if now - self._last_played.get(name, -1.0) < _THROTTLE_SECONDS:
                return False
            if not self._ensure_initialized():
                return False
            sound = self._load_sound(name)
            if sound is None:
                return False
            sound.play()
            self._last_played[name] = now
            return True
        except Exception:
            return False

    def stop_all(self) -> None:
        try:
            pygame.mixer.stop()
        except Exception:
            pass

    def shutdown(self) -> None:
        """Release sound resources; safe to call multiple times."""
        self._muted = True
        self._sounds.clear()
        self.stop_all()


__all__ = ["AUDIO_DIR", "SoundManager"]

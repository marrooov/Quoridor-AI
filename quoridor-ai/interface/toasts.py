"""Non-blocking toast notifications for game feedback.

Toasts are purely visual: they are advanced by ``update(dt)`` in the main
loop, drawn on top of the active scene, and never intercept mouse/keyboard
events or delay AI/controller processing.  Duplicate adjacent messages are
coalesced so rapid repeated clicks do not stack identical bubbles.
"""

from __future__ import annotations

from dataclasses import dataclass

import pygame

from interface.themes import WINDOW_HEIGHT, WINDOW_WIDTH
from interface.ui_widgets import PALETTE, MenuFonts


@dataclass
class Toast:
    message: str
    kind: str = "info"  # "info" | "success" | "warning" | "error"
    duration: float = 2.4
    elapsed: float = 0.0

    @property
    def remaining(self) -> float:
        return max(0.0, self.duration - self.elapsed)

    @property
    def expired(self) -> bool:
        return self.elapsed >= self.duration


class ToastManager:
    """Bounded stack of timed notifications anchored at the bottom-center."""

    def __init__(self, max_visible: int = 3, max_message_chars: int = 120) -> None:
        self.max_visible = max(1, int(max_visible))
        self.max_message_chars = max(16, int(max_message_chars))
        self._toasts: list[Toast] = []
        self._font_cache: tuple[pygame.font.Font, pygame.font.Font] | None = None

    @property
    def toasts(self) -> list[Toast]:
        return list(self._toasts)

    def __len__(self) -> int:
        return len(self._toasts)

    def show(self, message: str, kind: str = "info", duration: float = 2.4) -> Toast | None:
        """Queue a toast without blocking or touching game state."""
        text = str(message or "").strip()
        if not text:
            return None
        if len(text) > self.max_message_chars:
            text = text[: self.max_message_chars - 1].rstrip() + "…"
        if self._toasts and self._toasts[-1].message == text and self._toasts[-1].kind == kind:
            # Refresh the existing bubble instead of stacking duplicates.
            self._toasts[-1].elapsed = 0.0
            return self._toasts[-1]
        toast = Toast(message=text, kind=kind, duration=max(0.2, float(duration)))
        self._toasts.append(toast)
        while len(self._toasts) > self.max_visible:
            self._toasts.pop(0)
        return toast

    def clear(self) -> None:
        self._toasts.clear()

    def update(self, dt: float) -> None:
        if not self._toasts:
            return
        step = max(0.0, float(dt))
        for toast in self._toasts:
            toast.elapsed += step
        self._toasts = [t for t in self._toasts if not t.expired]

    def _get_fonts(self, fonts: MenuFonts | None) -> tuple[pygame.font.Font, pygame.font.Font]:
        if fonts is not None:
            return fonts.body_bold, fonts.caption
        if self._font_cache is None:
            if not pygame.font.get_init():
                pygame.font.init()
            body = pygame.font.SysFont(["segoeui", "arial"], 15, bold=True)
            caption = pygame.font.SysFont(["segoeui", "arial"], 12, bold=False)
            self._font_cache = (body, caption)
        return self._font_cache

    def draw(self, surface: pygame.Surface, fonts: MenuFonts | None = None) -> None:
        """Render active toasts (read-only; safe to call from any screen)."""
        if not self._toasts:
            return
        try:
            body_font, small_font = self._get_fonts(fonts)
            sw = surface.get_width() or WINDOW_WIDTH
            sh = surface.get_height() or WINDOW_HEIGHT
            base_y = sh - 34
            gap = 8
            for toast in reversed(self._toasts):
                if toast.kind in ("success", "accepted"):
                    accent = PALETTE.success_accent
                    tag = "OK"
                elif toast.kind in ("error", "rejected", "warning"):
                    accent = PALETTE.primary_accent if toast.kind != "warning" else PALETTE.gold_accent
                    tag = "NOTICE"
                else:
                    accent = PALETTE.gold_accent
                    tag = "INFO"

                # Fade in/out smoothly using remaining time; never blocks.
                fade_in = min(1.0, toast.elapsed / 0.12 + 0.25)
                fade_out = min(1.0, toast.remaining / 0.25)
                alpha = int(255 * max(0.0, min(fade_in, fade_out)))

                text_surf = body_font.render(toast.message, True, PALETTE.text_primary)
                tag_surf = small_font.render(tag, True, accent)
                pad_x = 14
                w = min(sw - 32, max(180, text_surf.get_width() + tag_surf.get_width() + pad_x * 3 + 16))
                h = max(36, text_surf.get_height() + 16)
                rect = pygame.Rect((sw - w) // 2, base_y - h, w, h)

                bubble = pygame.Surface((w, h), pygame.SRCALPHA)
                shadow = pygame.Rect(2, 3, w, h)
                pygame.draw.rect(bubble, (5, 7, 11, int(120 * alpha / 255)), shadow, border_radius=11)
                pygame.draw.rect(bubble, (*PALETTE.panel_bg[:3], int(240 * alpha / 255)), (0, 0, w, h), border_radius=11)
                pygame.draw.rect(bubble, (*accent, int(230 * alpha / 255)), (0, 0, w, h), width=2, border_radius=11)
                # Accent bar on the left edge.
                pygame.draw.rect(bubble, (*accent, alpha), (0, 8, 4, h - 16), border_radius=2)

                text_surf.set_alpha(alpha)
                tag_surf.set_alpha(alpha)
                bubble.blit(tag_surf, (pad_x, h // 2 - tag_surf.get_height() // 2))
                bubble.blit(
                    text_surf,
                    (pad_x + tag_surf.get_width() + 10, h // 2 - text_surf.get_height() // 2),
                )
                surface.blit(bubble, rect.topleft)
                base_y = rect.top - gap
        except Exception:
            # Visual notifications must never break rendering.
            return


__all__ = ["Toast", "ToastManager"]

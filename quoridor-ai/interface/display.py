"""Window viewport helpers for the windowed, full-screen-filling game window.

The whole UI is designed on a fixed logical canvas (``WINDOW_WIDTH`` x
``WINDOW_HEIGHT``).  :class:`Viewport` scales that canvas uniformly to fit the
real window (never stretching it), centers it, and maps mouse coordinates
between window space and design space.
"""

from __future__ import annotations

import pygame


class Viewport:
    """Maps the fixed design canvas onto the real window."""

    def __init__(self, window_size: tuple[int, int], design_size: tuple[int, int]) -> None:
        ww = max(1, int(window_size[0]))
        wh = max(1, int(window_size[1]))
        dw = max(1, int(design_size[0]))
        dh = max(1, int(design_size[1]))
        self.window_w = ww
        self.window_h = wh
        self.design_w = dw
        self.design_h = dh
        self.scale = min(ww / dw, wh / dh)
        self.content_w = max(1, int(round(dw * self.scale)))
        self.content_h = max(1, int(round(dh * self.scale)))
        self.offset_x = (ww - self.content_w) // 2
        self.offset_y = (wh - self.content_h) // 2
        self.identity = (
            ww == dw
            and wh == dh
            and self.content_w == dw
            and self.content_h == dh
        )

    def window_to_design(self, pos: tuple[int, int] | tuple[float, float]) -> tuple[int, int]:
        """Convert a mouse position in window space to design-space pixels."""
        if self.identity:
            return (int(pos[0]), int(pos[1]))
        x = (pos[0] - self.offset_x) / self.scale
        y = (pos[1] - self.offset_y) / self.scale
        return (int(round(x)), int(round(y)))

    def present(
        self,
        screen: pygame.Surface,
        design_surface: pygame.Surface,
        background: tuple[int, int, int],
    ) -> None:
        """Scale and blit the design canvas onto the window, centered."""
        screen.fill(background)
        if self.identity:
            screen.blit(design_surface, (0, 0))
            return
        scaled = pygame.transform.smoothscale(
            design_surface, (self.content_w, self.content_h)
        )
        screen.blit(scaled, (self.offset_x, self.offset_y))


_active_viewport: Viewport | None = None


def set_active_viewport(viewport: Viewport | None) -> None:
    """Remember the current viewport so hover helpers can map the mouse."""
    global _active_viewport
    _active_viewport = viewport


def design_mouse_pos() -> tuple[int, int]:
    """Current mouse position in design-space coordinates."""
    pos = pygame.mouse.get_pos()
    viewport = _active_viewport
    if viewport is None or viewport.identity:
        return pos
    return viewport.window_to_design(pos)


__all__ = ["Viewport", "design_mouse_pos", "set_active_viewport"]

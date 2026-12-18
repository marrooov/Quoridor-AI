"""Documented entry point for the Quoridor AI desktop application.

Run from the ``quoridor-ai`` directory:

    python main.py

The application opens on the branded Start Menu and integrates every screen,
the gameplay board/HUD, human mouse/keyboard input, and background AI turns.
"""

from __future__ import annotations

from interface.app import QuoridorApp


def main() -> int:
    """Launch the complete desktop application."""
    return QuoridorApp().run()


if __name__ == "__main__":
    raise SystemExit(main())

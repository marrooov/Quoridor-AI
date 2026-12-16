"""Shared positions and helpers for comparing Minimax with Alpha-Beta."""

from unittest.mock import patch

from ai import minimax as mm
from game.game_state import create_initial_state


def make_state(red=(8, 4), blue=(0, 4), walls=(10, 10), turn="Red",
               horizontal=(), vertical=()):
    state = create_initial_state()

    for name, position, count in zip(("Red", "Blue"), (red, blue), walls):
        state["players"][name]["position"] = position
        state["players"][name]["walls_remaining"] = count

    state["walls"]["horizontal"] = list(horizontal)
    state["walls"]["vertical"] = list(vertical)
    state["current_player"] = turn

    return state


def run_minimax(state, depth):
    """Return (score, action, nodes) without changing ai/minimax.py."""

    nodes = 0
    original = mm.minimax

    def counting(*args):
        nonlocal nodes
        nodes += 1
        return original(*args)

    # The recursion looks up the module name, so every node is counted.
    with patch.object(mm, "minimax", counting):
        score, action = mm.minimax(state, depth, state["current_player"])

    return score, action, nodes

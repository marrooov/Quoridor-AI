"""BFS pathfinding on the Quoridor board.

Pawns are ignored (only walls and board edges block movement),
so the result is the shortest wall-free-of-pawns route to the goal row.
Works on any state, including temporary copies used to test a wall.
"""

from collections import deque

from game.movement import DIRECTIONS, can_step

TARGET_ROWS = {
    "Red": 0,
    "Blue": 8,
}


def get_neighbors(position, state):
    """Return adjacent cells reachable through unblocked passages."""

    neighbors = []

    for dr, dc in DIRECTIONS:
        destination = (position[0] + dr, position[1] + dc)

        if can_step(state, position, destination):
            neighbors.append(destination)

    return neighbors


def find_shortest_path(state, player, return_path=False):
    """Breadth-first search from the player's pawn to its target row.

    Returns the shortest path length (number of steps), or the full list
    of cells (start to goal) if return_path=True.
    Returns None when no route exists.
    """

    start = state["players"][player]["position"]
    target_row = TARGET_ROWS[player]

    if start[0] == target_row:
        return [start] if return_path else 0

    queue = deque([start])
    parent = {start: None}  # also acts as the visited set

    while queue:
        current = queue.popleft()

        for neighbor in get_neighbors(current, state):
            if neighbor in parent:
                continue

            parent[neighbor] = current

            if neighbor[0] == target_row:
                path = []
                cell = neighbor
                while cell is not None:
                    path.append(cell)
                    cell = parent[cell]
                path.reverse()

                return path if return_path else len(path) - 1

            queue.append(neighbor)

    return None
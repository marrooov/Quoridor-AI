"""BFS pathfinding on the Quoridor board.

Pawns are ignored (only walls and board edges block movement),
so the result is the shortest wall-only route to the goal row.
Works on any state, including temporary copies used to test a wall.

The search uses flat cell indices (row * 9 + col) with pre-collected wall
sets instead of per-cell helper calls, which makes it several times faster
for the AI's hot path while keeping the public API unchanged.
"""

from collections import deque

from game.movement import DIRECTIONS, can_step

TARGET_ROWS = {
    "Red": 0,
    "Blue": 8,
}

_BOARD = 9
_CELLS = _BOARD * _BOARD
_UNVISITED = 255


def get_neighbors(position, state):
    """Return adjacent cells reachable through unblocked passages."""

    neighbors = []

    for dr, dc in DIRECTIONS:
        destination = (position[0] + dr, position[1] + dc)

        if can_step(state, position, destination):
            neighbors.append(destination)

    return neighbors


def _wall_sets(state):
    """Return (horizontal, vertical) wall sets for fast membership checks."""
    walls = state["walls"]
    horizontal = walls["horizontal"]
    vertical = walls["vertical"]
    if not isinstance(horizontal, (set, frozenset)):
        horizontal = set(horizontal)
    if not isinstance(vertical, (set, frozenset)):
        vertical = set(vertical)
    return horizontal, vertical


def _bfs_distance(sr, sc, target_row, h, v):
    """Shortest number of steps from (sr, sc) to ``target_row``, or None."""
    if sr == target_row:
        return 0

    dist = bytearray([_UNVISITED]) * _CELLS
    start = sr * _BOARD + sc
    dist[start] = 0
    queue = [start]
    head = 0

    while head < len(queue):
        idx = queue[head]
        head += 1
        r, c = divmod(idx, _BOARD)
        nd = dist[idx] + 1

        # Up: vertical edge between (r-1, c) and (r, c).
        if r > 0:
            rr = r - 1
            if (rr, c) not in h and (rr, c - 1) not in h:
                ni = idx - _BOARD
                if dist[ni] == _UNVISITED:
                    if rr == target_row:
                        return nd
                    dist[ni] = nd
                    queue.append(ni)

        # Down: vertical edge between (r, c) and (r+1, c).
        if r < 8:
            if (r, c) not in h and (r, c - 1) not in h:
                ni = idx + _BOARD
                if dist[ni] == _UNVISITED:
                    rr = r + 1
                    if rr == target_row:
                        return nd
                    dist[ni] = nd
                    queue.append(ni)

        # Left: horizontal edge between (r, c-1) and (r, c).
        if c > 0:
            cc = c - 1
            if (r, cc) not in v and (r - 1, cc) not in v:
                ni = idx - 1
                if dist[ni] == _UNVISITED:
                    dist[ni] = nd
                    queue.append(ni)

        # Right: horizontal edge between (r, c) and (r, c+1).
        if c < 8:
            if (r, c) not in v and (r - 1, c) not in v:
                ni = idx + 1
                if dist[ni] == _UNVISITED:
                    dist[ni] = nd
                    queue.append(ni)

    return None


def _bfs_path(sr, sc, target_row, h, v):
    """Shortest path as a list of (row, col) cells, or None."""
    start = sr * _BOARD + sc
    if sr == target_row:
        return [(sr, sc)]

    parent = [-1] * _CELLS
    visited = bytearray(_CELLS)
    visited[start] = 1
    queue = [start]
    head = 0
    goal_idx = -1

    while head < len(queue):
        idx = queue[head]
        head += 1
        r, c = divmod(idx, _BOARD)

        # Collect reachable neighbors of this cell.
        if r > 0:
            rr = r - 1
            if (rr, c) not in h and (rr, c - 1) not in h:
                ni = idx - _BOARD
                if not visited[ni]:
                    visited[ni] = 1
                    parent[ni] = idx
                    if rr == target_row:
                        goal_idx = ni
                        break
                    queue.append(ni)
        if r < 8:
            if (r, c) not in h and (r, c - 1) not in h:
                ni = idx + _BOARD
                if not visited[ni]:
                    visited[ni] = 1
                    parent[ni] = idx
                    if r + 1 == target_row:
                        goal_idx = ni
                        break
                    queue.append(ni)
        if c > 0:
            cc = c - 1
            if (r, cc) not in v and (r - 1, cc) not in v:
                ni = idx - 1
                if not visited[ni]:
                    visited[ni] = 1
                    parent[ni] = idx
                    queue.append(ni)
        if c < 8:
            if (r, c) not in v and (r - 1, c) not in v:
                ni = idx + 1
                if not visited[ni]:
                    visited[ni] = 1
                    parent[ni] = idx
                    queue.append(ni)

    if goal_idx == -1:
        return None

    path = []
    cell = goal_idx
    while cell != -1:
        path.append(divmod(cell, _BOARD))
        cell = parent[cell]
    path.reverse()
    return path


def shortest_distance(sr, sc, target_row, horizontal_walls, vertical_walls):
    """Shortest distance using pre-built wall sets (used by AI hot paths)."""
    return _bfs_distance(sr, sc, target_row, horizontal_walls, vertical_walls)


def shortest_path_edges(sr, sc, target_row, horizontal_walls, vertical_walls):
    """Return the set of edges (as sorted index pairs) on one shortest path.

    Returns None when no route exists.
    """
    path = _bfs_path(sr, sc, target_row, horizontal_walls, vertical_walls)
    if path is None:
        return None
    edges = set()
    previous = None
    for r, c in path:
        idx = r * _BOARD + c
        if previous is not None:
            edges.add((previous, idx) if previous < idx else (idx, previous))
        previous = idx
    return edges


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

    horizontal, vertical = _wall_sets(state)
    if return_path:
        return _bfs_path(int(start[0]), int(start[1]), target_row, horizontal, vertical)
    return _bfs_distance(int(start[0]), int(start[1]), target_row, horizontal, vertical)

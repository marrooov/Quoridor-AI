"""Background AI turn worker for the Quoridor AI desktop application.

The worker owns a single daemon thread and communicates exclusively through
``queue.Queue`` objects.  Callers submit a *snapshot* of the game state and an
agent; the worker computes the action off the Pygame main thread and returns an
:class:`AIResult`.  This module is intentionally Pygame-free.

Safety properties:

* state is deep-copied before it crosses the thread boundary, so a worker can
  never mutate the live controller state;
* actions are deep-copied on the way back;
* agent exceptions are captured into ``AIResult.error`` and never kill the
  worker thread;
* :meth:`AIWorker.cancel_pending` invalidates in-flight/queued work (for
  example when a match is restarted) and discards its stale results;
* :meth:`AIWorker.shutdown` stops the thread cleanly (bounded join so a deep
  search can never hang application exit).
"""

from __future__ import annotations

import copy
import queue
import threading
import time
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class AIRequest:
    """Work item passed from the main thread to the worker thread."""

    request_id: int
    generation: int
    side: str
    state: dict
    agent: Any


@dataclass(frozen=True)
class AIResult:
    """Outcome of one background AI calculation."""

    request_id: int
    generation: int
    side: str
    action: dict | None
    error: str | None = None
    elapsed: float = 0.0


_STOP = object()


class AIWorker:
    """Single-thread background executor for AI move selection."""

    def __init__(self, name: str = "quoridor-ai-worker") -> None:
        self._inbox: queue.Queue = queue.Queue()
        self._results: queue.Queue = queue.Queue()
        self._lock = threading.Lock()
        self._generation = 0
        self._next_id = 0
        self._closed = False
        self._thread = threading.Thread(target=self._run, name=name, daemon=True)
        self._thread.start()

    # ------------------------------------------------------------------
    # Main-thread API
    # ------------------------------------------------------------------

    @property
    def is_alive(self) -> bool:
        """True while the worker thread is running."""
        return self._thread.is_alive()

    def submit(self, state: dict, side: str, agent: Any) -> int:
        """Queue a snapshot of ``state`` for ``agent.choose_action``.

        Returns the request id used to match the eventual :class:`AIResult`.
        """
        with self._lock:
            if self._closed:
                raise RuntimeError("AIWorker has been shut down")
            self._next_id += 1
            request_id = self._next_id
            generation = self._generation

        # Take an independent copy on the calling thread before handing the
        # state to another thread.  The live controller state is never shared.
        snapshot = copy.deepcopy(state)
        self._inbox.put(
            AIRequest(
                request_id=request_id,
                generation=generation,
                side=side,
                state=snapshot,
                agent=agent,
            )
        )
        return request_id

    def poll(self) -> list[AIResult]:
        """Return all completed results currently waiting (non-blocking)."""
        results: list[AIResult] = []
        while True:
            try:
                results.append(self._results.get_nowait())
            except queue.Empty:
                return results

    def cancel_pending(self) -> None:
        """Invalidate all outstanding work and drop any queued results.

        In-flight work cannot be preempted inside the AI search, but its result
        is discarded when it finishes.  Queued jobs from the previous
        generation are skipped by the worker.
        """
        with self._lock:
            self._generation += 1
            self._drain_results_locked()

    def shutdown(self, timeout: float = 1.0) -> bool:
        """Stop the worker thread, waiting up to ``timeout`` seconds.

        Returns True when the thread has exited.  The thread is a daemon so a
        long-running search can never keep the process alive after exit.
        """
        with self._lock:
            was_closed = self._closed
            if not was_closed:
                self._closed = True
                self._generation += 1
                self._drain_results_locked()
        if not was_closed:
            self._inbox.put(_STOP)
        if self._thread is not threading.current_thread():
            self._thread.join(timeout)
        return not self._thread.is_alive()

    # ------------------------------------------------------------------
    # Worker thread
    # ------------------------------------------------------------------

    def _drain_results_locked(self) -> None:
        while True:
            try:
                self._results.get_nowait()
            except queue.Empty:
                break

    def _run(self) -> None:
        while True:
            job = self._inbox.get()
            if job is _STOP:
                return

            with self._lock:
                stale = (
                    self._closed
                    or job.generation != self._generation
                )
            if stale:
                continue

            started = time.perf_counter()
            try:
                action = job.agent.choose_action(job.state)
                if action is not None:
                    action = copy.deepcopy(action)
                error = None
            except Exception as exc:  # keep the worker alive on agent errors
                action = None
                error = f"{type(exc).__name__}: {exc}"
            elapsed = time.perf_counter() - started

            result = AIResult(
                request_id=job.request_id,
                generation=job.generation,
                side=job.side,
                action=action,
                error=error,
                elapsed=elapsed,
            )
            with self._lock:
                if self._closed or job.generation != self._generation:
                    # Stale/cancelled result: discard it rather than hand it
                    # back to a restarted or closed match.
                    continue
                self._results.put(result)


__all__ = ["AIRequest", "AIResult", "AIWorker"]

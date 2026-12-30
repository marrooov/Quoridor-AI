import copy
import threading
import time
import unittest

from game.game_state import create_initial_state
from interface.ai_worker import AIWorker


class RecordingAgent:
    """Fake agent that records thread/snapshot details."""

    def __init__(self, action=None, delay=0.0, error=None, mutate=False):
        self.action = action
        self.delay = delay
        self.error = error
        self.mutate = mutate
        self.calls = 0
        self.thread_ident = None
        self.received_state = None

    def choose_action(self, state):
        self.calls += 1
        self.thread_ident = threading.get_ident()
        self.received_state = state
        if self.delay:
            time.sleep(self.delay)
        if self.mutate:
            state["players"]["Red"]["position"] = (0, 0)
            state["current_player"] = "Blue"
            state["status"] = "finished"
        if self.error is not None:
            raise self.error
        return copy.deepcopy(self.action)


def wait_for_results(worker, count, timeout=3.0):
    deadline = time.monotonic() + timeout
    results = []
    while time.monotonic() < deadline:
        results.extend(worker.poll())
        if len(results) >= count:
            break
        time.sleep(0.005)
    return results


class TestAIWorker(unittest.TestCase):
    def setUp(self):
        self.workers = []

    def tearDown(self):
        for worker in self.workers:
            worker.shutdown(timeout=1.0)

    def make_worker(self):
        worker = AIWorker()
        self.workers.append(worker)
        return worker

    def test_runs_agent_on_worker_thread_with_isolated_snapshot(self):
        worker = self.make_worker()
        main_ident = threading.get_ident()
        live_state = create_initial_state()
        live_before = copy.deepcopy(live_state)
        action = {"type": "move", "destination": (7, 4)}
        agent = RecordingAgent(action=action, mutate=True)

        request_id = worker.submit(live_state, "Red", agent)
        results = wait_for_results(worker, 1)
        self.assertEqual(len(results), 1)
        result = results[0]
        self.assertEqual(result.request_id, request_id)
        self.assertEqual(result.side, "Red")
        self.assertIsNone(result.error)
        self.assertEqual(result.action, action)

        # The agent ran off the main thread and never saw the live dict.
        self.assertNotEqual(agent.thread_ident, main_ident)
        self.assertIsNot(agent.received_state, live_state)
        self.assertEqual(live_state, live_before)
        # The returned action is also an independent copy.
        self.assertIsNot(result.action, agent.action)

    def test_agent_errors_are_reported_and_worker_survives(self):
        worker = self.make_worker()
        bad_agent = RecordingAgent(error=ValueError("search exploded"))
        worker.submit(create_initial_state(), "Red", bad_agent)
        results = wait_for_results(worker, 1)
        self.assertEqual(len(results), 1)
        self.assertIsNone(results[0].action)
        self.assertIn("ValueError: search exploded", results[0].error)
        self.assertTrue(worker.is_alive)

        good_agent = RecordingAgent(
            action={"type": "move", "destination": (7, 4)}
        )
        worker.submit(create_initial_state(), "Red", good_agent)
        second = wait_for_results(worker, 1)
        self.assertEqual(len(second), 1)
        self.assertIsNone(second[0].error)
        self.assertEqual(second[0].action["destination"], (7, 4))

    def test_cancel_pending_discards_in_flight_and_queued_work(self):
        worker = self.make_worker()
        slow = RecordingAgent(
            action={"type": "move", "destination": (7, 4)}, delay=0.15
        )
        queued = RecordingAgent(
            action={"type": "move", "destination": (8, 3)}
        )
        fresh = RecordingAgent(
            action={"type": "move", "destination": (8, 5)}
        )

        slow_id = worker.submit(create_initial_state(), "Red", slow)
        queued_id = worker.submit(create_initial_state(), "Red", queued)
        worker.cancel_pending()
        fresh_id = worker.submit(create_initial_state(), "Red", fresh)

        results = wait_for_results(worker, 1)
        # Allow any straggling stale result to arrive, then confirm it is gone.
        time.sleep(0.05)
        results.extend(worker.poll())
        self.assertEqual([r.request_id for r in results], [fresh_id])
        self.assertNotIn(slow_id, [r.request_id for r in results])
        self.assertNotIn(queued_id, [r.request_id for r in results])
        self.assertEqual(queued.calls, 0)
        self.assertEqual(fresh.calls, 1)
        self.assertNotEqual(fresh_id, slow_id)

    def test_shutdown_stops_thread_and_rejects_new_work(self):
        worker = self.make_worker()
        self.assertTrue(worker.is_alive)
        self.assertTrue(worker.shutdown(timeout=1.0))
        self.assertFalse(worker.is_alive)
        # Idempotent shutdown.
        self.assertTrue(worker.shutdown(timeout=0.2))
        with self.assertRaises(RuntimeError):
            worker.submit(create_initial_state(), "Red", RecordingAgent())


if __name__ == "__main__":
    unittest.main()

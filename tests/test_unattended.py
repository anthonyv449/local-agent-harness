from unittest import TestCase

from agent_harness.runtime import RunError
from agent_harness.unattended import ensure_ollama, keep_awake, run_with_retries


class FakeKernel:
    def __init__(self):
        self.calls = []

    def SetThreadExecutionState(self, flags):
        self.calls.append(flags)
        return 1


class KeepAwakeTests(TestCase):
    def test_requests_and_releases_the_system_required_state(self):
        kernel = FakeKernel()
        with keep_awake(kernel) as awake:
            self.assertTrue(awake)
            self.assertEqual(kernel.calls, [0x80000001])
        self.assertEqual(kernel.calls, [0x80000001, 0x80000000])

    def test_releases_even_when_the_block_fails(self):
        kernel = FakeKernel()
        with self.assertRaises(ValueError):
            with keep_awake(kernel):
                raise ValueError("boom")
        self.assertEqual(kernel.calls[-1], 0x80000000)


class EnsureOllamaTests(TestCase):
    def requester(self, up_after: int):
        calls = []

        def request(path, timeout):
            calls.append(path)
            if len(calls) <= up_after:
                raise RunError("ollama_unavailable")
            return {"version": "0.40.19"}
        return request, calls

    def test_running_server_is_left_alone(self):
        request, _ = self.requester(0)
        launched = []
        result = ensure_ollama(request, launch_command=lambda: ["ollama", "serve"], launch=launched.append,
                               sleep=lambda s: None)
        self.assertEqual(result, {"version": "0.40.19", "started": False})
        self.assertEqual(launched, [])

    def test_down_server_is_started_and_waited_for(self):
        request, calls = self.requester(3)
        launched = []
        result = ensure_ollama(request, launch_command=lambda: ["ollama", "serve"], launch=launched.append,
                               sleep=lambda s: None)
        self.assertEqual(result, {"version": "0.40.19", "started": True})
        self.assertEqual(launched, [["ollama", "serve"]])
        self.assertEqual(len(calls), 4)

    def test_gives_up_when_nothing_can_start_it(self):
        request, _ = self.requester(99)
        with self.assertRaisesRegex(RunError, "ollama_unavailable"):
            ensure_ollama(request, launch_command=lambda: None, launch=lambda c: None, sleep=lambda s: None)
        with self.assertRaisesRegex(RunError, "ollama_unavailable"):
            ensure_ollama(request, launch_command=lambda: ["ollama", "serve"], launch=lambda c: None,
                          sleep=lambda s: None, wait=6, poll=2)


class RetryTests(TestCase):
    def run_sequence(self, outcomes, retries):
        attempts, recovered, events = [], [], []
        queue = list(outcomes)

        def attempt(number):
            attempts.append(number)
            return queue.pop(0)
        outcome = run_with_retries(attempt, recovered.append, retries=retries, record=events.append)
        return outcome, attempts, recovered, events

    def test_infrastructure_failure_is_retried(self):
        outcome, attempts, recovered, events = self.run_sequence(["ollama_unavailable", "answer"], 1)
        self.assertEqual((outcome, attempts, recovered), ("answer", [1, 2], [2]))
        self.assertEqual(events, [{"event": "retry", "attempt": 1, "outcome": "ollama_unavailable"}])

    def test_model_failures_are_never_retried(self):
        for failure in ("model_timeout", "deadline", "repeated_tool_failure", "generation_limit"):
            outcome, attempts, _, events = self.run_sequence([failure, "answer"], 3)
            self.assertEqual((outcome, attempts, events), (failure, [1], []))

    def test_retries_stop_at_the_limit(self):
        outcome, attempts, _, _ = self.run_sequence(["ollama_unavailable"] * 3, 1)
        self.assertEqual((outcome, attempts), ("ollama_unavailable", [1, 2]))

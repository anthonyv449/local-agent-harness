"""Isolation check for failing tests (--isolation-check).

When a test run fails, the harness reruns each failing test on its own. A test that passes alone but
fails in the full run depends on state an earlier test left behind, such as a shared store, a module
variable or a mock. The check knows nothing about the task; it only compares two runs of the same test.
"""
from collections.abc import Callable

MAX_CHECKED = 5


def _passed(result) -> bool:
    return (not result.timed_out and result.exit_code == 0 and result.counts.get("numTotalTests", 0) > 0
            and result.counts.get("numFailedTests", 0) == 0)


def check(failed_tests: list[str], run_single: Callable[[str], object]) -> dict:
    """Rerun up to MAX_CHECKED failing tests one at a time. Returns counts and a note for the agent."""
    names = list(dict.fromkeys(failed_tests))[:MAX_CHECKED]
    if not names:
        return {"checked": 0, "order_dependent": 0, "note": ""}
    shared = [name for name in names if _passed(run_single(name))]
    if shared:
        listed = "\n".join(f"- {name}" for name in shared)
        note = ("Isolation check: these tests pass when run on their own but fail in the full run, so they "
                "depend on state an earlier test left behind (for example a shared store, a module variable "
                f"or a mock):\n{listed}\nReset that state to a known value before each test.")
    else:
        note = ("Isolation check: the failing tests also fail when run on their own, so the cause is inside "
                "each test or in the code it calls, not state left by other tests.")
    return {"checked": len(names), "order_dependent": len(shared), "note": note}

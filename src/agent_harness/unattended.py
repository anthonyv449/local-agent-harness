"""Support for runs nobody is watching: stay awake, make sure Ollama is up, retry infrastructure failures.

Only infrastructure failures are retried. A run the model itself fails (wrong answer, timeout while
generating, tool misuse) is never rerun, so a retry can't turn a model failure into a pass.
"""
from collections.abc import Callable
from contextlib import contextmanager
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from .runtime import RunError

# Outcomes that mean the machine, not the model, failed.
INFRA_OUTCOMES = frozenset({"ollama_unavailable"})

_ES_CONTINUOUS = 0x80000000
_ES_SYSTEM_REQUIRED = 0x00000001


@contextmanager
def keep_awake(kernel32=None):
    """Ask Windows not to sleep while the block runs. Released on exit. A no-op elsewhere.

    This is a per-process request like a media player makes; it changes no power settings."""
    if kernel32 is None and sys.platform == "win32":
        import ctypes
        kernel32 = ctypes.windll.kernel32
    if kernel32 is None:
        yield False
        return
    kernel32.SetThreadExecutionState(_ES_CONTINUOUS | _ES_SYSTEM_REQUIRED)
    try:
        yield True
    finally:
        kernel32.SetThreadExecutionState(_ES_CONTINUOUS)


def _launch_command() -> list[str] | None:
    app = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama app.exe"
    if sys.platform == "win32" and app.is_file():
        return [str(app)]
    found = shutil.which("ollama")
    return [found, "serve"] if found else None


def _launch(command: list[str]) -> None:
    options = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if sys.platform == "win32":
        options["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        options["start_new_session"] = True
    subprocess.Popen(command, **options)


def ensure_ollama(request: Callable[[str, float], dict], *, wait: float = 60, poll: float = 2,
                  launch_command: Callable[[], list[str] | None] = _launch_command,
                  launch: Callable[[list[str]], None] = _launch, sleep=time.sleep) -> dict:
    """Return Ollama's version, starting the local Ollama app or server first if it is not answering."""
    try:
        return {"version": request("/api/version", 5)["version"], "started": False}
    except RunError:
        pass
    command = launch_command()
    if command is None:
        raise RunError("ollama_unavailable")
    launch(command)
    waited = 0.0
    while waited < wait:
        sleep(poll)
        waited += poll
        try:
            return {"version": request("/api/version", 5)["version"], "started": True}
        except RunError:
            continue
    raise RunError("ollama_unavailable")


def warm_up(model, timeout: float = 300) -> float:
    """Load the model with one short request, allowing for a cold load from disk. Returns seconds taken."""
    started = time.monotonic()
    model.chat([{"role": "user", "content": "Reply with OK."}], [], timeout)
    return round(time.monotonic() - started, 1)


def run_with_retries(attempt: Callable[[int], str], recover: Callable[[int], None], *, retries: int,
                     record: Callable[[dict], None]) -> str:
    """Run attempt(n) and retry it after recover(n) only when it ends in an infrastructure outcome."""
    number = 1
    while True:
        outcome = attempt(number)
        if outcome not in INFRA_OUTCOMES or number > retries:
            return outcome
        record({"event": "retry", "attempt": number, "outcome": outcome})
        number += 1
        recover(number)

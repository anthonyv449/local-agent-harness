"""Run the same synthetic tasks with tool access off and on."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from random import Random

from agent_harness.fixtures import FixtureCatalog
from agent_harness.ollama import OPTIONS, OllamaModel, request
from agent_harness.runtime import RunError, run


def emit(record: dict) -> None:
    print(json.dumps(record), flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture-seed", type=int, default=42)
    args = parser.parse_args()
    generator = Random(args.fixture_seed)
    model = OllamaModel()
    try:
        digest = model.verify_local_model(10)
        version = request("/api/version", 10).get("version")
    except RunError as error:
        emit({"event": "setup_failed", "outcome": error.code})
        return 1

    emit({"event": "benchmark", "model": model.name, "digest": digest,
          "runtime": version, "options": OPTIONS, "suite": "fixture-values-v3", "fixture_seed": args.fixture_seed})
    tasks = {"release-marker": "release marker", "support-code": "support code"}
    observed = []
    with TemporaryDirectory() as folder:
        root = Path(folder)
        catalog = FixtureCatalog(root, {key: f"{key}.txt" for key in tasks})
        values = {key: generator.randbytes(6).hex() for key in tasks}
        for key, label in tasks.items():
            (root / f"{key}.txt").write_text(f"The {label} is {values[key]}.", encoding="utf-8")
        for enabled in (False, True):
            try:
                request("/api/generate", 10, {"model": model.name, "keep_alive": 0})
            except RunError as error:
                emit({"event": "unload_failed", "outcome": error.code})
                return 1
            for task_index, (key, label) in enumerate(tasks.items()):
                conditions = ("cold", "warm") if task_index == 0 else ("warm",)
                for load_condition in conditions:
                    events = []
                    prompt = (
                        f"What is the {label}? The fixture ID is {key}. "
                        "If you find the value, copy it verbatim without reformatting it."
                    )
                    answer = ""
                    error_code = None
                    try:
                        answer = run(model, prompt, catalog.read if enabled else None, events.append)
                    except RunError as error:
                        error_code = error.code
                    try:
                        placement = next(
                            (entry for entry in request("/api/ps", 10).get("models", [])
                             if entry.get("digest") == digest), {}
                        )
                    except RunError:
                        placement = {}
                    steps = [record for record in events if record["event"] == "inference"]
                    tokens = sum(record.get("eval_count", 0) for record in steps)
                    decode_ns = sum(record.get("eval_duration", 0) for record in steps)
                    correct = values[key] in answer
                    used_tool = any(record.get("status") == "ok" for record in events)
                    emit({
                        "event": "trial", "task": key, "tools_enabled": enabled,
                        "load_condition": load_condition, "correct": correct, "used_tool": used_tool,
                        "error": error_code, "output_tokens_per_second":
                            round(tokens * 1e9 / decode_ns, 2) if decode_ns else None,
                        "model_bytes": placement.get("size"),
                        "vram_bytes": placement.get("size_vram"),
                        "interventions": 0, "trace": events,
                    })
                    if enabled:
                        observed.append(correct and used_tool)
    return 0 if all(observed) else 1


if __name__ == "__main__":
    raise SystemExit(main())

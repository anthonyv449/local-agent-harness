"""Compare equal evidence delivered by the native tool loop and in the prompt."""
import json
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from agent_harness.fixtures import FixtureCatalog
from agent_harness.ollama import OPTIONS, OllamaModel, request
from agent_harness.runtime import RunError, run


def emit(record):
    print(json.dumps(record), flush=True)


def main():
    model = OllamaModel()
    digest = model.verify_local_model(10)
    runtime = request("/api/version", 10)["version"]
    model.chat([{"role": "user", "content": "Reply with OK."}], [], 60)
    rng = Random(42)
    emit({"event": "benchmark", "model": model.name, "digest": digest,
          "runtime": runtime, "options": OPTIONS, "suite": "equal-evidence-v1",
          "fixture_seed": 42})
    with TemporaryDirectory() as folder:
        root = Path(folder)
        file = root / "sample.txt"
        catalog = FixtureCatalog(root, {"sample": file.name})
        for case in range(12):
            raw = rng.randbytes(6).hex()
            label = ("release marker", "support code")[case % 2]
            group = ("hex", "uppercase-hyphenated", "mixed-case")[case // 4]
            value = (raw, f"{raw[:6].upper()}-{raw[6:].upper()}",
                     raw[:6].upper() + raw[6:])[case // 4]
            evidence = f"The {label} is {value}.\n"
            file.write_bytes(evidence.encode("utf-8"))
            question = (
                f"What is the {label}? The fixture ID is sample. "
                "If you find the value, copy it verbatim without reformatting it."
            )
            modes = ("Tools on", "Direct evidence")
            for mode in modes if case % 2 == 0 else reversed(modes):
                events = []
                answer = ""
                error_code = None
                try:
                    if mode == "Tools on":
                        answer = run(model, question, catalog.read, events.append)
                    else:
                        prompt = f"{question}\n\nFixture contents:\n{evidence}"
                        answer = run(model, prompt, None, events.append)
                except RunError as error:
                    error_code = error.code
                placement = next(
                    (entry for entry in request("/api/ps", 10).get("models", [])
                     if entry.get("digest") == digest), {}
                )
                steps = [event for event in events if event["event"] == "inference"]
                tokens = sum(step.get("eval_count", 0) for step in steps)
                decode_ns = sum(step.get("eval_duration", 0) for step in steps)
                emit({
                    "event": "trial", "task": f"{case + 1:02d} {label}", "value_format": group,
                    "mode": mode, "tools_enabled": mode == "Tools on", "load_condition": "warm",
                    "correct": value in answer,
                    "case_insensitive_match": value.casefold() in answer.casefold(),
                    "used_tool": any(event.get("status") == "ok" for event in events),
                    "error": error_code, "output_tokens_per_second":
                        round(tokens * 1e9 / decode_ns, 2) if decode_ns else None,
                    "model_bytes": placement.get("size"), "vram_bytes": placement.get("size_vram"),
                    "interventions": 0, "trace": events,
                })


if __name__ == "__main__":
    main()

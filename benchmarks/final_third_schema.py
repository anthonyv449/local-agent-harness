"""Replay identical two-read histories with three final tool lists."""
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from finish_evidence import CaptureFinalRequest
from fixture_discovery import emit
from agent_harness.fixtures import FixtureCatalog
from agent_harness.ollama import OPTIONS, OllamaModel, request
from agent_harness.runtime import FINISH_TOOL, RunError, run
from agent_harness.skills import load_skill

TASK = "Find the demo website release marker and support code. Return both values verbatim."
CONTROL_TOOL = {
    **FINISH_TOOL,
    "function": {
        **FINISH_TOOL["function"],
        "name": "get_display_mode",
        "description": "Return the CLI display mode.",
    },
}


def main():
    model = OllamaModel()
    digest = model.verify_local_model(10)
    version = request("/api/version", 10)["version"]
    model.chat([{"role": "user", "content": "Reply with OK."}], [], 60)
    emit({"event": "benchmark", "suite": "final-third-schema-v1", "model": model.name,
          "digest": digest, "runtime": version, "options": OPTIONS, "fixture_seed": 42})
    rng = Random(42)
    skill = load_skill("fixture-evidence")
    variants = (("No third tool", []), ("Finish schema", [FINISH_TOOL]),
                ("Unrelated schema", [CONTROL_TOOL]))
    with TemporaryDirectory() as folder:
        root = Path(folder)
        for case in range(1, 13):
            ids = [f"{label}-{rng.randrange(1000, 10000)}"
                   for label in ("release", "support", "diagnostics")]
            values = [rng.randbytes(6).hex() for _ in ids]
            names = {key: key + ".txt" for key in ids}
            for key, label, value in zip(ids, ("release marker", "support code", "trace ID"), values):
                (root / names[key]).write_text(f"The {label} is {value}.", encoding="utf-8")
            catalog = FixtureCatalog(root, names)
            required = set(ids[:2])
            read_ids = set()

            def read(key):
                result = catalog.read(key)
                read_ids.add(key)
                return result

            capture = CaptureFinalRequest(model, lambda: required <= read_ids)
            events = []
            error = None
            try:
                run(capture, TASK, read, events.append,
                    list_fixtures=catalog.list_ids, skill=skill)
            except RunError as failure:
                error = failure.code
            emit({"event": "capture", "case": case, "eligible": capture.request is not None,
                  "required_reads": len(required & read_ids), "error": error, "trace": events})
            if capture.request is None:
                continue
            messages, tools = capture.request
            offset = (case - 1) % len(variants)
            for mode, extra in variants[offset:] + variants[:offset]:
                try:
                    turn = model.chat(messages, tools + extra, 60)
                except RunError as failure:
                    emit({"event": "replay_error", "case": case, "mode": mode,
                          "error": failure.code})
                    continue
                emit({
                    "event": "replay", "case": case, "mode": mode,
                    "exact_fields": sum(value in turn.content for value in values[:2]),
                    "additional_calls": len(turn.calls), **turn.metrics,
                })


if __name__ == "__main__":
    main()

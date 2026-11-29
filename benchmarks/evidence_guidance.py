"""Compare evidence coverage guidance against the prior finish-tool experiment."""
import json
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from agent_harness.fixtures import FixtureCatalog
from agent_harness.ollama import OPTIONS, OllamaModel, request
from agent_harness.runtime import RunError, run
from agent_harness.skills import load_skill


def emit(record):
    print(json.dumps(record), flush=True)


def main():
    model = OllamaModel()
    digest = model.verify_local_model(10)
    version = request("/api/version", 10)["version"]
    model.chat([{"role": "user", "content": "Reply with OK."}], [], 60)
    emit({"event": "benchmark", "suite": "evidence-guidance-v1", "model": model.name,
          "digest": digest, "runtime": version, "options": OPTIONS, "fixture_seed": 42})
    rng = Random(42)
    modes = ("Original skill", "Coverage guidance", "Finish tool")
    skill = load_skill("fixture-evidence")
    coverage_skill = (
        skill[0],
        skill[1] + "\nBefore answering, collect evidence for every requested value.",
    )
    task = "Find the demo website release marker and support code. Return both values verbatim."
    with TemporaryDirectory() as folder:
        root = Path(folder)
        for case in range(12):
            ids = [f"{label}-{rng.randrange(1000, 10000)}"
                   for label in ("release", "support", "diagnostics")]
            values = [rng.randbytes(6).hex() for _ in ids]
            names = {key: key + ".txt" for key in ids}
            for key, label, value in zip(ids, ("release marker", "support code", "trace ID"), values):
                (root / names[key]).write_text(f"The {label} is {value}.", encoding="utf-8")
            catalog = FixtureCatalog(root, names)
            offset = case % len(modes)
            for mode in modes[offset:] + modes[:offset]:
                read_ids = []
                events = []
                answer = ""
                error = None

                def read(key):
                    content = catalog.read(key)
                    read_ids.append(key)
                    return content

                try:
                    answer = run(
                        model, task, read, events.append,
                        list_fixtures=catalog.list_ids,
                        skill=coverage_skill if mode == "Coverage guidance" else skill,
                        allow_finish_evidence=mode == "Finish tool",
                    )
                except RunError as failure:
                    error = failure.code
                matches = [value in answer for value in values[:2]]
                calls = [event for event in events if event["event"] == "tool"]
                discovered = any(event["tool"] == "list_fixtures" and event["status"] == "ok"
                                 for event in calls)
                emit({
                    "event": "trial", "case": case + 1, "mode": mode,
                    "cohort": "original" if case < 6 else "fresh",
                    "finished": any(e["tool"] == "finish_evidence" and e["status"] == "ok"
                                    for e in calls),
                    "discovery_succeeded": discovered, "required_reads": len(set(ids[:2]) & set(read_ids)),
                    "exact_fields": sum(matches), "correct": all(matches), "error": error,
                    "trace": events,
                })


if __name__ == "__main__":
    main()

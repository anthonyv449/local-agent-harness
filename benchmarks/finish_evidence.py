"""Compare final-turn replay and model-selected evidence completion."""
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from fixture_discovery import emit
from agent_harness.fixtures import FixtureCatalog
from agent_harness.ollama import OPTIONS, OllamaModel, request
from agent_harness.runtime import RunError, Turn, run
from agent_harness.skills import load_skill

TASK = "Find the demo website release marker and support code. Return both values verbatim."


class CaptureFinalRequest:
    def __init__(self, model, sufficient):
        self.model = model
        self.name = model.name
        self.sufficient = sufficient
        self.request = None

    def chat(self, messages, tools, timeout):
        if self.sufficient():
            self.request = (list(messages), list(tools))
            return Turn("Captured for replay")
        return self.model.chat(messages, tools, timeout)


def matches(answer, values):
    return sum(value in answer for value in values)


def main():
    model = OllamaModel()
    digest = model.verify_local_model(10)
    version = request("/api/version", 10)["version"]
    model.chat([{"role": "user", "content": "Reply with OK."}], [], 60)
    emit({"event": "benchmark", "suite": "finish-evidence-v1", "model": model.name,
          "digest": digest, "runtime": version, "options": OPTIONS, "fixture_seed": 42})
    rng = Random(42)
    skill = load_skill("fixture-evidence")
    with TemporaryDirectory() as folder:
        root = Path(folder)
        for case in range(1, 7):
            ids = [f"{label}-{rng.randrange(1000, 10000)}"
                   for label in ("release", "support", "diagnostics")]
            values = [rng.randbytes(6).hex() for _ in ids]
            names = {key: key + ".txt" for key in ids}
            for key, label, value in zip(ids, ("release marker", "support code", "trace ID"), values):
                (root / names[key]).write_text(f"The {label} is {value}.", encoding="utf-8")
            catalog = FixtureCatalog(root, names)
            required = set(ids[:2])
            expected = values[:2]
            read_ids = set()

            def read(key):
                content = catalog.read(key)
                read_ids.add(key)
                return content

            capture = CaptureFinalRequest(model, lambda: required <= read_ids)
            events = []
            try:
                run(capture, TASK, read, events.append, list_fixtures=catalog.list_ids, skill=skill)
            except RunError as failure:
                emit({"event": "capture_error", "case": case, "error": failure.code})

            if capture.request is None:
                emit({"event": "replay_ineligible", "case": case,
                      "required_reads": len(required & read_ids), "trace": events})
            else:
                messages, tools = capture.request
                modes = ("Tools offered", "Tools omitted")
                for mode in modes if case % 2 else reversed(modes):
                    try:
                        turn = model.chat(messages, tools if mode == "Tools offered" else [], 60)
                        emit({"event": "replay", "case": case, "mode": mode,
                              "exact_fields": matches(turn.content, expected),
                              "additional_calls": len(turn.calls), **turn.metrics})
                    except RunError as failure:
                        emit({"event": "replay_error", "case": case,
                              "mode": mode, "error": failure.code})

            read_ids.clear()
            events = []
            finished_with = None

            def observe(event):
                nonlocal finished_with
                events.append(event)
                if event.get("tool") == "finish_evidence" and event.get("status") == "ok":
                    finished_with = len(required & read_ids)

            answer = ""
            error = None
            try:
                answer = run(model, TASK, read, observe, list_fixtures=catalog.list_ids,
                             skill=skill, allow_finish_evidence=True)
            except RunError as failure:
                error = failure.code
            emit({"event": "end_to_end", "case": case, "required_reads": len(required & read_ids),
                  "finished_with": finished_with, "exact_fields": matches(answer, expected),
                  "error": error, "trace": events})


if __name__ == "__main__":
    main()

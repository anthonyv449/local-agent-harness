"""Compare the finish schema with an unrelated third-tool schema."""
import json
from hashlib import sha256
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from agent_harness.fixtures import FixtureCatalog
from agent_harness.ollama import OPTIONS, OllamaModel, request
from agent_harness.runtime import RunError, run
from agent_harness.skills import load_skill


def emit(record):
    print(json.dumps(record), flush=True)


class SchemaCondition:
    def __init__(self, model, mode):
        self.model = model
        self.name = model.name
        self.mode = mode
        self.system_digest = None
        self.finish_attempts = 0
        self.control_attempts = 0

    def chat(self, messages, tools, timeout):
        instruction = (
            " When you have evidence for every requested value, call finish_evidence alone "
            "to request the final answer."
        )
        system_content = messages[0]["content"]
        neutral_content = system_content.replace(instruction, "", 1)
        if neutral_content == system_content or "finish_evidence" in neutral_content:
            raise RuntimeError("The shared prompt must omit the finish instruction.")
        messages = [{**messages[0], "content": neutral_content}, *messages[1:]]
        if self.system_digest is None:
            self.system_digest = sha256(messages[0]["content"].encode()).hexdigest()
        if self.mode == "No third tool":
            tools = [tool for tool in tools if tool["function"]["name"] != "finish_evidence"]
        elif self.mode == "Unrelated schema":
            tools = [
                {**tool, "function": {**tool["function"], "name": "get_display_mode",
                                      "description": "Return the CLI display mode."}}
                if tool["function"]["name"] == "finish_evidence" else tool
                for tool in tools
            ]
        turn = self.model.chat(messages, tools, timeout)
        attempted = sum(
            isinstance(call.get("function"), dict)
            and call["function"].get("name") == "finish_evidence"
            for call in turn.calls
        )
        self.finish_attempts += attempted
        self.control_attempts += sum(
            isinstance(call.get("function"), dict)
            and call["function"].get("name") == "get_display_mode"
            for call in turn.calls
        )
        if self.control_attempts:
            raise RunError("control_tool_called")
        if attempted and self.mode != "Finish schema":
            raise RunError("unoffered_finish_call")
        return turn


def main():
    model = OllamaModel()
    digest = model.verify_local_model(10)
    version = request("/api/version", 10)["version"]
    model.chat([{"role": "user", "content": "Reply with OK."}], [], 60)
    emit({"event": "benchmark", "suite": "finish-schema-control-v1", "model": model.name,
          "digest": digest, "runtime": version, "options": OPTIONS, "fixture_seed": 42})
    rng = Random(42)
    modes = ("Finish schema", "No third tool", "Unrelated schema")
    skill = load_skill("fixture-evidence")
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
            system_digests = set()
            for mode in modes[offset:] + modes[:offset]:
                condition = SchemaCondition(model, mode)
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
                        condition, task, read, events.append,
                        list_fixtures=catalog.list_ids,
                        skill=skill,
                        allow_finish_evidence=True,
                    )
                except RunError as failure:
                    error = failure.code
                system_digests.add(condition.system_digest)
                matches = [value in answer for value in values[:2]]
                calls = [event for event in events if event["event"] == "tool"]
                discovered = any(event["tool"] == "list_fixtures" and event["status"] == "ok"
                                 for event in calls)
                emit({
                    "event": "trial", "case": case + 1, "mode": mode,
                    "cohort": "original" if case < 6 else "fresh",
                    "system_digest": condition.system_digest,
                    "finish_attempts": condition.finish_attempts,
                    "control_attempts": condition.control_attempts,
                    "finished": any(e["tool"] == "finish_evidence" and e["status"] == "ok"
                                    for e in calls),
                    "discovery_succeeded": discovered, "required_reads": len(set(ids[:2]) & set(read_ids)),
                    "exact_fields": sum(matches), "correct": all(matches), "error": error,
                    "trace": events,
                })


            if len(system_digests) != 1 or None in system_digests:
                raise RuntimeError("Paired system messages differ.")


if __name__ == "__main__":
    main()

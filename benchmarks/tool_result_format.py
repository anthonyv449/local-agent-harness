"""Replay final tool observations with and without a JSON envelope."""
import json
from random import Random

from agent_harness.ollama import OPTIONS, OllamaModel, request
from agent_harness.runtime import run


def emit(record):
    print(json.dumps(record), flush=True)


def main():
    model = OllamaModel()
    digest = model.verify_local_model(10)
    version = request("/api/version", 10)["version"]
    model.chat([{"role": "user", "content": "Reply with OK."}], [], 60)
    emit({"event": "benchmark", "suite": "tool-result-format-v1", "model": model.name,
          "digest": digest, "runtime": version, "options": OPTIONS, "fixture_seed": 42})
    rng = Random(42)
    for case in range(12):
        raw = rng.randbytes(6).hex()
        value = (raw, f"{raw[:6].upper()}-{raw[6:].upper()}",
                 raw[:6].upper() + raw[6:])[case // 4]
        label = ("release marker", "support code")[case % 2]
        evidence = f"The {label} is {value}.\n"
        task = (f"What is the {label}? The fixture ID is sample. "
                "If you find the value, copy it verbatim without reformatting it.")

        class Capture:
            name = model.name
            messages = None
            tools = None

            def chat(self, messages, tools, timeout):
                if messages[-1]["role"] == "tool":
                    self.messages = list(messages)
                    self.tools = tools
                    # End capture before generating any answer.
                    from agent_harness.runtime import Turn
                    return Turn("Captured")
                return model.chat(messages, tools, timeout)

        capture = Capture()
        def read(file_id):
            if file_id != "sample":
                raise PermissionError
            return evidence

        run(capture, task, read, lambda _: None)
        if capture.messages is None or capture.messages[-1]["content"] != evidence:
            emit({"event": "capture_failed", "case": case + 1})
            continue
        modes = ("Plain text", "JSON envelope")
        for mode in modes if case % 2 == 0 else reversed(modes):
            messages = list(capture.messages)
            if mode == "JSON envelope":
                messages[-1] = {**messages[-1], "content": json.dumps({"text": evidence})}
            turn = model.chat(messages, capture.tools, 60)
            emit({"event": "trial", "case": case + 1, "mode": mode,
                  "correct": value in turn.content,
                  "case_insensitive_match": value.casefold() in turn.content.casefold(),
                  "unexpected_tool_call": bool(turn.calls), **turn.metrics})


if __name__ == "__main__":
    main()

"""Test final tool-list variants on fixture tasks beyond paired value copying."""
import json
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from final_third_schema import CONTROL_TOOL
from finish_evidence import CaptureFinalRequest
from fixture_discovery import emit
from agent_harness.fixtures import FixtureCatalog
from agent_harness.ollama import OPTIONS, OllamaModel, request
from agent_harness.runtime import RunError, run
from agent_harness.skills import load_skill


def build_tasks():
    rng = Random(314)
    for case in range(1, 4):
        key = f"gateway-config-{rng.randrange(1000, 10000)}"
        value = f"{rng.randbytes(5).hex()}-{rng.randrange(10, 100)}"
        evidence = json.dumps({"gateway": {"region": "west", "client_tag": value}}, indent=2)
        yield ("config-extraction", {key: evidence}, {key},
               "Find the gateway config and return only the exact client_tag value.", value)

        keys = [f"{site}-policy-{rng.randrange(1000, 10000)}" for site in ("east", "west")]
        enabled = case % 2
        policies = {name: f"# Regional policy\nAudit export: "
                    f"{'enabled' if i == enabled else 'disabled'}\n"
                    for i, name in enumerate(keys)}
        yield ("document-identification", policies, set(keys),
               "Read both regional policies. Which fixture has audit export enabled? "
               "Return only its exact fixture ID.", keys[enabled])

        keys = [f"{stage}-limits-{rng.randrange(1000, 10000)}"
                for stage in ("staging", "production")]
        low = rng.randrange(120, 200)
        values = [low, low + rng.randrange(1, 20)]
        if case % 2:
            values.reverse()
        limits = {name: f"max_requests,retry_limit\n{limit},3\n"
                  for name, limit in zip(keys, values)}
        yield ("cross-file-comparison", limits, set(keys),
               "Read both limits files. Return only the higher max_requests value as an integer.",
               str(max(values)))


def main():
    model = OllamaModel()
    digest = model.verify_local_model(10)
    version = request("/api/version", 10)["version"]
    model.chat([{"role": "user", "content": "Reply with OK."}], [], 60)
    emit({"event": "benchmark", "suite": "varied-fixture-replay-v1", "model": model.name,
          "digest": digest, "runtime": version, "options": OPTIONS, "fixture_seed": 314})
    skill = load_skill("fixture-evidence")
    for case, (family, contents, required, task, expected) in enumerate(build_tasks(), start=1):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            names = {key: f"{key}.txt" for key in contents}
            for key, content in contents.items():
                (root / names[key]).write_bytes(content.encode("utf-8"))
            catalog = FixtureCatalog(root, names)
            read_ids = set()

            def read(key):
                content = catalog.read(key)
                read_ids.add(key)
                return content

            capture = CaptureFinalRequest(model, lambda: required <= read_ids)
            events = []
            error = None
            try:
                run(capture, task, read, events.append, list_fixtures=catalog.list_ids, skill=skill)
            except RunError as failure:
                error = failure.code
            emit({"event": "capture", "case": case, "family": family,
                  "eligible": capture.request is not None, "required_count": len(required),
                  "required_reads": len(required & read_ids), "error": error, "trace": events})
            if capture.request is None:
                continue
            messages, tools = capture.request
            variants = (("Two tools", tools), ("Unrelated third schema", tools + [CONTROL_TOOL]),
                        ("No tools", []))
            offset = (case - 1) % len(variants)
            for mode, tool_list in variants[offset:] + variants[:offset]:
                try:
                    turn = model.chat(messages, tool_list, 60)
                except RunError as failure:
                    emit({"event": "replay_error", "case": case, "family": family,
                          "mode": mode, "error": failure.code})
                    continue
                emit({"event": "replay", "case": case, "family": family, "mode": mode,
                      "exact": turn.content.strip() == expected and not turn.calls,
                      "contains_expected": expected in turn.content,
                      "additional_calls": len(turn.calls), **turn.metrics})


if __name__ == "__main__":
    main()

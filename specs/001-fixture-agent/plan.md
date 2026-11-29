# Implementation Plan — Fixture-only agent

**Branch** `001-fixture-agent` | **Spec** [spec.md](spec.md)

## Summary

Build a synchronous CLI, an in-memory tool loop, and an Ollama adapter. Compare the same tasks with tool access disabled and enabled.

## Technical Context

Python 3.12, Ollama native chat API, pytest-compatible offline tests, and JSON Lines logs. Use the standard library HTTP client so the harness and its offline tests run on the installed Python. The approved backend and model remain Ollama and Qwen3-4B-Instruct-2507 Q4_K_M.

## Constitution Check

Python owns the loop and access checks. Ollama provides inference and the chat protocol. Fixture IDs and bounded reads constrain access. Log metadata only and keep live experiment evidence with the spec.

## Project Structure

- `src/agent_harness/runtime.py` owns execution state and event order.
- `src/agent_harness/fixtures.py` authorizes fixture reads.
- `src/agent_harness/ollama.py` handles loopback chat requests and metrics.
- `src/agent_harness/__main__.py` exposes the CLI.
- `tests/test_agent.py` exercises runtime, policy, and protocol.
- `benchmarks/fixture_baseline.py` compares model-only and tool-enabled runs.

## Design

The adapter returns an assistant turn and metrics. Each requested tool gets a matching observation. A run ends on a final answer, malformed model output, repeated invalid calls, transport errors, or depleted execution budget. The fixture catalog maps opaque IDs to fixed local filenames. Tests drive the same loop with scripted turns.

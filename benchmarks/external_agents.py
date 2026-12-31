"""How to start Claude Code and Codex on the local Ollama model, without touching the user's own setup.

Each agent gets its own config folder under the harness work root, so the user's ~/.claude and ~/.codex
settings, plugins, memories and MCP servers are never loaded or changed. Ollama must already be serving
a large enough default context (OLLAMA_CONTEXT_LENGTH=65536), because these agents do not set one.
"""
import json
import os
from pathlib import Path
import shutil

OLLAMA = "http://127.0.0.1:11434"


def _npm_root() -> Path:
    return Path(os.environ.get("APPDATA", "")) / "npm" / "node_modules"


def claude_command(task, model: str, home: Path) -> tuple[list[str], dict]:
    """Claude Code in print mode: read and search anything, edit only the task's file, run only Jest."""
    exe = _npm_root() / "@anthropic-ai" / "claude-code" / "bin" / "claude.exe"
    command = str(exe) if exe.is_file() else shutil.which("claude")
    tools = ["Read", "Glob", "Grep", "Bash(npx jest:*)"]
    for path in task.writable:
        tools += [f"Edit({path})", f"Write({path})", f"Edit(./{path})", f"Write(./{path})"]
    home.mkdir(parents=True, exist_ok=True)
    env = {"ANTHROPIC_BASE_URL": OLLAMA, "ANTHROPIC_AUTH_TOKEN": "ollama", "ANTHROPIC_API_KEY": "",
           "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "CLAUDE_CONFIG_DIR": str(home)}
    return [command, "-p", "--model", model, "--output-format", "json", "--allowedTools", *tools], env


def codex_instructions() -> dict:
    """Codex's own instructions for its top-ranked model, from the model list Codex caches locally."""
    cache = Path.home() / ".codex" / "models_cache.json"
    data = json.loads(cache.read_text(encoding="utf-8"))
    models = sorted(data.get("models", []), key=lambda m: m.get("priority", 999))
    for entry in models:
        if (entry.get("model_messages") or {}).get("instructions_template") or entry.get("base_instructions"):
            keys = {key: entry[key] for key in ("base_instructions", "model_messages") if entry.get(key)}
            return keys
    raise RuntimeError("No Codex instructions found in ~/.codex/models_cache.json; run Codex once to create it.")


def codex_command(task, model: str, home: Path, copy: Path) -> tuple[list[str], dict]:
    """Codex exec in its workspace-write sandbox: writes only inside the copy, no network."""
    home.mkdir(parents=True, exist_ok=True)
    # `ollama launch codex` writes an empty base_instructions, which replaces Codex's own system prompt
    # with nothing. Use Codex's real instructions instead: the instruction template of Codex's top model in
    # its cached model list (~/.codex/models_cache.json, written by Codex itself).
    # No apply_patch_tool_type: Codex's only value, "freeform", declares a custom tool, but the local model
    # answers with an ordinary function call, which Codex drops with no explanation the model can use.
    catalog = {"models": [{
        **codex_instructions(),
        "context_window": 65536, "default_reasoning_level": None,
        "default_verbosity": "low", "display_name": model, "experimental_supported_tools": [],
        "input_modalities": ["text"], "priority": 0, "shell_type": "default", "slug": model,
        "support_verbosity": True, "supported_in_api": True, "supported_reasoning_levels": [],
        "supports_parallel_tool_calls": False, "supports_reasoning_summaries": False,
        "truncation_policy": {"limit": 10000, "mode": "bytes"}, "visibility": "list"}]}
    (home / "model.json").write_text(json.dumps(catalog, indent=2), encoding="utf-8")
    (home / "config.toml").write_text(
        f'model = {json.dumps(model)}\nmodel_provider = "ollama-launch"\n'
        f'model_catalog_json = {json.dumps(str(home / "model.json"))}\n'
        'sandbox_mode = "workspace-write"\napproval_policy = "never"\n'
        '[windows]\nsandbox = "unelevated"\n'
        '[model_providers.ollama-launch]\nname = "Ollama"\n'
        f'base_url = "{OLLAMA}/v1/"\nwire_api = "responses"\n', encoding="utf-8")
    script = _npm_root() / "@openai" / "codex" / "bin" / "codex.js"
    node = shutil.which("node")
    command = [node, str(script)] if script.is_file() and node else [shutil.which("codex")]
    return [*command, "exec", "--skip-git-repo-check", "-C", str(copy), "-"], {"CODEX_HOME": str(home)}


AGENTS = ("claude-code", "codex")

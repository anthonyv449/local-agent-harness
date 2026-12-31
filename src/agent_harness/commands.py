"""The one fixed test command a coding task may run (spec 004). No shell, no other commands."""
from dataclasses import dataclass, field
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import time

GUARD = Path(__file__).with_name("jest") / "network_guard.js"
MAX_OUTPUT = 4000


@dataclass
class CommandResult:
    exit_code: int | None
    duration_s: float
    timed_out: bool
    output: str
    counts: dict
    suites: dict  # test file relative to the copy -> "passed" or "failed"
    failed_tests: list = field(default_factory=list)  # full names of failed tests, from Jest's report


_ANSI = re.compile(r"\x1b\[[0-9;]*m")
_ERROR = re.compile(r"(Cannot find module .*|SyntaxError: .*|ReferenceError: .*|TypeError: .*|"
                    r"Expected: .*|Received: .*|expect\(.*\)\..*)")


def first_error(output: str) -> str:
    """The first recognizable error line from Jest output, for the failed-run reminder."""
    for line in _ANSI.sub("", output).splitlines():
        match = _ERROR.search(line)
        if match:
            return match.group(1).strip()[:200]
    return ""


_MISSING_MODULE = re.compile(r"Cannot find module '([^']+)'")
_SOURCE_SUFFIXES = (".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".json")


def _module_name(path: str) -> str:
    name = path.replace("\\", "/").rsplit("/", 1)[-1]
    for suffix in _SOURCE_SUFFIXES:
        if name.endswith(suffix):
            return name[: -len(suffix)]
    return name


def module_hint(error: str, files: tuple[str, ...] | list[str]) -> str:
    """For a missing-module error, name the allowed files whose name matches the missing module.

    Only the operator's file lists are searched, never the whole working copy. Like a compiler's
    "did you mean", it names candidates and does not change the agent's file."""
    match = _MISSING_MODULE.search(error or "")
    if not match:
        return ""
    wanted = _module_name(match.group(1))
    found = [f for f in files if _module_name(f) == wanted]
    return ("Allowed files with that name: " + ", ".join(found) + ".") if found else ""


def jest_config(copy_root: Path, meta: Path, config_path: str = "jest.config.js") -> Path:
    """A harness-owned config that extends the repository's own and appends the network guard."""
    config = meta / "harness.jest.config.js"
    config.write_text(
        "const base = require(" + json.dumps(str(copy_root / config_path)) + ");\n"
        "module.exports = {...base, rootDir: " + json.dumps(str(copy_root)) + ",\n"
        "  setupFiles: [...(base.setupFiles || []), " + json.dumps(str(GUARD)) + "],\n"
        "  watchman: false, cache: false};\n",
        encoding="utf-8",
    )
    return config


_JS_SPECIAL = set("\\^$.|?*+()[]{}/")


def exact_name_pattern(name: str) -> str:
    """A Jest --testNamePattern that matches one test's full name exactly."""
    return "^" + "".join("\\" + c if c in _JS_SPECIAL else c for c in name) + "$"


def run_jest(copy_root: Path, meta: Path, test_paths: tuple[str, ...], *, timeout: float = 120,
             name_pattern: str | None = None, config_path: str = "jest.config.js") -> CommandResult:
    node = shutil.which("node")
    if node is None:
        raise RuntimeError("Node is required.")
    meta.mkdir(parents=True, exist_ok=True)
    report = meta / "jest.json"
    report.unlink(missing_ok=True)
    command = [node, str(copy_root / "node_modules" / "jest" / "bin" / "jest.js"),
               "--config", str(jest_config(copy_root, meta, config_path)), "--runInBand", "--ci", "--json",
               "--outputFile", str(report),
               *(["--testNamePattern", name_pattern] if name_pattern else []),
               # Jest matches patterns against native paths, which use backslashes on Windows.
               *("[\\\\/]" + re.escape(path).replace("/", "[\\\\/]") + "([\\\\/]|$)" for path in test_paths)]
    env = {key: os.environ[key] for key in ("PATH", "SYSTEMROOT", "TEMP", "TMP", "USERPROFILE")
           if key in os.environ}
    env.update({"CI": "1", "NODE_ENV": "test", "HTTP_PROXY": "http://127.0.0.1:9", "HTTPS_PROXY": "http://127.0.0.1:9"})
    started = time.monotonic()
    process = subprocess.Popen(command, cwd=copy_root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
    try:
        output, _ = process.communicate(timeout=timeout)
        timed_out = False
    except subprocess.TimeoutExpired:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True)
        process.kill()
        output, _ = process.communicate()
        timed_out = True
    counts, suites, failed = {}, {}, []
    if report.exists():
        data = json.loads(report.read_text(encoding="utf-8"))
        counts = {key: data.get(key, 0) for key in (
            "numTotalTestSuites", "numFailedTestSuites", "numTotalTests", "numPassedTests", "numFailedTests")}
        for result in data.get("testResults", []):
            name = Path(result.get("name", "")).resolve()
            try:
                key = name.relative_to(copy_root.resolve()).as_posix()
            except ValueError:
                continue
            suites[key] = result.get("status", "failed")
            failed += [test.get("fullName", "") for test in result.get("assertionResults", [])
                       if test.get("status") == "failed" and test.get("fullName")]
    text = output.decode("utf-8", "replace")
    if len(text) > MAX_OUTPUT:
        text = text[:MAX_OUTPUT // 2] + "\n[output truncated]\n" + text[-MAX_OUTPUT // 2:]
    return CommandResult(None if timed_out else process.returncode, round(time.monotonic() - started, 2),
                         timed_out, text, counts, suites, failed)

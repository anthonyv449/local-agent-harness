"""Operator-supplied coding tasks. Only files.read may contain patterns."""
import hashlib
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath


@dataclass(frozen=True)
class CodingTask:
    id: str
    commit: str | None
    text: str
    readable: tuple[str, ...]
    writable: tuple[str, ...]
    test_paths: tuple[str, ...]
    prepare: tuple[tuple[str, ...], ...]
    links: tuple[str, ...]
    config: str
    suite: tuple[str, ...]
    timeout: int
    digest: str


def secret_path(path: str) -> bool:
    for part in path.casefold().split("/"):
        if (part.startswith(".env") or part.endswith((".pem", ".key", ".pfx", ".p12", ".ppk"))
                or part in {"local.settings.json", ".npmrc", ".netrc", "id_rsa", "id_ed25519",
                            "id_ecdsa", "id_dsa", "secrets.json", "credentials.json"}):
            return True
    return False


def protected_path(path: str, links: tuple[str, ...]) -> bool:
    parts = path.casefold().split("/")
    return (".git" in parts or "node_modules" in parts or secret_path(path)
            or any((path.casefold() + "/").startswith(link.casefold() + "/") for link in links))


def _table(value, name, required, optional=()):
    if not isinstance(value, dict):
        raise ValueError(f"{name} must be a table")  # noqa: TRY004 - invalid TOML field, not a Python API error
    unknown = value.keys() - set(required) - set(optional)
    missing = set(required) - value.keys()
    if unknown:
        raise ValueError(f"Unknown {name} key: {min(unknown)}")
    if missing:
        raise ValueError(f"Missing {name} key: {min(missing)}")
    return value


def _string(value, name):
    if not isinstance(value, str) or not value.strip() or "\0" in value:
        raise ValueError(f"{name} must be a nonempty string")
    return value


def _path(value, name, links=()):
    path = _string(value, name)
    parts = path.casefold().split("/")
    if (re.search(r'[\\:?"<>|\x00-\x1f]', path)
            or ("*" in path and name != "files.read")
            or any("**" in part and part != "**" for part in parts)
            or any(p in {"", ".", "..", ".git"} or p.endswith((" ", "."))
                   or PureWindowsPath(p).is_reserved() for p in parts)
            or secret_path(path)):
        raise ValueError(f"{name}: invalid repository-relative path: {path}")
    if name != "prepare.link" and protected_path(path, links):
        raise ValueError(f"{name} cannot access a dependency folder: {path}")
    return path


def _paths(values, name, links=(), *, required=False):
    if not isinstance(values, list) or (required and not values):
        raise ValueError(f"{name} must be a list of paths" + (" (nonempty)" if required else ""))
    paths = tuple(_path(p, name, links) for p in values)
    if len({p.casefold() for p in paths}) != len(paths):
        raise ValueError(f"Duplicate path in {name}")
    return paths


def load_task(path: Path, repo: Path | None = None) -> CodingTask:
    if repo is not None and (path.resolve().is_relative_to(repo.resolve())
                             or path.absolute().is_relative_to(repo.absolute())):
        raise ValueError("The task file must be outside the target repository")
    raw = path.read_bytes()
    data = _table(tomllib.loads(raw.decode("utf-8")), "task", {"version", "id", "text", "files", "test"},
                  {"commit", "prepare"})
    if type(data["version"]) is not int or data["version"] != 1:
        raise ValueError("Unsupported task version; expected 1")
    task_id = _string(data["id"], "id")
    if not re.fullmatch("[a-z0-9-]+", task_id):
        raise ValueError("Invalid task id: use lowercase letters, digits and hyphens")
    commit = data.get("commit")
    if commit is not None and not re.fullmatch("[0-9a-f]{40}", _string(commit, "commit")):
        raise ValueError("commit must be a full 40-character Git object ID")
    files = _table(data["files"], "files", {"read", "write"})
    prepare = _table(data.get("prepare", {}), "prepare", set(), {"commands", "link"})
    test = _table(data["test"], "test", {"runner", "paths"}, {"config", "suite", "timeout_seconds"})
    if test["runner"] != "jest":
        raise ValueError("Only the guarded jest runner is supported")
    timeout = test.get("timeout_seconds", 120)
    if type(timeout) is not int or timeout <= 0:
        raise ValueError("test.timeout_seconds must be a positive integer")
    commands = prepare.get("commands", [])
    if not isinstance(commands, list) or any(not isinstance(c, list) or not c for c in commands):
        raise ValueError("prepare.commands must be a list of nonempty argument lists")
    links = _paths(prepare.get("link", []), "prepare.link")
    for link in links:
        if any(link.casefold().startswith(other.casefold() + "/") for other in links):
            raise ValueError("Overlapping prepare.link folders")
    return CodingTask(
        id=task_id, commit=commit, text=_string(data["text"], "text"),
        readable=_paths(files["read"], "files.read", links),
        writable=_paths(files["write"], "files.write", links, required=True),
        test_paths=_paths(test["paths"], "test.paths", links, required=True),
        prepare=tuple(tuple(_string(arg, "prepare.commands argument") for arg in c) for c in commands),
        links=links, config=_path(test.get("config", "jest.config.js"), "test.config", links),
        suite=_paths(test.get("suite", []), "test.suite", links), timeout=timeout,
        digest=hashlib.sha256(raw).hexdigest(),
    )

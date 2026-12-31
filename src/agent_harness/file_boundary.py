"""Resolve read permissions once from tracked files; bound text access and edits."""
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import Path

from .task_file import protected_path

MAX_FILE = 1024 * 1024
MAX_WRITE = 16 * 1024


def _matches(parts: tuple[str, ...], path: str) -> bool:
    # Reachable positions in the path. ** consumes zero or more whole components.
    names = path.split("/")
    positions = {0}
    for part in parts:
        if part == "**":
            positions = set(range(min(positions), len(names) + 1))
        else:
            positions = {i + 1 for i in positions if i < len(names) and fnmatchcase(names[i], part)}
        if not positions:
            return False
    return len(names) in positions


def _text(data: bytes) -> str:
    if len(data) > MAX_FILE:
        raise ValueError("file_too_large")
    if b"\0" in data:
        raise ValueError("binary_file")
    return data.decode("utf-8")


def read_text(path: Path) -> str:
    with path.open("rb") as stream:
        return _text(stream.read(MAX_FILE + 1))


@dataclass
class Selection:
    paths: tuple[str, ...]
    matched: int
    binary: int = 0
    too_large: int = 0
    not_utf8: int = 0

    def counts(self) -> dict:
        return {"matched": self.matched, "readable": len(self.paths), "binary": self.binary,
                "too_large": self.too_large, "not_utf8": self.not_utf8}


def select_files(base: Path, tracked: list[str], patterns: tuple[str, ...], links: tuple[str, ...]) -> Selection:
    """Only consider the verified base's tracked paths, never new files in a run."""
    eligible = [p for p in tracked if not protected_path(p, links)]
    available = set(eligible)
    matches = dict.fromkeys(p for p in patterns if "*" not in p and p in available)
    globs = [tuple(p.replace("[", "[[]").split("/")) for p in patterns if "*" in p]
    if globs:
        matches.update(dict.fromkeys(p for p in eligible if any(_matches(g, p) for g in globs)))
    result = Selection((), len(matches))
    accepted = []
    for name in matches:
        try:
            read_text(base / name)
        except UnicodeDecodeError:
            result.not_utf8 += 1
        except ValueError as error:
            if str(error) == "file_too_large":
                result.too_large += 1
            elif str(error) == "binary_file":
                result.binary += 1
            else:
                raise
        else:
            accepted.append(name)
    result.paths = tuple(accepted)
    return result


def edit_bytes(before: str, after: str) -> bytes:
    """Bound the larger side of one replacement, not unchanged prefix and suffix bytes."""
    data = after.encode("utf-8")
    _text(data)
    if max(len(before.encode("utf-8")), len(data)) > MAX_FILE:
        raise ValueError("file_too_large")
    start = 0
    end = min(len(before), len(after))
    while start < end and before[start] == after[start]:
        start += 1
    suffix = 0
    while suffix < end - start and before[-1 - suffix] == after[-1 - suffix]:
        suffix += 1
    if any(len(s[start:len(s) - suffix].encode("utf-8")) > MAX_WRITE for s in (before, after)):
        raise ValueError("content_too_large")
    return data

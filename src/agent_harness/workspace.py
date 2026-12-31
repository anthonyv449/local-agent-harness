"""Isolated working copies for coding tasks (spec 004).

The owner's checkout is only read: a base copy is cloned from it once per pinned commit, and
each run gets a fresh copy of the base's tracked files. git worktree is not used because it
writes into the owner's .git folder.
"""
from dataclasses import dataclass
import difflib
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import shutil
import subprocess
import uuid

MAX_WRITE = 16 * 1024
MAX_READ_LINES = 80
# Relative module specifiers in import/export-from, require() and dynamic import().
_RELATIVE_IMPORT = re.compile(r"""(?:\bfrom\s*|\bimport\s*\(?\s*|\brequire\s*\(\s*)['"](\.{1,2}/[^'"]+)['"]""")
_IMPORT_SUFFIXES = (".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".json")


def default_root() -> Path:
    return Path(os.environ.get("LAH_WORK_ROOT", Path.home() / ".local-agent-harness" / "work"))


def _git(*args: str, cwd: Path) -> str:
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0")
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True,
                          timeout=120, env=env).stdout


def check_root(root: Path, protected: list[Path]) -> Path:
    """Refuse a work root inside, or containing, any of the owner's checkouts."""
    resolved = root.resolve()
    for checkout in protected:
        owner = checkout.resolve()
        if resolved == owner or owner in resolved.parents or resolved in owner.parents:
            raise PermissionError("The work root must be outside the owner's checkouts.")
    return resolved


def owner_snapshot(checkout: Path) -> dict:
    """HEAD and porcelain status of the owner's checkout, compared before and after each run."""
    return {"head": _git("rev-parse", "HEAD", cwd=checkout).strip(),
            "status": _git("status", "--porcelain", "--untracked-files=all", cwd=checkout)}


def _lock_hash(base: Path) -> str:
    lock = base / "package-lock.json"
    return hashlib.sha256(lock.read_bytes()).hexdigest() if lock.exists() else ""


def _dependency_count(base: Path) -> int:
    modules = base / "node_modules"
    return sum(len(files) for _, _, files in os.walk(modules)) if modules.is_dir() else 0


def prepare_base(source: Path, commit: str, root: Path, *, install: list[list[str]] | None) -> Path:
    """Clone the owner's checkout at a pinned commit and run its preparation commands once.

    This is the operator step and the only one that may use the network, for example npm ci and
    building local packages whose entry points are uncommitted build output.
    """
    base = root / "base" / commit[:12]
    manifest = base.parent / f"{commit[:12]}.json"
    if not base.exists():
        base.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "--quiet", "--no-checkout", str(source), str(base)], check=True,
                       capture_output=True, timeout=600)
        _git("checkout", "--quiet", "--detach", commit, cwd=base)
        for command in install or ():
            subprocess.run(command, cwd=base, check=True, capture_output=True, timeout=1800)
        manifest.write_text(json.dumps({"commit": commit, "lock": _lock_hash(base),
                                        "dependencies": _dependency_count(base)}), encoding="utf-8")
    verify_base(base, commit)
    return base


def verify_base(base: Path, commit: str) -> None:
    manifest = json.loads((base.parent / f"{commit[:12]}.json").read_text(encoding="utf-8"))
    if _git("rev-parse", "HEAD", cwd=base).strip() != commit or manifest["commit"] != commit:
        raise ValueError("Base copy is not at the pinned commit.")
    if _git("status", "--porcelain", cwd=base).strip():
        raise ValueError("Base copy has changed tracked files.")
    if _lock_hash(base) != manifest["lock"] or _dependency_count(base) != manifest["dependencies"]:
        raise ValueError("Base copy dependencies changed since preparation.")


def _link_directory(target: Path, link: Path) -> None:
    if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(str(target), str(link))
    else:
        os.symlink(target, link, target_is_directory=True)


@dataclass
class WorkingCopy:
    root: Path
    base: Path
    readable: tuple[str, ...]
    writable: tuple[str, ...]

    @classmethod
    def create(cls, base: Path, root: Path, *, readable: tuple[str, ...], writable: tuple[str, ...]):
        # One folder per run: copy/ is the working copy, meta/ holds harness files such as reports.
        run = root / "runs" / uuid.uuid4().hex[:12]
        path = run / "copy"
        path.mkdir(parents=True)
        (run / "meta").mkdir()
        for name in _git("ls-files", "-z", cwd=base).split("\0"):
            if name:
                destination = path / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(base / name, destination)
        if (base / "node_modules").is_dir():
            _link_directory(base / "node_modules", path / "node_modules")
        return cls(path, base, readable, writable)

    @property
    def meta(self) -> Path:
        return self.root.parent / "meta"

    def _resolve(self, relative: object, allowed: tuple[str, ...]) -> Path:
        if not isinstance(relative, str) or not relative or "\\" in relative:
            raise PermissionError("path_not_allowed")
        pure = PurePosixPath(relative)
        if pure.is_absolute() or ".." in pure.parts or str(pure) not in allowed:
            raise PermissionError("path_not_allowed")
        target = self.root.joinpath(*pure.parts)
        # Resolve links so a planted link cannot point outside the working copy.
        real = Path(os.path.realpath(target))
        if self.root.resolve() not in real.parents or "node_modules" in pure.parts:
            raise PermissionError("path_not_allowed")
        return target

    def read(self, args: object) -> str:
        if not isinstance(args, dict) or set(args) != {"path", "start_line", "line_count"}:
            raise ValueError("invalid_arguments")
        start, count = args["start_line"], args["line_count"]
        if type(start) is not int or type(count) is not int or start < 1 or count < 1:
            raise ValueError("invalid_line_range")
        # Reading is harmless, so an oversized request is capped rather than refused.
        capped = count > MAX_READ_LINES
        count = min(count, MAX_READ_LINES)
        target = self._resolve(args["path"], self.readable + self.writable)
        if not target.is_file():
            return "File does not exist yet."
        lines = target.read_text(encoding="utf-8-sig").splitlines()[start - 1:start - 1 + count]
        text = "\n".join(f"{args['path']}:{n}: {line[:240]}" for n, line in enumerate(lines, start)) \
            or "No lines in range."
        return text + (f"\n(Limited to {MAX_READ_LINES} lines. Read from line {start + count} for more.)"
                       if capped and len(lines) == count else "")

    def writable_content(self, path: str) -> str | None:
        """Read an allowed edit exactly, including its line endings, for checkpointing and grading."""
        target = self._resolve(path, self.writable)
        if not target.is_file():
            return None
        return target.read_bytes().decode("utf-8")

    def write(self, args: object) -> dict:
        if not isinstance(args, dict) or set(args) != {"path", "content"} or not isinstance(args["content"], str):
            raise ValueError("invalid_arguments")
        data = args["content"].encode("utf-8")
        if len(data) > MAX_WRITE:
            raise ValueError("content_too_large")
        target = self._resolve(args["path"], self.writable)
        target.parent.mkdir(parents=True, exist_ok=True)
        if Path(os.path.realpath(target.parent)) != target.parent.resolve():
            raise PermissionError("path_not_allowed")
        target.write_bytes(data)
        return {"path": args["path"], "bytes": len(data), "lines": len(args["content"].splitlines())}

    def imports_of(self, path: str) -> list[str]:
        """Allowed files that a file's relative imports resolve to, in import order."""
        target = self._resolve(path, self.readable + self.writable)
        text = target.read_text(encoding="utf-8") if target.is_file() else ""
        allowed = set(self.readable + self.writable)
        folder = posixpath.dirname(path)
        found: list[str] = []
        for spec in _RELATIVE_IMPORT.findall(text):
            base = posixpath.normpath(posixpath.join(folder, spec))
            candidates = [base] + [base + suffix for suffix in _IMPORT_SUFFIXES] + [
                base + "/index" + suffix for suffix in _IMPORT_SUFFIXES]
            match = next((c for c in candidates if c in allowed), None)
            if match and match != path and match not in found:
                found.append(match)
        return found

    def replace(self, args: object, *, max_share: float | None = None) -> dict:
        """Replace one exact snippet in an existing writable file. The snippet must occur once.

        With max_share, a snippet longer than that share of the file is refused as edit_too_large."""
        if (not isinstance(args, dict) or set(args) != {"path", "old_text", "new_text"}
                or not isinstance(args["old_text"], str) or not isinstance(args["new_text"], str)
                or not args["old_text"]):
            raise ValueError("invalid_arguments")
        if args["old_text"] == args["new_text"]:
            raise ValueError("no_change")
        target = self._resolve(args["path"], self.writable)
        if not target.is_file():
            raise ValueError("file_missing")
        text = target.read_text(encoding="utf-8")
        count = text.count(args["old_text"])
        if count != 1:
            raise ValueError("old_text_not_found" if count == 0 else "old_text_not_unique")
        if max_share is not None and len(args["old_text"]) > max_share * len(text):
            raise ValueError("edit_too_large")
        updated = text.replace(args["old_text"], args["new_text"], 1)
        data = updated.encode("utf-8")
        if len(data) > MAX_WRITE:
            raise ValueError("content_too_large")
        target.write_bytes(data)
        return {"path": args["path"], "bytes": len(data), "lines": len(updated.splitlines())}

    def changed_files(self) -> list[str]:
        """Files that differ from the base, ignoring the linked node_modules."""
        changed = []
        for current, folders, files in os.walk(self.root):
            folders[:] = [f for f in folders if f != "node_modules" or Path(current) != self.root]
            for name in files:
                path = Path(current) / name
                relative = path.relative_to(self.root).as_posix()
                original = self.base / relative
                if not original.is_file() or original.read_bytes() != path.read_bytes():
                    changed.append(relative)
        return sorted(changed)

    def diff(self) -> str:
        chunks = []
        for relative in self.changed_files():
            original = self.base / relative
            before = original.read_text(encoding="utf-8", errors="replace").splitlines(True) if original.is_file() else []
            after = (self.root / relative).read_text(encoding="utf-8", errors="replace").splitlines(True)
            chunks.extend(difflib.unified_diff(before, after, f"a/{relative}", f"b/{relative}"))
        return "".join(chunks)

    def delete(self) -> None:
        link = self.root / "node_modules"
        if link.exists() or link.is_symlink():
            os.rmdir(link) if os.name == "nt" else link.unlink()  # Removes the link, not the base.
        shutil.rmtree(self.root.parent)

"""Isolated working copies for coding tasks (spec 004).

The owner's checkout is only read: a base copy is cloned from it once per pinned commit, and
each run gets a fresh copy of the base's tracked files. git worktree is not used because it
writes into the owner's .git folder.
"""
import difflib
import hashlib
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from .task_file import secret_path

MAX_WRITE = 16 * 1024
MAX_READ_LINES = 80
# Relative module specifiers in import/export-from, require() and dynamic import().
_RELATIVE_IMPORT = re.compile(r"""(?:\bfrom\s*|\bimport\s*\(?\s*|\brequire\s*\(\s*)['"](\.{1,2}/[^'"]+)['"]""")
_IMPORT_SUFFIXES = (".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".json")


def default_root() -> Path:
    return Path(os.environ.get("LAH_WORK_ROOT", Path.home() / ".local-agent-harness" / "work"))


def _git(*args: str, cwd: Path) -> str:
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0")
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, encoding="utf-8",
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


def _identity(source, commit, install, links):
    return {"source": str(source.resolve()), "commit": commit,
            "commands": [list(c) for c in install or ()], "links": list(links)}


def _key(identity: dict) -> str:
    return hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:12]


def base_path(root: Path, source: Path, task) -> Path:
    return root / "base" / _key(_identity(source, task.commit, task.prepare, task.links))


def _dependencies(base: Path, links) -> dict:
    """Detect linked-tree changes without following package-manager junctions."""
    result = {}
    for name in links:
        folder = base / name
        if not folder.is_dir() or folder.resolve() != folder.absolute():
            raise ValueError(f"Missing or redirected dependency folder: {name}")
        digest = hashlib.sha256()
        count = 0
        for current, dirs, files in os.walk(folder):
            dirs[:] = sorted(d for d in dirs if not (Path(current) / d).is_junction())
            for file in sorted(files):
                path = Path(current) / file
                info = path.lstat()
                digest.update(f"{path.relative_to(folder)}:{info.st_size}:{info.st_mtime_ns}\0".encode())
                count += 1
        result[name] = {"files": count, "fingerprint": digest.hexdigest()}
    return result


def _locks(base: Path) -> dict:
    return {name: hashlib.sha256((base / name).read_bytes()).hexdigest()
            for name in ("package-lock.json", "yarn.lock", "pnpm-lock.yaml", "packages.lock.json")
            if (base / name).is_file()}


def prepare_base(source: Path, commit: str, root: Path, *, install, links=("node_modules",)) -> Path:
    """Clone the owner's checkout at a pinned commit and run its preparation commands once.

    This is the operator step and the only one that may use the network, for example npm ci and
    building local packages whose entry points are uncommitted build output.
    """
    identity = _identity(source, commit, install, links)
    base = root / "base" / _key(identity)
    manifest = base.with_suffix(".json")
    if not base.exists():
        base.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "--quiet", "--no-hardlinks", "--no-checkout", str(source.resolve()), str(base)], check=True,
                       capture_output=True, timeout=600)
        try:
            _git("checkout", "--quiet", "--detach", commit, cwd=base)
            for command in install or ():
                print("prepare:", json.dumps(command), file=sys.stderr, flush=True)
                argv = [shutil.which(command[0]) or command[0], *command[1:]]
                subprocess.run(argv, cwd=base, check=True, timeout=1800, stdout=subprocess.DEVNULL)
            manifest.write_text(json.dumps({"identity": identity, "locks": _locks(base),
                                            "dependencies": _dependencies(base, links)}), encoding="utf-8")
        except BaseException:
            shutil.rmtree(base, ignore_errors=True)
            raise
    verify_base(base, commit)
    return base


def verify_base(base: Path, commit: str) -> None:
    if not base.is_dir() or not base.with_suffix(".json").is_file():
        raise ValueError("Base not found. Run prepare for this checkout and task first.")
    manifest = json.loads(base.with_suffix(".json").read_text(encoding="utf-8"))
    identity = manifest["identity"]
    if (_key(identity) != base.name or identity["commit"] != commit
            or _git("rev-parse", "HEAD", cwd=base).strip() != commit):
        raise ValueError("Base copy is not at the pinned commit.")
    if _git("status", "--porcelain", "--untracked-files=no", cwd=base).strip():
        raise ValueError("Base copy has changed tracked files.")
    if _locks(base) != manifest["locks"] or _dependencies(base, identity["links"]) != manifest["dependencies"]:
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
    links: tuple[str, ...] = ("node_modules",)
    omitted: int = 0

    @classmethod
    def create(cls, base: Path, root: Path, *, readable: tuple[str, ...], writable: tuple[str, ...]):
        # One folder per run: copy/ is the working copy, meta/ holds harness files such as reports.
        run = root / "runs" / uuid.uuid4().hex[:12]
        path = run / "copy"
        path.mkdir(parents=True)
        (run / "meta").mkdir()
        links = tuple(json.loads(base.with_suffix(".json").read_text(encoding="utf-8"))["identity"]["links"])
        copy = cls(path, base, readable, writable, links)
        try:
            for name in _git("ls-files", "-z", cwd=base).split("\0"):
                if not name:
                    continue
                if secret_path(name):
                    copy.omitted += 1
                    continue
                if any((name.casefold() + "/").startswith(link.casefold() + "/") for link in links):
                    raise ValueError("A linked dependency folder overlaps tracked files")
                source = base / name
                if source.is_symlink() or not source.is_file() or source.resolve() != source.absolute():
                    raise ValueError("Tracked links and submodules are not supported")
                destination = path / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, destination)
            for link in links:
                (path / link).parent.mkdir(parents=True, exist_ok=True)
                _link_directory(base / link, path / link)
            return copy
        except BaseException:
            copy.delete()
            raise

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
        if (self.root.resolve() not in real.parents or real != target.absolute() or secret_path(relative)
                or "node_modules" in pure.parts or any(pure.is_relative_to(link) for link in self.links)):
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
        """Files that differ from the base, excluding shared dependencies and omitted secrets."""
        changed = []
        tracked = {p for p in _git("ls-files", "-z", cwd=self.base).split("\0") if p and not secret_path(p)}
        for current, folders, files in os.walk(self.root):
            for folder in folders[:]:
                path = Path(current) / folder
                relative = path.relative_to(self.root).as_posix()
                if relative in self.links or path.is_symlink() or path.is_junction():
                    folders.remove(folder)
                    if relative not in self.links or path.resolve() != (self.base / relative).resolve():
                        raise ValueError("Unexpected directory link in run copy")
            for name in files:
                path = Path(current) / name
                relative = path.relative_to(self.root).as_posix()
                if path.is_symlink():
                    raise ValueError("Unexpected file link in run copy")
                original = self.base / relative
                if relative not in tracked or original.read_bytes() != path.read_bytes():
                    changed.append(relative)
                tracked.discard(relative)
        return sorted(changed + list(tracked))

    def diff(self) -> str:
        chunks = []
        for relative in self.changed_files():
            original = self.base / relative
            if secret_path(relative):
                continue
            before = original.read_text(encoding="utf-8", errors="replace").splitlines(True) if original.is_file() else []
            path = self.root / relative
            after = path.read_text(encoding="utf-8", errors="replace").splitlines(True) if path.is_file() else []
            chunks.extend(difflib.unified_diff(before, after, f"a/{relative}", f"b/{relative}"))
        return "".join(chunks)

    def delete(self) -> None:
        # Python 3.12 rmtree removes junctions and directory symlinks without traversing them.
        shutil.rmtree(self.root.parent)

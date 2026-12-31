"""Compare a run with its pinned commit using a disposable Git index and object store."""
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from .task_file import secret_path


@dataclass(frozen=True)
class Changes:
    paths: list[str]
    ignored: int
    patch: bytes


def _names(data: bytes) -> set[str]:
    return {name.decode("utf-8") for name in data.split(b"\0") if name}


def _paths(names) -> bytes:
    return b"".join(name.encode("utf-8") + b"\0" for name in names)


def _files(root: Path, base: Path, links: tuple[str, ...]) -> tuple[set[str], set[str]]:
    """Never scan linked trees, including Windows junctions Git might treat as folders."""
    paths, unexpected = set(), set()
    for name in links:
        if (root / name).resolve() != (base / name).resolve():
            raise ValueError("Dependency link changed during run")
    for current, dirs, files in os.walk(root):
        for name in dirs[:] + files:
            path = Path(current) / name
            relative = path.relative_to(root).as_posix()
            if relative in links:
                if name in dirs:
                    dirs.remove(name)
            elif name.casefold() == ".git" or path.is_symlink() or path.is_junction():
                unexpected.add(relative)
                if name in dirs:
                    dirs.remove(name)
            elif name in files:
                paths.add(relative)
    return paths, unexpected


def compare(base: Path, root: Path, links: tuple[str, ...], writable: tuple[str, ...]) -> Changes:
    """Only export a patch if the entire non-ignored change is inside the write list."""
    current, unexpected = _files(root, base, links)
    if unexpected:
        return Changes(sorted(unexpected), 0, b"")
    with TemporaryDirectory() as folder:
        scratch = Path(folder)
        objects = scratch / "objects"
        objects.mkdir()
        empty = scratch / "exclude"
        empty.touch()
        env = dict(os.environ, GIT_INDEX_FILE=str(scratch / "index"), GIT_OBJECT_DIRECTORY=str(objects),
                   GIT_ALTERNATE_OBJECT_DIRECTORIES=str(base / ".git" / "objects"), GIT_OPTIONAL_LOCKS="0")

        def git(*args: str, tree: Path = root, data: bytes = b"", no_match: bool = False) -> bytes:
            command = ["git", f"--git-dir={base / '.git'}", f"--work-tree={tree}",
                       "-c", f"core.excludesFile={empty}", "-c", f"core.hooksPath={scratch}", *args]
            result = subprocess.run(command, check=False, cwd=tree, env=env, input=data,
                                    capture_output=True, timeout=120)
            if result.returncode and not (no_match and result.returncode == 1):
                raise ValueError(f"Git comparison failed: {args[0]}")
            return result.stdout

        git("read-tree", "HEAD")
        tracked = _names(git("ls-files", "-z"))
        # Evaluate new files against the committed .gitignore files, not ones a test just wrote.
        new = current - tracked
        ignored = set()
        if new:
            rules = scratch / "rules"
            rules.mkdir()
            ignores = [p for p in tracked if p.rsplit("/", 1)[-1] == ".gitignore" and not secret_path(p)]
            if ignores:
                git("checkout-index", "-z", "--stdin", tree=rules, data=_paths(ignores))
            ignored = _names(git("check-ignore", "--no-index", "-z", "--stdin", tree=rules,
                                 data=_paths(new), no_match=True))

        # An omitted tracked secret is not a deletion. A recreated secret is a boundary failure.
        candidates = (current | tracked) - ignored
        forbidden = {p for p in current - ignored if secret_path(p)}
        paths = [p for p in candidates if not secret_path(p)]
        if paths:
            git("--literal-pathspecs", "add", "-f", "-A", "--pathspec-from-file=-",
                "--pathspec-file-nul", data=_paths(paths))
        diff = ("diff", "--cached", "--no-renames", "--no-ext-diff", "--no-textconv")
        changed = _names(git(*diff, "--name-only", "-z", "HEAD")) | forbidden
        patch = b""
        if changed and not forbidden and changed.issubset(writable):
            patch = git(*diff, "--binary", "--full-index", "--src-prefix=a/", "--dst-prefix=b/", "HEAD")
            git("read-tree", "--reset", "HEAD")
            git("apply", "--cached", "--check", "--whitespace=nowarn", "-", data=patch)
        return Changes(sorted(changed), len(ignored), patch)

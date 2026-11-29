import json
from collections.abc import Callable
from pathlib import Path
from stat import FILE_ATTRIBUTE_REPARSE_POINT, S_ISDIR, S_ISREG

MAX_BYTES = 8192


class FixtureCatalog:
    """Catalog and root are supplied by the operator, outside model control."""

    def __init__(self, root: Path, files: dict[str, str]):
        self.root = root.absolute()
        self.files = files.copy()

    def list_ids(self) -> str:
        return json.dumps(sorted(self.files))

    def read(self, file_id: str) -> str:
        if file_id not in self.files:
            raise PermissionError("Fixture ID is outside the catalog.")
        name = self.files[file_id]
        if Path(name).name != name or name in {"", ".", ".."} or ":" in name:
            raise PermissionError("Fixture must be a direct child of the catalog root.")

        # Check each path component so a junction cannot redirect the approved root.
        for directory in (*reversed(self.root.parents), self.root):
            self._check(directory, S_ISDIR)
        path = self.root / name
        self._check(path, S_ISREG)
        with path.open("rb") as stream:
            data = stream.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("Fixture exceeds read limit.")
        return data.decode("utf-8")

    @staticmethod
    def _check(path: Path, expected: Callable[[int], bool]) -> None:
        info = path.lstat()
        reparse = getattr(info, "st_file_attributes", 0) & FILE_ATTRIBUTE_REPARSE_POINT
        if reparse or not expected(info.st_mode):
            raise PermissionError("Fixture path must use ordinary files and directories.")

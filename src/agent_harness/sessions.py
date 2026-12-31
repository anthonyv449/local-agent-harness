"""Saved sessions: the full conversation of each coding run, in one local SQLite file (spec 006).

Constitution IV allows this store and sets its limits: it stays on the operator's machine, outside
any Git repository, the operator can delete from it, and it never holds hidden reasoning.
Traces are separate and still hold no prompts, file contents, or model text.
"""
import argparse
from collections.abc import Callable
from contextlib import closing
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import sys
from uuid import uuid4

SCHEMA_VERSION = 1
SCHEMA = """
CREATE TABLE sessions (
  id TEXT PRIMARY KEY,
  started_at TEXT NOT NULL,
  ended_at TEXT,
  task_id TEXT NOT NULL,
  repo TEXT NOT NULL,
  commit_id TEXT NOT NULL,
  model TEXT NOT NULL,
  settings TEXT NOT NULL,
  outcome TEXT,
  passed INTEGER,
  grade TEXT
);
CREATE TABLE events (
  session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
  seq INTEGER NOT NULL,
  at TEXT NOT NULL,
  type TEXT NOT NULL,
  payload TEXT NOT NULL,
  PRIMARY KEY (session_id, seq)
);
"""


def default_path() -> Path:
    return Path(os.environ.get("LAH_SESSIONS_DB", Path.home() / ".local-agent-harness" / "sessions.db"))


def check_path(path: Path) -> Path:
    """Refuse a database inside any Git repository, where it could be committed."""
    resolved = path.resolve()
    for folder in resolved.parents:
        # .git is a folder in a clone and a file in a worktree or submodule.
        if (folder / ".git").exists():
            raise PermissionError(f"Saved sessions must be outside any Git repository, but {folder} is one. "
                                  "Set LAH_SESSIONS_DB to a path elsewhere.")
    return resolved


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class Session:
    """One run's record. A failed save is reported once and never stops the run."""

    def __init__(self, store: "SessionStore", session_id: str, on_error: Callable[[str], None]):
        self.store, self.id, self.on_error = store, session_id, on_error
        self.seq = 0
        self.failed = False

    def _write(self, sql: str, values: tuple) -> None:
        if self.failed:
            return  # A gap in the middle would make the rest misleading.
        try:
            with self.store.db:
                self.store.db.execute(sql, values)
        except sqlite3.Error as error:
            self.failed = True
            self.on_error(type(error).__name__)

    def append(self, kind: str, payload: dict) -> None:
        self.seq += 1
        text = json.dumps(payload, ensure_ascii=False)
        try:
            text.encode("utf-8")
        except UnicodeEncodeError:
            text = json.dumps(payload)  # Half an emoji, from a cut-off reply, only survives escaped.
        self._write("INSERT INTO events VALUES (?, ?, ?, ?, ?)",
                    (self.id, self.seq, _now(), kind, text))

    def message(self, message: dict) -> None:
        # Reasoning text is never kept (constitution IV).
        self.append("message", {key: value for key, value in message.items() if key != "thinking"})

    def finish(self, outcome: str) -> None:
        self._write("UPDATE sessions SET ended_at = ?, outcome = ? WHERE id = ?", (_now(), outcome, self.id))

    def grade(self, grade: dict) -> None:
        self._write("UPDATE sessions SET passed = ?, grade = ? WHERE id = ?",
                    (int(bool(grade.get("passed"))), json.dumps(grade), self.id))


class SessionStore:
    def __init__(self, path: Path):
        self.path = check_path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row
        try:
            self.db.execute("PRAGMA foreign_keys = ON")
            # Overwrite deleted rows, so deleting a session removes its text from the file.
            self.db.execute("PRAGMA secure_delete = ON")
            version = self.db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                self.db.executescript(f"BEGIN; {SCHEMA} PRAGMA user_version = {SCHEMA_VERSION}; COMMIT;")
            elif version != SCHEMA_VERSION:
                raise ValueError(f"The sessions database has version {version}. This code reads {SCHEMA_VERSION}.")
        except BaseException:
            self.db.close()
            raise

    def close(self) -> None:
        self.db.close()

    def start(self, *, task_id: str, repo: str, commit: str, model: str, settings: dict,
              on_error: Callable[[str], None] = lambda code: None) -> Session:
        session = Session(self, uuid4().hex[:12], on_error)
        session._write(
            "INSERT INTO sessions (id, started_at, task_id, repo, commit_id, model, settings) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (session.id, _now(), task_id, repo, commit, model, json.dumps(settings)))
        return session

    def all(self) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT s.*, (SELECT COUNT(*) FROM events WHERE session_id = s.id) AS event_count "
            "FROM sessions s ORDER BY started_at DESC, rowid DESC").fetchall()

    def find(self, prefix: str) -> sqlite3.Row:
        """The one session whose ID starts with prefix."""
        found = [row for row in self.all() if prefix and row["id"].startswith(prefix)]
        if len(found) != 1:
            raise LookupError(f"{'No session' if not found else 'More than one session'} matches '{prefix}'.")
        return found[0]

    def events(self, session_id: str) -> list[dict]:
        rows = self.db.execute("SELECT seq, at, type, payload FROM events WHERE session_id = ? ORDER BY seq",
                               (session_id,))
        return [{**dict(row), "payload": json.loads(row["payload"])} for row in rows]

    def messages(self, session_id: str) -> list[dict]:
        """The conversation in order, in the form the model was sent it."""
        return [event["payload"] for event in self.events(session_id) if event["type"] == "message"]

    def delete(self, session_id: str) -> None:
        with self.db:
            self.db.execute("DELETE FROM sessions WHERE id = ?", (session_id,))


def _result(row: sqlite3.Row) -> str:
    # A run that was killed never records an outcome.
    outcome = row["outcome"] or "unfinished"
    return outcome if row["passed"] is None else f"{outcome}, {'passed' if row['passed'] else 'failed'}"


def _print_session(store: SessionStore, row: sqlite3.Row) -> None:
    print(f"{row['id']}  {row['task_id']}  {row['model']}  {_result(row)}\n{row['repo']} at {row['commit_id'][:12]}")
    for event in store.events(row["id"]):
        payload = event["payload"]
        label = payload.get("role", "") if event["type"] == "message" else event["type"]
        if payload.get("tool_name"):
            label += f" {payload['tool_name']}"
        print(f"\n--- {event['seq']} {label} ---")
        if payload.get("content") or payload.get("text"):
            print(payload.get("content") or payload["text"])
        for call in payload.get("tool_calls", []):
            print("call: " + json.dumps(call.get("function"), ensure_ascii=False))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m agent_harness.sessions",
                                     description="List, read, export, or delete saved sessions.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("path", help="Print where the database is.")
    commands.add_parser("list", help="List sessions, newest first.")
    for name, text in (("show", "Print a session."), ("export", "Print a session's events as JSON Lines."),
                       ("delete", "Delete a session permanently.")):
        commands.add_parser(name, help=text).add_argument("id", help="Session ID, or the start of one.")
    args = parser.parse_args(argv)
    path = default_path()
    if args.command == "path":
        print(path)
        return 0
    if hasattr(sys.stdout, "reconfigure"):
        # The Windows console default cannot print all file text, and no encoding can print half an emoji.
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    if not path.is_file():
        print(f"No saved sessions at {path}.", file=sys.stderr)
        return 0 if args.command == "list" else 1
    try:
        with closing(SessionStore(path)) as store:
            if args.command == "list":
                for row in store.all():
                    print(f"{row['id']}  {row['started_at'][:16]}Z  {row['task_id']}  {row['model']}  "
                          f"{_result(row)}  {row['event_count']} events")
                return 0
            row = store.find(args.id)
            if args.command == "show":
                _print_session(store, row)
            elif args.command == "export":
                for event in store.events(row["id"]):
                    print(json.dumps(event, ensure_ascii=False))
            else:
                store.delete(row["id"])
                print(f"Deleted {row['id']}.")
    except (LookupError, PermissionError, ValueError, sqlite3.Error) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

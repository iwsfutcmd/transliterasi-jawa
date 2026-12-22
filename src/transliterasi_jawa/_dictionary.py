"""Read the optional precompiled word lists without materializing them in Python."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator, Mapping
from pathlib import Path
from threading import Lock
from weakref import finalize

FORMAT = 1
Entry = tuple[int, bool, str]
LOOKUP = "SELECT count, rw, spelling FROM words WHERE system = ? AND aksara = ?"


class Words(Mapping[str, Entry]):
    """One spelling system. Segmenters may share a connection across threads."""

    def __init__(self, db: sqlite3.Connection, system: str, lock: Lock):
        self._db = db
        self._system = system
        self._lock = lock

    def get(self, key: str, default=None):
        with self._lock:
            row = self._db.execute(LOOKUP, (self._system, key)).fetchone()
        return default if row is None else (row[0], bool(row[1]), row[2])

    def __getitem__(self, key: str) -> Entry:
        entry = self.get(key)
        if entry is None:
            raise KeyError(key)
        return entry

    def __len__(self) -> int:
        with self._lock:
            return self._db.execute("SELECT count(*) FROM words WHERE system = ?", (self._system,)).fetchone()[0]

    def __iter__(self) -> Iterator[str]:
        with self._lock:
            rows = self._db.execute("SELECT aksara FROM words WHERE system = ?", (self._system,)).fetchall()
        return (row[0] for row in rows)


def load(path: Path, fingerprint: str) -> dict[str, Words] | None:
    """Reject obsolete dictionaries before the first lookup. Never create a journal."""
    try:
        db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True,
                             check_same_thread=False)
    except sqlite3.Error:
        return None
    # Both views retain the same lock. Close after the last view goes away.
    lock = Lock()
    close = finalize(lock, db.close)
    try:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        metadata = db.execute("SELECT fingerprint FROM metadata").fetchone()
        if version == FORMAT and metadata == (fingerprint,):
            # Check both systems and all required columns without a table scan.
            query = "SELECT aksara, count, rw, spelling FROM words WHERE system = ? LIMIT 1"
            if all(db.execute(query, (s,)).fetchone() for s in ("S", "T")):
                return {s: Words(db, s, lock) for s in ("S", "T")}
    except sqlite3.Error:
        pass
    close()
    return None

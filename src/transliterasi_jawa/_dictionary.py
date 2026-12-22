"""Read the optional precompiled word lists without materializing them in Python."""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from collections.abc import Iterator, Mapping
from functools import lru_cache
from pathlib import Path
from threading import Lock
from weakref import finalize

from transliterasi_jawa.lexicon import Entry as LatinEntry, Lexicon
from transliterasi_jawa.normalize import Spellings

FORMAT = 2
Entry = tuple[int, bool, str]
# A key has either a shared entry (*) or one or two system-specific entries.
# A single index seek by aksara suffices when we exclude the other system.
LOOKUP = "SELECT count, rw, spelling FROM words WHERE aksara = ? AND system != ?"


class Words(Mapping[str, Entry]):
    """One spelling system. Segmenters may share a connection across threads."""

    def __init__(self, db: sqlite3.Connection, system: str, lock: Lock):
        self._db = db
        self._other = "S" if system == "T" else "T"
        self._lock = lock

    def get(self, key: str, default=None):
        with self._lock:
            row = self._db.execute(LOOKUP, (key, self._other)).fetchone()
        return default if row is None else (row[0], bool(row[1]), row[2])

    def __getitem__(self, key: str) -> Entry:
        entry = self.get(key)
        if entry is None:
            raise KeyError(key)
        return entry

    def __len__(self) -> int:
        with self._lock:
            return self._db.execute("SELECT count(*) FROM words WHERE system != ?", (self._other,)).fetchone()[0]

    def __iter__(self) -> Iterator[str]:
        with self._lock:
            rows = self._db.execute("SELECT aksara FROM words WHERE system != ?", (self._other,)).fetchall()
        return (row[0] for row in rows)


class Latin(Mapping):
    """Bounded point lookups for a Latin lexicon or normalization table."""

    def __init__(self, db: sqlite3.Connection, lock: Lock, *, forms: bool):
        self._db = db
        self._lock = lock
        self._column = "total" if forms else "frequency"
        query = ("SELECT total, forms FROM latin WHERE key = ?" if forms else
                 "SELECT frequency, rw FROM latin WHERE key = ?")

        @lru_cache(maxsize=8192)
        def lookup(key: str):
            with lock:
                row = db.execute(query, (key,)).fetchone()
            if row is None or row[0] is None:
                return None
            if not forms:
                return LatinEntry(row[0], bool(row[1]))
            counts, rw = json.loads(row[1])
            return Spellings(counts, row[0], frozenset(rw))

        self._lookup = lookup

    def get(self, key, default=None):
        entry = self._lookup(key)
        return default if entry is None else entry

    def __getitem__(self, key):
        entry = self._lookup(key)
        if entry is None:
            raise KeyError(key)
        return entry

    def __contains__(self, key):
        return self._lookup(key) is not None

    def __len__(self):
        with self._lock:
            return self._db.execute(f"SELECT count({self._column}) FROM latin").fetchone()[0]

    def __iter__(self):
        with self._lock:
            cursor = self._db.execute(f"SELECT key FROM latin WHERE {self._column} IS NOT NULL")
        while True:
            with self._lock:
                rows = cursor.fetchmany(1024)
            if not rows:
                break
            yield from (row[0] for row in rows)


class Database:
    """A shared connection. Latin segmentation alone needs the hyphen tables."""

    def __init__(self, db: sqlite3.Connection, lock: Lock):
        self._db = db
        self._lock = lock
        self.words = {s: Words(db, s, lock) for s in ("S", "T")}
        self.forms = Latin(db, lock, forms=True)

    def readings(self, key: str) -> Counter:
        with self._lock:
            row = self._db.execute("SELECT counts FROM readings WHERE key = ?", (key,)).fetchone()
        return Counter(json.loads(row[0])) if row else Counter()

    def lexicon(self) -> Lexicon:
        with self._lock:
            total = self._db.execute("SELECT frequency_sum FROM metadata").fetchone()[0]
            pairs = set(self._db.execute("SELECT first, second FROM pairs"))
            offsets = {k: json.loads(at) for k, at in self._db.execute("SELECT key, offsets FROM hyphens")}
        return Lexicon(Latin(self._db, self._lock, forms=False), pairs, offsets, total=total)


def load(path: Path, fingerprint: str) -> Database | None:
    """Reject obsolete dictionaries before the first lookup. Never create a journal."""
    try:
        db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True,
                             check_same_thread=False)
    except sqlite3.Error:
        return None
    # All views retain the same lock. Close after the last view goes away.
    lock = Lock()
    close = finalize(lock, db.close)
    try:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        metadata = db.execute("SELECT fingerprint FROM metadata").fetchone()
        if version == FORMAT and metadata == (fingerprint,):
            # Check both systems and all required columns without a table scan.
            query = "SELECT aksara, count, rw, spelling FROM words WHERE system IN (?, '*') LIMIT 1"
            if all(db.execute(query, (s,)).fetchone() for s in ("S", "T")):
                db.execute("SELECT frequency_sum FROM metadata")
                db.execute("SELECT key, frequency, rw, total, forms FROM latin LIMIT 0")
                db.execute("SELECT first, second FROM pairs LIMIT 0")
                db.execute("SELECT key, counts FROM readings LIMIT 0")
                db.execute("SELECT key, offsets FROM hyphens LIMIT 0")
                return Database(db, lock)
    except sqlite3.Error:
        pass
    close()
    return None

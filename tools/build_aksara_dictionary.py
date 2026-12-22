"""Compile Latin, Simplified and Traditional dictionaries before building release wheels."""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import subprocess
import sys
from contextlib import closing
from itertools import zip_longest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from transliterasi_jawa import aksara_segment as segment, annotate  # noqa: E402
from transliterasi_jawa._dictionary import FORMAT  # noqa: E402
from transliterasi_jawa.lexicon import default  # noqa: E402
from transliterasi_jawa.normalize import spellings  # noqa: E402


def rows(lists):
    """Share only entries whose frequency, flag and preferred spelling all agree."""
    simple, traditional = lists["S"], lists["T"]
    for key in sorted(simple.keys() | traditional.keys()):
        if simple.get(key) == traditional.get(key):
            yield key, "*", *simple[key]
        else:
            for system in ("S", "T"):
                if key in lists[system]:
                    yield key, system, *lists[system][key]


def latin_rows(lexicon, forms):
    # The two corpora have different coverage and counts. A missing entry
    # must stay distinct from a known entry with zero occurrences.
    for k in sorted(lexicon.entries.keys() | forms.keys()):
        e, s = lexicon.get(k), forms.get(k)
        variants = (json.dumps([s.counts, sorted(s.rw)], ensure_ascii=False, separators=(",", ":"))
                    if s else None)
        yield k, e.count if e else None, e.rw if e else None, s.total if s else None, variants


def verify(expected, stored):
    for before, after in zip_longest(expected, stored):
        if before != after:
            raise ValueError(f"dictionary mismatch: {before!r} != {after!r}")


def build(path: Path, lists, revision: str, lexicon, forms, readings) -> None:
    with TemporaryDirectory(dir=path.parent) as tmp:
        dest = Path(tmp) / path.name
        with closing(sqlite3.connect(dest)) as db:
            db.execute(f"PRAGMA user_version = {FORMAT}")
            db.execute("CREATE TABLE metadata (fingerprint TEXT, generator TEXT, keep INTEGER, "
                       "cldr_revision TEXT, sources TEXT, frequency_sum INTEGER)")
            db.execute("INSERT INTO metadata VALUES (?, ?, ?, ?, ?, ?)",
                       (segment.checksum(), segment.VERSION, segment.SETTINGS.keep, revision,
                        json.dumps(segment.source_hashes(), sort_keys=True), lexicon.total))
            db.execute("CREATE TABLE words (aksara TEXT, system TEXT, count INTEGER, rw INTEGER, "
                       "spelling TEXT, PRIMARY KEY (aksara, system)) WITHOUT ROWID")
            db.executemany("INSERT INTO words VALUES (?, ?, ?, ?, ?)", rows(lists))
            db.execute("CREATE TABLE latin (key TEXT PRIMARY KEY, frequency INTEGER, rw INTEGER, "
                       "total INTEGER, forms TEXT) WITHOUT ROWID")
            db.executemany("INSERT INTO latin VALUES (?, ?, ?, ?, ?)", latin_rows(lexicon, forms))
            db.execute("CREATE TABLE readings (key TEXT PRIMARY KEY, counts TEXT) WITHOUT ROWID")
            marks = [(k, json.dumps(v, ensure_ascii=False, separators=(",", ":")))
                     for k, v in sorted(readings.items())]
            db.executemany("INSERT INTO readings VALUES (?, ?)", marks)
            db.execute("CREATE TABLE pairs (first TEXT, second TEXT)")
            db.executemany("INSERT INTO pairs VALUES (?, ?)", sorted(lexicon.pairs))
            db.execute("CREATE TABLE hyphens (key TEXT, offsets TEXT)")
            offsets = [(k, json.dumps(v)) for k, v in sorted(lexicon.hyphen_at.items())]
            db.executemany("INSERT INTO hyphens VALUES (?, ?)", offsets)
            db.commit()
            db.execute("VACUUM")
            for system in ("S", "T"):
                expected = ((k, *entry) for k, entry in sorted(lists[system].items()))
                verify(expected, db.execute("SELECT aksara, count, rw, spelling FROM words "
                                            "WHERE system IN (?, '*') ORDER BY aksara", (system,)))
            verify(latin_rows(lexicon, forms), db.execute("SELECT * FROM latin ORDER BY key"))
            verify(sorted(lexicon.pairs), db.execute("SELECT * FROM pairs ORDER BY first, second"))
            verify(marks, db.execute("SELECT * FROM readings ORDER BY key"))
            verify(offsets, db.execute("SELECT * FROM hyphens ORDER BY key"))
        dest.replace(path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?", default=segment.DATA / "aksara.sqlite3")
    args = parser.parse_args()
    if not segment.ICU4X or segment.TRANSFORMS != ROOT / "vendor/cldr-rbt/common/transforms":
        parser.error("Use stock ICU4X and the bundled CLDR checkout to build release data")
    revision = subprocess.check_output(
        ["git", "-C", str(ROOT / "vendor/cldr-rbt"), "rev-parse", "HEAD"], text=True
    ).strip()
    # Always rebuild from the source tables, even with a previous database in place.
    os.environ["TRANSLITERASI_JAWA_PRECOMPILED"] = "0"
    lists = segment.make(segment.SETTINGS.keep)
    build(args.output, lists, revision, default(), spellings(), annotate.spellings())
    print(f"Verified {len(lists['S']):,} Simplified and {len(lists['T']):,} Traditional entries")
    print(f"Verified {len(default().entries):,} Latin keys and {len(spellings()):,} spelling records")


if __name__ == "__main__":
    main()

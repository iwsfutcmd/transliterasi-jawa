"""Compile the stock Simplified and Traditional dictionaries before building release wheels."""

from __future__ import annotations

import argparse
import json
import sqlite3
import subprocess
import sys
from contextlib import closing
from itertools import zip_longest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from transliterasi_jawa import aksara_segment as segment  # noqa: E402
from transliterasi_jawa._dictionary import FORMAT  # noqa: E402


def rows(lists):
    for system in ("S", "T"):
        for aksara, entry in sorted(lists[system].items()):
            yield system, aksara, *entry


def build(path: Path, lists, revision: str) -> None:
    with TemporaryDirectory(dir=path.parent) as tmp:
        dest = Path(tmp) / path.name
        with closing(sqlite3.connect(dest)) as db:
            db.execute(f"PRAGMA user_version = {FORMAT}")
            db.execute("CREATE TABLE metadata (fingerprint TEXT, generator TEXT, keep INTEGER, "
                       "cldr_revision TEXT, sources TEXT)")
            db.execute("INSERT INTO metadata VALUES (?, ?, ?, ?, ?)",
                       (segment.checksum(), segment.VERSION, segment.SETTINGS.keep, revision,
                        json.dumps(segment.source_hashes(), sort_keys=True)))
            db.execute("CREATE TABLE words (system TEXT, aksara TEXT, count INTEGER, rw INTEGER, "
                       "spelling TEXT, PRIMARY KEY (system, aksara)) WITHOUT ROWID")
            db.executemany("INSERT INTO words VALUES (?, ?, ?, ?, ?)", rows(lists))
            db.commit()
            stored = db.execute("SELECT * FROM words ORDER BY system, aksara")
            for expected, actual in zip_longest(rows(lists), stored):
                if expected != actual:
                    raise ValueError(f"dictionary mismatch: {expected!r} != {actual!r}")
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
    lists = segment.make(segment.SETTINGS.keep)
    build(args.output, lists, revision)
    print(f"Verified {len(lists['S']):,} Simplified and {len(lists['T']):,} Traditional entries")


if __name__ == "__main__":
    main()

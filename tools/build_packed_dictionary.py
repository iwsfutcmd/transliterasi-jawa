"""Build and verify the experimental word and frequency tables from release data."""

from __future__ import annotations

import argparse
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from packed_dictionary import Packed, pack

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

WORDS = "SELECT aksara, system, count, rw, spelling FROM words ORDER BY aksara, system"
LATIN = "SELECT key, frequency, rw FROM latin WHERE frequency IS NOT NULL ORDER BY key"


def build(db, fingerprint):
    source, = db.execute("SELECT fingerprint FROM metadata").fetchone()
    if source != fingerprint:
        raise ValueError("rebuild the SQLite dictionary for this checkout")
    data = pack(source, db.execute(WORDS), db.execute(LATIN))
    view = Packed(data, source)
    for key, mask, count, rw, spelling in db.execute(WORDS):
        for system in ("S", "T") if mask == "*" else (mask,):
            if view.word(key, system) != (count, bool(rw), spelling):
                raise ValueError(f"mismatch for {key!r} in {system}")
    for key, count, rw in db.execute(LATIN):
        if view.frequency(key) != (count, bool(rw)):
            raise ValueError(f"frequency mismatch for {key!r}")
    return data


def main():
    from transliterasi_jawa import aksara_segment
    from transliterasi_jawa._dictionary import FORMAT

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    source = aksara_segment.DATA / "aksara.sqlite3"
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        if db.execute("PRAGMA user_version").fetchone()[0] != FORMAT:
            parser.error("unsupported SQLite dictionary format")
        data = build(db, aksara_segment.checksum())
    with args.output.open("xb") as out:
        out.write(data)
    print(f"Verified {len(data):,} bytes")


if __name__ == "__main__":
    main()

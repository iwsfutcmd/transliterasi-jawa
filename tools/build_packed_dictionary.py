"""Build and verify the experimental portable dictionary from release data."""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from packed_dictionary import Packed, pack

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

WORDS = "SELECT aksara, system, count, rw, spelling FROM words ORDER BY aksara, system"
LATIN = "SELECT key, frequency, rw, total, forms FROM latin ORDER BY key"
READINGS = "SELECT key, counts FROM readings ORDER BY key"
PAIRS = "SELECT first, second FROM pairs ORDER BY first, second"
HYPHENS = "SELECT key, offsets FROM hyphens ORDER BY key"


def latin_rows(db):
    from transliterasi_jawa.normalize import native

    for key, frequency, rw, total, raw in db.execute(LATIN):
        forms = (total, *json.loads(raw)) if raw is not None else None
        # Accent preservation consults native() only for known keys containing e.
        yield key, frequency, rw, forms, bool(forms and "e" in key and native(key))


def decoded(db, query):
    for key, raw in db.execute(query):
        yield key, json.loads(raw)


def build(db, fingerprint):
    source, total = db.execute("SELECT fingerprint, frequency_sum FROM metadata").fetchone()
    if source != fingerprint:
        raise ValueError("rebuild the SQLite dictionary for this checkout")
    data = pack(source, db.execute(WORDS), latin_rows(db), frequency_sum=total,
                readings=decoded(db, READINGS), pairs=db.execute(PAIRS), hyphens=decoded(db, HYPHENS))
    view = Packed(data, source)
    if view.total != total:
        raise ValueError("frequency sum mismatch")
    for key, mask, count, rw, spelling in db.execute(WORDS):
        for system in ("S", "T") if mask == "*" else (mask,):
            if view.word(key, system) != (count, bool(rw), spelling):
                raise ValueError(f"mismatch for {key!r} in {system}")
    for key, count, rw, forms, native in latin_rows(db):
        if view.frequency(key) != (None if count is None else (count, bool(rw))):
            raise ValueError(f"frequency mismatch for {key!r}")
        expected = None
        if forms:
            total, counts, reference = forms
            expected = total, counts, frozenset(reference), native
        actual = view.forms(key)
        if actual != expected or (actual and list(actual[1]) != list(expected[1])):
            raise ValueError(f"spelling mismatch for {key!r}")
    for key, counts in decoded(db, READINGS):
        if list(view.readings(key).items()) != list(counts.items()):
            raise ValueError(f"reading mismatch for {key!r}")
    for first, second in db.execute(PAIRS):
        if not view.hyphenated(first, second):
            raise ValueError("missing hyphenated pair")
    for key, offsets in decoded(db, HYPHENS):
        if view.hyphens(key) != offsets:
            raise ValueError(f"hyphen mismatch for {key!r}")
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

"""Experimental read-only tables for aksara spellings and Latin frequencies.

This module has no SQLite or filesystem dependency. See docs/packed-dictionary.md
for the wire format. Use only data produced by the accompanying builder.
"""

from __future__ import annotations

import re
from struct import Struct
from zlib import crc32

MAGIC = b"JAWADICT"
VERSION = 1
HEADER = Struct("<8sI32sIIII")
OFFSET = Struct("<I")
BOUNDS = Struct("<II")
RECORD = Struct("<BBI")
SYSTEMS = {"S": 1, "T": 2, "*": 3}
AKSARA = re.compile(r"[\ua980-\ua9df\u200c]+")


def aksara_key(key: str) -> bytes | None:
    # The low bytes in this alphabet are unique, including ZWNJ (0x0c).
    if not AKSARA.fullmatch(key):
        return None
    return key.encode("utf-16-le")[::2]


def _table(rows, buckets: int) -> bytes:
    groups = [bytearray() for _ in range(buckets)]
    for key, mask, count, rw, spelling in rows:
        if (not key or len(key) > 255 or len(spelling) > 255
                or not 0 <= count < 1 << 29 or rw not in (0, 1)):
            raise ValueError("unrepresentable dictionary entry")
        flags = (count << 3) | (int(rw) << 2) | mask
        record = RECORD.pack(len(key), len(spelling), flags) + key + spelling
        groups[crc32(key) % buckets].extend(record)
    offset = (buckets + 1) * OFFSET.size
    index = bytearray(OFFSET.pack(offset))
    for group in groups:
        offset += len(group)
        index.extend(OFFSET.pack(offset))
    return bytes(index) + b"".join(groups)


def pack(fingerprint: str, words, latin, *, buckets: int = 1 << 18) -> bytes:
    """Build from sorted physical rows. Shared words are stored once."""
    if not 1 <= buckets <= 1 << 24 or len(bytes.fromhex(fingerprint)) != 32:
        raise ValueError("invalid directory size or fingerprint")
    aksara = _table(((aksara_key(k), SYSTEMS[s], n, rw, w.encode())
                     for k, s, n, rw, w in words), buckets)
    frequencies = _table(((k.encode(), 0, n, rw, b"") for k, n, rw in latin), buckets)
    payload = aksara + frequencies
    return HEADER.pack(MAGIC, VERSION, bytes.fromhex(fingerprint), buckets,
                       len(aksara), len(frequencies), crc32(payload)) + payload


class Packed:
    def __init__(self, data: bytes, fingerprint: str):
        if not isinstance(data, bytes):
            raise TypeError("expected immutable bytes")
        if len(data) < HEADER.size:
            raise ValueError("truncated dictionary")
        magic, version, source, buckets, a, b, checksum = HEADER.unpack_from(data)
        payload = memoryview(data)[HEADER.size:]
        if (magic != MAGIC or version != VERSION or source.hex() != fingerprint
                or not buckets or min(a, b) < (buckets + 1) * OFFSET.size
                or a + b != len(payload) or crc32(payload) != checksum):
            raise ValueError("invalid or stale dictionary")
        self.buckets = buckets
        self.words = payload[:a]
        self.latin = payload[a:]
        for table in (self.words, self.latin):
            if (OFFSET.unpack_from(table)[0] != (buckets + 1) * OFFSET.size
                    or OFFSET.unpack_from(table, buckets * OFFSET.size)[0] != len(table)):
                raise ValueError("invalid directory")

    def _get(self, table: memoryview, key: bytes, mask: int):
        slot = crc32(key) % self.buckets
        at, end = BOUNDS.unpack_from(table, slot * OFFSET.size)
        while at < end:
            size, length, flags = RECORD.unpack_from(table, at)
            at += RECORD.size
            if size == len(key) and (not mask or flags & mask) and table[at:at + size] == key:
                count, rw = flags >> 3, bool(flags & 4)
                if not mask:
                    return count, rw
                at += size
                return count, rw, bytes(table[at:at + length]).decode()
            at += size + length
        return None

    def word(self, key: str, system: str):
        if system not in ("S", "T"):
            raise ValueError("expected S or T")
        encoded = aksara_key(key)
        if encoded is not None:
            return self._get(self.words, encoded, SYSTEMS[system])
        return None

    def frequency(self, key: str):
        return self._get(self.latin, key.encode(), 0)

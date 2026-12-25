"""Experimental read-only tables, built from trusted release data (docs/packed-dictionary.md)."""

from __future__ import annotations

import re
from collections import Counter
from struct import Struct
from zlib import crc32

MAGIC = b"JAWADICT"
VERSION = 2
HEADER = Struct("<8sI32sQ5II")
OFFSET = Struct("<I")
BOUNDS = Struct("<II")
RECORD = Struct("<BHI")
VARIANT = Struct("<BI")
SYSTEMS = {"S": 1, "T": 2, "*": 3}
AKSARA = re.compile(r"[\ua980-\ua9df\u200c]+")


def aksara_key(key: str) -> bytes | None:
    if not AKSARA.fullmatch(key):
        return None
    return key.encode("utf-16-le")[::2]


def _table(rows, buckets: int) -> bytes:
    groups = [bytearray() for _ in range(buckets)]
    for key, flags, value in rows:
        if not key or len(key) > 255 or len(value) > 65535:
            raise ValueError("unrepresentable dictionary entry")
        record = RECORD.pack(len(key), len(value), flags) + key + value
        groups[crc32(key) % buckets].extend(record)
    offset = (buckets + 1) * OFFSET.size
    index = bytearray(OFFSET.pack(offset))
    for group in groups:
        offset += len(group)
        index.extend(OFFSET.pack(offset))
    return bytes(index) + b"".join(groups)


def _flags(count, rw, mask):
    if not 0 <= count < 1 << 29 or rw not in (0, 1):
        raise ValueError("invalid count or reference flag")
    return (count << 3) | (int(rw) << 2) | mask


def _variants(key, counts, rw=()):
    # Empty text denotes the key. Preserve insertion order for equal counts.
    result = bytearray()
    for text, count in counts.items():
        value = b"" if text == key else text.encode()
        if not text or len(value) > 255 or not 0 <= count < 1 << 31:
            raise ValueError("unrepresentable variant")
        result.extend(VARIANT.pack(len(value), (count << 1) | (text in rw)))
        result.extend(value)
    return bytes(result)


def _latin(rows):
    for key, frequency, rw, forms, native in rows:
        flags = _flags(0 if frequency is None else frequency, rw if frequency is not None else 0,
                       int(frequency is not None) | (int(forms is not None) << 1))
        value = b""
        if forms is not None:
            total, counts, reference = forms
            if not 0 <= total < 1 << 31 or not set(reference) <= counts.keys():
                raise ValueError("invalid spelling counts")
            value = OFFSET.pack((total << 1) | native) + _variants(key, counts, reference)
        yield key.encode(), flags, value


def pair_key(first: str, second: str) -> bytes:
    if "\0" in first or "\0" in second:
        raise ValueError("invalid pair")
    return (first + "\0" + second).encode()


def pack(fingerprint: str, words, latin, *, readings=(), pairs=(), hyphens=(),
         frequency_sum=0, buckets: int = 1 << 18) -> bytes:
    """Build from sorted physical rows. Shared words and Latin keys are each stored once."""
    if not 1 <= buckets <= 1 << 24 or len(bytes.fromhex(fingerprint)) != 32:
        raise ValueError("invalid directory size or fingerprint")
    tables = [
        _table(((aksara_key(k), _flags(n, rw, SYSTEMS[s]), w.encode())
                for k, s, n, rw, w in words), buckets),
        _table(_latin(latin), buckets),
        _table(((k.encode(), 0, _variants(k, v)) for k, v in readings), min(buckets, 16384)),
        _table(((pair_key(a, b), 0, b"") for a, b in pairs), min(buckets, 8192)),
        _table(((k.encode(), 0, bytes(v)) for k, v in hyphens), min(buckets, 8192)),
    ]
    payload = b"".join(tables)
    header = HEADER.pack(MAGIC, VERSION, bytes.fromhex(fingerprint), frequency_sum,
                         *map(len, tables), 0)
    return header[:-4] + OFFSET.pack(crc32(payload, crc32(header[:-4]))) + payload


def _decode(key, data):
    counts, rw = {}, set()
    while data:
        length, flags = VARIANT.unpack_from(data)
        text = bytes(data[VARIANT.size:VARIANT.size + length]).decode() if length else key
        counts[text] = flags >> 1
        if flags & 1:
            rw.add(text)
        data = data[VARIANT.size + length:]
    return counts, frozenset(rw)


class Packed:
    def __init__(self, data: bytes, fingerprint: str):
        if not isinstance(data, bytes):
            raise TypeError("expected immutable bytes")
        if len(data) < HEADER.size:
            raise ValueError("truncated dictionary")
        magic, version, source, self.total, *sizes, checksum = HEADER.unpack_from(data)
        payload = memoryview(data)[HEADER.size:]
        if (magic != MAGIC or version != VERSION or source.hex() != fingerprint
                or sum(sizes) != len(payload) or crc32(payload, crc32(data[:HEADER.size - 4])) != checksum):
            raise ValueError("invalid or stale dictionary")
        tables = []
        for size in sizes:
            table, payload = payload[:size], payload[size:]
            first = OFFSET.unpack_from(table)[0] if size >= 8 else 0
            if (first < 8 or first > size or first % 4
                    or OFFSET.unpack_from(table, first - 4)[0] != size):
                raise ValueError("invalid directory")
            tables.append(table)
        self.words, self.latin, self._readings, self._pairs, self._hyphens = tables

    @staticmethod
    def _get(table: memoryview, key: bytes, mask: int = 0):
        buckets = OFFSET.unpack_from(table)[0] // 4 - 1
        slot = crc32(key) % buckets
        at, end = BOUNDS.unpack_from(table, slot * OFFSET.size)
        while at < end:
            size, length, flags = RECORD.unpack_from(table, at)
            at += RECORD.size
            if size == len(key) and (not mask or flags & mask) and table[at:at + size] == key:
                at += size
                return flags, table[at:at + length]
            at += size + length
        return None

    def word(self, key: str, system: str):
        if system not in ("S", "T"):
            raise ValueError("expected S or T")
        encoded = aksara_key(key)
        if encoded and (row := self._get(self.words, encoded, SYSTEMS[system])):
            flags, value = row
            return flags >> 3, bool(flags & 4), bytes(value).decode()
        return None

    def frequency(self, key: str):
        if row := self._get(self.latin, key.encode(), 1):
            return row[0] >> 3, bool(row[0] & 4)
        return None

    def forms(self, key: str):
        if row := self._get(self.latin, key.encode(), 2):
            value = row[1]
            flags = OFFSET.unpack_from(value)[0]
            counts, rw = _decode(key, value[4:])
            return flags >> 1, counts, rw, bool(flags & 1)
        return None

    def readings(self, key: str):
        row = self._get(self._readings, key.encode())
        return Counter(_decode(key, row[1])[0]) if row else Counter()

    def hyphenated(self, first: str, second: str) -> bool:
        return self._get(self._pairs, pair_key(first, second)) is not None

    def hyphens(self, key: str) -> list[int]:
        row = self._get(self._hyphens, key.encode())
        return list(row[1]) if row else []

"""Opt-in native operations under evaluation. The API and data format may change."""

from __future__ import annotations

from os import PathLike


class PackedNormalizer:
    """Normalize Latin text to PUJL with the Rust core and a trusted v2 dictionary.

    Build the dictionary from the same checkout as the package. Reuse the
    instance across documents and threads. Only default spellings are supported.

    By default, the file is copied into memory. Set mmap=True only for an
    immutable local file. Writing to or truncating it while mapped can crash
    the process. Use a new path for updates and keep the original unchanged
    until every instance has been released.
    """

    def __init__(self, path: str | PathLike[str], *, mmap: bool = False):
        from _jawa_icu4x._native import PackedNormalizer as Native

        from .aksara_segment import checksum

        self._normalize = Native(path, bytes.fromhex(checksum()), mmap=mmap)

    def __call__(self, text: str) -> str:
        """Normalize one complete document of Unicode text."""
        return self._normalize(text)


class PackedSegmenter:
    """Segment Latin readings with the default costs and a trusted v2 dictionary.

    Set traditional=True for text read from Traditional aksara. The instance
    can be shared between threads. With mmap=True, keep the dictionary file
    immutable for the entire lifetime of every instance. Writing or truncating
    a mapped file can crash the process.
    """

    def __init__(self, path: str | PathLike[str], *, traditional: bool = False,
                 mmap: bool = False):
        from _jawa_icu4x._native import PackedSegmenter as Native

        from .aksara_segment import checksum
        from .andhahan import defaults_header
        from .lexicon import DATA

        if not isinstance(traditional, bool):
            raise TypeError("traditional must be a bool")
        defaults = None
        if not traditional:
            defaults = (DATA / "jgst_defaults.tsv").read_text(encoding="utf-8")
            if defaults.partition("\n")[0] != defaults_header():
                raise ValueError("JGST defaults do not match the word lists and rules")
        self._segment = Native(path, bytes.fromhex(checksum()), defaults, mmap=mmap)

    def __call__(self, text: str) -> str:
        """Insert well-supported word boundaries in Latin text."""
        return self._segment(text)

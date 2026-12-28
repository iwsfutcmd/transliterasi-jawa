"""Opt-in native operations under evaluation. The API and data format may change."""

from __future__ import annotations

from os import PathLike


class PackedNormalizer:
    """Normalize Latin text to PUJL with the Rust core and a trusted v2 dictionary.

    Build the dictionary from the same checkout as the package. Reuse the
    instance across documents and threads. Only default spellings are supported.
    """

    def __init__(self, path: str | PathLike[str]):
        from _jawa_icu4x._native import PackedNormalizer as Native

        from .aksara_segment import checksum

        self._normalize = Native(path, bytes.fromhex(checksum()))

    def __call__(self, text: str) -> str:
        """Normalize one complete document of Unicode text."""
        return self._normalize(text)

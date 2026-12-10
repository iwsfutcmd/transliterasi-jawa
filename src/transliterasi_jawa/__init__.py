"""Aksara Jawa to Latin, with word spaces from a dictionary."""

from transliterasi_jawa.segment import Segmenter, Settings, segment
from transliterasi_jawa.transforms import to_aksara, to_latin


def transliterate(aksara: str, traditional: bool = False) -> str:
    """Aksara Jawa to PUJL, with word spaces."""
    return segment(to_latin(aksara, traditional))


__all__ = ["Segmenter", "Settings", "segment", "to_aksara", "to_latin", "transliterate"]

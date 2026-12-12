"""Javanese between aksara and Latin: aksara to PUJL with word spaces, and Latin in any spelling
to standard PUJL and to aksara."""

from transliterasi_jawa import annotate, jgst
from transliterasi_jawa.aksara_segment import AksaraSegmenter, breaks, segment_aksara
from transliterasi_jawa.normalize import Normalizer, normalize
from transliterasi_jawa.segment import Segmenter, Settings, segment
from transliterasi_jawa.transforms import to_aksara, to_latin


def transliterate(aksara: str, traditional: bool = False) -> str:
    """Aksara Jawa to PUJL, with word spaces: found in the aksara (`aksara_segment.py`), marked
    there with U+200B, and read as Latin."""
    return segment_aksara(aksara, traditional)


def transliterate_jgst(aksara: str, traditional: bool = False) -> str:
    """Aksara Jawa to JGST, letter for letter, with word spaces."""
    return jgst.transliterate(aksara, traditional)


def latin_to_aksara(latin: str, traditional: bool = False) -> str:
    """Javanese in any Latin spelling to aksara Jawa: normalized to PUJL, given the marks aksara
    texts use (murda, mahaprana, swara: `annotate.py`), then transformed."""
    return annotate.to_aksara(normalize(latin), traditional)


__all__ = ["AksaraSegmenter", "Normalizer", "Segmenter", "Settings", "breaks", "latin_to_aksara",
           "normalize", "segment", "segment_aksara",
           "to_aksara", "to_latin", "transliterate", "transliterate_jgst"]

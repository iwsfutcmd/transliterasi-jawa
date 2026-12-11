"""Javanese between aksara and Latin: aksara to PUJL with word spaces, and Latin in any spelling
to standard PUJL and to aksara."""

from transliterasi_jawa import annotate, jgst
from transliterasi_jawa.normalize import Normalizer, normalize
from transliterasi_jawa.segment import Segmenter, Settings, segment
from transliterasi_jawa.transforms import to_aksara, to_latin


def transliterate(aksara: str, traditional: bool = False) -> str:
    """Aksara Jawa to PUJL, with word spaces."""
    return segment(to_latin(aksara, traditional), traditional=traditional)


def transliterate_jgst(aksara: str, traditional: bool = False) -> str:
    """Aksara Jawa to JGST, letter for letter, with word spaces."""
    return jgst.transliterate(aksara, traditional)


def latin_to_aksara(latin: str, traditional: bool = False) -> str:
    """Javanese in any Latin spelling to aksara Jawa: normalized to PUJL, given the marks aksara
    texts use (murda, mahaprana, swara: `annotate.py`), then transformed."""
    return annotate.to_aksara(normalize(latin), traditional)


__all__ = ["Normalizer", "Segmenter", "Settings", "latin_to_aksara", "normalize", "segment",
           "to_aksara", "to_latin", "transliterate", "transliterate_jgst"]

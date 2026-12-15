"""Javanese between aksara and Latin: aksara to PUJL with word spaces, and Latin in any spelling
to standard PUJL and to aksara."""

import re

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


def latin_to_aksara(latin: str, traditional: bool = False, paragraphs: bool = False) -> str:
    """Javanese in any Latin spelling to aksara Jawa: normalized to PUJL, given the marks aksara
    texts use (murda, mahaprana, swara: `annotate.py`), then transformed. `paragraphs`: the text
    is running text, each line a paragraph, which starts with pada adeg-adeg ꧋ (KAJ p. 29); off
    for words and phrases, which are not paragraphs."""
    out = annotate.to_aksara(normalize(latin), traditional)
    return adeg(out) if paragraphs else out


def adeg(aksara: str) -> str:
    """Pada adeg-adeg (U+A9CB) before each line that has text (KAJ p. 29)."""
    return re.sub(r"(?m)^([^\S\n]*)(?=[^\s\ua9cb])", "\\1\ua9cb", aksara)


__all__ = ["AksaraSegmenter", "Normalizer", "Segmenter", "Settings", "adeg", "breaks", "latin_to_aksara",
           "normalize", "segment", "segment_aksara",
           "to_aksara", "to_latin", "transliterate", "transliterate_jgst"]

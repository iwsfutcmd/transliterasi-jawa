"""Javanese between aksara and Latin: aksara to PUJL with word spaces, and Latin in any spelling
to standard PUJL and to aksara."""

import re
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from functools import partial
from typing import Literal

from transliterasi_jawa import annotate, jgst
from transliterasi_jawa._stream import lines
from transliterasi_jawa.aksara_segment import AksaraSegmenter, breaks, segment_aksara
from transliterasi_jawa.normalize import Normalizer, normalize
from transliterasi_jawa.segment import Segmenter, Settings, segment
from transliterasi_jawa.transforms import to_aksara, to_latin


_Target = Literal["latin", "aksara", "jgst"]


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
    return _write_pujl(normalize(latin), traditional, paragraphs)


def _write_pujl(pujl: str, traditional: bool, paragraphs: bool) -> str:
    out = annotate.to_aksara(pujl, traditional)
    return adeg(out) if paragraphs else out


def adeg(aksara: str) -> str:
    """Pada adeg-adeg (U+A9CB) before each line that has text (KAJ p. 29)."""
    return re.sub(r"(?m)^([^\S\n]*)(?=[^\s\ua9cb])", "\\1\ua9cb", aksara)


@dataclass(frozen=True, slots=True, kw_only=True)
class Transliterator:
    """Reuse the same spelling and conversion options across calls.

    Normalization applies to Latin input. Disabling it assumes standard PUJL
    and still applies the usual aksara spelling conventions. Segmentation
    applies to both reading methods. Disable it to use the raw readers.
    """

    orthography: Literal["simplified", "traditional"] = "simplified"
    normalize: bool = True
    segment: bool = True

    def __post_init__(self) -> None:
        if self.orthography not in ("simplified", "traditional"):
            raise ValueError("orthography must be 'simplified' or 'traditional'")
        if not isinstance(self.normalize, bool) or not isinstance(self.segment, bool):
            raise TypeError("normalize and segment must be booleans")

    @property
    def _traditional(self) -> bool:
        return self.orthography == "traditional"

    def to_aksara(self, text: str, *, paragraphs: bool = False) -> str:
        """Write Latin text in aksara, optionally marking each line as a paragraph."""
        pujl = normalize(text) if self.normalize else text
        return _write_pujl(pujl, self._traditional, paragraphs)

    def to_latin(self, text: str) -> str:
        """Read aksara as Latin (PUJL)."""
        read = transliterate if self.segment else to_latin
        return read(text, self._traditional)

    def to_jgst(self, text: str) -> str:
        """Read aksara letter by letter in JGST."""
        read = transliterate_jgst if self.segment else jgst.to_jgst
        return read(text, self._traditional)

    def _converter(self, target: _Target, paragraphs: bool) -> Callable[[str], str]:
        if target == "aksara":
            return partial(self.to_aksara, paragraphs=paragraphs)
        if paragraphs:
            raise ValueError("paragraphs=True requires target='aksara'")
        if target == "latin":
            return self.to_latin
        if target == "jgst":
            return self.to_jgst
        raise ValueError("target must be 'latin', 'aksara' or 'jgst'")

    def batch(self, texts: Iterable[str], *, target: _Target = "latin",
              paragraphs: bool = False) -> Iterator[str]:
        """Convert independent records lazily, yielding one result per input."""
        if isinstance(texts, (str, bytes)):
            raise TypeError("batch expects an iterable of separate strings")
        convert = self._converter(target, paragraphs)
        for text in texts:
            if not isinstance(text, str):
                raise TypeError("batch expects str records")
            yield convert(text)

    def stream(self, chunks: Iterable[str], *, target: _Target = "latin",
               paragraphs: bool = False, max_line_chars: int | None = None) -> Iterator[str]:
        """Convert arbitrary text chunks one logical line at a time.

        Retain CR, LF and CRLF exactly. Each line has its own spelling context.
        An optional limit counts input code points excluding the terminator.
        """
        convert = self._converter(target, paragraphs)
        for text, ending in lines(chunks, max_line_chars):
            yield convert(text) + ending


__all__ = ["AksaraSegmenter", "Normalizer", "Segmenter", "Settings", "Transliterator",
           "adeg", "breaks", "latin_to_aksara",
           "normalize", "segment", "segment_aksara",
           "to_aksara", "to_latin", "transliterate", "transliterate_jgst"]

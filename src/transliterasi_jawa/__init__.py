"""Javanese between aksara and Latin: aksara to PUJL with word spaces, and Latin in any spelling
to standard PUJL and to aksara."""

import re
import unicodedata
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from functools import partial
from types import MappingProxyType
from typing import Literal

from transliterasi_jawa import annotate, jgst
from transliterasi_jawa._analysis import Analysis, Span, align as _align, analyze as _analyze
from transliterasi_jawa._stream import lines
from transliterasi_jawa._versions import version_info
from transliterasi_jawa.aksara_segment import (
    AKSARA, AksaraSegmenter, breaks, default_aksara_segmenter, segment_aksara,
)
from transliterasi_jawa.normalize import WORD, Normalizer, clean as _clean, default_normalizer, normalize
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


def _snapshot(entries: Mapping[str, str], name: str) -> Mapping[str, str]:
    """Copy both sides into NFC and reject ambiguous or unreachable entries."""
    if not isinstance(entries, Mapping):
        raise TypeError(f"{name} must be a mapping")
    pattern = WORD if name == "spellings" else AKSARA
    result = {}
    for key, value in entries.items():
        if not isinstance(key, str) or not isinstance(value, str):
            raise TypeError(f"{name} keys and values must be strings")
        key, value = unicodedata.normalize("NFC", key), unicodedata.normalize("NFC", value)
        if not pattern.fullmatch(key) or not re.fullmatch("[a-zA-ZéèÉÈ]+(?:['-][a-zA-ZéèÉÈ]+)*", value):
            raise ValueError(f"invalid {name} entry {key!r} -> {value!r}")
        if key in result and result[key] != value:
            raise ValueError(f"conflicting {name} entries for {key!r}")
        result[key] = value
    return MappingProxyType(result)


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
    spellings: Mapping[str, str] | None = field(default=None, hash=False, repr=False)
    readings: Mapping[str, str] | None = field(default=None, hash=False, repr=False)

    def __post_init__(self) -> None:
        if self.orthography not in ("simplified", "traditional"):
            raise ValueError("orthography must be 'simplified' or 'traditional'")
        if not isinstance(self.normalize, bool) or not isinstance(self.segment, bool):
            raise TypeError("normalize and segment must be booleans")
        if self.spellings is not None:
            object.__setattr__(self, "spellings", _snapshot(self.spellings, "spellings"))
        if self.readings is not None:
            object.__setattr__(self, "readings", _snapshot(self.readings, "readings"))

    @property
    def _traditional(self) -> bool:
        return self.orthography == "traditional"

    def normalize_latin(self, text: str) -> str:
        """Return the PUJL input to the writer, unchanged when normalization is off."""
        if not self.normalize:
            return text
        return default_normalizer()._normalize(text, self.spellings)

    def analyze_latin(self, text: str) -> Analysis:
        """Explain normalization, with word ranges in the original Latin input."""
        if not self.normalize:
            return _analyze(text, text, text, [])
        cleaned = _clean(text)
        spans, pieces = [], []
        last = offset = 0
        for start, end, change in default_normalizer()._decisions(cleaned, self.spellings):
            pieces.extend((cleaned[last:start], change.normal))
            offset += start - last
            stop = offset + len(change.normal)
            spans.append(Span(start, end, offset, stop, change.why or "unchanged"))
            last, offset = end, stop
        pieces.append(cleaned[last:])
        return _analyze(text, cleaned, "".join(pieces), spans, strip_soft=True)

    def to_aksara(self, text: str, *, paragraphs: bool = False) -> str:
        """Write Latin text in aksara, optionally marking each line as a paragraph."""
        return _write_pujl(self.normalize_latin(text), self._traditional, paragraphs)

    def analyze_writing(self, text: str, *, paragraphs: bool = False) -> Analysis:
        """Map original Latin words through normalization to the final aksara."""
        latin = self.analyze_latin(text)
        result = _write_pujl(latin.text, self._traditional, paragraphs)

        def words():
            if not self.normalize:
                for match in WORD.finditer(text):
                    yield (*match.span(), annotate.to_aksara(match[0], self._traditional), "writing")
                return
            for span in latin.spans:
                word = latin.text[span.output_start:span.output_end]
                if WORD.search(word):
                    reason = span.reason if span.reason in ("override", "letters", "accents") else "writing"
                    yield (span.source_start, span.source_end,
                           annotate.to_aksara(word, self._traditional), reason)

        return _align(text, result, words(), paragraphs=paragraphs)

    def to_latin(self, text: str) -> str:
        """Read aksara as Latin (PUJL)."""
        if not self.segment:
            return to_latin(text, self._traditional)
        reader = default_aksara_segmenter(self._traditional)
        return reader._convert(unicodedata.normalize("NFC", text), self.readings)

    def analyze_aksara(self, text: str) -> Analysis:
        """Explain the PUJL reading, with word ranges in the original aksara input."""
        if not self.segment:
            return _analyze(text, text, self.to_latin(text), [])
        cleaned = unicodedata.normalize("NFC", text)
        spans = []
        reader = default_aksara_segmenter(self._traditional)
        result = reader._convert(cleaned, self.readings, spans)
        return _analyze(text, cleaned, result, spans)

    def to_jgst(self, text: str) -> str:
        """Read aksara letter by letter in JGST."""
        read = transliterate_jgst if self.segment else jgst.to_jgst
        return read(text, self._traditional)

    def analyze_jgst(self, text: str) -> Analysis:
        """Map aksara to JGST, preserving its literal spelling and projected spaces."""
        result = self.to_jgst(text)

        def words():
            reader = default_aksara_segmenter(self._traditional) if self.segment else None
            for match in AKSARA.finditer(text):
                start = match.start()
                parts = reader.split(match[0]) if reader else [(match[0], None)]
                for word, _ in parts:
                    end = start + len(word)
                    yield start, end, jgst.to_jgst(word, self._traditional), "jgst"
                    start = end

        return _align(text, result, words())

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


__all__ = ["AksaraSegmenter", "Analysis", "Normalizer", "Segmenter", "Settings", "Span", "Transliterator",
           "adeg", "breaks", "latin_to_aksara",
           "normalize", "segment", "segment_aksara",
           "to_aksara", "to_latin", "transliterate", "transliterate_jgst", "version_info"]

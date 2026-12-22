"""Word-level decisions and their positions in the caller's original strings."""

import unicodedata
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class Span:
    """Half-open ranges. An insertion has an empty source range."""

    source_start: int
    source_end: int
    output_start: int
    output_end: int
    reason: str


@dataclass(frozen=True, slots=True)
class Analysis:
    """A conversion and its ordered spans, indexed like Python strings."""

    source: str
    text: str
    spans: tuple[Span, ...]

    def ranges(self, unit: Literal["codepoint", "utf-8", "utf-16"] = "codepoint") -> tuple[Span, ...]:
        """Return the same spans in code points, UTF-8 bytes or UTF-16 code units."""
        if unit == "codepoint":
            return self.spans
        if unit not in ("utf-8", "utf-16"):
            raise ValueError("unit must be 'codepoint', 'utf-8' or 'utf-16'")
        encoding, size = ("utf-8", 1) if unit == "utf-8" else ("utf-16-le", 2)
        source = output = 0
        converted = []
        for span in self.spans:
            before = self.source[span.source_start:span.source_end]
            after = self.text[span.output_start:span.output_end]
            end = source + len(before.encode(encoding)) // size
            stop = output + len(after.encode(encoding)) // size
            converted.append(Span(source, end, output, stop, span.reason))
            source, output = end, stop
        return tuple(converted)


def _boundaries(source: str, cleaned: str, strip_soft: bool) -> tuple[list[int], list[int]]:
    """Map cleaned boundaries back through NFC and optional soft hyphen deletion.

    Count decomposed code points on both sides so a composed letter owns its
    original marks. At a deletion a preceding word ends before the soft hyphen
    and a following word starts after it. Interior deletions stay in the word.
    """
    starts, ends = [], [0]
    pos = consumed = wanted = 0
    for char in cleaned:
        while strip_soft and pos < len(source) and source[pos] == "\u00ad":
            pos += 1
        starts.append(pos)
        wanted += len(unicodedata.normalize("NFD", char))
        while consumed < wanted:
            original = source[pos]
            pos += 1
            if not strip_soft or original != "\u00ad":
                consumed += len(unicodedata.normalize("NFD", original))
        ends.append(pos)
    starts.append(len(source))
    return starts, ends


def analyze(source: str, cleaned: str, text: str, words: list[Span], *,
            strip_soft: bool = False) -> Analysis:
    """Fill the gaps between traced words, including insertions and deletions."""
    spans = []
    start = offset = 0
    remap = source != cleaned
    if remap:
        starts, ends = _boundaries(source, cleaned, strip_soft)

    def gap(end: int, stop: int) -> None:
        if (start, offset) == (end, stop):
            return
        before, after = source[start:end], text[offset:stop]
        if before == after:
            reason = "unchanged"
        elif (not before and after in (" ", "-")) or (before == " " and after == "-"):
            reason = "boundary"
        elif strip_soft or unicodedata.normalize("NFC", before) == after:
            reason = "unicode"
        else:
            reason = "transform"
        spans.append(Span(start, end, offset, stop, reason))

    for word in words:
        a, b = word.source_start, word.source_end
        reason = word.reason
        if remap:
            a, b = starts[a], ends[b]
            if reason == "unchanged" and source[a:b] != cleaned[word.source_start:word.source_end]:
                reason = "unicode"
        gap(a, word.output_start)
        spans.append(Span(a, b, word.output_start, word.output_end, reason))
        start, offset = b, word.output_end
    gap(len(source), len(text))
    return Analysis(source, text, tuple(spans))

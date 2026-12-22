"""Word-level decisions and their positions in the caller's original strings."""

import unicodedata
from collections.abc import Iterable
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
        elif ((not before and after in (" ", "-")) or (before == " " and after == "-")
              or (not after and (before.isspace() or before == "-"))):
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


def _separator(before: str, after: str) -> bool:
    """Allow punctuation changes, spacing, or unchanged mixed-script text."""
    if unicodedata.normalize("NFC", before) == after:
        return True
    return not any(unicodedata.category(c)[0] in "LM" for c in before + after)


def _jgst_match(text: str, offset: int, stop: int, fragment: str) -> tuple[int, int]:
    """Projecting PUJL boundaries can add spaces or hyphens inside one raw reading."""
    start = text.find(fragment[0], offset, stop)
    if start < 0:
        return -1, -1
    at = start
    for char in fragment:
        while at < stop and text[at] != char and text[at] in " -":
            at += 1
        if at == stop or text[at] != char:
            return -1, -1
        at += 1
    return start, at


def align(source: str, text: str, words: Iterable[tuple[int, int, str, str]], *,
          paragraphs: bool = False) -> Analysis:
    """Verify independently converted words against the actual whole-text output.

    Reject a line's proposed alignment if a contextual rule changed a word.
    Never search past unaccounted letters to find a later copy of a word.
    """
    if source.count("\n") != text.count("\n"):
        return analyze(source, source, text, [])
    stream = iter(words)
    word = next(stream, None)
    spans = []
    a = b = 0
    for original, output in zip(source.split("\n"), text.split("\n")):
        end, stop = a + len(original), b + len(output)
        cursor, offset = a, b
        candidates = []
        valid = True
        while word and word[0] < end:
            start, finish, fragment, reason = word
            word = next(stream, None)
            if not valid:
                continue
            if reason == "jgst" and fragment:
                at, next_offset = _jgst_match(text, offset, stop, fragment)
                # A swara following a word may acquire a marker in context.
                if (at > offset and text[at - 1] == "\u02c6" and source[start] in "ꦄꦅꦆꦇꦈꦌꦍꦎ"
                        and not source[cursor:start].endswith("\u02c6")):
                    at -= 1
            else:
                at = text.find(fragment, offset, stop) if fragment else -1
                next_offset = at + len(fragment)
            if at < 0 or not _separator(source[cursor:start], text[offset:at]):
                valid = False
                continue
            offset = next_offset
            candidates.append(Span(start, finish, at, offset, reason))
            cursor = finish
        if valid and _separator(source[cursor:end], text[offset:stop]):
            # Capture added paragraph marks and removed spaces as separate edits.
            if paragraphs:
                indent = len(output) - len(output.lstrip())
                if (output[indent:].startswith("꧋") and original[:indent] == output[:indent]
                        and not original[indent:].startswith("꧋")):
                    spans.append(Span(a + indent, a + indent, b + indent, b + indent + 1, "paragraph"))
            spans.extend(candidates)
        elif original or output:
            spans.append(Span(a, end, b, stop, "transform"))
        a, b = end + 1, stop + 1
    return analyze(source, source, text, spans)

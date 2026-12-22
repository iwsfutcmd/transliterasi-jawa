"""Frame text chunks into independent records without changing line endings."""

import re
from collections.abc import Iterable, Iterator

_END = re.compile(r"\r\n?|\n")


def lines(chunks: Iterable[str], limit: int | None) -> Iterator[tuple[str, str]]:
    """Yield (content, terminator), retaining only the current incomplete line."""
    if limit is not None and (type(limit) is not int or limit < 1):
        raise ValueError("max_line_chars must be a positive integer or None")
    pieces = []
    size = 0
    pending_cr = False
    for chunk in chunks:
        if not isinstance(chunk, str):
            raise TypeError("stream expects decoded str chunks")
        if not chunk:
            continue
        start = 0
        if pending_cr:
            start = 1 if chunk.startswith("\n") else 0
            yield "".join(pieces), "\r\n" if start else "\r"
            pieces.clear()
            size = 0
            pending_cr = False
        for match in _END.finditer(chunk, start):
            if limit is not None and size + match.start() - start > limit:
                raise ValueError(f"line exceeds max_line_chars={limit}")
            pieces.append(chunk[start:match.start()])
            start = match.end()
            if start == len(chunk) and match[0] == "\r":
                # The next nonempty chunk may begin with the matching LF.
                pending_cr = True
                break
            yield "".join(pieces), match[0]
            pieces.clear()
            size = 0
        if start < len(chunk):
            size += len(chunk) - start
            if limit is not None and size > limit:
                raise ValueError(f"line exceeds max_line_chars={limit}")
            pieces.append(chunk[start:])
    if pending_cr or pieces:
        yield "".join(pieces), "\r" if pending_cr else ""

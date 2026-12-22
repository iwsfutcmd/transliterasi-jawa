"""Chunk boundaries must never change the conversion of a logical line."""

from itertools import product

import pytest

from transliterasi_jawa import Transliterator
from transliterasi_jawa._stream import lines


@pytest.mark.parametrize("target", ["latin", "jgst", "aksara"])
@pytest.mark.parametrize("orthography", ["simplified", "traditional"])
def test_every_split(target, orthography):
    engine = Transliterator(orthography=orthography)
    writing = target == "aksara"
    records = ["dhe\u0300we\u0300ke\u0301", "", "opo", "Djawa"] if writing else [
        "ꦲꦶꦏꦶꦲꦤ", "", "ꦠꦸꦭꦶꦱ꧀ꦱꦤ꧀", "ꦧꦥꦏ꧀\u200cꦲꦶꦧꦸ",
    ]
    endings = ["\r\n", "\r", "\n", ""]
    convert = getattr(engine, "to_" + target)
    expected = [convert(t, paragraphs=True) if writing else convert(t) for t in records]
    assert list(engine.batch(iter(records), target=target, paragraphs=writing)) == expected
    document = "".join(a + b for a, b in zip(records, endings))
    output = [a + b for a, b in zip(expected, endings)]
    for i in range(len(document) + 1):
        chunks = (document[:i], "", document[i:])
        assert list(engine.stream(chunks, target=target, paragraphs=writing)) == output


def test_all_short_line_endings():
    for chars in product("a\r\n", repeat=5):
        text = "".join(chars)
        assert [t + end for t, end in lines(chars, None)] == text.splitlines(keepends=True)


def test_laziness():
    def chunks():
        yield "ꦲꦏꦸ\n"
        raise AssertionError("read ahead")
    engine = Transliterator()
    assert next(engine.stream(chunks())) == "aku\n"
    assert next(engine.batch(chunks())) == engine.to_latin("ꦲꦏꦸ\n")
    assert list(engine.stream(["", ""])) == []
    assert list(engine.batch(["", ""])) == ["", ""]


def test_limit_counts_codepoints_per_line():
    assert list(lines(["😀", "\r", "\n", "ꦲ"], 1)) == [("😀", "\r\n"), ("ꦲ", "")]
    for chunks in (["ab\n"], ["a", "b"], ["\na", "b\r"]):
        with pytest.raises(ValueError, match="max_line_chars"):
            list(Transliterator().stream(chunks, max_line_chars=1))
    for limit in (0, -1, 1.2, True):
        with pytest.raises(ValueError, match="max_line_chars"):
            list(Transliterator().stream([], max_line_chars=limit))


def test_invalid_inputs():
    engine = Transliterator()
    for method in (engine.batch, engine.stream):
        with pytest.raises(ValueError, match="target"):
            list(method([], target="unknown"))
        with pytest.raises(ValueError, match="paragraphs"):
            list(method([], paragraphs=True))
        with pytest.raises(TypeError, match="str"):
            list(method([b"bytes"]))
    with pytest.raises(TypeError):
        list(engine.batch("text"))

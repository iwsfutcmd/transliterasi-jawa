"""The segmenter on cases written by hand; tools/evaluate.py measures it on whole texts."""

import sys
from pathlib import Path

import pytest

from transliterasi_jawa import segment, to_aksara, transliterate

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from evaluate import skeleton  # noqa: E402


@pytest.mark.parametrize("text, expected", [
    # Spaces between known words, and the ha of a word that starts with a vowel dropped
    ("manganhati", "mangan ati"),
    ("ikihana", "iki ana"),
    ("akuharepmangansega", "aku arep mangan sega"),
    ("wonghapik", "wong apik"),
    ("sabenhésuk", "saben ésuk"),
    ("sekolahkuhanahing", "sekolahku ana ing"),
    # A ha between vowels that the aksara write and PUJL does not
    ("mahos", "maos"),
    # A word is left whole, known or not: no space unless it is well defended
    ("subhan", "subhan"),
    ("saiki", "saiki"),
    ("kabupatèn", "kabupatèn"),
    ("sekolahku", "sekolahku"),
    ("pakharjo", "pakharjo"),
    # Reduplication takes a hyphen
    ("anak anak", "anak-anak"),
    ("bukubuku", "buku-buku"),
    ("tahuntahun", "taun-taun"),
    ("bola bali", "bola-bali"),
    # but two words that are only written so sometimes do not
    ("jawa tengah", "jawa tengah"),
    # Punctuation and spaces already there are kept
    ("manganhati, ikihana.", "mangan ati, iki ana."),
])
def test_segment(text, expected):
    assert segment(text) == expected


@pytest.mark.parametrize("traditional", [False, True])
def test_aksara(traditional):
    aksara = to_aksara("aku arep mangan sega", traditional)
    assert transliterate(aksara, traditional) == "aku arep mangan sega"


@pytest.mark.parametrize("traditional", [False, True])
def test_few_false_spaces(traditional):
    """On the review's sentences, under 1% of the spaces fall inside a word."""
    path = Path(__file__).resolve().parents[1] / "data/eval/review.txt"
    boundaries = false = 0
    for sentence in path.read_text().splitlines():
        gold, want = skeleton(sentence)
        out, got = skeleton(transliterate(to_aksara(sentence, traditional), traditional))
        if gold == out:
            boundaries += len(want)
            false += len(got - want)
    assert boundaries > 400
    assert false < 0.01 * boundaries

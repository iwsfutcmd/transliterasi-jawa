"""é or è for taling, after segmentation; tools/evaluate.py measures it on whole texts."""

import pytest

from transliterasi_jawa import taling, to_aksara, transliterate


@pytest.mark.parametrize("word, expected", [
    # a known word takes the accents of its standard spelling
    ("kabupatén", "kabupatèn"),
    ("Kabupatén", "Kabupatèn"),
    # an unknown word made of a known root and affixes takes the root's (dèkèk)
    ("dipundékék", "dipundèkèk"),
    # words without taling, or unknown, are left as they are
    ("sekolah", "sekolah"),
    ("Bétésda", "Bétésda"),
])
def test_respell(word, expected):
    assert taling.respell(word) == expected


def test_root_final_e_before_ni_and_kake():
    # duwé → duwèni, sepélé → disepèlèkaké
    assert taling.derive("duwéni", "duwe", 0, 0, "ni") == "duwèni"
    assert taling.derive("disepélékaké", "sepele", 2, 0, "kaké") == "disepèlèkaké"
    # but not before -né
    assert taling.derive("duwéné", "duwe", 0, 0, "né") == "duwéné"


@pytest.mark.parametrize("traditional", [False, True])
def test_transliterate(traditional):
    for text in ("kabupatèn banyumas.", "dhèwèké arep lunga"):
        assert transliterate(to_aksara(text, traditional), traditional) == text

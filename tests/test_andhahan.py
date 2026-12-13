"""Where a suffix meets its root in Simplified aksara (KAJ pp. 39-51)."""

import pytest

from transliterasi_jawa import andhahan, latin_to_aksara


@pytest.mark.parametrize("word, expected", [
    # a root's last consonant twice before a vowel-initial suffix
    ("tulisan", "tulissan"),
    ("omahé", "omahhé"),
    ("Tulisan", "Tulissan"),
    # and the n of -an before another suffix
    ("gambarané", "gambarranné"),
    # -a after a vowel: ha after a, and after a syllable that already has the glide
    ("bisaa", "bisaha"),
    ("priyayia", "priyayiha"),
    # -i after a vowel, with a prefix
    ("nglakoni", "nglakonni"),
    # -ana is one suffix: the root's consonant twice, not the n too (KAJ pp. 67-69),
    # also where the root with -an is a word of its own (golèkan); after a vowel, -nnana
    ("resikana", "resikkana"),
    ("golèkana", "golèkkana"),
    ("ndandanana", "ndandannana"),
    ("tambanana", "tambannana"),
    ("nyaponana", "nyaponnana"),
    # after the infixes -in- and -um- (KAJ p. 69)
    ("rinembugana", "rinembuggana"),
    ("sinamakan", "sinamakkan"),
    # pi- keeps a root's ha
    ("piala", "pihala"),
    # the aksara texts, where the rules find no root (dhèwèk-é)
    ("dhèwèké", "dhèwèkké"),
    # left as they are: -né after a vowel (KAJ p. 45), words of their own, geminates,
    # capitalized words (names) the texts do not double, the texts' old spellings
    ("regané", "regané"),
    ("biasané", "biasané"),
    ("antara", "antara"),
    ("sarana", "sarana"),
    ("Allah", "Allah"),
    ("Bangkalan", "Bangkalan"),
    ("tana", "tana"),
])
def test_respell(word, expected):
    assert andhahan.respell(word) == expected


def test_simplified_only():
    assert "ꦱ꧀ꦱ" in latin_to_aksara("tulisan")  # ꦱ꧀ꦱ
    assert "ꦱ꧀ꦱ" not in latin_to_aksara("tulisan", traditional=True)

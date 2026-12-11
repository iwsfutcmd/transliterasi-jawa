"""JGST, letter for letter, with the segmenter's word spaces carried over (jgst.py)."""

import pytest

from transliterasi_jawa import transliterate_jgst
from transliterasi_jawa.transforms import to_aksara


@pytest.mark.parametrize("pujl, simplified, traditional", [
    # a word that starts with a vowel keeps its ha, and the space goes before it
    ("aku arep mangan sega", "haku haṛp maṅan sěga", "haku haṛp maṅan sěga"),
    # after a wignyan, not before it
    ("sekolah nganggo", "sěkolaḥ ṅaŋgo", "sěkolaḥ ṅaṅgo"),
    # the a the aksara write before a nasal and a consonant goes with its word
    ("dianggep nggawé", "diyaŋgěp haŋgawé", "diyaṅgěp haṅgawé"),
    # the letters stay as the aksara write them: a glide, a consonant twice at a suffix
    ("Indonésia", "hindonésiya", "hindonésiya"),
    # reduplication takes a hyphen, also where the transform wrote a space
    ("bocah-bocah padha", "bocaḥ-bocaḥ paḍa", "bocaḥ-bocaḥ paḍa"),
    # a pangkon read as a comma keeps its place, with a space after it; one inside a word, none
    ("matur nuwun sanget, pak.", "matuṙ nuwun saṅět/ pak.", "matuṙ nuwun saṅět/ pak."),
    # a swara: the space goes before its mark
    ("mas Agus", "mas ˆagus", "mas ˆagus"),
])
def test_jgst(pujl, simplified, traditional):
    assert transliterate_jgst(to_aksara(pujl)) == simplified
    assert transliterate_jgst(to_aksara(pujl, True), True) == traditional

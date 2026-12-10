"""The checks that keep nonstandard spellings out of the counts (tools/orthography.py)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from orthography import Profile  # noqa: E402


def verdict(text: str, strict: bool = False):
    return Profile.of(text).verdict(strict=strict)


def test_standard():
    assert verdict("Aku ora ngerti apa sing kudu daklakoni, dheweke wis lunga.") is None
    assert verdict("Aku ora ngerti apa sing kudu daklakoni.", strict=True) is None


def test_final_o():
    assert verdict("Aku ora ngerti opo sing kudu daklakoni, dheweke wis lungo.") == "final -o"
    # In a sentence one word is enough; in an article it may be a name (the village of Soko).
    assert verdict("Aku ora ngerti opo sing kudu daklakoni.", strict=True) == "final -o"
    assert verdict("Soko iku désa ing kacamatan Dhukuhseti.") is None


def test_ngono_is_standard():
    # ngono "like that" is its own word, beside ngene and ngana, not ngana written with -o.
    assert verdict("Yen ngono aku ora sida lunga.") is None


def test_old_spelling():
    assert verdict("Ing tahoen iku wong Djawa padha teka mrene, ikoe kabeh.") == "old spelling"
    assert verdict("Ing tahoen iku wong Djawa padha teka.", strict=True) == "old spelling"
    # Names keep the old spelling: Soekarno is no sign of it.
    assert verdict("Soekarno iku presiden kapisan ing Indonésia.") is None


def test_language():
    assert verdict("Rumah ini dijual dengan harga yang murah.", strict=True) == "indonesian"
    assert verdict("Rumah ini dijual dengan harga yang murah.") == "indonesian"
    assert verdict("The history of the Javanese script.") == "english"
    # Krama is Javanese too.
    assert verdict("Mumbai inggih punika kitha ingkang ageng.", strict=True) is None
    # A web sentence needs Javanese function words to count.
    assert verdict("Dijual rumah mewah siap huni.", strict=True) == "no javanese"

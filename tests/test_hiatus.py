"""A vowel after a: ha in Javanese words, swara or dirga mure in loans and names (KAJ pp. 73-74)."""

import pytest

from transliterasi_jawa import hiatus, latin_to_aksara, transliterate


@pytest.mark.parametrize("word, expected", [
    # loans: swara, and dirga mure for ai and au as a diphthong
    ("maaf", "maˆaf"),
    ("bait", "baˆit"),
    ("santai", "santꜽ"),
    ("taulan", "tꜷlan"),
    ("trailer", "trꜽler"),
    # Javanese words keep ha: Robson & Wibisono's, and the words the texts write with it
    ("mau", "mau"),
    ("saiki", "saiki"),
    ("yaiku", "yaiku"),
    ("baé", "baé"),
    # where a prefix meets its root: ha, written out where Simplified would give swara
    ("kaanggep", "kahanggep"),
    ("bisaa", "bisaha"),
    # names as the texts write them: with swara, or with ha in both systems
    ("Paulus", "Paˆulus"),
    ("Israél", "Israél"),
    # ai and au starting a word: the dirga swara, unless a list knows the word (KAJ p. 7)
    ("audio", "ꜷdio"),
    ("aurat", "ꜷrat"),
    ("aib", "aib"),
])
def test_respell(word, expected):
    assert hiatus.respell(word) == expected


@pytest.mark.parametrize("latin, aksara", [
    ("maaf", "ꦩꦄꦥ꦳꧀"),
    ("bait", "ꦧꦆꦠ꧀"),
    ("santai", "ꦱꦤ꧀ꦠꦻ"),
    ("taulan", "ꦠꦻꦴꦭꦤ꧀"),
    ("mau", "ꦩꦲꦸ"),
    ("tutup aurat", "ꦠꦸꦠꦸꦥ꧀ꦎꦴꦫꦠ꧀"),
    ("aula", "ꦎꦴꦭ"),
    ("aakara", "ꦄꦴꦏꦫ"),
    ("iiswara", "ꦇꦱ꧀ꦮꦫ"),
    # -a after a glide: ha in both systems (KAJ p. 105), the glide elsewhere
    ("tawua", "ꦠꦮꦸꦲ"),
    ("nyuwowoa", "ꦚꦸꦮꦺꦴꦮꦺꦴꦲ"),
    ("mlebua", "ꦩ꧀ꦭꦼꦧꦸꦮ"),
])
@pytest.mark.parametrize("traditional", [False, True])
def test_aksara(latin, aksara, traditional):
    assert latin_to_aksara(latin, traditional) == aksara


@pytest.mark.parametrize("latin", ["bait iku apik", "mau aku weruh santai", "mas Agus teka"])
@pytest.mark.parametrize("traditional", [False, True])
def test_round_trip(latin, traditional):
    """A swara inside a word the reader knows stays inside it."""
    assert transliterate(latin_to_aksara(latin, traditional), traditional) == latin


@pytest.mark.parametrize("aksara, latin", [
    # a swara after pangkon starts a word, even where the reader is unsure of the words
    ("ꦏꦺꦤ꧀ꦄꦫꦺꦴꦏ꧀", "kèn Arok"),
    # one after a vowel in a word the reader does not know stays in it: a missing space, not a false one
    ("ꦩꦌꦫꦃ", "maérah"),
])
def test_reading(aksara, latin):
    assert transliterate(aksara) == latin

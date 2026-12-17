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
    ("tawua", "tawuha"),  # a root not known: still ha (KAJ p. 44)
    ("kambanen", "kambannen"),  # ka-amba-an-en: the -an takes amba's a (KAJ p. 52)
    ("kabangsané", "kabangsanné"),
    ("kalaksana", "kalaksana"),  # not -a alone after ka-…-an: ka-laksana
    ("bebarengan", "bebarengngan"), ("wewatesané", "wewatessanné"),  # dwipurwa: be-bareng-an
    ("memiringi", "memiringi"),  # me- before a nasal root, not dwipurwa
    ("tetepaken", "tetepaken"),  # tetep-aken, not te-tepak-en
    ("miwiti", "miwitti"), ("ngalami", "ngalammi"),  # nasal, root and -i, though R&W list them
    ("kalima", "kalima"), ("kusuma", "kusuma"),  # -a after what looks like a prefix: a word
    ("kuwali", "kuwali"),  # not ku- and -i
    ("pangadilan", "pangadillan"), ("pembangunan", "pembangunnan"),  # pa-, a nasal, -an
    ("pangadilané", "pangadillanné"),
    ("sedurungé", "sedurungngé"), ("sakdurungé", "sakdurungngé"),  # se-, sak-: sa- as said
    ("sawisé", "sawissé"), ("wongé", "wongngé"),  # uwis, uwong without the u
    ("kawasan", "kawasan"), ("wangi", "wangi"),  # not ka-(u)was-an, (u)wang-i
    ("kecamatan", "kecamattan"), ("ditepungi", "ditepungngi"),  # KAJ, whatever the texts
    ("kayata", "kayata"), ("karasa", "karasa"),  # a lone -a: the texts rule out kayat-a
    ("sajerone", "sajerone"), ("saliyané", "saliyané"),  # jero-né: jero the commoner
    ("mudune", "mudunne"), ("pamangané", "pamanganné"),  # mudun-é: mudun the commoner
    ("katrangan", "katrangngan"), ("slawasé", "slawassé"),  # pepet unsaid: ka-t(e)rang-an
    ("plataran", "platarran"),  # p(a)-latar-an
    ("nyuwowoa", "nyuwowoha"),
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
    # -an after a vowel, with an infix or prefix (KAJ p. 58: tinampannan, ingusadannan;
    # p. 62: kasaponnan); not -en (p. 66: tampanen)
    ("tinampanan", "tinampannan"),
    ("ingusadanan", "ingusadannan"),
    ("kasaponan", "kasaponnan"),
    ("tampanen", "tampanen"),
    # -i after a vowel, with a prefix (KAJ p. 61)
    ("nyukani", "nyukanni"),
    ("ditampani", "ditampanni"),  # the texts never double it: no sign against KAJ p. 46
    ("nampani", "nampanni"),  # nampa is n-tampa
    ("ngenani", "ngenanni"),
    ("ngawini", "ngawinni"),
    # -an-é-a (KAJ p. 60)
    ("sacilikanéa", "sacilikkannéa"),
    # ku- before w, and ka- joined with a root's first vowel (KAJ pp. 65-67)
    ("kuwajiban", "kuwajibban"),
    ("kuwaregen", "kuwareggen"),
    ("kapiken", "kapikken"),
    ("késuken", "késukken"),
    # -aké after a consonant, whatever the root's count (KAJ p. 70: coplok); after a vowel,
    # -kaké with its k twice (p. 70: nglintokkaken), but not where a root ends in the k
    ("nyoplokaké", "nyoplokkaké"),
    ("nglintokaken", "nglintokkaken"),
    ("ndadékaké", "ndadékkaké"),
    ("ngundhakaké", "ngundhakkaké"),
    # with dak- and ko-, -ana after a vowel is written once (KAJ pp. 68-69)
    ("dakcritanana", "dakcritanana"),
    ("kotampanana", "kotampanana"),
    # sabun-é: sabun is a root, sabu is not (KAJ p. 32)
    ("sabuné", "sabunné"),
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

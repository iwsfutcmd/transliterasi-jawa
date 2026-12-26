"""Latin in any spelling to standard PUJL (normalize.py)."""

import sys
from pathlib import Path

import pytest

from transliterasi_jawa import latin_to_aksara, normalize

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("written, standard", [
    # Final a written o, with the a before it.
    ("Aku ora ngerti opo sing kudu dilakoni.", "Aku ora ngerti apa sing kudu dilakoni."),
    ("konco-koncone mangan sego", "kanca-kancané mangan sega"),
    # Both readings common: left as written.
    ("loro", "loro"),
    ("ngono", "ngono"),
    # Accents from the dictionary: taling gets é è, pepet stays e.
    ("dheweke seneng banget", "dhèwèké seneng banget"),
    ("kowe teka", "kowé teka"),
    # Pepet and a written other ways.
    ("Ånå wong têkå", "Ana wong teka"),
    # The old spelling, with both readings of dj and tj.
    ("ing tahoen iku wong Djawa", "ing tahun iku wong Jawa"),
    ("setja", "setya"),
    # Names keep their old spelling.
    ("omahe Pak Soekarno", "omahé Pak Soekarno"),
    # Words no source has stay as they are.
    ("xyzzo", "xyzzo"),
])
def test_normalize(written, standard):
    assert normalize(written) == standard


def test_soft_hyphen():
    assert normalize("na\u00adnging") == "nanging"


def test_to_aksara():
    assert latin_to_aksara("opo") == latin_to_aksara("apa") == "ꦲꦥ"


def test_measured():
    """Words already standard are seldom given other letters (most of those are corrections of
    the test sentences' own spelling)."""
    sys.path.insert(0, str(ROOT / "tools"))
    from evaluate_normalize import SPELLINGS, kind, respell
    from transliterasi_jawa.normalize import WORD
    sentences = (ROOT / "data/eval/review.txt").read_text().splitlines()
    letters = total = 0
    for sentence in sentences:
        spelled, pairs = respell(sentence, SPELLINGS["final -o"])
        got = [m.group() for m in WORD.finditer(normalize(spelled))]
        given = [m.group() for m in WORD.finditer(spelled)]
        if len(got) != len(given):
            continue
        j = 0
        for g, b in zip(given, got):
            if j < len(pairs) and g == pairs[j][1]:
                gold, sp = pairs[j]
                j += 1
                total += 1
                letters += kind(gold, sp, b) == "letters" and sp != gold
    assert letters / total < 0.02


def test_final_o_is_not_a_suffix_after_o():
    # Tono is not ton + -o (tona); a known word still is: doso → dosa
    assert normalize("Tono teka") == "Tono teka"
    assert normalize("tono") == "tono"
    assert normalize("kenongo") == "kenongo"
    assert normalize("doso") == "dosa"
    assert normalize("jupuko") == "jupuka"


def test_written_accents_are_kept_where_attested():
    # a writer's é or è stays where the sources write the word so (akéh 356 times beside akèh)
    assert normalize("ak\u00e9h") == "ak\u00e9h"
    assert normalize("g\u00e8dh\u00e8g") == "g\u00e8dh\u00e8g"  # Robson & Wibisono's, as gedhèg is
    assert normalize("biasan\u00e9") == "biasan\u00e9"
    # but a word without them still takes the commonest spelling's
    assert normalize("dheweke") == "dh\u00e8w\u00e8k\u00e9"
    assert normalize("gedheg") == "gedh\u00e8g"


def test_written_accents_on_a_loan_are_kept():
    # the sources write only neutron; the writer's é says more, and is not taken away (KAJ p. 61)
    assert normalize("néutron") == "néutron"
    assert normalize("Néutron") == "Néutron"
    # but where Robson & Wibisono have the word or its root, their pepet stands
    assert normalize("disébabaké") == "disebabaké"
    assert normalize("célukan") == "celukan"


def test_no_counts_leave_the_word_as_written():
    # Robson & Wibisono have dhedher and dhèdhèr, Wikimedia neither: as written (KAJ p. 40)
    assert normalize("dhedher") == "dhedher"
    assert normalize("dhèdhèr") == "dhèdhèr"


def test_pada_adeg_adeg():
    # running text: each line a paragraph, which starts with ꧋ (KAJ p. 29); words: none
    from transliterasi_jawa import latin_to_aksara
    assert latin_to_aksara("Bapak saré.") == "ꦧꦥꦏ꧀ꦱꦫꦺ꧉"
    assert latin_to_aksara("Bapak saré.\n\nBapak saré.", paragraphs=True) == (
        "꧋ꦧꦥꦏ꧀ꦱꦫꦺ꧉\n\n"
        "꧋ꦧꦥꦏ꧀ꦱꦫꦺ꧉")


def test_old_spelling_suffixes():
    # Rival readings waja and wadya stay unresolved. A second modernization would give waya.
    assert normalize("wadja") == "wadja"
    assert normalize("tahoen wadja") == "tahun wadja"
    assert normalize("djamoean") == "jamuan"
    assert normalize("Tjarane") == "Carané"


def test_name_is_not_a_stem_with_a_suffix():
    assert normalize("Wilfredo Gomez") == "Wilfredo Gomez"
    assert normalize("Pak Wilfredo") == "Pak Wilfredo"


def test_spelling_sources(tmp_path, monkeypatch):
    from importlib import import_module

    module = import_module("transliterasi_jawa.normalize")
    monkeypatch.setattr(module, "WORDS", tmp_path)
    (tmp_path / "wikimedia.tsv").write_bytes("bècik\t3\r\nbècik\t2\r\nbecik\t1\r\n".encode())
    (tmp_path / "leipzig.tsv").write_text("becik\t100\nanyar\t30", encoding="utf-8")
    (tmp_path / "rw.txt").write_bytes("bècik\r\nbecik\r\nBudi\r\ntéka".encode())

    # Read the tiny corpus without replacing the process-wide cache.
    forms = module.spellings.__wrapped__()
    assert set(forms) == {"becik", "anyar", "teka"}
    assert forms["becik"].total == 106
    assert forms["becik"].counts == {"bècik": 5, "becik": 1}
    assert forms["becik"].rw == {"bècik", "becik"}
    assert forms["becik"].best() == "bècik"
    assert forms["anyar"].known() and not forms["anyar"].rw
    assert forms["anyar"].counts == {}
    assert forms["teka"].best() == "téka"

"""The segmenter on cases written by hand; tools/evaluate.py measures it on whole texts."""

import sys
from pathlib import Path

import pytest

from transliterasi_jawa import latin_to_aksara, segment, to_aksara, transliterate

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
    # A ha between vowels may end one word or start the next: either way there is a space
    ("bukuhiki", "buku iki"),
    ("sangkalahingbasa", "sangkala ing basa"),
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
    # and so does a word repeated with an affix
    ("adep adepan", "adep-adepan"),
    ("omahomahé", "omah-omahé"),
    ("kasendat sendat", "kasendat-sendat"),
    # but two words that are only written so sometimes do not
    ("jawa tengah", "jawa tengah"),
    # A consonant Simplified aksara write twice where a root meets a suffix is written once
    # (KAJ pp. 44-50), but not where two words meet at it, nor in a word that keeps it twice
    ("tulissan", "tulisan"),
    ("omahhé", "omahé"),
    ("gambarranné", "gambarané"),
    ("kacamattan", "kacamatan"),
    ("dhéwèkké arep lunga", "dhèwèké arep lunga"),
    ("kangngetokake", "kang ngetokake"),
    ("ingngalaga", "ing ngalaga"),
    ("massa", "massa"),
    # Letters the aksara write and PUJL leaves out, where the word is more often written so
    ("diyanggep", "dianggep"),
    ("indonésiya", "indonésia"),
    ("kapulowan", "kapuloan"),
    ("anggawe", "nggawe"),
    ("andhuwur", "ndhuwur"),
    ("kuwi", "kuwi"),
    ("piyé", "piyé"),
    ("priyayi", "priyayi"),
    ("anggota", "anggota"),
    # Punctuation and spaces already there are kept
    ("manganhati, ikihana.", "mangan ati, iki ana."),
])
def test_segment(text, expected):
    assert segment(text) == expected


def test_traditional_folds_nothing():
    """Traditional aksara write no consonant twice at a suffix (KAJ p. 124)."""
    assert segment("tulissan", traditional=True) == "tulissan"


@pytest.mark.parametrize("text", ["omahé gedhé", "tulisané apik banget", "aku nglakoni gawéan iki"])
def test_simplified_round_trip(text):
    """Latin to Simplified aksara, which double at suffixes, and back."""
    assert transliterate(latin_to_aksara(text)) == text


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


def test_word_spaces():
    """U+200B is a word space, as the transforms read it: whoever put it there says a word ends
    there. U+2060 WORD JOINER says none does."""
    assert transliterate("\ua9b2\ua9b6\ua98f\ua9b6\u200b\ua9b2\ua9a4") == "iki ana"
    assert transliterate("\ua994\ua997\ua98f\ua9c0\u200b\ua984\ua9a7\ua9c0\ua9a2\ua9b8\ua9ad\ua9c0") == "ngajak Abdul"
    assert transliterate("\ua9a0\ua981\u2060\ua992\ua9ad\ua9c0") == "tanggal"


@pytest.mark.parametrize("latin, expected", [
    ("dhèwèké nggawé tulisan iki", "dhèwèké nggawé tulisan iki"),
    ("ana ing Indonésia lan Èropah", None),
    ("bapak, ibu lan anak-anaké", "bapak, ibu lan anak-anaké"),
])
def test_aksara_words(latin, expected):
    """Words found in the aksara, each given its lexicon spelling; a name after a word, written
    with aksara swara, is capitalized; pangkon with ZWNJ is a comma."""
    for traditional in (False, True):
        got = transliterate(to_aksara(latin, traditional), traditional)
        if expected:
            assert got == expected
        else:
            assert got.startswith("ana ing Indonésia lan ")


def test_breaks():
    """The aksara with U+200B between the words found, as the transforms read word spaces."""
    from transliterasi_jawa import breaks
    words = ["\ua9b2\ua98f\ua9b8", "\ua9b2\ua989\ua9a5\ua9c0", "\ua9a9\ua994\ua9a4\ua9c0", "\ua9b1\ua9bc\ua992"]
    assert breaks("".join(words)) == "\u200b".join(words)  # aku arep mangan sega


def test_kaj_doubling():
    """Simplified aksara write a root's last consonant twice before a suffix (KAJ pp. 44-50)."""
    assert transliterate(to_aksara("tulissan iki")) == "tulisan iki"


@pytest.mark.parametrize("aksara, expected", [
    # -kaké's k with pangkon and ha, as most of KAJ's examples write it (pp. 70-71), with taling
    # or pepet, at a word's end or before the next word
    ("ꦲꦤ꧀ꦢꦢꦺꦏ꧀ꦲꦏꦺ", "ndadékaké"),
    ("ꦢꦶꦒꦸꦤꦏ꧀ꦲꦏꦼꦏꦁꦒꦺꦴ",
     "digunakake kanggo"),
    ("ꦢꦶꦥꦸꦤ꧀ꦧꦼꦏ꧀ꦱꦏ꧀ꦲꦏꦼꦤ꧀",
     "dipunbeksakaken"),
    # but a word that starts with a vowel after one that ends in k stays apart
    ("ꦲꦤꦏ꧀ꦲꦏꦺꦃ", "anak akèh"),
    ("ꦧꦥꦏ꧀ꦲꦏꦸ", "bapak aku"),
])
def test_kaj_kake(aksara, expected):
    assert transliterate(aksara) == expected


@pytest.mark.parametrize("mark", ["'", "‘", "-"])
def test_leading_punctuation(mark):
    assert segment(mark + "manganhati") == mark + "mangan ati"


@pytest.mark.parametrize("traditional", [False, True])
def test_mixed_script(traditional):
    word = to_aksara("dianggep", traditional)
    assert transliterate(f"Hello {word} / {word} World", traditional) == "Hello dianggep / dianggep World"
    assert transliterate(f"X{word}Y", traditional) == "XdianggepY"
    assert transliterate("hello hello", traditional) == "hello hello"


def test_mixed_script_doubling():
    word = latin_to_aksara("tulisan")
    assert transliterate(f"Label ‘{word}’") == "Label ‘tulisan’"
    assert transliterate(f"{word} {word} (label)") == "tulisan-tulisan (label)"


@pytest.mark.parametrize("known_prefix", [False, True])
def test_aksara_only_reads_spans_from_reachable_starts(known_prefix):
    from transliterasi_jawa.aksara_segment import AksaraSegmenter
    from transliterasi_jawa.segment import Settings

    # One letter per unit. Only a three-unit prefix can reach the last word,
    # either as a known word or by meeting the unknown-word length threshold.
    reader = AksaraSegmenter(settings=Settings(min_unknown=3, max_word=3))
    reader.words = {}
    known = {"ꦠꦭ": ("ta", 1.0)}
    if known_prefix:
        known["ꦏꦒꦔ"] = ("abc", 1.0)
    reader.cost = known.get
    seen = []

    def read(span):
        seen.append(span)
        return "a" * len(span)

    reader.read = read
    assert reader.split("ꦏꦒꦔꦠꦭ") == [("ꦏꦒꦔ", "abc" if known_prefix else None), ("ꦠꦭ", "ta")]
    assert {span[0] for span in seen} == {"ꦏ", "ꦠ"}


def test_boundary_margin_and_loose_ha():
    from transliterasi_jawa.segment import Settings, groups_by_cost

    # A cut at 1 costs 2, at 2 costs 3, and taking the whole word costs 10.
    # Ordinarily the rival cut blocks the first. A silent ha at 1 makes the cuts
    # equivalent, so the relevant margin is exactly 8.
    left = (0, 1, "a", 1.0, True)
    right = (1, 3, "ha", 1.0, True)
    words = [left, (0, 2, "ah", 2.0, True), (0, 3, "aha", 10.0, True),
             right, (2, 3, "a", 1.0, True)]
    settings = Settings(split_cost=0, margin=8)
    assert groups_by_cost(words, 3, settings) == [[left, right]]
    assert groups_by_cost(words, 3, settings, loose=frozenset({1})) == [[left], [right]]
    assert groups_by_cost(words, 3, settings, forced=frozenset({1})) == [[left], [right]]
    assert groups_by_cost([left], 3, settings) == []


@pytest.mark.parametrize("word", ["interplanet", "intergalaksi", "intervokal", "antarwilayah"])
def test_traditional_doubled_consonant_in_ambiguous_group(word):
    # The proposed cut can fall before the pair or between the two copies.
    aksara = to_aksara(word, traditional=True)
    assert transliterate(aksara, traditional=True) == word


def test_traditional_word_boundary_after_layar():
    assert transliterate(to_aksara("pasar kota", True), True) == "pasar kota"


def test_traditional_layar_preserves_unfolded_pair():
    # The rules read na + pangkon + na here as two consonants.
    text = "ꦲꦶꦤ꧀ꦠꦼꦂꦤ꧀ꦤꦺꦠ꧀"
    assert "nn" in transliterate(text, traditional=True)


@pytest.mark.parametrize("traditional", [False, True])
def test_reused_readings_agree_with_whole_transform(traditional):
    from transliterasi_jawa.aksara_segment import AksaraSegmenter

    reader = AksaraSegmenter(traditional)
    # Include contexts that reach across units, incomplete syllables and
    # marks that turn a neighbouring vowel into a word start or word end.
    contexts = (
        "", "ꦺ", "꧀", "ꦂ", "ꦁ", "ꦃ", "ꦏ꦳", "ꦏ꧀ꦲꦏꦺ", "ꦔꦿ", "ꦂꦤ꧀ꦤ",
        "ꦺꦏ꧀ꦏ", "ꦤ꧀ꦗ", "ꦲꦶ", "ꦄ", "ꧏ", "ꦏ\u200b", "ꦏ\u200c", "ꦏ\u2060",
    )
    for middle in ("ꦏꦩꦭ", "ꦩꦶꦠꦸ", "ꦩꦼꦱꦲ", "ꦤꦔ꧀ꦭ", "ꦏ꧀ꦲꦏꦼꦤ꧀"):
        for before in contexts:
            for after in contexts:
                span = before + middle + after
                assert reader.read(span) == reader._read(span), span


@pytest.mark.parametrize("traditional", [False, True])
def test_all_review_candidates(traditional):
    from transliterasi_jawa import aksara_segment as segment

    if not segment.ICU4X:
        pytest.skip("reuse is specific to stock ICU4X")

    class CheckedReader(segment.AksaraSegmenter):
        def _candidate_reading(self, span):
            result = super()._candidate_reading(span)
            assert result == self._read(span), span
            return result

    reader = CheckedReader(traditional)
    path = Path(__file__).resolve().parents[1] / "data/eval/review.txt"
    for line in path.read_text(encoding="utf-8").splitlines():
        reader(to_aksara(line, traditional))


@pytest.mark.parametrize("traditional", [False, True])
def test_candidate_cache_reuses_parts_and_falls_back(monkeypatch, tmp_path, traditional):
    from transliterasi_jawa import aksara_segment as segment

    if not segment.ICU4X:
        pytest.skip("reuse is specific to stock ICU4X")

    class TrackingReader(segment.AksaraSegmenter):
        def _read(self, span):
            calls.append(span)
            return super()._read(span)

    calls = []
    reader = TrackingReader(traditional)
    for part in ("ꦏ", "ꦩꦭ"):
        reader.read(part)
    calls.clear()
    expected = segment.to_latin("ꦏꦩꦭ", traditional)
    assert reader.read("ꦏꦩꦭ") == expected
    assert not calls
    # Changed reader rules can introduce new context across the same cut.
    monkeypatch.setattr(segment, "TRANSFORMS", tmp_path)
    name = segment.TRADITIONAL if traditional else segment.SIMPLIFIED
    (tmp_path / f"{name}.xml").write_text("different", encoding="utf-8")
    other = TrackingReader(traditional)
    assert other.read("ꦏꦩꦭ") == expected
    assert calls == ["ꦏꦩꦭ"]

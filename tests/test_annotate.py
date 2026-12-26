"""Murda, mahaprana and swara from aksara texts (annotate.py)."""

from transliterasi_jawa import annotate, latin_to_aksara
from transliterasi_jawa.transforms import TO_JGST, run


def test_merge_adds_marks_only():
    assert annotate.merge("pakubuwana", "p\u0323aku\u1e05uwa\u1e47a") == "p\u0323aku\u1e05uwa\u1e47a"
    assert annotate.merge("hislam", "islam") == "islam"  # swara
    # A letter the rules choose (ṇ before ṭ) is never taken away.
    assert annotate.merge("ka\u1e47\u1e6dil", "kan\u1e6dil") == "ka\u1e47\u1e6dil"
    # Spellings that differ by convention only still count: cecak inside a word, doubling.
    assert annotate.merge("hi\u1e45ka\u014b", "hi\u014bka\u014b") == "hi\u1e45ka\u014b"
    # Other letters: not the same word.
    assert annotate.merge("s\u011bga", "saga") is None


def test_learned():
    assert annotate.marked("Pakubuwana") == "p\u0323a\u1e33u\u1e05uwa\u1e47a"
    assert annotate.marked("Islam") == "islam"
    # Native words keep ha; common words get nothing.
    assert annotate.marked("ingkang") is None
    assert annotate.marked("dhateng") is None
    assert annotate.marked("dingin") is None


def test_pronounced():
    assert annotate.pronounced("Soekarno") == "Sukarna"  # said [sukarn\u0254]
    assert annotate.pronounced("Djojohadikoesoemo") == "Joyohadikusumo"
    assert annotate.pronounced("Jawa") == "Jawa"
    # -o for [\u0254] in a name, where the texts write a: Prabowo is Prabawa in aksara
    assert annotate.pronounced("Prabowo") == "Prabawa"
    assert annotate.pronounced("Widodo") == "Widada"
    assert annotate.pronounced("Wonosobo") == "Wanasaba"
    assert annotate.pronounced("Soeharto") == "Suharta"
    # but not a word the texts write with o, nor a name they do not know
    assert annotate.pronounced("Loro") == "Loro"
    assert annotate.pronounced("Ronaldo") == "Ronaldo"
    # or element by element, where each element is found in other names
    assert annotate.pronounced("Kartosuwiryo") == "Kartasuwirya"  # karto, su + wiryo
    assert annotate.pronounced("Kartosoewirjo") == "Kartasuwirya"
    assert annotate.pronounced("Diponegoro") == "Dipanegara"
    assert annotate.pronounced("Sidoarjo") == "Sidaarja"
    # di- and wi- before a second component, and the components that do not end in -a
    # (Uhlenbeck 1969: 332)
    assert annotate.pronounced("Wongsodikromo") == "Wangsadikrama"
    assert annotate.pronounced("Adinegoro") == "Adinegara"
    assert annotate.pronounced("Suryoningrat") == "Suryaningrat"
    # but not a foreign name with Javanese words in it by chance, nor a reduplication
    assert annotate.pronounced("Coronado") == "Coronado"
    assert annotate.pronounced("Mendocino") == "Mendocino"
    assert annotate.pronounced("Tokyo") == "Tokyo"
    assert annotate.pronounced("Gadogado") == "Gadogado"
    # the owner's names (katantra/words/jv/names.tsv), then Javanese Wikipedia's, where the texts say nothing
    assert annotate.pronounced("Tjokroaminoto") == "Cakraaminata"
    assert annotate.pronounced("Cokroyasan") == "Cakrayasan"  # not only a final -o
    assert annotate.pronounced("Tobo") == "Taba"  # not Toba, for Lake Toba in Latin text
    assert annotate.pronounced("Gondo") == "Gonda"  # the texts' gonda, not Wikipedia's Ganda
    assert annotate.pronounced("Slendro") == "Slendro"
    assert latin_to_aksara("Pak Prabowo") == "\ua9a5\ua98f\ua9c0\ua9a5\ua9bf\ua9a7\ua9ae"


def test_to_aksara():
    # Simplified: swara only. Traditional: murda too.
    assert latin_to_aksara("Islam") == "\ua986\ua9b1\ua9c0\ua9ad\ua9a9\ua9c0"
    assert latin_to_aksara("Pakubuwana", traditional=True).startswith("\ua9a6\ua991\ua9b8\ua9a8")
    assert latin_to_aksara("Pakubuwana").startswith("\ua9a5\ua98f")
    # Old-spelled names are written as said.
    assert latin_to_aksara("Soekarno") == latin_to_aksara("Sukarno")


def test_initial_swara():
    # A word that starts with a vowel: swara in a loan or a name, ha in a Javanese word
    # (Robson & Wibisono's, a derived word of one of their roots, or the texts' ha).
    for traditional in (False, True):
        assert latin_to_aksara("éugénol", traditional) == \
            "\ua98c\ua988\ua992\ua9ba\ua9a4\ua9ba\ua9b4\ua9ad\ua9c0"
        assert latin_to_aksara("alfamart", traditional).startswith("\ua984")
        for native in ("iku", "aklambi", "apaparab", "ingusadanan", "ombé", "in"):
            assert latin_to_aksara(native, traditional).startswith("\ua9b2"), native
    # A word written with e: a pepet has no swara.
    assert latin_to_aksara("email").startswith("\ua9b2")
    # Robson & Wibisono's words need three quarters of the texts for swara: urang (7 in 10) keeps ha.
    assert latin_to_aksara("urang").startswith("\ua9b2")
    assert latin_to_aksara("abad").startswith("\ua984")
    # aa, ii, uu: the transforms' swara dirga.
    assert latin_to_aksara("aakara") == "\ua984\ua9b4\ua98f\ua9ab"


def test_overrides(tmp_path, monkeypatch):
    (tmp_path / "marks_override.tsv").write_text(
        "# the owner's decisions\nIslam\t-\nsemar\ts\u0301\u011bma\u1e59  # sa murda\n")
    monkeypatch.setattr(annotate, "WORDS", tmp_path)
    annotate.overrides.cache_clear()
    try:
        assert annotate.marked("Islam") is None
        assert annotate.learned("Islam") == "islam"
        assert annotate.marked("Semar") == "\u015b\u011bma\u1e59"
        assert annotate.marked("Pakubuwana") == "p\u0323a\u1e33u\u1e05uwa\u1e47a"
    finally:
        annotate.overrides.cache_clear()


def test_murda_for_names(tmp_path, monkeypatch):
    (tmp_path / "murda.tsv").write_text("# the owner's choices\nPakubuwana\trevered\nBudi\tname\n")
    monkeypatch.setattr(annotate, "WORDS", tmp_path)
    annotate.murda_classes.cache_clear()
    try:
        # Simplified: every murda of a revered name, the first of an ordinary one
        assert "\ua9a6\ua991\ua9b8\ua9a8\ua9b8\ua9ae\ua99f" in annotate.to_aksara("Sinuhun Pakubuwana")
        assert annotate.to_aksara("Budi Harja").startswith("\ua9a8\ua9b8\ua9a2\ua9b6")
        # Traditional: the same where the texts give a word no marks of their own
        assert annotate.to_aksara("Budi Harja", traditional=True).startswith("\ua9a8")
        # Only a name: budi "mind" is not Budi
        assert "\ua9a8" not in annotate.to_aksara("budi luhur")
    finally:
        annotate.murda_classes.cache_clear()


def test_lowercase_spelling_is_the_normalizers_decision():
    assert annotate.pronounced("floem") == "floem"
    assert latin_to_aksara("floem") != latin_to_aksara("flum")

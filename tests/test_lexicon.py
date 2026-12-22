"""Keys, word counts and hyphen choices on a small mixed-spelling lexicon."""

from transliterasi_jawa.lexicon import Entry, Lexicon, key


def test_keys():
    assert key("A-B'C") == key("À-B’C") == key("A\u0300-BʼC") == "abc"
    assert key("A_b.c 12") == "a_b.c 12"


def test_hyphen_counts(tmp_path):
    path = tmp_path / "words.tsv"
    path.write_text(
        "a-bc\t3\tw\n"
        "abc\t2\tw\n"
        "ab-c\t2\tr\n"
        "ábc\t1\tl\n"
        "def\t4\tl\n"
        "de-f\t3\tw\n",
        encoding="utf-8",
    )
    lex = Lexicon.read(path)
    assert lex.get("abc") == Entry(8, True)
    assert lex.total == 15
    # Three plain occurrences tie a-bc. The two rare ab-c occurrences
    # count toward the word frequency but cannot decide its spelling.
    assert lex.hyphens("abc") == [1]
    assert lex.hyphenated("a", "bc")
    assert not lex.hyphenated("ab", "c")
    assert lex.hyphens("def") == []
    assert lex.hyphenated("de", "f")


def test_equal_hyphen_counts_keep_first_spelling(tmp_path):
    path = tmp_path / "words.tsv"
    path.write_text("é-ab-c\t4\tw\nëab-c\t4\tl\n", encoding="utf-8")
    lex = Lexicon.read(path)
    assert lex.hyphens("eabc") == [1, 3]
    assert lex.hyphenated("eab", "c")

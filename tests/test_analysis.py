"""Per-engine preferences and alignment to the original input."""

import pytest

import transliterasi_jawa as jawa


def pieces(analysis):
    return [(analysis.source[s.source_start:s.source_end],
             analysis.text[s.output_start:s.output_end], s.reason) for s in analysis.spans]


def test_spelling_snapshot_and_precedence():
    entries = {"opo": "opo", "é": "È", "Dewi": "Déwi"}
    engine = jawa.Transliterator(spellings=entries)
    entries.clear()
    assert engine.normalize_latin("opo-opo, Opo! e\u0301 Dewi") == "opo-opo, Apa! È Déwi"
    assert engine.to_aksara("opo") == "ꦲꦺꦴꦥꦺꦴ"
    assert list(engine.batch(["opo"], target="aksara")) == ["ꦲꦺꦴꦥꦺꦴ"]
    assert jawa.Transliterator().to_aksara("opo") == "ꦲꦥ"
    assert jawa.normalize("opo") == "apa"
    with pytest.raises(TypeError):
        engine.spellings["opo"] = "apa"


def test_reading_snapshot_and_whole_run_precedence():
    text = "ꦲꦶꦏꦶꦲꦤ"
    entries = {"ꦲꦤ": "Anna"}
    engine = jawa.Transliterator(readings=entries)
    entries[text] = "Ikiana"
    assert engine.to_latin(text) == "iki Anna"
    assert list(engine.stream(["ꦲꦶꦏꦶ", "ꦲꦤ\r\n"])) == ["iki Anna\r\n"]
    assert jawa.Transliterator(readings=entries).to_latin(text) == "Ikiana"
    assert engine.to_jgst(text) == jawa.transliterate_jgst(text)
    assert jawa.transliterate(text) == "iki ana"
    # A short match inside another word cannot create a boundary.
    assert jawa.Transliterator(readings={"ꦏꦶ": "Ki"}).to_latin("ꦲꦶꦏꦶ") == "iki"


def test_disabled_steps():
    engine = jawa.Transliterator(normalize=False, segment=False,
                                 spellings={"opo": "apa"}, readings={"ꦲꦤ": "Anna"})
    assert engine.normalize_latin("opo") == engine.analyze_latin("opo").text == "opo"
    assert engine.to_aksara("opo") == "ꦲꦺꦴꦥꦺꦴ"
    assert engine.to_latin("ꦲꦤ") == engine.analyze_aksara("ꦲꦤ").text == jawa.to_latin("ꦲꦤ")


@pytest.mark.parametrize("kwargs,error", [
    ({"spellings": ["opo"]}, TypeError),
    ({"readings": {"ꦲꦤ": 10}}, TypeError),
    ({"spellings": {"": "iki"}}, ValueError),
    ({"spellings": {"two words": "iki"}}, ValueError),
    ({"spellings": {"é": "a", "e\u0301": "b"}}, ValueError),
    ({"readings": {"ana": "ana"}}, ValueError),
    ({"readings": {"ꦲꦤ": "a\u200bna"}}, ValueError),
    ({"spellings": {"opo": "ꦲꦥ"}}, ValueError),
])
def test_validation(kwargs, error):
    with pytest.raises(error):
        jawa.Transliterator(**kwargs)


def test_original_latin_offsets():
    engine = jawa.Transliterator(spellings={"opo": "opo"})
    result = engine.analyze_latin("\u00ade\u0301 opo d\u00adheweke lungo\u00ad")
    assert pieces(result) == [
        ("\u00ad", "", "unicode"), ("e\u0301", "é", "unicode"),
        (" ", " ", "unchanged"), ("opo", "opo", "override"),
        (" ", " ", "unchanged"), ("d\u00adheweke", "dhèwèké", "accents"),
        (" ", " ", "unchanged"), ("lungo", "lunga", "letters"),
        ("\u00ad", "", "unicode"),
    ]


def test_word_alignment_and_inserted_space():
    engine = jawa.Transliterator(readings={"ꦲꦤ": "Anna"})
    result = engine.analyze_aksara("e\u0301 ꦲꦶꦏꦶꦲꦤ ꦠꦸꦭꦶꦱ꧀ꦱꦤ꧀")
    assert pieces(result) == [
        ("e\u0301 ", "é ", "unicode"), ("ꦲꦶꦏꦶ", "iki", "lexicon"),
        ("", " ", "boundary"), ("ꦲꦤ", "Anna", "override"),
        (" ", " ", "unchanged"), ("ꦠꦸꦭꦶꦱ꧀ꦱꦤ꧀", "tulisan", "lexicon"),
    ]


def test_reduplication_preserves_existing_boundary_positions():
    result = jawa.Transliterator().analyze_aksara("ꦲꦤ ꦲꦤ")
    assert pieces(result)[1] == (" ", "-", "boundary")
    assert result.text == "ana-ana"


def test_unaligned_transform_discards_partial_positions(monkeypatch):
    from transliterasi_jawa.aksara_segment import default_aksara_segmenter

    reader = default_aksara_segmenter(False)
    original = reader.read
    # The first word aligns, but the second one does not.
    monkeypatch.setattr(reader, "read", lambda s: "iki xyz" if "\u200b" in s else original(s))
    result = jawa.Transliterator().analyze_aksara("ꦲꦶꦏꦶꦲꦤ")
    assert pieces(result) == [("ꦲꦶꦏꦶꦲꦤ", "iki xyz", "transform")]


@pytest.mark.parametrize("orthography", ["simplified", "traditional"])
@pytest.mark.parametrize("text", [
    "", "\u00ad", "🦉e\u0301\u00ad", "ꦲꦶꦏꦶꦲꦤ", "ꦧꦥꦏ꧀\u200cꦲꦶꦧꦸ",
    "ꦲꦤ, ꦲꦤ! \nꦲꦤ", "ꦲꦤHelloꦲꦤ", "ꦶ ꦲꦤ\u200bꦲꦏꦸ",
    "🦉 d\u00adheweke 👩\u200d🔬 ꦲꦶꦏꦶꦲꦤ-é", "djawa koncone opo-opo",
])
def test_coverage_and_units(orthography, text):
    engine = jawa.Transliterator(orthography=orthography)
    for result, expected in [(engine.analyze_latin(text), engine.normalize_latin(text)),
                             (engine.analyze_aksara(text), engine.to_latin(text)),
                             (engine.analyze_writing(text), engine.to_aksara(text)),
                             (engine.analyze_writing(text, paragraphs=True),
                              engine.to_aksara(text, paragraphs=True)),
                             (engine.analyze_jgst(text), engine.to_jgst(text))]:
        assert result.source == text
        assert result.text == expected
        source = output = 0
        for s in result.spans:
            assert (s.source_start, s.output_start) == (source, output)
            assert s.source_end >= source and s.output_end >= output
            source, output = s.source_end, s.output_end
        assert (source, output) == (len(text), len(expected))
        assert result.ranges() == result.spans
        for unit, encoding, size in [("utf-8", "utf-8", 1), ("utf-16", "utf-16-le", 2)]:
            before, after = text.encode(encoding), expected.encode(encoding)
            assert [(before[s.source_start*size:s.source_end*size].decode(encoding),
                     after[s.output_start*size:s.output_end*size].decode(encoding), s.reason)
                    for s in result.ranges(unit)] == pieces(result)
        with pytest.raises(ValueError, match="unit"):
            result.ranges("utf-32")


def test_final_writer_spans_include_deleted_spaces_and_paragraphs():
    engine = jawa.Transliterator()
    result = engine.analyze_writing("  o\u00adpo tulisan\r\n\naku", paragraphs=True)
    assert pieces(result) == [
        ("  ", "  ", "unchanged"), ("", "꧋", "paragraph"),
        ("o\u00adpo", "ꦲꦥ", "letters"), (" ", "", "boundary"),
        ("tulisan", "ꦠꦸꦭꦶꦱ꧀ꦱꦤ꧀", "writing"),
        ("\r\n\n", "\r\n\n", "unchanged"), ("", "꧋", "paragraph"),
        ("aku", "ꦲꦏꦸ", "writing"),
    ]


def test_final_writer_spelling_preferences():
    engine = jawa.Transliterator(spellings={"opo": "opo"})
    assert pieces(engine.analyze_writing("opo")) == [("opo", "ꦲꦺꦴꦥꦺꦴ", "override")]
    engine = jawa.Transliterator(normalize=False)
    assert pieces(engine.analyze_writing("opo")) == [("opo", "ꦲꦺꦴꦥꦺꦴ", "writing")]


def test_contextual_swara_groups_only_the_affected_line():
    result = jawa.Transliterator().analyze_writing("Aku Ani\niki iki")
    assert pieces(result) == [
        ("Aku Ani", "ꦲꦏꦸꦄꦤꦶ", "transform"), ("\n", "\n", "unchanged"),
        ("iki", "ꦲꦶꦏꦶ", "writing"), (" ", "", "boundary"), ("iki", "ꦲꦶꦏꦶ", "writing"),
    ]


def test_projected_jgst_space_and_literal_spelling():
    engine = jawa.Transliterator(readings={"ꦲꦶꦏꦶꦲꦤ": "Ikiana"})
    assert pieces(engine.analyze_jgst("ꦲꦶꦏꦶꦲꦤ")) == [
        ("ꦲꦶꦏꦶ", "hiki", "jgst"), ("", " ", "boundary"), ("ꦲꦤ", "hana", "jgst"),
    ]
    assert pieces(engine.analyze_jgst("ꦠꦸꦭꦶꦱ꧀ꦱꦤ꧀")) == [
        ("ꦠꦸꦭꦶꦱ꧀ꦱꦤ꧀", "tulissan", "jgst"),
    ]
    raw = jawa.Transliterator(segment=False)
    assert pieces(raw.analyze_jgst("ꦲꦶꦏꦶꦲꦤ")) == [("ꦲꦶꦏꦶꦲꦤ", "hikihana", "jgst")]


def test_internal_jgst_hyphen_belongs_to_the_repeated_word():
    engine = jawa.Transliterator()
    assert pieces(engine.analyze_jgst("ꦧꦺꦴꦕꦃꦧꦺꦴꦕꦃ")) == [
        ("ꦧꦺꦴꦕꦃꦧꦺꦴꦕꦃ", "bocaḥ-bocaḥ", "jgst"),
    ]

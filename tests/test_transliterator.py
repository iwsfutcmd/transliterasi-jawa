"""Configured conversions use the same rules as the procedural API and CLI."""

from dataclasses import FrozenInstanceError

import pytest

import transliterasi_jawa as jawa
from transliterasi_jawa import annotate, jgst


def test_defaults():
    engine = jawa.Transliterator()
    assert engine.to_aksara("opo") == jawa.latin_to_aksara("opo") == "ꦲꦥ"
    assert engine.to_latin("ꦲꦶꦏꦶꦲꦤ") == "iki ana"
    assert engine.to_jgst("ꦠꦸꦭꦶꦱ꧀ꦱꦤ꧀") == "tulissan"


@pytest.mark.parametrize("orthography", ["simplified", "traditional"])
@pytest.mark.parametrize("normalize", [True, False])
@pytest.mark.parametrize("segment", [True, False])
def test_settings(orthography, normalize, segment):
    engine = jawa.Transliterator(orthography=orthography, normalize=normalize, segment=segment)
    traditional = orthography == "traditional"
    latin = "opo\ntulisan"
    expected = (jawa.latin_to_aksara(latin, traditional) if normalize
                else annotate.to_aksara(latin, traditional))
    assert engine.to_aksara(latin) == expected
    assert engine.to_aksara(latin, paragraphs=True) == jawa.adeg(expected)
    assert "\u200b" not in expected
    text = "ꦲꦶꦏꦶꦲꦤ"
    read = jawa.transliterate if segment else jawa.to_latin
    read_jgst = jawa.transliterate_jgst if segment else jgst.to_jgst
    assert engine.to_latin(text) == read(text, traditional)
    assert engine.to_jgst(text) == read_jgst(text, traditional)


def test_independent_settings():
    simple = jawa.Transliterator()
    traditional = jawa.Transliterator(orthography="traditional", segment=False)
    assert simple.to_aksara("tulisan") == "ꦠꦸꦭꦶꦱ꧀ꦱꦤ꧀"
    assert traditional.to_aksara("tulisan") == "ꦠꦸꦭꦶꦱꦤ꧀"
    assert traditional.to_latin("ꦲꦶꦏꦶꦲꦤ") == "ikihana"
    assert simple.to_latin("ꦲꦶꦏꦶꦲꦤ") == "iki ana"
    with pytest.raises(FrozenInstanceError):
        simple.normalize = False


def test_invalid_orthography():
    with pytest.raises(ValueError, match="orthography"):
        jawa.Transliterator(orthography="traditonal")


@pytest.mark.parametrize("flag", ["normalize", "segment"])
def test_string_flags_are_rejected(flag):
    with pytest.raises(TypeError, match=flag):
        jawa.Transliterator(**{flag: "false"})


@pytest.mark.parametrize("args, expected", [
    (["--to-aksara", "--traditional", "tulisan"], "꧋ꦠꦸꦭꦶꦱꦤ꧀"),
    (["--to-aksara", "--no-normalize", "--no-adeg", "opo"], "ꦲꦺꦴꦥꦺꦴ"),
    (["--no-segment", "ꦲꦶꦏꦶꦲꦤ"], "ikihana"),
    (["--jgst", "ꦲꦶꦏꦶꦲꦤ"], "hiki hana"),
    (["--jgst", "--no-segment", "ꦲꦶꦏꦶꦲꦤ"], "hikihana"),
])
def test_cli_settings(args, expected, capsys, monkeypatch):
    import sys
    from transliterasi_jawa.__main__ import main

    monkeypatch.setenv("PYTHONIOENCODING", "utf-8")
    monkeypatch.setattr(sys, "argv", ["transliterasi-jawa", *args])
    main()
    assert capsys.readouterr().out == expected + "\n"

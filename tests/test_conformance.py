"""Shared examples for the Python API and future bindings."""

import json
from pathlib import Path

import pytest

import transliterasi_jawa as jawa

CASES = json.loads((Path(__file__).parent / "fixtures/conformance.json").read_text(encoding="utf-8"))


def test_case_metadata():
    assert len({case["id"] for case in CASES}) == len(CASES)
    for case in CASES:
        assert case["rationale"] and case["tags"]
        assert case["operation"] in jawa.__all__
        assert case["inverse"] is None or case["inverse"] in jawa.__all__


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_conformance(case):
    operation = getattr(jawa, case["operation"])
    output = operation(case["input"], **case["settings"])
    assert output == case["expected"]
    if case["operation"] in ("latin_to_aksara", "to_aksara"):
        assert "\u200b" not in output
    if case["inverse"]:
        inverse = getattr(jawa, case["inverse"])
        assert inverse(output, **case["settings"]) == case["input"]


# Run the same public examples through the configured API. Raw Latin writing
# has no equivalent here because the configured writer always annotates PUJL.
CONFIGURED = {
    "normalize": "normalize_latin",
    "latin_to_aksara": "to_aksara",
    "to_latin": "to_latin",
    "transliterate": "to_latin",
    "transliterate_jgst": "to_jgst",
}


@pytest.mark.parametrize("case", [c for c in CASES if c["operation"] in CONFIGURED],
                         ids=lambda case: case["id"])
def test_configured_conformance(case):
    settings = case["settings"].copy()
    engine = jawa.Transliterator(
        orthography="traditional" if settings.pop("traditional", False) else "simplified",
        segment=case["operation"] != "to_latin",
    )
    method = CONFIGURED[case["operation"]]
    text = case["input"]
    assert getattr(engine, method)(text, **settings) == case["expected"]
    if method in ("normalize_latin", "to_latin"):
        analyze = engine.analyze_latin if method == "normalize_latin" else engine.analyze_aksara
        result = analyze(text)
        assert result.source == text and result.text == case["expected"]
        assert "".join(text[s.source_start:s.source_end] for s in result.spans) == text
        assert "".join(result.text[s.output_start:s.output_end] for s in result.spans) == result.text

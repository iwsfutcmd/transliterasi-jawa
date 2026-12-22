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

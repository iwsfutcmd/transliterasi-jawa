"""Shared examples for the Python API and future bindings."""

import json
from pathlib import Path

import pytest

import transliterasi_jawa as jawa

CASES = json.loads((Path(__file__).parent / "fixtures/conformance.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_conformance(case):
    operation = getattr(jawa, case["operation"])
    assert operation(case["input"], **case["settings"]) == case["expected"]

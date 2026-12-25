"""Boundary accounting for the diagnostic zero-margin pass."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_reader import audit, score  # noqa: E402


def test_boundary_churn_and_letters():
    row = score("aku ana ing", "akuanaing", "aku anainx", "ak uana ing")
    assert row["default_found"] == row["relaxed_found"] == 1
    assert row["default_false"] == 0
    assert row["relaxed_false"] == 1
    assert row["recovered"] == row["lost"] == 1
    assert row["missed_by_both"] == 0
    assert row["changed_correct_letters"] == 1


def test_colliding_cuts_get_one_credit():
    row = score("ab cd", "abcd", "ab x y cd", "abcd")
    assert row["default_found"] == 1
    assert row["default_false"] == 2
    assert row["changed_correct_letters"] == 1


def test_partitions_and_no_examples_by_default():
    report = audit(["aku ana", "iki ana", "aku"], False, 0)
    assert set(report) == {"all", "even", "odd"}
    assert report["odd"]["sentences"] == 2
    assert report["even"]["sentences"] == 1
    assert all(v == report["even"][k] + report["odd"][k] for k, v in report["all"].items())

"""Verify query counts independently of benchmark timings."""

import sys
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from profile_lookups import Probe  # noqa: E402


def test_queries_include_evictions_and_cache_absences():
    calls = []

    @lru_cache(maxsize=1)
    def lookup(key):
        calls.append(key)
        return {"a": 1}.get(key)

    probe = Probe()
    timed = probe.wrap(lookup)
    assert [timed(key) for key in "aabba"] == [1, 1, None, None, 1]
    assert calls == ["a", "b", "a"]
    report = probe.report(lookup)
    assert report["calls"] == 5
    assert report["absent"] == 2
    assert report["cache_hits"] == 2
    assert report["queries"] == 3


def test_uncached_lookups():
    probe = Probe()
    empty = probe.wrap(dict.get)
    assert empty({}, "no") is None
    assert probe.report()["queries"] == 1
    assert probe.report()["cache_hits"] == 0

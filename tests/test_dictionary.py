"""Exercise the release build and fallback paths with tiny dictionaries."""

import sqlite3
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

import pytest

from transliterasi_jawa import aksara_segment as segment
from transliterasi_jawa._dictionary import Words, load

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from build_aksara_dictionary import build  # noqa: E402

LISTS = {"S": {"ꦲ": (0, True, "a"), "ꦱ": (8, False, "sa")}, "T": {"ꦲ": (42, False, "ha")}}


@pytest.fixture
def dictionary(tmp_path, monkeypatch):
    rules = tmp_path / "jv-test.xml"
    rules.write_bytes(b"rules\n")
    monkeypatch.setattr(segment, "DATA", tmp_path)
    monkeypatch.setattr(segment, "TRANSFORMS", tmp_path)
    monkeypatch.setattr(segment, "ICU4X", True)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    path = tmp_path / "aksara.sqlite3"
    build(path, LISTS, "test")
    return path


def test_precompiled(dictionary, monkeypatch):
    monkeypatch.setattr(segment, "make", lambda keep: pytest.fail("regenerated"))
    lists = segment.word_lists.__wrapped__()
    assert isinstance(lists["S"], Words)
    assert lists == LISTS
    assert lists["T"].get("ꦱ") is None
    with pytest.raises(KeyError):
        lists["T"]["ꦱ"]
    with ThreadPoolExecutor(4) as pool:
        assert list(pool.map(lists["S"].get, ["ꦲ", "ꦱ"] * 50)) == list(LISTS["S"].values()) * 50
    with pytest.raises(sqlite3.OperationalError):
        lists["S"]._db.execute("DELETE FROM words")
    assert not (dictionary.parent / "cache").exists()


def test_rule_fingerprint(dictionary):
    rules = dictionary.parent / "jv-test.xml"
    rules.write_bytes(b"rules\r\n")
    assert load(dictionary, segment.checksum()) is not None
    rules.write_bytes(b"changed\n")
    assert load(dictionary, segment.checksum()) is None


@pytest.mark.parametrize("reason", ["missing", "invalid", "version", "stale", "pyicu", "no_sqlite"])
def test_fallback(dictionary, monkeypatch, reason):
    if reason == "missing":
        dictionary.unlink()
    elif reason == "invalid":
        dictionary.write_bytes(b"invalid")
    elif reason == "version":
        with closing(sqlite3.connect(dictionary)) as db:
            db.execute("PRAGMA user_version = 0")
    elif reason == "stale":
        monkeypatch.setattr(segment, "VERSION", "changed")
    elif reason == "pyicu":
        monkeypatch.setattr(segment, "ICU4X", False)
    else:
        monkeypatch.setitem(sys.modules, "transliterasi_jawa._dictionary", None)
    monkeypatch.setattr(segment, "make", lambda keep: LISTS)
    assert segment.word_lists.__wrapped__() is LISTS
    monkeypatch.setattr(segment, "make", lambda keep: pytest.fail("ignored JSON cache"))
    assert segment.word_lists.__wrapped__() == LISTS

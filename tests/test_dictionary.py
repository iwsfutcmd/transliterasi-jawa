"""Exercise the release build and fallback paths with tiny dictionaries."""

import sqlite3
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

import pytest

from transliterasi_jawa import aksara_segment as segment
from transliterasi_jawa._dictionary import Words, load
from transliterasi_jawa.lexicon import Entry, Lexicon
from transliterasi_jawa.normalize import Spellings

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
    monkeypatch.setattr(segment, "compiled", segment.database)  # bypass the global cache
    monkeypatch.delenv("TRANSLITERASI_JAWA_PRECOMPILED", raising=False)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    path = tmp_path / "aksara.sqlite3"
    lexicon = Lexicon({"sa": Entry(5, True), "ha": Entry(0, True)}, {("s", "a")}, {"sa": [1]})
    forms = {"sa": Spellings({"sa": 2}, 6), "e": Spellings({"è": 3, "é": 3}, 6, frozenset({"è"}))}
    build(path, LISTS, "test", lexicon, forms, {"sa": {"sa": 2, "śa": 2}})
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


def test_latin_tables(dictionary):
    db = load(dictionary, segment.checksum())
    lexicon = db.lexicon()
    assert list(db.readings("sa").items()) == [("sa", 2), ("śa", 2)]
    assert not db.readings("unknown")
    assert lexicon.total == 5
    assert dict(lexicon.entries) == {"sa": Entry(5, True), "ha": Entry(0, True)}
    assert lexicon.get("e") is None
    assert lexicon.hyphens("sa") == [1]
    assert lexicon.hyphenated("s", "a")
    assert set(db.forms) == {"sa", "e"}
    assert db.forms["sa"].total == 6
    assert not db.forms["sa"].rw
    assert db.forms["e"].best() == "è"  # first spelling wins a tie
    assert db.forms["e"].rw == {"è"}
    assert "ha" not in db.forms
    with pytest.raises(KeyError):
        db.forms["ha"]


def test_shared_spelling(dictionary):
    path = dictionary.with_name("shared.sqlite3")
    shared = {"ꦱ": (5, True, "sa")}
    build(path, {"S": shared, "T": shared}, "test", Lexicon({}), {}, {})
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT count(*) FROM words").fetchone() == (1,)
    views = load(path, segment.checksum()).words
    assert views["S"] == views["T"] == shared


def test_force_source(dictionary, monkeypatch):
    monkeypatch.setenv("TRANSLITERASI_JAWA_PRECOMPILED", "0")
    assert segment.database() is None


def test_runtime_uses_available_latin_data():
    from transliterasi_jawa import Normalizer
    from transliterasi_jawa._dictionary import Latin
    from transliterasi_jawa.lexicon import default

    if segment.database() is None:
        pytest.skip("no matching release data for this backend")
    assert isinstance(default().entries, Latin)
    assert isinstance(Normalizer().forms, Latin)
    assert default().get("tulisan") is not None
    assert Normalizer()("dheweke") == "dhèwèké"

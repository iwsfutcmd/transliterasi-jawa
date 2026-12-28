"""The experimental buffer reader must agree even on collisions and missing keys."""

import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from build_packed_dictionary import build  # noqa: E402
from packed_dictionary import Packed, pack  # noqa: E402

SOURCE = "ab" * 32
WORDS = [
    ("ꦏ", "*", 0, True, "ka"),
    ("ꦏꦶ", "S", 19, False, "ki"),
    ("ꦏꦶ", "T", 43, True, "Ki"),
    ("ꦱ", "T", 1, False, "sa"),
    ("ꦲꦺ", "S", 1, False, "é"),
    ("ꦥ꧀\u200cꦏ", "*", 72, True, "pa-ka"),
]
LATIN = [("ki", 0, True, None, False), ("é", 123456, False, None, False)]


def test_all_in_one_bucket():
    data = pack(SOURCE, WORDS, LATIN, buckets=1)
    assert data == pack(SOURCE, WORDS, LATIN, buckets=1)
    view = Packed(data, SOURCE)
    assert view.words.obj is data and view.latin.obj is data
    for key, mask, count, rw, spelling in WORDS:
        for system in ("S", "T") if mask == "*" else (mask,):
            assert view.word(key, system) == (count, rw, spelling)
    assert view.word("ꦱ", "S") is None
    assert view.word("ꦲꦺ", "T") is None
    assert view.word("ꦏꦏ", "T") is None
    assert view.word("ꦏꦶꦶ", "S") is None
    assert view.word("\u008f", "S") is None  # same low byte as ꦏ
    assert view.frequency("ki") == (0, True)
    assert view.frequency("é") == (123456, False)
    assert view.frequency("e\u0301") is None
    assert view.frequency("k") is None
    with pytest.raises(ValueError):
        view.word("ꦏ", "*")


def test_reject_stale_corrupt_or_mutable_data():
    data = pack(SOURCE, WORDS, LATIN, buckets=4)
    for invalid in (data[:10], data[:-1], b"!" + data[1:], data[:-1] + bytes([data[-1] ^ 1])):
        with pytest.raises(ValueError):
            Packed(invalid, SOURCE)
    with pytest.raises(ValueError):
        Packed(data, "00" * 32)
    with pytest.raises(TypeError):
        Packed(bytearray(data), SOURCE)


@pytest.mark.parametrize("key,n", [("x" * 256, 1), ("a", -1), ("a", 1 << 29), ("", 1)])
def test_reject_overflow_instead_of_truncating(key, n):
    with pytest.raises(ValueError):
        pack(SOURCE, [], [(key, n, False, None, False)], buckets=2)


def test_build_selects_frequency_rows_and_checks_fingerprint():
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("""
            CREATE TABLE metadata(fingerprint, frequency_sum);
            CREATE TABLE words(aksara, system, count, rw, spelling);
            CREATE TABLE latin(key, frequency, rw, total, forms);
            CREATE TABLE readings(key, counts);
            CREATE TABLE pairs(first, second);
            CREATE TABLE hyphens(key, offsets);
        """)
        db.execute("INSERT INTO metadata VALUES (?, ?)", (SOURCE, 123456))
        db.executemany("INSERT INTO words VALUES (?, ?, ?, ?, ?)", reversed(WORDS))
        db.executemany("INSERT INTO latin VALUES (?, ?, ?, NULL, NULL)", [r[:3] for r in LATIN])
        db.execute("""INSERT INTO latin VALUES ('missing', NULL, NULL, 1, '[{"missing":1},[]]')""")
        with pytest.raises(ValueError):
            build(db, "00" * 32)
        view = Packed(build(db, SOURCE), SOURCE)
        assert view.frequency("ki") == (0, True)
        assert view.frequency("missing") is None
        assert view.forms("missing") == (1, {"missing": 1}, frozenset(), False)
        assert view.total == 123456
        assert view.word("ꦏꦶ", "T") == (43, True, "Ki")


def test_release_dictionary_against_shared_fixtures(tmp_path):
    from transliterasi_jawa import lexicon

    if lexicon.compiled() is None:
        pytest.skip("requires the precompiled stock dictionary")
    root = Path(__file__).resolve().parents[1]
    path = tmp_path / "dictionary.bin"
    subprocess.run([sys.executable, root / "tools/build_packed_dictionary.py", path], check=True)
    subprocess.run([sys.executable, root / "tools/benchmark_packed.py", path,
                    "--fixtures", root / "tests/fixtures/conformance.json"], check=True)

def test_ordered_forms_readings_and_hyphens():
    counts = {"é": 4, "è": 4, "e": 0}
    rows = [("e", 0, True, (8, counts, ["è", "e"]), True), *LATIN]
    data = pack(SOURCE, WORDS, rows, readings=[("e", counts)], pairs=[("a", "bc")],
                hyphens=[("abc", [1, 2])], buckets=1)
    view = Packed(data, SOURCE)
    assert view.forms("e") == (8, counts, frozenset({"è", "e"}), True)
    assert list(view.forms("e")[1]) == list(counts)
    assert view.forms("ki") is None and view.frequency("ki") == (0, True)
    assert list(view.readings("e").items()) == list(counts.items())
    assert not view.readings("missing")
    assert view.hyphenated("a", "bc") and not view.hyphenated("ab", "c")
    assert view.hyphens("abc") == [1, 2] and not view.hyphens("missing")


def test_native_binding(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    from transliterasi_jawa.aksara_segment import checksum
    from transliterasi_jawa.experimental import PackedNormalizer

    path = tmp_path / "tèst.bin"
    rows = [("dheweke", 50, True, (50, {"dhèwèké": 50}, ["dhèwèké"]), False)]
    path.write_bytes(pack(checksum(), [], rows, buckets=1))
    normalize = PackedNormalizer(path)
    path.unlink()
    with pytest.raises(FileNotFoundError):
        PackedNormalizer(path)
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert list(pool.map(normalize, ["Dheweke\0😀"] * 16)) == ["Dhèwèké\0😀"] * 16
    assert normalize("") == ""
    with pytest.raises(TypeError):
        normalize(b"input")
    for invalid in (pack(SOURCE, [], [], buckets=1), b"bad header"):
        path.write_bytes(invalid)
        with pytest.raises(ValueError, match="invalid packed dictionary"):
            PackedNormalizer(path)


def test_mapped_native_binding(tmp_path):
    from transliterasi_jawa.aksara_segment import checksum
    from transliterasi_jawa.experimental import PackedNormalizer

    path = tmp_path / "dictionary.bin"
    data = pack(checksum(), [], [("kowe", 40, True, (40, {"kowé": 40}, []), False)], buckets=1)
    for invalid in (b"", data[:-1], pack(SOURCE, [], [], buckets=1)):
        path.write_bytes(invalid)
        with pytest.raises(ValueError):
            PackedNormalizer(path, mmap=True)

    path.write_bytes(data)
    first = PackedNormalizer(path, mmap=True)
    second = PackedNormalizer(path, mmap=True)
    assert first("Kowe") == second("Kowe") == "Kowé"
    del first
    assert second("KOWE") == "KOWÉ"
    del second
    assert path.read_bytes() == data
    path.unlink()


@pytest.mark.parametrize("traditional", [False, True])
@pytest.mark.parametrize("mapped", [False, True])
def test_native_segmentation(tmp_path, traditional, mapped):
    from concurrent.futures import ThreadPoolExecutor

    from transliterasi_jawa.aksara_segment import checksum
    from transliterasi_jawa.experimental import PackedSegmenter

    path = tmp_path / "wacan.bin"
    rows = [(k, 100, True, (100, {k: 100}, [k]), False)
            for k in ("aku", "arep", "tulis", "tulisan")]
    path.write_bytes(pack(checksum(), [], rows, frequency_sum=400, buckets=1))
    reader = PackedSegmenter(path, traditional=traditional, mmap=mapped)
    if not mapped:
        path.unlink()
    assert reader("") == ""
    assert reader("akuarep\r\n😀") == "aku arep\r\n😀"
    expected = "tulissan" if traditional else "tulisan"
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert list(pool.map(reader, ["tulissan"] * 12)) == [expected] * 12


def test_native_segmentation_checks_resources(tmp_path, monkeypatch):
    from transliterasi_jawa import andhahan
    from transliterasi_jawa.aksara_segment import checksum
    from transliterasi_jawa.experimental import PackedSegmenter

    path = tmp_path / "dictionary.bin"
    path.write_bytes(pack(SOURCE, [], [], buckets=1))
    with pytest.raises(ValueError, match="Fingerprint"):
        PackedSegmenter(path)
    with pytest.raises(TypeError, match="traditional"):
        PackedSegmenter(path, traditional="false")

    path.write_bytes(pack(checksum(), [], [], frequency_sum=1, buckets=1))
    monkeypatch.setattr(andhahan, "defaults_header", lambda: "changed")
    with pytest.raises(ValueError, match="JGST defaults"):
        PackedSegmenter(path)
    assert PackedSegmenter(path, traditional=True)("tulissan") == "tulissan"

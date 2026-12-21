"""Word offsets and train/test partitioning when rebuilding the aksara spellings."""

import bz2
import sys
from pathlib import Path

from transliterasi_jawa import to_aksara
from transliterasi_jawa.segment import default_segmenter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import aksara_spellings as spellings  # noqa: E402


def test_readings_keep_source_offsets():
    # The segmenter changes an accent and drops a silent ha. Both still belong in the JGST.
    _, found = spellings.count(to_aksara("kabupatèn iku"))
    assert found == {("kabupatèn", "kabupatén"): 1, ("iku", "hiku"): 1}
    assert spellings.words("ḍéwékéhiku", default_segmenter()) == [
        ("dhèwèké", "ḍéwéké"), ("iku", "hiku")]


def test_hyphen_and_doubled_consonant():
    assert spellings.words("tahuntahun damělliŋ", default_segmenter()) == [
        ("taun", "tahun"), ("taun", "tahun"), ("damel", "daměll"), ("ing", "hiŋ")]


def test_partition_whole_page(tmp_path, monkeypatch):
    text = "ꦲꦤꦲꦶꦏꦶ " * 3000
    path = tmp_path / "pages.xml.bz2"
    xml = f"<page><ns>0</ns><revision><text>{text}</text></revision></page>"
    path.write_bytes(bz2.compress(xml.encode()))
    monkeypatch.setattr(spellings, "held_out", lambda t: t == text)
    chunks = list(spellings.pages(path))
    assert len(chunks) == 2
    assert all(held for held, _ in chunks)
    assert [run for _, piece in chunks for run in spellings.RUN.findall(piece)] == spellings.RUN.findall(text)
    assert "".join(piece for _, piece in chunks) == text


def test_page_partition_reaches_counter():
    text = to_aksara("kabupatèn iku")
    page_held = not spellings.held_out(text)
    held, found = spellings.count_chunk((page_held, text))
    assert held == page_held
    assert found[("kabupatèn", "kabupatén")] == 1

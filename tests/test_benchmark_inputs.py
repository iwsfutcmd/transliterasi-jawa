"""Keep public benchmark inputs stable and distinguish different page partitions."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import benchmark_inputs as inputs  # noqa: E402


def test_public_benchmarks():
    manifest = inputs.load_manifest()
    assert manifest["version"] == 1
    for name in ("review.txt", "wikipedia.txt"):
        inputs.verify(ROOT / "data/eval" / name, manifest["public"][name])
    samples = manifest["samples"]
    inputs.verify(ROOT / "katantra/words/jv/aksara.tsv", samples["chunks-v1"]["training"])
    assert samples["chunks-v1"]["held"] != samples["pages-v1"]["held"]


def test_identity_tracks_order_but_accepts_crlf(tmp_path, monkeypatch):
    path = tmp_path / "held.tsv"
    path.write_bytes(b"one\ntwo\n")
    expected = inputs.fingerprint(path)
    assert expected["records"] == 2
    manifest = {"samples": {"example": {"held": expected}}}
    monkeypatch.setattr(inputs, "load_manifest", lambda: manifest)
    path.write_bytes(b"one\r\ntwo\r\n")
    inputs.verify(path, expected)
    assert inputs.identify_held(path) == {"sample": "example", **expected}
    path.write_bytes(b"two\none\n")
    assert inputs.identify_held(path)["sample"] == "unregistered"
    with pytest.raises(ValueError, match="differs"):
        inputs.verify(path, expected)

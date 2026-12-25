"""Exercise the audit on synthetic pairs, without the private corpus or Node."""

import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("rapidfuzz")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import kaj_conformance as kaj  # noqa: E402


def test_offline_mismatch_levels(tmp_path, monkeypatch, capsys):
    def unexpected(*args):
        pytest.fail("Offline scoring attempted to use an external writer")

    monkeypatch.setattr(kaj, "fetch", unexpected)
    monkeypatch.setattr(kaj, "BennyLin", unexpected)
    examples = tmp_path / "examples.jsonl"
    rows = [
        {"system": "S", "page": 21, "pujl": "ka", "aksara": "ꦑ"},
        {"system": "S", "page": 22, "pujl": "ka", "aksara": "ꦏ꧀ꦏ"},
        {"system": "S", "page": 23, "pujl": "ka", "aksara": "ꦠ"},
    ]
    examples.write_text("# synthetic\n\n" + "\n".join(map(json.dumps, rows)), encoding="utf-8")
    report = tmp_path / "report.json"
    cmd = ["kaj_conformance.py", str(examples), "--ours-only", "--json", str(report), "--show", "3"]

    def run(*options):
        monkeypatch.setattr(sys, "argv", cmd + list(options))
        kaj.main()
        return [line.split()[0] for line in capsys.readouterr().out.splitlines()
                if line.startswith("  #")]

    assert run() == ["#2", "#3"]
    scores = json.loads(report.read_text(encoding="utf-8"))
    assert scores["bennylin sha256"] == {}
    assert set(scores["scores"]) == {"ours"}
    assert scores["scores"]["ours"]["all"]["all aside"] == 2
    assert run("--show-level", "exact") == ["#1", "#2", "#3"]
    assert run("--show-level", "all aside") == ["#3"]
    assert json.loads(report.read_text(encoding="utf-8")) == scores

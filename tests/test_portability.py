"""The Latin-only API and CLI must work in a fresh process without native bindings."""

import os
from pathlib import Path
import subprocess
import sys

import pytest

from transliterasi_jawa import andhahan

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("backend", ["0", "1"])
def test_latin_without_native_imports(backend):
    # Catch even an attempted import that would otherwise be silently swallowed.
    code = """
import sys
class NoEngines:
    def find_spec(self, fullname, path, target=None):
        if fullname in ("icu", "_jawa_icu4x"):
            raise AssertionError(fullname)
sys.meta_path.insert(0, NoEngines())
import transliterasi_jawa as jawa
jawa.Transliterator(orthography="traditional")
engine = jawa.Transliterator(spellings={"opo": "opo"}, readings={"ꦲꦤ": "Anna"})
assert engine.analyze_latin("opo lungo").text == "opo lunga"
assert jawa.normalize("dheweke lungo") == "dhèwèké lunga"
assert jawa.segment("akuharepmangansega") == "aku arep mangan sega"
assert jawa.segment("tulissan") == "tulisan"
assert jawa.segment("tulissan", traditional=True) == "tulissan"
"""
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), TRANSLITERASI_JAWA_ICU4X=backend)
    env.pop("CLDR_RBT", None)
    subprocess.run([sys.executable, "-S", "-c", code], env=env, check=True)


@pytest.mark.parametrize("args, stdin, expected", [
    (["--normalize", "dheweke", "lungo"], "", "dhèwèké lunga\n"),
    (["--latin"], "manganhati\n\ntulissan", "mangan ati\n\ntulisan\n"),
])
def test_latin_cli(args, stdin, expected):
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), PYTHONUTF8="1")
    env.pop("CLDR_RBT", None)
    result = subprocess.run(
        [sys.executable, "-S", "-m", "transliterasi_jawa", *args],
        input=stdin, capture_output=True, encoding="utf-8", env=env, check=True,
    )
    assert result.stdout == expected


def test_changed_rules_use_live_defaults(tmp_path, monkeypatch):
    (tmp_path / f"{andhahan.TO_JGST}.xml").write_text("custom", encoding="utf-8")
    monkeypatch.setattr(andhahan, "TRANSFORMS", tmp_path)
    monkeypatch.setattr(andhahan, "run", lambda transform_id, word: "x" + word)
    assert andhahan._defaults(["aku"]) == {"aku": "xaku"}

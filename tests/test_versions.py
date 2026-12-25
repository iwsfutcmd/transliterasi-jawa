"""The public version report describes actual bindings and portable resource content."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

from transliterasi_jawa import version_info
from transliterasi_jawa._versions import _fingerprint
from transliterasi_jawa.transforms import ICU4X

ROOT = Path(__file__).resolve().parents[1]


def test_version_info():
    info = version_info()
    assert json.loads(json.dumps(info)) == info
    assert info["python_unicode_version"]
    for field in ("code_sha256", "data_sha256", "rules_sha256"):
        assert re.fullmatch("[0-9a-f]{64}", info[field])
    if ICU4X:
        lock = (ROOT / "tools/icu4x/Cargo.lock").read_text(encoding="utf-8")
        versions = re.findall(r'name = "icu_experimental"\nversion = "([^"]+)"', lock)
        assert versions == [info["engine_version"]]
        assert info["backend"] == "ICU4X" and info["pyicu_version"] is None
    else:
        import icu
        assert info["backend"] == "PyICU"
        assert info["engine_version"] == icu.ICU_VERSION
        assert info["pyicu_version"] == icu.VERSION


def test_file_identity(tmp_path):
    first, second = tmp_path / "first", tmp_path / "second"
    first.write_bytes(b"a\nb\n")
    second.write_bytes(b"other")
    initial = _fingerprint([first, second])
    first.write_bytes(b"a\r\nb\r\n")
    assert _fingerprint([second, first]) == initial
    second.write_bytes(b"different")
    assert _fingerprint([first, second]) != initial
    assert _fingerprint([]) is None


def test_report_with_rule_override_and_no_binding(tmp_path):
    folder = tmp_path / "common" / "transforms"
    folder.mkdir(parents=True)
    path = folder / "jv-test.xml"
    path.write_bytes(b"synthetic rules")
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), CLDR_RBT=str(tmp_path),
               TRANSLITERASI_JAWA_ICU4X="1")
    code = """
import json
import transliterasi_jawa as jawa
from transliterasi_jawa.transforms import transform
print(json.dumps(jawa.version_info()))
assert transform.cache_info().currsize == 0
"""
    report = json.loads(subprocess.check_output([sys.executable, "-S", "-c", code], env=env))
    assert report["engine_version"] is None
    assert report["rules_sha256"] == _fingerprint([path])
    assert report["data_sha256"] == version_info()["data_sha256"]

"""Exercise an installed wheel in isolation on each supported build platform."""

import json
import os
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory


def main() -> None:
    os.environ["XDG_CACHE_HOME"] = os.devnull
    assert find_spec("icu") is None, "Use a clean environment without PyICU"

    import transliterasi_jawa as jawa
    from transliterasi_jawa._dictionary import Words
    from transliterasi_jawa.transforms import ICU4X, TRANSFORMS

    assert ICU4X and len(list(TRANSFORMS.glob("jv-*.xml"))) == 7
    assert jawa.normalize("dheweke") == "dhèwèké"
    assert jawa.segment("tulissan") == "tulisan"
    assert "_jawa_icu4x" not in sys.modules
    info = jawa.version_info()
    assert info["package_version"] and info["backend"] == "ICU4X" and info["engine_version"]
    assert all(info[k] for k in ("code_sha256", "rules_sha256", "data_sha256"))
    for traditional in (False, True):
        assert isinstance(jawa.AksaraSegmenter(traditional).words, Words)

    path = Path(__file__).resolve().parents[1] / "tests/fixtures/conformance.json"
    cases = json.loads(path.read_text(encoding="utf-8"))
    for case in cases:
        result = getattr(jawa, case["operation"])(case["input"], **case["settings"])
        assert result == case["expected"], case["id"]
        if case["inverse"]:
            assert getattr(jawa, case["inverse"])(result, **case["settings"]) == case["input"], case["id"]

    with TemporaryDirectory() as tmp:
        for cmd in (["transliterasi-jawa"], [sys.executable, "-I", "-m", "transliterasi_jawa"]):
            result = subprocess.run(cmd, input="ꦲꦶꦏꦶꦲꦤ\n", cwd=tmp, encoding="utf-8",
                                    capture_output=True, check=True)
            assert result.stdout == "iki ana\n", result
    print(f"Installed wheel passed {len(cases)} examples, inverse checks and both CLI entry points")


if __name__ == "__main__":
    main()

"""katantra/ is a copy of parts of iwsfutcmd/katantra: nothing in it is changed here without going back there."""

import runpy
from pathlib import Path

COPY = Path(__file__).resolve().parents[1] / "katantra"


def test_the_copy_is_as_released():
    vendor = runpy.run_path(str(COPY / "vendor.py"))
    assert vendor["main"](["check", str(COPY)]) == 0

"""Exercise generated cases on every installed platform, including known differential seeds."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from fuzz_unicode import KNOWN, check, sample  # noqa: E402


@pytest.mark.parametrize("seed", [*range(32), *KNOWN])
def test_generated_case(seed):
    text, chunks, _, _ = sample(seed)
    assert "".join(chunks) == text
    check(seed)
    if seed in KNOWN:
        scalar = chr(KNOWN[seed])
        assert scalar in text
        check(seed, substitute=scalar)

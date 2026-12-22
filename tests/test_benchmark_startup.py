"""The performance comparison warns on regressions without gating noisy timings."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from benchmark_startup import regressions  # noqa: E402


def test_regression_thresholds():
    baseline = {"operations": {"normalize": {"first_ms": 100, "peak_mib": 50, "warm_us": 10}},
                "wheel_mib": 9}
    assert regressions(baseline, baseline) == []
    current = {"operations": {"normalize": {"first_ms": 130, "peak_mib": 60, "warm_us": 11},
                              "new_operation": {}}, "wheel_mib": 11}
    assert regressions(current, baseline) == [
        "normalize first_ms increased from 100 to 130",
        "normalize peak_mib increased from 50 to 60",
        "Wheel size increased to 11.00 MiB",
    ]

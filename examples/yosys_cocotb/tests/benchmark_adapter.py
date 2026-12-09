"""Select the existing benchmark test for a manifest-driven simulation."""

import os

from .test_ecc import checks_single_error_correction_and_double_error_detection


def benchmark_test(standard_test, *, env_prefix=None):
    baseline = os.environ.get("PARITY_BASELINE") == "1"
    if not baseline and os.environ.get("HARDENING_TECHNIQUE") == "ecc":
        return checks_single_error_correction_and_double_error_detection
    if env_prefix:
        os.environ[f"{env_prefix}_EXPECT_ERROR"] = str(int(not baseline))
        os.environ[f"{env_prefix}_SWEEP"] = "1"
    return standard_test

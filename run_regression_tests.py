"""Run the post-release regression suite in tests/.

These are not teaching fixtures. The twenty shipped labs are preserved byte
for byte and are run by run_python_labs.py; this suite lives alongside them
and adds assertions that the fixtures' own tests do not make -- currently the
reason-code cover for the surviving CR-09-review mutation probe.

The suite is a release gate: it prints a RESULT line and exits non-zero on
any failure, error or unexpected success, so a broken security assertion
fails CI rather than being reported as a skip.
"""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parent
TESTS = ROOT / "tests"

# Raise this when regression cover is added, so a silently empty or partially
# collected run cannot pass as a success.
EXPECTED_TESTS = 9


def main() -> int:
    suite = unittest.defaultTestLoader.discover(str(TESTS), top_level_dir=str(TESTS))
    collected = suite.countTestCases()
    result = unittest.TextTestRunner(verbosity=2, stream=sys.stdout).run(suite)

    problems = []
    if collected != EXPECTED_TESTS:
        problems.append(
            f"collected {collected} tests, expected {EXPECTED_TESTS}"
        )
    if not result.wasSuccessful():
        problems.append(
            f"{len(result.failures)} failures, {len(result.errors)} errors, "
            f"{len(result.unexpectedSuccesses)} unexpected successes"
        )

    if problems:
        print(f"RESULT: regression suite FAILED - {'; '.join(problems)}")
        return 1
    print(f"RESULT {collected}/{EXPECTED_TESTS} PASS regression assertions")
    return 0


if __name__ == "__main__":
    sys.exit(main())

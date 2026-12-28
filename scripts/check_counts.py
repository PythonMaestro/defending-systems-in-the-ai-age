"""Assert the documented companion baselines against the shipped data files.

This checks that the numbers printed in README.md and CHANGELOG.md are the
numbers actually present in the repository's data. It does not run the labs and
does not verify any deployed system; use ``run_python_labs.py`` for execution
evidence.

Exit status is 0 when every baseline matches, 1 otherwise.
"""

from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# baseline name -> (expected value, description)
EXPECTED: dict[str, tuple[int, str]] = {
    "python_programs": (20, "Python teaching programs in labs/"),
    "python_tests": (715, "recorded passing local test methods"),
    "postgresql_checks": (36, "PostgreSQL checks"),
    "postgresql_mutations": (5, "selected policy mutations detected"),
    "threat_families": (40, "mapped threat families"),
    "assessment_scenarios": (373, "proposed assessment scenarios"),
    "requirement_groups": (22, "open requirement groups"),
    "targeted_probes": (39, "selected historical targeted probes"),
    "targeted_probes_detected": (38, "historical probes detected (one survived)"),
}


def _rows(relative_path: str) -> list[dict[str, str]]:
    """Read a repository CSV file as a list of row dictionaries."""
    with (ROOT / relative_path).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def observed() -> dict[str, int]:
    """Compute each baseline from the shipped data files."""
    index = _rows("evidence/V4G3_Local_Test_Index.csv")
    probes = _rows("evidence/V4GA_Targeted_Probe_Index.csv")
    pg_index = _rows("evidence/V4G2_PostgreSQL_Test_Index.csv")
    mutations = (ROOT / "evidence" / "V4G2_PostgreSQL_Mutation_Transcript.txt").read_text(
        encoding="utf-8"
    )

    return {
        "python_programs": len(list((ROOT / "labs").glob("*.py"))),
        "python_tests": sum(int(row["tests_passed"]) for row in index),
        "postgresql_checks": len(pg_index),
        "postgresql_mutations": mutations.count("DETECTED"),
        "threat_families": len(_rows("assessments/V4G4_Threat_Defense_Traceability.csv")),
        "assessment_scenarios": len(_rows("assessments/V4G6_Assessment_Criteria.csv")),
        "requirement_groups": len(_rows("assessments/V4G6_Requirement_Group_Crosswalk.csv")),
        "targeted_probes": len(probes),
        "targeted_probes_detected": sum(
            1 for row in probes if row["result"].strip().upper() == "DETECTED"
        ),
    }


def check_all_open() -> list[str]:
    """Confirm no assessment scenario or requirement group claims completion."""
    problems: list[str] = []

    scenarios = Counter(
        row["status"].strip().upper()
        for row in _rows("assessments/V4G6_Assessment_Criteria.csv")
    )
    if set(scenarios) != {"OPEN"}:
        problems.append(f"assessment scenario statuses are not all OPEN: {dict(scenarios)}")

    groups = Counter(
        row["status"].strip().upper()
        for row in _rows("assessments/V4G6_Requirement_Group_Crosswalk.csv")
    )
    if not set(groups) <= {"OPEN", "OPEN FEATURE GATE"}:
        problems.append(f"requirement group statuses claim completion: {dict(groups)}")

    return problems


def main() -> int:
    """Print every baseline and return a process exit status."""
    actual = observed()
    failures: list[str] = []

    width = max(len(name) for name in EXPECTED)
    for name, (want, description) in EXPECTED.items():
        got = actual[name]
        mark = "ok  " if got == want else "FAIL"
        print(f"{mark} {name:<{width}} expected {want:>4}  observed {got:>4}  ({description})")
        if got != want:
            failures.append(f"{name}: expected {want}, observed {got}")

    for problem in check_all_open():
        print(f"FAIL {problem}")
        failures.append(problem)

    if failures:
        print(f"\n{len(failures)} baseline check(s) failed.", file=sys.stderr)
        return 1

    print("\nAll documented baselines match the shipped data.")
    print("Scenarios and requirement groups are OPEN; these are proposed cases, not passed tests.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

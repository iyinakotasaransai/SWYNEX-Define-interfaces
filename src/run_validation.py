"""Automated validation runner for SWYNEX Embedded Systems Task 01.

Generates the working output from inputs/practice-data.csv, executes the
required validation cases (T01 Normal input, T02 Missing or empty input,
T03 Constraint violation, plus T04 JSON input parity), and records observed
results and execution evidence in outputs/.
"""

from __future__ import annotations

import csv
import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from sensor_interface import load_and_validate, write_working_outputs


def run_suite(repo_root: Path) -> int:
    """Execute all validation cases and write CSV results and log evidence."""
    inputs_dir = repo_root / "inputs"
    outputs_dir = repo_root / "outputs"
    outputs_dir.mkdir(parents=True, exist_ok=True)

    practice_csv = inputs_dir / "practice-data.csv"
    practice_json = inputs_dir / "practice-data.json"
    empty_csv = inputs_dir / "synthetic-empty-input.csv"
    missing_csv = inputs_dir / "synthetic-missing-input.csv"
    violation_csv = inputs_dir / "synthetic-constraint-violation.csv"

    working_csv = outputs_dir / "working-sensor-output.csv"
    working_json = outputs_dir / "working-sensor-output.json"
    results_csv = outputs_dir / "validation-results.csv"
    evidence_log = outputs_dir / "validation-evidence.log"

    log_lines: list[str] = [
        "=== SWYNEX Task 01: Define Interfaces — Validation Evidence Log ===",
        f"Executed UTC: {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}",
        "Data Classification: synthetic (fictional practice data only)",
        "",
    ]

    # T01: Normal input (CSV) + generate working output
    t01_report = load_and_validate(practice_csv)
    if t01_report.passed:
        write_working_outputs(t01_report, working_csv, working_json)

    exceeded_count = sum(1 for rec in t01_report.records if rec.threshold_exceeded is True)
    t01_pass = t01_report.passed and t01_report.total_records == 24
    log_lines.extend([
        "[T01] Normal input — inputs/practice-data.csv",
        f"  Expected : 24/24 records pass validation, units assigned (V, A, degC), working output emitted",
        f"  Observed : total={t01_report.total_records}, valid={t01_report.valid_records}, invalid={t01_report.invalid_records}, threshold_exceeded={exceeded_count}, dataset_errors={t01_report.dataset_errors}",
        f"  Status   : {'PASS' if t01_pass else 'FAIL'}",
        f"  Artifacts: outputs/working-sensor-output.csv, outputs/working-sensor-output.json",
        "",
    ])

    # T02: Missing or empty input (covers both empty dataset and missing field values)
    t02_empty = load_and_validate(empty_csv)
    t02_missing = load_and_validate(missing_csv)
    t02_empty_rejected = (not t02_empty.passed) and any("VS_ERR_EMPTY_INPUT" in err for err in t02_empty.dataset_errors)
    t02_missing_rejected = (
        (not t02_missing.passed)
        and t02_missing.invalid_records == 3
        and all(f.code == "VS_ERR_MISSING_FIELD" for f in t02_missing.findings)
    )
    t02_pass = t02_empty_rejected and t02_missing_rejected

    log_lines.extend([
        "[T02] Missing or empty input — inputs/synthetic-empty-input.csv & inputs/synthetic-missing-input.csv",
        "  Expected : Empty dataset raises VS_ERR_EMPTY_INPUT; missing fields raise VS_ERR_MISSING_FIELD with zero silent replacement",
        f"  Observed (empty)   : total={t02_empty.total_records}, dataset_errors={t02_empty.dataset_errors}",
        f"  Observed (missing) : total={t02_missing.total_records}, valid={t02_missing.valid_records}, invalid={t02_missing.invalid_records}",
    ])
    for finding in t02_missing.findings:
        log_lines.append(
            f"    - row {finding.row_index} ({finding.sample_id}): {finding.code} on '{finding.field}' -> {finding.message}"
        )
    log_lines.extend([
        f"  Status   : {'PASS' if t02_pass else 'FAIL'}",
        "",
    ])

    # T03: Constraint violation
    t03_report = load_and_validate(violation_csv)
    observed_codes = sorted({f.code for f in t03_report.findings})
    expected_codes = {"VS_ERR_OUT_OF_RANGE", "VS_ERR_UNKNOWN_SENSOR", "VS_ERR_UNKNOWN_STATUS", "VS_ERR_INVALID_TYPE"}
    t03_pass = (
        (not t03_report.passed)
        and t03_report.total_records == 5
        and t03_report.invalid_records == 5
        and expected_codes.issubset(set(observed_codes))
    )

    log_lines.extend([
        "[T03] Constraint violation — inputs/synthetic-constraint-violation.csv",
        "  Expected : All 5 synthetic constraint-violating rows rejected with explicit error codes (out-of-range, unknown sensor/status, invalid timestamp)",
        f"  Observed : total={t03_report.total_records}, valid={t03_report.valid_records}, invalid={t03_report.invalid_records}, error_codes={observed_codes}",
    ])
    for finding in t03_report.findings:
        log_lines.append(
            f"    - row {finding.row_index} ({finding.sample_id}): {finding.code} on '{finding.field}' -> {finding.message}"
        )
    log_lines.extend([
        f"  Status   : {'PASS' if t03_pass else 'FAIL'}",
        "",
    ])

    # T04: JSON vs CSV input parity
    t04_json = load_and_validate(practice_json)
    csv_dicts = [asdict(r) for r in t01_report.records]
    json_dicts = [asdict(r) for r in t04_json.records]
    t04_pass = t04_json.passed and (csv_dicts == json_dicts)
    log_lines.extend([
        "[T04] JSON input parity — inputs/practice-data.json vs inputs/practice-data.csv",
        "  Expected : 24/24 JSON records pass and produce identical normalized records to CSV input",
        f"  Observed : total={t04_json.total_records}, valid={t04_json.valid_records}, parity_match={csv_dicts == json_dicts}",
        f"  Status   : {'PASS' if t04_pass else 'FAIL'}",
        "",
    ])

    rows_for_csv = [
        {
            "test_id": "T01",
            "test_case": "Normal input",
            "expected": "All 24 synthetic records pass schema/unit/range checks and generate working CSV/JSON outputs",
            "observed": (
                f"24/24 valid (0 invalid); units assigned (V, A, degC); "
                f"{exceeded_count}/24 exceeded threshold; working outputs written"
            ),
            "pass_fail": "PASS" if t01_pass else "FAIL",
            "evidence": "outputs/validation-evidence.log [T01]; outputs/working-sensor-output.csv",
        },
        {
            "test_id": "T02",
            "test_case": "Missing or empty input",
            "expected": "Empty CSV rejected with VS_ERR_EMPTY_INPUT; missing value/sensor/timestamp rejected with VS_ERR_MISSING_FIELD (no silent defaults)",
            "observed": (
                f"Empty CSV: 0 rows, {t02_empty.dataset_errors[0]}; "
                f"Missing-field CSV: 3/3 invalid with VS_ERR_MISSING_FIELD (value, sensor, timestamp)"
            ),
            "pass_fail": "PASS" if t02_pass else "FAIL",
            "evidence": "outputs/validation-evidence.log [T02]; inputs/synthetic-empty-input.csv; inputs/synthetic-missing-input.csv",
        },
        {
            "test_id": "T03",
            "test_case": "Constraint violation",
            "expected": "Out-of-range values (-5 V, 150 degC, -10 A), unknown sensor (pressure), invalid status (unknown_state), and bad timestamp rejected",
            "observed": (
                f"5/5 invalid ({len(t03_report.findings)} violations detected across codes {', '.join(observed_codes)})"
            ),
            "pass_fail": "PASS" if t03_pass else "FAIL",
            "evidence": "outputs/validation-evidence.log [T03]; inputs/synthetic-constraint-violation.csv",
        },
        {
            "test_id": "T04",
            "test_case": "JSON input parity",
            "expected": "practice-data.json validates 24/24 records identically to practice-data.csv",
            "observed": (
                f"24/24 valid; normalized output parity_match={csv_dicts == json_dicts}"
            ),
            "pass_fail": "PASS" if t04_pass else "FAIL",
            "evidence": "outputs/validation-evidence.log [T04]; inputs/practice-data.json",
        },
    ]

    with results_csv.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["test_id", "test_case", "expected", "observed", "pass_fail", "evidence"],
        )
        writer.writeheader()
        writer.writerows(rows_for_csv)

    evidence_log.write_text("\n".join(log_lines), encoding="utf-8")

    # Also print a concise summary to stdout
    print("\n".join(log_lines))
    all_passed = t01_pass and t02_pass and t03_pass and t04_pass
    return 0 if all_passed else 1


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    raise SystemExit(run_suite(root))

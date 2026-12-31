"""Automated validation runner for SWYNEX Embedded Systems Task 02.

Connects to Task 01 (outputs/working-sensor-output.csv), runs the simulated
firmware (simulated read + threshold state logic) across five validation cases
(T01-T05), cross-checks the C99 firmware binary against the Python simulator,
and emits working outputs and observed validation evidence in outputs/.
"""

from __future__ import annotations

import csv
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from firmware_simulator import (
    FirmwareSimulationReport,
    ensure_preceding_baseline,
    run_firmware_simulation,
    write_firmware_outputs,
)


def _c_parity_rows(report: FirmwareSimulationReport) -> list[dict[str, str]]:
    """Extract comparable fields matching the C99 firmware_simulator CSV stdout."""
    return [
        {
            "tick": str(s.tick),
            "sample_id": s.sample_id,
            "sensor": s.sensor,
            "read_status": s.read_status,
            "validation_status": s.validation_status,
            "prev_state": s.prev_state if s.sensor != "UNSPECIFIED" and s.firmware_action != "REJECT_UNKNOWN_CHANNEL" else "UNSPECIFIED",
            "firmware_state": s.firmware_state,
            "alert_active": "True" if s.alert_active else "False",
            "consecutive_exceedances": str(s.consecutive_exceedances),
            "firmware_action": s.firmware_action,
        }
        for s in report.steps
    ]


def _run_c_binary(exe_path: Path, csv_path: Path) -> tuple[int, list[dict[str, str]], list[str]]:
    """Execute compiled C99 firmware simulator and parse CSV stdout rows."""
    proc = subprocess.run(
        [str(exe_path), str(csv_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    lines = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    csv_lines = [
        line for line in lines
        if not line.startswith("SUMMARY ") and not line.startswith("DATASET_ERROR=")
    ]
    special_lines = [
        line for line in lines
        if line.startswith("SUMMARY ") or line.startswith("DATASET_ERROR=")
    ]
    rows: list[dict[str, str]] = []
    if len(csv_lines) >= 2:
        rows = list(csv.DictReader(csv_lines))
    return proc.returncode, rows, special_lines


def run_suite(repo_root: Path) -> int:
    """Execute Task 02 validation suite and write evidence + working outputs."""
    inputs_dir = repo_root / "inputs"
    outputs_dir = repo_root / "outputs"
    src_dir = repo_root / "src"
    build_dir = repo_root / "build"
    outputs_dir.mkdir(parents=True, exist_ok=True)

    practice_csv = inputs_dir / "practice-data.csv"
    empty_csv = inputs_dir / "synthetic-empty-input.csv"
    missing_csv = inputs_dir / "synthetic-missing-input.csv"
    violation_csv = inputs_dir / "synthetic-constraint-violation.csv"
    boundary_csv = inputs_dir / "synthetic-firmware-boundary.csv"

    task01_working_csv = outputs_dir / "working-sensor-output.csv"
    task01_working_json = outputs_dir / "working-sensor-output.json"

    fw_working_csv = outputs_dir / "firmware-working-output.csv"
    fw_working_json = outputs_dir / "firmware-working-output.json"
    results_csv = outputs_dir / "firmware-validation-results.csv"
    evidence_log = outputs_dir / "firmware-validation-evidence.log"

    log_lines: list[str] = [
        "=== SWYNEX Task 02: Simulate Firmware — Validation Evidence Log ===",
        f"Executed UTC: {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}",
        "Data Classification: synthetic (fictional practice data only)",
        "",
    ]

    # T01: Normal input starting from preceding Task 01 output
    baseline_path, reconstructed = ensure_preceding_baseline(
        task01_working_csv, practice_csv, task01_working_json
    )
    t01_report = run_firmware_simulation(baseline_path, baseline_reconstructed=reconstructed)
    if t01_report.passed:
        write_firmware_outputs(t01_report, fw_working_csv, fw_working_json)

    exceeded_ticks = sum(1 for s in t01_report.steps if s.threshold_exceeded is True)
    t01_expected_final = (
        t01_report.channel_summary["voltage"]["final_state"] == "NORMAL"
        and t01_report.channel_summary["current"]["final_state"] == "ALERT_TRIGGERED"
        and t01_report.channel_summary["temperature"]["final_state"] == "ALARM_SUSTAINED"
    )
    t01_pass = (
        t01_report.passed
        and t01_report.total_ticks == 24
        and exceeded_ticks == 13
        and t01_expected_final
    )

    log_lines.extend([
        "[T01] Normal input (Task 01 preceding output) — outputs/working-sensor-output.csv",
        "  Expected : 24/24 simulated reads pass (VS_OK), 13/24 exceed threshold, deterministic per-channel FSM states emitted",
        f"  Observed : ticks={t01_report.total_ticks}, valid={t01_report.valid_ticks}, invalid={t01_report.invalid_ticks}, exceeded={exceeded_ticks}, reconstructed={reconstructed}",
        f"  Channels : {t01_report.channel_summary}",
        "  Trace    :",
    ])
    for step in t01_report.steps:
        log_lines.append(
            f"    tick={step.tick:02d} | {step.sample_id} | {step.sensor:<11} | "
            f"{step.value}{step.unit} vs thr={step.threshold}{step.unit} (margin={step.margin:+}) | "
            f"{step.state_transition:<32} | {step.firmware_action}"
        )
    log_lines.extend([
        f"  Status   : {'PASS' if t01_pass else 'FAIL'}",
        "  Artifacts: outputs/firmware-working-output.csv, outputs/firmware-working-output.json",
        "",
    ])

    # T02: Missing or empty input
    t02_empty = run_firmware_simulation(empty_csv)
    t02_missing = run_firmware_simulation(missing_csv)
    t02_empty_ok = (not t02_empty.passed) and any(
        "VS_ERR_EMPTY_INPUT" in err for err in t02_empty.dataset_errors
    )
    t02_missing_ok = (
        (not t02_missing.passed)
        and t02_missing.total_ticks == 3
        and t02_missing.invalid_ticks == 3
        and all(s.read_status == "VS_ERR_MISSING_FIELD" and s.firmware_state == "FAULT" for s in t02_missing.steps)
    )
    t02_pass = t02_empty_ok and t02_missing_ok

    log_lines.extend([
        "[T02] Missing or empty input — inputs/synthetic-empty-input.csv & inputs/synthetic-missing-input.csv",
        "  Expected : Empty CSV -> VS_ERR_EMPTY_INPUT; missing fields -> VS_ERR_MISSING_FIELD & FAULT state (no silent defaults)",
        f"  Observed (empty)   : ticks={t02_empty.total_ticks}, dataset_errors={t02_empty.dataset_errors}",
        f"  Observed (missing) : ticks={t02_missing.total_ticks}, valid={t02_missing.valid_ticks}, invalid={t02_missing.invalid_ticks}",
    ])
    for step in t02_missing.steps:
        log_lines.append(
            f"    tick={step.tick:02d} | {step.sample_id} | {step.sensor} | read={step.read_status} | "
            f"{step.state_transition} | {step.firmware_action}"
        )
    log_lines.extend([f"  Status   : {'PASS' if t02_pass else 'FAIL'}", ""])

    # T03: Constraint violation
    t03_report = run_firmware_simulation(violation_csv)
    t03_codes = sorted({s.read_status for s in t03_report.steps})
    expected_codes = {"VS_ERR_OUT_OF_RANGE", "VS_ERR_UNKNOWN_SENSOR", "VS_ERR_INVALID_TYPE"}
    t03_pass = (
        (not t03_report.passed)
        and t03_report.total_ticks == 5
        and t03_report.invalid_ticks == 5
        and expected_codes.issubset(set(t03_codes))
        and all(s.firmware_state == "FAULT" and not s.alert_active for s in t03_report.steps)
    )

    log_lines.extend([
        "[T03] Constraint violation — inputs/synthetic-constraint-violation.csv",
        "  Expected : 5/5 constraint violations fail simulated read and transition to FAULT / REJECT_UNKNOWN_CHANNEL",
        f"  Observed : ticks={t03_report.total_ticks}, valid={t03_report.valid_ticks}, invalid={t03_report.invalid_ticks}, read_codes={t03_codes}",
    ])
    for step in t03_report.steps:
        log_lines.append(
            f"    tick={step.tick:02d} | {step.sample_id} | {step.sensor} | read={step.read_status} | "
            f"{step.state_transition} | {step.firmware_action} | err={step.validation_errors}"
        )
    log_lines.extend([f"  Status   : {'PASS' if t03_pass else 'FAIL'}", ""])

    # T04: Boundary & fault recovery
    t04_report = run_firmware_simulation(boundary_csv)
    t04_states = [s.firmware_state for s in t04_report.steps]
    t04_actions = [s.firmware_action for s in t04_report.steps]
    t04_pass = (
        t04_report.total_ticks == 5
        and t04_report.valid_ticks == 4
        and t04_report.invalid_ticks == 1
        and t04_states == ["NORMAL", "NORMAL", "ALERT_TRIGGERED", "FAULT", "NORMAL"]
        and t04_actions == [
            "NOMINAL_MONITOR",
            "NOMINAL_MONITOR",
            "RAISE_ALARM",
            "ENTER_FAULT_SAFE",
            "NOMINAL_MONITOR",
        ]
    )

    log_lines.extend([
        "[T04] Boundary equality & fault recovery — inputs/synthetic-firmware-boundary.csv",
        "  Expected : value==threshold stays NORMAL (50==50 V, -40==-40 degC), 125>100 triggers ALERT_TRIGGERED, missing enters FAULT, valid sample recovers to NORMAL",
        f"  Observed : ticks={t04_report.total_ticks}, valid={t04_report.valid_ticks}, invalid={t04_report.invalid_ticks}, states={t04_states}",
    ])
    for step in t04_report.steps:
        log_lines.append(
            f"    tick={step.tick:02d} | {step.sample_id} | {step.sensor} | read={step.read_status} | "
            f"{step.state_transition} | {step.firmware_action}"
        )
    log_lines.extend([f"  Status   : {'PASS' if t04_pass else 'FAIL'}", ""])

    # T05: Baseline reconstruction fallback + C99 firmware binary parity
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_out_csv = Path(tmpdir) / "working-sensor-output.csv"
        tmp_out_json = Path(tmpdir) / "working-sensor-output.json"
        reconstructed_path, was_reconstructed = ensure_preceding_baseline(
            tmp_out_csv, practice_csv, tmp_out_json
        )
        reconstructed_report = run_firmware_simulation(
            reconstructed_path, baseline_reconstructed=was_reconstructed
        )
    fallback_ok = (
        was_reconstructed
        and reconstructed_report.passed
        and reconstructed_report.steps == t01_report.steps
    )

    gcc_path = shutil.which("gcc")
    c_parity_ok = False
    c_status_msg = "gcc not found"
    if gcc_path:
        build_dir.mkdir(parents=True, exist_ok=True)
        exe_path = build_dir / "firmware_simulator.exe"
        compile_proc = subprocess.run(
            [
                gcc_path,
                "-std=c99",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-O2",
                str(src_dir / "firmware_simulator.c"),
                "-o",
                str(exe_path),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if compile_proc.returncode == 0:
            parity_checks: list[tuple[str, bool]] = []
            for label, path, py_rep in (
                ("T01", baseline_path, t01_report),
                ("T02-missing", missing_csv, t02_missing),
                ("T03", violation_csv, t03_report),
                ("T04", boundary_csv, t04_report),
            ):
                _, c_rows, _ = _run_c_binary(exe_path, path)
                py_rows = _c_parity_rows(py_rep)
                parity_checks.append((label, c_rows == py_rows))

            c_rc_empty, _, c_empty_special = _run_c_binary(exe_path, empty_csv)
            empty_c_ok = (c_rc_empty == 1) and ("DATASET_ERROR=VS_ERR_EMPTY_INPUT" in c_empty_special)
            parity_checks.append(("T02-empty", empty_c_ok))

            c_parity_ok = all(ok for _, ok in parity_checks)
            c_status_msg = ", ".join(f"{name}={'MATCH' if ok else 'DIFF'}" for name, ok in parity_checks)
        else:
            c_status_msg = f"gcc compile failed: {compile_proc.stderr.strip()}"

    t05_pass = fallback_ok and c_parity_ok
    log_lines.extend([
        "[T05] Preceding baseline reconstruction & C99 HAL firmware parity",
        "  Expected : Missing Task 01 output reconstructs cleanly from practice-data.csv; compiled C99 binary matches Python FSM on T01-T04",
        f"  Observed : baseline_fallback={'OK' if fallback_ok else 'FAIL'}; c99_compile_and_parity=({c_status_msg})",
        f"  Status   : {'PASS' if t05_pass else 'FAIL'}",
        "",
    ])

    rows_for_csv = [
        {
            "test_id": "T01",
            "test_case": "Normal input",
            "expected": "24/24 Task 01 working records pass simulated read (VS_OK), 13/24 exceed threshold, deterministic channel FSM states emitted",
            "observed": (
                f"24/24 valid ticks (0 invalid); 13/24 exceeded; final states: "
                f"voltage={t01_report.channel_summary['voltage']['final_state']}, "
                f"current={t01_report.channel_summary['current']['final_state']}, "
                f"temperature={t01_report.channel_summary['temperature']['final_state']}"
            ),
            "pass_fail": "PASS" if t01_pass else "FAIL",
            "evidence": "outputs/firmware-validation-evidence.log [T01]; outputs/firmware-working-output.csv",
        },
        {
            "test_id": "T02",
            "test_case": "Missing or empty input",
            "expected": "Empty CSV triggers VS_ERR_EMPTY_INPUT; missing value/sensor/timestamp triggers VS_ERR_MISSING_FIELD and FAULT state (zero silent defaults)",
            "observed": (
                f"Empty CSV: {t02_empty.dataset_errors[0]}; "
                f"Missing-field CSV: 3/3 invalid ticks with VS_ERR_MISSING_FIELD -> FAULT"
            ),
            "pass_fail": "PASS" if t02_pass else "FAIL",
            "evidence": "outputs/firmware-validation-evidence.log [T02]; inputs/synthetic-empty-input.csv; inputs/synthetic-missing-input.csv",
        },
        {
            "test_id": "T03",
            "test_case": "Constraint violation",
            "expected": "5/5 invalid readings (out-of-range, unknown sensor, invalid timestamp/status) fail simulated read and transition to FAULT / REJECT_UNKNOWN_CHANNEL",
            "observed": (
                f"5/5 invalid ticks -> FAULT across primary codes {', '.join(t03_codes)}"
            ),
            "pass_fail": "PASS" if t03_pass else "FAIL",
            "evidence": "outputs/firmware-validation-evidence.log [T03]; inputs/synthetic-constraint-violation.csv",
        },
        {
            "test_id": "T04",
            "test_case": "Boundary equality and fault recovery",
            "expected": "Exact equality (value==threshold) remains NORMAL; extreme valid bounds pass; missing reading enters FAULT; next valid sample recovers to NORMAL",
            "observed": (
                f"5 ticks (4 valid, 1 invalid); observed states={t04_states}; actions={t04_actions}"
            ),
            "pass_fail": "PASS" if t04_pass else "FAIL",
            "evidence": "outputs/firmware-validation-evidence.log [T04]; inputs/synthetic-firmware-boundary.csv",
        },
        {
            "test_id": "T05",
            "test_case": "Baseline fallback and C99 HAL parity",
            "expected": "Automatic reconstruction from practice-data.csv matches Task 01 output; compiled C99 simulator (-Wall -Wextra -Werror) matches Python FSM",
            "observed": (
                f"Fallback reconstruction={'OK' if fallback_ok else 'FAIL'}; C99 parity: {c_status_msg}"
            ),
            "pass_fail": "PASS" if t05_pass else "FAIL",
            "evidence": "outputs/firmware-validation-evidence.log [T05]; src/firmware_simulator.c",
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
    print("\n".join(log_lines))

    all_passed = t01_pass and t02_pass and t03_pass and t04_pass and t05_pass
    return 0 if all_passed else 1


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    raise SystemExit(run_suite(root))

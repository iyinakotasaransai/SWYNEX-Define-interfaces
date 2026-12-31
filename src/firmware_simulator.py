"""Simulated Sensor Monitor Firmware Engine for SWYNEX Task 02.

Connects directly to Task 01 (Define Interfaces):
- Consumes Task 01's working output (outputs/working-sensor-output.csv) as its
  primary input stream, and automatically reconstructs a baseline from
  inputs/practice-data.csv if Task 01 output is unavailable.
- Reuses Task 01's strict validation rules from src/sensor_interface.py
  (no silent missing-value replacement; physical bounds for V, A, degC).
- Implements simulated bus read (simulated_read) and deterministic per-channel
  threshold state machine logic (INIT, NORMAL, ALERT_TRIGGERED,
  ALARM_SUSTAINED, RECOVERED, FAULT).
"""

from __future__ import annotations

import csv
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from sensor_interface import (
    REQUIRED_FIELDS,
    SENSOR_SPECS,
    NormalizedRecord,
    ValidationFinding,
    ValidationReport,
    _format_number,
    load_and_validate,
    write_working_outputs,
)


@dataclass
class ChannelContext:
    """Mutable per-channel firmware state machine context."""

    sensor: str
    state: str = "INIT"
    read_count: int = 0
    exceedance_count: int = 0
    consecutive_exceedances: int = 0
    fault_count: int = 0
    alert_active: bool = False


@dataclass(frozen=True)
class FirmwareStepRecord:
    """Single firmware simulation tick output preserving original + Task 01 fields."""

    tick: int
    sample_id: str
    timestamp: str
    sensor: str
    value: float | int | str
    threshold: float | int | str
    status: str
    unit: str
    threshold_exceeded: bool | str
    margin: float | int | str
    prev_state: str
    firmware_state: str
    state_transition: str
    alert_active: bool
    consecutive_exceedances: int
    firmware_action: str
    read_status: str
    validation_status: str
    validation_errors: str
    data_classification: str = "synthetic"


@dataclass
class FirmwareSimulationReport:
    """Complete simulation transcript and channel summary for an input source."""

    source_file: str
    baseline_reconstructed: bool
    total_ticks: int
    valid_ticks: int
    invalid_ticks: int
    dataset_errors: list[str]
    findings: list[ValidationFinding]
    steps: list[FirmwareStepRecord]
    channel_summary: dict[str, dict[str, Any]]

    @property
    def passed(self) -> bool:
        """Return True when >=1 tick ran with zero dataset or record errors."""
        return (
            self.total_ticks > 0
            and not self.dataset_errors
            and self.invalid_ticks == 0
        )


def ensure_preceding_baseline(
    preceding_output_csv: Path,
    raw_practice_csv: Path,
    preceding_output_json: Path | None = None,
) -> tuple[Path, bool]:
    """Use Task 01 output if present; otherwise reconstruct baseline from practice-data.csv."""
    if preceding_output_csv.exists() and preceding_output_csv.stat().st_size > 0:
        return preceding_output_csv, False

    baseline_report = load_and_validate(raw_practice_csv)
    if not baseline_report.passed:
        raise RuntimeError(
            f"Cannot reconstruct baseline from {raw_practice_csv}: {baseline_report.dataset_errors}"
        )
    json_target = preceding_output_json or preceding_output_csv.with_suffix(".json")
    write_working_outputs(baseline_report, preceding_output_csv, json_target)
    return preceding_output_csv, True


def _primary_error_code(findings: list[ValidationFinding]) -> str:
    """Return deterministic primary error code matching C99 vs_validate_sample precedence."""
    codes = {f.code for f in findings}
    for candidate in (
        "VS_ERR_MISSING_FIELD",
        "VS_ERR_INVALID_TYPE",
        "VS_ERR_UNKNOWN_SENSOR",
        "VS_ERR_UNKNOWN_STATUS",
        "VS_ERR_OUT_OF_RANGE",
    ):
        if candidate in codes:
            return candidate
    return findings[0].code if findings else "VS_OK"


class FirmwareSimulator:
    """Simulated embedded sensor monitor firmware with read + threshold FSM."""

    def __init__(self) -> None:
        self.tick: int = 0
        self.channels: dict[str, ChannelContext] = {
            name: ChannelContext(sensor=name) for name in SENSOR_SPECS
        }

    def simulated_read(
        self,
        record: NormalizedRecord,
        row_findings: list[ValidationFinding],
    ) -> tuple[bool, str]:
        """Simulate a virtual sensor bus read from a validated/raw record."""
        if row_findings or record.validation_status != "VALID":
            return False, _primary_error_code(row_findings)
        return True, "VS_OK"

    def step(
        self,
        record: NormalizedRecord,
        row_findings: list[ValidationFinding],
    ) -> FirmwareStepRecord:
        """Advance firmware by one tick: simulated read -> threshold state logic."""
        self.tick += 1
        read_ok, read_status = self.simulated_read(record, row_findings)

        if not read_ok:
            if record.sensor in self.channels:
                ch = self.channels[record.sensor]
                prev_state = ch.state
                ch.state = "FAULT"
                ch.consecutive_exceedances = 0
                ch.fault_count += 1
                ch.alert_active = False
                next_state = "FAULT"
                action = "ENTER_FAULT_SAFE"
            else:
                prev_state = "UNSPECIFIED"
                next_state = "FAULT"
                action = "REJECT_UNKNOWN_CHANNEL"

            return FirmwareStepRecord(
                tick=self.tick,
                sample_id=record.sample_id or "<EMPTY>",
                timestamp=record.timestamp,
                sensor=record.sensor or "UNSPECIFIED",
                value=record.value,
                threshold=record.threshold,
                status=record.status,
                unit=record.unit,
                threshold_exceeded="INVALID",
                margin="INVALID",
                prev_state=prev_state,
                firmware_state=next_state,
                state_transition=f"{prev_state} -> {next_state}",
                alert_active=False,
                consecutive_exceedances=0,
                firmware_action=action,
                read_status=read_status,
                validation_status=record.validation_status,
                validation_errors=record.validation_errors,
            )

        ch = self.channels[record.sensor]
        prev_state = ch.state
        ch.read_count += 1

        val = float(record.value)
        thr = float(record.threshold)
        exceeded = bool(record.threshold_exceeded)
        margin_val = _format_number(round(val - thr, 6))

        if exceeded:
            ch.consecutive_exceedances += 1
            ch.exceedance_count += 1
            if prev_state in ("ALERT_TRIGGERED", "ALARM_SUSTAINED"):
                ch.state = "ALARM_SUSTAINED"
                action = "HOLD_ALARM"
            else:
                ch.state = "ALERT_TRIGGERED"
                action = "RAISE_ALARM"
            ch.alert_active = True
        else:
            ch.consecutive_exceedances = 0
            if prev_state in ("ALERT_TRIGGERED", "ALARM_SUSTAINED"):
                ch.state = "RECOVERED"
                action = "CLEAR_ALARM"
            else:
                ch.state = "NORMAL"
                action = "NOMINAL_MONITOR"
            ch.alert_active = False

        return FirmwareStepRecord(
            tick=self.tick,
            sample_id=record.sample_id,
            timestamp=record.timestamp,
            sensor=record.sensor,
            value=record.value,
            threshold=record.threshold,
            status=record.status,
            unit=record.unit,
            threshold_exceeded=exceeded,
            margin=margin_val,
            prev_state=prev_state,
            firmware_state=ch.state,
            state_transition=f"{prev_state} -> {ch.state}",
            alert_active=ch.alert_active,
            consecutive_exceedances=ch.consecutive_exceedances,
            firmware_action=action,
            read_status="VS_OK",
            validation_status=record.validation_status,
            validation_errors=record.validation_errors,
        )


def _check_preceding_unit_consistency(input_path: Path, report: ValidationReport) -> None:
    """Verify Task 01 'unit' column (if present in working output) matches spec."""
    if input_path.suffix.lower() != ".csv" or not input_path.exists():
        return
    with input_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None or "unit" not in reader.fieldnames:
            return
        for idx, row in enumerate(reader, start=1):
            sensor = (row.get("sensor") or "").strip()
            unit = (row.get("unit") or "").strip()
            spec = SENSOR_SPECS.get(sensor)
            if spec is not None and unit != spec.unit:
                report.dataset_errors.append(
                    f"VS_ERR_SCHEMA_MISMATCH: Row {idx} unit '{unit}' != expected '{spec.unit}'"
                )


def run_firmware_simulation(
    input_path: Path,
    baseline_reconstructed: bool = False,
) -> FirmwareSimulationReport:
    """Load an input dataset, validate strictly, and run the firmware FSM."""
    validation_report = load_and_validate(input_path)
    _check_preceding_unit_consistency(input_path, validation_report)

    findings_by_row: dict[int, list[ValidationFinding]] = {}
    for finding in validation_report.findings:
        findings_by_row.setdefault(finding.row_index, []).append(finding)

    sim = FirmwareSimulator()
    steps: list[FirmwareStepRecord] = []

    for idx, rec in enumerate(validation_report.records, start=1):
        row_findings = findings_by_row.get(idx, [])
        steps.append(sim.step(rec, row_findings))

    valid_ticks = sum(1 for s in steps if s.validation_status == "VALID")
    invalid_ticks = len(steps) - valid_ticks

    channel_summary = {
        name: {
            "final_state": ctx.state,
            "read_count": ctx.read_count,
            "exceedance_count": ctx.exceedance_count,
            "consecutive_exceedances": ctx.consecutive_exceedances,
            "fault_count": ctx.fault_count,
            "alert_active": ctx.alert_active,
        }
        for name, ctx in sim.channels.items()
    }

    return FirmwareSimulationReport(
        source_file=str(input_path),
        baseline_reconstructed=baseline_reconstructed,
        total_ticks=len(steps),
        valid_ticks=valid_ticks,
        invalid_ticks=invalid_ticks,
        dataset_errors=validation_report.dataset_errors,
        findings=validation_report.findings,
        steps=steps,
        channel_summary=channel_summary,
    )


def write_firmware_outputs(
    sim_report: FirmwareSimulationReport,
    csv_out: Path,
    json_out: Path,
) -> None:
    """Write Task 02 firmware working outputs (CSV and JSON) separately from inputs."""
    csv_out.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "tick",
        "sample_id",
        "timestamp",
        "sensor",
        "value",
        "threshold",
        "status",
        "unit",
        "threshold_exceeded",
        "margin",
        "prev_state",
        "firmware_state",
        "state_transition",
        "alert_active",
        "consecutive_exceedances",
        "firmware_action",
        "read_status",
        "validation_status",
        "validation_errors",
        "data_classification",
    ]
    with csv_out.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for step in sim_report.steps:
            writer.writerow(asdict(step))

    payload = {
        "task_id": "SWYNEX-EMB-V2-TASK02",
        "preceding_task_input": sim_report.source_file.replace("\\", "/"),
        "baseline_reconstructed": sim_report.baseline_reconstructed,
        "data_classification": "synthetic",
        "summary": {
            "total_ticks": sim_report.total_ticks,
            "valid_ticks": sim_report.valid_ticks,
            "invalid_ticks": sim_report.invalid_ticks,
            "channel_summary": sim_report.channel_summary,
        },
        "steps": [asdict(step) for step in sim_report.steps],
    }
    json_out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

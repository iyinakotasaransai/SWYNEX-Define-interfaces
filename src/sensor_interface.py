"""Virtual Sensor Interface implementation and validator for SWYNEX Task 01.

Implements the contract documented in interface-spec.md and interface/virtual_sensor.h:
- Preserves original 6 input fields (sample_id, timestamp, sensor, value, threshold, status)
- Assigns deterministic engineering units per sensor channel (V, A, degC)
- Never silently replaces missing or empty values
- Rejects schema mismatches, unknown enums, malformed timestamps, and out-of-range values
"""

from __future__ import annotations

import csv
import json
import math
import re
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

REQUIRED_FIELDS: tuple[str, ...] = (
    "sample_id",
    "timestamp",
    "sensor",
    "value",
    "threshold",
    "status",
)

ALLOWED_STATUSES: frozenset[str] = frozenset({"open", "pending", "closed"})
SAMPLE_ID_PATTERN = re.compile(r"^(SAMPLE|SYNTH-[A-Z]+)-\d{4}$")
TIMESTAMP_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


@dataclass(frozen=True)
class ChannelSpec:
    """Physical unit and constraint bounds for a virtual sensor channel."""

    sensor: str
    unit: str
    quantity: str
    value_min: float
    value_max: float
    threshold_min: float
    threshold_min_exclusive: bool
    threshold_max: float
    resolution: float


SENSOR_SPECS: dict[str, ChannelSpec] = {
    "voltage": ChannelSpec(
        sensor="voltage",
        unit="V",
        quantity="DC Bus Voltage",
        value_min=0.0,
        value_max=100.0,
        threshold_min=0.0,
        threshold_min_exclusive=True,
        threshold_max=100.0,
        resolution=0.01,
    ),
    "current": ChannelSpec(
        sensor="current",
        unit="A",
        quantity="DC Load Current",
        value_min=0.0,
        value_max=100.0,
        threshold_min=0.0,
        threshold_min_exclusive=True,
        threshold_max=100.0,
        resolution=0.01,
    ),
    "temperature": ChannelSpec(
        sensor="temperature",
        unit="degC",
        quantity="Module Temperature",
        value_min=-40.0,
        value_max=125.0,
        threshold_min=-40.0,
        threshold_min_exclusive=False,
        threshold_max=125.0,
        resolution=0.1,
    ),
}


@dataclass(frozen=True)
class ValidationFinding:
    """Single validation failure with explicit error code and message."""

    row_index: int
    sample_id: str
    code: str
    field: str
    message: str


@dataclass(frozen=True)
class NormalizedRecord:
    """Working output record preserving original fields plus interface metadata."""

    sample_id: str
    timestamp: str
    sensor: str
    value: float | str
    threshold: float | str
    status: str
    unit: str
    threshold_exceeded: bool | str
    validation_status: str
    validation_errors: str
    data_classification: str = "synthetic"


@dataclass
class ValidationReport:
    """Aggregate result of validating an input file against the interface spec."""

    source_file: str
    total_records: int
    valid_records: int
    invalid_records: int
    dataset_errors: list[str]
    findings: list[ValidationFinding]
    records: list[NormalizedRecord]

    @property
    def passed(self) -> bool:
        """Return True only when dataset has >=1 record and zero errors."""
        return (
            self.total_records > 0
            and not self.dataset_errors
            and self.invalid_records == 0
        )


def _is_missing(raw: Any) -> bool:
    """Return True if a value is None, empty string, or whitespace-only."""
    if raw is None:
        return True
    if isinstance(raw, str):
        return raw.strip() == ""
    return False


def _parse_finite_number(raw: Any, field: str) -> tuple[float | None, ValidationFinding | None]:
    """Parse a finite float without silent coercion; return error finding on failure."""
    if isinstance(raw, bool):
        return None, ValidationFinding(0, "", "VS_ERR_INVALID_TYPE", field, f"{field} cannot be boolean")
    if isinstance(raw, (int, float)):
        num = float(raw)
    elif isinstance(raw, str):
        text = raw.strip()
        if text.lower() in {"nan", "inf", "-inf", "+inf", "null", "none", "na"}:
            return None, ValidationFinding(0, "", "VS_ERR_INVALID_TYPE", field, f"{field} has non-numeric literal '{text}'")
        try:
            num = float(text)
        except ValueError:
            return None, ValidationFinding(0, "", "VS_ERR_INVALID_TYPE", field, f"{field} '{text}' is not a valid number")
    else:
        return None, ValidationFinding(0, "", "VS_ERR_INVALID_TYPE", field, f"{field} has unsupported type {type(raw).__name__}")

    if not math.isfinite(num):
        return None, ValidationFinding(0, "", "VS_ERR_INVALID_TYPE", field, f"{field} must be finite")
    return num, None


def _format_number(value: float) -> int | float:
    """Format whole floats cleanly as int for lossless display matching practice-data."""
    return int(value) if value.is_integer() else value


def _validate_iso_utc(value: str) -> bool:
    """Validate strict YYYY-MM-DDTHH:MM:SSZ UTC format and calendar validity."""
    if not TIMESTAMP_PATTERN.match(value):
        return False
    try:
        datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return False
    return True


def validate_record(row_index: int, raw: dict[str, Any]) -> tuple[NormalizedRecord, list[ValidationFinding]]:
    """Validate a single 6-field sample record according to interface-spec.md."""
    findings: list[ValidationFinding] = []
    sample_id_raw = "" if raw.get("sample_id") is None else str(raw.get("sample_id")).strip()
    display_id = sample_id_raw or f"<ROW-{row_index}>"

    def add_finding(code: str, field: str, message: str) -> None:
        findings.append(ValidationFinding(row_index, display_id, code, field, message))

    for field in REQUIRED_FIELDS:
        if field not in raw or _is_missing(raw.get(field)):
            add_finding("VS_ERR_MISSING_FIELD", field, f"Required field '{field}' is missing or empty")

    if sample_id_raw and not SAMPLE_ID_PATTERN.match(sample_id_raw):
        add_finding("VS_ERR_INVALID_TYPE", "sample_id", f"sample_id '{sample_id_raw}' does not match expected pattern")

    timestamp_raw = "" if raw.get("timestamp") is None else str(raw.get("timestamp")).strip()
    if timestamp_raw and not _validate_iso_utc(timestamp_raw):
        add_finding("VS_ERR_INVALID_TYPE", "timestamp", f"timestamp '{timestamp_raw}' is not valid ISO-8601 UTC")

    sensor_raw = "" if raw.get("sensor") is None else str(raw.get("sensor")).strip()
    spec = SENSOR_SPECS.get(sensor_raw)
    if sensor_raw and spec is None:
        add_finding("VS_ERR_UNKNOWN_SENSOR", "sensor", f"Unknown sensor '{sensor_raw}'; expected one of {sorted(SENSOR_SPECS)}")

    status_raw = "" if raw.get("status") is None else str(raw.get("status")).strip()
    if status_raw and status_raw not in ALLOWED_STATUSES:
        add_finding("VS_ERR_UNKNOWN_STATUS", "status", f"Unknown status '{status_raw}'; expected one of {sorted(ALLOWED_STATUSES)}")

    parsed_value: float | None = None
    if not _is_missing(raw.get("value")):
        parsed_value, num_err = _parse_finite_number(raw.get("value"), "value")
        if num_err is not None:
            add_finding(num_err.code, num_err.field, num_err.message)

    parsed_threshold: float | None = None
    if not _is_missing(raw.get("threshold")):
        parsed_threshold, num_err = _parse_finite_number(raw.get("threshold"), "threshold")
        if num_err is not None:
            add_finding(num_err.code, num_err.field, num_err.message)

    if spec is not None:
        if parsed_value is not None and not (spec.value_min <= parsed_value <= spec.value_max):
            add_finding(
                "VS_ERR_OUT_OF_RANGE",
                "value",
                f"value {parsed_value} {spec.unit} outside [{spec.value_min}, {spec.value_max}] {spec.unit}",
            )
        if parsed_threshold is not None:
            above_min = (
                parsed_threshold > spec.threshold_min
                if spec.threshold_min_exclusive
                else parsed_threshold >= spec.threshold_min
            )
            if not (above_min and parsed_threshold <= spec.threshold_max):
                op = ">" if spec.threshold_min_exclusive else ">="
                add_finding(
                    "VS_ERR_OUT_OF_RANGE",
                    "threshold",
                    f"threshold {parsed_threshold} {spec.unit} must satisfy {op} {spec.threshold_min} and <= {spec.threshold_max} {spec.unit}",
                )

    is_valid = len(findings) == 0
    unit = spec.unit if spec is not None else "UNSPECIFIED"
    threshold_exceeded: bool | str = (
        (parsed_value > parsed_threshold)
        if (is_valid and parsed_value is not None and parsed_threshold is not None)
        else "INVALID"
    )
    error_summary = (
        "NONE"
        if is_valid
        else "; ".join(f"{item.code}({item.field}): {item.message}" for item in findings)
    )

    record = NormalizedRecord(
        sample_id=sample_id_raw,
        timestamp=timestamp_raw,
        sensor=sensor_raw,
        value=_format_number(parsed_value) if parsed_value is not None else ("" if raw.get("value") is None else str(raw.get("value")).strip()),
        threshold=_format_number(parsed_threshold) if parsed_threshold is not None else ("" if raw.get("threshold") is None else str(raw.get("threshold")).strip()),
        status=status_raw,
        unit=unit,
        threshold_exceeded=threshold_exceeded,
        validation_status="VALID" if is_valid else "INVALID",
        validation_errors=error_summary,
    )
    return record, findings


def load_and_validate(input_path: Path) -> ValidationReport:
    """Load a CSV or JSON input file and validate every record strictly."""
    if not input_path.exists():
        return ValidationReport(
            source_file=str(input_path),
            total_records=0,
            valid_records=0,
            invalid_records=0,
            dataset_errors=[f"VS_ERR_EMPTY_INPUT: Input file '{input_path}' does not exist"],
            findings=[],
            records=[],
        )

    if input_path.stat().st_size == 0:
        return ValidationReport(
            source_file=str(input_path),
            total_records=0,
            valid_records=0,
            invalid_records=0,
            dataset_errors=["VS_ERR_EMPTY_INPUT: Input file is 0 bytes"],
            findings=[],
            records=[],
        )

    suffix = input_path.suffix.lower()
    raw_rows: list[dict[str, Any]] = []
    dataset_errors: list[str] = []

    if suffix == ".csv":
        with input_path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames is None:
                dataset_errors.append("VS_ERR_EMPTY_INPUT: CSV header is missing")
            else:
                missing_cols = [col for col in REQUIRED_FIELDS if col not in reader.fieldnames]
                if missing_cols:
                    dataset_errors.append(
                        f"VS_ERR_SCHEMA_MISMATCH: Missing required columns {missing_cols}"
                    )
                else:
                    raw_rows = list(reader)
    elif suffix == ".json":
        try:
            payload = json.loads(input_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            dataset_errors.append(f"VS_ERR_INVALID_TYPE: Malformed JSON ({exc})")
            payload = None

        if isinstance(payload, list):
            raw_rows = [item for item in payload if isinstance(item, dict)]
            if len(raw_rows) != len(payload):
                dataset_errors.append("VS_ERR_SCHEMA_MISMATCH: JSON array must contain objects only")
        elif payload is not None:
            dataset_errors.append("VS_ERR_SCHEMA_MISMATCH: JSON root must be an array of sample objects")
    else:
        dataset_errors.append(f"VS_ERR_SCHEMA_MISMATCH: Unsupported input extension '{suffix}'")

    if not dataset_errors and len(raw_rows) == 0:
        dataset_errors.append("VS_ERR_EMPTY_INPUT: Dataset contains 0 sample records")

    all_findings: list[ValidationFinding] = []
    normalized: list[NormalizedRecord] = []
    valid_count = 0
    invalid_count = 0

    for idx, row in enumerate(raw_rows, start=1):
        norm, row_findings = validate_record(idx, row)
        normalized.append(norm)
        all_findings.extend(row_findings)
        if row_findings:
            invalid_count += 1
        else:
            valid_count += 1

    return ValidationReport(
        source_file=str(input_path),
        total_records=len(raw_rows),
        valid_records=valid_count,
        invalid_records=invalid_count,
        dataset_errors=dataset_errors,
        findings=all_findings,
        records=normalized,
    )


def write_working_outputs(report: ValidationReport, csv_out: Path, json_out: Path) -> None:
    """Write normalized working CSV and JSON outputs to separate output paths."""
    csv_out.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "sample_id",
        "timestamp",
        "sensor",
        "value",
        "threshold",
        "status",
        "unit",
        "threshold_exceeded",
        "validation_status",
        "validation_errors",
        "data_classification",
    ]
    with csv_out.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for rec in report.records:
            writer.writerow(asdict(rec))

    json_payload = {
        "spec_id": "SWYNEX-EMB-V2-TASK01-SPEC",
        "source_input": report.source_file.replace("\\", "/"),
        "data_classification": "synthetic",
        "summary": {
            "total_records": report.total_records,
            "valid_records": report.valid_records,
            "invalid_records": report.invalid_records,
        },
        "records": [asdict(rec) for rec in report.records],
    }
    json_out.write_text(json.dumps(json_payload, indent=2) + "\n", encoding="utf-8")

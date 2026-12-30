# Embedded Systems Internship — Task 01: Define Interfaces

**Project:** Simulated Sensor Monitor (`SWYNEX-EMB-V2-TASK01`)  
**Data Notice:** All datasets, test fixtures, and outputs in this repository are **synthetic / fictional practice data**. No passwords, API keys, credentials, or real customer/student records are included.

---

## 1. Deliverables & Repository Structure

| Path | Role | Description |
| :--- | :--- | :--- |
| [interface-spec.md](interface-spec.md) | **Primary Deliverable** | Virtual sensor interface specification, channel units (`V`, `A`, `degC`), field schema, constraints, and error codes. |
| [interface/virtual_sensor.h](interface/virtual_sensor.h) | Embedded HAL Contract | C99 virtual sensor header defining enums, channel specs, raw/validated structs, and error codes. |
| [work/initial-assumptions.md](work/initial-assumptions.md) | Initial Work File | Pre-transformation input inspection and documented assumptions recorded before editing. |
| [inputs/practice-data.csv](inputs/practice-data.csv) | Original Input (CSV) | Unmodified 24-record synthetic practice input (`SAMPLE-0001`..`SAMPLE-0024`). |
| [inputs/practice-data.json](inputs/practice-data.json) | Original Input (JSON) | Unmodified 24-record synthetic practice input in JSON format. |
| [inputs/data-dictionary.csv](inputs/data-dictionary.csv) | Original Dictionary | Unmodified 6-field data dictionary. |
| [inputs/validation-template.csv](inputs/validation-template.csv) | Original Template | Unmodified blank validation template (`T01`, `T02`, `T03`). |
| [inputs/synthetic-empty-input.csv](inputs/synthetic-empty-input.csv) | Synthetic Test Input | Header-only CSV (`0` data rows) used for `T02` empty-input testing. |
| [inputs/synthetic-missing-input.csv](inputs/synthetic-missing-input.csv) | Synthetic Test Input | 3 synthetic rows (`SYNTH-MISS-0001`..`0003`) with missing `value`, `sensor`, and `timestamp`. |
| [inputs/synthetic-constraint-violation.csv](inputs/synthetic-constraint-violation.csv) | Synthetic Test Input | 5 synthetic rows (`SYNTH-VIOL-0001`..`0005`) testing out-of-range, unknown enum, and invalid timestamp errors. |
| [src/sensor_interface.py](src/sensor_interface.py) | Implementation | Python 3.12 standard-library validator and normalizer implementing `interface-spec.md`. |
| [src/run_validation.py](src/run_validation.py) | Validation Runner | Executes `T01`–`T04`, emits working outputs, and writes observed evidence logs and CSV results. |
| [outputs/working-sensor-output.csv](outputs/working-sensor-output.csv) | Working Output (CSV) | Separate working copy of the 24 practice records enriched with `unit`, `threshold_exceeded`, `validation_status`, `validation_errors`, and `data_classification`. |
| [outputs/working-sensor-output.json](outputs/working-sensor-output.json) | Working Output (JSON) | JSON representation of the validated working output with summary counts. |
| [outputs/validation-results.csv](outputs/validation-results.csv) | Validation Record | Completed validation table matching `validation-template.csv` columns with observed results and evidence. |
| [outputs/validation-evidence.log](outputs/validation-evidence.log) | Execution Evidence | Readable test log capturing exact inputs, expected outcomes, observed counts, and error diagnostics. |

---

## 2. Tools & Environment

- **Language / Runtime:** Python `3.12.12` (standard library only: `csv`, `json`, `math`, `re`, `dataclasses`, `datetime`, `pathlib`) — zero third-party package dependencies.
- **Embedded Interface Definition:** C99 header ([interface/virtual_sensor.h](interface/virtual_sensor.h)).
- **Version Control:** Git (local workspace only; not pushed remotely until reviewed).

---

## 3. Original-to-Output Workflow

1. **Inspect Baseline Inputs:** Review [inputs/practice-data.csv](inputs/practice-data.csv) (24 records, 6 fields) and [inputs/data-dictionary.csv](inputs/data-dictionary.csv). Record baseline observations and assumptions in [work/initial-assumptions.md](work/initial-assumptions.md).
2. **Define Interface & Units:** Formalize field types, physical units (`voltage` -> `V`, `current` -> `A`, `temperature` -> `degC`), operating bounds, and no-silent-replacement error rules in [interface-spec.md](interface-spec.md) and [interface/virtual_sensor.h](interface/virtual_sensor.h).
3. **Validate & Transform (Separate Working Copy):** Run [src/run_validation.py](src/run_validation.py) to validate `inputs/practice-data.csv` without modifying any file in `inputs/`, writing normalized outputs to `outputs/working-sensor-output.csv` and `outputs/working-sensor-output.json`.
4. **Verify Edge Cases & Record Evidence:** Execute `T01` (Normal input), `T02` (Missing or empty input), `T03` (Constraint violation), and `T04` (JSON parity), writing observed results to [outputs/validation-results.csv](outputs/validation-results.csv) and [outputs/validation-evidence.log](outputs/validation-evidence.log).

### Short Explanation of Changes (Original Input -> Working Output)
- **Original files preserved:** All supplied files in `inputs/` remain unchanged.
- **Original 6 fields preserved verbatim:** `sample_id` (kept as text), `timestamp`, `sensor`, `value`, `threshold`, and `status`.
- **Added interface metadata columns in working outputs:**
  - `unit`: Explicit physical unit (`V`, `A`, or `degC`) derived from `sensor`.
  - `threshold_exceeded`: Boolean result of `value > threshold` (13 of 24 practice records exceed their threshold).
  - `validation_status` / `validation_errors`: Explicit `VALID` / `NONE` status after schema and bounds checks.
  - `data_classification`: Labeled `synthetic` for submission hygiene.

---

## 4. Steps to Reproduce

From the repository root:

```powershell
python src/run_validation.py
```

Expected exit code: `0`. Inspect the generated outputs in:
- `outputs/working-sensor-output.csv`
- `outputs/working-sensor-output.json`
- `outputs/validation-results.csv`
- `outputs/validation-evidence.log`

---

## 5. Assumptions, Decisions & Limitations

### Assumptions
1. All readings in `practice-data.csv` and `practice-data.json` represent fictional DC voltage (`0..100 V`), DC current (`0..100 A`), and module temperature (`-40..125 degC`) telemetry.
2. `threshold` is specified in the same unit as `value` for each row's `sensor` channel.
3. Timestamps are UTC ISO-8601 strings formatted as `YYYY-MM-DDTHH:MM:SSZ`.
4. Missing or blank fields must always fail validation (`VS_ERR_MISSING_FIELD`) rather than being silently filled with `0` or defaults.

### Key Design Decisions
1. **Standard-Library Python + C99 HAL Contract:** Paired [interface/virtual_sensor.h](interface/virtual_sensor.h) (embedded firmware contract) with zero-dependency Python 3.12 validation ([src/sensor_interface.py](src/sensor_interface.py)) so any reviewer can reproduce the workflow immediately without installing external packages.
2. **Deterministic Engineering Units & Bounds:** Mapped the unitless practice numbers (`value`: `6..92`, `threshold`: `40..60`) to physical embedded units (`voltage` -> `V`, `current` -> `A`, `temperature` -> `degC`) using ASCII-safe `degC` in CSV/JSON/C fields.
3. **Strict No-Silent-Coercion Policy:** Rejected missing fields and empty files explicitly (`VS_ERR_MISSING_FIELD`, `VS_ERR_EMPTY_INPUT`) instead of imputing `0` or default enums, preserving data integrity.
4. **Immutable Inputs & Labeled Synthetic Fixtures:** Kept all supplied files in `inputs/` untouched, wrote working outputs separately to `outputs/`, and labeled additional edge-case inputs with `SYNTH-*` IDs.

### Limitations
1. **Simulated / Offline Scope:** No live hardware ADC, I2C/SPI bus, or RTOS task scheduler is attached; [interface/virtual_sensor.h](interface/virtual_sensor.h) defines the firmware contract while [src/sensor_interface.py](src/sensor_interface.py) provides the host-side reference validator.
2. **Threshold Crossing vs. Workflow `status`:** In the fictional `practice-data.csv`, `status` (`open`, `pending`, `closed`) is independent of `value > threshold` (for example, `SAMPLE-0009` has `value=73 > threshold=50` with `status=closed`). Therefore, the validator treats `status` as an allowed enum and reports `threshold_exceeded` separately rather than rejecting historical workflow states.
3. **Header Compilation:** [interface/virtual_sensor.h](interface/virtual_sensor.h) is provided as an interface specification header; host-side execution in this repository uses Python 3.12.

---

## 6. Validation Summary (Observed)

| Test ID | Test Case | Expected Result | Observed Result | Status |
| :--- | :--- | :--- | :--- | :--- |
| `T01` | Normal input | 24/24 records pass and emit working outputs | 24/24 valid (`0` invalid); 13/24 exceeded threshold; working CSV & JSON written | `PASS` |
| `T02` | Missing or empty input | Empty dataset -> `VS_ERR_EMPTY_INPUT`; missing fields -> `VS_ERR_MISSING_FIELD` | Empty CSV: `0` rows (`VS_ERR_EMPTY_INPUT`); Missing CSV: `3/3` invalid (`VS_ERR_MISSING_FIELD`) | `PASS` |
| `T03` | Constraint violation | Out-of-range, unknown enum, and malformed timestamp rejected | `5/5` invalid (6 violations: `VS_ERR_OUT_OF_RANGE`, `VS_ERR_UNKNOWN_SENSOR`, `VS_ERR_UNKNOWN_STATUS`, `VS_ERR_INVALID_TYPE`) | `PASS` |
| `T04` | JSON input parity | `practice-data.json` matches `practice-data.csv` normalized output | 24/24 valid; `parity_match=True` | `PASS` |

---

## 7. Submission Checklist Verification

- [x] Interface spec present ([interface-spec.md](interface-spec.md) and [interface/virtual_sensor.h](interface/virtual_sensor.h)).
- [x] Working files open successfully; input (`inputs/`) and output (`outputs/`) files are clearly identifiable.
- [x] README describes tools, steps, assumptions, and limitations.
- [x] Virtual sensor interface and units (`V`, `A`, `degC`) specified and demonstrated.
- [x] Four validation cases (`T01`–`T04`, exceeding the 3-case minimum) include expected result, observed result, and log evidence.
- [x] Submission hygiene verified: zero passwords, API keys, or real records; all sample and edge-case data labeled synthetic.

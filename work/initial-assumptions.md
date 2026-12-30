# Initial Work File & Input Assumptions (Pre-Transformation)

**Project:** Embedded Systems Internship — Task 01: Define Interfaces  
**Classification:** Fictional / Synthetic Practice Case (No real client, personal, or production data)  
**Source Inputs Inspected:**
- `inputs/practice-data.csv` (24 records, 6 fields)
- `inputs/practice-data.json` (24 records, 6 fields — JSON equivalent of `practice-data.csv`)
- `inputs/data-dictionary.csv` (6 field definitions)
- `inputs/validation-template.csv` (3 baseline test cases: `T01`, `T02`, `T03`)

---

## 1. Baseline Inspection of Supplied Input

From inspecting `inputs/practice-data.csv` and `inputs/data-dictionary.csv`:
- **Record count:** 24 rows (`SAMPLE-0001` through `SAMPLE-0024`), hourly intervals from `2026-01-01T08:00:00Z` to `2026-01-02T07:00:00Z`.
- **Exact field names (6 fields):** `sample_id`, `timestamp`, `sensor`, `value`, `threshold`, `status`.
- **Observed distinct values in supplied data:**
  - `sensor`: `voltage` (8 records), `current` (7 records), `temperature` (9 records).
  - `value`: integers ranging from `6` to `92`.
  - `threshold`: integers ranging from `40` to `60`.
  - `status`: `open` (6 records), `pending` (12 records), `closed` (6 records).
- **Gap identified in `data-dictionary.csv`:** `value` and `threshold` are labeled `"fictional practice value"` without physical engineering units or valid range bounds, and no explicit missing-value or constraint-violation policy is defined yet.

---

## 2. Recorded Input Assumptions (Before Making Changes)

1. **Synthetic Data Only:** Every record in `practice-data.csv` and `practice-data.json` is synthetic (`SAMPLE-0001`..`SAMPLE-0024`). Any additional negative/edge-case test records must be explicitly labeled `SYNTH-*`.
2. **Preserve Original Inputs Untouched:** `inputs/practice-data.csv`, `inputs/practice-data.json`, `inputs/data-dictionary.csv`, and `inputs/validation-template.csv` are read-only baseline artifacts. All transformations write to a separate working output (`outputs/`).
3. **Preserve Original Field Names:** The 6 original field names (`sample_id`, `timestamp`, `sensor`, `value`, `threshold`, `status`) must remain intact without renaming.
4. **Preserve `sample_id` as Text:** `sample_id` values must never be stripped, cast to integers, or auto-reformatted.
5. **Virtual Sensor Unit Assignment:** Because the simulated monitor tracks `voltage`, `current`, and `temperature`, each `sensor` type requires a deterministic physical engineering unit and valid operating bounds:
   - `voltage` -> `V` (Volts DC), valid operating range `[0.0, 100.0] V`
   - `current` -> `A` (Amperes DC), valid operating range `[0.0, 100.0] A`
   - `temperature` -> `degC` (Degrees Celsius), valid operating range `[-40.0, 125.0] degC`
6. **No Silent Replacement of Missing Values:** Blank cells, `null`, `None`, or `NaN` in any required field must be explicitly detected and flagged/rejected with a structured error (`MISSING_INPUT` / `EMPTY_DATASET`), never silently substituted with `0` or default strings.
7. **Timestamp Format Assumption:** All timestamps use UTC ISO-8601 format (`YYYY-MM-DDTHH:MM:SSZ`).
8. **Threshold Semantics:** `threshold` shares the exact same engineering unit as `value` for the corresponding `sensor` channel.

---

## 3. Planned Interface & Workflow Changes

1. Author `interface-spec.md` and `interface/virtual_sensor.h` defining the virtual sensor contract, units, ranges, enums, and error codes.
2. Implement `src/sensor_interface.py` to validate inputs strictly against the spec and emit a working copy (`outputs/working-sensor-output.csv` and `outputs/working-sensor-output.json`) enriched with `unit`, `threshold_exceeded`, `validation_status`, `validation_errors`, and `data_classification`.
3. Execute validation cases (`T01` Normal input, `T02` Missing/empty input, `T03` Constraint violation) and record observed results and evidence in `outputs/validation-results.csv` and `outputs/validation-evidence.log`.

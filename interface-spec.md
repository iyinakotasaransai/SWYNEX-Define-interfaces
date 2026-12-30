# Virtual Sensor Interface Specification

**Document ID:** `SWYNEX-EMB-V2-TASK01-SPEC`  
**Version:** `1.0.0`  
**Project:** Embedded Systems Internship — Simulated Sensor Monitor (`Define interfaces`)  
**Data Classification:** Synthetic / Fictional Practice Data Only  

---

## 1. Purpose & Scope

This specification defines the **Virtual Sensor Interface** for a simulated embedded sensor monitor system. It establishes:
1. A hardware-abstraction-layer (HAL) virtual sensor contract (`interface/virtual_sensor.h`) suitable for C/C++ firmware integration.
2. A canonical telemetry record schema compatible with the supplied `practice-data.csv` and `practice-data.json` inputs.
3. Explicit physical engineering units, valid operating bounds, enumerations, and validation rules for every sensor channel.
4. Strict error-handling semantics ensuring missing values are **never silently replaced** and constraint violations are **deterministically rejected**.

---

## 2. Virtual Sensor Channels & Engineering Units

The simulated monitor exposes three virtual sensor channels mapped by the `sensor` field:

| `sensor` Enum | Physical Quantity | Unit Symbol | Unit Name | Valid `value` Range | Valid `threshold` Range | Resolution |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `voltage` | DC Bus Voltage | `V` | Volts | `0.0` to `100.0 V` | `0.0` (exclusive) to `100.0 V` | `0.01 V` |
| `current` | DC Load Current | `A` | Amperes | `0.0` to `100.0 A` | `0.0` (exclusive) to `100.0 A` | `0.01 A` |
| `temperature` | Module Temperature | `degC` | Degrees Celsius | `-40.0` to `125.0 degC` | `-40.0` to `125.0 degC` | `0.1 degC` |

> **Unit Consistency Rule:** For every sample record, `threshold` is always expressed in the **exact same engineering unit** as `value` for that record's `sensor` type.  
> **ASCII & Display Note:** `degC` is used in machine-readable CSV/JSON/C fields for cross-platform ASCII safety and maps directly to degrees Celsius (`°C`).

---

## 3. Input Record Schema (Preserving Original Field Names)

Every input record MUST contain the exact 6 fields defined in `inputs/data-dictionary.csv`:

| Field Name | Type | Required | Format / Constraint | Missing-Value Policy |
| :--- | :--- | :--- | :--- | :--- |
| `sample_id` | `string` (text) | Yes | Non-empty text matching `^(SAMPLE\|SYNTH-[A-Z]+)-\d{4}$`. Preserved verbatim as text. | Reject (`MISSING_FIELD`) |
| `timestamp` | `string` | Yes | Valid ISO-8601 UTC timestamp (`YYYY-MM-DDTHH:MM:SSZ`). | Reject (`MISSING_FIELD`) |
| `sensor` | `enum<string>` | Yes | Case-sensitive lowercase member of `{"voltage", "current", "temperature"}`. | Reject (`MISSING_FIELD`) |
| `value` | `float64` (numeric) | Yes | Finite number (no `NaN`, `Inf`, empty string, or `null`) within the channel's valid `value` range. | Reject (`MISSING_FIELD`) — **no silent default** |
| `threshold` | `float64` (numeric) | Yes | Finite number within the channel's valid `threshold` range. | Reject (`MISSING_FIELD`) — **no silent default** |
| `status` | `enum<string>` | Yes | Case-sensitive lowercase member of `{"open", "pending", "closed"}`. | Reject (`MISSING_FIELD`) |

### Dataset-Level Preconditions
- An input file that does not exist, has zero bytes, has zero data rows (header-only CSV or empty JSON array `[]`), or is missing required schema columns MUST return `VS_ERR_EMPTY_INPUT` / `VS_ERR_SCHEMA_MISMATCH`.

---

## 4. Abstract Virtual Sensor HAL Interface (Embedded Contract)

The C interface in `interface/virtual_sensor.h` defines the firmware-facing contract:

- **Enums:**
  - `vs_sensor_type_t`: `VS_SENSOR_VOLTAGE = 0`, `VS_SENSOR_CURRENT = 1`, `VS_SENSOR_TEMPERATURE = 2`
  - `vs_unit_t`: `VS_UNIT_VOLTS`, `VS_UNIT_AMPERES`, `VS_UNIT_CELSIUS`
  - `vs_alert_status_t`: `VS_STATUS_OPEN = 0`, `VS_STATUS_PENDING = 1`, `VS_STATUS_CLOSED = 2`
  - `vs_error_t`:
    - `VS_OK = 0` — Sample valid and within constraints
    - `VS_ERR_NULL_PTR = -1` — Null input/output pointer
    - `VS_ERR_EMPTY_INPUT = -2` — Empty dataset or zero records
    - `VS_ERR_MISSING_FIELD = -3` — Required field empty, null, or absent
    - `VS_ERR_INVALID_TYPE = -4` — Non-numeric or malformed timestamp/ID
    - `VS_ERR_UNKNOWN_SENSOR = -5` — `sensor` not in `{voltage, current, temperature}`
    - `VS_ERR_UNKNOWN_STATUS = -6` — `status` not in `{open, pending, closed}`
    - `VS_ERR_OUT_OF_RANGE = -7` — `value` or `threshold` violates sensor physical bounds
    - `VS_ERR_SCHEMA_MISMATCH = -8` — Missing or unexpected header/schema fields
- **Operations:**
  - `vs_get_channel_spec(vs_sensor_type_t sensor, vs_channel_spec_t *out_spec)`: Retrieves unit string, physical min/max, and resolution.
  - `vs_validate_sample(const vs_raw_sample_t *raw, vs_validated_sample_t *out)`: Validates all 6 fields without silent coercion, attaches unit metadata, and computes `threshold_exceeded = (value > threshold)`.
  - `vs_read_virtual_sample(...)`: Virtual sensor driver hook returning the next validated telemetry frame from the simulated bus.

---

## 5. Working Output Schema (Original-to-Output Workflow)

When valid records are processed into the working output (`outputs/working-sensor-output.csv` and `outputs/working-sensor-output.json`), all 6 original fields are preserved verbatim and enriched with explicit interface metadata:

| Output Field | Type | Description |
| :--- | :--- | :--- |
| `sample_id` | `string` | Original `sample_id` preserved as text |
| `timestamp` | `string` | Original ISO-8601 UTC timestamp |
| `sensor` | `string` | Original sensor channel name |
| `value` | `number` | Validated numeric sensor reading |
| `threshold` | `number` | Validated numeric threshold |
| `status` | `string` | Original status enum (`open`, `pending`, `closed`) |
| `unit` | `string` | Engineering unit assigned by spec (`V`, `A`, or `degC`) |
| `threshold_exceeded` | `boolean` | Derived comparison (`value > threshold`) |
| `validation_status` | `string` | `VALID` or `INVALID` |
| `validation_errors` | `string` | `NONE` when valid, or semicolon-delimited error codes + diagnostics |
| `data_classification` | `string` | Always `synthetic` for hygiene traceability |

---

## 6. Error Handling & Integrity Guarantees

1. **Zero Silent Coercion:** Empty fields (`""`, `null`, whitespace) are never converted to `0` or `"unknown"`. Every missing value increments the error count and yields `VS_ERR_MISSING_FIELD`.
2. **Deterministic Constraint Checks:** Out-of-range values (e.g., `voltage = -5 V` or `temperature = 150 degC`) and invalid enum/timestamp values yield `VS_ERR_OUT_OF_RANGE` / `VS_ERR_UNKNOWN_SENSOR` / `VS_ERR_UNKNOWN_STATUS` / `VS_ERR_INVALID_TYPE`.
3. **Traceable Evidence:** Each validation run emits machine-readable results (`outputs/validation-results.csv`) and a human-readable execution transcript (`outputs/validation-evidence.log`).

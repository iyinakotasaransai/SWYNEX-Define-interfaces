# Embedded Systems Internship — Simulated Sensor Monitor (Task 01 → Task 02)

**Project:** Simulated Sensor Monitor (`SWYNEX-EMB-V2`)  
**Current Assignment:** **Task 02 — Simulate Firmware** (`SWYNEX-EMB-V2-TASK02`)  
**Connected Preceding Task:** **Task 01 — Define Interfaces** (`SWYNEX-EMB-V2-TASK01`)  
**Data Notice:** All datasets, test fixtures, and outputs in this repository are **synthetic / fictional practice data**. No passwords, API keys, credentials, or real customer/student records are included.

---

## 1. Connection to Preceding Task (Task 01 → Task 02)

Task 02 builds directly on Task 01 in the same project pipeline:
1. **Preceding Output Consumed:** Task 02 starts from Task 01's validated working output ([outputs/working-sensor-output.csv](outputs/working-sensor-output.csv)). If that file is unavailable, [src/firmware_simulator.py](src/firmware_simulator.py) automatically reconstructs the validated baseline from [inputs/practice-data.csv](inputs/practice-data.csv) using Task 01's validator ([src/sensor_interface.py](src/sensor_interface.py)).
2. **HAL Contract Implemented:** Task 01's C99 header ([interface/virtual_sensor.h](interface/virtual_sensor.h)) and spec ([interface-spec.md](interface-spec.md)) are implemented directly in C99 by [src/firmware_simulator.c](src/firmware_simulator.c) alongside the Python host simulator ([src/firmware_simulator.py](src/firmware_simulator.py)).
3. **Preserved Task 01 Artifacts:** All Task 01 inputs, specs, and outputs remain intact and reproducible via `python src/run_validation.py`.

---

## 2. Deliverables & Repository Structure

| Path | Role | Description |
| :--- | :--- | :--- |
| [src/firmware_simulator.py](src/firmware_simulator.py) | **Task 02 Simulator Code (Python)** | Zero-dependency Python 3.12 firmware simulator implementing `simulated_read` and the 6-state per-channel threshold FSM, consuming Task 01's output with baseline reconstruction fallback. |
| [src/firmware_simulator.h](src/firmware_simulator.h) | **Task 02 Firmware Header (C99)** | Extends `interface/virtual_sensor.h` with `vs_read_virtual_sample`, `vs_fw_init`, `vs_fw_step`, FSM states, and action enums. |
| [src/firmware_simulator.c](src/firmware_simulator.c) | **Task 02 Simulator Code (C99)** | C99 implementation of `vs_get_channel_spec`, `vs_validate_sample`, `vs_read_virtual_sample`, and the threshold state machine + CLI runner. |
| [src/run_firmware_validation.py](src/run_firmware_validation.py) | **Task 02 Validation Runner** | Runs validation cases `T01`–`T05`, checks C99-vs-Python parity, and generates working outputs and evidence logs. |
| [work/firmware-assumptions-and-decisions.md](work/firmware-assumptions-and-decisions.md) | **Task 02 Assumptions & Decisions** | Pre-simulation assumptions, FSM state-transition rules, design rationale, and limitations. |
| [outputs/firmware-working-output.csv](outputs/firmware-working-output.csv) | **Task 02 Working Output (CSV)** | Separate 24-tick firmware simulation output preserving original + Task 01 fields and adding `tick`, `margin`, `prev_state`, `firmware_state`, `state_transition`, `alert_active`, `consecutive_exceedances`, `firmware_action`, and `read_status`. |
| [outputs/firmware-working-output.json](outputs/firmware-working-output.json) | **Task 02 Working Output (JSON)** | JSON simulation transcript with per-channel summary (`voltage`, `current`, `temperature`). |
| [outputs/firmware-validation-results.csv](outputs/firmware-validation-results.csv) | **Task 02 Validation Record** | Completed validation table matching `inputs/validation-template.csv` columns (`T01`–`T05`) with observed results and evidence links. |
| [outputs/firmware-validation-evidence.log](outputs/firmware-validation-evidence.log) | **Task 02 Execution Evidence** | Readable execution log with full 24-tick state trace, error diagnostics, fallback test, and C99 parity check. |
| [inputs/practice-data.csv](inputs/practice-data.csv) | Original Input (CSV) | Unmodified 24-record synthetic practice input (`SAMPLE-0001`..`SAMPLE-0024`). |
| [inputs/practice-data.json](inputs/practice-data.json) | Original Input (JSON) | Unmodified 24-record synthetic practice input in JSON format. |
| [inputs/data-dictionary.csv](inputs/data-dictionary.csv) | Original Dictionary | Unmodified 6-field data dictionary. |
| [inputs/validation-template.csv](inputs/validation-template.csv) | Original Template | Unmodified blank validation template (`T01`, `T02`, `T03`). |
| [inputs/synthetic-empty-input.csv](inputs/synthetic-empty-input.csv) | Synthetic Test Input | Header-only CSV (`0` data rows) for `T02` empty-input testing. |
| [inputs/synthetic-missing-input.csv](inputs/synthetic-missing-input.csv) | Synthetic Test Input | 3 synthetic rows (`SYNTH-MISS-0001`..`0003`) with missing `value`, `sensor`, and `timestamp`. |
| [inputs/synthetic-constraint-violation.csv](inputs/synthetic-constraint-violation.csv) | Synthetic Test Input | 5 synthetic rows (`SYNTH-VIOL-0001`..`0005`) testing out-of-range, unknown enum, and invalid timestamp errors. |
| [inputs/synthetic-firmware-boundary.csv](inputs/synthetic-firmware-boundary.csv) | Synthetic Test Input (Task 02) | 5 synthetic rows (`SYNTH-FW-0001`..`0005`) testing exact equality `value == threshold`, extreme bounds (`-40`, `125`), mid-stream `FAULT`, and post-fault recovery. |
| [interface-spec.md](interface-spec.md) / [interface/virtual_sensor.h](interface/virtual_sensor.h) | Task 01 Interface Baseline | Virtual sensor channel units (`V`, `A`, `degC`), ranges, enums, and HAL contract. |
| [src/sensor_interface.py](src/sensor_interface.py) / [src/run_validation.py](src/run_validation.py) | Task 01 Validator & Runner | Task 01 reference validator and validation runner. |
| [outputs/working-sensor-output.csv](outputs/working-sensor-output.csv) / [outputs/working-sensor-output.json](outputs/working-sensor-output.json) | Task 01 Working Output | Preceding task validated baseline output consumed by Task 02. |
| [outputs/validation-results.csv](outputs/validation-results.csv) / [outputs/validation-evidence.log](outputs/validation-evidence.log) | Task 01 Validation Evidence | Preserved Task 01 validation results and evidence log. |
| [work/initial-assumptions.md](work/initial-assumptions.md) | Task 01 Initial Work File | Pre-transformation assumptions recorded during Task 01. |

---

## 3. Tools & Environment

- **Primary Runtime:** Python `3.12.12` (standard library only: `csv`, `json`, `math`, `re`, `dataclasses`, `datetime`, `pathlib`, `shutil`, `subprocess`, `tempfile`) — zero third-party packages required.
- **C99 Embedded Toolchain (Verified):** `gcc` (`-std=c99 -Wall -Wextra -Werror -O2`) compiling [src/firmware_simulator.c](src/firmware_simulator.c) against [interface/virtual_sensor.h](interface/virtual_sensor.h).
- **Version Control:** Git (local workspace only; not pushed until verified).

---

## 4. Original-to-Output Workflow

1. **Original Inputs (`inputs/practice-data.csv`, `inputs/data-dictionary.csv`):** Kept strictly read-only (`24` records, `6` fields: `sample_id`, `timestamp`, `sensor`, `value`, `threshold`, `status`).
2. **Task 01 Interface Validation (`src/run_validation.py`):** Validates types, UTC timestamps, physical channel bounds (`V`, `A`, `degC`), and no-silent-replacement rules, producing `outputs/working-sensor-output.csv`.
3. **Task 02 Firmware Simulation (`src/firmware_simulator.py` & `src/firmware_simulator.c`):**
   - Loads `outputs/working-sensor-output.csv` (or reconstructs it from `inputs/practice-data.csv` if absent).
   - Executes **simulated read** (`simulated_read` / `vs_read_virtual_sample`) per tick, returning `VS_OK` or an explicit `vs_error_t` code (`VS_ERR_MISSING_FIELD`, `VS_ERR_OUT_OF_RANGE`, etc.).
   - Evaluates **threshold state logic** per channel (`voltage`, `current`, `temperature`) via a deterministic 6-state FSM:
     - `INIT` -> `NORMAL` (`NOMINAL_MONITOR`) when `value <= threshold`
     - `INIT` / `NORMAL` / `RECOVERED` / `FAULT` -> `ALERT_TRIGGERED` (`RAISE_ALARM`) on first `value > threshold`
     - `ALERT_TRIGGERED` / `ALARM_SUSTAINED` -> `ALARM_SUSTAINED` (`HOLD_ALARM`) on consecutive `value > threshold`
     - `ALERT_TRIGGERED` / `ALARM_SUSTAINED` -> `RECOVERED` (`CLEAR_ALARM`) when `value <= threshold`
     - Any read validation failure on a known channel -> `FAULT` (`ENTER_FAULT_SAFE`); unknown channel -> `FAULT` (`REJECT_UNKNOWN_CHANNEL`) without altering valid channels.
4. **Task 02 Working Output & Validation (`src/run_firmware_validation.py`):** Emits `outputs/firmware-working-output.csv`, `outputs/firmware-working-output.json`, `outputs/firmware-validation-results.csv`, and `outputs/firmware-validation-evidence.log`.

### Short Explanation of Changes (Preceding Output → Firmware Working Output)
- **All 6 original fields and Task 01 fields preserved:** `sample_id` (text), `timestamp`, `sensor`, `value`, `threshold`, `status`, `unit`, `threshold_exceeded`, `validation_status`, `validation_errors`, `data_classification`.
- **Added firmware simulation columns:** `tick`, `margin` (`value - threshold`), `prev_state`, `firmware_state`, `state_transition`, `alert_active`, `consecutive_exceedances`, `firmware_action`, and `read_status`.

---

## 5. Steps to Reproduce

From the repository root:

```powershell
# 1. Verify Task 01 baseline (optional if outputs/working-sensor-output.csv already exists)
python src/run_validation.py

# 2. Run Task 02 firmware simulator validation suite (includes C99 gcc compile & parity check if gcc is installed)
python src/run_firmware_validation.py
```

Expected exit code: `0` for both commands.

Optional standalone C99 build & run:
```powershell
New-Item -ItemType Directory -Force build | Out-Null
gcc -std=c99 -Wall -Wextra -Werror -O2 src/firmware_simulator.c -o build/firmware_simulator.exe
.\build\firmware_simulator.exe outputs/working-sensor-output.csv
```

---

## 6. Assumptions, Decisions & Limitations

### Assumptions
1. Task 02 begins from Task 01's validated working output (`outputs/working-sensor-output.csv`), falling back to `inputs/practice-data.csv` only if the preceding output is unavailable.
2. Interleaved hourly records represent sequential polling ticks (`tick = 1..N`) across three independent sensor channels (`voltage` in `V`, `current` in `A`, `temperature` in `degC`).
3. Threshold comparison is strict (`value > threshold`); exact equality (`value == threshold`) is within bounds (`NOMINAL_MONITOR`).
4. Missing, non-finite, or out-of-range fields never default silently to `0`; they trigger `VS_ERR_*` and transition the channel to `FAULT`.

### Key Design Decisions
1. **Per-Channel 6-State FSM:** Isolates `voltage`, `current`, and `temperature` state transitions (`INIT`, `NORMAL`, `ALERT_TRIGGERED`, `ALARM_SUSTAINED`, `RECOVERED`, `FAULT`) so an alarm or fault on one sensor never corrupts another channel.
2. **Dual C99 + Python Parity:** Implemented the identical simulated read and FSM in both C99 ([src/firmware_simulator.c](src/firmware_simulator.c), implementing Task 01's [interface/virtual_sensor.h](interface/virtual_sensor.h)) and zero-dependency Python 3.12 ([src/firmware_simulator.py](src/firmware_simulator.py)).
3. **Preserved `status` Independence:** Kept input workflow `status` (`open`, `pending`, `closed`) intact while computing `firmware_state` deterministically from `value` vs. `threshold`.

### Limitations
1. **Simulated Offline Stream:** Replays file-based telemetry rather than live ADC/I2C/SPI hardware interrupts or RTOS timers.
2. **No Hysteresis / Multi-Sample Debounce:** Triggers `ALERT_TRIGGERED` on a single `value > threshold` sample and clears on a single `value <= threshold` sample (`RECOVERED`), matching the sparse 7–9 samples-per-channel dataset.
3. **C99 Fixed Buffers:** `sample_id` and `timestamp` use 32-byte fixed buffers inherited from `interface/virtual_sensor.h`.

---

## 7. Validation Summary (Observed — Task 02)

| Test ID | Test Case | Expected Result | Observed Result | Status |
| :--- | :--- | :--- | :--- | :--- |
| `T01` | Normal input | 24/24 Task 01 records pass simulated read (`VS_OK`), 13/24 exceed threshold, deterministic channel FSM states emitted | 24/24 valid ticks; 13/24 exceeded; final states: `voltage=NORMAL`, `current=ALERT_TRIGGERED`, `temperature=ALARM_SUSTAINED` | `PASS` |
| `T02` | Missing or empty input | Empty CSV -> `VS_ERR_EMPTY_INPUT`; missing fields -> `VS_ERR_MISSING_FIELD` + `FAULT` (zero silent defaults) | Empty CSV: `VS_ERR_EMPTY_INPUT`; Missing CSV: 3/3 invalid ticks (`VS_ERR_MISSING_FIELD` -> `FAULT`) | `PASS` |
| `T03` | Constraint violation | 5/5 invalid readings fail simulated read and enter `FAULT` / `REJECT_UNKNOWN_CHANNEL` | 5/5 invalid ticks -> `FAULT` across `VS_ERR_INVALID_TYPE`, `VS_ERR_OUT_OF_RANGE`, `VS_ERR_UNKNOWN_SENSOR` | `PASS` |
| `T04` | Boundary equality & fault recovery | `value == threshold` stays `NORMAL`; extreme bounds pass; missing enters `FAULT`; valid sample recovers to `NORMAL` | 5 ticks (4 valid, 1 invalid); states `['NORMAL', 'NORMAL', 'ALERT_TRIGGERED', 'FAULT', 'NORMAL']` | `PASS` |
| `T05` | Baseline fallback & C99 HAL parity | Fallback reconstruction matches Task 01; compiled C99 binary matches Python FSM on `T01`–`T04` | `Fallback reconstruction=OK`; `T01=MATCH, T02-missing=MATCH, T03=MATCH, T04=MATCH, T02-empty=MATCH` | `PASS` |

---

## 8. Submission Checklist Verification

- [x] Simulator code present ([src/firmware_simulator.py](src/firmware_simulator.py), [src/firmware_simulator.h](src/firmware_simulator.h), [src/firmware_simulator.c](src/firmware_simulator.c)).
- [x] Working files open successfully; input (`inputs/`), preceding output (`outputs/working-sensor-output.*`), and Task 02 output (`outputs/firmware-working-output.*`) files are clearly identifiable.
- [x] README and `work/firmware-assumptions-and-decisions.md` describe tools, steps, assumptions, decisions, and limitations.
- [x] Simulated read and threshold state logic implemented and demonstrated.
- [x] Five validation cases (`T01`–`T05`, exceeding the 3-case minimum) include expected result, observed result, and log evidence.
- [x] Submission hygiene verified: no passwords, API keys, or real records; all sample and edge-case fixtures labeled synthetic; local git changes ready for user verification before pushing.

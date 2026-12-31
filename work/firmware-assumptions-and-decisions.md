# Task 02 Assumptions, Firmware Design Decisions & Limitations

**Project:** Embedded Systems Internship — Task 02: Simulate Firmware (`SWYNEX-EMB-V2-TASK02`)  
**Preceding Task Connection:** Directly consumes Task 01 (`Define Interfaces`) deliverables:
- `outputs/working-sensor-output.csv` (Task 01 validated & unit-annotated 24-record working output)
- `interface-spec.md` and `interface/virtual_sensor.h` (HAL contract, units, ranges, error codes)
- `src/sensor_interface.py` (strict schema & range validator)
- Fallback baseline: `inputs/practice-data.csv` (used to reconstruct the baseline automatically if `outputs/working-sensor-output.csv` is absent)

**Data Classification:** Fictional / Synthetic Practice Case Only (no real client, personal, credential, or production data).

---

## 1. Pre-Simulation Assumptions

1. **Preceding Task Continuity:** Task 02 begins from Task 01's validated working output (`outputs/working-sensor-output.csv`). Original files in `inputs/` remain strictly read-only.
2. **Sequential Bus Polling:** Records in the input file represent ordered telemetry ticks polled sequentially by the simulated firmware (`tick = 1..N`), even though timestamps are hourly (`2026-01-01T08:00:00Z` .. `2026-01-02T07:00:00Z`).
3. **Independent Per-Channel State Machines:** Because `voltage` (`V`), `current` (`A`), and `temperature` (`degC`) are distinct physical channels interleaved in the stream, the firmware maintains an independent state machine context per channel rather than mixing thresholds across channels.
4. **Strict Threshold Comparison (`value > threshold`):** Matches Task 01 (`interface-spec.md` Section 4). Exact equality (`value == threshold`) is treated as within limit (`threshold_exceeded = False`), not an alarm exceedance.
5. **No Silent Missing-Value Replacement:** Any missing, blank, `NaN`, or out-of-range sample triggers a validation error (`VS_ERR_MISSING_FIELD`, `VS_ERR_OUT_OF_RANGE`, etc.) and transitions the affected channel into `FAULT` (`ENTER_FAULT_SAFE`) without substituting defaults.
6. **Workflow `status` Independence:** As documented in Task 01, the input `status` field (`open`, `pending`, `closed`) represents an external workflow label and does not dictate instantaneous threshold exceedance. The simulator preserves `status` verbatim and computes `firmware_state` independently from `value` vs. `threshold`.

---

## 2. Firmware Design Decisions

1. **Six-State Deterministic Channel FSM:**
   - `INIT`: Boot state before the channel's first sample.
   - `NORMAL`: Latest valid sample has `value <= threshold` (and not recovering directly from an active alarm). Action: `NOMINAL_MONITOR`.
   - `ALERT_TRIGGERED`: First valid exceedance (`value > threshold`) from `INIT`, `NORMAL`, `RECOVERED`, or `FAULT`. Action: `RAISE_ALARM`.
   - `ALARM_SUSTAINED`: Consecutive exceedance (`value > threshold`) while already in `ALERT_TRIGGERED` or `ALARM_SUSTAINED`. Action: `HOLD_ALARM`.
   - `RECOVERED`: First valid non-exceeding sample (`value <= threshold`) following `ALERT_TRIGGERED` or `ALARM_SUSTAINED`. Action: `CLEAR_ALARM`.
   - `FAULT`: Fail-safe state entered whenever a read fails validation (`VS_ERR_MISSING_FIELD`, `VS_ERR_OUT_OF_RANGE`, `VS_ERR_INVALID_TYPE`, `VS_ERR_UNKNOWN_STATUS`). Action: `ENTER_FAULT_SAFE`. A subsequent valid read on that channel deterministically recovers to `NORMAL` or `ALERT_TRIGGERED`.
   - Unknown sensor channels (`VS_ERR_UNKNOWN_SENSOR`) are rejected at the bus level (`REJECT_UNKNOWN_CHANNEL`) without altering valid channels' state.

2. **Dual-Implementation Parity (Python 3.12 + C99 HAL):**
   - `src/firmware_simulator.py` provides zero-dependency host execution and CSV/JSON reporting integrated with `src/sensor_interface.py`.
   - `src/firmware_simulator.c` and `src/firmware_simulator.h` implement Task 01's `interface/virtual_sensor.h` (`vs_get_channel_spec`, `vs_validate_sample`) plus `vs_read_virtual_sample` and the identical 6-state FSM in portable C99.

3. **Separate Working Outputs:**
   - Task 01 artifacts (`outputs/working-sensor-output.*`, `outputs/validation-results.csv`, `outputs/validation-evidence.log`) are preserved untouched.
   - Task 02 emits `outputs/firmware-working-output.csv`, `outputs/firmware-working-output.json`, `outputs/firmware-validation-results.csv`, and `outputs/firmware-validation-evidence.log`.

---

## 3. Limitations

1. **Offline Stream Replay vs. Real Hardware:** The simulator replays discrete CSV/JSON frames rather than sampling live ADC registers over I2C/SPI/UART or running under an RTOS timer interrupt.
2. **Single-Sample Threshold Trigger (No Hysteresis Band / Debounce Window):** `ALERT_TRIGGERED` fires immediately on a single reading with `value > threshold` and clears immediately on `value <= threshold` (moving to `RECOVERED`) because the supplied dataset only has 7–9 interleaved hourly points per channel. Adding multi-sample debounce or deadband hysteresis would require denser time-series telemetry.
3. **C99 Compiler Optionality:** Compiling `src/firmware_simulator.c` requires a C99 compiler (`gcc` / `clang`); reviewers without a C compiler can reproduce all Task 02 outputs and tests using Python 3.12 alone.
4. **C99 String Buffer Limits:** `vs_raw_sample_t` / `vs_validated_sample_t` use fixed-size 32-byte buffers for `sample_id` and `timestamp`, matching `interface/virtual_sensor.h` from Task 01.

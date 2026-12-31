/**
 * @file firmware_simulator.h
 * @brief Embedded Firmware Simulator Interface (SWYNEX Task 02)
 *
 * Extends Task 01's virtual_sensor.h contract with simulated bus read
 * operations and per-channel deterministic threshold state machine logic.
 */

#ifndef FIRMWARE_SIMULATOR_H
#define FIRMWARE_SIMULATOR_H

#include "../interface/virtual_sensor.h"

#ifdef __cplusplus
extern "C" {
#endif

#define VS_NUM_CHANNELS 3

/** Firmware per-channel threshold state machine states */
typedef enum {
    VS_FW_STATE_INIT = 0,
    VS_FW_STATE_NORMAL = 1,
    VS_FW_STATE_ALERT_TRIGGERED = 2,
    VS_FW_STATE_ALARM_SUSTAINED = 3,
    VS_FW_STATE_RECOVERED = 4,
    VS_FW_STATE_FAULT = 5
} vs_fw_state_t;

/** Firmware control actions emitted on each simulated read tick */
typedef enum {
    VS_FW_ACT_NOMINAL_MONITOR = 0,
    VS_FW_ACT_RAISE_ALARM = 1,
    VS_FW_ACT_HOLD_ALARM = 2,
    VS_FW_ACT_CLEAR_ALARM = 3,
    VS_FW_ACT_ENTER_FAULT_SAFE = 4,
    VS_FW_ACT_REJECT_UNKNOWN_CHANNEL = 5
} vs_fw_action_t;

/** Persistent state context for a single virtual sensor channel */
typedef struct {
    vs_sensor_type_t sensor;
    vs_fw_state_t state;
    size_t read_count;
    size_t exceedance_count;
    size_t consecutive_exceedances;
    size_t fault_count;
    bool alert_active;
} vs_fw_channel_ctx_t;

/** Top-level firmware simulator runtime context */
typedef struct {
    size_t tick;
    vs_fw_channel_ctx_t channels[VS_NUM_CHANNELS];
} vs_fw_sim_ctx_t;

/** Result of one simulated read + threshold state evaluation step */
typedef struct {
    size_t tick;
    vs_error_t read_status;
    bool sample_valid;
    bool channel_known;
    vs_validated_sample_t validated;
    double margin;
    vs_fw_state_t prev_state;
    vs_fw_state_t next_state;
    vs_fw_action_t action;
    bool alert_active;
    size_t consecutive_exceedances;
} vs_fw_step_result_t;

/** Initialize all virtual sensor channels to VS_FW_STATE_INIT. */
void vs_fw_init(vs_fw_sim_ctx_t *ctx);

/**
 * @brief Virtual sensor driver hook: validate and read a single raw frame.
 * @param raw Raw 6-field frame from the simulated sensor bus.
 * @param out Output validated telemetry frame (zeroed on validation failure).
 * @return VS_OK on success or specific vs_error_t code on failure.
 */
vs_error_t vs_read_virtual_sample(const vs_raw_sample_t *raw, vs_validated_sample_t *out);

/**
 * @brief Execute one firmware simulation tick: simulated read + threshold FSM.
 * @param ctx    Non-null firmware simulator context.
 * @param raw    Non-null raw input frame.
 * @param result Non-null output step result.
 * @return VS_OK if step executed (including fail-safe fault transitions),
 *         VS_ERR_NULL_PTR if any required pointer is NULL.
 */
vs_error_t vs_fw_step(vs_fw_sim_ctx_t *ctx, const vs_raw_sample_t *raw, vs_fw_step_result_t *result);

/** Human-readable string helpers matching Python simulator labels */
const char *vs_fw_state_name(vs_fw_state_t state);
const char *vs_fw_action_name(vs_fw_action_t action);
const char *vs_error_name(vs_error_t err);

#ifdef __cplusplus
}
#endif

#endif /* FIRMWARE_SIMULATOR_H */

/**
 * @file firmware_simulator.c
 * @brief C99 Embedded Firmware Simulator & CLI Runner (SWYNEX Task 02)
 *
 * Implements Task 01's virtual_sensor.h contract (vs_get_channel_spec,
 * vs_validate_sample) and Task 02's simulated read + threshold state machine.
 * Replays CSV telemetry streams (Task 01 working output or raw 6-field CSVs)
 * with zero silent missing-value replacement.
 */

#include "firmware_simulator.h"

#include <ctype.h>
#include <errno.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define LINE_BUF_SIZE 2048
#define MAX_CSV_COLS 32

static bool str_is_blank(const char *s) {
    if (s == NULL) {
        return true;
    }
    while (*s != '\0') {
        if (!isspace((unsigned char)*s)) {
            return false;
        }
        s++;
    }
    return true;
}

static void trim_copy(char *dst, size_t dst_size, const char *src) {
    if (dst_size == 0) {
        return;
    }
    if (src == NULL) {
        dst[0] = '\0';
        return;
    }
    while (*src != '\0' && isspace((unsigned char)*src)) {
        src++;
    }
    size_t len = strlen(src);
    while (len > 0 && isspace((unsigned char)src[len - 1])) {
        len--;
    }
    if (len >= dst_size) {
        len = dst_size - 1;
    }
    memcpy(dst, src, len);
    dst[len] = '\0';
}

static bool is_valid_sample_id(const char *s) {
    if (s == NULL || *s == '\0') {
        return false;
    }
    const char *p = NULL;
    if (strncmp(s, "SAMPLE-", 7) == 0) {
        p = s + 7;
    } else if (strncmp(s, "SYNTH-", 6) == 0) {
        p = s + 6;
        size_t prefix_len = 0;
        while (*p >= 'A' && *p <= 'Z') {
            prefix_len++;
            p++;
        }
        if (prefix_len == 0 || *p != '-') {
            return false;
        }
        p++;
    } else {
        return false;
    }
    for (int i = 0; i < 4; i++) {
        if (!isdigit((unsigned char)p[i])) {
            return false;
        }
    }
    return p[4] == '\0';
}

static bool is_leap_year(int year) {
    return (year % 4 == 0 && year % 100 != 0) || (year % 400 == 0);
}

static bool is_valid_iso_utc(const char *s) {
    if (s == NULL || strlen(s) != 20) {
        return false;
    }
    int digit_idx[] = {0, 1, 2, 3, 5, 6, 8, 9, 11, 12, 14, 15, 17, 18};
    for (size_t i = 0; i < sizeof(digit_idx) / sizeof(digit_idx[0]); i++) {
        if (!isdigit((unsigned char)s[digit_idx[i]])) {
            return false;
        }
    }
    if (s[4] != '-' || s[7] != '-' || s[10] != 'T' || s[13] != ':' || s[16] != ':' || s[19] != 'Z') {
        return false;
    }

    int year = atoi(s);
    int month = atoi(s + 5);
    int day = atoi(s + 8);
    int hour = atoi(s + 11);
    int minute = atoi(s + 14);
    int second = atoi(s + 17);

    if (year < 1 || month < 1 || month > 12 || hour > 23 || minute > 59 || second > 59) {
        return false;
    }
    static const int mdays[] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
    int max_day = mdays[month - 1];
    if (month == 2 && is_leap_year(year)) {
        max_day = 29;
    }
    return day >= 1 && day <= max_day;
}

static bool parse_sensor(const char *s, vs_sensor_type_t *out) {
    if (s == NULL || out == NULL) {
        return false;
    }
    if (strcmp(s, "voltage") == 0) {
        *out = VS_SENSOR_VOLTAGE;
        return true;
    }
    if (strcmp(s, "current") == 0) {
        *out = VS_SENSOR_CURRENT;
        return true;
    }
    if (strcmp(s, "temperature") == 0) {
        *out = VS_SENSOR_TEMPERATURE;
        return true;
    }
    return false;
}

static bool parse_status(const char *s, vs_alert_status_t *out) {
    if (s == NULL || out == NULL) {
        return false;
    }
    if (strcmp(s, "open") == 0) {
        *out = VS_STATUS_OPEN;
        return true;
    }
    if (strcmp(s, "pending") == 0) {
        *out = VS_STATUS_PENDING;
        return true;
    }
    if (strcmp(s, "closed") == 0) {
        *out = VS_STATUS_CLOSED;
        return true;
    }
    return false;
}

static bool parse_finite_double(const char *s, double *out) {
    if (str_is_blank(s) || out == NULL) {
        return false;
    }
    char buf[128];
    trim_copy(buf, sizeof(buf), s);

    /* Reject nan/inf text tokens explicitly */
    char lower[128];
    size_t i = 0;
    for (; buf[i] != '\0' && i < sizeof(lower) - 1; i++) {
        lower[i] = (char)tolower((unsigned char)buf[i]);
    }
    lower[i] = '\0';
    if (strcmp(lower, "nan") == 0 || strcmp(lower, "inf") == 0 ||
        strcmp(lower, "-inf") == 0 || strcmp(lower, "+inf") == 0 ||
        strcmp(lower, "null") == 0 || strcmp(lower, "none") == 0 ||
        strcmp(lower, "na") == 0) {
        return false;
    }

    errno = 0;
    char *endptr = NULL;
    double val = strtod(buf, &endptr);
    if (errno == ERANGE || endptr == buf || *endptr != '\0' || !isfinite(val)) {
        return false;
    }
    *out = val;
    return true;
}

vs_error_t vs_get_channel_spec(vs_sensor_type_t sensor, vs_channel_spec_t *out_spec) {
    if (out_spec == NULL) {
        return VS_ERR_NULL_PTR;
    }
    switch (sensor) {
        case VS_SENSOR_VOLTAGE:
            *out_spec = (vs_channel_spec_t){
                .sensor = VS_SENSOR_VOLTAGE,
                .unit = VS_UNIT_VOLTS,
                .sensor_name = "voltage",
                .unit_symbol = "V",
                .value_min = 0.0,
                .value_max = 100.0,
                .threshold_min = 0.0,
                .threshold_min_exclusive = true,
                .threshold_max = 100.0,
                .resolution = 0.01,
            };
            return VS_OK;
        case VS_SENSOR_CURRENT:
            *out_spec = (vs_channel_spec_t){
                .sensor = VS_SENSOR_CURRENT,
                .unit = VS_UNIT_AMPERES,
                .sensor_name = "current",
                .unit_symbol = "A",
                .value_min = 0.0,
                .value_max = 100.0,
                .threshold_min = 0.0,
                .threshold_min_exclusive = true,
                .threshold_max = 100.0,
                .resolution = 0.01,
            };
            return VS_OK;
        case VS_SENSOR_TEMPERATURE:
            *out_spec = (vs_channel_spec_t){
                .sensor = VS_SENSOR_TEMPERATURE,
                .unit = VS_UNIT_CELSIUS,
                .sensor_name = "temperature",
                .unit_symbol = "degC",
                .value_min = -40.0,
                .value_max = 125.0,
                .threshold_min = -40.0,
                .threshold_min_exclusive = false,
                .threshold_max = 125.0,
                .resolution = 0.1,
            };
            return VS_OK;
        default:
            return VS_ERR_UNKNOWN_SENSOR;
    }
}

vs_error_t vs_validate_sample(const vs_raw_sample_t *raw, vs_validated_sample_t *out) {
    if (raw == NULL || out == NULL) {
        return VS_ERR_NULL_PTR;
    }
    memset(out, 0, sizeof(*out));

    if (str_is_blank(raw->sample_id) || str_is_blank(raw->timestamp) ||
        str_is_blank(raw->sensor) || str_is_blank(raw->value_raw) ||
        str_is_blank(raw->threshold_raw) || str_is_blank(raw->status)) {
        return VS_ERR_MISSING_FIELD;
    }

    char sample_id[32];
    char timestamp[32];
    char sensor_str[32];
    char status_str[32];
    trim_copy(sample_id, sizeof(sample_id), raw->sample_id);
    trim_copy(timestamp, sizeof(timestamp), raw->timestamp);
    trim_copy(sensor_str, sizeof(sensor_str), raw->sensor);
    trim_copy(status_str, sizeof(status_str), raw->status);

    if (!is_valid_sample_id(sample_id) || !is_valid_iso_utc(timestamp)) {
        return VS_ERR_INVALID_TYPE;
    }

    vs_sensor_type_t sensor_type;
    if (!parse_sensor(sensor_str, &sensor_type)) {
        return VS_ERR_UNKNOWN_SENSOR;
    }

    vs_alert_status_t status_val;
    if (!parse_status(status_str, &status_val)) {
        return VS_ERR_UNKNOWN_STATUS;
    }

    double value = 0.0;
    double threshold = 0.0;
    if (!parse_finite_double(raw->value_raw, &value) ||
        !parse_finite_double(raw->threshold_raw, &threshold)) {
        return VS_ERR_INVALID_TYPE;
    }

    vs_channel_spec_t spec;
    vs_error_t spec_err = vs_get_channel_spec(sensor_type, &spec);
    if (spec_err != VS_OK) {
        return spec_err;
    }

    if (value < spec.value_min || value > spec.value_max) {
        return VS_ERR_OUT_OF_RANGE;
    }
    bool above_min = spec.threshold_min_exclusive
                         ? (threshold > spec.threshold_min)
                         : (threshold >= spec.threshold_min);
    if (!above_min || threshold > spec.threshold_max) {
        return VS_ERR_OUT_OF_RANGE;
    }

    memcpy(out->sample_id, sample_id, sizeof(out->sample_id));
    memcpy(out->timestamp, timestamp, sizeof(out->timestamp));
    out->sensor = sensor_type;
    out->unit = spec.unit;
    out->unit_symbol = spec.unit_symbol;
    out->value = value;
    out->threshold = threshold;
    out->status = status_val;
    out->threshold_exceeded = (value > threshold);
    return VS_OK;
}

vs_error_t vs_read_virtual_sample(const vs_raw_sample_t *raw, vs_validated_sample_t *out) {
    return vs_validate_sample(raw, out);
}

void vs_fw_init(vs_fw_sim_ctx_t *ctx) {
    if (ctx == NULL) {
        return;
    }
    memset(ctx, 0, sizeof(*ctx));
    for (int i = 0; i < VS_NUM_CHANNELS; i++) {
        ctx->channels[i].sensor = (vs_sensor_type_t)i;
        ctx->channels[i].state = VS_FW_STATE_INIT;
    }
}

vs_error_t vs_fw_step(vs_fw_sim_ctx_t *ctx, const vs_raw_sample_t *raw, vs_fw_step_result_t *result) {
    if (ctx == NULL || raw == NULL || result == NULL) {
        return VS_ERR_NULL_PTR;
    }
    memset(result, 0, sizeof(*result));
    ctx->tick++;
    result->tick = ctx->tick;

    vs_error_t err = vs_read_virtual_sample(raw, &result->validated);
    result->read_status = err;

    if (err != VS_OK) {
        result->sample_valid = false;
        char sensor_buf[32];
        trim_copy(sensor_buf, sizeof(sensor_buf), raw->sensor);
        vs_sensor_type_t ch_type;
        if (parse_sensor(sensor_buf, &ch_type)) {
            vs_fw_channel_ctx_t *ch = &ctx->channels[ch_type];
            result->channel_known = true;
            result->validated.sensor = ch_type;
            result->prev_state = ch->state;
            ch->state = VS_FW_STATE_FAULT;
            ch->consecutive_exceedances = 0;
            ch->fault_count++;
            ch->alert_active = false;
            result->next_state = VS_FW_STATE_FAULT;
            result->action = VS_FW_ACT_ENTER_FAULT_SAFE;
            result->alert_active = false;
            result->consecutive_exceedances = 0;
        } else {
            result->channel_known = false;
            result->prev_state = VS_FW_STATE_INIT;
            result->next_state = VS_FW_STATE_FAULT;
            result->action = VS_FW_ACT_REJECT_UNKNOWN_CHANNEL;
            result->alert_active = false;
            result->consecutive_exceedances = 0;
        }
        return VS_OK;
    }

    result->sample_valid = true;
    result->channel_known = true;
    result->margin = result->validated.value - result->validated.threshold;

    vs_fw_channel_ctx_t *ch = &ctx->channels[result->validated.sensor];
    result->prev_state = ch->state;
    ch->read_count++;

    if (result->validated.threshold_exceeded) {
        ch->consecutive_exceedances++;
        ch->exceedance_count++;
        if (ch->state == VS_FW_STATE_ALERT_TRIGGERED ||
            ch->state == VS_FW_STATE_ALARM_SUSTAINED) {
            ch->state = VS_FW_STATE_ALARM_SUSTAINED;
            result->action = VS_FW_ACT_HOLD_ALARM;
        } else {
            ch->state = VS_FW_STATE_ALERT_TRIGGERED;
            result->action = VS_FW_ACT_RAISE_ALARM;
        }
        ch->alert_active = true;
    } else {
        ch->consecutive_exceedances = 0;
        if (ch->state == VS_FW_STATE_ALERT_TRIGGERED ||
            ch->state == VS_FW_STATE_ALARM_SUSTAINED) {
            ch->state = VS_FW_STATE_RECOVERED;
            result->action = VS_FW_ACT_CLEAR_ALARM;
        } else {
            ch->state = VS_FW_STATE_NORMAL;
            result->action = VS_FW_ACT_NOMINAL_MONITOR;
        }
        ch->alert_active = false;
    }

    result->next_state = ch->state;
    result->alert_active = ch->alert_active;
    result->consecutive_exceedances = ch->consecutive_exceedances;
    return VS_OK;
}

const char *vs_fw_state_name(vs_fw_state_t state) {
    switch (state) {
        case VS_FW_STATE_INIT:            return "INIT";
        case VS_FW_STATE_NORMAL:          return "NORMAL";
        case VS_FW_STATE_ALERT_TRIGGERED: return "ALERT_TRIGGERED";
        case VS_FW_STATE_ALARM_SUSTAINED: return "ALARM_SUSTAINED";
        case VS_FW_STATE_RECOVERED:       return "RECOVERED";
        case VS_FW_STATE_FAULT:           return "FAULT";
        default:                          return "UNKNOWN";
    }
}

const char *vs_fw_action_name(vs_fw_action_t action) {
    switch (action) {
        case VS_FW_ACT_NOMINAL_MONITOR:        return "NOMINAL_MONITOR";
        case VS_FW_ACT_RAISE_ALARM:            return "RAISE_ALARM";
        case VS_FW_ACT_HOLD_ALARM:             return "HOLD_ALARM";
        case VS_FW_ACT_CLEAR_ALARM:            return "CLEAR_ALARM";
        case VS_FW_ACT_ENTER_FAULT_SAFE:       return "ENTER_FAULT_SAFE";
        case VS_FW_ACT_REJECT_UNKNOWN_CHANNEL: return "REJECT_UNKNOWN_CHANNEL";
        default:                               return "UNKNOWN";
    }
}

const char *vs_error_name(vs_error_t err) {
    switch (err) {
        case VS_OK:                  return "VS_OK";
        case VS_ERR_NULL_PTR:        return "VS_ERR_NULL_PTR";
        case VS_ERR_EMPTY_INPUT:     return "VS_ERR_EMPTY_INPUT";
        case VS_ERR_MISSING_FIELD:   return "VS_ERR_MISSING_FIELD";
        case VS_ERR_INVALID_TYPE:    return "VS_ERR_INVALID_TYPE";
        case VS_ERR_UNKNOWN_SENSOR:  return "VS_ERR_UNKNOWN_SENSOR";
        case VS_ERR_UNKNOWN_STATUS:  return "VS_ERR_UNKNOWN_STATUS";
        case VS_ERR_OUT_OF_RANGE:    return "VS_ERR_OUT_OF_RANGE";
        case VS_ERR_SCHEMA_MISMATCH: return "VS_ERR_SCHEMA_MISMATCH";
        default:                     return "VS_ERR_UNKNOWN";
    }
}

/* --- Minimal CSV parser for host-side simulation CLI --- */

static size_t split_csv_line(char *line, char *fields[], size_t max_fields) {
    size_t count = 0;
    char *p = line;
    /* Strip trailing CR/LF */
    size_t len = strlen(p);
    while (len > 0 && (p[len - 1] == '\n' || p[len - 1] == '\r')) {
        p[--len] = '\0';
    }

    while (count < max_fields) {
        fields[count++] = p;
        char *comma = strchr(p, ',');
        if (comma == NULL) {
            break;
        }
        *comma = '\0';
        p = comma + 1;
    }
    return count;
}

static int find_col(char *headers[], size_t n_cols, const char *name) {
    for (size_t i = 0; i < n_cols; i++) {
        if (strcmp(headers[i], name) == 0) {
            return (int)i;
        }
    }
    return -1;
}

int main(int argc, char *argv[]) {
    if (argc < 2) {
        fprintf(stderr, "Usage: %s <input_csv>\n", argv[0]);
        return 2;
    }

    FILE *fp = fopen(argv[1], "r");
    if (fp == NULL) {
        printf("DATASET_ERROR=VS_ERR_EMPTY_INPUT\n");
        return 1;
    }

    char line[LINE_BUF_SIZE];
    if (fgets(line, sizeof(line), fp) == NULL) {
        fclose(fp);
        printf("DATASET_ERROR=VS_ERR_EMPTY_INPUT\n");
        return 1;
    }

    char *headers[MAX_CSV_COLS];
    size_t n_cols = split_csv_line(line, headers, MAX_CSV_COLS);
    int idx_id = find_col(headers, n_cols, "sample_id");
    int idx_ts = find_col(headers, n_cols, "timestamp");
    int idx_sensor = find_col(headers, n_cols, "sensor");
    int idx_val = find_col(headers, n_cols, "value");
    int idx_thr = find_col(headers, n_cols, "threshold");
    int idx_status = find_col(headers, n_cols, "status");

    if (idx_id < 0 || idx_ts < 0 || idx_sensor < 0 ||
        idx_val < 0 || idx_thr < 0 || idx_status < 0) {
        fclose(fp);
        printf("DATASET_ERROR=VS_ERR_SCHEMA_MISMATCH\n");
        return 1;
    }

    vs_fw_sim_ctx_t ctx;
    vs_fw_init(&ctx);

    size_t valid_count = 0;
    size_t invalid_count = 0;

    printf("tick,sample_id,sensor,read_status,validation_status,prev_state,firmware_state,alert_active,consecutive_exceedances,firmware_action\n");

    while (fgets(line, sizeof(line), fp) != NULL) {
        if (str_is_blank(line)) {
            continue;
        }
        char *cols[MAX_CSV_COLS];
        for (size_t i = 0; i < MAX_CSV_COLS; i++) {
            cols[i] = "";
        }
        split_csv_line(line, cols, MAX_CSV_COLS);

        vs_raw_sample_t raw = {
            .sample_id = cols[idx_id],
            .timestamp = cols[idx_ts],
            .sensor = cols[idx_sensor],
            .value_raw = cols[idx_val],
            .threshold_raw = cols[idx_thr],
            .status = cols[idx_status],
        };

        vs_fw_step_result_t step;
        vs_fw_step(&ctx, &raw, &step);

        if (step.sample_valid) {
            valid_count++;
        } else {
            invalid_count++;
        }

        char clean_id[64];
        char clean_sensor[64];
        trim_copy(clean_id, sizeof(clean_id), raw.sample_id);
        trim_copy(clean_sensor, sizeof(clean_sensor), raw.sensor);

        printf("%zu,%s,%s,%s,%s,%s,%s,%s,%zu,%s\n",
               step.tick,
               clean_id[0] ? clean_id : "<EMPTY>",
               clean_sensor[0] ? clean_sensor : "UNSPECIFIED",
               vs_error_name(step.read_status),
               step.sample_valid ? "VALID" : "INVALID",
               step.channel_known ? vs_fw_state_name(step.prev_state) : "UNSPECIFIED",
               vs_fw_state_name(step.next_state),
               step.alert_active ? "True" : "False",
               step.consecutive_exceedances,
               vs_fw_action_name(step.action));
    }

    fclose(fp);

    if (ctx.tick == 0) {
        printf("DATASET_ERROR=VS_ERR_EMPTY_INPUT\n");
        return 1;
    }

    printf("SUMMARY total=%zu valid=%zu invalid=%zu\n", ctx.tick, valid_count, invalid_count);
    return invalid_count == 0 ? 0 : 1;
}

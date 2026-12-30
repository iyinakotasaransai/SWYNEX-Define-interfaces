/**
 * @file virtual_sensor.h
 * @brief Virtual Sensor Interface Specification Header (Embedded Systems Task 01)
 *
 * Defines the virtual sensor channels, engineering units, validation error codes,
 * and normalized telemetry sample structures for the simulated sensor monitor.
 * All sample inputs are synthetic/fictional practice data.
 */

#ifndef VIRTUAL_SENSOR_H
#define VIRTUAL_SENSOR_H

#include <stdbool.h>
#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

/** Supported virtual sensor channels */
typedef enum {
    VS_SENSOR_VOLTAGE = 0,
    VS_SENSOR_CURRENT = 1,
    VS_SENSOR_TEMPERATURE = 2
} vs_sensor_type_t;

/** Engineering units bound to each sensor channel */
typedef enum {
    VS_UNIT_VOLTS = 0,    /**< "V"    - Volts DC */
    VS_UNIT_AMPERES = 1,  /**< "A"    - Amperes DC */
    VS_UNIT_CELSIUS = 2   /**< "degC" - Degrees Celsius */
} vs_unit_t;

/** Sample alert workflow states */
typedef enum {
    VS_STATUS_OPEN = 0,
    VS_STATUS_PENDING = 1,
    VS_STATUS_CLOSED = 2
} vs_alert_status_t;

/** Interface status and error codes (no silent missing-value replacement) */
typedef enum {
    VS_OK = 0,
    VS_ERR_NULL_PTR = -1,
    VS_ERR_EMPTY_INPUT = -2,
    VS_ERR_MISSING_FIELD = -3,
    VS_ERR_INVALID_TYPE = -4,
    VS_ERR_UNKNOWN_SENSOR = -5,
    VS_ERR_UNKNOWN_STATUS = -6,
    VS_ERR_OUT_OF_RANGE = -7,
    VS_ERR_SCHEMA_MISMATCH = -8
} vs_error_t;

/** Metadata and physical bounds for a virtual sensor channel */
typedef struct {
    vs_sensor_type_t sensor;
    vs_unit_t unit;
    const char *sensor_name;
    const char *unit_symbol;
    double value_min;
    double value_max;
    double threshold_min;
    bool threshold_min_exclusive;
    double threshold_max;
    double resolution;
} vs_channel_spec_t;

/** Raw unvalidated sample record matching the 6 input fields */
typedef struct {
    const char *sample_id;   /**< Synthetic text identifier (e.g., "SAMPLE-0001") */
    const char *timestamp;   /**< ISO-8601 UTC string (YYYY-MM-DDTHH:MM:SSZ) */
    const char *sensor;      /**< "voltage" | "current" | "temperature" */
    const char *value_raw;   /**< Raw text or numeric representation; empty -> VS_ERR_MISSING_FIELD */
    const char *threshold_raw;
    const char *status;      /**< "open" | "pending" | "closed" */
} vs_raw_sample_t;

/** Validated and unit-annotated virtual sensor output frame */
typedef struct {
    char sample_id[32];
    char timestamp[32];
    vs_sensor_type_t sensor;
    vs_unit_t unit;
    const char *unit_symbol;
    double value;
    double threshold;
    vs_alert_status_t status;
    bool threshold_exceeded;
} vs_validated_sample_t;

/**
 * @brief Retrieve channel unit and physical constraint bounds for a sensor type.
 * @param sensor   Sensor channel enum.
 * @param out_spec Non-null pointer receiving channel metadata.
 * @return VS_OK on success, VS_ERR_NULL_PTR or VS_ERR_UNKNOWN_SENSOR on error.
 */
vs_error_t vs_get_channel_spec(vs_sensor_type_t sensor, vs_channel_spec_t *out_spec);

/**
 * @brief Validate a raw sample against interface rules without silent defaults.
 * @param raw Non-null pointer to raw 6-field input sample.
 * @param out Non-null pointer receiving validated unit-annotated output.
 * @return VS_OK if valid; specific vs_error_t code on first or composite violation.
 */
vs_error_t vs_validate_sample(const vs_raw_sample_t *raw, vs_validated_sample_t *out);

#ifdef __cplusplus
}
#endif

#endif /* VIRTUAL_SENSOR_H */

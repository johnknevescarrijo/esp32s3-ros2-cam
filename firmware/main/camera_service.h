#pragma once

#include <stdbool.h>
#include "esp_camera.h"
#include "esp_err.h"

/**
 * @brief Initialize the ESP32-S3 camera driver using Kconfig board/sensor settings.
 *
 * Uses PSRAM (CAMERA_FB_IN_PSRAM, fb_count=2, CAMERA_GRAB_LATEST) when available
 * and falls back safely to DRAM (fb_count=1, CAMERA_GRAB_WHEN_EMPTY) otherwise.
 */
esp_err_t camera_service_init(void);

/**
 * @brief Return true if the camera driver initialized successfully.
 */
bool camera_service_is_ready(void);

/**
 * @brief Capture a frame buffer from the camera.
 */
camera_fb_t *camera_service_fb_get(void);

/**
 * @brief Return a previously acquired frame buffer to the driver.
 */
void camera_service_fb_return(camera_fb_t *fb);

/**
 * @brief Return the human-readable board preset name.
 */
const char *camera_service_board_name(void);

/**
 * @brief Return the configured frame size label (e.g. "VGA").
 */
const char *camera_service_framesize_name(void);

/**
 * @brief Return the configured JPEG quality factor.
 */
int camera_service_jpeg_quality(void);

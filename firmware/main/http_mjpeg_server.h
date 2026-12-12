#pragma once

#include "esp_http_server.h"

/**
 * @brief Start the HTTP MJPEG server on CONFIG_CAMERA_HTTP_PORT.
 *
 * Exposes:
 *  - GET /        HTML live preview page
 *  - GET /stream  MJPEG multipart/x-mixed-replace stream
 *  - GET /capture Single JPEG snapshot
 *  - GET /status  JSON device & camera status
 *
 * @return Server handle on success, NULL on failure.
 */
httpd_handle_t http_mjpeg_server_start(void);

/**
 * @brief Stop the running HTTP MJPEG server.
 */
void http_mjpeg_server_stop(httpd_handle_t server);

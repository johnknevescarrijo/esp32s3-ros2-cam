#pragma once

#include <stdbool.h>
#include <stddef.h>
#include "esp_err.h"

/**
 * @brief Initialize Wi-Fi in STA mode and connect to the configured AP.
 *
 * Blocks until the initial connection succeeds or reaches CONFIG_ESP_MAXIMUM_RETRY.
 * Automatic reconnection remains active on subsequent disconnects.
 *
 * @return ESP_OK on connection, ESP_FAIL if max retries exceeded.
 */
esp_err_t wifi_sta_init(void);

/**
 * @brief Check whether Wi-Fi STA currently has an IP address.
 */
bool wifi_sta_is_connected(void);

/**
 * @brief Copy the current IPv4 address string into buf.
 *
 * @param buf Destination buffer.
 * @param len Buffer size in bytes (at least 16 recommended).
 * @return ESP_OK if connected and copied, ESP_ERR_INVALID_STATE otherwise.
 */
esp_err_t wifi_sta_get_ip_str(char *buf, size_t len);

#include "camera_service.h"
#include "esp_err.h"
#include "esp_log.h"
#include "http_mjpeg_server.h"
#include "nvs_flash.h"
#include "sdkconfig.h"
#include "wifi_sta.h"

static const char *TAG = "app_main";

void app_main(void)
{
    esp_err_t ret = nvs_flash_init();
    if (ret == ESP_ERR_NVS_NO_FREE_PAGES || ret == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        ret = nvs_flash_init();
    }
    ESP_ERROR_CHECK(ret);

    ESP_LOGI(TAG, "Starting ESP32-S3 ROS2 MJPEG Camera firmware");

    if (camera_service_init() != ESP_OK) {
        ESP_LOGE(TAG, "Camera initialization failed; /status will report camera_ready=false");
    }

    if (wifi_sta_init() != ESP_OK) {
        ESP_LOGE(TAG, "Wi-Fi connection failed; HTTP server will not be reachable");
        return;
    }

    httpd_handle_t server = http_mjpeg_server_start();
    if (server == NULL) {
        ESP_LOGE(TAG, "Failed to start HTTP MJPEG server");
        return;
    }

    char ip_str[16] = "0.0.0.0";
    if (wifi_sta_get_ip_str(ip_str, sizeof(ip_str)) == ESP_OK) {
        ESP_LOGI(TAG, "Ready! Preview: http://%s:%d/ | Stream: http://%s:%d/stream",
                 ip_str, CONFIG_CAMERA_HTTP_PORT,
                 ip_str, CONFIG_CAMERA_HTTP_PORT);
    }
}

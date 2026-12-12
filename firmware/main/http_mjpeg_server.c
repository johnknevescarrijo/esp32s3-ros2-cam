#include "http_mjpeg_server.h"

#include <stdio.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "lwip/sockets.h"
#include "camera_service.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_system.h"
#include "sdkconfig.h"
#include "wifi_sta.h"

#define STREAM_BOUNDARY "frame"
#define STREAM_CONTENT_TYPE "multipart/x-mixed-replace;boundary=" STREAM_BOUNDARY
#define STREAM_PART_HEADER "--" STREAM_BOUNDARY "\r\nContent-Type: image/jpeg\r\nContent-Length: %zu\r\n\r\n"

static const char *TAG = "http_mjpeg_server";

static esp_err_t index_handler(httpd_req_t *req)
{
    static const char html_page[] =
        "<!DOCTYPE html><html><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
        "<title>ESP32-S3 ROS2 Camera</title>"
        "<style>body{font-family:sans-serif;background:#111;color:#eee;text-align:center;margin:2rem;}"
        "img{max-width:100%%;border:2px solid #444;border-radius:8px;}"
        "a{color:#4fc3f7;margin:0 12px;}</style></head>"
        "<body><h1>ESP32-S3 MJPEG Camera</h1>"
        "<p><img src=\"/stream\" alt=\"Live Stream\"></p>"
        "<p><a href=\"/capture\">Capture JPEG</a> | <a href=\"/status\">JSON Status</a></p>"
        "</body></html>";

    httpd_resp_set_type(req, "text/html");
    return httpd_resp_send(req, html_page, HTTPD_RESP_USE_STRLEN);
}

static esp_err_t capture_handler(httpd_req_t *req)
{
    if (!camera_service_is_ready()) {
        httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "Camera not initialized");
        return ESP_FAIL;
    }

    camera_fb_t *fb = camera_service_fb_get();
    if (fb == NULL) {
        ESP_LOGE(TAG, "Camera capture failed");
        httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "Camera capture failed");
        return ESP_FAIL;
    }

    httpd_resp_set_type(req, "image/jpeg");
    httpd_resp_set_hdr(req, "Content-Disposition", "inline; filename=capture.jpg");
    httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");

    esp_err_t res = httpd_resp_send(req, (const char *)fb->buf, fb->len);
    camera_service_fb_return(fb);
    return res;
}

static esp_err_t stream_handler(httpd_req_t *req)
{
    if (!camera_service_is_ready()) {
        httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "Camera not initialized");
        return ESP_FAIL;
    }

    esp_err_t res = httpd_resp_set_type(req, STREAM_CONTENT_TYPE);
    if (res != ESP_OK) {
        return res;
    }
    httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");
    httpd_resp_set_hdr(req, "Cache-Control", "no-store, no-cache, must-revalidate");

    char part_buf[128];
    int consecutive_failures = 0;
    int sockfd = httpd_req_to_sockfd(req);
    if (sockfd >= 0) {
        int nodelay = 1;
        setsockopt(sockfd, IPPROTO_TCP, TCP_NODELAY, &nodelay, sizeof(nodelay));
    }
    ESP_LOGI(TAG, "MJPEG stream client connected");

    while (true) {
        camera_fb_t *fb = camera_service_fb_get();
        if (fb == NULL) {
            consecutive_failures++;
            ESP_LOGW(TAG, "Failed to acquire frame (%d/3)", consecutive_failures);
            if (consecutive_failures >= 3) {
                res = ESP_FAIL;
                break;
            }
            vTaskDelay(pdMS_TO_TICKS(50));
            continue;
        }
        consecutive_failures = 0;

        int hlen = snprintf(part_buf, sizeof(part_buf), STREAM_PART_HEADER, fb->len);
        if (hlen < 0 || hlen >= (int)sizeof(part_buf)) {
            camera_service_fb_return(fb);
            res = ESP_FAIL;
            break;
        }

        res = httpd_resp_send_chunk(req, part_buf, hlen);
        if (res == ESP_OK) {
            res = httpd_resp_send_chunk(req, (const char *)fb->buf, fb->len);
        }
        if (res == ESP_OK) {
            res = httpd_resp_send_chunk(req, "\r\n", 2);
        }

        camera_service_fb_return(fb);

        if (res != ESP_OK) {
            ESP_LOGI(TAG, "MJPEG stream client disconnected");
            break;
        }
    }

    return res;
}

static esp_err_t status_handler(httpd_req_t *req)
{
    char ip_str[16] = "0.0.0.0";
    wifi_sta_get_ip_str(ip_str, sizeof(ip_str));

    size_t free_heap = esp_get_free_heap_size();
    size_t free_psram = heap_caps_get_free_size(MALLOC_CAP_SPIRAM);

    char json_buf[384];
    int len = snprintf(
        json_buf,
        sizeof(json_buf),
        "{\"board\":\"%s\",\"resolution\":\"%s\",\"jpeg_quality\":%d,"
        "\"camera_ready\":%s,\"wifi_connected\":%s,\"ip\":\"%s\","
        "\"http_port\":%d,\"free_heap\":%zu,\"free_psram\":%zu}",
        camera_service_board_name(),
        camera_service_framesize_name(),
        camera_service_jpeg_quality(),
        camera_service_is_ready() ? "true" : "false",
        wifi_sta_is_connected() ? "true" : "false",
        ip_str,
        CONFIG_CAMERA_HTTP_PORT,
        free_heap,
        free_psram);

    if (len < 0 || len >= (int)sizeof(json_buf)) {
        httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "Status buffer overflow");
        return ESP_FAIL;
    }

    httpd_resp_set_type(req, "application/json");
    httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");
    return httpd_resp_send(req, json_buf, len);
}

httpd_handle_t http_mjpeg_server_start(void)
{
    httpd_config_t config = HTTPD_DEFAULT_CONFIG();
    config.server_port = CONFIG_CAMERA_HTTP_PORT;
    config.ctrl_port = CONFIG_CAMERA_HTTP_PORT + 32768;
    config.max_uri_handlers = 8;
    config.stack_size = 6144;
    config.lru_purge_enable = true;
    config.send_wait_timeout = 10;
    config.recv_wait_timeout = 10;

    httpd_handle_t server = NULL;
    esp_err_t err = httpd_start(&server, &config);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "Failed to start HTTP server on port %d: %s",
                 config.server_port, esp_err_to_name(err));
        return NULL;
    }

    const httpd_uri_t routes[] = {
        { .uri = "/",        .method = HTTP_GET, .handler = index_handler,   .user_ctx = NULL },
        { .uri = "/stream",  .method = HTTP_GET, .handler = stream_handler,  .user_ctx = NULL },
        { .uri = "/capture", .method = HTTP_GET, .handler = capture_handler, .user_ctx = NULL },
        { .uri = "/status",  .method = HTTP_GET, .handler = status_handler,  .user_ctx = NULL },
    };

    for (size_t i = 0; i < sizeof(routes) / sizeof(routes[0]); i++) {
        httpd_register_uri_handler(server, &routes[i]);
    }

    ESP_LOGI(TAG, "HTTP MJPEG server started on port %d", config.server_port);
    return server;
}

void http_mjpeg_server_stop(httpd_handle_t server)
{
    if (server != NULL) {
        httpd_stop(server);
    }
}

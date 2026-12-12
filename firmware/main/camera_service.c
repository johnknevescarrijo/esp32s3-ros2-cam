#include "camera_service.h"

#include "board_pins.h"
#include "esp_log.h"
#include "esp_psram.h"
#include "sdkconfig.h"

static const char *TAG = "camera_service";
static bool s_camera_ready = false;

static framesize_t configured_framesize(void)
{
#if defined(CONFIG_CAMERA_FRAME_SIZE_QVGA)
    return FRAMESIZE_QVGA;
#elif defined(CONFIG_CAMERA_FRAME_SIZE_SVGA)
    return FRAMESIZE_SVGA;
#else
    return FRAMESIZE_VGA;
#endif
}

const char *camera_service_framesize_name(void)
{
#if defined(CONFIG_CAMERA_FRAME_SIZE_QVGA)
    return "QVGA (320x240)";
#elif defined(CONFIG_CAMERA_FRAME_SIZE_SVGA)
    return "SVGA (800x600)";
#else
    return "VGA (640x480)";
#endif
}

const char *camera_service_board_name(void)
{
    return CAM_BOARD_NAME;
}

int camera_service_jpeg_quality(void)
{
    return CONFIG_CAMERA_JPEG_QUALITY;
}

esp_err_t camera_service_init(void)
{
    const bool has_psram = esp_psram_is_initialized();
    framesize_t frame_size = configured_framesize();

    if (!has_psram && frame_size > FRAMESIZE_QVGA) {
        ESP_LOGW(TAG, "PSRAM not detected; clamping frame size to QVGA for DRAM fallback");
        frame_size = FRAMESIZE_QVGA;
    }

    camera_config_t config = {
        .pin_pwdn = CAM_PIN_PWDN,
        .pin_reset = CAM_PIN_RESET,
        .pin_xclk = CAM_PIN_XCLK,
        .pin_sccb_sda = CAM_PIN_SIOD,
        .pin_sccb_scl = CAM_PIN_SIOC,

        .pin_d7 = CAM_PIN_D7,
        .pin_d6 = CAM_PIN_D6,
        .pin_d5 = CAM_PIN_D5,
        .pin_d4 = CAM_PIN_D4,
        .pin_d3 = CAM_PIN_D3,
        .pin_d2 = CAM_PIN_D2,
        .pin_d1 = CAM_PIN_D1,
        .pin_d0 = CAM_PIN_D0,
        .pin_vsync = CAM_PIN_VSYNC,
        .pin_href = CAM_PIN_HREF,
        .pin_pclk = CAM_PIN_PCLK,

        .xclk_freq_hz = CONFIG_CAMERA_XCLK_FREQ,
        .ledc_timer = LEDC_TIMER_0,
        .ledc_channel = LEDC_CHANNEL_0,

        .pixel_format = PIXFORMAT_JPEG,
        .frame_size = frame_size,
        .jpeg_quality = CONFIG_CAMERA_JPEG_QUALITY,
        .fb_count = has_psram ? 2 : 1,
        .fb_location = has_psram ? CAMERA_FB_IN_PSRAM : CAMERA_FB_IN_DRAM,
        .grab_mode = has_psram ? CAMERA_GRAB_LATEST : CAMERA_GRAB_WHEN_EMPTY,
    };

    ESP_LOGI(TAG, "Initializing camera (%s), PSRAM=%s, fb_count=%d, quality=%d, xclk=%d Hz",
             CAM_BOARD_NAME,
             has_psram ? "yes" : "no",
             config.fb_count,
             config.jpeg_quality,
             config.xclk_freq_hz);

    esp_err_t err = esp_camera_init(&config);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "Camera init failed: %s (0x%x)", esp_err_to_name(err), err);
        s_camera_ready = false;
        return err;
    }

    sensor_t *s = esp_camera_sensor_get();
    if (s != NULL && s->id.PID == OV3660_PID) {
        s->set_vflip(s, 1);
        s->set_brightness(s, 1);
        s->set_saturation(s, -2);
        ESP_LOGI(TAG, "Applied OV3660 sensor tuning (vflip=1, brightness=1, saturation=-2)");
    }

    s_camera_ready = true;
    ESP_LOGI(TAG, "Camera initialized successfully (xclk=%d Hz, sensor PID=0x%04x)",
             config.xclk_freq_hz,
             s != NULL ? s->id.PID : 0);
    return ESP_OK;
}

bool camera_service_is_ready(void)
{
    return s_camera_ready;
}

camera_fb_t *camera_service_fb_get(void)
{
    if (!s_camera_ready) {
        return NULL;
    }
    return esp_camera_fb_get();
}

void camera_service_fb_return(camera_fb_t *fb)
{
    if (fb != NULL) {
        esp_camera_fb_return(fb);
    }
}

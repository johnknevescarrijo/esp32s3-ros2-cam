#pragma once

#include "sdkconfig.h"

#if defined(CONFIG_CAMERA_BOARD_FREENOVE_S3)
#define CAM_BOARD_NAME "Freenove ESP32-S3-WROOM CAM"
#define CAM_PIN_PWDN  (-1)
#define CAM_PIN_RESET (-1)
#define CAM_PIN_XCLK  15
#define CAM_PIN_SIOD  4
#define CAM_PIN_SIOC  5
#define CAM_PIN_D7    16 /* Y9 */
#define CAM_PIN_D6    17 /* Y8 */
#define CAM_PIN_D5    18 /* Y7 */
#define CAM_PIN_D4    12 /* Y6 */
#define CAM_PIN_D3    10 /* Y5 */
#define CAM_PIN_D2    8  /* Y4 */
#define CAM_PIN_D1    9  /* Y3 */
#define CAM_PIN_D0    11 /* Y2 */
#define CAM_PIN_VSYNC 6
#define CAM_PIN_HREF  7
#define CAM_PIN_PCLK  13

#elif defined(CONFIG_CAMERA_BOARD_XIAO_S3_SENSE)
#define CAM_BOARD_NAME "Seeed XIAO ESP32S3 Sense"
#define CAM_PIN_PWDN  (-1)
#define CAM_PIN_RESET (-1)
#define CAM_PIN_XCLK  10
#define CAM_PIN_SIOD  40
#define CAM_PIN_SIOC  39
#define CAM_PIN_D7    48 /* Y9 */
#define CAM_PIN_D6    11 /* Y8 */
#define CAM_PIN_D5    12 /* Y7 */
#define CAM_PIN_D4    14 /* Y6 */
#define CAM_PIN_D3    16 /* Y5 */
#define CAM_PIN_D2    18 /* Y4 */
#define CAM_PIN_D1    17 /* Y3 */
#define CAM_PIN_D0    15 /* Y2 */
#define CAM_PIN_VSYNC 38
#define CAM_PIN_HREF  47
#define CAM_PIN_PCLK  13

#elif defined(CONFIG_CAMERA_BOARD_ESP32S3_EYE)
#define CAM_BOARD_NAME "Espressif ESP32-S3-EYE"
#define CAM_PIN_PWDN  (-1)
#define CAM_PIN_RESET (-1)
#define CAM_PIN_XCLK  15
#define CAM_PIN_SIOD  4
#define CAM_PIN_SIOC  5
#define CAM_PIN_D7    16 /* Y9 */
#define CAM_PIN_D6    17 /* Y8 */
#define CAM_PIN_D5    18 /* Y7 */
#define CAM_PIN_D4    12 /* Y6 */
#define CAM_PIN_D3    10 /* Y5 */
#define CAM_PIN_D2    8  /* Y4 */
#define CAM_PIN_D1    9  /* Y3 */
#define CAM_PIN_D0    11 /* Y2 */
#define CAM_PIN_VSYNC 6
#define CAM_PIN_HREF  7
#define CAM_PIN_PCLK  13

#else
#error "No camera board preset selected in Kconfig"
#endif

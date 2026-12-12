# esp32s3-ros2-cam

End-to-end robotics vision pipeline connecting an **ESP32-S3-WROOM CAM** (custom **ESP-IDF** HTTP MJPEG firmware) to **Dockerized ROS 2 Jazzy** via a Python MJPEG bridge (`esp32s3_cam_bridge`) and a real-time **OpenCV** computer vision node (`esp32s3_vision`).

## Highlights

- **Dedicated ESP-IDF Firmware**: Runs on ESP32-S3-WROOM CAM (OV3660 / OV2640) with Octal PSRAM, 240 MHz CPU, camera task pinned to Core 1, `WIFI_PS_NONE`, `TCP_NODELAY`, and hardware-validated OV3660 tuning (`vflip=1`, neutral `saturation=0`).
- **Resilient ROS 2 MJPEG Bridge (`esp32s3_cam_bridge`)**: Consumes the ESP32-S3 HTTP MJPEG stream with automatic reconnection and publishes `sensor_msgs/Image`, `sensor_msgs/CompressedImage`, and `sensor_msgs/CameraInfo`.
- **Dynamic OpenCV Vision Node (`esp32s3_vision`)**: Supports runtime-switchable `motion` (adaptive background differencing + bounding boxes), `edges` (Canny edge overlay), and `both` modes without restarting the node.
- **Dockerized ROS 2 Jazzy Environment**: Host-networked container with X11/DRI GPU passthrough and SELinux `label=disable` support for seamless `rqt_image_view` and `RViz2` visualization on Linux (including Fedora/Wayland).

---

## System Architecture

```mermaid
flowchart LR
    CAM["ESP32-S3 CAM (OV3660 / OV2640)<br/>ESP-IDF HTTP Server :81/stream"] -->|"2.4 GHz Wi-Fi LAN<br/>HTTP MJPEG"| BRIDGE["Docker ROS 2 Jazzy<br/>mjpeg_bridge_node"]
    BRIDGE -->|"/camera/image_raw<br/>/camera/image_raw/compressed<br/>/camera/camera_info"| VISION["vision_processor_node<br/>(OpenCV)"]
    VISION -->|"/camera/vision/image_raw<br/>/camera/vision/motion_detected"| VIZ["rqt_image_view / RViz2"]
```

### Core Components

1. **Firmware (`firmware/`)**: Connects the ESP32-S3 to a 2.4 GHz Wi-Fi network in STA mode and serves an HTTP server on port `81` with `/stream` (MJPEG), `/capture` (single JPEG), `/status` (JSON diagnostics), and `/` (HTML preview).
2. **ROS 2 Bridge (`ros2_ws/src/esp32s3_cam_bridge/`)**: `mjpeg_bridge_node` streams frames from `ESP32_STREAM_URL`, decodes JPEGs, and publishes standard ROS 2 camera topics with configurable QoS and frame rate throttling.
3. **OpenCV Vision (`ros2_ws/src/esp32s3_vision/`)**: `vision_processor_node` subscribes to `/camera/image_raw`, runs motion/edge detection, publishes annotated frames and motion boolean events, and ships with `cam_vision.launch.py` and `esp32s3_cam.rviz`.

---

## Repository Structure

```text
esp32s3-ros2-cam/
├── .env.example                            # Sample environment variables (ROS_DOMAIN_ID, ESP32_STREAM_URL, DISPLAY)
├── .gitignore                              # Ignores ESP-IDF build/sdkconfig, colcon artifacts, and Python caches
├── docker-compose.yml                      # ROS 2 Jazzy container definition (host network, X11, /dev/dri, SELinux label=disable)
├── README.md
├── firmware/                               # ESP-IDF project for ESP32-S3-WROOM CAM
│   ├── CMakeLists.txt
│   ├── README.md                           # Pinout presets and menuconfig details
│   ├── sdkconfig.defaults                  # Default 240 MHz CPU, 8MB Flash, Octal PSRAM, 10 MHz XCLK, Core 1 camera
│   └── main/
│       ├── app_main.c                      # Application entry point
│       ├── board_pins.h                    # Pin mappings for Freenove S3, XIAO S3 Sense, and ESP32-S3-EYE
│       ├── camera_service.c / .h           # esp_camera initialization and OV3660 tuning
│       ├── http_mjpeg_server.c / .h        # HTTP server (/, /stream, /capture, /status) with TCP_NODELAY
│       ├── wifi_sta.c / .h                 # Wi-Fi STA connection with WIFI_PS_NONE
│       └── Kconfig.projbuild               # Custom menuconfig options
├── ros2_ws/
│   └── src/
│       ├── esp32s3_cam_bridge/             # HTTP MJPEG -> ROS 2 topics package
│       │   ├── config/cam_bridge.yaml
│       │   ├── esp32s3_cam_bridge/mjpeg_bridge_node.py
│       │   ├── launch/cam_bridge.launch.py
│       │   └── test/
│       └── esp32s3_vision/                 # OpenCV vision node, integrated launch, and RViz2 config
│           ├── config/vision_processor.yaml
│           ├── esp32s3_vision/vision_processor_node.py
│           ├── launch/cam_vision.launch.py
│           ├── rviz/esp32s3_cam.rviz
│           └── test/
└── scripts/
    └── ros2_shell.sh                       # Interactive shell helper with automatic xhost +local:docker setup
```

---

## Hardware & Software Prerequisites

- **Hardware**:
  - **ESP32-S3-WROOM CAM** (default preset: **Freenove ESP32-S3-WROOM CAM N8R8 / N16R8** with OV3660 or OV2640).
  - Additional board presets selectable in `menuconfig`: **Seeed Studio XIAO ESP32S3 Sense** and **Espressif ESP32-S3-EYE**.
  - 2.4 GHz Wi-Fi network (ESP32-S3 does not support 5 GHz Wi-Fi).
- **Firmware Toolchain**:
  - **ESP-IDF** installed on the host (tested with ESP-IDF `v6.1-dev`, target `esp32s3`).
- **ROS 2 & Container Runtime**:
  - **Docker** and **Docker Compose v2** with the local ROS 2 Jazzy image `ros2_config-jazzy:latest`.
  - Linux user added to the `dialout` (serial flashing) and `docker` groups.

---

## Quick Start

### Step 1 — Configure and Flash the ESP32-S3 Firmware

1. Export the ESP-IDF environment on your host:
   ```bash
   source ~/esp/esp-idf/export.sh
   ```

2. Set the target to `esp32s3` and open `menuconfig`:
   ```bash
   cd firmware
   idf.py set-target esp32s3
   idf.py menuconfig
   ```
   Under **`ESP32-S3 ROS2 Camera Configuration`**, configure:
   - **Wi-Fi SSID**: `<YOUR_2.4GHZ_SSID>`
   - **Wi-Fi Password**: `<YOUR_WIFI_PASSWORD>`
   - **Camera Board Pinout Preset**: Freenove ESP32-S3-WROOM CAM (default), Seeed XIAO ESP32S3 Sense, or ESP32-S3-EYE
   - **HTTP MJPEG Server Port**: `81` (default)
   - **Camera Frame Size**: `VGA (640x480)` (default)
   - **JPEG Quality**: `12` (range `4–63`, lower = higher quality)

   **Built-in stability defaults** (`sdkconfig.defaults` & firmware):
   - **240 MHz CPU** frequency with **Octal PSRAM** (80 MHz) and **8 MB Flash**
   - **10 MHz XCLK** camera master clock and camera task pinned to **Core 1**
   - **`WIFI_PS_NONE`** (Wi-Fi power saving disabled to prevent frame stalls)
   - **OV3660 sensor tuning**: `vflip=1` and neutral `saturation=0` (prevents washed-out/tinted colors)
   - **`TCP_NODELAY`** and **`lru_purge_enable = true`** on the HTTP server

3. Build, flash, and open the serial monitor:
   ```bash
   idf.py -p /dev/ttyACM0 build flash monitor
   ```

4. Note the assigned IP address in the serial output:
   ```text
   I (xxxx) wifi_sta: Got IP: <ESP32_IP>
   I (xxxx) http_mjpeg: MJPEG stream URL: http://<ESP32_IP>:81/stream
   ```

   **Available HTTP Endpoints**:
   - `GET /` — Minimal HTML live preview page
   - `GET /stream` — Continuous `multipart/x-mixed-replace` MJPEG stream (port `81`)
   - `GET /capture` — Single JPEG snapshot
   - `GET /status` — JSON status (sensor info, frame size, Wi-Fi RSSI, uptime)

---

### Step 2 — Start the ROS 2 Jazzy Container & Build the Workspace

1. Create `.env` from `.env.example` in the repository root and set your ESP32-S3 IP:
   ```bash
   cp .env.example .env
   # Edit ESP32_STREAM_URL=http://<ESP32_IP>:81/stream
   ```

2. Start the ROS 2 Jazzy container in detached mode:
   ```bash
   docker compose up -d
   ```

3. Build the ROS 2 workspace inside the container:
   ```bash
   docker compose exec ros2 bash -lc "source /opt/ros/jazzy/setup.bash && colcon build"
   ```
   *(Tip: you can also open an interactive shell in the running container anytime using `./scripts/ros2_shell.sh`.)*

---

### Step 3 — Launch the Bridge + OpenCV Vision Pipeline

Run the integrated launch file (`mjpeg_bridge_node` + `vision_processor_node`):

```bash
docker compose exec ros2 bash -lc \
  "source /opt/ros/jazzy/setup.bash && source install/setup.bash && \
   ros2 launch esp32s3_vision cam_vision.launch.py stream_url:=http://<ESP32_IP>:81/stream"
```

To run **only the camera bridge** without the OpenCV node:

```bash
docker compose exec ros2 bash -lc \
  "source /opt/ros/jazzy/setup.bash && source install/setup.bash && \
   ros2 launch esp32s3_cam_bridge cam_bridge.launch.py stream_url:=http://<ESP32_IP>:81/stream"
```

Available arguments for `cam_vision.launch.py`:
- `stream_url`: HTTP MJPEG stream URL (defaults to `ESP32_STREAM_URL` or `http://192.168.1.100:81/stream`)
- `frame_id`: TF `frame_id` stamped on messages (default: `esp32s3_cam_optical_frame`)
- `mode`: Initial OpenCV mode — `motion`, `edges`, or `both` (default: `motion`)
- `use_rviz`: Launch RViz2 automatically — `true` or `false` (default: `false`)

---

### Step 4 — Visualize Live Video (`rqt_image_view` & `RViz2`)

Always launch GUI tools **inside the same running `ros2` container** so they share `/dev/shm` with FastDDS.

#### `rqt_image_view`

```bash
xhost +local:docker
docker compose exec -e DISPLAY="$DISPLAY" ros2 \
  /ros_entrypoint.sh ros2 run rqt_image_view rqt_image_view /camera/vision/image_raw
```

#### `RViz2` (Preconfigured Layout)

```bash
xhost +local:docker
docker compose exec -e DISPLAY="$DISPLAY" ros2 \
  /ros_entrypoint.sh rviz2 -d /home/developer/ros2_ws/src/esp32s3_vision/rviz/esp32s3_cam.rviz
```

---

### Step 5 — Switch OpenCV Processing Modes at Runtime

Change the processing mode or thresholds dynamically without restarting the pipeline:

```bash
# Canny edge detection overlay
docker compose exec ros2 /ros_entrypoint.sh ros2 param set /vision_processor_node mode edges

# Combined motion bounding boxes + Canny edges
docker compose exec ros2 /ros_entrypoint.sh ros2 param set /vision_processor_node mode both

# Motion detection (default)
docker compose exec ros2 /ros_entrypoint.sh ros2 param set /vision_processor_node mode motion

# Monitor boolean motion detection events
docker compose exec ros2 /ros_entrypoint.sh ros2 topic echo /camera/vision/motion_detected
```

---

## ROS 2 Topics & Parameters Reference

### Published & Subscribed Topics

| Topic | Message Type | Direction | Description |
| :--- | :--- | :--- | :--- |
| `/camera/image_raw` | `sensor_msgs/msg/Image` | `mjpeg_bridge_node` → `vision_processor_node` | Decoded BGR8 raw camera frames |
| `/camera/image_raw/compressed` | `sensor_msgs/msg/CompressedImage` | Published by `mjpeg_bridge_node` | Raw JPEG frames forwarded from MJPEG stream |
| `/camera/camera_info` | `sensor_msgs/msg/CameraInfo` | Published by `mjpeg_bridge_node` | Camera metadata synchronized with frame headers |
| `/camera/vision/image_raw` | `sensor_msgs/msg/Image` | Published by `vision_processor_node` | Annotated BGR8 output with overlays |
| `/camera/vision/motion_detected` | `std_msgs/msg/Bool` | Published by `vision_processor_node` | `true` when motion contour exceeds `min_contour_area` |

### `mjpeg_bridge_node` Parameters (`cam_bridge.yaml`)

| Parameter | Default | Description |
| :--- | :--- | :--- |
| `stream_url` | `http://192.168.1.100:81/stream` | ESP32-S3 HTTP MJPEG stream URL |
| `frame_id` | `esp32s3_cam_optical_frame` | `header.frame_id` stamped on published messages |
| `publish_raw` | `true` | Enable publishing `/camera/image_raw` |
| `publish_compressed` | `true` | Enable publishing `/camera/image_raw/compressed` |
| `reconnect_interval_sec` | `2.0` | Delay before reconnecting after stream drop |
| `request_timeout_sec` | `5.0` | HTTP read/connect timeout in seconds |
| `max_fps` | `0.0` | Maximum publish rate (`0.0` = unlimited) |
| `use_best_effort_qos` | `false` | Use `BEST_EFFORT` QoS instead of `RELIABLE` |

### `vision_processor_node` Parameters (`vision_processor.yaml`)

| Parameter | Default | Description |
| :--- | :--- | :--- |
| `input_topic` | `/camera/image_raw` | Input raw image topic |
| `output_topic` | `/camera/vision/image_raw` | Output processed image topic |
| `motion_topic` | `/camera/vision/motion_detected` | Output boolean motion alert topic |
| `mode` | `motion` | Processing mode: `motion`, `edges`, or `both` |
| `min_contour_area` | `800` | Minimum contour area (px²) to trigger motion |
| `diff_threshold` | `25` | Frame difference threshold (`0–255`) |
| `bg_alpha` | `0.05` | Running background average learning rate |
| `canny_low` | `60` | Canny lower hysteresis threshold |
| `canny_high` | `150` | Canny upper hysteresis threshold |
| `use_best_effort_qos` | `false` | Use `BEST_EFFORT` QoS instead of `RELIABLE` |

---

## Running Automated Tests

Build both packages and run the full `pytest` suite (11 unit/integration tests across `esp32s3_cam_bridge` and `esp32s3_vision`) inside Docker:

```bash
docker compose run --rm ros2 bash -lc \
  "source /opt/ros/jazzy/setup.bash && colcon build && source install/setup.bash && \
   pytest /home/developer/ros2_ws/src/esp32s3_cam_bridge/test /home/developer/ros2_ws/src/esp32s3_vision/test -v"
```

---

## Troubleshooting (Real-World Notes)

### 1. Gray-to-Black Gradient or Blank Feed in `rqt_image_view`
- **Cause**: FastDDS uses shared memory (`/dev/shm`) for intra-host communication by default. Running `rqt_image_view` or `rviz2` in a *separate* container (`docker compose run`) isolates `/dev/shm` from the `ros2` container running the bridge/vision nodes, causing discovery without frame payload delivery.
- **Fix**: Always run `rqt_image_view` and `rviz2` inside the **same running `ros2` container** using `docker compose exec -e DISPLAY="$DISPLAY" ros2 /ros_entrypoint.sh ...` (as shown in Step 4).

### 2. High Latency, Packet Loss, or Stream Timeouts
- **Cause**: The ESP32-S3 only supports **2.4 GHz Wi-Fi**. If your host PC is on a 5 GHz SSID or mesh node, router bridging can introduce jitter or dropped packets. Additionally, `esp_http_server` serves **one `/stream` client at a time**.
- **Fix**: Connect your host PC to the **same 2.4 GHz SSID** as the ESP32-S3, and close any browser tabs viewing `http://<ESP32_IP>:81/stream` before launching `mjpeg_bridge_node`.

### 3. Qt/X11 `Permission denied` or Mesa `failed to load driver: iris` on Fedora (SELinux / Wayland)
- **Cause**: SELinux blocks container access to X11 sockets/DRI devices, or Xwayland rejects unauthorized local Docker clients.
- **Fix**:
  - Run `xhost +local:docker` on the host before launching GUI tools.
  - Ensure `docker-compose.yml` includes `security_opt: [label=disable]` and `devices: [/dev/dri:/dev/dri]` (already configured in this repo).
  - If GPU acceleration still fails in your environment, pass `-e LIBGL_ALWAYS_SOFTWARE=1` to `docker compose exec`.

### 4. `ros2: executable file not found` with `docker compose exec`
- **Cause**: `docker compose exec` does not run the container's entrypoint or source `/opt/ros/jazzy/setup.bash` automatically.
- **Fix**: Prefix one-off commands with `/ros_entrypoint.sh` (e.g., `docker compose exec ros2 /ros_entrypoint.sh ros2 topic list`), or wrap commands in `bash -lc "source /opt/ros/jazzy/setup.bash && ..."`.

---

## Roadmap

- [ ] Camera intrinsic calibration (`camera_calibration` YAML) for accurate `CameraInfo` distortion matrices
- [ ] AprilTag / QR code detection node for fiducial pose estimation
- [ ] Additional sensor telemetry and motor control integration via **micro-ROS** or a ROS 2 serial/Wi-Fi bridge

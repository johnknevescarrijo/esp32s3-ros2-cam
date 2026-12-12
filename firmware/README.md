# ESP32-S3 MJPEG Camera Firmware (ESP-IDF)

Firmware em **ESP-IDF** para **ESP32-S3** (com preset padrão para **Freenove ESP32-S3-WROOM CAM N8R8 / N16R8**) que expõe um servidor HTTP com stream **MJPEG** compatível com o nó ROS 2 deste repositório.

## Endpoints HTTP

Por padrão o servidor sobe na **porta `81`** (alinhada com `.env.example`):

| Rota | Método | Descrição |
|---|---|---|
| `/` | `GET` | Página HTML simples com preview ao vivo (`<img src="/stream">`) e links úteis |
| `/stream` | `GET` | Stream contínuo MJPEG (`multipart/x-mixed-replace;boundary=frame`) |
| `/capture` | `GET` | Captura única em JPEG (`image/jpeg`) |
| `/status` | `GET` | JSON com placa, resolução, qualidade JPEG, status da câmera/Wi-Fi, IP e memória livre |

## Pré-requisitos

- **ESP-IDF** instalado e configurado (testado com ESP-IDF `v6.1-dev` para alvo `esp32s3`).
- Placa **Freenove ESP32-S3-WROOM CAM** (ou `Seeed XIAO ESP32S3 Sense` / `ESP32-S3-EYE`, selecionável via `menuconfig`).

## Configuração e Build

1. Ative o ambiente do ESP-IDF:
   ```bash
   source ~/esp/esp-idf/export.sh
   ```

2. Entre na pasta do firmware e defina o alvo `esp32s3`:
   ```bash
   cd firmware
   idf.py set-target esp32s3
   ```

3. Configure Wi-Fi, preset da placa, porta HTTP e parâmetros da câmera:
   ```bash
   idf.py menuconfig
   ```
   Navegue até **`ESP32-S3 ROS2 Camera Configuration`** e ajuste:
   - `Wi-Fi SSID` e `Wi-Fi Password`
   - `Camera Board Pinout Preset` (padrão: `Freenove ESP32-S3-WROOM CAM`)
   - `HTTP MJPEG Server Port` (padrão: `81`)
   - `Camera Frame Size` (`QVGA`, `VGA` padrão, `SVGA`)
   - `JPEG Quality` (padrão: `12`)

4. Compile, grave na placa e abra o monitor serial:
   ```bash
   idf.py build flash monitor
   ```
   > Dica: Se precisar especificar a porta serial, use `idf.py -p /dev/ttyACM0 flash monitor` (ou `/dev/ttyUSB0`).

5. Ao conectar no Wi-Fi, o log serial exibirá o IP obtido e a URL pronta para usar no `.env` do ROS 2:
   ```text
   I (xxxx) wifi_sta: Got IP: 192.168.1.100
   I (xxxx) wifi_sta: MJPEG stream URL: http://192.168.1.100:81/stream
   ```

## Pinagem Padrão (Freenove ESP32-S3-WROOM CAM)

| Sinal | GPIO | Sinal | GPIO |
|---|---|---|---|
| `PWDN` | `-1` | `Y9 (D7)` | `16` |
| `RESET` | `-1` | `Y8 (D6)` | `17` |
| `XCLK` | `15` | `Y7 (D5)` | `18` |
| `SIOD (SDA)` | `4` | `Y6 (D4)` | `12` |
| `SIOC (SCL)` | `5` | `Y5 (D3)` | `10` |
| `VSYNC` | `6` | `Y4 (D2)` | `8` |
| `HREF` | `7` | `Y3 (D1)` | `9` |
| `PCLK` | `13` | `Y2 (D0)` | `11` |

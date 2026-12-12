# esp32s3-ros2-cam

Projeto completo ponta a ponta para captura de vídeo em um **ESP32-S3-WROOM CAM** (firmware **ESP-IDF**), ingestão em **ROS 2 Jazzy** via stream HTTP MJPEG e processamento de visão computacional com **OpenCV** em ambiente Docker.

## Arquitetura

```text
+-----------------------+       HTTP MJPEG        +---------------------------+      ROS 2 Topics       +---------------------------+
|  ESP32-S3-WROOM CAM   | ----------------------> |   esp32s3_cam_bridge      | ----------------------> |     esp32s3_vision        |
|  (Firmware ESP-IDF)   |   /stream (porta 81)    |   (mjpeg_bridge_node)     |  /camera/image_raw      |  (vision_processor_node)  |
|                       |                         |                           |  /camera/image_raw/comp |  OpenCV: motion / edges   |
|                       |                         |                           |  /camera/camera_info    |  -> /camera/vision/       |
+-----------------------+                         +---------------------------+                         +---------------------------+
                                                                                                                      |
                                                                                                                      v
                                                                                                          +-----------------------+
                                                                                                          |  RViz2 / rqt_image    |
                                                                                                          +-----------------------+
```

### Componentes
1. **Firmware (`firmware/`)**: executa no ESP32-S3-WROOM CAM, conecta ao Wi-Fi STA e expõe o servidor HTTP na porta `81` com stream MJPEG (`/stream`), captura única (`/capture`), status JSON (`/status`) e preview HTML (`/`).
2. **Bridge ROS 2 (`ros2_ws/src/esp32s3_cam_bridge/`)**: nó `mjpeg_bridge_node` que consome `ESP32_STREAM_URL` com reconexão automática e publica `/camera/image_raw`, `/camera/image_raw/compressed` e `/camera/camera_info`.
3. **Visão Computacional (`ros2_ws/src/esp32s3_vision/`)**: nó `vision_processor_node` com engine OpenCV (`motion`, `edges`, `both`), atualização dinâmica de parâmetros, launch integrado (`cam_vision.launch.py`) e configuração pronta do RViz2 (`esp32s3_cam.rviz`).

## Estrutura de Pastas

```text
esp32s3-ros2-cam/
├── .env.example                    # Variáveis de ambiente de exemplo
├── .gitignore                      # Regras para ESP-IDF, ROS 2/colcon e Python
├── docker-compose.yml              # Serviço ROS 2 Jazzy (ros2_config-jazzy:latest)
├── README.md
├── firmware/                       # Projeto ESP-IDF para ESP32-S3-WROOM CAM
│   ├── main/                       # Wi-Fi STA, câmera e servidor HTTP MJPEG
│   └── README.md                   # Detalhes de pinagem e menuconfig
├── ros2_ws/
│   └── src/
│       ├── esp32s3_cam_bridge/     # Bridge HTTP MJPEG -> tópicos ROS 2
│       └── esp32s3_vision/         # Nó OpenCV, launch integrado e config RViz2
└── scripts/
    └── ros2_shell.sh               # Abre shell interativo no container ROS 2 Jazzy
```

## Pré-requisitos

- **Hardware**: placa **ESP32-S3-WROOM CAM** (preset padrão Freenove N8R8 / N16R8; também suporta Seeed XIAO ESP32S3 Sense e ESP32-S3-EYE via `menuconfig`).
- **Firmware**: **ESP-IDF** instalado e configurado no host (testado com ESP-IDF `v6.1-dev`, alvo `esp32s3`).
- **ROS 2**: **Docker** e **Docker Compose v2**, com a imagem local `ros2_config-jazzy:latest` disponível no host.

---

## 1. Gravação do Firmware no ESP32-S3-WROOM CAM

1. Ative o ambiente do ESP-IDF:
   ```bash
   source ~/esp/esp-idf/export.sh
   ```

2. Defina o alvo `esp32s3` e configure Wi-Fi, preset da placa e câmera:
   ```bash
   cd firmware
   idf.py set-target esp32s3
   idf.py menuconfig
   ```
   Em **`ESP32-S3 ROS2 Camera Configuration`**, ajuste `Wi-Fi SSID`, `Wi-Fi Password`, `Camera Board Pinout Preset`, `HTTP MJPEG Server Port` (padrão `81`), resolução (`VGA`) e qualidade JPEG (`12`).

3. Compile, grave na placa e abra o monitor serial:
   ```bash
   idf.py build flash monitor
   ```
   > Se necessário, especifique a porta serial: `idf.py -p /dev/ttyACM0 flash monitor`.

4. Anote o IP e a URL exibidos no monitor serial ao conectar no Wi-Fi:
   ```text
   I (xxxx) wifi_sta: Got IP: 192.168.1.100
   I (xxxx) wifi_sta: MJPEG stream URL: http://192.168.1.100:81/stream
   ```
   Você pode validar o stream diretamente no navegador abrindo `http://<IP>:81/`.

---

## 2. Configuração e Build do Workspace ROS 2 (Docker)

1. Crie o `.env` na raiz do repositório e configure o IP do seu ESP32-S3:
   ```bash
   cp .env.example .env
   # Edite ESP32_STREAM_URL=http://<IP>:81/stream e ROS_DOMAIN_ID
   ```

2. Abra um shell no container ROS 2 Jazzy (o script também libera o X11 local para GUI):
   ```bash
   ./scripts/ros2_shell.sh
   ```

3. Dentro do container (`/home/developer/ros2_ws`), compile os dois pacotes e carregue o workspace:
   ```bash
   source /opt/ros/jazzy/setup.bash
   colcon build
   source install/setup.bash
   ```

---

## 3. Execução Integrada e Visualização

### Subir Bridge + Nó OpenCV
Dentro do container (com `install/setup.bash` carregado):
```bash
ros2 launch esp32s3_vision cam_vision.launch.py stream_url:=http://<IP>:81/stream
```

Para abrir o **RViz2** já configurado com `/camera/image_raw` e `/camera/vision/image_raw` (`Fixed Frame: esp32s3_cam_optical_frame`):
```bash
ros2 launch esp32s3_vision cam_vision.launch.py stream_url:=http://<IP>:81/stream use_rviz:=true
```

Argumentos disponíveis em `cam_vision.launch.py`:
- `stream_url`: URL MJPEG da câmera (padrão: variável `ESP32_STREAM_URL` ou `http://192.168.1.100:81/stream`)
- `frame_id`: `frame_id` publicado nas mensagens (`esp32s3_cam_optical_frame`)
- `mode`: modo OpenCV inicial (`motion`, `edges` ou `both`; padrão `motion`)
- `use_rviz`: abre o RViz2 automaticamente (`true`/`false`; padrão `false`)

### Visualização com `rqt_image_view`
Em outro terminal no container (`./scripts/ros2_shell.sh`):
```bash
ros2 run rqt_image_view rqt_image_view /camera/vision/image_raw
```

### Troca de Modo OpenCV em Runtime
Com o sistema rodando, altere o modo ou os limiares sem reiniciar o nó:
```bash
# Detecção de bordas (Canny overlay)
ros2 param set /vision_processor_node mode edges

# Movimento + bordas simultaneamente
ros2 param set /vision_processor_node mode both

# Voltar para detecção de movimento
ros2 param set /vision_processor_node mode motion

# Acompanhar eventos de movimento detectado
ros2 topic echo /camera/vision/motion_detected
```

---

## 4. Testes Automatizados

Para compilar e executar a suíte `pytest` de ambos os pacotes dentro do container Docker:

```bash
docker compose run --rm ros2 bash -lc "source /opt/ros/jazzy/setup.bash && colcon build && source install/setup.bash && pytest /home/developer/ros2_ws/src/esp32s3_cam_bridge/test /home/developer/ros2_ws/src/esp32s3_vision/test -v"
```

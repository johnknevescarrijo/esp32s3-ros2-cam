# esp32s3-ros2-cam

Projeto de integração de câmera **ESP32-S3-WROOM CAM** com **ROS 2 Jazzy** e processamento de imagem via **OpenCV** em ambiente Docker.

## Arquitetura

```text
+-----------------------+       HTTP MJPEG        +---------------------------+      ROS 2 Topics      +-----------------------+
|  ESP32-S3-WROOM CAM   | ----------------------> |   Bridge ROS 2 Jazzy      | ---------------------> |     Nó OpenCV         |
|  (Firmware ESP-IDF)   |   /stream (porta 81)    | (sensor_msgs/Image +      |  /camera/image_raw     | (detecção/filtros/    |
|                       |                         |  compressed)              |  /camera/image/comp... |  visualização)        |
+-----------------------+                         +---------------------------+                        +-----------------------+
```

1. **Firmware (`firmware/`)**: executa no ESP32-S3-WROOM CAM, conecta ao Wi-Fi e expõe um stream MJPEG HTTP.
2. **Bridge ROS 2 (`ros2_ws/src/`)**: consome o stream `ESP32_STREAM_URL` e publica frames em tópicos ROS 2 Jazzy (`sensor_msgs/msg/Image` e `image_transport`).
3. **Processamento OpenCV (`ros2_ws/src/`)**: assina os tópicos da câmera para análise, filtros e visualização (`rviz2`, `rqt_image_view`).

## Estrutura de Pastas

```text
esp32s3-ros2-cam/
├── .env.example          # Variáveis de ambiente de exemplo
├── .gitignore            # Regras para ESP-IDF, ROS 2/colcon e Python
├── docker-compose.yml    # Serviço ROS 2 Jazzy (ros2_config-jazzy:latest)
├── README.md
├── firmware/             # (Previsto) Projeto ESP-IDF para ESP32-S3 CAM
├── ros2_ws/
│   └── src/              # Pacotes ROS 2 montados em /home/developer/ros2_ws/src
└── scripts/
    └── ros2_shell.sh     # Abre shell interativo no container ROS 2 Jazzy
```

## Como Subir o Ambiente Docker

### Pré-requisitos
- Docker e Docker Compose v2
- Imagem local `ros2_config-jazzy:latest` disponível no host

### Configuração inicial

```bash
cp .env.example .env
# Edite .env com o IP/URL do seu ESP32-S3 e ROS_DOMAIN_ID desejado
```

### Abrir shell no container ROS 2

```bash
./scripts/ros2_shell.sh
```

O script carrega automaticamente `/opt/ros/jazzy/setup.bash` (e `/home/developer/ros2_ws/install/setup.bash`, quando existir) e tenta liberar o acesso X11 local (`xhost +local:docker`) para ferramentas gráficas como `rviz2` e `rqt_image_view`.

### Comandos úteis

```bash
# Validar configuração do Compose
docker compose config

# Subir container em background (opcional)
docker compose up -d ros2

# Dentro do container: compilar pacotes ROS 2
colcon build --symlink-install
```

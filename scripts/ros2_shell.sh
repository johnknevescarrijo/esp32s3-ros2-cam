#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

cd "${REPO_ROOT}"

# Habilita acesso local ao servidor X11 para GUI (rviz2, rqt_image_view, OpenCV) se disponível
if [ -n "${DISPLAY:-}" ] && command -v xhost >/dev/null 2>&1; then
  xhost +local:docker >/dev/null 2>&1 || \
    echo "[aviso] Não foi possível executar 'xhost +local:docker'. Para GUI X11, execute manualmente no host se necessário." >&2
elif [ -n "${DISPLAY:-}" ]; then
  echo "[dica] Para usar GUI X11 (rviz2, rqt_image_view), garanta acesso ao X11 com: xhost +local:docker" >&2
fi

SHELL_INIT='source /opt/ros/jazzy/setup.bash; if [ -f /home/developer/ros2_ws/install/setup.bash ]; then source /home/developer/ros2_ws/install/setup.bash; fi; exec bash'

if docker compose ps --status running --services 2>/dev/null | grep -qx "ros2"; then
  exec docker compose exec -e DISPLAY="${DISPLAY:-:0}" ros2 bash -lc "${SHELL_INIT}"
else
  exec docker compose run --rm -e DISPLAY="${DISPLAY:-:0}" ros2 bash -lc "${SHELL_INIT}"
fi

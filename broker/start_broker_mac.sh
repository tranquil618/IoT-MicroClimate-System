#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
CONF_FILE="$SCRIPT_DIR/mosquitto.conf"

if ! command -v mosquitto >/dev/null 2>&1; then
  echo "[ERROR] 未检测到 mosquitto，请先安装：brew install mosquitto"
  exit 1
fi

LAN_IP="$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null || echo '127.0.0.1')"
echo "============================================================"
echo " 启动 Eclipse Mosquitto MQTT Broker"
echo " 局域网 IP : $LAN_IP"
echo " TCP 端口  : $LAN_IP:1883  (Publisher / Processor)"
echo " WS 端口   : ws://$LAN_IP:9001 (Subscriber 浏览器端)"
echo " 配置文件  : $CONF_FILE"
echo "============================================================"

exec mosquitto -c "$CONF_FILE" -v

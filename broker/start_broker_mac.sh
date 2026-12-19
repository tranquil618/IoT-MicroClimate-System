#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
CONF_FILE="$SCRIPT_DIR/mosquitto.conf"

MOSQUITTO_BIN="$(command -v mosquitto || true)"
if [ -z "$MOSQUITTO_BIN" ] && [ -x /opt/homebrew/sbin/mosquitto ]; then
  MOSQUITTO_BIN="/opt/homebrew/sbin/mosquitto"
elif [ -z "$MOSQUITTO_BIN" ] && [ -x /usr/local/sbin/mosquitto ]; then
  MOSQUITTO_BIN="/usr/local/sbin/mosquitto"
fi

if [ -z "$MOSQUITTO_BIN" ]; then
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

exec "$MOSQUITTO_BIN" -c "$CONF_FILE" -v

#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
OUT_PDF="$SCRIPT_DIR/基于MQTT的区域微气候监测与预测系统_需求设计与软件说明文档.pdf"

if [ ! -x "$CHROME" ]; then
  echo "[ERROR] 未检测到 Google Chrome: $CHROME"
  exit 1
fi

"$CHROME" --headless=new --disable-gpu --no-pdf-header-footer \
  --print-to-pdf="$OUT_PDF" \
  "file://$SCRIPT_DIR/spec_source.html"
echo "[OK] 已重新生成终稿 PDF: $OUT_PDF"

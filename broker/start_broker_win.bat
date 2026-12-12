@echo off
chcp 65001 >nul
setlocal

set "SCRIPT_DIR=%~dp0"
set "CONF_FILE=%SCRIPT_DIR%mosquitto.conf"

where mosquitto >nul 2>nul
if %errorlevel% neq 0 (
    if exist "C:\Program Files\mosquitto\mosquitto.exe" (
        set "MOSQUITTO_BIN=C:\Program Files\mosquitto\mosquitto.exe"
    ) else (
        echo [ERROR] 未检测到 mosquitto，请从 https://mosquitto.org/download/ 安装并加入 PATH。
        pause
        exit /b 1
    )
) else (
    set "MOSQUITTO_BIN=mosquitto"
)

echo ============================================================
echo  启动 Eclipse Mosquitto MQTT Broker
echo  TCP 端口 : 1883 (Publisher / Processor)
echo  WS  端口 : 9001 (Subscriber 浏览器端)
echo  本机 IPv4 地址参考如下：
ipconfig | findstr /i "IPv4"
echo ============================================================

"%MOSQUITTO_BIN%" -c "%CONF_FILE%" -v
pause

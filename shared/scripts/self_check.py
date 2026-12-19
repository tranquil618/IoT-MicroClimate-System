#!/usr/bin/env python3
"""用本机临时 Mosquitto 和 SQLite 复核三区回放或主站遗嘱。

从仓库根目录执行，使用已安装 paho-mqtt 2.x 的 Python 环境。
    python -X utf8 shared/scripts/self_check.py --interval 0.2
    python -X utf8 shared/scripts/self_check.py --lwt
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack, contextmanager
from datetime import datetime
import gc
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time

import paho.mqtt.client as mqtt

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "processor"), str(ROOT)]
from database import MicroclimateDB
from mqtt_ingestor import MQTTIngestor
from shared.protocol import get_zones_map

HOST = "127.0.0.1"
ZONES = ("Zone_A", "Zone_B", "Zone_C")
METRICS = ("temperature", "humidity", "pressure")
MOCK = ROOT / "shared" / "scripts" / "mock_publisher.py"
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def check(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def expected_readings():
    # 单独读取样本，避免用发包程序的实际输出充当预期值。
    data = {}
    for z in ZONES:
        for kind in METRICS:
            path = ROOT / "shared" / "sample_data" / "zones" / z / (kind + ".txt")
            entries = {}
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    entries.update(json.loads(line))
            check(len(entries) >= 200, f"{path.name} 样本不足 200 轮")
            for stamp in sorted(entries)[:200]:
                value = entries[stamp]
                data[z, kind, stamp] = "" if value in ("", None) else float(value)
    return data


@contextmanager
def child(args, folder):
    # 只管理本脚本创建的子进程，不查找或终止其他实例。
    proc = subprocess.Popen(args, cwd=folder, stdout=subprocess.DEVNULL,
                            stderr=subprocess.PIPE, creationflags=FLAGS)
    try:
        yield proc
    finally:
        if proc.poll() is None:
            proc.terminate()
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
        finally:
            proc.stderr.close()


def configure(folder):
    with socket.socket() as a, socket.socket() as b:
        a.bind((HOST, 0))
        b.bind((HOST, 0))
        tcp, ws = a.getsockname()[1], b.getsockname()[1]
    # 不加载正式配置中的 0.0.0.0，不对局域网开放端口。
    conf = folder / "local.conf"
    conf.write_text(f"listener {tcp} {HOST}\nprotocol mqtt\n"
                    f"listener {ws} {HOST}\nprotocol websockets\n"
                    "allow_anonymous true\npersistence false\nlog_type error\n",
                    encoding="ascii")
    return conf, tcp, ws


def watch(client, name, start):
    ready = threading.Event()

    def on_subscribe(c, u, mid, codes, properties):
        if codes and all(code.value == 1 for code in codes):
            ready.set()

    client.on_subscribe = on_subscribe
    start()
    check(ready.wait(8), f"{name} 没有收到 QoS 1 订阅确认")


def observer(stack, port, transport):
    inbox = []
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, transport=transport)
    c.on_connect = lambda c, u, f, rc, p: c.subscribe("microclimate/+/+", qos=1)
    c.on_message = lambda c, u, msg: inbox.append(msg)
    c.connect(HOST, port, 30)
    stack.callback(c.loop_stop)
    stack.callback(c.disconnect)
    watch(c, transport, c.loop_start)
    return inbox


def validate_stream(name, messages, expected, db_alerts):
    readings = {}
    states = defaultdict(list)
    alerts = []
    duplicates = 0
    zones = get_zones_map()
    for m in messages:
        _, z, kind = m.topic.split("/")
        check(m.qos == 1, f"{name} 消息的 QoS 不为 1")
        obj = json.loads(m.payload.decode("utf-8"))
        if kind == "meta":
            check(obj["zone_id"] == z and obj["name"] == zones[z]["name"], "节点信息不一致")
            states[z].append(obj["status"])
        elif kind == "alert":
            alerts.append((obj["id"], z, obj["timestamp"], obj["rule_code"], obj["level"]))
        elif kind in METRICS:
            check(len(obj) == 1, "预期每条消息仅有一个时间键")
            stamp, value = next(iter(obj.items()))
            key = (z, kind, stamp)
            duplicates += int(key in readings)
            check(key in expected and expected[key] == value, f"{name} 样本不符 {key}")
            readings[key] = value
        else:
            raise ValueError(f"意外主题 {m.topic}")
    check(readings == expected, f"{name} 缺失 {len(expected.keys() - readings.keys())} 个样本")
    check(all(states[z] == ["online", "offline"] for z in ZONES), f"{name} 状态异常 {states}")
    check(Counter(alerts) == Counter(db_alerts), f"{name} 告警与数据库不一致")
    print(f"{name} 收到 {len(readings):,} 个不同读数，额外重复 {duplicates} 条。"
          f"三区均先上线后下线，站名正确，{len(alerts)} 条告警与数据库相符。")


def replay(folder, tcp, ws, interval, expected):
    db = MicroclimateDB(folder / "test.db")
    engine = MQTTIngestor(db, HOST, tcp)
    with ExitStack() as stack:
        tcp_in = observer(stack, tcp, "tcp")
        ws_in = observer(stack, ws, "websockets")
        stack.callback(engine.stop)
        watch(engine._client, "C 处理端", engine.start)
        print(f"三区各三项，每 {interval:g} 秒一轮，保留空值。开始回放 200 轮。", flush=True)
        args = [sys.executable, "-B", "-X", "utf8", str(MOCK), "--host", HOST,
                "--port", str(tcp), "--zones", *ZONES, "--limit", "200",
                "--interval", str(interval), "--include-dirty"]
        result = subprocess.run(args, cwd=folder, capture_output=True,
                                creationflags=FLAGS, timeout=200 * interval + 30)
        check(result.returncode == 0 and b"[TICK 200/200]" in result.stdout,
              "发布器未跑完 200 轮。" + result.stderr.decode("utf-8", "replace")[-500:])
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            offline = {row["zone_id"] for row in db.list_zones() if row["status"] == "offline"}
            if offline == set(ZONES):
                total = db.get_stats()["alert_count"]
                if all(
                    sum(m.topic.endswith("/alert") for m in msgs) >= total
                    and sum(m.topic.endswith("/meta") for m in msgs) >= len(ZONES) * 2
                    for msgs in (tcp_in, ws_in)
                ):
                    break
            time.sleep(0.2)
        else:
            raise TimeoutError("等待入库或告警送达超时")
    valid = {k: v for k, v in expected.items() if v != ""}
    actual = {}
    for z in ZONES:
        for kind in METRICS:
            for rec in db.get_history(z, kind, limit=2000):
                actual[z, kind, rec["timestamp"]] = rec["value"]
    check(actual == valid, f"数据库与样本不符，实际有效 {len(actual)} 条")
    check(engine.dropped_records == len(expected) - len(valid), "丢弃量与源文件不符")
    logs = [(r["id"], r["zone_id"], r["timestamp"], r["rule_code"], r["level"])
            for r in db.get_alerts(limit=10000)]
    validate_stream("TCP", tcp_in, expected, logs)
    validate_stream("WebSocket", ws_in, expected, logs)
    print(f"SQLite 有效 {len(actual):,} 条，逐值校验通过。清洗丢弃 {engine.dropped_records} 条。")
    for z in ZONES:
        counts = [sum(k[:2] == (z, m) for k in actual) for m in METRICS]
        print(f"{z}    温度 {counts[0]}    湿度 {counts[1]}    气压 {counts[2]}")
    event = ("Zone_A", "2014-02-13T02:20:00", "STORM_PRECURSOR", "critical")
    check(any(row[1:] == event for row in logs), "未收到第 8 轮指定的复合告警")
    print("第 8 轮复合告警通过。", *event)
    for z, kind, ts in sorted(expected.keys() - valid.keys()):
        print("空值", z, kind, ts)


def check_will(folder, tcp, ws):
    """仅中断本次创建的单区模拟发布子进程，检查新旧订阅者收到的状态。"""
    args = [sys.executable, "-B", "-X", "utf8", str(MOCK), "--host", HOST,
            "--port", str(tcp), "--zones", "Zone_A", "--interval", "0.5"]

    def wait_for(inbox, start, target, retained=False):
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            for i, msg in enumerate(inbox[start:], start):
                if msg.topic != "microclimate/Zone_A/meta":
                    continue
                status = json.loads(msg.payload)["status"]
                check(status == target and msg.retain == retained and msg.qos == 1,
                      f"Zone_A 实际状态为 {status}，与预期 {target} 或保留标志、QoS 不符")
                return i + 1
            time.sleep(0.05)
        raise TimeoutError(f"未等到 Zone_A 的 {target} 状态")

    with ExitStack() as stack:
        live = observer(stack, ws, "websockets")
        with child([*args, "--limit", "200"], folder) as probe:
            pos = wait_for(live, 0, "online")
            check(probe.poll() is None, "测试发布器提前停止")
            print("1. 模拟发布器上线。现中断本次启动的临时发布器，不发送正常关闭通知。", flush=True)
        pos = wait_for(live, pos, "offline")
        print("2. WebSocket 订阅者收到 Broker 投递的 offline 遗嘱。")
        late = observer(stack, tcp, "tcp")
        wait_for(late, 0, "offline", retained=True)
        print("3. 新 TCP 订阅者收到保留的 offline 消息。")
        with child([*args, "--limit", "3"], folder) as restarted:
            pos = wait_for(live, pos, "online")
            check(restarted.wait(timeout=10) == 0, "重启后的发布器未正常完成")
            end = wait_for(live, pos, "offline")
        readings = [m for m in live[pos:end] if m.topic.endswith("/temperature")]
        check(len(readings) == 3, "重启后未收到三轮温度")
        print("4. 重新启动发布器后收到 online 和三轮温度，随后正常下线。")


def main():
    parser = argparse.ArgumentParser(description="只在本机临时环境复核 200 轮三区回放")
    parser.add_argument("--interval", type=float, default=0.5, help="每轮间隔秒数，默认 0.5")
    parser.add_argument("--lwt", action="store_true", help="只测 Zone_A 的异常中断与重新启动")
    options = parser.parse_args()
    interval = options.interval
    check(0.05 <= interval <= 5, "间隔请设为 0.05 到 5 秒")
    exe = shutil.which("mosquitto")
    if not exe and os.name == "nt":
        default = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "mosquitto" / "mosquitto.exe"
        if default.is_file():
            exe = str(default)
    elif not exe and sys.platform == "darwin":
        for candidate in ("/opt/homebrew/sbin/mosquitto", "/usr/local/sbin/mosquitto"):
            if Path(candidate).is_file():
                exe = candidate
                break
    check(exe, "未找到 Mosquitto，请检查安装目录或 PATH")
    head = "未知（无 Git 版本信息）"
    if shutil.which("git") and (ROOT / ".git").exists():
        result = subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"],
            capture_output=True, creationflags=FLAGS, timeout=5,
        )
        if result.returncode == 0:
            head = result.stdout.decode().strip()
    print("微气候监测项目    单机自测    " + datetime.now().astimezone().isoformat(timespec="seconds"))
    print(f"项目提交 {head}。使用 mock_publisher、Mosquitto、Paho 两种订阅。")
    if options.lwt:
        print("仅验证 Zone_A 异常中断和重新启动发布进程。未验证真实断网后的自动重连或三区独立遗嘱。")
    else:
        print("运行 C 的入库与告警代码。未覆盖跨机、B 和 D 界面、HTTP、预测模型或异常断网。")
    with tempfile.TemporaryDirectory(prefix="iot_A_check_") as temp:
        folder = Path(temp)
        conf, tcp, ws = configure(folder)
        print(f"临时 Broker 只监听 {HOST}，TCP {tcp}，WebSocket {ws}。")
        with child([str(exe), "-c", conf.name], folder) as broker:
            for _ in range(80):
                if broker.poll() is not None:
                    raise RuntimeError(broker.stderr.read().decode("utf-8", "replace"))
                try:
                    with socket.create_connection((HOST, tcp), timeout=0.2):
                        break
                except OSError:
                    time.sleep(0.1)
            else:
                raise TimeoutError("本机临时 Broker 未能启动")
            if options.lwt:
                check_will(folder, tcp, ws)
            else:
                replay(folder, tcp, ws, interval, expected_readings())
        gc.collect()
    label = "主区遗嘱、保留状态和重启" if options.lwt else "独立回放、双通道、清洗入库和告警"
    print(f"PASS    {label}校验通过。临时 Broker 已关闭。")


if __name__ == "__main__":
    main()

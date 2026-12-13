# 单机自测与联调记录

在队友的界面和服务尚未接入时，可独立验证 MQTT 转发、SQLite 入库、告警和主站遗嘱。脚本使用仓库内的[分区样本](../shared/sample_data/zones/)、[模拟发布器](../shared/scripts/mock_publisher.py)和 [C 的接收逻辑](../processor/mqtt_ingestor.py)。

## 运行方法

在仓库根目录运行 [self_check.py](../shared/scripts/self_check.py)。需要 Python 3、paho-mqtt 2.x 和支持 WebSocket 的 Mosquitto。脚本从 PATH 查找 Mosquitto，Windows 也会检查默认安装目录。

以下命令适用于 Windows PowerShell，假定已创建 `.venv`。首次创建可用 `py -3 -m venv .venv`，已安装依赖时跳过第一行。

```powershell
& .\.venv\Scripts\python.exe -m pip install 'paho-mqtt>=2.1,<3'
& .\.venv\Scripts\python.exe -B -X utf8 .\shared\scripts\self_check.py --interval 0.2
& .\.venv\Scripts\python.exe -B -X utf8 .\shared\scripts\self_check.py --lwt
```

依次执行两项测试。每次末尾应出现 `PASS`，退出码为 0。第一项按 0.2 秒间隔回放 200 轮，约需 40 秒加上启动和入库时间。第二项单独检查 Zone_A 的遗嘱和重新上线。

脚本只在 `127.0.0.1` 上使用两个临时端口，运行结束后关闭自己启动的进程并清理临时数据库。无需预先启动项目 Broker。已有的 1883 和 9001 监听器以及 `processor/data` 不参与本轮检查。

## 2026 年 12 月 13 日复测

项目代码与样本基线为 [86e4e8d](https://github.com/tranquil618/IoT-MicroClimate-System/tree/86e4e8debb70da426d3085e1d14b5a587be3befb)。Windows 上使用 Python 3.13.5、paho-mqtt 2.2.0、Mosquitto 2.1.4。下表记录仓库版脚本复测结果。

| 检查项 | 结果 | 核对方法 |
| --- | --- | --- |
| TCP 订阅 | 1,800 条不同读数，额外重复 0 条 | 比对站点、指标、采样时间和值，检查 QoS 1 |
| WebSocket 订阅 | 1,800 条不同读数，额外重复 0 条 | 独立订阅同一批读数，检查内容与 QoS 1 |
| 站点状态 | 三区均先上线后下线 | 核对状态顺序、区域编号与中文站名 |
| 清洗入库 | 有效 1,797 条，丢弃 3 条 | 各区温度 200、湿度 200、气压 199 条，逐值比对 SQLite |
| 告警 | 两端各 656 条，均与库中记录一致 | 比对编号、区域、时间、规则编码和等级 |
| 主站遗嘱 | 异常中断后收到离线消息 | 原 WebSocket 订阅者收到 offline，新 TCP 订阅者收到保留的 offline |
| 主站重启 | 重新上线、发送三轮温度后正常下线 | 重启临时发布进程，观察 online、三条温度和 offline |

两个通道观察同一批 200 × 3 × 3 条读数，计数不相加。第 140 轮（`2014-02-15T00:00:00`）三区气压均为空，故入库 1,797 条。状态和告警单独统计。

第 8 轮（`2014-02-13T02:20:00`）Zone_A 的相对湿度为 87%，气压为 992 hPa。脚本检查 `STORM_PRECURSOR` 复合告警及 `critical` 等级。告警总数随[样本与规则](../shared/zones.json)变化，656 为本次实测值。

## 四人联调时还要补测什么

验收编号与[需求说明书第 4 页](review/01_系统需求说明书.docx)一致。独立测试通过后，按[软件使用说明书第 3 至 5 页](review/03_软件使用说明书.docx)在小组局域网执行后续验证。

| 用例 | 负责人 | 需补充的证据 |
| --- | --- | --- |
| T01 | A | 另一台电脑经 1883 发布测试值 12.5，实际用 WebSocket 在 9001 收到同一条消息 |
| T02 | B、C、D | 桌面端单步发送 Zone_A 第一条温度，历史和网页均显示同一时刻的 4.0 ℃ |
| T03、T04 | A、C、D | 空测试库回放后核对 HTTP、CSV、重复发布和网页告警 |
| T05 | C、D | 两种模型在同一验证段的实测误差、相关性核对与图表 |
| T06 | 全组 | 真实断网后自动重连，检查恢复时刻和第一条新读数 |
| T07 | D | 关闭模拟模式，确认取消订阅生效、区域与图表联动 |
| T08 | 全组 | 在另一台电脑解压交付包，完成启动、发布、显示与导出 |

[原连通性脚本](../shared/scripts/test_e2e_mqtt.py)在 1883 上收发测试值，对 9001 只检查端口能否连接。T01 需要另开真实 WebSocket 订阅端。T06 的异常进程重启也不能替代真实断网后的自动重连验证。

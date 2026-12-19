# 模块 B · MQTT 发布端

在仓库根目录安装依赖并运行（Python 3.10 或更高版本）。

```powershell
python -m pip install -r publisher/requirements.txt
python -m publisher.main
```

本地 Broker 使用仓库的 `broker/start_broker_win.bat` 或 `broker/start_broker_mac.sh` 启动。默认连接 `127.0.0.1:1883`，多机联调时将主机地址换成 Broker 所在机器的局域网 IP。

1. 程序启动时载入内置的三区样本。也可选择一个或多个指标文件（`temperature.txt`、`humidity.txt`、`pressure.txt`），或导入原始目录、单个分区目录及其上级 `zones` 目录。分区文件须放在 `Zone_A`、`Zone_B` 或 `Zone_C` 文件夹中。原始和分区文件请分开导入。
2. “数据源”显示导入文件的总条数和空值数。导入原始数据时，Zone_A 保留原值，B、C 区按共享配置生成。“回放控制”显示已勾选区域和指标的读数总量、空值数、采样时间范围。更改选择会将进度重置到第一个采样时刻。
3. 填写主机和端口，点击“连接”。客户端 ID 前缀留空时自动生成。若填写 `publisher-demo`，三区将各自使用 `publisher-demo-Zone_A`、`publisher-demo-Zone_B`、`publisher-demo-Zone_C`。多机同时发布时，请使用不同前缀。
4. “开始”按 1×、5×、10× 回放，基准间隔分别为 1 秒、200 毫秒、100 毫秒。“单步”发送一个采样时刻下的所有选中读数。每条消息沿用原始采样时间，空值按空字符串发出，供处理端统计。
5. Broker 确认该时刻的全部消息后，进度前进一格。暂停后可继续或单步。点击“重置”会等已发消息确认后回到首个时刻。断线后自动重连，连接恢复后从当前进度继续。切换区域或导入数据前请先断开。
6. 断开或关闭窗口时，各已连接区域会发布保留的离线状态。进程意外退出时由每个区域的 MQTT 遗嘱发布离线状态。

## 单步联调（T02）

1. 启动 Broker 和处理端，在[订阅网页](../subscriber/README.md)的连接设置中关闭模拟模式。等 MQTT 和 API 均显示已连接。
2. 在发布端选择内置样本，只勾选 Zone_A 和温度。连接后点击一次“单步”。首条消息应发往 `microclimate/Zone_A/temperature`，进度显示 `1 / 8,222`。
3. 核对网页温度和处理端历史。以下查询只取首个采样时刻，结果应为 4.0 ℃。

```powershell
Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/history?zone_id=Zone_A&metric=temperature&start=2014-02-13T00:00:00&end=2014-02-13T00:00:00' |
    Select-Object -ExpandProperty data | Select-Object -ExpandProperty series
```

2026-12-18 单机实测，发布端、历史接口和订阅网页的采样时间均为 `2014-02-13T00:00:00`。以下截图来自同一次单步操作。

![发布端单步发送 Zone_A 温度](screenshots/publisher.png)

![订阅网页实时温度和历史点均为 4 ℃](screenshots/subscriber.png)

## 三区联调记录

在空的临时数据库中使用桌面发布端回放三区三指标的前 200 个采样时刻。TCP 和 WebSocket 各收到同一批 1,800 条读数，逐条匹配样本，重复 0 条。处理端入库 1,797 条，过滤了 3 条气压为空的记录，两个通道的 656 条告警都与数据库一致。

重启本机 Mosquitto 后，回放自动继续。单独切断 Zone_B 的 TCP 连接并拦截一条发布确认后，只有该区触发离线遗嘱。重连后该区重发未确认的消息，回放进度只推进一次。正常关闭和强制终止发布进程后，新订阅者都能收到选中区域保留的 `offline` 状态。跨电脑网络恢复测试见[小组联调清单](../docs/single_machine_check.md)。

## 打包与检查

```powershell
python -m PyInstaller --noconfirm publisher/publisher.spec
.\dist\MicroClimatePublisher.exe
```

Windows 打包输出 `dist/MicroClimatePublisher.exe`，内置区域配置与默认分区样本。macOS 构建需在 macOS 上执行相同的打包命令。

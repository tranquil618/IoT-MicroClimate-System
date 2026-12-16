# 基于 MQTT 的区域微气候（温/湿/气压）分布式监测与智能预测系统

《2026_2027_1 物联网应用概论》期末项目（4 人小组并行开发仓库）。

## 1. 系统四端架构

| 逻辑终端 | 负责模块 | 技术栈 | 默认端口 | 目录 |
| :--- | :--- | :--- | :--- | :--- |
| **MQTT Broker** | 模块 A（组长） | Eclipse Mosquitto | TCP `1883` / WS `9001` | [`broker/`](broker/) |
| **MQTT Publisher** | 模块 B | Python + `paho-mqtt` + `PyQt6` | 客户端 | [`publisher/`](publisher/) |
| **Data Processor** | 模块 C | Python + `paho-mqtt` + `SQLite` + `FastAPI` + `scikit-learn` | HTTP `8000` | [`processor/`](processor/) |
| **MQTT Subscriber** | 模块 D | `React` + `TypeScript` + `Vite` + `ECharts` + `mqtt.js` | Web `5173` / 静态 `dist/` | [`subscriber/`](subscriber/) |

## 2. 必读文档（开工前必看）

- **接口契约（唯一事实来源）**：[`docs/interface_spec.md`](docs/interface_spec.md)
- **4 人分工与 10 天倒计时排期**：[`docs/task_division.md`](docs/task_division.md)
- **监测区域与告警阈值统一配置**：[`shared/zones.json`](shared/zones.json)
- [单机自测、实测结果与四人联调清单](docs/single_machine_check.md)

### 文档评审稿（2026-12-13）

| 文档 | 内容 |
| --- | --- |
| [系统需求说明书](docs/review/01_系统需求说明书.docx) | 功能需求、告警阈值与 T01–T08 验收用例 |
| [系统设计说明书](docs/review/02_系统设计说明书.docx) | 系统架构、部署图、接口、存储与单机验证范围 |
| [软件使用说明书](docs/review/03_软件使用说明书.docx) | Windows 环境准备、三终端回放、跨机验证与排错 |

## 3. 并行开发自测速查

单机检查可直接运行 [`shared/scripts/self_check.py`](shared/scripts/self_check.py)，无需预先启动项目代理。依赖、命令和预期结果见[复测步骤](docs/single_machine_check.md#运行方法)。

下面的步骤用于连接项目代理。

```bash
# 1. 生成/刷新多区域测试数据集（Zone_A 原始数据 + Zone_B/C 模拟微气候节点）
python3 shared/scripts/prepare_zones_data.py

# 2. 启动 MQTT Broker（任选对应系统）
./broker/start_broker_mac.sh          # macOS
# broker\start_broker_win.bat         # Windows

# 3. 验证 Broker 连通性与协议格式
python3 shared/scripts/test_e2e_mqtt.py --host 127.0.0.1

# 4. 在发布端完成前，模块 C / D 可直接用模拟发包器注入真实数据流
python3 shared/scripts/mock_publisher.py --host 127.0.0.1 --zones Zone_A Zone_B Zone_C --interval 0.5
```

模块 D 的离线演示、局域网连接与构建步骤见[订阅端操作手册](subscriber/README.md)。

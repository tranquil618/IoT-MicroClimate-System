# 4 人并行开发分工与 10 天倒计时计划（12.11 — 12.21）

## 1. 模块认领与职责边界（总分 400 分，每人 100 分）

| 角色 | 负责目录 | 核心任务与交付物 | 独立验收标准（联调前自测） |
| :--- | :--- | :--- | :--- |
| **模块 A（组长）**<br>基础架构 + Broker + 联调打包 | `broker/`<br>`shared/`<br>`docs/`<br>`Readme.txt` | 1. 维护 `mosquitto.conf` 与 Win/Mac 一键启动脚本<br>2. 维护 `shared/zones.json`、`shared/protocol.py` 及分区数据脚本<br>3. 组织 12.15 局域网多机联调与断网重连测试<br>4. 统筹设计文档、打包可执行文件并按规范压制 `.rar` | 手机热点局域网内，两台电脑通过 `test_e2e_mqtt.py` 100% 互通（含 1883 与 9001 WS） |
| **模块 B**<br>发布端（Publisher GUI） | `publisher/` | 1. 基于 `PyQt6` 实现发布端桌面界面<br>2. 导入原始/分区 `.txt` 数据包，显示总条数与空值数<br>3. 支持勾选区域（`Zone_A/B/C`）、指标、发送速率（1x/5x/10x/单步）、开始/暂停/重置<br>4. 断线重连 + LWT 遗嘱离线通知 + 实时日志<br>5. 使用 PyInstaller 打包可执行文件 | 连接本地 Broker，发包格式完全符合 `interface_spec.md`，关闭窗口时 Broker 立即触发 `status: offline` |
| **模块 C**<br>数据处理与预测引擎（Processor） | `processor/` | 1. 后台线程订阅 `microclimate/+/+`（忽略 `alert`），清洗空值并写入 SQLite<br>2. 实现至少 2 种拟合预测模型（如多项式回归/滞后岭回归/随机森林），输出 `RMSE`、`MAE`、`R²`<br>3. 实现温-湿-压皮尔逊相关性矩阵与气象洞察<br>4. 实现单指标 + 复合告警引擎并发布至 `microclimate/{zone_id}/alert`<br>5. 完整实现 `interface_spec.md` 第 4 节全部 REST API 与内置 `/monitor` 状态页面 | 运行 `mock_publisher.py` 注入 200 条数据后，所有 `/api/v1/*` 接口返回真实数据，预测 `R² >= 0.80`，告警可正常入库并推送 |
| **模块 D**<br>订阅与可视化大屏（Subscriber） | `subscriber/` | 1. `React + TypeScript + Vite + ECharts + mqtt.js` 大屏界面<br>2. 顶部连接栏（可配 Broker WS IP、Processor API IP、Mock 演示模式开关）<br>3. **图形化 Topic 订阅管理栏**（勾选/自定义订阅与取消订阅、接收消息计数与延迟）<br>4. **离线园区交互地图**（加载 `campus_map.svg`，按告警等级变色，点击切换右侧全部图表）<br>5. 实时仪表盘 + 历史/预测双曲线图（展示 `RMSE`/`R²`）+ 相关性热力图/散点图 + 实时告警弹窗 | 先在 Mock 模式下完成全部视觉与交互，12.15 切真实模式无缝对接 Broker WS 与 Processor API |

---

## 2. 10 天倒计时里程碑

- **Day 1（12.11 今天）**：全员确认分工、拉取本仓库代码、各自配好本地 Python / Node 环境并跑通 `mock_publisher.py`。
- **Day 2–4（12.12 — 12.14）**：**纯并行开发期**（严格按 `docs/interface_spec.md` 开发，互不等待）：
  - 成员 B 完成 PyQt6 界面与多线程发包；
  - 成员 C 完成 SQLite 入库、预测模型、相关性分析与 FastAPI 接口；
  - 成员 D 完成 SVG 交互地图、动态订阅栏与 ECharts 看板；
  - 成员 A 搭好局域网测试环境并起草《需求说明、设计、软件说明文档》框架。
- **Day 5–7（12.15 — 12.17）**：**全链路集成联调**（四端真机对接，测试手机热点多机部署、断网重连、告警触发、预测曲线拟合效果，打磨 UI 颜值）。
- **Day 8–9（12.18 — 12.19）**：**打包与文档定稿**（PyInstaller 打包 Publisher/Processor、`npm run build` 构建 Subscriber、补充界面运行截图与预测评估图至文档、填写 `Readme.txt`、跨 Win/Mac 解压检查乱码）。
- **Day 10（12.20）**：**答辩彩排与归档**（3–5 分钟现场演示走查，按 `学号_姓名_项目名称.rar` 打包，备战 12.21 嘉定校区安楼 A210 答辩）。

---

## 3. Git 协作约定（防冲突）

- 每个人**只修改自己负责的子目录**，禁止随意改动他人目录。
- 如需修改 `shared/zones.json` 或 `docs/interface_spec.md`，由组长（模块 A）统一合入并通知全员 `git pull`。
- 建议分支命名：`feat/publisher`、`feat/processor`、`feat/subscriber`、`feat/infra`，每天下班前合并一次到 `main`。

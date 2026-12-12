# 系统接口契约规范（Interface Specification）

> **版本**：v1.0（2026-12-11 锁定）  
> **作用**：本文档为 4 名成员并行开发的**唯一接口协议标准**。任何字段名、Topic、URL 或返回结构变更必须先更新本文档并在群内同步。

---

## 1. 原始数据集规范与清洗约定

原始压缩包 `Temperature_Pressure_Humidity_IoTData.rar` 解压后包含 3 个文件：`temperature.txt`、`humidity.txt`、`pressure.txt`，已放置于 `shared/sample_data/raw/`。

### 1.1 数据特征（已实测）
- **文件结构**：**116 行 NDJSON**（每行是一个独立的 JSON 对象，对应 1 天，含 56–72 条采样记录）。**不可直接对整文件调用 `json.loads()`**，必须逐行解析。
- **键与值特征**：
  - 行内时间戳**乱序**，必须统一按 ISO-8601 字符串升序重排。
  - 所有数值均为**字符串**（如 `"3.0"`, `"93"`, `"989"`）。
  - 存在真实**空字符串脏数据**（温度 15 条、湿度 15 条、气压 19 条，例如 `"2014-02-25T16:00:00": ""`）。
- **时间与数值范围**：
  - 时间跨度：`2014-02-13T00:00:00` → `2014-06-08T23:50:00`（115 天），三指标时间对齐交集 `8,203` 条。
  - 采样模式：每小时 `:00`、`:20`、`:50`（间隔为 `10 / 20 / 30` 分钟交替的**非均匀采样**）。
  - 温度：`-3.0 ~ 25.0 ℃`（均值 `9.06 ℃`）
  - 湿度：`12.0 ~ 100.0 %`（均值 `71.16 %`）
  - 气压：`986.0 ~ 1038.0 hPa`（均值 `1013.64 hPa`）
  - 全局皮尔逊相关性：`T-H = -0.5328`、`H-P = -0.2748`、`T-P = +0.0854`。

### 1.2 多区域模拟与时间轴约定
- `Zone_A`（安楼北侧开阔监测站）：**100% 原始真实数据**，不做任何数值修改。
- `Zone_B`（生态实验温室监测站）：基于原始数据确定性偏移（温度 `+3.5 ℃`、湿度 `+6.0 %`、气压 `-0.5 hPa` + 小幅确定性噪声）。
- `Zone_C`（博楼屋顶气象监测站）：基于原始数据确定性偏移（温度 `-1.2 ℃`、湿度 `-5.0 %`、气压 `-1.8 hPa` + 小幅确定性噪声）。
- **时间轴铁律**：发布端倍速回放时，Payload 中的键**必须保持原始传感器时间戳**（如 `2014-02-13T06:20:00`），入库和预测均以原始 `timestamp` 为横轴，`received_at` 仅记录接收时刻。

---

## 2. MQTT 通信协议规范

### 2.1 Broker 连接参数
- **标准 TCP 端口**：`1883`（Publisher、Processor 使用）
- **WebSocket 端口**：`9001`（Subscriber 浏览器端通过 `ws://<broker_ip>:9001` 连接）
- **认证模式**：局域网演示开启 `allow_anonymous true`
- **Keepalive**：`60s`

### 2.2 Topic 树与 QoS / Retain / LWT 策略

| Topic | 发布方 | 订阅方 | QoS | Retain | 说明 |
| :--- | :--- | :--- | :---: | :---: | :--- |
| `microclimate/{zone_id}/temperature` | Publisher | Processor, Subscriber | 1 | False | 区域温度实时数据（℃） |
| `microclimate/{zone_id}/humidity` | Publisher | Processor, Subscriber | 1 | False | 区域相对湿度实时数据（RH%） |
| `microclimate/{zone_id}/pressure` | Publisher | Processor, Subscriber | 1 | False | 区域大气压强实时数据（hPa） |
| `microclimate/{zone_id}/meta` | Publisher | Processor, Subscriber | 1 | **True** | 节点坐标与在线状态（支持 LWT 离线通知） |
| `microclimate/{zone_id}/alert` | Processor | Subscriber | 1 | False | 实时异常告警推送 |

- **通配符订阅**：Processor 默认订阅 `microclimate/+/temperature`、`microclimate/+/humidity`、`microclimate/+/pressure`、`microclimate/+/meta`（或订阅 `microclimate/+/+` 并显式忽略 `metric == "alert"`，防止自发自收死循环）。
- **遗嘱消息（LWT）**：Publisher 为某个 `zone_id` 建立连接（或主连接）时，调用 `will_set` 配置：
  - Topic：`microclimate/{zone_id}/meta`
  - Payload：与上线 meta 相同，但 `"status": "offline"`
  - `qos=1, retain=True`

### 2.3 Payload JSON 格式

#### (1) 传感器指标消息（严格兼容课程文档格式）
```json
{"2014-02-13T06:20:00": 3.0}
```
- **兼容规则**：
  - 值为数字（如 `3.0`）或数字字符串（如 `"3.0"`），接收端均需通过 `float(v)` 解析。
  - 若遇到空字符串 `""` 或无法转为 `float` 的值，Processor 丢弃该记录并累加 `dropped_count`（清洗计数器）。
  - 接收端应遍历整个 JSON 字典（兼容单条与批量键值对）。

#### (2) 节点元数据消息（`microclimate/{zone_id}/meta`）
```json
{
  "zone_id": "Zone_A",
  "name": "安楼北侧基准站",
  "area": "教学科研区",
  "x": 280,
  "y": 210,
  "lat": 31.2856,
  "lng": 121.2148,
  "status": "online",
  "timestamp": "2026-12-11T16:00:00"
}
```
- `x`, `y` 对应 `subscriber/public/campus_map.svg` 的 `viewBox="0 0 800 500"` 坐标系。
- `status` 取值：`"online"` | `"offline"`。

#### (3) 实时告警消息（`microclimate/{zone_id}/alert`）
```json
{
  "id": 12,
  "zone_id": "Zone_A",
  "metric_type": "temperature",
  "value": -1.5,
  "threshold": 0.0,
  "level": "warning",
  "rule_code": "LOW_TEMP",
  "message": "低温霜冻预警：温度降至 -1.5 ℃（阈值 <= 0.0 ℃）",
  "timestamp": "2014-02-14T04:00:00"
}
```
- `metric_type` 取值：`"temperature"` | `"humidity"` | `"pressure"` | `"composite"`。
- `level` 取值：`"info"` | `"warning"` | `"critical"`。

---

## 3. 告警规则定义（与 `shared/zones.json` 一致）

| 规则编码 | 指标 | 触发条件 | 级别 | 说明 |
| :--- | :--- | :--- | :--- | :--- |
| `LOW_TEMP` | `temperature` | `<= 0.0 ℃` | `warning` | 低温霜冻预警 |
| `HIGH_TEMP` | `temperature` | `>= 22.0 ℃` | `warning` | 高温偏热提示 |
| `HIGH_HUMIDITY` | `humidity` | `>= 92.0 %` | `warning` | 高湿凝露预警 |
| `LOW_HUMIDITY` | `humidity` | `<= 30.0 %` | `info` | 空气干燥提示 |
| `LOW_PRESSURE` | `pressure` | `<= 995.0 hPa` | `warning` | 低气压异常预警 |
| `STORM_PRECURSOR` | `composite` | 同区域同时间戳 `pressure <= 998.0 hPa` 且 `humidity >= 85.0 %` | `critical` | 强降水/天气突变前兆 |

---

## 4. Processor HTTP REST API 规范（成员 3 提供，成员 4 调用）

- **Base URL**：`http://<processor_ip>:8000/api/v1`
- **CORS**：必须开启 `allow_origins=["*"]`，支持局域网跨机访问。
- **监控页**：`GET /` 或 `GET /monitor` 返回数据处理端内置轻量状态页（展示入库总数、脏数据清洗数、模型评估摘要与导出按钮，满足课程“数据处理端需有图形界面”要求）。

### 4.1 统一响应格式
```json
{
  "code": 0,
  "message": "ok",
  "data": {}
}
```
> 业务错误时 `code != 0`（如 `400` 参数错误、`404` 无足够数据），`message` 说明原因。

### 4.2 接口清单

#### 1) `GET /api/v1/health` —— 系统状态与清洗统计
```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "mqtt_connected": true,
    "broker": "127.0.0.1:1883",
    "total_records": 2460,
    "dropped_records": 15,
    "alert_count": 18,
    "active_zones": ["Zone_A", "Zone_B", "Zone_C"]
  }
}
```

#### 2) `GET /api/v1/zones` —— 全部监测区域坐标与最新读数
```json
{
  "code": 0,
  "message": "ok",
  "data": [
    {
      "zone_id": "Zone_A",
      "name": "安楼北侧基准站",
      "area": "教学科研区",
      "x": 280,
      "y": 210,
      "lat": 31.2856,
      "lng": 121.2148,
      "status": "online",
      "alert_level": "normal",
      "latest": {
        "temperature": 9.5,
        "humidity": 72.0,
        "pressure": 1012.0,
        "timestamp": "2014-02-15T12:00:00"
      }
    }
  ]
}
```
> `alert_level` 取值：`"normal"` | `"info"` | `"warning"` | `"critical"`（决定地图圆点颜色）。

#### 3) `GET /api/v1/history` —— 查询历史时序数据
- **Query 参数**：
  - `zone_id`（必填，如 `Zone_A`）
  - `metric`（必填：`temperature` | `humidity` | `pressure`）
  - `limit`（可选，默认 `200`，最大 `2000`，按 `timestamp` 升序返回最近 `limit` 条）
  - `start` / `end`（可选，ISO-8601 时间范围过滤）
- **响应 `data`**：
```json
{
  "zone_id": "Zone_A",
  "metric": "temperature",
  "unit": "℃",
  "count": 200,
  "series": [
    {"timestamp": "2014-02-13T00:00:00", "value": 2.0},
    {"timestamp": "2014-02-13T00:20:00", "value": 2.0}
  ]
}
```

#### 4) `GET /api/v1/predict` —— 曲线拟合与短期预测
- **Query 参数**：
  - `zone_id`（必填）
  - `metric`（必填：`temperature` | `humidity` | `pressure`）
  - `window`（可选，默认 `72`，用于训练的历史点数，最少需要 `12` 条数据）
  - `horizon`（可选，默认 `12`，预测未来步数；步长建议统一按 `20` 分钟或历史平均间隔外推）
  - `model`（可选，默认 `poly`，可选 `poly` 多项式回归 / `ridge` 滞后特征岭回归 / `holt` 指数平滑 / `rf` 随机森林）
- **响应 `data`**：
```json
{
  "zone_id": "Zone_A",
  "metric": "temperature",
  "model": "poly",
  "metrics": {
    "rmse": 0.42,
    "mae": 0.31,
    "r2": 0.93
  },
  "history": [
    {"timestamp": "2014-02-14T00:00:00", "value": 4.0}
  ],
  "fitted": [
    {"timestamp": "2014-02-14T00:00:00", "value": 4.15}
  ],
  "forecast": [
    {"timestamp": "2014-02-15T00:20:00", "value": 5.2}
  ]
}
```
> 前端绘制方式：`history` 为实线、`fitted` 为淡色拟合对照线（可选）、`forecast` 为虚线，图例/角标直接展示 `RMSE` 与 `R²`。

#### 5) `GET /api/v1/correlation` —— 温/湿/压多参数关联分析
- **Query 参数**：
  - `zone_id`（必填）
  - `window`（可选，默认 `300`，取该区域最近对齐的样本数）
- **响应 `data`**：
```json
{
  "zone_id": "Zone_A",
  "sample_count": 280,
  "matrix": {
    "temperature": {"temperature": 1.0, "humidity": -0.58, "pressure": 0.09},
    "humidity":    {"temperature": -0.58, "humidity": 1.0, "pressure": -0.31},
    "pressure":    {"temperature": 0.09, "humidity": -0.31, "pressure": 1.0}
  },
  "scatter_th": [
    {"temperature": 5.0, "humidity": 82.0, "pressure": 1004.0, "timestamp": "2014-02-14T08:00:00"}
  ],
  "insights": [
    "温度与相对湿度呈显著负相关 (r = -0.58)，升温伴随空气相对湿度下降",
    "湿度与气压呈弱负相关 (r = -0.31)，低气压时段易出现高湿天气"
  ]
}
```

#### 6) `GET /api/v1/alerts` —— 历史告警日志
- **Query 参数**：`zone_id`（可选）、`level`（可选）、`limit`（默认 `50`）
- **响应 `data`**：按时间倒序的告警对象数组（字段同 MQTT `alert` Payload）。

#### 7) `GET /api/v1/export/csv` —— 导出本地存储数据
- **Query 参数**：`zone_id`（可选）、`metric`（可选）
- **响应**：`Content-Type: text/csv; charset=utf-8`，带 `Content-Disposition: attachment; filename=microclimate_export.csv`。

---

## 5. SQLite 数据库表结构（成员 3 维护）

数据库默认路径：`processor/data/microclimate.db`

```sql
CREATE TABLE IF NOT EXISTS sensor_readings (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    zone_id     TEXT NOT NULL,
    metric_type TEXT NOT NULL,   -- 'temperature' | 'humidity' | 'pressure'
    timestamp   TEXT NOT NULL,   -- ISO-8601 原始传感器时间戳
    value       REAL NOT NULL,
    received_at TEXT NOT NULL    -- 服务端入库时间
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_readings_zone_metric_ts
    ON sensor_readings(zone_id, metric_type, timestamp);

CREATE TABLE IF NOT EXISTS sensor_zones (
    zone_id    TEXT PRIMARY KEY,
    name       TEXT NOT NULL,
    area       TEXT DEFAULT '',
    x          REAL DEFAULT 0,
    y          REAL DEFAULT 0,
    lat        REAL DEFAULT 0,
    lng        REAL DEFAULT 0,
    status     TEXT DEFAULT 'offline',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS alert_logs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    zone_id     TEXT NOT NULL,
    metric_type TEXT NOT NULL,
    value       REAL NOT NULL,
    threshold   REAL NOT NULL,
    level       TEXT NOT NULL,
    rule_code   TEXT NOT NULL,
    message     TEXT NOT NULL,
    timestamp   TEXT NOT NULL,
    created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_alerts_created ON alert_logs(created_at DESC);
```

> 说明：`uq_readings_zone_metric_ts` 唯一索引配合 `INSERT OR REPLACE` 可避免反复回放同一数据包时产生重复脏记录，保证预测曲线稳定。

# 模块 C：数据处理、存储与智能预测引擎 (`processor/`)

## 1. 功能概览
- **MQTT 订阅与数据清洗** (`mqtt_ingestor.py`)：订阅 `microclimate/+/+`（自动忽略自身发出的 `alert` 防止循环），过滤原始数据中的空字符串 `""` 与非法值并统计清洗数量。
- **SQLite WAL 持久化** (`database.py`)：严格按 `docs/interface_spec.md` 建立 `sensor_readings`、`sensor_zones`、`alert_logs` 三表，支持并发读写与 CSV 报表导出。
- **非均匀时间轴多模型拟合与短期预测** (`analytics/predictor.py`)：针对数据集 `:00 / :20 / :50` 非均匀采样与 24 小时日周期特性，内置 4 种模型并实时输出 `RMSE`、`MAE`、`R²`：
  - `poly`：多项式 + 24h/12h 傅里叶日周期谐波回归（带尾部阻尼防外推发散）
  - `ridge`：20 分钟重采样 + 滞后特征 + 日周期岭回归（Ridge AR）
  - `holt`：Holt 阻尼线性趋势指数平滑（statsmodels）
  - `rf`：随机森林多步滚动时序回归（scikit-learn）
- **多参数相关性与复合气象告警** (`analytics/correlation.py`, `analytics/alert_engine.py`)：计算温/湿/压 3×3 皮尔逊相关系数矩阵、生成中文气象规律洞察，并检测单指标阈值及“低气压 + 高湿度”强降水前兆复合告警。
- **内置离线图形监控界面** (`/monitor`)：零外部 CDN 依赖，纯 HTML5 + SVG 双曲线图、四模型实时精度对比表、3×3 相关性热力图与实时日志。

## 2. 启动方式

```bash
cd processor
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 正常启动（连接局域网 MQTT Broker）
python main.py --broker 127.0.0.1 --port 8000

# 离线独立演示模式（自动预载多区域真实样本数据，不依赖 Broker 也可预览全部图表与 API）
python main.py --seed-demo --port 8000
```

打开浏览器访问：
- 数据处理端图形界面：`http://127.0.0.1:8000/monitor`
- Swagger 在线接口文档：`http://127.0.0.1:8000/docs`

## 3. 运行自动化测试与打包可执行文件

```bash
# 运行全部单元测试与 API 集成测试
pytest tests/ -v

# 打包为独立可执行文件（输出至 processor/dist/microclimate-processor/）
pyinstaller build.spec
```

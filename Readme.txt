================================================================================
《2026_2027_1 物联网应用概论》期末项目 —— Readme.txt
项目名称：基于 MQTT 的区域微气候（温/湿/气压）分布式监测与预测系统
================================================================================

一、项目小组成员与分工（总分 400 分，默认均衡分配）
--------------------------------------------------------------------------------
1. 林煜程（组长）  学号：2452650  贡献得分：100 分
   主要分工：总体架构与接口契约统筹、多机局域网全链路联调、最终文档整合与归档，
            并负责模块 C（processor/）数据处理与智能预测引擎开发（MQTT 通配符订阅、
            空值脏数据清洗与 SQLite WAL 持久化、非均匀时间轴四模型拟合预测与 RMSE/R²
            评估、温湿压皮尔逊相关性分析、单指标与复合告警引擎、REST API 及离线
            /monitor 图形控制台）。

2. 王子墨          学号：2454272  贡献得分：100 分
   主要分工：负责模块 A（broker/、shared/、docs/review/）基础设施与质量验收，
            包括 Eclipse Mosquitto 双协议（TCP 1883 + WebSocket 9001）局域网配置、
            自动化双通道回放与 LWT 离线遗嘱自测脚本（self_check.py）以及系统需求、
            设计与使用说明书评审稿起草。

3. 王天宇          学号：2451491  贡献得分：100 分
   主要分工：负责模块 B（publisher/）数据采集与发布端开发，包括课程原始 NDJSON
            乱序解析与空值保留、三区独立 MQTT 会话与独立 LWT 遗嘱机制、QoS 1
            逐帧确认、1x/5x/10x 倍速/单步/暂停/重置回放、PyQt6 桌面图形界面及
            PyInstaller 打包配置。

4. 卜天            学号：2350939  贡献得分：100 分
   主要分工：负责模块 D（subscriber/）订阅与交互可视化大屏开发，包括基于
            React 19 + TypeScript + ECharts + mqtt.js 的动态 Topic 订阅/退订管理
            与 RTT 延迟统计、嘉定校区离线 SVG 平面图点位交互、实时仪表盘、历史与
            预测双曲线图、3x3 相关性热力图、实时告警弹窗及单文件离线构建。

二、目录结构说明
--------------------------------------------------------------------------------
- docs/        ：终稿《需求、设计与软件说明文档》PDF、接口契约（interface_spec.md）
                 及评审稿文档（docs/review/）
- broker/      ：Mosquitto 配置文件（1883 TCP + 9001 WebSocket）与 Win/Mac 启动脚本
- shared/      ：共享区域与阈值配置（zones.json）、公共协议工具、样本数据与自测脚本
- publisher/   ：发布端源码与 PyQt6 桌面端程序（含 publisher.spec 打包配置）
- processor/   ：数据处理与预测服务源码（Python + FastAPI + SQLite，含 build.spec）
- subscriber/  ：订阅与可视化大屏源码（React + TypeScript + Vite + ECharts + mqtt.js）

三、快速启动顺序（局域网演示）
--------------------------------------------------------------------------------
1. 主机 A 启动 Broker：运行 broker/start_broker_mac.sh 或 broker\start_broker_win.bat
2. 主机 A/C 启动 Processor：cd processor && python main.py --broker <主机A_IP> --port 8000
   （浏览器访问 http://<Processor_IP>:8000/monitor 可查看数据处理端独立图形界面）
3. 主机 C 打开 Subscriber：直接用浏览器打开单文件离线大屏 subscriber/dist/index.html
   （或在 subscriber/ 执行 npm ci && npm run dev），在右上角「连接设置」关闭模拟模式并填入 IP
4. 主机 B 启动 Publisher：cd publisher && python main.py（输入主机 A IP、端口 1883 后开始发布）

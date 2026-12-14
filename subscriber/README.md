# 模块 D · 微气候订阅与可视化

双击交付包内的 `subscriber/dist/index.html` 即可演示。页面默认使用模拟数据，所有脚本、地图和图表都已打包，无需联网。仅下载 Git 源码时，先按文末步骤构建。

## 一分钟演示

1. 点击地图上的「生态温室」，确认站名变为 Zone_B，三项读数、趋势图、热力图和告警记录同步切换。模拟模式每 3 秒前进 20 分钟，打开约 12 秒后会出现一次高温告警。
2. 点击「相对湿度」卡片或趋势图上方的「湿度」切换指标。箭头表示较上一个采样点的绝对变化。实线是历史观测，虚线是未来 12 步预测。拖动图底滑块或使用滚轮缩放，悬停可读具体时间和值。
3. 取消「温度」勾选。输入自定义主题 `microclimate/Zone_A/temperature` 并点加号，切换安楼和温室，观察只有安楼恢复温度订阅。点击自定义主题旁的 × 退订，再勾选温度即可恢复全部站点。
4. 点击「连接设置」展示两个服务地址。没有后端时保留模拟模式。刷新页面可重置演示。

![模拟总览](screenshots/overview.png)
![切换到温室湿度](screenshots/switch.png)
![缩放曲线与模拟告警弹窗](screenshots/alert.png)

## 局域网联调

先启动 A 的 Broker、C 的处理端和 B 的发布端。所有电脑接入同一网络。在「连接设置」取消模拟模式，输入实际地址并应用。每次应用都会清空计数并恢复默认订阅。

| 地址 | 填写示例 | 用途 |
| --- | --- | --- |
| Broker WebSocket | `ws://192.168.1.10:9001` | 订阅实时读数、节点状态和告警。浏览器使用 WebSocket 端口，1883 留给 TCP 客户端。 |
| Processor API | `http://192.168.1.11:8000` | 每 5 秒读取站点、历史、预测、相关性和告警记录。 |

![设置](screenshots/settings.png)

检查顶部 MQTT 和 API 是否均显示已连接。如果浏览器提示本地网络访问，请允许访问演示服务。实时卡片等待发布端的新消息，API 独立提供历史分析，退订不会删除数据库记录。若发布端尚未就绪，可从完整仓库根目录运行以下脚本，把地址换成实际 Broker IP。

```sh
python3 shared/scripts/mock_publisher.py --host 127.0.0.1 --zones Zone_A Zone_B Zone_C --interval 0.5
```

MQTT 断线后每 3 秒尝试重连，连上后恢复所选主题。接收计数按 MQTT 消息包统计，一包可含多个时间点。延迟是浏览器发出订阅请求到收到 Broker 确认的往返耗时。历史回放时间不参与延迟计算。模拟模式没有网络延迟，显示横线。

![本机 MQTT 与模块 C 联调，含单站自定义温度订阅](screenshots/live.png)

## 如何解释图表

- 模拟模式用合成数据演示。最近 3 个值的平均值作为下一步预测，递推 12 步。RMSE 和 R² 来自历史窗口内的一步滚动预测。该结果不能用于评价模块 C。
- 联机模式使用模块 C 的预测与评价指标。RMSE 表示均方根误差，单位与当前指标一致。R² 是决定系数。预测最少需要 12 条读数。主分支初始版本的算法为占位实现，本次联调使用 `feat/processor` 的 `fc773b6`。
- 热力图展示最多 72 组三指标按时间对齐后的皮尔逊系数，接近 +1 表示同向，接近 −1 表示反向。地图颜色取最近告警等级，离线状态优先。

## 从源码运行

保留同级的 `shared/zones.json`。建议使用 Node.js 22.12 或更新的 LTS 版本。

```sh
cd subscriber
npm ci
npm run dev
```

使用 pnpm 也可在 `subscriber` 目录执行 `pnpm install --frozen-lockfile` 和 `pnpm dev`。

浏览器打开终端给出的地址，默认 http://localhost:5173 。运行 `npm run build` 执行 TypeScript 检查并生成独立的 `dist/index.html`。

界面使用 Vite、React 和 TypeScript。卡片、输入框、按钮、弹窗、滑动菜单和分段控件来自本地 Beautiful UI 组件目录 `src/beautiful/`。趋势图由 ECharts 绘制，MQTT.js 负责订阅。接口见完整仓库的 `docs/interface_spec.md`。

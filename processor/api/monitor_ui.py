"""Self-contained, 100% offline-ready HTML5 + SVG graphical UI for Data Processor (`/monitor`).

Design language: Swiss meteorological observatory / precision lab telemetry console.
Zero external CDN dependencies so it renders reliably on offline LAN / classroom projector demos.
"""

from __future__ import annotations

MONITOR_HTML = """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>微气候数据处理与分析控制台 · Processor</title>
  <style>
    :root {
      --bg: #f5f6f8;
      --surface: #ffffff;
      --surface-subtle: #f9fafb;
      --border: #e4e7ec;
      --border-strong: #d0d5dd;
      --ink: #101828;
      --ink-2: #475467;
      --ink-3: #667085;
      --blue: #1d4ed8;
      --blue-soft: rgba(29, 78, 216, 0.08);
      --amber: #d97706;
      --green: #047857;
      --green-soft: #ecfdf3;
      --red: #b42318;
      --red-soft: #fef3f2;
      --warn-soft: #fffaeb;
      --warn-ink: #b54708;
      --radius: 10px;
      --shadow: 0 1px 2px rgba(16, 24, 40, 0.05);
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
      font-size: 13px;
      line-height: 1.5;
      -webkit-font-smoothing: antialiased;
    }
    .num { font-variant-numeric: tabular-nums; font-feature-settings: "tnum"; }

    /* Top Navigation Bar */
    .topbar {
      position: sticky; top: 0; z-index: 20;
      background: rgba(255, 255, 255, 0.92);
      backdrop-filter: blur(8px);
      border-bottom: 1px solid var(--border);
    }
    .topbar-inner {
      max-width: 1360px; margin: 0 auto; padding: 10px 24px;
      display: flex; align-items: center; justify-content: space-between; gap: 16px; flex-wrap: wrap;
    }
    .brand { display: flex; align-items: center; gap: 10px; }
    .brand-mark {
      width: 28px; height: 28px; border-radius: 7px;
      background: var(--ink); color: #fff;
      display: grid; place-items: center; font-weight: 700; font-size: 12px; letter-spacing: -0.5px;
    }
    .brand h1 { margin: 0; font-size: 15px; font-weight: 600; color: var(--ink); }
    .brand .sub { font-size: 11.5px; color: var(--ink-3); }

    .top-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
    .status-chip {
      display: inline-flex; align-items: center; gap: 6px;
      padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 500;
      background: var(--surface-subtle); border: 1px solid var(--border); color: var(--ink-2);
    }
    .dot { width: 7px; height: 7px; border-radius: 50%; background: #98a2b3; }
    .dot.ok { background: #12b76a; }
    .dot.warn { background: #f79009; }

    .btn {
      display: inline-flex; align-items: center; gap: 5px;
      padding: 5px 11px; border-radius: 7px; font-size: 12px; font-weight: 500;
      background: var(--surface); color: var(--ink-2); border: 1px solid var(--border-strong);
      cursor: pointer; text-decoration: none; transition: all 0.12s ease;
    }
    .btn:hover { background: var(--surface-subtle); color: var(--ink); border-color: #98a2b3; }
    .btn.primary { background: var(--ink); color: #fff; border-color: var(--ink); }
    .btn.primary:hover { background: #1d2939; }
    .btn.ghost-danger { color: var(--red); border-color: var(--border); }
    .btn.ghost-danger:hover { background: var(--red-soft); border-color: #fecdca; }

    /* Main Container */
    .container { max-width: 1360px; margin: 0 auto; padding: 18px 24px 36px; }

    /* Unified Telemetry Summary Strip */
    .summary-strip {
      display: grid; grid-template-columns: repeat(4, 1fr);
      background: var(--surface); border: 1px solid var(--border);
      border-radius: var(--radius); box-shadow: var(--shadow);
      overflow: hidden;
    }
    .stat-cell {
      padding: 14px 18px; border-right: 1px solid var(--border);
      display: flex; flex-direction: column; justify-content: space-between;
    }
    .stat-cell:last-child { border-right: none; }
    .stat-label { font-size: 11.5px; font-weight: 500; color: var(--ink-3); text-transform: uppercase; letter-spacing: 0.3px; }
    .stat-row { display: flex; align-items: baseline; gap: 8px; margin-top: 6px; }
    .stat-val { font-size: 24px; font-weight: 650; color: var(--ink); letter-spacing: -0.5px; }
    .stat-tag { font-size: 11px; padding: 1px 6px; border-radius: 5px; font-weight: 500; }
    .stat-tag.ok { background: var(--green-soft); color: var(--green); }
    .stat-tag.neutral { background: var(--surface-subtle); color: var(--ink-2); border: 1px solid var(--border); }
    .stat-foot { font-size: 11.5px; color: var(--ink-3); margin-top: 4px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

    /* Filter Bar with Segmented Controls */
    .filter-bar {
      display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap;
      margin-top: 14px; padding: 10px 14px;
      background: var(--surface); border: 1px solid var(--border);
      border-radius: var(--radius); box-shadow: var(--shadow);
    }
    .filter-group { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
    .seg-wrap { display: inline-flex; align-items: center; gap: 6px; }
    .seg-label { font-size: 12px; color: var(--ink-3); font-weight: 500; }
    .seg {
      display: inline-flex; background: var(--bg); padding: 2px;
      border-radius: 7px; border: 1px solid var(--border);
    }
    .seg button {
      border: none; background: transparent; color: var(--ink-2);
      padding: 4px 10px; border-radius: 5px; font-size: 12px; font-weight: 500;
      cursor: pointer; transition: all 0.12s ease;
    }
    .seg button.active {
      background: var(--surface); color: var(--ink);
      box-shadow: 0 1px 2px rgba(16, 24, 40, 0.08);
    }
    select.clean-select {
      -webkit-appearance: none;
      appearance: none;
      background: var(--surface); color: var(--ink);
      border: 1px solid var(--border-strong); border-radius: 7px;
      padding: 4px 26px 4px 10px; font-size: 12px; font-weight: 500; cursor: pointer;
      background-image: linear-gradient(45deg, transparent 50%, #667085 50%), linear-gradient(135deg, #667085 50%, transparent 50%);
      background-position: calc(100% - 13px) 50%, calc(100% - 8px) 50%;
      background-size: 5px 5px, 5px 5px; background-repeat: no-repeat;
    }
    .auto-toggle { display: inline-flex; align-items: center; gap: 6px; font-size: 12px; color: var(--ink-2); cursor: pointer; }

    /* Main Workspace Grid */
    .workspace {
      display: grid; grid-template-columns: 1.55fr 1fr; gap: 16px; margin-top: 16px;
      align-items: start;
    }
    .col { display: flex; flex-direction: column; gap: 16px; }

    .card {
      background: var(--surface); border: 1px solid var(--border);
      border-radius: var(--radius); box-shadow: var(--shadow);
      padding: 16px 18px;
    }
    .card-header {
      display: flex; align-items: flex-start; justify-content: space-between; gap: 12px;
      margin-bottom: 12px; flex-wrap: wrap;
    }
    .card-title { margin: 0; font-size: 14px; font-weight: 600; color: var(--ink); }
    .card-desc { margin: 2px 0 0; font-size: 11.5px; color: var(--ink-3); }

    .metric-inline { display: flex; gap: 14px; align-items: center; }
    .metric-item { text-align: right; }
    .metric-item .m-k { font-size: 10.5px; color: var(--ink-3); text-transform: uppercase; letter-spacing: 0.4px; }
    .metric-item .m-v { font-size: 14px; font-weight: 650; color: var(--ink); }
    .metric-item .m-v.accent { color: var(--green); }

    /* Interactive Chart Area */
    .chart-stage {
      position: relative;
      background: var(--surface-subtle);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 8px 6px 4px;
      min-height: 300px;
      display: flex; align-items: center; justify-content: center;
    }
    .chart-tooltip {
      position: absolute; pointer-events: none; display: none;
      background: rgba(16, 24, 40, 0.94); color: #f8fafc;
      padding: 8px 10px; border-radius: 7px; font-size: 11.5px; line-height: 1.55;
      box-shadow: 0 8px 20px rgba(16, 24, 40, 0.18); z-index: 10; min-width: 162px;
    }
    .chart-tooltip .tt-time { font-weight: 600; color: #e2e8f0; border-bottom: 1px solid rgba(255,255,255,0.12); padding-bottom: 3px; margin-bottom: 4px; }
    .chart-tooltip .tt-row { display: flex; justify-content: space-between; gap: 12px; }
    .legend-bar {
      display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px;
      margin-top: 10px; font-size: 11.5px; color: var(--ink-3);
    }
    .legend-items { display: flex; gap: 16px; flex-wrap: wrap; }
    .legend-items span { display: inline-flex; align-items: center; gap: 6px; }
    .swatch { width: 16px; height: 2.5px; display: inline-block; border-radius: 2px; }
    .swatch.dash { background: repeating-linear-gradient(90deg, var(--amber) 0 4px, transparent 4px 7px); }
    .swatch.dot-line { background: repeating-linear-gradient(90deg, var(--green) 0 3px, transparent 3px 6px); }

    /* Benchmark Table */
    table.data-table { width: 100%; border-collapse: collapse; font-size: 12px; }
    table.data-table th {
      text-align: left; font-size: 11px; font-weight: 600; color: var(--ink-3);
      padding: 6px 8px; border-bottom: 1px solid var(--border);
    }
    table.data-table td {
      padding: 9px 8px; border-bottom: 1px solid #f2f4f7; color: var(--ink-2); vertical-align: middle;
    }
    table.data-table tr:last-child td { border-bottom: none; }
    table.data-table tr.is-best td { background: #f6fef9; color: var(--ink); }
    table.data-table tr { cursor: pointer; }
    table.data-table tr:hover td { background: var(--surface-subtle); }
    .best-pill {
      display: inline-block; font-size: 10px; font-weight: 600; padding: 1px 5px;
      border-radius: 4px; background: var(--green-soft); color: var(--green); margin-left: 6px;
    }
    .r2-bar {
      display: inline-flex; align-items: center; gap: 6px;
    }
    .r2-track {
      width: 44px; height: 5px; border-radius: 99px; background: #eaecf0; overflow: hidden;
    }
    .r2-fill { height: 100%; background: var(--blue); border-radius: 99px; }
    tr.is-best .r2-fill { background: var(--green); }

    /* Correlation Heatmap */
    .hm-grid {
      display: grid; grid-template-columns: 64px repeat(3, 1fr); gap: 5px;
      margin-top: 4px;
    }
    .hm-axis {
      display: flex; align-items: center; justify-content: center;
      font-size: 11.5px; font-weight: 500; color: var(--ink-3);
    }
    .hm-cell {
      border-radius: 7px; padding: 12px 6px; text-align: center;
      font-weight: 650; font-size: 13px; border: 1px solid rgba(16, 24, 40, 0.05);
    }
    .insight-list {
      margin: 12px 0 0; padding: 10px 12px 10px 26px;
      background: var(--surface-subtle); border: 1px solid var(--border);
      border-radius: 8px; font-size: 12px; color: var(--ink-2); line-height: 1.65;
    }
    .insight-list li + li { margin-top: 3px; }

    /* Split Tabs for Alerts & Ingestion Feed */
    .tab-header {
      display: flex; align-items: center; justify-content: space-between;
      border-bottom: 1px solid var(--border); padding-bottom: 10px; margin-bottom: 10px;
    }
    .tab-btns { display: flex; gap: 4px; }
    .tab-btn {
      border: none; background: transparent; padding: 5px 10px; border-radius: 6px;
      font-size: 12.5px; font-weight: 500; color: var(--ink-3); cursor: pointer;
    }
    .tab-btn.active { background: var(--bg); color: var(--ink); font-weight: 600; }

    .feed-list {
      list-style: none; padding: 0; margin: 0; max-height: 255px; overflow-y: auto;
    }
    .feed-row {
      display: flex; align-items: flex-start; justify-content: space-between; gap: 12px;
      padding: 8px 6px; border-bottom: 1px solid #f2f4f7; font-size: 12px;
    }
    .feed-row:last-child { border-bottom: none; }
    .feed-left { display: flex; align-items: flex-start; gap: 8px; min-width: 0; }
    .sev-pill {
      flex-shrink: 0; font-size: 10.5px; font-weight: 600; padding: 1px 6px;
      border-radius: 5px; margin-top: 1px;
    }
    .sev-pill.critical { background: var(--red-soft); color: var(--red); }
    .sev-pill.warning { background: var(--warn-soft); color: var(--warn-ink); }
    .sev-pill.info, .sev-pill.data, .sev-pill.meta { background: var(--blue-soft); color: var(--blue); }
    .sev-pill.clean { background: #f4f3ff; color: #5925dc; }
    .sev-pill.system { background: var(--surface-subtle); color: var(--ink-2); border: 1px solid var(--border); }
    .feed-msg { color: var(--ink); word-break: break-word; }
    .feed-sub { font-size: 11px; color: var(--ink-3); margin-top: 2px; }
    .feed-ts { flex-shrink: 0; font-size: 11px; color: var(--ink-3); white-space: nowrap; }

    .empty-state {
      text-align: center; padding: 36px 16px; color: var(--ink-3); font-size: 12.5px;
    }

    @media (max-width: 1040px) {
      .summary-strip { grid-template-columns: repeat(2, 1fr); }
      .stat-cell:nth-child(2) { border-right: none; }
      .stat-cell:nth-child(1), .stat-cell:nth-child(2) { border-bottom: 1px solid var(--border); }
      .workspace { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-inner">
      <div class="brand">
        <div class="brand-mark">MC</div>
        <div>
          <h1>微气候数据处理与分析引擎</h1>
          <div class="sub">Data Processor · SQLite 持久化 / 时序拟合预测 / 多参数关联分析</div>
        </div>
      </div>
      <div class="top-actions">
        <span class="status-chip"><span id="mqttDot" class="dot"></span><span id="mqttText">检测 Broker...</span></span>
        <button class="btn primary" onclick="seedDemo()">载入演示数据</button>
        <a class="btn" id="csvLink" href="/api/v1/export/csv">导出 CSV</a>
        <a class="btn" href="/docs" target="_blank">API 文档</a>
        <button class="btn ghost-danger" onclick="clearDb()">清空数据</button>
      </div>
    </div>
  </header>

  <main class="container">
    <!-- Unified 4-column Telemetry Strip -->
    <section class="summary-strip">
      <div class="stat-cell">
        <div class="stat-label">SQLite 有效入库读数</div>
        <div class="stat-row">
          <span class="stat-val num" id="kpiTotal">0</span>
          <span class="stat-tag neutral" id="kpiZoneCount">0 站</span>
        </div>
        <div class="stat-foot num" id="kpiZones">等待数据接入...</div>
      </div>
      <div class="stat-cell">
        <div class="stat-label">脏数据自动清洗</div>
        <div class="stat-row">
          <span class="stat-val num" id="kpiDropped">0</span>
          <span class="stat-tag neutral">空值过滤</span>
        </div>
        <div class="stat-foot">剔除原始数据集中空字符串 "" 与异常格式</div>
      </div>
      <div class="stat-cell">
        <div class="stat-label">触发气象告警</div>
        <div class="stat-row">
          <span class="stat-val num" id="kpiAlerts">0</span>
          <span class="stat-tag neutral">单指标 + 复合</span>
        </div>
        <div class="stat-foot">含低气压 + 高湿强降水前兆检测</div>
      </div>
      <div class="stat-cell">
        <div class="stat-label">当前模型拟合优度 (R²)</div>
        <div class="stat-row">
          <span class="stat-val num" id="kpiR2">--</span>
          <span class="stat-tag ok" id="kpiModelTag">poly</span>
        </div>
        <div class="stat-foot num" id="kpiRmse">RMSE -- · MAE --</div>
      </div>
    </section>

    <!-- Controls Bar -->
    <section class="filter-bar">
      <div class="filter-group">
        <div class="seg-wrap">
          <span class="seg-label">监测站</span>
          <div class="seg" id="zoneSeg">
            <button data-val="Zone_A" class="active">Zone_A 安楼</button>
            <button data-val="Zone_B">Zone_B 温室</button>
            <button data-val="Zone_C">Zone_C 博楼</button>
          </div>
        </div>
        <div class="seg-wrap">
          <span class="seg-label">指标</span>
          <div class="seg" id="metricSeg">
            <button data-val="temperature" class="active">温度 ℃</button>
            <button data-val="humidity">湿度 %</button>
            <button data-val="pressure">气压 hPa</button>
          </div>
        </div>
        <div class="seg-wrap">
          <span class="seg-label">模型</span>
          <select class="clean-select" id="selModel" onchange="state.model=this.value; refreshPredict()">
            <option value="rf">随机森林时序回归 (rf)</option>
            <option value="ridge">滞后特征岭回归 (ridge)</option>
            <option value="poly" selected>多项式 + 日周期谐波 (poly)</option>
            <option value="holt">Holt 阻尼指数平滑 (holt)</option>
          </select>
        </div>
        <div class="seg-wrap">
          <span class="seg-label">窗口</span>
          <select class="clean-select" id="selWindow" onchange="state.window=Number(this.value); refreshPredict()">
            <option value="72" selected>72 点（约 1 天）</option>
            <option value="144">144 点（约 2 天）</option>
            <option value="216">216 点（约 3 天）</option>
          </select>
        </div>
      </div>
      <div class="filter-group">
        <label class="auto-toggle">
          <input type="checkbox" id="chkAuto" checked onchange="toggleAuto()" /> 4s 自动刷新
        </label>
        <button class="btn" onclick="refreshAll()">立即刷新</button>
      </div>
    </section>

    <!-- Main Workspace -->
    <section class="workspace">
      <!-- Left Column: Fitting & Forecast Chart + Alerts/Ingestion Tabs -->
      <div class="col">
        <div class="card">
          <div class="card-header">
            <div>
              <h2 class="card-title">历史拟合与未来短期预测曲线</h2>
              <p class="card-desc">基于真实非均匀时间戳建模；移动鼠标至曲线可查看逐点实测、拟合与残差</p>
            </div>
            <div class="metric-inline">
              <div class="metric-item"><div class="m-k">RMSE</div><div class="m-v num" id="pillRmse">--</div></div>
              <div class="metric-item"><div class="m-k">MAE</div><div class="m-v num" id="pillMae">--</div></div>
              <div class="metric-item"><div class="m-k">R²</div><div class="m-v accent num" id="pillR2">--</div></div>
            </div>
          </div>

          <div class="chart-stage" id="chartStage">
            <div class="empty-state">暂无足够数据（至少需要 12 条）。可启动发布端，或点击右上角“载入演示数据”。</div>
            <div class="chart-tooltip num" id="chartTooltip"></div>
          </div>

          <div class="legend-bar">
            <div class="legend-items">
              <span><i class="swatch" style="background:var(--blue);"></i>历史实测</span>
              <span><i class="swatch dash"></i>模型拟合</span>
              <span><i class="swatch dot-line"></i>未来预测 (+4h)</span>
            </div>
            <span class="num" id="chartSpanText">时间范围：--</span>
          </div>
        </div>

        <div class="card">
          <div class="tab-header">
            <div class="tab-btns">
              <button class="tab-btn active" id="tabAlerts" onclick="switchTab('alerts')">异常告警记录</button>
              <button class="tab-btn" id="tabLogs" onclick="switchTab('logs')">MQTT 入库与清洗日志</button>
            </div>
            <span class="sub num" id="feedMetaText">--</span>
          </div>
          <ul class="feed-list" id="feedList">
            <li class="empty-state">加载中...</li>
          </ul>
        </div>
      </div>

      <!-- Right Column: 4-Model Benchmark + Pearson Correlation -->
      <div class="col">
        <div class="card">
          <div class="card-header">
            <div>
              <h2 class="card-title">四模型实时精度对比</h2>
              <p class="card-desc">点击任意行可一键切换左侧预测曲线模型</p>
            </div>
            <span class="stat-tag neutral num" id="cmpWindow">窗口 --</span>
          </div>
          <table class="data-table">
            <thead>
              <tr>
                <th>模型</th>
                <th>RMSE ↓</th>
                <th>MAE ↓</th>
                <th>R² ↑</th>
                <th>下步预测</th>
              </tr>
            </thead>
            <tbody id="cmpBody">
              <tr><td colspan="5" class="empty-state">等待数据...</td></tr>
            </tbody>
          </table>
        </div>

        <div class="card">
          <div class="card-header">
            <div>
              <h2 class="card-title">温-湿-压皮尔逊相关性矩阵</h2>
              <p class="card-desc">同时间戳三参数对齐计算（蓝=正相关，红=负相关）</p>
            </div>
            <span class="stat-tag neutral num" id="corrCount">对齐 0 条</span>
          </div>
          <div class="hm-grid" id="heatmapBox"></div>
          <ul class="insight-list" id="insightsList"></ul>
        </div>
      </div>
    </section>
  </main>

<script>
const state = {
  zone: 'Zone_A',
  metric: 'temperature',
  model: 'poly',
  window: 72,
  activeTab: 'alerts',
  alerts: [],
  logs: [],
  lastMsgAt: '--'
};
const UNITS = { temperature: '℃', humidity: '%', pressure: 'hPa' };
const MODEL_SHORT = {
  rf: '随机森林 (RF)',
  ridge: '滞后岭回归 (Ridge)',
  poly: '多项式+日周期 (Poly)',
  holt: 'Holt 阻尼平滑'
};
let timer = null;

// Bind segmented controls
function bindSeg(id, key) {
  const wrap = document.getElementById(id);
  wrap.querySelectorAll('button').forEach(btn => {
    btn.addEventListener('click', () => {
      wrap.querySelectorAll('button').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      state[key] = btn.dataset.val;
      refreshAll();
    });
  });
}
bindSeg('zoneSeg', 'zone');
bindSeg('metricSeg', 'metric');

function switchTab(tab) {
  state.activeTab = tab;
  document.getElementById('tabAlerts').classList.toggle('active', tab === 'alerts');
  document.getElementById('tabLogs').classList.toggle('active', tab === 'logs');
  renderFeed();
}

function selectModelFromTable(modelKey) {
  state.model = modelKey;
  document.getElementById('selModel').value = modelKey;
  refreshPredict();
}

async function apiGet(path) {
  const res = await fetch(path);
  return await res.json();
}

function heatStyle(r) {
  const a = Math.min(1, Math.abs(r));
  if (Math.abs(r - 1.0) < 1e-6) {
    return 'background:#f2f4f7; color:#667085;';
  }
  if (r > 0) {
    const bg = `rgba(29, 78, 216, ${(0.08 + 0.42 * a).toFixed(2)})`;
    const color = a > 0.6 ? '#ffffff' : '#1e3a8a';
    return `background:${bg}; color:${color};`;
  }
  const bg = `rgba(180, 35, 24, ${(0.08 + 0.42 * a).toFixed(2)})`;
  const color = a > 0.6 ? '#ffffff' : '#7a271a';
  return `background:${bg}; color:${color};`;
}

function renderSvgChart(pred, unit) {
  const stage = document.getElementById('chartStage');
  const hist = pred.history || [];
  const fit = pred.fitted || [];
  const fc = pred.forecast || [];
  if (hist.length < 2) {
    stage.innerHTML = '<div class="empty-state">暂无足够数据用于绘图</div><div class="chart-tooltip num" id="chartTooltip"></div>';
    return;
  }

  const W = 760, H = 290;
  const pad = { l: 54, r: 22, t: 20, b: 34 };
  const plotW = W - pad.l - pad.r;
  const plotH = H - pad.t - pad.b;

  const allPts = [...hist, ...fit, ...fc];
  const times = allPts.map(p => new Date(p.timestamp).getTime());
  const vals = allPts.map(p => p.value);
  const minT = Math.min(...times), maxT = Math.max(...times);
  let minV = Math.min(...vals), maxV = Math.max(...vals);
  if (Math.abs(maxV - minV) < 1e-6) { minV -= 1; maxV += 1; }
  const marginV = (maxV - minV) * 0.14;
  minV -= marginV; maxV += marginV;

  const sx = t => pad.l + ((t - minT) / Math.max(1, maxT - minT)) * plotW;
  const sy = v => pad.t + plotH - ((v - minV) / (maxV - minV)) * plotH;

  const toPath = arr => arr.map((p, i) =>
    `${i === 0 ? 'M' : 'L'}${sx(new Date(p.timestamp).getTime()).toFixed(1)},${sy(p.value).toFixed(1)}`
  ).join(' ');

  const histPath = toPath(hist);
  const lastHistX = sx(new Date(hist[hist.length - 1].timestamp).getTime());
  const firstHistX = sx(new Date(hist[0].timestamp).getTime());
  const baseY = pad.t + plotH;
  const areaPath = `${histPath} L${lastHistX.toFixed(1)},${baseY.toFixed(1)} L${firstHistX.toFixed(1)},${baseY.toFixed(1)} Z`;

  const fcConnected = [hist[hist.length - 1], ...fc];
  const fcDots = fc.map(p =>
    `<circle cx="${sx(new Date(p.timestamp).getTime()).toFixed(1)}" cy="${sy(p.value).toFixed(1)}" r="2.4" fill="#047857" stroke="#fff" stroke-width="1"/>`
  ).join('');

  // Y gridlines
  let gridSvg = '';
  for (let i = 0; i <= 4; i++) {
    const v = minV + (maxV - minV) * (i / 4);
    const y = sy(v);
    gridSvg += `<line x1="${pad.l}" y1="${y.toFixed(1)}" x2="${W - pad.r}" y2="${y.toFixed(1)}" stroke="#e4e7ec" stroke-width="1"/>`;
    gridSvg += `<text x="${pad.l - 8}" y="${(y + 3.5).toFixed(1)}" fill="#667085" font-size="10.5" text-anchor="end">${v.toFixed(1)}${unit}</text>`;
  }

  // X ticks with smart spacing (no collision)
  const fmtTs = s => s.replace('T', ' ').slice(5, 16);
  const midPt = hist[Math.floor(hist.length / 2)];
  const midX = sx(new Date(midPt.timestamp).getTime());
  const splitNearEnd = (W - pad.r - lastHistX) < 125;
  const xTicks = [
    { x: pad.l, label: fmtTs(hist[0].timestamp), anchor: 'start' },
    { x: midX, label: fmtTs(midPt.timestamp), anchor: 'middle' },
    { x: splitNearEnd ? lastHistX - 8 : lastHistX, label: fmtTs(hist[hist.length - 1].timestamp), anchor: splitNearEnd ? 'end' : 'middle' },
    { x: W - pad.r, label: fc.length ? fmtTs(fc[fc.length - 1].timestamp) : '', anchor: 'end' }
  ];
  const xTickSvg = xTicks.map(t =>
    `<text x="${t.x.toFixed(1)}" y="${H - 10}" fill="#667085" font-size="10.5" text-anchor="${t.anchor}">${t.label}</text>`
  ).join('');

  document.getElementById('chartSpanText').textContent =
    `${fmtTs(hist[0].timestamp)} → ${fc.length ? fmtTs(fc[fc.length - 1].timestamp) : fmtTs(hist[hist.length - 1].timestamp)}`;

  stage.innerHTML = `
    <svg id="mainSvg" viewBox="0 0 ${W} ${H}" width="100%" height="290" style="display:block; cursor:crosshair;">
      <defs>
        <linearGradient id="histArea" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#1d4ed8" stop-opacity="0.14"/>
          <stop offset="100%" stop-color="#1d4ed8" stop-opacity="0.01"/>
        </linearGradient>
      </defs>
      ${gridSvg}
      <rect x="${lastHistX.toFixed(1)}" y="${pad.t}" width="${Math.max(0, W - pad.r - lastHistX).toFixed(1)}" height="${plotH}" fill="#ecfdf3" opacity="0.65"/>
      <line x1="${lastHistX.toFixed(1)}" y1="${pad.t}" x2="${lastHistX.toFixed(1)}" y2="${baseY}" stroke="#047857" stroke-dasharray="3 3" stroke-width="1.2" opacity="0.7"/>
      <text x="${(lastHistX + 6).toFixed(1)}" y="${pad.t + 13}" fill="#047857" font-size="10.5" font-weight="600">预测区间</text>
      <path d="${areaPath}" fill="url(#histArea)"/>
      <path d="${histPath}" fill="none" stroke="#1d4ed8" stroke-width="2" stroke-linejoin="round"/>
      <path d="${toPath(fit)}" fill="none" stroke="#d97706" stroke-width="1.5" stroke-dasharray="4 3"/>
      <path d="${toPath(fcConnected)}" fill="none" stroke="#047857" stroke-width="2" stroke-dasharray="3 3"/>
      ${fcDots}
      <line id="hoverLine" x1="0" y1="${pad.t}" x2="0" y2="${baseY}" stroke="#475467" stroke-width="1" stroke-dasharray="2 2" style="display:none;"/>
      <circle id="hoverDot" cx="0" cy="0" r="4" fill="#1d4ed8" stroke="#fff" stroke-width="1.8" style="display:none;"/>
      ${xTickSvg}
    </svg>
    <div class="chart-tooltip num" id="chartTooltip"></div>
  `;

  // Build lookup array for smooth hover crosshair
  const fitMap = new Map(fit.map(p => [p.timestamp, p.value]));
  const interactivePts = [
    ...hist.map(p => ({
      ts: p.timestamp,
      x: sx(new Date(p.timestamp).getTime()),
      y: sy(p.value),
      actual: p.value,
      fitted: fitMap.get(p.timestamp),
      kind: 'history'
    })),
    ...fc.map(p => ({
      ts: p.timestamp,
      x: sx(new Date(p.timestamp).getTime()),
      y: sy(p.value),
      forecast: p.value,
      kind: 'forecast'
    }))
  ];

  const svg = document.getElementById('mainSvg');
  const hLine = document.getElementById('hoverLine');
  const hDot = document.getElementById('hoverDot');
  const tip = document.getElementById('chartTooltip');

  svg.addEventListener('mousemove', (e) => {
    const rect = svg.getBoundingClientRect();
    const relX = ((e.clientX - rect.left) / rect.width) * W;
    let nearest = interactivePts[0];
    let bestDist = Infinity;
    for (const pt of interactivePts) {
      const d = Math.abs(pt.x - relX);
      if (d < bestDist) { bestDist = d; nearest = pt; }
    }
    if (!nearest) return;
    hLine.setAttribute('x1', nearest.x.toFixed(1));
    hLine.setAttribute('x2', nearest.x.toFixed(1));
    hLine.style.display = 'block';
    hDot.setAttribute('cx', nearest.x.toFixed(1));
    hDot.setAttribute('cy', nearest.y.toFixed(1));
    hDot.setAttribute('fill', nearest.kind === 'forecast' ? '#047857' : '#1d4ed8');
    hDot.style.display = 'block';

    let rowsHtml = '';
    if (nearest.kind === 'history') {
      const err = nearest.fitted !== undefined ? (nearest.actual - nearest.fitted) : null;
      rowsHtml = `
        <div class="tt-row"><span>实测值</span><b>${nearest.actual.toFixed(2)} ${unit}</b></div>
        <div class="tt-row"><span>拟合值</span><b>${nearest.fitted !== undefined ? nearest.fitted.toFixed(2) : '--'} ${unit}</b></div>
        ${err !== null ? `<div class="tt-row"><span>拟合残差</span><span>${err >= 0 ? '+' : ''}${err.toFixed(2)} ${unit}</span></div>` : ''}
      `;
    } else {
      rowsHtml = `<div class="tt-row"><span>未来预测值</span><b style="color:#6ee7b7">${nearest.forecast.toFixed(2)} ${unit}</b></div>`;
    }
    tip.innerHTML = `<div class="tt-time">${nearest.ts.replace('T', ' ')}</div>${rowsHtml}`;
    tip.style.display = 'block';
    const tipLeft = Math.min(rect.width - 178, Math.max(8, (nearest.x / W) * rect.width + 12));
    const tipTop = Math.max(8, Math.min(rect.height - 96, (nearest.y / H) * rect.height - 24));
    tip.style.left = `${tipLeft}px`;
    tip.style.top = `${tipTop}px`;
  });

  svg.addEventListener('mouseleave', () => {
    hLine.style.display = 'none';
    hDot.style.display = 'none';
    tip.style.display = 'none';
  });
}

function renderHeatmap(corr) {
  const labels = [
    { key: 'temperature', name: '温度' },
    { key: 'humidity', name: '湿度' },
    { key: 'pressure', name: '气压' }
  ];
  let html = '<div></div>' + labels.map(l => `<div class="hm-axis">${l.name}</div>`).join('');
  for (const r of labels) {
    html += `<div class="hm-axis">${r.name}</div>`;
    for (const c of labels) {
      const val = corr.matrix?.[r.key]?.[c.key] ?? 0;
      html += `<div class="hm-cell num" style="${heatStyle(val)}">${val.toFixed(2)}</div>`;
    }
  }
  document.getElementById('heatmapBox').innerHTML = html;
  document.getElementById('corrCount').textContent = `对齐 ${corr.sample_count ?? 0} 条`;
  document.getElementById('insightsList').innerHTML =
    (corr.insights || []).map(s => `<li>${s}</li>`).join('');
}

function renderFeed() {
  const ul = document.getElementById('feedList');
  const meta = document.getElementById('feedMetaText');
  if (state.activeTab === 'alerts') {
    meta.textContent = `${state.zone} 最新 ${state.alerts.length} 条告警`;
    if (!state.alerts.length) {
      ul.innerHTML = '<li class="empty-state">当前监测站暂无触发告警</li>';
      return;
    }
    ul.innerHTML = state.alerts.map(a => `
      <li class="feed-row">
        <div class="feed-left">
          <span class="sev-pill ${a.level}">${a.level === 'critical' ? '严重' : a.level === 'warning' ? '预警' : '提示'}</span>
          <div>
            <div class="feed-msg">${a.message}</div>
            <div class="feed-sub">${a.zone_id} · 规则 ${a.rule_code}</div>
          </div>
        </div>
        <span class="feed-ts num">${a.timestamp.replace('T', ' ')}</span>
      </li>
    `).join('');
  } else {
    meta.textContent = `最后入库：${state.lastMsgAt}`;
    if (!state.logs.length) {
      ul.innerHTML = '<li class="empty-state">暂无实时 MQTT 入库事件（启动 Broker 与发布端后自动滚动）</li>';
      return;
    }
    ul.innerHTML = state.logs.map(l => `
      <li class="feed-row">
        <div class="feed-left">
          <span class="sev-pill ${l.kind}">${l.kind.toUpperCase()}</span>
          <div>
            <div class="feed-msg">${l.detail}</div>
            <div class="feed-sub">${l.topic}</div>
          </div>
        </div>
        <span class="feed-ts num">${l.time.replace('T', ' ').slice(0, 19)}</span>
      </li>
    `).join('');
  }
}

async function refreshSummary() {
  const res = await apiGet('/api/v1/monitor/summary');
  if (res.code !== 0) return;
  const d = res.data;
  const dot = document.getElementById('mqttDot');
  dot.className = 'dot ' + (d.mqtt_connected ? 'ok' : 'warn');
  document.getElementById('mqttText').textContent = d.mqtt_connected
    ? `MQTT 在线 (${d.broker})`
    : `离线预览 (${d.broker} 未连接)`;

  document.getElementById('kpiTotal').textContent = d.total_records.toLocaleString();
  document.getElementById('kpiDropped').textContent = d.dropped_records.toLocaleString();
  document.getElementById('kpiAlerts').textContent = d.alert_count.toLocaleString();
  const zList = d.zone_summary || [];
  document.getElementById('kpiZoneCount').textContent = `${zList.length} 监测站`;
  document.getElementById('kpiZones').textContent = zList.length
    ? zList.map(z => `${z.zone_id}: ${z.reading_count}`).join('  ·  ')
    : '暂无入库数据';

  state.logs = d.recent_logs || [];
  state.lastMsgAt = d.last_message_at || '--';
  if (state.activeTab === 'logs') renderFeed();
}

async function refreshPredict() {
  const { zone, metric, model, window: win } = state;
  const unit = UNITS[metric] || '';
  document.getElementById('csvLink').href = `/api/v1/export/csv?zone_id=${zone}&metric=${metric}`;
  document.getElementById('kpiModelTag').textContent = model;

  const predRes = await apiGet(`/api/v1/predict?zone_id=${zone}&metric=${metric}&window=${win}&horizon=12&model=${model}`);
  if (predRes.code === 0) {
    const m = predRes.data.metrics;
    document.getElementById('pillRmse').textContent = `${m.rmse.toFixed(3)} ${unit}`;
    document.getElementById('pillMae').textContent = `${m.mae.toFixed(3)} ${unit}`;
    document.getElementById('pillR2').textContent = m.r2.toFixed(3);
    document.getElementById('kpiR2').textContent = m.r2.toFixed(3);
    document.getElementById('kpiRmse').textContent = `RMSE ${m.rmse.toFixed(3)} ${unit} · MAE ${m.mae.toFixed(3)} ${unit}`;
    renderSvgChart(predRes.data, unit);
  } else {
    document.getElementById('chartStage').innerHTML =
      `<div class="empty-state">${predRes.message}</div><div class="chart-tooltip num" id="chartTooltip"></div>`;
    document.getElementById('kpiR2').textContent = '--';
  }

  const cmpRes = await apiGet(`/api/v1/predict/compare?zone_id=${zone}&metric=${metric}&window=${win}&horizon=12`);
  if (cmpRes.code === 0) {
    document.getElementById('cmpWindow').textContent = `窗口 ${cmpRes.data.window} 点`;
    document.getElementById('cmpBody').innerHTML = cmpRes.data.models.map((row, idx) => {
      const pct = Math.max(0, Math.min(100, row.r2 * 100));
      return `
        <tr class="${idx === 0 ? 'is-best' : ''}" onclick="selectModelFromTable('${row.model}')" title="点击切换至该模型">
          <td>
            <b>${MODEL_SHORT[row.model] || row.label}</b>${idx === 0 ? '<span class="best-pill">最优</span>' : ''}
          </td>
          <td class="num">${row.rmse.toFixed(3)}</td>
          <td class="num">${row.mae.toFixed(3)}</td>
          <td class="num">
            <span class="r2-bar">
              <span class="r2-track"><span class="r2-fill" style="width:${pct.toFixed(0)}%"></span></span>
              ${row.r2.toFixed(3)}
            </span>
          </td>
          <td class="num">${row.forecast_next !== null ? row.forecast_next.toFixed(2) : '--'} ${unit}</td>
        </tr>
      `;
    }).join('');
  } else {
    document.getElementById('cmpBody').innerHTML = `<tr><td colspan="5" class="empty-state">${cmpRes.message}</td></tr>`;
  }
}

async function refreshCorrelationAndAlerts() {
  const corrRes = await apiGet(`/api/v1/correlation?zone_id=${state.zone}&window=300`);
  if (corrRes.code === 0) renderHeatmap(corrRes.data);

  const alertRes = await apiGet(`/api/v1/alerts?zone_id=${state.zone}&limit=25`);
  state.alerts = alertRes.code === 0 ? alertRes.data : [];
  if (state.activeTab === 'alerts') renderFeed();
}

async function refreshAll() {
  await Promise.all([refreshSummary(), refreshPredict(), refreshCorrelationAndAlerts()]);
}

async function seedDemo() {
  const res = await fetch('/api/v1/monitor/seed-demo?limit=240', { method: 'POST' });
  const json = await res.json();
  if (json.code === 0) await refreshAll();
}

async function clearDb() {
  await fetch('/api/v1/monitor/clear-db', { method: 'POST' });
  await refreshAll();
}

function toggleAuto() {
  if (timer) { clearInterval(timer); timer = null; }
  if (document.getElementById('chkAuto').checked) {
    timer = setInterval(refreshAll, 4000);
  }
}

refreshAll();
toggleAuto();
</script>
</body>
</html>
"""


def render_monitor_html() -> str:
    return MONITOR_HTML

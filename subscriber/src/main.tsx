import { zones, keys, metrics, topics, prefix, matches, type Metric } from './data'
import { useMonitor, type Connection } from './useMonitor'
import { Trend } from './components/Trend'
import { useState } from 'react'
import { createRoot } from 'react-dom/client'
import { BuiBadge, BuiCard, BuiButton, BuiInput, BuiModal } from './beautiful/primitives'
import { GlideMenu } from './beautiful/GlideMenu'
import { SegmentedControl } from './beautiful/SegmentedControl'
import { IconTool, IconPlus, IconClose, IconClock, IconAlertCircle, IconCheckCircle } from './beautiful/icons'
import { CloudSun, Thermometer, Droplets, Gauge } from 'lucide-react'
import './beautiful/beautiful.css'
import './style.css'

const sensorIcons = [Thermometer, Droplets, Gauge]
function Spark({ values }: { values: number[] }) {
  if (values.length < 2) return null
  const min = Math.min(...values)
  const range = Math.max(...values) - min || 1
  const points = values
    .map((v, i) => (i * 90) / (values.length - 1) + ',' + (31 - (28 * (v - min)) / range))
    .join(' ')
  return (
    <svg aria-hidden className="spark" viewBox="0 0 90 36">
      <polygon points={'0,36 ' + points + ' 90,36'} fill="currentColor" opacity=".08" />
      <polyline points={points} fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round" />
    </svg>
  )
}
declare const __MAP__: string
const labels = ['温度', '湿度', '气压', '告警', '节点状态']
const levels: Record<string, string> = {
  normal: '正常',
  info: '提示',
  warning: '预警',
  critical: '严重',
  offline: '离线',
}
function Board({ conn, configure }: { conn: Connection; configure: () => void }) {
  const [filters, setFilters] = useState(topics)
  const [custom, setCustom] = useState('')
  const [index, setIndex] = useState(0)
  const [metric, setMetric] = useState<Metric>('temperature')
  const zone = zones[index]
  const id = zone.zone_id
  const d = useMonitor(conn, filters, id, metric)
  const name = d.nodes[id]?.name || zone.name
  const { prediction, correlation } = d
  const selected = keys.indexOf(metric)
  const latest = filters.some((f) => matches(f, prefix + '/' + id + '/' + metric))
    ? d.readings[metric].at(-1)
    : undefined
  const toggle = (t: string) =>
    setFilters((prev) => (prev.includes(t) ? prev.filter((f) => f !== t) : [...prev, t]))
  const valid =
    custom.trim() &&
    !custom.includes('\0') &&
    custom
      .trim()
      .split('/')
      .every((s, i, a) => s === '+' || (s === '#' && i === a.length - 1) || !/[+#]/.test(s))
  function levelOf(zoneId: string) {
    const node = d.nodes[zoneId]
    return node?.status === 'offline' || (!conn.mock && d.status !== '已连接')
      ? 'offline'
      : node?.alert_level || 'normal'
  }
  return (
    <div className="bui workspace">
      <aside>
        <div className="brand">
          <CloudSun size={27} strokeWidth={1.7} />
          微气候<span>嘉定校区</span>
        </div>
        <div className="stations">
          <h3>监测站点</h3>
          <GlideMenu>
            {zones.map((z, i) => (
              <button key={z.zone_id} data-glide-row aria-pressed={index === i} onClick={() => setIndex(i)}>
                <i className={levelOf(z.zone_id)} />
                {d.nodes[z.zone_id]?.name || z.name}
                <small>{z.zone_id.slice(-1)}</small>
              </button>
            ))}
          </GlideMenu>
        </div>
        <div className="subscriptions">
          <h3>
            主题订阅 <span>{filters.length} 项已选</span>
          </h3>
          <GlideMenu>
            {topics.map((t, i) => (
              <label key={t} data-glide-row className="topic">
                <input type="checkbox" checked={filters.includes(t)} onChange={() => toggle(t)} />
                <span>
                  {labels[i]}
                  <code>{t}</code>
                </span>
              </label>
            ))}
          </GlideMenu>
          {filters
            .filter((t) => !topics.includes(t))
            .map((t) => (
              <button className="custom" key={t} onClick={() => toggle(t)} title="取消订阅">
                {t}
                <IconClose />
              </button>
            ))}
          <form
            className="add"
            onSubmit={(e) => {
              e.preventDefault()
              if (valid && !filters.includes(custom.trim())) {
                toggle(custom.trim())
                setCustom('')
              }
            }}
          >
            <BuiInput
              aria-label="自定义主题"
              value={custom}
              onChange={setCustom}
              placeholder="自定义 Topic"
            />
            <BuiButton
              htmlType="submit"
              aria-label="添加订阅"
              icon={<IconPlus />}
              disabled={!valid || filters.includes(custom.trim())}
            />
          </form>
          {custom && !valid && <p>+ 需独占一层，# 只能位于最后一层</p>}
          {d.error && <p role="alert">{d.error}</p>}
        </div>
        <div className="stats">
          <div>
            接收消息<b>{d.count} 条</b>
          </div>
          <div>
            订阅往返延迟<b>{d.latency ?? '—'} ms</b>
          </div>
          <small>{conn.mock ? '模拟消息每 3 秒更新' : '从订阅请求到 Broker 确认'}</small>
        </div>
      </aside>
      <main>
        <header>
          <div>
            <h1>
              {name} <BuiBadge>{id}</BuiBadge>
            </h1>
            <p>
              <IconClock size={14} />
              {latest ? '采样时间　' + latest.timestamp.replace('T', ' ') : '等待采样'}
            </p>
          </div>
          <div className="actions">
            <BuiBadge tone={conn.mock ? 'brand' : d.status === '已连接' ? 'green' : 'orange'}>
              {conn.mock ? '模拟演示' : 'MQTT ' + d.status}
            </BuiBadge>
            {!conn.mock && (
              <BuiBadge tone={d.apiState === '已连接' ? 'green' : 'orange'}>API {d.apiState}</BuiBadge>
            )}
            <BuiButton icon={<IconTool />} onClick={configure}>
              连接设置
            </BuiButton>
          </div>
        </header>
        <div className="cards">
          {keys.map((m, i) => {
            const Icon = sensorIcons[i]
            const subscribed = filters.some((f) => matches(f, prefix + '/' + id + '/' + m))
            const samples = subscribed ? d.readings[m] : []
            const p = samples.at(-1),
              prev = samples.at(-2)
            const delta = p && prev ? +(p.value - prev.value).toFixed(2) : undefined
            return (
              <button
                key={m}
                className={'card ' + m}
                aria-pressed={metric === m}
                onClick={() => setMetric(m)}
              >
                <BuiCard interactive>
                  <span className="metricLabel">
                    <Icon size={16} strokeWidth={1.7} />
                    {metrics[m].label}
                  </span>
                  <strong>
                    {p?.value.toFixed(2) ?? '—'} <small>{metrics[m].unit}</small>
                  </strong>
                  <small>
                    {!subscribed ? (
                      '未订阅'
                    ) : !p ? (
                      '等待消息'
                    ) : delta === undefined ? (
                      '首次采样'
                    ) : (
                      <>
                        <b>{delta === 0 ? '→ 0' : (delta > 0 ? '↑ ' : '↓ ') + Math.abs(delta)}</b> 较上次
                      </>
                    )}
                  </small>
                  <Spark values={samples.slice(-24).map((p) => p.value)} />
                </BuiCard>
              </button>
            )
          })}
        </div>
        <div className="panels">
          <BuiCard
            className="trend"
            title={labels[selected] + '趋势'}
            extra={
              <SegmentedControl
                size="sm"
                label="趋势指标"
                value={metric}
                options={keys.map((k, i) => ({ value: k, label: labels[i] }))}
                onChange={setMetric}
              />
            }
          >
            <div className="lines">
              <em />
              历史观测
              <em />
              预测<span>{metrics[metric].unit}</span>
            </div>
            {prediction?.history.length ? (
              <Trend key={id + metric} data={prediction} unit={metrics[metric].unit} />
            ) : (
              <div className="chart empty">
                {d.apiState === '请求中'
                  ? '正在加载观测记录'
                  : d.apiState === '不可用'
                    ? '无法连接处理端，请检查 API 地址'
                    : '暂无历史数据'}
              </div>
            )}
            <footer>
              {d.notice || (
                <>
                  {prediction?.metrics && (
                    <>
                      RMSE{' '}
                      <b>
                        {prediction.metrics.rmse.toFixed(2)} {metrics[metric].unit}
                      </b>
                      　 R² <b>{prediction.metrics.r2.toFixed(3)}</b>
                    </>
                  )}
                </>
              )}
              <span>
                {conn.mock ? '移动平均 · ' : ''}预测 {prediction?.forecast.length ?? 0} 步
              </span>
            </footer>
          </BuiCard>
          <BuiCard className="campus" title="监测站分布" extra="嘉定校区">
            <div className="map" style={{ backgroundImage: 'url(' + __MAP__ + ')' }}>
              {zones.map((z, i) => {
                const node = d.nodes[z.zone_id]
                const level = levelOf(z.zone_id)
                return (
                  <button
                    key={z.zone_id}
                    aria-pressed={i === index}
                    title={z.name + ' · ' + levels[level]}
                    style={{ left: (node?.x ?? z.x) / 8 + '%', top: (node?.y ?? z.y) / 5 + '%' }}
                    onClick={() => setIndex(i)}
                  >
                    <i className={level} />
                    {['安楼北侧', '生态温室', '博楼屋顶'][i]}
                  </button>
                )
              })}
            </div>
            <div className="legend">
              {Object.entries(levels).map(([k, v]) => (
                <span key={k}>
                  <i className={k} />
                  {v}
                </span>
              ))}
            </div>
          </BuiCard>
          <BuiCard title="告警记录" extra={d.alerts.length + ' 条'}>
            <div className="feed">
              {d.alerts.length ? (
                d.alerts.map((a, i) => (
                  <div key={i}>
                    <i className={a.level} />
                    <div>
                      {a.message}
                      <small>{a.timestamp.replace('T', ' ')}</small>
                    </div>
                  </div>
                ))
              ) : (
                <div className="empty">
                  <IconCheckCircle size={24} />
                  本站暂无告警记录
                </div>
              )}
            </div>
          </BuiCard>
          <BuiCard title="相关性热力图" extra={(correlation?.sample_count ?? 0) + ' 组样本'}>
            {correlation && correlation.sample_count >= 3 ? (
              <div className="matrix">
                <span />
                {labels.slice(0, 3).map((l) => (
                  <span key={l}>{l}</span>
                ))}
                {keys.map((m, i) => (
                  <div key={m}>
                    <span>{labels[i]}</span>
                    {keys.map((k) => {
                      const v = correlation.matrix[m][k]
                      return (
                        <b
                          key={k}
                          style={{
                            background:
                              'color-mix(in srgb, var(' +
                              (v >= 0 ? '--b-brand-ink' : '--b-orange') +
                              ') ' +
                              Math.round(Math.abs(v) * 100) +
                              '%, var(--b-surface))',
                            color: Math.abs(v) > 0.6 ? 'var(--b-surface)' : undefined,
                          }}
                        >
                          {v?.toFixed(2) ?? '—'}
                        </b>
                      )
                    })}
                  </div>
                ))}
              </div>
            ) : (
              <div className="empty">等待三项指标的对齐数据</div>
            )}
            <footer>
              {correlation?.insights?.[0]?.includes('TODO')
                ? '处理端返回占位矩阵'
                : '皮尔逊系数　−1 负相关　至　+1 正相关'}
            </footer>
          </BuiCard>
        </div>
      </main>
      {d.toast && (
        <button role="alert" className="toast" onClick={() => d.setToast(undefined)}>
          <IconAlertCircle />
          {d.toast.zone_id}　{d.toast.message}
          <IconClose />
        </button>
      )}
    </div>
  )
}

function App() {
  const [conn, setConn] = useState<Connection>({
    mock: true,
    ws: 'ws://127.0.0.1:9001',
    api: 'http://127.0.0.1:8000',
  })
  const [draft, setDraft] = useState(conn)
  const [open, setOpen] = useState(false)
  const [error, setError] = useState('')
  const [revision, setRevision] = useState(0)
  function save() {
    const ws = draft.ws.trim(),
      api = draft.api.trim()
    try {
      if (
        !draft.mock &&
        (!['ws:', 'wss:'].includes(new URL(ws).protocol) ||
          !['http:', 'https:'].includes(new URL(api).protocol))
      )
        throw Error()
    } catch {
      setError('请使用完整的 ws(s):// 和 http(s):// 地址')
      return
    }
    setConn({ ...draft, ws, api })
    setRevision((v) => v + 1)
    setOpen(false)
  }
  return (
    <>
      <Board
        key={revision}
        conn={conn}
        configure={() => {
          setDraft(conn)
          setOpen(true)
          setError('')
        }}
      />
      <BuiModal
        open={open}
        title="连接设置"
        width={430}
        onClose={() => setOpen(false)}
        footer={
          <>
            <BuiButton onClick={() => setOpen(false)}>取消</BuiButton>
            <BuiButton className="save" variant="primary" onClick={save}>
              应用设置
            </BuiButton>
          </>
        }
      >
        <form
          className="settings"
          onSubmit={(e) => {
            e.preventDefault()
            save()
          }}
        >
          <label>
            <input
              type="checkbox"
              checked={draft.mock}
              onChange={(e) => setDraft({ ...draft, mock: e.target.checked })}
            />
            模拟演示模式
          </label>
          <label>
            Broker WebSocket
            <BuiInput id="ws" value={draft.ws} onChange={(ws) => setDraft({ ...draft, ws })} />
          </label>
          <label>
            Processor API
            <BuiInput id="api" value={draft.api} onChange={(api) => setDraft({ ...draft, api })} />
          </label>
          <span className="bui-muted">关闭模拟模式后连接上述服务。应用设置将重置订阅和消息计数。</span>
          {error && <span role="alert">{error}</span>}
        </form>
      </BuiModal>
    </>
  )
}
createRoot(document.getElementById('root')!).render(<App />)

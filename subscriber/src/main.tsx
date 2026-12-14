import { Button } from '@/components/ui/notchset/button'
import { Badge } from '@/components/ui/notchset/badge'
import { Checkbox } from '@/components/ui/notchset/checkbox'
import { Input } from '@/components/ui/notchset/input'
import {
  Dialog,
  DialogHeader,
  DialogContent,
  DialogTitle,
  DialogDescription,
} from '@/components/ui/notchset/dialog'
import { MetricCard, MetricSparkline } from '@/components/ui/notchset/metric-card'
import './theme.css'
import { useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  CloudSun,
  Settings2,
  MapPin,
  Radio,
  ChartSpline,
  Grid2X2,
  Bell,
  Plus,
  X,
  TriangleAlert,
} from 'lucide-react'
import { zones, keys, metrics, topics, prefix, matches, type Metric } from './data'
import { useMonitor, type Connection } from './useMonitor'
import { Trend } from './components/Trend'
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
  return (
    <>
      <header>
        <div className="bar">
          <div className="brand">
            <span>
              <CloudSun size={25} />
            </span>
            <h1>微气候监测与预测</h1>
            <small>嘉定校区</small>
          </div>
          <div className="actions">
            <Badge tone={conn.mock ? 'review' : d.status === '已连接' ? 'ready' : 'attention'}>
              {conn.mock ? '模拟演示' : 'MQTT ' + d.status}
            </Badge>
            {!conn.mock && <small>API {d.apiState}</small>}
            <Button variant="outline" onClick={configure}>
              <Settings2 size={16} />
              连接设置
            </Button>
          </div>
        </div>
      </header>
      <main>
        <aside>
          <section>
            <h2>
              <MapPin />
              监测站分布<small>3 个站点</small>
            </h2>
            <div className="map" style={{ backgroundImage: 'url(' + __MAP__ + ')' }}>
              {zones.map((z, i) => {
                const node = d.nodes[z.zone_id]
                const level =
                  node?.status === 'offline' || (!conn.mock && d.status !== '已连接')
                    ? 'offline'
                    : node?.alert_level || 'normal'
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
          </section>
          <section>
            <h2>
              <Radio />
              主题订阅<small>{filters.length} 项已选</small>
            </h2>
            <div className="stats">
              <div>
                接收消息
                <b>
                  {d.count} <small>条</small>
                </b>
              </div>
              <div>
                订阅往返延迟
                <b>
                  {d.latency ?? '—'} <small>ms</small>
                </b>
              </div>
            </div>
            {d.error && <p>{d.error}</p>}
            {topics.map((t, i) => (
              <label className="topic" key={t}>
                <Checkbox checked={filters.includes(t)} onCheckedChange={() => toggle(t)} />
                {labels[i]}
                <code>{t}</code>
              </label>
            ))}
            {filters
              .filter((t) => !topics.includes(t))
              .map((t) => (
                <button className="custom" onClick={() => toggle(t)} key={t} title="取消订阅">
                  {t}
                  <X size={14} />
                </button>
              ))}
            <label className="caption" htmlFor="custom">
              自定义主题
            </label>
            <form
              className="add"
              onSubmit={(e) => {
                e.preventDefault()
                const t = custom.trim()
                if (valid && !filters.includes(t)) {
                  toggle(t)
                  setCustom('')
                }
              }}
            >
              <Input
                id="custom"
                aria-invalid={!!custom && !valid}
                placeholder="输入自定义 Topic"
                value={custom}
                onChange={(e) => setCustom(e.target.value)}
              />
              <Button
                type="submit"
                disabled={!valid || filters.includes(custom.trim())}
                aria-label="添加订阅"
              >
                <Plus size={18} />
              </Button>
            </form>
            {custom && !valid && <small>+ 需独占一层，# 只能放在最后一层</small>}
            <footer>
              {conn.mock ? '模拟消息每 3 秒更新，未连接 Broker' : '延迟为最近一次订阅到确认的耗时'}
            </footer>
          </section>
        </aside>
        <article>
          <div className="heading">
            <h2>{name}</h2>
            <code>{id}</code>
            <small>{latest ? '采样 ' + latest.timestamp.replace('T', ' ') : '暂无采样'}</small>
          </div>
          <div className="cards">
            {keys.map((m) => {
              const subscribed = filters.some((f) => matches(f, prefix + '/' + id + '/' + m))
              const samples = subscribed ? d.readings[m] : []
              const p = samples.at(-1),
                prev = samples.at(-2)
              const delta = p && prev ? +(p.value - prev.value).toFixed(2) : undefined
              return (
                <button className="card" key={m} aria-pressed={metric === m} onClick={() => setMetric(m)}>
                  <MetricCard
                    className="h-full"
                    label={metrics[m].label + ' / ' + metrics[m].unit}
                    value={p?.value ?? 0}
                    format={(v) => (p ? v.toFixed(2) : '—')}
                    sub={
                      !subscribed
                        ? '未订阅'
                        : !p
                          ? '等待消息'
                          : delta === undefined
                            ? '首次采样'
                            : (delta === 0 ? '→ 0' : (delta > 0 ? '↑ ' : '↓ ') + Math.abs(delta)) + ' 较上次'
                    }
                  />
                  {samples.length > 1 && (
                    <MetricSparkline className="spark" series={samples.slice(-16).map((p) => p.value)} />
                  )}
                </button>
              )
            })}
          </div>
          <section className="trend">
            <h2>
              <ChartSpline />
              {labels[selected]}趋势 <small>{metrics[metric].unit}</small>
              <span className="lines">
                <em />
                历史观测
                <em />
                预测
              </span>
            </h2>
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
          </section>
          <div className="bottom">
            <section>
              <h2>
                <Grid2X2 />
                相关性热力图<small>{correlation?.sample_count ?? 0} 组样本</small>
              </h2>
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
                                (v >= 0 ? '--foreground' : '--notchset-signal') +
                                ') ' +
                                Math.round(Math.abs(v) * 100) +
                                '%, var(--background))',
                              color: Math.abs(v) > 0.6 ? 'var(--background)' : undefined,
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
            </section>
            <section>
              <h2>
                <Bell />
                告警记录<small>{d.alerts.length} 条</small>
              </h2>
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
                  <div className="empty">本站暂无告警记录</div>
                )}
              </div>
            </section>
          </div>
        </article>
      </main>
      {d.toast && (
        <button role="alert" className="toast" onClick={() => d.setToast(undefined)}>
          <TriangleAlert size={18} />
          {d.toast.zone_id}　{d.toast.message}
          <X size={16} />
        </button>
      )}
    </>
  )
}
function App() {
  const [open, setOpen] = useState(false)
  const [conn, setConn] = useState<Connection>({
    mock: true,
    ws: 'ws://127.0.0.1:9001',
    api: 'http://127.0.0.1:8000',
  })
  const [revision, setRevision] = useState(0)
  return (
    <>
      <Board key={revision} conn={conn} configure={() => setOpen(true)} />
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <form
            className="settings"
            key={revision}
            onSubmit={(e) => {
              e.preventDefault()
              const data = new FormData(e.currentTarget)
              const mock = data.has('mock')
              const ws = String(data.get('ws')).trim(),
                api = String(data.get('api')).trim()
              try {
                if (
                  !mock &&
                  (!['ws:', 'wss:'].includes(new URL(ws).protocol) ||
                    !['http:', 'https:'].includes(new URL(api).protocol))
                )
                  throw Error()
              } catch {
                return alert('请使用完整的 ws(s):// 和 http(s):// 地址')
              }
              setConn({ mock, ws, api })
              setRevision((r) => r + 1)
              setOpen(false)
            }}
          >
            <DialogHeader>
              <DialogTitle>连接设置</DialogTitle>
            </DialogHeader>
            <DialogDescription className="mt-4">
              关闭模拟模式后连接下方服务。应用设置将重置订阅和消息计数。
            </DialogDescription>
            <label>
              <Checkbox name="mock" defaultChecked={conn.mock} />
              模拟演示模式
            </label>
            <label>
              Broker WebSocket
              <Input name="ws" defaultValue={conn.ws} />
            </label>
            <label>
              Processor API
              <Input name="api" defaultValue={conn.api} />
            </label>
            <Button type="submit" className="save w-full">
              应用设置
            </Button>
          </form>
        </DialogContent>
      </Dialog>
    </>
  )
}
document.documentElement.classList.toggle('dark', window.matchMedia('(prefers-color-scheme: dark)').matches)
createRoot(document.getElementById('root')!).render(<App />)

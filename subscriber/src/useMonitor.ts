import { useEffect, useRef, useState } from 'react'
import mqtt, { type MqttClient } from 'mqtt'
import {
  demoSeries,
  demoCorrelation,
  demoPrediction,
  emptySeries,
  keys,
  matches,
  parsePoints,
  prefix,
  zones,
  type Series,
  type Alert,
  type Metric,
  type Prediction,
  type Correlation,
} from './data'

export type Connection = { mock: boolean; ws: string; api: string }
type NodeInfo = { status?: string; alert_level?: string; name?: string; x?: number; y?: number }
function combine(newer: Alert[], older: Alert[]) {
  const seen = new Set<string>()
  return [...newer, ...older]
    .filter((a) => {
      const id = [a.zone_id, a.timestamp, a.message].join('|')
      if (seen.has(id)) return false
      seen.add(id)
      return true
    })
    .slice(0, 100)
}

export function useMonitor(conn: Connection, filters: string[], zone: string, metric: Metric) {
  const [status, setStatus] = useState(conn.mock ? '模拟运行' : '连接中')
  const [latency, setLatency] = useState<number>()
  const [count, setCount] = useState(0)
  const [error, setError] = useState('')
  const [nodes, setNodes] = useState<Record<string, NodeInfo>>({})
  const [readings, setReadings] = useState<Record<string, Series>>({})
  const [alerts, setAlerts] = useState<Alert[]>([])
  const [toast, setToast] = useState<Alert>()
  const [prediction, setPrediction] = useState<Prediction>()
  const [correlation, setCorrelation] = useState<Correlation>()
  const [apiState, setApiState] = useState('请求中')
  const [notice, setNotice] = useState('')
  const [tick, setTick] = useState(0)
  const client = useRef<MqttClient | null>(null)
  const active = useRef<string[]>([])
  const wanted = useRef(filters)
  const accepts = (topic: string) => wanted.current.some((f) => matches(f, topic))
  function sync() {
    const c = client.current
    if (!c?.connected) return
    const remove = active.current.filter((f) => !wanted.current.includes(f))
    const add = wanted.current.filter((f) => !active.current.includes(f))
    if (remove.length) c.unsubscribe(remove)
    active.current = wanted.current
    if (!add.length) return
    const start = performance.now()
    c.subscribe(add, { qos: 1 }, (err, granted) => {
      if (client.current !== c) return
      setLatency(Math.round(performance.now() - start))
      setError(err || granted?.some((g) => Number(g.qos) === 128) ? '订阅失败，请检查主题或权限' : '')
    })
  }
  useEffect(() => {
    wanted.current = filters
    sync()
  }, [filters])
  useEffect(() => {
    if (!toast) return
    const timer = setTimeout(() => setToast(undefined), 3800)
    return () => clearTimeout(timer)
  }, [toast])
  function push(a: Alert) {
    setAlerts((prev) => combine([a], prev))
    setToast(a)
    setNodes((prev) => ({ ...prev, [a.zone_id]: { ...prev[a.zone_id], alert_level: a.level } }))
  }
  useEffect(() => {
    if (conn.mock) {
      let n = 0
      function step() {
        const batch: Record<string, Series> = {}
        let packets = 0
        zones.forEach(({ zone_id: id }, i) => {
          const series = demoSeries(i, n)
          const base = prefix + '/' + id + '/'
          const data = emptySeries()
          for (const k of keys)
            if (accepts(base + k)) {
              data[k] = series[k]
              packets++
            }
          batch[id] = data
          if (accepts(base + 'meta') && n === 0) {
            setNodes((prev) => ({ ...prev, [id]: { status: 'online' } }))
            packets++
          }
          const p = series.temperature.at(-1)!
          if (accepts(base + 'alert') && p.value >= 22 && n % 4 === 0) {
            const a: Alert = {
              zone_id: id,
              timestamp: p.timestamp,
              message: '高温偏热提示 · 温度 ' + p.value + ' ℃ ≥ 22 ℃',
              level: 'warning',
            }
            if (n === 0) setAlerts([a])
            else push(a)
            if (n === 0) setNodes((prev) => ({ ...prev, [id]: { ...prev[id], alert_level: 'warning' } }))
            packets++
          }
          if (p.value < 22) setNodes((prev) => ({ ...prev, [id]: { ...prev[id], alert_level: 'normal' } }))
        })
        setReadings(batch)
        setCount((v) => v + packets)
        setTick(n++)
      }
      step()
      const timer = setInterval(step, 3000)
      return () => clearInterval(timer)
    }
    const c = mqtt.connect(conn.ws, { reconnectPeriod: 3000, resubscribe: false, connectTimeout: 6000 })
    client.current = c
    c.on('connect', () => {
      setStatus('已连接')
      setError('')
      active.current = []
      sync()
    })
    c.on('close', () => {
      setStatus('重连中')
      setLatency(undefined)
    })
    c.on('error', () => setError('请检查 Broker 地址'))
    c.on('message', (topic, bytes) => {
      if (!accepts(topic)) return
      setCount((v) => v + 1)
      const [root, id, key] = topic.split('/')
      if (root !== prefix || !zones.some((z) => z.zone_id === id)) return
      let payload
      try {
        payload = JSON.parse(bytes.toString())
      } catch {
        return
      }
      if (!payload || typeof payload !== 'object') return
      if (key === 'alert' && typeof payload.message === 'string' && typeof payload.timestamp === 'string') {
        push({ ...payload, zone_id: id })
      } else if (key === 'meta') {
        setNodes((prev) => ({
          ...prev,
          [id]: {
            ...prev[id],
            status: payload.status,
            name: typeof payload.name === 'string' ? payload.name : undefined,
            x: Number.isFinite(payload.x) ? payload.x : undefined,
            y: Number.isFinite(payload.y) ? payload.y : undefined,
          },
        }))
      } else if (keys.includes(key as Metric)) {
        const m = key as Metric
        const points = parsePoints(payload)
        if (!points.length) return
        setReadings((prev) => {
          const data = prev[id] ?? emptySeries()
          return { ...prev, [id]: { ...data, [m]: [...data[m], ...points].slice(-72) } }
        })
      }
    })
    return () => {
      client.current = null
      c.end(true)
    }
  }, [conn])

  useEffect(() => {
    if (conn.mock) {
      const data = demoSeries(
        zones.findIndex((z) => z.zone_id === zone),
        tick,
      )
      setPrediction(demoPrediction(data[metric]))
      setCorrelation(demoCorrelation(data))
      return
    }
    let cancelled = false
    let timer: number
    const controller = new AbortController()
    async function get(path: string) {
      const url = conn.api.replace(/\/$/, '').replace(/\/api\/v1$/, '') + '/api/v1/' + path
      const res = await fetch(url, {
        signal: AbortSignal.any([controller.signal, AbortSignal.timeout(6000)]),
      })
      if (!res.ok) throw Error('HTTP ' + res.status)
      const json = await res.json()
      if (json.code !== 0) throw Error(json.message)
      return json.data
    }
    setPrediction(undefined)
    setCorrelation(undefined)
    setNotice('')
    async function poll() {
      const query = '?zone_id=' + zone + '&metric=' + metric
      const [info, history, pred, corr, logs] = await Promise.allSettled([
        get('zones'),
        get('history' + query + '&limit=72'),
        get('predict' + query + '&window=72&horizon=12'),
        get('correlation?zone_id=' + zone + '&window=72'),
        get('alerts?zone_id=' + zone + '&limit=20'),
      ])
      if (cancelled) return
      setApiState(info.status === 'fulfilled' ? '已连接' : '不可用')
      if (info.status === 'fulfilled')
        setNodes((prev) => {
          const next = { ...prev }
          for (const z of info.value)
            next[z.zone_id] = { ...z, ...prev[z.zone_id], alert_level: z.alert_level }
          return next
        })
      if (logs.status === 'fulfilled')
        setAlerts((prev) => combine(prev, logs.value).sort((a, b) => b.timestamp.localeCompare(a.timestamp)))
      if (pred.status === 'fulfilled') {
        setPrediction(pred.value)
        setNotice(pred.value.metrics?.rmse === 0 && pred.value.metrics?.r2 === 0 ? '处理端返回占位指标' : '')
      } else {
        setPrediction(
          history.status === 'fulfilled' ? { history: history.value.series, forecast: [] } : undefined,
        )
        setNotice(
          history.status === 'fulfilled' && history.value.series.length < 12
            ? '至少需要 12 条记录才能预测'
            : '预测暂不可用',
        )
      }
      setCorrelation(corr.status === 'fulfilled' ? corr.value : undefined)
      timer = window.setTimeout(poll, 5000)
    }
    poll()
    return () => {
      cancelled = true
      controller.abort()
      clearTimeout(timer)
    }
  }, [conn, zone, metric, tick])
  return {
    status,
    count,
    latency,
    error,
    nodes,
    readings: readings[zone] ?? emptySeries(),
    alerts: alerts.filter((a) => a.zone_id === zone),
    toast,
    setToast,
    prediction,
    correlation,
    apiState,
    notice,
  }
}

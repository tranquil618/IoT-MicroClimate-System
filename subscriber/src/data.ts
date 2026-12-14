import config from '../../shared/zones.json'
export const { zones, metrics } = config
export type Metric = keyof typeof metrics
export const keys = Object.keys(metrics) as Metric[]
export const prefix = config.topic_prefix
export const topics = [...keys, 'alert', 'meta'].map((m) => prefix + '/+/' + m)
export type Point = { timestamp: string; value: number }
export type Series = Record<Metric, Point[]>
export type Alert = {
  zone_id: string
  timestamp: string
  message: string
  level: 'info' | 'warning' | 'critical'
}
export type Prediction = { history: Point[]; forecast: Point[]; metrics?: { rmse: number; r2: number } }
export type Correlation = {
  insights?: string[]
  sample_count: number
  matrix: Record<Metric, Record<Metric, number>>
}
export function matches(filter: string, topic: string) {
  const parts = topic.split('/')
  const pattern = filter.split('/')
  return (
    pattern.every((part, i) => part === '#' || (i < parts.length && (part === '+' || part === parts[i]))) &&
    (pattern.at(-1) === '#' || pattern.length === parts.length)
  )
}
export function parsePoints(payload: object) {
  return Object.entries(payload)
    .flatMap(([timestamp, v]) => {
      if (
        !Number.isFinite(Date.parse(timestamp)) ||
        !(typeof v === 'number' || (typeof v === 'string' && v.trim())) ||
        !Number.isFinite(Number(v))
      )
        return []
      return [{ timestamp, value: Number(v) }]
    })
    .sort((a, b) => a.timestamp.localeCompare(b.timestamp))
}
export function emptySeries(): Series {
  return { temperature: [], humidity: [], pressure: [] }
}
export function demoSeries(index: number, tick: number) {
  const series = emptySeries()
  for (let i = tick - 71; i <= tick; i++) {
    const timestamp = new Date(Date.UTC(2026, 11, 14, 14, 0) + i * 1200000).toISOString().slice(0, 19)
    const wave = Math.sin((i * Math.PI) / 36 + 1.1 + index * 0.55)
    const values = {
      temperature: 15 + 5 * wave + Math.cos(i * 0.6) * 0.55,
      humidity: 71 - 10 * wave + 4 * Math.sin(i * 0.32),
      pressure: 1009 + 2 * Math.sin(i * 0.21 + index) + 0.6 * wave,
    }
    for (const m of keys)
      series[m].push({ timestamp, value: +(values[m] + zones[index].offsets[m]).toFixed(2) })
  }
  return series
}
// 用前一小时的均值作一步预测，递推 12 次。误差按历史滚动预测计算。
export function demoPrediction(history: Point[]): Prediction {
  const mean = (a: number[]) => a.reduce((s, v) => s + v, 0) / a.length
  const values = history.map((p) => p.value)
  const actual = values.slice(3)
  const avg = mean(actual)
  const mse = mean(actual.map((v, i) => (v - mean(values.slice(i, i + 3))) ** 2))
  const variance = mean(actual.map((v) => (v - avg) ** 2))
  const last = Date.parse(history.at(-1)!.timestamp + 'Z')
  const forecast = Array.from({ length: 12 }, (_, i) => {
    const value = mean(values.slice(-3))
    values.push(value)
    return {
      timestamp: new Date(last + (i + 1) * 1200000).toISOString().slice(0, 19),
      value: +value.toFixed(2),
    }
  })
  return { history, forecast, metrics: { rmse: Math.sqrt(mse), r2: 1 - mse / variance } }
}
export function demoCorrelation(s: Series): Correlation {
  const normalized = keys.map((m) => {
    const mean = s[m].reduce((sum, p) => sum + p.value, 0) / s[m].length
    const centered = s[m].map((p) => p.value - mean)
    const norm = Math.hypot(...centered)
    return centered.map((v) => v / norm)
  })
  const matrix = Object.fromEntries(
    keys.map((m, i) => [
      m,
      Object.fromEntries(
        keys.map((k, j) => [k, normalized[i].reduce((sum, v, n) => sum + v * normalized[j][n], 0)]),
      ),
    ]),
  ) as Correlation['matrix']
  return { sample_count: s.temperature.length, matrix }
}

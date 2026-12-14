import { useEffect, useRef } from 'react'
import * as echarts from 'echarts/core'
import { LineChart } from 'echarts/charts'
import { GridComponent, TooltipComponent, DataZoomComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import type { Prediction, Point } from '../data'

echarts.use([LineChart, GridComponent, TooltipComponent, DataZoomComponent, CanvasRenderer])
const pair = (p: Point) => [Date.parse(p.timestamp), p.value]
export function Trend({ data, unit }: { data: Prediction; unit: string }) {
  const host = useRef<HTMLDivElement>(null)
  const chart = useRef<echarts.ECharts | null>(null)
  useEffect(() => {
    const el = host.current!
    const css = getComputedStyle(el)
    const muted = css.getPropertyValue('--muted-foreground').trim()
    const border = css.getPropertyValue('--border').trim()
    const c = (chart.current = echarts.init(el))
    const observer = new ResizeObserver(() => c.resize())
    observer.observe(el)
    c.setOption({
      animation: false,
      grid: { left: 48, right: 22, top: 16, bottom: 60 },
      tooltip: { trigger: 'axis', confine: true },
      xAxis: {
        type: 'time',
        axisLabel: { color: muted, formatter: '{HH}:{mm}', hideOverlap: true },
        axisLine: { show: false },
        axisTick: { show: false },
      },
      yAxis: {
        type: 'value',
        scale: true,
        splitNumber: 4,
        axisLabel: { color: muted },
        splitLine: { lineStyle: { color: border, type: 'dashed' } },
      },
      dataZoom: [
        { type: 'inside' },
        {
          type: 'slider',
          height: 17,
          bottom: 4,
          borderColor: 'transparent',
          backgroundColor: border,
          fillerColor: muted + '22',
          brushSelect: false,
          showDetail: false,
        },
      ],
    })
    return () => {
      observer.disconnect()
      c.dispose()
    }
  }, [])
  useEffect(() => {
    const css = getComputedStyle(host.current!)
    const color = css.getPropertyValue('--foreground').trim()
    const signal = css.getPropertyValue('--notchset-signal').trim()
    const last = data.history.at(-1)
    chart.current?.setOption({
      tooltip: { valueFormatter: (v: number) => v + ' ' + unit },
      series: [
        {
          name: '历史观测',
          type: 'line',
          data: data.history.map(pair),
          showSymbol: data.history.length === 1,
          color,
          lineStyle: { width: 2.5 },
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: color + '38' },
              { offset: 1, color: color + '01' },
            ]),
          },
        },
        {
          name: '预测',
          type: 'line',
          data: last && data.forecast.length ? [last, ...data.forecast].map(pair) : [],
          showSymbol: false,
          color: signal,
          lineStyle: { type: 'dashed', width: 2.5 },
        },
      ],
    })
  }, [data, unit])
  return <div ref={host} className="chart" aria-label="历史观测与预测，可拖动底部滑块缩放" />
}

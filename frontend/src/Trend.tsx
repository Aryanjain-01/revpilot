import { useEffect, useRef, useState } from 'react'
import type { KeyboardEvent, PointerEvent } from 'react'
import { money as precise } from './useFinancialHome'
import './trend.css'

type Month = { month: string; revenue: number; profit: number; orders: number }
type TrendProps = { monthly: Month[] }
type Period = 'Monthly' | 'Quarterly'
type Point = { key: string; label: string; description: string; revenue: number; profit: number }

const compact = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', notation: 'compact', maximumFractionDigits: 1 })
const monthName = new Intl.DateTimeFormat('en-US', { month: 'short', timeZone: 'UTC' })
const fullMonth = new Intl.DateTimeFormat('en-US', { month: 'long', year: 'numeric', timeZone: 'UTC' })
const height = 185
const left = 65
const right = 13
const top = 10
const bottom = height - 25

function groupByPeriod(monthly: Month[], period: Period) {
  const points = new Map<string, Point>()
  for (const month of monthly) {
    const date = new Date(month.month + '-01T00:00:00Z')
    const quarter = 'Q' + (Math.floor(((date.getUTCMonth() + 9) % 12) / 3) + 1)
    const quarterly = period === 'Quarterly'
    const fiscalYear = date.getUTCFullYear() - Number(date.getUTCMonth() < 3)
    const key = quarterly ? fiscalYear + '-' + quarter : month.month
    const point = points.get(key) ?? {
      key,
      label: quarterly ? quarter : monthName.format(date),
      description: quarterly ? quarter + ' FY ' + fiscalYear + '–' + String(fiscalYear + 1).slice(-2) : fullMonth.format(date),
      revenue: 0,
      profit: 0,
    }
    point.revenue += month.revenue
    point.profit += month.profit
    points.set(key, point)
  }
  return [...points.values()].sort((a, b) => a.key.localeCompare(b.key))
}

function tickSpacing(value: number) {
  const magnitude = 10 ** Math.floor(Math.log10(value || 1))
  return magnitude * ([1, 2, 2.5, 5, 10].find(n => n * magnitude >= value) ?? 10)
}

function chartLine(coords: number[][]) {
  if (!coords.length) return ''
  let path = 'M ' + coords[0].join(' ')
  for (let i = 1; i < coords.length; i++) {
    const [x0, y0] = coords[i - 1]
    const [x1, y1] = coords[i]
    const offset = (x1 - x0) * 0.34
    path += ' C ' + [x0 + offset, y0, x1 - offset, y1, x1, y1].join(' ')
  }
  return path
}

export default function Trend({ monthly }: TrendProps) {
  const [period, setPeriod] = useState<Period>('Monthly')
  const [selected, setSelected] = useState<number | null>(null)
  const [width, setWidth] = useState(640)
  const wrapper = useRef<HTMLDivElement>(null)
  const points = groupByPeriod(monthly, period)

  useEffect(() => {
    const element = wrapper.current
    if (!element) return
    const observer = new ResizeObserver(([entry]) => setWidth(Math.max(100, entry.contentRect.width)))
    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  const values = points.flatMap(point => [point.profit, point.revenue])
  const min = Math.min(0, ...values)
  const max = Math.max(0, ...values)
  const step = tickSpacing((max - min || 4) / 4)
  const low = Math.floor(min / step) * step
  const high = Math.max(low + step, Math.ceil(max / step) * step)
  const ticks = Array.from({ length: Math.round((high - low) / step) + 1 }, (_, i) => high - i * step)
  const plotWidth = width - left - right
  const x = (i: number) => left + (points.length < 2 ? 0.5 : i / (points.length - 1)) * plotWidth
  const y = (v: number) => bottom - ((v - low) / (high - low)) * (bottom - top)
  const line = (metric: 'revenue' | 'profit') => chartLine(points.map((p, i) => [x(i), y(p[metric])]))
  const revenue = line('revenue')
  const profit = line('profit')
  const active = selected !== null && selected < points.length ? selected : null
  const sample = active === null ? null : points[active]
  const skip = Math.max(1, Math.ceil(points.length / Math.max(2, Math.floor(plotWidth / 32))))

  function pointAtPointer(event: PointerEvent<HTMLDivElement>) {
    const offset = event.clientX - event.currentTarget.getBoundingClientRect().left
    setSelected(Math.max(0, Math.min(points.length - 1, Math.round((offset - left) / plotWidth * (points.length - 1)))))
  }

  function navigate(event: KeyboardEvent<HTMLDivElement>) {
    const current = active ?? 0
    const positions: Record<string, number> = { ArrowLeft: current - 1, ArrowRight: current + 1, Home: 0, End: points.length - 1 }
    if (event.key === 'Escape') setSelected(null)
    if (event.key in positions) {
      event.preventDefault()
      setSelected(Math.max(0, Math.min(points.length - 1, positions[event.key])))
    }
  }

  return (
    <section id="performance" className="trend-panel" aria-labelledby="trend-title">
      <div className="trend-heading">
        <div>
          <h2 id="trend-title">Performance trend</h2>
          <p>{period} revenue and gross profit before returns</p>
        </div>
        <div className="trend-switch" role="group" aria-label="Chart interval">
          {(['Monthly', 'Quarterly'] as const).map(option =>
            <button key={option} type="button" aria-pressed={period === option} onClick={() => { setPeriod(option); setSelected(null) }}>{option}</button>
          )}
        </div>
      </div>
      <div className="trend-key"><span>Revenue</span><span>Gross profit</span></div>
      <div className="trend-viewport" ref={wrapper} role={points.length ? 'slider' : undefined} tabIndex={points.length ? 0 : undefined}
        aria-label="Explore revenue and gross profit before returns by period" aria-valuemin={1} aria-valuemax={points.length || 1} aria-valuenow={(active ?? 0) + 1}
        aria-valuetext={sample ? sample.description + ', revenue ' + precise.format(sample.revenue) + ', profit ' + precise.format(sample.profit) : undefined}
        onKeyDown={navigate} onFocus={() => setSelected(0)} onBlur={() => setSelected(null)}
        onPointerMove={pointAtPointer} onPointerDown={pointAtPointer} onPointerLeave={() => setSelected(null)}>
        {points.length ? <svg viewBox={`0 0 ${width} ${height}`} width="100%" height={height} aria-hidden="true">
          {ticks.map(t => <g key={t}>
            <line x1={left} x2={width-right} y1={y(t)} y2={y(t)} stroke="var(--border)" strokeDasharray={t === 0 ? undefined : '3 4'} />
            <text x={left - 10} y={y(t)} dominantBaseline="middle" textAnchor="end">{compact.format(t)}</text>
          </g>)}
          <path d={revenue + ' L ' + x(points.length-1) + ' ' + y(0) + ' L ' + x(0) + ' ' + y(0) + ' Z'} fill="var(--surface-muted)" />
          <path d={revenue} fill="none" stroke="var(--primary)" strokeWidth="2.8" strokeLinecap="round" />
          <path d={profit} fill="none" stroke="var(--primary-hover)" strokeWidth="2.2" strokeDasharray="5 5" strokeLinecap="round" />
          {points.length === 1 && <g>
            <circle cx={x(0)} cy={y(points[0].revenue)} r="3" fill="var(--primary)" />
            <circle cx={x(0)} cy={y(points[0].profit)} r="3" fill="var(--primary-hover)" />
          </g>}
          {points.map((point, i) => (i % skip === 0 || i === points.length-1 && (i-1)%skip !== 0) && <text key={point.key} x={x(i)} y={height - 4} textAnchor="middle">{point.label}</text>)}
          {active !== null && sample && <g><line x1={x(active)} x2={x(active)} y1={top} y2={bottom} stroke="var(--text-secondary)" strokeDasharray="3 4"/>
            <circle cx={x(active)} cy={y(sample.revenue)} r="4" stroke="var(--surface)" strokeWidth="2" fill="var(--primary)"/>
            <circle cx={x(active)} cy={y(sample.profit)} r="4" stroke="var(--surface)" strokeWidth="2" fill="var(--primary-hover)"/>
          </g>}
        </svg> : <p className="trend-empty">Monthly figures are unavailable.</p>}
        {active !== null && sample && <div aria-hidden="true" className="trend-tooltip" style={{left: Math.max(0, Math.min(width - 176, x(active) + (x(active) > width / 2 ? -188 : 12)))}}>
          <strong>{sample.description}</strong><span>Revenue<b>{precise.format(sample.revenue)}</b></span><span>Gross profit<b>{precise.format(sample.profit)}</b></span>
        </div>}
      </div>
    </section>
  )
}

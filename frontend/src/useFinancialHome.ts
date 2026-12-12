import { useEffect, useState } from 'react'
import { hosted, workspaceName } from './workspace'

export type Ranking = { label: string; revenue: number }
export type Report = {
  start: string; end: string; net_sales: number | null; gross_profit: number | null
  monthly: { month: string; revenue: number; profit: number; orders: number }[]
  categories: Ranking[]; products: Ranking[]; customers: Ranking[]
  stock: { date: string; products: number; units: number; out_of_stock: number; value: number | null } | null
  activity: { date: string; reference: string; kind: string; quantity: number }[]
}
export const money = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' })
export const displayDate = (date: string) => new Date(date + 'T00:00:00Z').toLocaleDateString('en-IN', {
  day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC',
})

export function useFinancialHome(base: string, workspace: string, year: number, quarter: number, ready: boolean) {
  const [attempt, setAttempt] = useState(0)
  const key = JSON.stringify([base, workspace, year, quarter, attempt])
  const [result, setResult] = useState<{ key: string; data?: Report; empty?: boolean; error?: boolean }>()
  useEffect(() => {
    if (!ready) return
    const abort = new AbortController()
    async function load() {
      if (workspace !== workspaceName) throw Error('Unknown workspace')
      if (hosted) {
        const manifest = await fetch('./dashboard-years.json', { signal: abort.signal })
        if (!manifest.ok) throw Error('Snapshot unavailable')
        const years: number[] = await manifest.json()
        if (!years.includes(year)) return { key, empty: true }
      }
      const url = hosted ? './dashboard-' + year + '-' + quarter + '.json'
        : base + '/dashboard?' + new URLSearchParams({ workspace: 'retail-demo', year: String(year), quarter: String(quarter) })
      const response = await fetch(url, { signal: abort.signal })
      if (!response.ok) throw Error('Report unavailable')
      return { key, data: await response.json() as Report }
    }
    load().then(value => { if (!abort.signal.aborted) setResult(value) })
      .catch(() => { if (!abort.signal.aborted) setResult({ key, error: true }) })
    return () => abort.abort()
  }, [base, workspace, year, quarter, key, ready])
  return { ...(result?.key === key ? result : {}), retry: () => setAttempt(n => n + 1) }
}

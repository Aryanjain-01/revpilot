import { useEffect, useState } from 'react'
import Investigation from './Investigation'
import { hosted } from './workspace'

type Insight = { title: string; finding: string; evidence: string; action: string; priority: string }
type Packet = { period: string; performance: Insight[]; alerts: Insight[]; questions: string[] }
type Props = { apiBase: string; year: number; quarter: number; mode: 'demo' | 'live' | null; empty: boolean }

function Finding({ item }: { item: Insight }) {
  return <article className="briefing-item"><h3>{item.title}</h3><p>{item.finding}</p>
    <p><strong>{item.priority}</strong> · {item.action}</p>
    <details className="iv-source"><summary>Supporting evidence</summary><p>{item.evidence}</p></details></article>
}

export default function HomeIntelligence({ apiBase, year, quarter, mode, empty }: Props) {
  const [data, setData] = useState<Packet>()
  const [failed, setFailed] = useState(false)
  const [attempt, setAttempt] = useState(0)
  const [explain, setExplain] = useState(false)
  const [explanation, setExplanation] = useState<{ answer: string; source: string; evidence: string[] }>()
  const [modelFailed, setModelFailed] = useState(false)
  useEffect(() => {
    if (!explain) return
    const abort = new AbortController()
    fetch(apiBase + '/intelligence/ask?explain=true', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, signal: abort.signal,
      body: JSON.stringify({ workspace: 'retail-demo', year, quarter, question: 'Explain the business briefing' }),
    }).then(r => {
      if (!r.ok) throw Error()
      return r.json()
    }).then(result => { if (!abort.signal.aborted) setExplanation(result) })
      .catch(() => { if (!abort.signal.aborted) { setModelFailed(true); setExplain(false) } })
    return () => abort.abort()
  }, [apiBase, year, quarter, explain])
  useEffect(() => {
    if (empty) return
    const abort = new AbortController()
    const url = hosted ? './intelligence-' + year + '-' + quarter + '.json'
      : apiBase + '/intelligence?' + new URLSearchParams({workspace:'retail-demo', year:String(year), quarter:String(quarter)})
    fetch(url, { signal: abort.signal }).then(r => {
      if (!r.ok) throw Error()
      return r.json() as Promise<Packet>
    }).then(packet => { if (!abort.signal.aborted) setData(packet) }).catch(() => { if (!abort.signal.aborted) setFailed(true) })
    return () => abort.abort()
  }, [apiBase, year, quarter, attempt, empty])
  if (empty) return <section id="investigation"><h2>Business intelligence</h2><p>No records for the selected period.</p></section>
  if (!data) return <section id="investigation" aria-live="polite">{failed ? <>Briefing unavailable. <button onClick={() => { setFailed(false); setAttempt(attempt + 1) }}>Retry</button></> : 'Loading briefing…'}</section>
  return <>
    <div className="finance-grid">
      <section className="finance-panel"><h2>AI business briefing</h2><p>Retail demo · {data.period}</p>
        {mode === 'live' && data.questions.length > 0 && <div>
          {explanation ? <><p>{explanation.source}</p><p>{explanation.answer}</p>
            <details className="iv-source"><summary>Supporting evidence</summary>{explanation.evidence.map((e,i) => <p key={i}>{e}</p>)}</details></>
            : <button className="briefing-explain" disabled={explain} onClick={() => { setModelFailed(false); setExplain(true) }}>{explain ? 'Investigating…' : 'Explain with AI'}</button>}
          {modelFailed && <p role="status">Model unavailable. The record-based briefing is shown below.</p>}
        </div>}
        {data.performance.map(item => <Finding key={item.title} item={item}/>)}
        {!data.performance.length && <p>Insufficient performance records.</p>}
        {data.alerts.length > 0 && <p><strong>Priority risk</strong> · {data.alerts[0].finding}</p>}
      </section>
      <section className="finance-panel"><h2>Attention Centre</h2>
        {data.alerts.map(item => <Finding key={item.evidence} item={item}/>)}
        {!data.alerts.length && <p>No revenue or inventory alerts detected in the available records.</p>}
        <p>Overdue payments unavailable. Invoice balances and due dates are missing.</p>
      </section>
    </div>
    <Investigation apiBase={apiBase} mode={mode} year={year} quarter={quarter} period={data.period} questions={data.questions}/>
  </>
}

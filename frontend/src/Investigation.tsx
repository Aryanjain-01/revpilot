import { hostedAnswer } from './hostedDemo'
import { useEffect, useRef, useState } from 'react'
import ReactMarkdown from 'react-markdown'
import {
  ArrowUp, ArrowUpRight, ChevronDown,
  CircleAlert, FileSpreadsheet, LoaderCircle, RotateCcw,
  Sparkles,
} from 'lucide-react'
import './investigation.css'

type Mode = 'demo' | 'live' | null
type Exchange = {
  question: string
  status: 'loading' | 'done' | 'error'
  answer?: string
  evidence?: string[]
  source?: string
  mode: Mode
}

function sessionId() {
  const generated = globalThis.crypto?.randomUUID?.() ?? 'revpilot-' + Date.now().toString(36) + Math.random().toString(36).slice(2)
  try {
    const key = 'revpilot-thread-id'
    const existing = sessionStorage.getItem(key)
    if (existing) return existing
    sessionStorage.setItem(key, generated)
  } catch {
    // Keep the same in-memory ID when browser storage is unavailable.
  }
  return generated
}

type Props = { apiBase: string; mode: Mode; year: number; quarter: number; period: string; questions: string[] }
export default function Investigation({ apiBase, mode, year, quarter, period, questions }: Props) {
  const [threadId] = useState(sessionId)
  const [draft, setDraft] = useState('')
  const [exchanges, setExchanges] = useState<Exchange[]>([])
  const request = useRef<AbortController | null>(null)
  const log = useRef<HTMLDivElement>(null)
  const busy = exchanges.at(-1)?.status === 'loading'

  useEffect(() => () => request.current?.abort(), [])
  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight
  }, [exchanges])

  async function ask(text: string, retry = false) {
    const question = text.trim()
    if (question.length < 3 || request.current) return
    const controller = new AbortController()
    request.current = controller
    const exchange: Exchange = { question, status: 'loading', mode }
    setExchanges(previous => [...(retry ? previous.slice(0, -1) : previous), exchange])
    if (!retry && text === draft) setDraft('')
    try {
      if (import.meta.env.VITE_HOSTED_DEMO === 'true') {
        const answer = await hostedAnswer(question, controller.signal, period)
        setExchanges(previous => [...previous.slice(0, -1), { ...exchange, status: 'done', answer, evidence: [period + ' · Filtered demo records'] }])
        return
      }
      const response = await fetch(apiBase.replace(/\/$/, '') + '/intelligence/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question, thread_id: threadId, workspace: 'retail-demo', year, quarter, previous_question: exchanges.filter(e => e.status === 'done').at(-1)?.question ?? '', previous_answer: (exchanges.filter(e => e.status === 'done').at(-1)?.answer ?? '').slice(0, 5000) }),
        signal: controller.signal,
      })
      if (!response.ok) throw new Error()
      const result = await response.json()
      if (!result.answer?.trim()) throw new Error()
      setExchanges(previous => [...previous.slice(0, -1), { ...exchange, status: 'done', answer: result.answer, evidence: result.evidence, source: result.source }])
    } catch {
      if (!controller.signal.aborted) {
        setExchanges(previous => [...previous.slice(0, -1), { ...exchange, status: 'error' }])
      }
    } finally {
      request.current = null
    }
  }

  return (
    <section className="iv-panel" id="investigation" aria-labelledby="iv-title">
      <header className="iv-head">
        <span className="iv-emblem"><Sparkles size={19} aria-hidden="true" /></span>
        <div>
          <h2 id="iv-title">Ask LedgerHeart</h2>
          <p>{period} · Read-only investigation</p>
        </div>
      </header>

      {exchanges.length > 0 && <div role="log" aria-label="Investigation conversation" className="iv-transcript" ref={log}>
        {exchanges.map((exchange, index) => (
          <article className="iv-exchange" key={index}>
            <p className="iv-question">{exchange.question}</p>
            {exchange.status === 'loading' ?
              <div className="iv-progress"><LoaderCircle size={15} aria-hidden="true" /> {mode === 'live' ? 'Investigating your question…' : 'Calculating your answer…'}</div>
              : exchange.status === 'error' ?
                <div className="iv-error"><CircleAlert size={16} aria-hidden="true" /><span>The request couldn’t be completed.</span>
                  {index === exchanges.length - 1 && <button type="button" onClick={() => ask(exchange.question, true)}><RotateCcw size={13} aria-hidden="true" /> Retry</button>}
                </div> :
                <div className="iv-answer">
                  <ReactMarkdown>{exchange.answer}</ReactMarkdown>
                  <details className="iv-source"><summary><FileSpreadsheet size={14}/>Supporting evidence <ChevronDown size={13}/></summary>
                    <p>{exchange.source}</p>{exchange.evidence?.map((line,i) => <p key={i}>{line}</p>)}</details>
                </div>}
          </article>
        ))}
      </div>}

      <form className="iv-form" onSubmit={event => { event.preventDefault(); void ask(draft) }}>
        <textarea aria-label="Ask LedgerHeart a question" id="investigation-question" placeholder="Ask about revenue, profit, or inventory…"
          value={draft} maxLength={1000} rows={1} onChange={event => setDraft(event.target.value)}
          onKeyDown={event => {
            if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
              event.preventDefault()
              void ask(draft)
            }
          }} />
        <button type="submit" className="iv-send" aria-label="Send question" title="Send question" disabled={busy || draft.trim().length < 3}>
          <ArrowUp size={18} aria-hidden="true" />
        </button>
      </form>
      <div className="iv-prompts" aria-label="Suggested questions">
        {questions.map(question =>
          <button key={question} type="button" title={question} aria-label={question} disabled={busy} onClick={() => ask(question)}>
            <Sparkles size={13} aria-hidden="true" />{question}<ArrowUpRight size={12} aria-hidden="true" />
          </button>)}
      </div>
    </section>
  )
}

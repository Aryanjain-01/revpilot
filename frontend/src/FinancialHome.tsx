import { useState, type ReactNode } from 'react'
import { ArrowRight, CalendarDays } from 'lucide-react'
import { displayDate, money, type Ranking, type useFinancialHome } from './useFinancialHome'
import Trend from './Trend'
import './financialHome.css'

function Panel({ title, children }: { title: string; children: ReactNode }) {
  return <section className="finance-panel"><h2>{title}</h2>{children}</section>
}
function Ranked({ title, rows }: { title: string; rows: Ranking[] }) {
  return <Panel title={title}>{rows.length ? <ol className="finance-ranking">{rows.map(row =>
    <li key={row.label}><span>{row.label}</span><b>{money.format(row.revenue)}</b></li>)}</ol>
    : <p>No sales in this period.</p>}</Panel>
}
function Metric({ label, value, detail }: { label: string; value?: number | null; detail: string }) {
  return <article className="finance-kpi"><h2>{label}</h2><strong>{value == null ? 'Unavailable' : money.format(value)}</strong><p>{detail}</p></article>
}

type Props = { report: ReturnType<typeof useFinancialHome>; quarter: number; setQuarter: (value: number) => void; workspace: string; year: number }
export default function FinancialHome({ report, quarter, setQuarter, workspace, year }: Props) {
  const [hour] = useState(() => Number(new Intl.DateTimeFormat('en-GB', { hour: '2-digit', hourCycle: 'h23', timeZone: 'Asia/Kolkata' }).format(new Date())))
  const greeting = hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening'
  const d = report.data
  const period = d ? displayDate(d.start) + ' – ' + displayDate(d.end) : ''
  const revenue = d?.monthly.reduce((total, month) => total + month.revenue, 0) ?? 0
  const orders = d?.monthly.reduce((total, month) => total + month.orders, 0) ?? 0
  return <>
    <section id="overview" className="finance-heading">
      <div><span className="period"><CalendarDays size={15}/>{workspace} · Demo data</span>
        <h1>{greeting}, Guest</h1><p>Financial overview · FY {year}–{String(year + 1).slice(-2)}</p></div>
      <div><label>Reporting period<select aria-label="Reporting period" value={quarter} onChange={e => setQuarter(Number(e.target.value))}>
        {['Full financial year','Q1 · Apr–Jun','Q2 · Jul–Sep','Q3 · Oct–Dec','Q4 · Jan–Mar'].map((text,i) => <option key={text} value={i}>{text}</option>)}
      </select></label><a href="#investigation">Ask LedgerHeart <ArrowRight size={14}/></a></div>
    </section>
    {report.error ? <p role="alert" className="error-banner">Couldn’t load the financial report. <button onClick={report.retry}>Try again</button></p>
    : report.empty ? <p role="status">No demo records for this financial year.</p>
    : !d ? <p role="status">Loading financial report…</p>
    : <div className="finance-grid">
      <div className="finance-context"><h2>Financial position</h2><p>{period}</p>{d.monthly.length > 0 && <p>{orders.toLocaleString('en-IN')} orders · Recorded revenue {money.format(revenue)}{revenue > 0 && d.gross_profit != null && ' · Gross margin ' + (100 * d.gross_profit / revenue).toFixed(2) + '%'}</p>}</div>
      {!d.monthly.length && !d.stock && !d.activity.length && <p className="finance-context">No demo records in this period.</p>}
      <Metric label="Net sales" value={d.net_sales} detail="Period · Discounted sales less returns at original selling prices."/>
      <Metric label="Gross profit" value={d.gross_profit} detail="Period · Recorded sales less product cost, before return adjustments."/>
      <Metric label="Cash and bank" detail="Balance · No cash or bank ledger."/>
      <Metric label="Receivables" detail="Balance · Open invoice records unavailable."/>
      <Metric label="Payables" detail="Balance · Open bill records unavailable."/>
      <Metric label="Inventory value" value={d.stock?.value} detail={d.stock ? 'At catalogue cost · Snapshot ' + displayDate(d.stock.date) : 'No stock snapshot in this period.'}/>
      <Trend monthly={d.monthly}/>
      <Panel title="Revenue by category">{d.categories.length ? <ul className="finance-ranking">{d.categories.map((c,i) => <li key={c.label} id={'revenue-category-' + i} tabIndex={-1}><span>{c.label}</span><b>{money.format(c.revenue)}</b></li>)}</ul> : <p>No category sales in this period.</p>}</Panel>
      <Panel title="Cash inflow and outflow"><p>Unavailable for this period. The dataset has no receipts or payment transactions.</p></Panel>
      <Panel title="Receivables and payables ageing"><p>Unavailable as of {displayDate(d.end)}. Ageing requires outstanding invoice and bill amounts with due dates.</p></Panel>
      <Ranked title="Top five products by revenue" rows={d.products}/>
      <Ranked title="Top five customers by revenue" rows={d.customers}/>
      <Panel title="Inventory health">{d.stock ? <><p>Snapshot · {displayDate(d.stock.date)}</p><dl>
        <dt>Products tracked</dt><dd>{d.stock.products}</dd><dt>Units on hand</dt><dd>{d.stock.units.toLocaleString('en-IN')}</dd>
        <dt>Products out of stock</dt><dd>{d.stock.out_of_stock}</dd></dl></> : <p>No stock snapshot in this period.</p>}</Panel>
      <Panel title="Recent business activity">{d.activity.length ? <ul className="finance-ranking">{d.activity.map(a =>
        <li key={a.reference}><span>{a.kind} · {a.reference}<small>{displayDate(a.date)}</small></span><b>{a.quantity} units</b></li>)}</ul> : <p>No recorded sales or returns in this period.</p>}</Panel>
    </div>}
    {!d && <div id="performance" aria-label="Performance trend"/>}
  </>
}

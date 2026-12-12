import { useCallback, useEffect, useRef, useState } from 'react'
import { Activity, Database, X } from 'lucide-react'
import BusinessMasters from './BusinessMasters'
import FinancialHome from './FinancialHome'
import { useFinancialHome } from './useFinancialHome'
import GlobalHeader from './GlobalHeader'
import { useWorkspaceFilters, type WorkspaceFilters } from './workspace'
import Sidebar from './Sidebar'
import { useSidebar } from './useSidebar'
import { isMasterSection, sectionOrder, type SectionId } from './navigation'
import HomeIntelligence from './HomeIntelligence'

const apiBase = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/$/, '')
type Month = { month: string; revenue: number; profit: number; orders: number }
type Overview = {
  mode: 'demo' | 'live'; start_date: string | null; end_date: string | null; revenue: number
  profit: number; margin_pct: number | null; orders: number; monthly: Month[]
  categories: {category: string; revenue: number}[]
}
function dateRange(data: Overview | null) {
  if (!data?.start_date || !data.end_date) return 'Reporting period'
  const format = (s: string, showYear: boolean) => new Date(s + 'T00:00:00').toLocaleDateString('en-US', { month: 'short', year: showYear ? 'numeric' : undefined })
  return format(data.start_date, data.start_date.slice(0,4) !== data.end_date.slice(0,4)) + ' – ' + format(data.end_date, true)
}

type CompanyContext = {
  mastersUrl: string; token: string; filters: WorkspaceFilters; name: string; role: string; years: number[]
  period?: { start: string; end: string; locked: boolean }
  status: string; retry?: () => void; logout: () => void
}
export default function App({ company, onSignIn }: { company?: CompanyContext; onSignIn?: () => void }) {
  const [data, setData] = useState<Overview | null>(null)
  const [failed, setFailed] = useState(false)
  const [attempt, setAttempt] = useState(0)
  const [active, setActive] = useState<SectionId>('overview')
  const [hash, setHash] = useState(window.location.hash.slice(1))
  useEffect(() => {
    const changed = () => setHash(window.location.hash.slice(1))
    window.addEventListener('hashchange', changed)
    return () => window.removeEventListener('hashchange', changed)
  }, [])
  const master = company && isMasterSection(hash) ? hash : null
  const sidebar = useSidebar()
  const { setDrawerOpen } = sidebar
  const guestFilters = useWorkspaceFilters(data?.end_date)
  const filters = company?.filters ?? guestFilters
  const signedIn = !!company
  const [quarter, setQuarter] = useState(0)
  const report = useFinancialHome(apiBase, filters.workspace, filters.year, quarter, !signedIn && (!!data || failed))
  const [loadedAt, setLoadedAt] = useState<Date | null>(null)
  const guide = useRef<HTMLDialogElement>(null)
  const closeMenu = useCallback(() => setDrawerOpen(false), [setDrawerOpen])
  useEffect(() => {
    if (signedIn) return
    const abort = new AbortController()
    fetch(import.meta.env.VITE_HOSTED_DEMO === 'true' ? './overview.json' : apiBase + '/overview', { signal: abort.signal }).then(async r => {
      if (!r.ok) throw new Error('Overview unavailable')
      return await r.json() as Overview
    }).then(d => { if (!abort.signal.aborted) { setData(d); setLoadedAt(new Date()) } })
      .catch(() => { if (!abort.signal.aborted) setFailed(true) })
    return () => abort.abort()
  }, [attempt, signedIn])
  useEffect(() => {
    const update = () => {
      const target = sectionOrder.find(id => '#' + id === window.location.hash)
      const bounds = target && document.getElementById(target)?.getBoundingClientRect()
      if (target && bounds && bounds.top >= -1 && bounds.top < window.innerHeight) {
        setActive(target)
        return
      }
      const current = sectionOrder.filter(id => {
        const rect = document.getElementById(id)?.getBoundingClientRect()
        return rect && rect.top <= window.innerHeight * .42
      }).at(-1)
      if (current) setActive(current)
    }
    window.addEventListener('scroll', update, { passive: true })
    update()
    return () => window.removeEventListener('scroll', update)
  }, [data])
  const navigate = (id: SectionId) => { setActive(id); closeMenu() }
  const showGuide = () => { closeMenu(); guide.current?.showModal() }
  const monthly = data?.monthly || []
  const mix = report.data?.categories ?? []
  const sourceFiles = [
    ['Sales', 'sales.csv', 'Order dates, quantities, revenue, cost and profit.'],
    ['Products', 'products.csv', 'Product names, categories and prices.'],
    ['Inventory', 'inventory.csv', 'Daily stock levels and stockout records.'],
    ['Customers', 'customers.csv', 'Customer segments and regions.'],
    ['Returns', 'returns.csv', 'Returned quantities and reasons.'],
  ]
  return <div className="shell">
    <a href="#overview" className="skip">Skip to overview</a>
    <Sidebar active={master ?? active} onNavigate={navigate} onGuide={showGuide} sidebar={sidebar} filters={filters} onClose={closeMenu}
      profile={company?.role} status={company ? company.status : report.error || failed ? 'Load failed' : report.data || report.empty ? 'Demo data loaded' : 'Loading…'}/>
    <div className="workspace">
      <GlobalHeader authorizedYears={company?.years} profile={company?.role} status={company?.status} onSessionAction={company?.logout ?? onSignIn} active={master ?? active} sidebar={sidebar} filters={filters} months={monthly.map(row => row.month)}
        categories={mix.map(row => row.label)} failed={failed || !!report.error} loadedAt={loadedAt} mode={data?.mode}
        onNavigate={navigate} onGuide={showGuide}/>
      <main>
        {company && master ? <BusinessMasters key={master} section={master} base={company.mastersUrl} token={company.token}/> : company ? <>
          <section id="overview" className="finance-heading"><div><span className="period">{company.name} · {company.role}</span>
            <h1>Financial overview</h1>{company.period ? <p>FY {filters.year}–{String(filters.year + 1).slice(-2)} · {company.period.start} – {company.period.end} · {company.period.locked ? 'Locked' : 'Open'}</p>
              : <p role="status">{company.status} {company.retry && <button onClick={company.retry}>Retry</button>}</p>}</div></section>
          <div className="finance-grid"><section id="performance" className="finance-panel"><h2>Financial position</h2><p>Financial reporting is unavailable for this company.</p></section>
          <section id="investigation" className="finance-panel"><h2>Ask LedgerHeart</h2><p>Company analysis is unavailable until company reporting is connected.</p></section></div>
        </> : <>
        {failed && <p role="alert" className="error-banner">Workspace overview unavailable. <button onClick={() => { setFailed(false); setAttempt(a => a + 1) }}>Retry overview</button></p>}
        <FinancialHome report={report} year={filters.year} workspace={filters.workspace} quarter={quarter} setQuarter={setQuarter}/>
        {(report.data || report.empty) ? <HomeIntelligence key={[filters.workspace, filters.year, quarter].join('-')} apiBase={apiBase} mode={data?.mode ?? null} year={filters.year} quarter={quarter} empty={!!report.empty || !!(report.data && !report.data.stock && !report.data.activity.length && !report.data.monthly.length)}/> : <section id="investigation" role="status">{report.error ? 'Intelligence unavailable while the report is offline.' : 'Waiting for the financial report…'}</section>}
        </>}
      </main>
    </div>
    <dialog ref={guide} className="guide" aria-labelledby="guide-title" onClick={e=>{if(e.target===guide.current) guide.current.close()}}>
      <div className="guide-inner"><div className="guide-heading"><span className="guide-icon"><Database size={21}/></span><button aria-label="Close dataset guide" onClick={()=>guide.current?.close()}><X size={19}/></button></div>
        {company ? <><h2 id="guide-title">Company workspace</h2><p>Use the company and financial year selectors to view your authorized periods and their lock status.</p></> : <><h2 id="guide-title">Dataset guide</h2><p>This workspace uses synthetic retail data. The dashboard covers {dateRange(data)}.</p>
        <dl>{sourceFiles.map(([label,file,desc])=><div key={label}><dt>{label}<code>{file}</code></dt><dd>{desc}</dd></div>)}</dl>
        <div className="guide-note"><Activity size={16}/>Margin is profit divided by revenue. Order counts use unique order IDs.</div></>}
      </div>
    </dialog>
  </div>
}

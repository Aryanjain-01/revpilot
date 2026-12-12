import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { Bell, ChevronRight, CircleUserRound, Database, PanelLeft, Plus, Search, X, type LucideIcon } from 'lucide-react'
import type { useSidebar } from './useSidebar'
import { BrandMark } from './Sidebar'
import { workspaceNavigation, sectionLabel, type SectionId } from './navigation'
import { FinancialYearPicker } from './FinancialYearPicker'
import { WorkspacePicker } from './WorkspacePicker'
import { financialYearStart, hosted, type WorkspaceFilters } from './workspace'
import './header.css'

type Props = {
  authorizedYears?: number[]
  profile?: string
  status?: string
  onSessionAction?: () => void
  active: SectionId
  sidebar: ReturnType<typeof useSidebar>
  filters: WorkspaceFilters
  months: string[]
  categories: string[]
  failed: boolean
  loadedAt: Date | null
  mode?: 'demo' | 'live'
  onNavigate: (id: SectionId) => void
  onGuide: () => void
}

function HeaderDropdown({ label, Icon, children }: { label: string; Icon: LucideIcon; children: ReactNode }) {
  const id = useId()
  return <>
    <button className="header-button" popoverTarget={id} aria-label={label} title={label}><Icon/></button>
    <section id={id} popover="auto" className="header-popover" aria-label={label}>
      <h2>{label}</h2>{children}
    </section>
  </>
}

export default function GlobalHeader({ authorizedYears, profile, status, onSessionAction, active, sidebar, filters, months, categories, failed, loadedAt, mode, onNavigate, onGuide }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [query, setQuery] = useState('')
  function openSearch() {
    if (document.querySelector('dialog[open]')) return
    document.querySelectorAll<HTMLElement>('.header-popover:popover-open').forEach(el => el.hidePopover())
    setQuery('')
    dialog.current?.showModal()
  }
  useEffect(() => {
    const shortcut = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && !e.altKey && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        openSearch()
      }
    }
    window.addEventListener('keydown', shortcut)
    return () => window.removeEventListener('keydown', shortcut)
  }, [])
  const [currentYear] = useState(filters.year)
  const years = authorizedYears ?? [...new Set([currentYear, currentYear - 1, ...months.map(financialYearStart)])].sort((a, b) => b - a)
  const matches = (label: string) => label.toLowerCase().includes(query.trim().toLowerCase())
  const pages = workspaceNavigation(!!profile).flatMap(group => group.entries).filter(entry => entry.kind !== 'planned' && matches(entry.label))
  const records = categories.map((label, index) => ({ label, index })).filter(record => matches(record.label))
  const expanded = sidebar.mobile ? sidebar.drawerOpen : !sidebar.collapsed
  return <header className="global-header">
    <button className="header-button" aria-controls="side-nav" aria-expanded={expanded} aria-label="Toggle sidebar" title="Toggle sidebar"
      onClick={() => sidebar.mobile ? sidebar.setDrawerOpen(!sidebar.drawerOpen) : sidebar.toggleCollapse()}><PanelLeft/></button>
    <nav className="breadcrumbs" aria-label="Breadcrumb"><a href="#overview" aria-label="LedgerHeart home" onClick={() => onNavigate('overview')}><BrandMark/></a>
      <ChevronRight size={13}/><strong aria-current="location">{sectionLabel(active)}</strong>
    </nav>
    <div className="header-filters">
      <WorkspacePicker {...filters}/>
      <FinancialYearPicker year={filters.year} years={years} onChange={filters.setYear}/>
    </div>
    <div className="header-actions">
      <button className="header-button" aria-label="Search workspace" aria-keyshortcuts="Meta+K Control+K" title="Search (⌘K / Ctrl+K)" onClick={openSearch}><Search/></button>
      <HeaderDropdown label="Data source and sync" Icon={Database}>
        <p>{profile ? 'Company database' : hosted ? 'Published demo snapshot' : 'Workspace overview API'}</p>
        <p role="status">{status ?? (failed ? 'Workspace data load failed' : loadedAt ? 'Overview loaded at ' + loadedAt.toLocaleTimeString() : 'Loading overview…')}</p>
        {mode && <p>{mode === 'demo' ? 'Demo mode' : 'Model mode configured'}</p>}
      </HeaderDropdown>
      <HeaderDropdown label="Notifications" Icon={Bell}><p>Notification feed unavailable.</p></HeaderDropdown>
      <HeaderDropdown label="Quick create" Icon={Plus}>
        <button disabled>Create invoice · Unavailable</button>
        <button disabled>Add expense · Unavailable</button>
      </HeaderDropdown>
      <HeaderDropdown label="User profile" Icon={CircleUserRound}><p>{profile ?? 'Guest profile'}</p>{onSessionAction && <button onClick={onSessionAction}>{profile ? 'Sign out' : 'Sign in'}</button>}<button disabled>Account settings · Unavailable</button></HeaderDropdown>
    </div>
    <dialog ref={dialog} className="header-search" aria-labelledby="search-title" onClick={e => { if (e.target === dialog.current) dialog.current.close() }}>
      <div><div className="search-heading"><h2 id="search-title">Search workspace</h2><button className="header-button" aria-label="Close search" onClick={() => dialog.current?.close()}><X/></button></div>
        <input autoFocus aria-label="Search pages and revenue categories" placeholder="Search pages and revenue categories" type="search" value={query} onChange={e => setQuery(e.target.value)}/>
        <ul>{pages.map(entry => <li key={entry.label}>{entry.kind === 'section'
          ? <a href={'#' + entry.id} onClick={() => { dialog.current?.close(); onNavigate(entry.id) }}>{entry.label}</a>
          : <button onClick={() => { dialog.current?.close(); onGuide() }}>{entry.label} · {profile ? 'Company workspace' : 'Dataset guide'}</button>}</li>)}
          {records.map(record => <li key={'category-' + record.index}><a href={'#revenue-category-' + record.index} onClick={() => dialog.current?.close()}>{record.label} · Revenue mix</a></li>)}</ul>
        {!pages.length && !records.length && <p role="status">No matches.</p>}
      </div>
    </dialog>
  </header>
}

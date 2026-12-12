import { useEffect, useRef } from 'react'
import { CircleUserRound, PanelLeftClose, PanelLeftOpen, X } from 'lucide-react'
import { workspaceNavigation, type SectionId } from './navigation'
import { WorkspacePicker } from './WorkspacePicker'
import type { useSidebar } from './useSidebar'
import type { WorkspaceFilters } from './workspace'
import './sidebar.css'

export function BrandMark() {
  return <img className="brand-mark" src={import.meta.env.BASE_URL + 'ledgerheart-mark.png'} alt="" />
}

type Props = {
  active: SectionId
  onNavigate: (id: SectionId) => void
  onGuide: () => void
  filters: WorkspaceFilters
  sidebar: ReturnType<typeof useSidebar>
  onClose: () => void
  profile?: string
  status: string
}

export default function Sidebar({ active, onNavigate, onGuide, sidebar, filters, onClose, status, profile = 'Guest profile' }: Props) {
  const { mobile, collapsed, drawerOpen, toggleCollapse } = sidebar
  const drawer = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    if (mobile && drawerOpen && !drawer.current?.open) drawer.current?.showModal()
    else if (!drawerOpen) drawer.current?.close()
  }, [mobile, drawerOpen])

  function dismiss() {
    drawer.current?.close()
    onClose()
  }
  const compact = !mobile && collapsed
  const content = <>
    <div className="side-heading">
      <a className="brand" href="#overview" aria-label="LedgerHeart home" onClick={() => onNavigate('overview')}>
        <BrandMark/><span className="side-copy">LedgerHeart</span>
      </a>
      <button className="side-toggle" aria-label={mobile ? 'Close navigation' : compact ? 'Expand sidebar' : 'Collapse sidebar'}
        title={mobile ? 'Close navigation' : compact ? 'Expand sidebar' : 'Collapse sidebar'}
        onClick={mobile ? dismiss : toggleCollapse}>
        {mobile ? <X/> : compact ? <PanelLeftOpen/> : <PanelLeftClose/>}
      </button>
    </div>
    <WorkspacePicker {...filters}/>
    <nav className="sidebar-nav" aria-label="Main navigation">
      {workspaceNavigation(profile !== 'Guest profile').map(group => <section key={group.label} className="side-group" aria-label={group.label}>
        <h2 className="side-label side-copy">{group.label}</h2>
        {group.entries.map(entry => {
          const planned = entry.kind === 'planned'
          const label = planned ? entry.label + ' (Planned)' : entry.label
          const body = <><entry.Icon size={17} aria-hidden="true"/><span className="side-copy">{entry.label}</span>
            {planned && <small className="side-copy planned-label">Planned</small>}
            {compact && <span aria-hidden="true" className="side-tooltip">{label}</span>}</>
          if (entry.kind === 'section') return <a key={entry.id} href={'#' + entry.id}
            className={'nav-link' + (active === entry.id ? ' selected' : '')} aria-label={label}
            aria-current={active === entry.id ? 'location' : undefined} onClick={() => onNavigate(entry.id)}>{body}</a>
          if (planned) return <span key={label} className="nav-link planned" aria-label={label} role="link" aria-disabled="true">{body}</span>
          return <button key={label} className="nav-link" aria-label={label} onClick={() => { dismiss(); onGuide() }}>{body}</button>
        })}
      </section>)}
    </nav>
    <footer className="side-bottom" title={profile + ' · ' + status}>
      <span className="workspace-logo"><CircleUserRound size={20}/></span>
      <div className="side-copy"><b>{profile}</b><small><i className={'status-dot ' + (status === 'Demo data loaded' ? 'online' : '')}/>{status}</small></div>
    </footer>
  </>
  return mobile
    ? <dialog ref={drawer} id="side-nav" aria-label="Workspace navigation" className="sidebar-drawer"
        onCancel={onClose} onClick={e => { if (e.target === drawer.current) dismiss() }}>
        <div className="sidebar-frame">{content}</div>
      </dialog>
    : <aside id="side-nav" aria-label="Workspace sidebar" className={'desktop-sidebar sidebar-frame' + (compact ? ' compact' : '')}>{content}</aside>
}

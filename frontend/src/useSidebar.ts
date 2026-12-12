import { useEffect, useState } from 'react'

const preferenceKey = 'ledgerheart.sidebar.collapsed'
const mobileQuery = '(max-width: 900px)'

export function useSidebar() {
  const [drawerOpen, setDrawerOpen] = useState(false)
  const [mobile, setMobile] = useState(() => window.matchMedia(mobileQuery).matches)
  const [collapsed, setCollapsed] = useState(() => {
    try { return localStorage.getItem(preferenceKey) === 'true' } catch { return false }
  })
  useEffect(() => {
    const query = window.matchMedia(mobileQuery)
    const update = () => {
      setMobile(query.matches)
      if (!query.matches) setDrawerOpen(false)
    }
    query.addEventListener('change', update)
    return () => query.removeEventListener('change', update)
  }, [])
  function toggleCollapse() {
    setCollapsed(!collapsed)
    try { localStorage.setItem(preferenceKey, String(!collapsed)) } catch { /* Keep the in-memory preference. */ }
  }
  return { mobile, collapsed, drawerOpen, setDrawerOpen, toggleCollapse }
}

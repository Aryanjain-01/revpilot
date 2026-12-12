import { useEffect, useState } from 'react'
import App from './App'
import { hosted } from './workspace'

type Company = { id: string; name: string; role: string }
type Year = { year: number; start: string; end: string; locked: boolean }
const base = (import.meta.env.VITE_COMPANY_API_BASE_URL ?? import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '') + '/api/core'

async function list<T>(path: string, token: string, signal: AbortSignal): Promise<T[]> {
  const items: T[] = []
  while (true) {
    const response = await fetch(base + path + '?limit=100&offset=' + items.length, {
      headers: { Authorization: 'Bearer ' + token }, signal, cache: 'no-store',
    })
    if (!response.ok) throw new Error(response.status === 401 ? 'Credential expired or invalid.' : 'Company records unavailable.')
    const page: T[] = await response.json()
    items.push(...page)
    if (page.length < 100) return items
  }
}

export default function CompanyWorkspace() {
  const companyOnly = import.meta.env.VITE_COMPANY_MODE === 'true' && !hosted
  const [signingIn, setSigningIn] = useState(companyOnly)
  const [token, setToken] = useState('')
  const [draft, setDraft] = useState('')
  const [companies, setCompanies] = useState<Company[]>()
  const [selected, select] = useState('')
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    if (!token) return
    const abort = new AbortController()
    list<Company>('/companies', token, abort.signal).then(records => {
      if (abort.signal.aborted) return
      setCompanies(records)
      select(records[0]?.id ?? '')
    }).catch(e => { if (!abort.signal.aborted) { setError(e.message); setToken('') } })
    return () => abort.abort()
  }, [token, attempt])
  async function logout() {
    const credential = token
    setSigningIn(companyOnly); setToken(''); setCompanies(undefined); select(''); setError('')
    try {
      const response = await fetch(base + '/session', {method: 'DELETE', headers: {Authorization: 'Bearer ' + credential}})
      if (!response.ok && response.status !== 401) throw Error()
    } catch { setError('Signed out locally. Server revocation could not be confirmed.') }
  }
  if (!token && !signingIn) return <App onSignIn={hosted ? undefined : () => setSigningIn(true)}/>
  if (!token) return <main className="finance-panel"><h1>LedgerHeart</h1><form onSubmit={event => {
    event.preventDefault(); setError(''); setToken(draft.trim()); setDraft(''); setAttempt(n => n + 1)
  }}><label>User access token <input required type="password" autoComplete="off" value={draft} onChange={e => setDraft(e.target.value)}/></label>
    <button type="submit">Sign in</button></form>{!companyOnly && <button onClick={() => { setDraft(''); setSigningIn(false) }}>Back to preview</button>}{error && <p role="alert">{error}</p>}</main>
  if (selected && companies) return <CompanyPeriod key={selected} company={companies.find(c => c.id === selected)!}
    companies={companies} selectCompany={select} token={token} logout={logout}/>
  return <main role="status">{companies ? 'No company memberships.' : 'Loading authorized companies…'} <button onClick={logout}>Sign out</button></main>
}

function CompanyPeriod({ company, companies, selectCompany, token, logout }: {
  company: Company; companies: Company[]; selectCompany: (id: string) => void; token: string; logout: () => void
}) {
  const [years, setYears] = useState<Year[]>()
  const [selected, select] = useState(0)
  const [error, setError] = useState('')
  const [attempt, retry] = useState(0)
  useEffect(() => {
    const abort = new AbortController()
    list<Year>('/companies/' + company.id + '/years', token, abort.signal).then(records => {
      if (abort.signal.aborted) return
      setYears(records); select(records[0]?.year ?? 0)
    }).catch(e => { if (!abort.signal.aborted) setError(e.message) })
    return () => abort.abort()
  }, [company.id, token, attempt])
  const period = years?.find(item => item.year === selected)
  return <App company={{
    filters: { options: companies, workspace: company.id, setWorkspace: selectCompany, year: selected, setYear: select },
    mastersUrl: base + '/companies/' + company.id + '/masters', token, name: company.name, role: company.role, years: years?.map(y => y.year) ?? [], period,
    status: error || (period ? 'Company data loaded' : years ? 'No financial years configured.' : 'Loading financial years…'),
    retry: error ? () => { setError(''); retry(n => n + 1) } : undefined, logout,
  }}/>
}

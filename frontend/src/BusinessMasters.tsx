import { useCallback, useEffect, useState, type FormEvent } from 'react'
import type { MasterSection } from './navigation'
import './masters.css'

type Schema = { fields: string[]; required: string[]; references: Record<string,string>; can_write: boolean }
type Catalog = Record<string,Schema>
type Item = { code: string; name: string; archived: boolean } & Record<string,unknown>
type Preview = { rows: number; imported: number; sample: Item[]; errors: {row:number; message:string}[] }
type Request = (path:string, options?:RequestInit) => Promise<Response>
const groups: Record<MasterSection,string[]> = {
  customers:['customers'], suppliers:['suppliers'],
  products:['products','services','categories','brands','units','conversions','warehouses','locations'],
  accounts:['accounts','taxes'],
}
const labels: Record<string,string> = { accounts:'Chart of accounts', taxes:'GST taxes', units:'Units of measurement',
  conversions:'Unit conversions', locations:'Stock locations', gstin:'GSTIN', sku:'SKU', sac:'SAC', hsn:'HSN',
  attributes:'Attributes (JSON object)', gst_rate_percent:'GST rate (%)', parent:'Parent account' }
function label(key:string) {
  return labels[key] ?? (key.charAt(0).toUpperCase()+key.slice(1)).replaceAll('_',' ')
}
function display(value: unknown) {
  return typeof value === 'object' ? JSON.stringify(value) : String(value ?? '')
}
function message(error:unknown) { return error instanceof Error ? error.message : 'Request failed' }

export default function BusinessMasters({section,base,token}:{section:MasterSection;base:string;token:string}) {
  const [kind,setKind]=useState(groups[section][0])
  const [catalog,setCatalog]=useState<Catalog>()
  const [error,setError]=useState('')
  const [attempt,retry]=useState(0)
  const request:Request=useCallback(async(path,options={})=>{
    const r=await fetch(base+path,{...options,cache:'no-store',headers:{Authorization:'Bearer '+token,...(options.body ? {'Content-Type':'application/json'} : {})}})
    if(!r.ok) {
      const detail=await r.json().catch(()=>({}))
      throw Error(typeof detail.detail==='string'?detail.detail:'Request failed ('+r.status+')')
    }
    return r
  },[base,token])
  useEffect(()=>{
    const abort=new AbortController()
    request('',{signal:abort.signal}).then(r=>r.json()).then(c=>{if(!abort.signal.aborted)setCatalog(c)})
      .catch(e=>{if(!abort.signal.aborted)setError(message(e))})
    return ()=>abort.abort()
  },[request,attempt])
  return <section className="master-page"><header className="finance-heading"><div><span className="period">Business masters</span>
    <h1>{label(kind)}</h1></div></header>
    {groups[section].length>1 && <label>Register <select aria-label="Register" value={kind} onChange={e=>setKind(e.target.value)}>
      {groups[section].map(k=><option key={k} value={k}>{label(k)}</option>)}</select></label>}
    {error && <p role="alert">{error} <button onClick={()=>{setError('');retry(n=>n+1)}}>Retry</button></p>}
    {catalog ? <Register key={kind} kind={kind} schema={catalog[kind]} request={request}/> : !error && <p role="status">Loading registers…</p>}
  </section>
}

function ReferenceInput({target,request,value,onChange,required}:{target:string;request:Request;value:string;onChange:(v:string)=>void;required:boolean}) {
  const [choices,setChoices]=useState<Item[]>([])
  const [id]=useState(()=>crypto.randomUUID())
  useEffect(()=>{
    const abort=new AbortController()
    const timer=setTimeout(()=>{request('/'+target+'?limit=20&q='+encodeURIComponent(value),{signal:abort.signal})
      .then(r=>r.json()).then(rows=>{if(!abort.signal.aborted)setChoices(rows)}).catch(()=>{})},150)
    return ()=>{clearTimeout(timer);abort.abort()}
  },[target,value,request])
  return <><input list={id} value={value} required={required} onChange={e=>onChange(e.target.value)} placeholder="Search by name or enter code"/>
    <datalist id={id}>{choices.map(i=><option key={i.code} value={i.code}>{i.name}</option>)}</datalist></>
}

function Register({kind,schema,request}:{kind:string;schema:Schema;request:Request}) {
  const [query,setQuery]=useState('')
  const [status,setStatus]=useState('active')
  const [sort,setSort]=useState('name:asc')
  const [page,setPage]=useState(0)
  const [version,reload]=useState(0)
  const [result,setResult]=useState<{key:string;items:Item[]}>()
  const [error,setError]=useState('')
  const [busy,setBusy]=useState(false)
  const [view,setView]=useState<'list'|'detail'|'edit'|'new'|'import'>('list')
  const [draft,setDraft]=useState<Record<string,string>>({})
  const [selected,setSelected]=useState<Item>()
  const [csv,setCsv]=useState('')
  const [preview,setPreview]=useState<Preview>()
  const [notice,setNotice]=useState('')
  const root='/'+kind
  const [column,direction]=sort.split(':')
  const filter=new URLSearchParams({q:query,status,sort:column,direction}).toString()
  const key=JSON.stringify([root,filter,page,version])
  const items=result?.key===key?result.items:undefined
  useEffect(()=>{
    const abort=new AbortController()
    request(root+'?'+filter+'&limit=21&offset='+page*20,{signal:abort.signal}).then(r=>r.json())
      .then(rows=>{if(!abort.signal.aborted){setResult({key,items:rows});setError('')}}).catch(e=>{if(!abort.signal.aborted)setError(message(e))})
    return ()=>abort.abort()
  },[root,filter,page,key,request])
  async function action(fn:()=>Promise<void>) {
    setError('');setNotice('');setBusy(true)
    try { await fn() } catch(e) { setError(message(e)) } finally {setBusy(false)}
  }
  function back() {setView('list');setError('')}
  function refresh(text:string) {back();setPage(0);reload(n=>n+1);setNotice(text)}
  function edit(item?:Item) {
    setDraft(Object.fromEntries(schema.fields.map(f=>[f,display(item?.[f])])))
    setView(item?'edit':'new');setError('')
  }
  function save(e:FormEvent) {
    e.preventDefault()
    void action(async()=>{
      const data:Record<string,unknown>=Object.fromEntries(Object.entries(draft).filter(([,v])=>v.trim()!==''))
      if(data.attributes)data.attributes=JSON.parse(String(data.attributes))
      await request(view==='new'?root:root+'/records/'+selected!.code,{method:view==='new'?'POST':'PUT',body:JSON.stringify(data)})
      refresh('Record saved.')
    })
  }
  async function transfer(check:boolean) {
    const result:Preview=await (await request(root+'/import',{method:'POST',body:JSON.stringify({csv_text:csv,preview:check})})).json()
    setPreview(result)
    if(!check && !result.errors.length)refresh(result.imported+' records imported.')
  }
  return <div className="finance-panel master-panel" aria-busy={busy}>
    {error && <p role="alert">{error}</p>}{notice && <p role="status">{notice}</p>}
    {view!=='list' && <button disabled={busy} onClick={back}>Back to register</button>}
    {view==='list' && <>
      <div className="master-toolbar"><label>Search <input type="search" value={query} onChange={e=>{setQuery(e.target.value);setPage(0)}}/></label>
        <label>Status <select value={status} onChange={e=>{setStatus(e.target.value);setPage(0)}}>{['active','archived','all'].map(k=><option key={k} value={k}>{label(k)}</option>)}</select></label>
        <label>Sort <select value={sort} onChange={e=>{setSort(e.target.value);setPage(0)}}>{['name:asc','name:desc','code:asc','code:desc'].map(k=><option key={k} value={k}>{label(k.split(':')[0])} {k.endsWith('asc')?'A–Z':'Z–A'}</option>)}</select></label>
        {schema.can_write && <><button onClick={()=>edit()}>Create record</button><button onClick={()=>{setCsv('');setPreview(undefined);setView('import')}}>Import CSV</button></>}
        <button disabled={busy} onClick={()=>action(async()=>{
          const blob=await (await request(root+'/export?'+filter)).blob()
          const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download=kind+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)
        })}>Export CSV</button></div>
      {!items ? <p role="status">{error ? <button onClick={()=>reload(n=>n+1)}>Retry</button> : 'Loading records…'}</p> : !items.length ? <p>No matching records.</p> :
      <table><thead><tr><th>Code</th><th>Name</th><th>Status</th></tr></thead><tbody>{items.slice(0,20).map(i=><tr key={i.code}><td>{i.code}</td><td>
        <button disabled={busy} onClick={()=>action(async()=>{setSelected(await (await request(root+'/records/'+i.code)).json());setView('detail')})}>{i.name}</button></td><td>{i.archived?'Archived':'Active'}</td></tr>)}</tbody></table>}
      <div className="master-toolbar"><button disabled={!page} onClick={()=>setPage(n=>n-1)}>Previous</button><span>Page {page+1}</span>
        <button disabled={!items || items.length<=20} onClick={()=>setPage(n=>n+1)}>Next</button></div>
    </>}
    {view==='detail' && selected && <><h2>{selected.name}</h2><dl>{Object.entries(selected).map(([k,v])=><div key={k}><dt>{label(k)}</dt><dd>{display(v)}</dd></div>)}</dl>
      {schema.can_write && !selected.archived && <><button disabled={busy} onClick={()=>edit(selected)}>Edit</button> <button disabled={busy} onClick={()=>action(async()=>{
        await request(root+'/records/'+selected.code+'/archive',{method:'POST'});refresh('Record archived.')
      })}>Archive record</button></>}</>}
    {(view==='new'||view==='edit') && <form onSubmit={save}><h2>{view==='new'?'Create record':'Edit record'}</h2><div className="master-fields">
      {schema.fields.map(field=>{
        const required=schema.required.includes(field),value=draft[field]??''
        const change=(v:string)=>setDraft(prev=>({...prev,[field]:v}))
        return <label key={field}>{label(field)}{required?' *':''}
          {schema.references[field]?<ReferenceInput target={schema.references[field]} request={request} value={value} onChange={change} required={required}/>:
          field==='account_type'?<select required value={value} onChange={e=>change(e.target.value)}><option value="">Choose type</option>{['Asset','Liability','Equity','Income','Expense'].map(v=><option key={v}>{v}</option>)}</select>:
          field==='attributes'||field.includes('address')?<textarea value={value} placeholder={field==='attributes'?'{"colour":"teal"}':undefined} onChange={e=>change(e.target.value)}/>:
          <input value={value} required={required} disabled={view==='edit'&&field==='code'} onChange={e=>change(e.target.value)}/>}</label>
      })}</div><button disabled={busy}>Save record</button></form>}
    {view==='import' && <><h2>Import CSV</h2><p>Use the export headers. Imports create records. Preview the rows before saving.</p>
      <label>CSV file <input type="file" accept=".csv,text/csv" disabled={busy} onChange={e=>{
        const f=e.target.files?.[0];setPreview(undefined);setCsv('')
        if(f)void action(async()=>{if(f.size>2_000_000)throw Error('Choose a file under 2 MB');setCsv(await f.text())})
      }}/></label><button disabled={!csv||busy} onClick={()=>action(()=>transfer(true))}>Preview rows</button>
      {preview && <><p>{preview.rows} rows · {preview.errors.length} errors</p><ul>{preview.errors.map((e,i)=><li key={i}>Row {e.row}: {e.message}</li>)}</ul>
        <table><caption>First validated records</caption><tbody>{preview.sample.map(i=><tr key={i.code}><td>{i.code}</td><td>{i.name}</td></tr>)}</tbody></table>
        <button disabled={busy||!!preview.errors.length} onClick={()=>action(()=>transfer(false))}>Confirm import</button></>}
    </>}
  </div>
}

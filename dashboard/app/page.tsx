"use client";
import {useCallback,useEffect,useState} from "react";
type Result = {url:string;status:number|null;response_ms:number;healthy:boolean;certificate?:{status:string;days_remaining:number|null}};
type Snapshot = {checked_at:string;results:Result[]};
export default function Dashboard(){
 const [history,setHistory]=useState<Snapshot[]>([]);
 const [error,setError]=useState(false);
 const [loading,setLoading]=useState(true);
 const [query,setQuery]=useState("");
 const [filter,setFilter]=useState("all");
 const [selected,setSelected]=useState("");
 const refresh=useCallback(async()=>{
  try {
   const response=await fetch("/api/history",{cache:"no-store",signal:AbortSignal.timeout(8000)});
   if(!response.ok) throw new Error("Unavailable");
   const data=await response.json();
   setHistory(data.snapshots);setError(false);
  } catch {setError(true);} finally {setLoading(false);}
 },[]);
 useEffect(()=>{void refresh();const timer=setInterval(()=>void refresh(),30000);return()=>clearInterval(timer);},[refresh]);
 const latest=history[0];
 const results=latest?.results||[];
 const healthy=results.filter(r=>r.healthy).length;
 const samples=history.flatMap(s=>s.results);
 const availability=(rows:Result[])=>rows.length?(100*rows.filter(r=>r.healthy).length/rows.length).toFixed(1)+"%":"—";
 const visible=results.filter(r=>r.url.toLowerCase().includes(query.toLowerCase())&&(filter==="all"||(filter==="healthy"&&r.healthy)||(filter==="unhealthy"&&!r.healthy)||(filter==="warning"&&r.certificate?.status==="warning")));
 const incidents=history.slice().reverse().flatMap((s,i,ordered)=>s.results.filter(r=>!r.healthy&&ordered[i-1]?.results.some(p=>p.url===r.url&&p.healthy)).map(r=>({url:r.url,time:s.checked_at}))).reverse();
 const points=history.slice(0,30).reverse().flatMap(s=>{const rows=s.results.filter(r=>!selected||r.url===selected);return rows.length?[{time:s.checked_at,ms:Math.round(rows.reduce((a,r)=>a+r.response_ms,0)/rows.length)}]:[]});
 const max=Math.max(1,...points.map(p=>p.ms));
 return <main><header><div><span className="brand">◈ SITEGUARD</span><h1>Monitoring overview</h1><p>Automatic refresh every 30 seconds</p></div><button className="refresh" onClick={()=>void refresh()}>Refresh now</button></header>
 {error?<p role="alert" className="notice">API unavailable. Displayed results may be stale.</p>:loading?<p>Loading monitoring results…</p>:!latest?<p>No results yet. Run python siteguard.py.</p>:<p>Last checked: {latest.checked_at}</p>}
 <section className="metrics">{[["Monitored",results.length],["Healthy",healthy],["Unhealthy",results.length-healthy],["Sampled availability",availability(samples)]].map(([label,value])=><article key={label}><p>{label}</p><strong>{value}</strong></article>)}</section>
 <section className="panel"><h2>Website health</h2><div className="controls"><input aria-label="Search websites" placeholder="Search websites" value={query} onChange={e=>setQuery(e.target.value)}/><select aria-label="Health filter" value={filter} onChange={e=>setFilter(e.target.value)}><option value="all">All websites</option><option value="healthy">Healthy</option><option value="unhealthy">Unhealthy</option><option value="warning">TLS warning</option></select></div><div className="table-wrap"><table><thead><tr><th>Website</th><th>Health</th><th>HTTP</th><th>Response</th><th>Availability</th><th>TLS</th></tr></thead><tbody>{visible.map((r,i)=><tr key={i}><td>{r.url}</td><td className={r.healthy?"good":"bad"}>{r.healthy?"Healthy":"Unhealthy"}</td><td>{r.status??"—"}</td><td>{r.response_ms} ms</td><td>{availability(samples.filter(p=>p.url===r.url))}</td><td className={r.certificate?.status==="warning"?"warning":""}>{r.certificate?.status??"Unknown"} {r.certificate?.days_remaining!=null? "("+r.certificate.days_remaining+" days)":""}</td></tr>)}</tbody></table>{!visible.length&&<p>No matching websites.</p>}</div><small>Availability is the percentage of healthy recorded checks, not time-based uptime. Up to 100 snapshots.</small></section>
 <section className="panel"><h2>Response time history</h2><select aria-label="Chart website" value={selected} onChange={e=>setSelected(e.target.value)}><option value="">All websites (mean)</option>{[...new Set(samples.map(r=>r.url))].map(url=><option key={url}>{url}</option>)}</select><div className="chart">{points.map((p,i)=><div key={i} className="chart-column" title={p.time+" — "+p.ms+" ms"}><span>{p.ms}</span><div className="chart-bar" style={{height:Math.max(2,p.ms/max*120)}}/></div>)}</div><small>Milliseconds · up to 30 recent snapshots. Hover over a bar for details.</small></section>
 <section className="panel"><h2>Observed incidents</h2>{incidents.length?incidents.slice(0,20).map((r,i)=><p key={i}><span className="bad">Failure detected</span> · {r.url} · {r.time}</p>):<p>No healthy-to-unhealthy transitions in available history.</p>}<small>Derived from consecutive recorded checks; not a complete incident log.</small></section><footer>SiteGuardHQ · Local monitoring prototype</footer></main>;
}

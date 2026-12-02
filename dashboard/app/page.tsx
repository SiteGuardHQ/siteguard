type Result = {url:string; status:number|null; response_ms:number; healthy:boolean; certificate?:{status:string;days_remaining:number|null}};
type Snapshot = {checked_at:string;results:Result[]};
export const dynamic = "force-dynamic";
export default async function Dashboard() {
  let history: Snapshot[] = [];
  let error = false;
  try {
    const response = await fetch((process.env.SITEGUARD_API_URL || "http://127.0.0.1:8000") + "/api/v1/history?limit=30", {cache:"no-store",signal:AbortSignal.timeout(5000)});
    if (!response.ok) throw new Error("API unavailable");
    history = (await response.json()).snapshots;
  } catch { error = true; }
  const latest = history[0];
  const results = latest?.results || [];
  const healthy = results.filter(r=>r.healthy).length;
  const avg = results.length ? Math.round(results.reduce((sum,r)=>sum+r.response_ms,0)/results.length) : null;
  return <main>
    <header><div><span className="brand">◈ SITEGUARD</span><h1>Monitoring overview</h1><p>Website availability and certificate health</p></div><a className="refresh" href="/">Refresh</a></header>
    {error ? <p role="alert" className="notice">Cannot reach the local API. Start FastAPI and refresh.</p> : !latest ? <p className="notice">No monitoring results yet. Run python siteguard.py to collect your first snapshot.</p> : <p>Last checked: {new Date(latest.checked_at).toISOString()}</p>}
    <section className="metrics" aria-label="Latest health statistics">
      {[["Monitored",results.length],["Healthy",healthy],["Unhealthy",results.length-healthy],["Mean response",avg===null?"—":avg+" ms"]].map(([label,value])=><article key={label}><p>{label}</p><strong>{value}</strong></article>)}
    </section>
    <section className="panel"><h2>Website health</h2><div className="table-wrap"><table><thead><tr><th>Website</th><th>Health</th><th>HTTP</th><th>Response</th><th>TLS certificate</th></tr></thead><tbody>{results.map((r,i)=><tr key={i}><td>{r.url}</td><td className={r.healthy?"good":"bad"}>{r.healthy?"Healthy":"Unhealthy"}</td><td>{r.status??"—"}</td><td>{r.response_ms} ms</td><td>{r.certificate?.status??"Unknown"} {r.certificate?.days_remaining!=null? "("+r.certificate.days_remaining+" days)":""}</td></tr>)}</tbody></table></div></section>
    <section className="panel"><h2>Recent mean response times</h2><p>Average across all monitored websites per snapshot</p>{history.slice(0,12).reverse().map((s,i)=>{const ms=s.results.length?Math.round(s.results.reduce((a,r)=>a+r.response_ms,0)/s.results.length):0;return <div className="history" key={i}><time>{new Date(s.checked_at).toISOString().slice(11,19)} UTC</time><div className="track"><div style={{width:Math.min(100,ms/20)+"%"}}/></div><span>{ms} ms</span></div>})}<small>Bar scale: 0–2,000 ms; longer values are capped visually.</small></section>
    <footer>SiteGuardHQ · Local monitoring prototype</footer>
  </main>;
}

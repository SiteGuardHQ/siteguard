"use client";
import {useState, useEffect, type FormEvent} from "react";

type Check={site_id:string;healthy:boolean;status:number|null;response_ms:number|null};
type Snapshot={checked_at:string;results:Check[]};
type DomainStatus={domain:string|null;state:string;expires_at:string|null;checked_at:string|null;manual_renewal_date?:string|null};
function DomainProtection({siteId}:{siteId:string}){
 const [status,setStatus]=useState<DomainStatus|null>(null);
 const [message,setMessage]=useState("Checking domain protection…");
 useEffect(()=>{
  let active=true;
  let controller:AbortController|undefined;
  async function refresh(){
   if(controller||document.hidden)return;
   controller=new AbortController();
   try{
    const r=await fetch("/api/customer/sites/"+encodeURIComponent(siteId)+"/domain",{cache:"no-store",signal:controller.signal});
    if(!r.ok){if(active){setStatus(null);setMessage(r.status===404?"Domain protection not enabled or unavailable.":"Domain status unavailable.");}return;}
    const data=await r.json();
    if(active){setStatus(data);setMessage("");}
   }catch{if(active){setStatus(null);setMessage("Domain status unavailable.");}}
   finally{controller=undefined;}
  }
  void refresh();
  const timer=window.setInterval(()=>void refresh(),30000);
  return ()=>{active=false;window.clearInterval(timer);controller?.abort();};
 },[siteId]);
 const labels:Record<string,string>={valid:"Valid at last check",warning:"Expires soon",expired:"Expiry date passed",unavailable:"Unavailable"};
 return <section aria-label="Domain protection"><h3>Domain protection</h3>{message?<p role="status">{message}</p>:status&&<><p>{status.domain??"Awaiting domain configuration"} · {labels[status.state]??"Unavailable"}</p>{status.expires_at&&<p>Registration expiry: {new Date(status.expires_at).toLocaleDateString()}</p>}{status.manual_renewal_date&&<p>Manually supplied renewal date (not registry verified): {status.manual_renewal_date}</p>}{status.checked_at&&<small>Last checked: {new Date(status.checked_at).toLocaleString()}</small>}</>}</section>;
}
export default function Customer(){
 const [mode,setMode]=useState("login");
 const [email,setEmail]=useState("");
 const [password,setPassword]=useState("");
 const [show,setShow]=useState(false);
 const [message,setMessage]=useState("");
 const [busy,setBusy]=useState(false);
 const [signedIn,setSignedIn]=useState(false);
 const [history,setHistory]=useState<Snapshot[]>([]);
 const [sites,setSites]=useState<{id:string,url:string}[]>([]);
 const [url,setUrl]=useState("");
 const [refreshWarning,setRefreshWarning]=useState("");
 useEffect(()=>{
  if(!signedIn||busy)return;
  let active=true;
  let controller:AbortController|undefined;
  async function refresh(){
   if(document.hidden||controller)return;
   controller=new AbortController();
   try{
    const options={cache:"no-store" as const,signal:controller.signal};
    const [h,s]=await Promise.all([fetch("/api/customer/history",options),fetch("/api/customer/sites",options)]);
    if(!active)return;
    if(h.status===401||s.status===401||h.status===404||s.status===404){
     setHistory([]);setSites([]);setSignedIn(false);return;
    }
    if(!h.ok||!s.ok)throw new Error("Refresh failed");
    const [historyData,siteData]=await Promise.all([h.json(),s.json()]);
    if(active){setHistory(historyData.snapshots);setSites(siteData.sites);setRefreshWarning("");}
   }catch{if(active)setRefreshWarning("Automatic refresh failed. Results may be stale.");}
   finally{controller=undefined;}
  }
  const timer=window.setInterval(()=>void refresh(),30000);
  return ()=>{active=false;window.clearInterval(timer);controller?.abort();};
 },[signedIn,busy]);
 async function loadSites(){
  const r=await fetch("/api/customer/sites",{cache:"no-store"});
  if(!r.ok){setSites([]);throw new Error("Unable to load websites.");}
  setSites((await r.json()).sites);
 }
 async function changeSite(id?:string){
  setBusy(true);setMessage("");
  try{
   const r=await fetch("/api/customer/sites"+(id?"/"+id:""),id?{method:"DELETE"}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({url})});
   if(!r.ok)throw new Error("Unable to save change. Check your session, URL and quota.");
   setUrl("");await loadSites();
  }catch(e){setMessage(e instanceof Error?e.message:"Request failed.");}finally{setBusy(false);}
 }
 async function load(){
  const r=await fetch("/api/customer/history",{cache:"no-store"});
  if(r.ok){const data=await r.json();setHistory(data.snapshots);setSignedIn(true);await loadSites();}
  else if(r.status===401){setSignedIn(false);setSites([]);setHistory([]);} else if(r.status!==404)throw new Error("Unable to refresh monitoring history.");
 }
 useEffect(()=>{void load().catch(()=>{});},[]);
 async function submit(e:FormEvent<HTMLFormElement>){
  e.preventDefault();setBusy(true);setMessage("");
  try{
   const r=await fetch("/api/customer/"+mode,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({email,password})});
   if(!r.ok)throw new Error(r.status===404?"Customer access is not enabled.":r.status===403?"This action is disabled.":"Unable to complete request. Check your details.");
   setPassword("");
   if(mode==="register"){setMode("login");setMessage("Account created. Please sign in.");}
   else await load();
  }catch(e){setMessage(e instanceof Error?e.message:"Request failed.");}finally{setBusy(false);}
 }
 async function logout(){
  setBusy(true);
  try{const r=await fetch("/api/customer/logout",{method:"POST"});if(!r.ok)throw new Error();setSignedIn(false);setHistory([]);setSites([]);setMessage("Signed out.");}catch{setMessage("Logout failed. Please retry.");}finally{setBusy(false);}
 }
 return <main style={{maxWidth:480}}><span className="brand">◈ SITEGUARD</span><h1>{signedIn?"Your workspace":mode==="login"?"Welcome back":"Create an account"}</h1><section className="panel">{signedIn?<><p>Recent monitoring snapshots: {history.length}</p><small>Refreshes every 30 seconds while this page is visible.</small>{refreshWarning&&<p role="status">{refreshWarning}</p>}<button className="refresh" disabled={busy} onClick={async()=>{setBusy(true);setMessage("");try{await load();}catch{setMessage("Refresh failed. Displayed results may be stale.");}finally{setBusy(false);}}}>Refresh results</button><h2>Saved websites ({sites.length}/5)</h2><p>Experimental monitoring: results appear when a worker records checks. Scheduled monitoring is not enabled by default.</p><form onSubmit={e=>{e.preventDefault();void changeSite();}} style={{display:"grid",gap:8}}><label htmlFor="site-url">Website URL</label><input id="site-url" type="url" required maxLength={2048} placeholder="https://example.com" value={url} onChange={e=>setUrl(e.target.value)}/><button className="refresh" disabled={busy||sites.length>=5}>Add website</button></form><ul>{sites.map(site=>{
 const checks=history.flatMap(s=>s.results.filter(c=>c.site_id===site.id).map(c=>({...c,at:s.checked_at})));
 const latest=checks[0];
 const available=checks.length?100*checks.filter(c=>c.healthy).length/checks.length:null;
 const timings=checks.slice(0,20).reverse();
 const scale=Math.max(1,...timings.map(c=>c.response_ms??0));
 return <li key={site.id} style={{overflowWrap:"anywhere",margin:"16px 0"}}>
 <strong>{site.url}</strong><p>{!latest?"Pending first check":latest.healthy?"Healthy at last check":"Unhealthy at last check"}</p>
 {latest&&<><p>HTTP status: {latest.status??"Unavailable"} · Response: {latest.response_ms??"—"} {latest.response_ms!==null?"ms":""}</p><p>Last check: {new Date(latest.at).toLocaleString()}</p><p>Observed availability: {available?.toFixed(1)}% ({checks.length} recent checks; not time-based uptime)</p><div role="img" aria-label="Recent response times, oldest to newest" style={{display:"flex",alignItems:"end",gap:3,height:48}}>{timings.map((c,i)=><span key={i} title={c.response_ms===null?"No response":c.response_ms+" ms"} style={{flex:1,height:c.response_ms===null?2:Math.max(3,48*c.response_ms/scale),background:c.healthy?"#22c55e":"#ef4444"}}/>)}</div><small>Recent response times · oldest to newest</small></>}
 <DomainProtection siteId={site.id}/>
 <p><button className="refresh" disabled={busy} onClick={()=>void changeSite(site.id)}>Remove</button></p></li>;
 })}</ul><button className="refresh" disabled={busy} onClick={()=>void logout()}>Sign out</button></>:<form onSubmit={submit} style={{display:"grid",gap:12}}><label htmlFor="email">Email</label><input id="email" type="email" autoComplete="email" required maxLength={254} value={email} onChange={e=>setEmail(e.target.value)}/><label htmlFor="password">Password</label><input id="password" type={show?"text":"password"} autoComplete={mode==="login"?"current-password":"new-password"} minLength={12} maxLength={256} required value={password} onChange={e=>setPassword(e.target.value)}/><label><input type="checkbox" checked={show} onChange={e=>setShow(e.target.checked)}/> Show password</label><button className="refresh" disabled={busy}>{busy?"Please wait…":mode==="login"?"Sign in":"Register"}</button><button type="button" className="refresh" onClick={()=>{setMode(mode==="login"?"register":"login");setPassword("");setMessage("");}}>{mode==="login"?"Create an account":"Back to sign in"}</button></form>}{message&&<p role="status">{message}</p>}</section><footer>Experimental customer access · HTTPS required</footer></main>;
}
